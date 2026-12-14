"""Tests for install.py's pure parts and its dry run (no root, no changes)."""

import contextlib
import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import install  # noqa: E402


def family_of(text):
    found = install.detect_family(install.parse_os_release(text))
    return found.name if found else None


class Distributions(unittest.TestCase):
    def test_major_families(self):
        cases = {
            'ID=ubuntu\nID_LIKE=debian\nVERSION_ID="26.04"': "debian",
            "ID=debian": "debian",
            "ID=kali\nID_LIKE=debian": "debian",
            "ID=linuxmint\nID_LIKE=\"ubuntu debian\"": "debian",
            "ID=fedora": "fedora",
            'ID="rocky"\nID_LIKE="rhel centos fedora"': "fedora",
            'ID="almalinux"\nID_LIKE="rhel centos fedora"': "fedora",
            'ID="opensuse-tumbleweed"\nID_LIKE="opensuse suse"': "suse",
            'ID="sles"\nID_LIKE="suse"': "suse",
            "ID=arch": "arch",
            "ID=endeavouros\nID_LIKE=arch": "arch",
            "ID=somethingnew\nID_LIKE=fedora": "fedora",
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(family_of(text), expected)

    def test_unknown_distribution_is_refused(self):
        self.assertIsNone(family_of("ID=alpine"))
        self.assertIsNone(family_of("ID=nixos"))
        self.assertIsNone(family_of(""))

    def test_every_family_installs_podman_and_offers_compose(self):
        for family in install.FAMILIES.values():
            self.assertIn("podman", family.packages)
            self.assertTrue(family.compose)


class SubordinateIds(unittest.TestCase):
    def test_next_range_is_above_every_existing_one(self):
        text = "xyzzy:100000:65536\nother:300000:65536\n"
        self.assertEqual(install.next_subid_range(text), 365536)

    def test_empty_and_malformed_files(self):
        self.assertEqual(install.next_subid_range(""), install.SUBID_MIN)
        self.assertEqual(install.next_subid_range("junk\nx:y:z\n"), install.SUBID_MIN)

    def test_has_subids_matches_whole_names(self):
        text = "rbq-astrid-old:100000:65536\n"
        self.assertFalse(install.has_subids(text, "rbq-astrid"))
        self.assertTrue(install.has_subids(text, "rbq-astrid-old"))


class Configuration(unittest.TestCase):
    def test_set_env_lines_replaces_and_keeps(self):
        text = "# comment\nFORGE_DOMAIN=x\nRUNNER_MEMORY=12g\n"
        out = install.set_env_lines(text, {"RUNNER_MEMORY": "1536m", "AKKA_IMAGE": "img"})
        self.assertIn("# comment\nFORGE_DOMAIN=x\n", out)
        self.assertEqual(out.count("RUNNER_MEMORY="), 1)
        self.assertIn("RUNNER_MEMORY=1536m\n", out)
        self.assertIn("AKKA_IMAGE=img\n", out)

    def test_suffix_from_host_name(self):
        self.assertEqual(install.default_suffix("Astrid"), "astrid")
        self.assertEqual(install.default_suffix("kali-1.lan"), "kali-1")
        self.assertEqual(install.default_suffix("my_box"), "my-box")

    def test_sizes_follow_memory(self):
        small = install.sizes_for(3 * 2**30)
        self.assertEqual((small.runner, small.rebekah, small.runner_capacity), ("1536m", "1536m", 1))
        self.assertEqual(install.sizes_for(64 * 2**30).runner, "12g")
        meminfo = "MemTotal:        3930112 kB\nMemFree: 1 kB\n"
        self.assertEqual(install.mem_total_bytes(meminfo), 3930112 * 1024)

    def test_compose_prefers_docker_compose_v2(self):
        plugin = "/usr/libexec/docker/cli-plugins/docker-compose"
        self.assertEqual(install.find_compose(lambda _: None, lambda p: p == plugin), [plugin])
        which = {"podman-compose": "/usr/bin/podman-compose"}.get
        self.assertEqual(install.find_compose(which, lambda _: False), ["/usr/bin/podman-compose"])
        self.assertIsNone(install.find_compose(lambda _: None, lambda _: False))

    def test_forge_unit_uses_the_podman_socket(self):
        unit = install.forge_unit(Path("/home/forge-x/artifacts/Forge"), ["/usr/bin/docker-compose"])
        self.assertIn("DOCKER_HOST=unix://%t/podman/podman.sock", unit)
        self.assertIn("ExecStart=/usr/bin/docker-compose up -d", unit)
        self.assertIn("WorkingDirectory=/home/forge-x/artifacts/Forge", unit)


class RbqSources(unittest.TestCase):
    def plan(self, family, sources, **extra):
        extra.setdefault("rbq_bin", None)
        return install.Plan(suffix="t", components=["rbq"],
                            sizes=install.sizes_for(2**33), rbq_sources=sources,
                            family=install.FAMILIES[family], **extra)

    def provide(self, plan):
        host = install.Host(dry_run=True)
        user = install.User(host, "rbq-t")
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            path = install.provide_rbq(host, plan, user)
        return path, "\n".join(host.log), out.getvalue()

    def test_parse_sources(self):
        self.assertEqual(install.parse_sources("binaries, apt,binaries"), ["binaries", "apt"])
        for bad in ("", "s3", "apt,nope"):
            with self.assertRaises(ValueError):
                install.parse_sources(bad)

    def test_parse_env_file(self):
        text = "# R2\nexport AWS_ACCESS_KEY_ID=abc\nAWS_SECRET_ACCESS_KEY='x y'\nnot a line\n"
        self.assertEqual(install.parse_env_file(text),
                         {"AWS_ACCESS_KEY_ID": "abc", "AWS_SECRET_ACCESS_KEY": "x y"})

    def test_binaries_without_config_falls_back_in_order(self):
        path, log, out = self.provide(self.plan("fedora", ["binaries", "apt", "build"]))
        self.assertEqual(path, install.RBQ_TARGET)
        self.assertIn("binaries did not work: needs --binaries-config", out)
        self.assertIn("apt did not work: the APT repository serves the Debian family only", out)
        self.assertIn("cargo build --release --locked -p rebsync-cli", log)
        self.assertIn("rbq installed from build", out)

    def test_apt_on_debian(self):
        path, log, _ = self.provide(self.plan("debian", ["apt"], rbq_version="0.1.4"))
        self.assertEqual(path, Path("/usr/bin/rbq"))
        self.assertIn("apt-get install -y -q rbq=0.1.4", log)
        self.assertIn(str(install.APT_LIST), log)

    def test_binaries_fetches_with_the_given_config(self):
        plan = self.plan("debian", ["binaries"], binaries_config=Path("/etc/rbq/binaries.toml"),
                         rbq_bin=Path("/opt/rbq-bootstrap"))
        path, log, _ = self.provide(plan)
        self.assertEqual(path, install.RBQ_TARGET)
        self.assertIn("/opt/rbq-bootstrap binaries fetch --config /etc/rbq/binaries.toml "
                      "--tool rbq --into", log)

    def test_impossible_sources_are_found_before_any_change(self):
        self.assertEqual(install.usable_sources(self.plan("arch", ["binaries", "apt", "path"])), [])
        self.assertEqual(install.usable_sources(self.plan("debian", ["binaries", "apt"])), ["apt"])
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = install.main(["--dry-run", "--components", "rbq", "--skip-packages"])
        self.assertEqual(code, 1)
        self.assertNotIn("useradd", out.getvalue())
        self.assertIn("--binaries-config", out.getvalue())

    def test_every_source_failing_is_an_error(self):
        with self.assertRaises(install.InstallError) as caught:
            self.provide(self.plan("arch", ["binaries", "apt", "path"]))
        self.assertIn("no rbq source worked", str(caught.exception))


class DryRun(unittest.TestCase):
    def test_dry_run_plans_every_component_without_changes(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = install.main(["--dry-run", "--suffix", "testhost",
                                 "--rbq-bin", "/nonexistent/rbq", "--skip-packages"])
        self.assertEqual(code, 0)
        text = out.getvalue()
        for name in ("rbq-testhost", "forge-testhost", "rebekah-testhost"):
            self.assertIn(name, text)
        self.assertIn("enable --now rbq-peer.service", text)
        self.assertIn("enable --now ragbaz-forge.service", text)
        self.assertIn("enable --now rebekah.service", text)
        self.assertIn("loginctl enable-linger forge-testhost", text)

    def test_unknown_component_is_an_error(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            install.main(["--dry-run", "--components", "rbq,nope"])


if __name__ == "__main__":
    unittest.main()
