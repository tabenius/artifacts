#!/usr/bin/env python3
"""Check a prepared public discovery bundle with an independently approved URL inventory."""

import argparse
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit


SITEMAP_NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
MARKDOWN_LINK = re.compile(r"\[[^\]\n]+\]\(\s*<?([^\s<>)]+)>?")
REFERENCE_LINK = re.compile(r"^\s*\[[^\]\n]+\]:\s*<?([^\s<>]+)>?", re.MULTILINE)
# What is left of a link or HTML tag that the patterns above do not read.
UNREAD_LINK = re.compile(r"\]\s*[(\[]|\]:|<\s*/?[a-z!]", re.IGNORECASE)
AUTOLINK = re.compile(r"<https?://[^\s<>]+>", re.IGNORECASE)
URL_TOKEN = re.compile(r"https?://[^\s<>)\]]+", re.IGNORECASE)


def https_url(value):
    if not isinstance(value, str) or any(c.isspace() or c in "\\<>" for c in value):
        return False
    try:
        url = urlsplit(value)
    except ValueError:
        return False
    return url.scheme == "https" and bool(url.hostname) and url.username is None and url.password is None


def site_origin(value):
    url = urlsplit(value)
    return f"{url.scheme}://{url.netloc}"


class ProductPage(HTMLParser):
    def __init__(self):
        super().__init__()
        self.canonicals = []
        self.main = False
        self.h1 = False
        self.structured_data = []
        self.script = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "link" and "canonical" in (attrs.get("rel") or "").lower().split():
            self.canonicals.append(attrs.get("href"))
        elif tag == "main":
            self.main = True
        elif tag == "h1":
            self.h1 = True
        elif tag == "script" and attrs.get("type") == "application/ld+json":
            self.script = []

    def handle_data(self, data):
        if self.script is not None:
            self.script.append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self.script is not None:
            self.structured_data.append(json.loads("".join(self.script)))
            self.script = None


def entities(value, schema_org=False):
    if isinstance(value, list):
        for item in value:
            yield from entities(item, schema_org)
    elif isinstance(value, dict):
        context = value.get("@context")
        if context is not None:
            schema_org = context in ("https://schema.org", "https://schema.org/")
        if schema_org:
            yield value
        yield from entities(value.get("@graph"), schema_org)


def software_identity(value, url, kind):
    types = value.get("@type", [])
    types = types if isinstance(types, list) else [types]
    identity = value.get("@id")
    name = value.get("name")
    return (
        (kind in types or "https://schema.org/" + kind in types)
        and isinstance(identity, str)
        and identity.split("#", 1)[0] == url
        and isinstance(name, str)
        and bool(name.strip())
    )


