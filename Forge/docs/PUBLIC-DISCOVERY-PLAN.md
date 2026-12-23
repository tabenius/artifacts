# Public product discovery and Forge release evidence

## Starting point

The public RAGBAZ homepage features RAGBAZ Rebekah Sync and BAZ NG-5 Noise
Generator. The downloads page leads with the Rebeqah Android APK and the
amd64 and arm64 `rbq` Debian packages, then shows the signed APT and F-Droid
instructions, source links, and checksums. The two sites can read the same
repository-owned `products.json` through the public catalogue. The catalogue
keeps page ordering and a file whitelist, and reports the source revision of
individual files. At the initial audit the documentation sitemap and component
schema resolved, and the root sitemap, root `llms.txt`, and product schema
were absent.

[Homepage](https://ragbaz.cc/) · [Downloads](https://ragbaz.cc/downloads/) ·
[Catalogue](https://content.ragbaz.cc/catalog/homepage) ·
[Docs sitemap](https://ragbaz.cc/doc/sitemap.xml) ·
[Component schema](https://ragbaz.cc/schemas/ragbaz.component.schema.json)

The Dash changes for the operator catalogue, people view, and Sync Explorer
are merged. Their live deployment has a separate authorization and
qualification path. The public release process uses approved records and
keeps staff and account data behind their existing access controls.

[Dash staff changes](https://github.com/RAGBAZ/ragbaz-dash/pull/59) ·
[Sync Explorer changes](https://github.com/RAGBAZ/ragbaz-dash/pull/58)

## Ownership

| Surface | Owner | Responsibility |
|---|---|---|
| Product record | Product repository | Title, maturity, licence, channel, platform, source links, install instructions and supported workflows |
| Product and component contracts | `ragbaz-common` | Shared validation, stable schema IDs, Markdoc widgets and rendering |
| Canonical public pages | `www.ragbaz` | Render the approved records as HTML and JSON-LD, with Markdown guides, sitemaps and feeds |
| Public source cache | `content.ragbaz.cc` | Serve whitelisted paths from verified public revisions |
| Staff review | Dash | Passkey-gated whitelist, preview, publication sets and cache refresh |
| Qualification and evidence | `artifacts/Forge` | Check prepared outputs, retain run and commit evidence, compare CI providers |
| Instance deployment | Rebekah and the authorized Forge host | Bind runners, storage, and release credentials to the right environment |

Use the same logical ID across repository hosts, for example
`ragbaz-repo-rebsync`. Product pages, source repositories, schema resources and
release files each have distinct URLs. GitHub is currently authoritative for
the Forge mirror workflow. During the transition to Forgejo authority, move
one repository at a time and record its authoritative ref and commit before
switching the mirror direction. Preserve its logical product ID and public
canonical page.

## Publication design

1. Give each product a self-canonical page with useful server-rendered HTML.
   Include supported platforms, release channels, installation and the first
   operation a user can actually complete. For Rebekah Sync, keep the Android
   app, Linux CLI and their versions explicit. Describe verified peer exchange
   and encrypted S3 recovery, and date the milestone status separately.
2. Generate Schema.org JSON-LD from the same public facts. Give each app or
   program a stable `@id`. Use `SoftwareApplication` for installable software
   and `WebApplication` for hosted browser applications. Use microformats2 for
   release posts where feed readers consume them. Add a SKOS capability
   vocabulary when several repositories need to reference terms such as
   `ops.preservation` by URL.
3. Give every released schema a dereferenceable HTTPS URL and stable `$id`.
   Keep the schema document's `$schema` set to its JSON Schema dialect and
   resolve external `$ref` values. Keep the existing record discriminant for
   older consumers. Link an instance response to the actual schema with a
   `describedby` HTTP link. Retain older published schema revisions for
   validation and link to plain-language field documentation.
4. Publish a root sitemap that includes the public product and download
   pages and incorporates the existing docs sitemap. Use a short
   `llms.txt` as a reading map to public Markdown guides, canonical pages,
   the catalogue, and schemas. Provide an Atom release feed. Update
   sitemap dates, feed entries, and IndexNow notifications when the
   underlying public content changes.
5. Review the effective robots directives and CDN behavior on each public
   hostname. Decide search, use in AI answers, and training preferences
   separately. Keep staff routes, account data, private repositories and
   preview URLs out of public inventories and behind their existing access
   controls.

[Google AI search guidance](https://developers.google.com/search/docs/appearance/ai-features) ·
[Sitemaps](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap) ·
[llms.txt proposal](https://llmstxt.org/) ·
[JSON Schema resource identifiers](https://json-schema.org/understanding-json-schema/structuring) ·
[Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html) ·
[SKOS](https://www.w3.org/TR/skos-reference/) ·
[IndexNow](https://www.indexnow.org/documentation)

[OpenAI crawlers](https://developers.openai.com/api/docs/bots) ·
[Anthropic crawlers](https://privacy.claude.com/en/articles/8896518-does-anthropic-crawl-data-from-the-web-and-how-can-site-owners-block-the-crawler) ·
[Cloudflare content signals](https://developers.cloudflare.com/bots/additional-configurations/managed-robots-txt/)

## Delivery sequence

| Stage | Work | Evidence to retain |
|---|---|---|
| 1. Offline preflight | Exercise public sitemap traversal, `llms.txt` links, canonical HTML, software JSON-LD, and published schema IDs against an explicit URL inventory | Machine-readable report tied to the run, file digests, and valid and invalid fixture tests |
| 2. Wire the producer | Have the website build produce the HTML, JSON-LD, Markdown, sitemap and feed from one approved catalogue snapshot. Supply the preflight with the rendered files and operator-approved inventory | Exact source revisions, schema IDs, hashes and canonical URLs. A failing gate blocks promotion |
| 3. Qualify both CI providers | Compare GitHub and authorized Forgejo runs for the same commit, verify retained output bytes in GitHub artifacts and RustFS, and compare the Zot layer when available | Provider run IDs, source commit, `ragbaz.ci.outputs/1` manifest, optional OCI digest, explicit unavailable status when observations are missing |
| 4. Publish and monitor | Add a release event hook that queues the exact revision and deduplicates repeated deliveries. Run deployment on the authorized runner, verify the live routes, and only then notify indexes and feed readers | Public status and content checks, deployed revision, redirect and rollback checks, live crawl observations |

Keep the hook's inputs to repository, source revision and approved publication
intent. A delivery is a request to check that revision. Validation, named
publication approval, and deployment evidence belong to their respective
jobs. The importer stays idempotent on a repeated revision or delivery.

The existing Forge job and output work has its own integration branches.
Use the documented runner commands on the authorized host and reconcile
against the colocated outputs and snapshot work before changing those
interfaces. A passing fixture is evidence about the checker itself.

[Host observations](https://github.com/tabenius/artifacts/pull/13) ·
[Local CI and RustFS/Zot outputs](https://github.com/tabenius/artifacts/pull/14) ·
[Local OpenCode handoff](OPENCODE-DISCOVERY-HANDOFF.md)

## Acceptance probes

- The only URLs in a public sitemap or `llms.txt` are already approved for
  that publication. An omitted or withdrawn page disappears on regeneration.
- The HTML canonical URL, software identity, links, visible versions and
  structured data describe the same release. The product page explains what
  a person can do offline and what requires a network or account.
- The schema URL returns JSON Schema. Its identity matches its URL, and an
  instance advertises it through `Link: …; rel="describedby"`.
- Direct release links resolve, bytes match the listed SHA-256, and APT and
  F-Droid repository metadata verify with the documented trust material.
- A fresh search-enabled chat can cite the right installation or feature
  page for real questions. Sample answers and citations can be recorded with
  model and date when checking coverage over time.