class DiscoveryCheck:
    def __init__(self, bundle, inventory):
        self.root = Path(bundle).resolve()
        self.inventory = inventory
        self.files = {}
        self.checks = {}

    def read(self, relative):
        if not isinstance(relative, str):
            raise ValueError("Bundle file must be a relative path")
        path = Path(relative)
        if path.is_absolute() or not path.parts or any(part.startswith(".") for part in path.parts):
            raise ValueError("Bundle file must be an ordinary relative path")
        file = self.root
        for part in path.parts:
            file /= part
            if file.is_symlink():
                raise ValueError("Bundle files cannot be symlinks")
        if not file.is_file():
            raise ValueError("An approved bundle file is missing")
        body = file.read_bytes()
        self.files[path.as_posix()] = {
            "sha256": hashlib.sha256(body).hexdigest(),
            "size": len(body),
        }
        return body.decode("utf-8")

    def configure(self):
        value = self.inventory
        if not isinstance(value, dict) or not https_url(value.get("origin")):
            raise ValueError("Inventory requires a public HTTPS origin")
        self.origin = value["origin"]
        if self.origin != site_origin(self.origin):
            raise ValueError("Inventory origin must contain only the scheme and authority")
        self.pages = value.get("pages")
        self.sitemaps = value.get("sitemaps")
        self.schemas = value.get("schemas")
        references = value.get("references", [])
        if not all(isinstance(group, dict) for group in (self.pages, self.sitemaps, self.schemas)):
            raise ValueError("Inventory requires pages, sitemaps, and schemas objects")
        if not self.pages or self.origin + "/sitemap.xml" not in self.sitemaps:
            raise ValueError("Inventory requires canonical pages and a root sitemap")
        if not isinstance(references, list):
            raise ValueError("Inventory references must be a list")
        if not all(https_url(url) for url in [*self.pages, *self.sitemaps, *self.schemas, *references]):
            raise ValueError("Inventory entries require absolute HTTPS URLs")
        if not all(site_origin(url) == self.origin and not urlsplit(url).fragment
                   for url in [*self.pages, *self.sitemaps]):
            raise ValueError("Canonical pages and sitemaps must belong to the origin and have no fragment")
        for page in self.pages.values():
            if not isinstance(page, dict) or not isinstance(page.get("file"), str):
                raise ValueError("Every page requires an HTML file")
            if page.get("software_type") not in (None, "SoftwareApplication", "WebApplication"):
                raise ValueError("Invalid software type for an approved page")
        self.references = set(references) | self.pages.keys() | self.schemas.keys()

    def sitemap(self, url, seen, pages, *, root=False):
        seen.add(url)
        xml = self.read(self.sitemaps[url])
        tree = ET.fromstring(xml)
        if tree.tag == SITEMAP_NS + "sitemapindex" and root:
            for entry in tree.findall(SITEMAP_NS + "sitemap"):
                child = entry.findtext(SITEMAP_NS + "loc")
                if child not in self.sitemaps or child in seen:
                    raise ValueError("Sitemap index contains an unapproved or repeated sitemap")
                self.sitemap(child, seen, pages)
        elif tree.tag == SITEMAP_NS + "urlset":
            for entry in tree.findall(SITEMAP_NS + "url"):
                page = entry.findtext(SITEMAP_NS + "loc")
                if page not in self.pages or page in pages:
                    raise ValueError("Sitemap contains an unapproved or repeated page")
                pages.add(page)
        else:
            raise ValueError("Expected a sitemap index or URL set")

    def check_sitemaps(self):
        seen, pages = set(), set()
        self.sitemap(self.origin + "/sitemap.xml", seen, pages, root=True)
        if seen != self.sitemaps.keys() or pages != self.pages.keys():
            raise ValueError("Sitemap coverage differs from the approved inventory")

    def check_llms(self):
        text = self.read("llms.txt")
        links = MARKDOWN_LINK.findall(text)
        if not text.lstrip().startswith("# ") or not links:
            raise ValueError("llms.txt requires a Markdown title and a list of links")
        explicit = links + REFERENCE_LINK.findall(text)
        bare = (url.rstrip(".,") for url in URL_TOKEN.findall(text))
        rest = AUTOLINK.sub("", REFERENCE_LINK.sub("", MARKDOWN_LINK.sub("", text)))
        if UNREAD_LINK.search(rest):
            raise ValueError("llms.txt contains a link form or HTML that cannot be checked")
        if any(link not in self.references for link in [*explicit, *bare]):
            raise ValueError("llms.txt contains an unapproved link")

    def check_pages(self):
        for url, page in self.pages.items():
            parser = ProductPage()
            parser.feed(self.read(page["file"]))
            parser.close()
            if parser.canonicals != [url] or not parser.h1 or not parser.main:
                raise ValueError("Page requires its approved canonical URL, a main landmark and a heading")
            kind = page.get("software_type")
            if kind and not any(
                software_identity(entity, url, kind)
                for data in parser.structured_data for entity in entities(data)
            ):
                raise ValueError("Product page lacks the approved software entity and stable ID")

    def check_schemas(self):
        for url, file in self.schemas.items():
            schema = json.loads(self.read(file))
            if not isinstance(schema, dict) or schema.get("$id") != url or not https_url(schema.get("$schema")):
                raise ValueError("Schema requires the approved $id and an HTTPS dialect URL")

    def check(self, name, operation):
        try:
            operation()
        except (json.JSONDecodeError, ET.ParseError, UnicodeError, OSError):
            self.checks[name] = "A bundle file is invalid or unreadable"
        except ValueError as error:
            self.checks[name] = str(error)
        else:
            self.checks[name] = "passed"

    def run(self):
        self.check("inventory", self.configure)
        if self.checks["inventory"] == "passed":
            self.check("sitemaps", self.check_sitemaps)
            self.check("llms", self.check_llms)
            self.check("html", self.check_pages)
            self.check("schemas", self.check_schemas)
        return {
            "schema": "ragbaz.discovery-check/1",
            "scope": "offline-bundle",
            "status": "passed" if all(value == "passed" for value in self.checks.values()) else "failed",
            "checks": self.checks,
            "files": self.files,
        }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--inventory", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        inventory_bytes = args.inventory.read_bytes()
        inventory = json.loads(inventory_bytes)
    except (OSError, ValueError):
        parser.exit(2, "discovery_check: approved inventory is invalid or unreadable\n")
    report = DiscoveryCheck(args.bundle, inventory).run()
    report["inventory_sha256"] = hashlib.sha256(inventory_bytes).hexdigest()
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
