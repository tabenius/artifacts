import copy
import http.client
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from unittest.mock import patch
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
import attention
import common
import forge
import metrics
import upstream


class OperationsTests(unittest.TestCase):
    def test_completion_tracks_real_ci_parser(self):
        self.assertIn("verify", forge.candidates(["ci", "v"]))
        self.assertIn("--commit", forge.candidates(["ci", "observe", "tabenius/artifacts", "--c"]))
        self.assertEqual(["local"], forge.candidates(["ci", "placement", "set", "tabenius/artifacts", "l"]))
        self.assertIn("processes", forge.candidates(["metrics", "graph", "--scope", "p"]))
        self.assertIn("mono", forge.candidates(["--theme", "m"]))

    def test_rate_resets_are_unknown(self):
        self.assertIsNone(metrics.rate(5, None, 10))
        self.assertIsNone(metrics.rate(5, 6, 10))
        self.assertIsNone(metrics.rate(5, 4, 0))
        self.assertEqual(metrics.rate(10, 4, 2), 3)

    def test_private_atomic_cache_and_offline_no_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "upstream.json"
            common.atomic_json(path, {"observed_at": "2020-01-01T00:00:00+00:00", "projects": []})
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            with patch.object(upstream, "STATE", Path(tmp)), patch.object(upstream, "get", side_effect=AssertionError("network")):
                report = upstream.report(False)
            self.assertTrue(report["stale"])
            self.assertEqual(report["mode"], "offline")

    def test_partial_http_reply_does_not_abort_watch(self):
        config = {"project": "test", "web": "https://example.test", "api": "https://example.test/api"}
        with patch.object(upstream, "get", side_effect=http.client.IncompleteRead(b"")):
            out = upstream.collect_one(config)
        self.assertEqual(len(out["queries"]), 3)
        self.assertTrue(all(q["availability"] == "unavailable" for q in out["queries"]))
        self.assertEqual(out["candidates"], [])

    def test_failed_refresh_preserves_last_good_identity_and_time(self):
        project = {"project": "test", "observed_at": "2020-01-01T00:00:00+00:00",
                   "source": "https://example.test", "queries": [
                       {"kind": "releases", "availability": "available"}],
                   "candidates": [{"kind": "releases", "name": "v1", "channel": "stable", "commit": None}]}
        failed = {"project": "test", "observed_at": common.now(), "source": project["source"],
                  "queries": [{"kind": "releases", "availability": "unavailable"}], "candidates": []}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "sources.json"
            config.write_text('[{"project":"test"}]')
            common.atomic_json(root / "upstream.json", {"observed_at": project["observed_at"], "projects": [project]})
            with patch.object(upstream, "STATE", root), patch.object(upstream, "CONFIG", config), \
                 patch.object(upstream, "collect_one", side_effect=lambda _: copy.deepcopy(failed)):
                for _ in range(2):
                    result = upstream.report(True)
                    candidate = result["projects"][0]["candidates"][0]
                    self.assertEqual(candidate["name"], "v1")
                    self.assertEqual(candidate["observed_at"], project["observed_at"])
                    self.assertTrue(candidate["cached"])
                    self.assertTrue(result["stale"])
                    self.assertTrue(result["partial"])
                self.assertTrue(upstream.report(False)["stale"])

    def test_read_retry_is_bounded_and_can_recover(self):
        with patch.object(upstream, "get", side_effect=[OSError(), []]) as call:
            self.assertEqual(upstream.read_with_retry("https://example.test"), ([], 2))
            self.assertEqual(call.call_count, 2)

    def test_channels_do_not_promote_candidates(self):
        for value, expected in [("v1.0.0-beta.2", "beta"), ("v2-rc1", "rc"),
                                ("nightly", "canary"), ("staging", "staging")]:
            self.assertEqual(upstream.channel(value), expected)
        self.assertEqual(upstream.channel("v2.0", True), "prerelease")
        self.assertEqual(upstream.channel("v2.0"), "stable")

    def test_schema_refuses_scope_escalation_and_dangling_refs(self):
        value = json.loads((common.ROOT / "Forge/contracts/fleet-inventory.example.json").read_text())
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "inventory.json"
            path.write_text(json.dumps(value))
            self.assertTrue(forge.validate_ontology(path)["valid"])
            altered = copy.deepcopy(value)
            del altered["entities"][3]["host_uid"]
            path.write_text(json.dumps(altered))
            with self.assertRaises(ValueError):
                forge.validate_ontology(path)
            altered = copy.deepcopy(value)
            altered["entities"][4]["scope"] = "machine:example"
            path.write_text(json.dumps(altered))
            with self.assertRaises(ValueError):
                forge.validate_ontology(path)
            altered = copy.deepcopy(value)
            altered["entities"][4]["principal"] = "missing"
            path.write_text(json.dumps(altered))
            with self.assertRaises(ValueError):
                forge.validate_ontology(path)

    def test_remote_engine_refused_for_local_proc(self):
        with patch.dict(os.environ, {"DOCKER_HOST": "tcp://example.test:2375"}):
            with self.assertRaises(ValueError):
                metrics.endpoint()

    def test_metrics_identity_reset_and_missing_network(self):
        container = {"Id": "c1", "Names": ["/forge-test"], "State": "running"}
        def fake_api(path, sock):
            if "/stats?" in path:
                return {"cpu_stats": {"cpu_usage": {"total_usage": 20_000_000_000}},
                        "memory_stats": {"usage": 1234}}
            return {"Titles": ["PID"], "Processes": []}
        with tempfile.TemporaryDirectory() as tmp, patch.object(metrics, "endpoint", return_value="/test"), \
             patch.object(metrics, "inventory", return_value=[container]), patch.object(metrics, "api", side_effect=fake_api):
            path = Path(tmp) / "metrics.sqlite3"
            with patch.object(metrics.time, "time", return_value=100):
                a = metrics.sample(path)
            with patch.object(metrics.time, "time", return_value=102):
                b = metrics.sample(path)
            self.assertIsNone(a["containers"][0]["cpu_percent"])
            self.assertEqual(b["containers"][0]["cpu_percent"], 0)
            self.assertIsNone(b["containers"][0]["rx_bytes_per_second"])
            self.assertEqual(len(metrics.history(db_path=path)), 2)

    def test_graph_escapes_labels_and_preserves_no_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "graph.svg"
            metrics.graph(path, [])
            ET.parse(path)
            self.assertIn("Insufficient history", path.read_text())
            rows = [{"timestamp": 1, "observed_at": "one",
                     "containers": [{"name": "<test>", "memory_bytes": 100}]}]
            metrics.graph(path, rows)
            ET.parse(path)
            self.assertIn("&lt;test&gt;", path.read_text())

    def test_attention_item_refuses_unknown_severity_and_bounds_text(self):
        with self.assertRaises(ValueError):
            attention.item("catastrophe", "k", "t")
        with self.assertRaises(ValueError):
            attention.item("info", "k", "")
        entry = attention.item("degraded", "site-unavailable", "x" * 500,
                               why="w" * 900, source="https://example.test/")
        self.assertEqual(len(entry["title"]), 200)
        self.assertEqual(len(entry["why"]), 400)
        self.assertEqual(entry["severity"], "degraded")

    def test_attention_is_never_all_clear_without_every_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            attention.SEEN = Path(tmp) / "attention.json"
            doc = attention.check(probe_impl=lambda url: (True, "HTTP 200"),
                                  runtime=[], records=[], persist=False, include_sites=False)
        self.assertFalse(doc["complete"])
        self.assertEqual(doc["sources"][0]["reason"], "skipped")
        self.assertEqual(doc["items"], [])
        self.assertIn("not an all-clear", "\n".join(common.human_lines(doc, "attention")))

    def test_attention_reports_a_down_site_and_keeps_first_seen(self):
        with tempfile.TemporaryDirectory() as tmp:
            attention.SEEN = Path(tmp) / "attention.json"
            attention.SITES = Path(tmp) / "sites.json"
            attention.SITES.write_text(json.dumps([
                {"id": "a", "url": "https://a.test/", "title": "A"},
                {"id": "b", "url": "https://b.test/", "title": "B"}]))
            down = lambda url: (False, "HTTP 523")
            first = attention.check(probe_impl=down, runtime=[], records=[])
            self.assertEqual(first["complete"], True)
            self.assertEqual(first["new_since_last_visit"], 2)
            self.assertEqual([i["kind"] for i in first["items"]], ["site-unavailable"] * 2)
            self.assertTrue(all(i["severity"] == "action-required" for i in first["items"]))
            second = attention.check(probe_impl=down, runtime=[], records=[])
            self.assertEqual(second["new_since_last_visit"], 0)
            self.assertEqual([i["first_seen"] for i in second["items"]],
                             [i["first_seen"] for i in first["items"]])

    def test_credentials_warn_from_metadata_alone(self):
        at = datetime(2026, 12, 3, tzinfo=timezone.utc)
        records = [
            {"id": "soon", "name": "Cloudflare token", "owner": "fleet",
             "expires_at": "2026-12-08T00:00:00+00:00", "warn_days": 14},
            {"id": "gone", "owner": "fleet", "expires_at": "2026-11-01T00:00:00+00:00"},
            {"id": "quiet", "owner": "fleet", "expires_at": "2027-06-01T00:00:00+00:00"},
            {"id": "revoked", "owner": "fleet", "expires_at": "2027-06-01T00:00:00+00:00",
             "revoked_at": "2026-11-20T00:00:00+00:00"},
            {"id": "bare", "owner": "fleet"},
        ]
        items, source = attention.credential_items(records, at=at)
        by_id = {i["id"]: i for i in items}
        self.assertEqual(source["checked"], 5)
        self.assertEqual(by_id["credential-soon"]["severity"], "degraded")
        self.assertIn("5 days", by_id["credential-soon"]["title"])
        self.assertEqual(by_id["credential-gone"]["severity"], "action-required")
        self.assertEqual(by_id["credential-revoked"]["severity"], "action-required")
        self.assertEqual(by_id["credential-bare"]["severity"], "degraded")
        self.assertNotIn("credential-quiet", by_id)
        self.assertNotIn("token\"]", json.dumps(items))

    def test_credential_metadata_refuses_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            attention.CREDENTIALS = Path(tmp) / "credentials.json"
            with self.assertRaises(ValueError):
                attention.record_credential({"id": "cf", "owner": "fleet", "purpose": "deploy",
                                             "token": "do-not-store"})
            with self.assertRaises(ValueError):
                attention.record_credential({"id": "cf", "owner": "fleet", "purpose": "deploy",
                                             "Secret": "x"})
            saved = attention.record_credential({"id": "cf", "owner": "fleet", "purpose": "deploy",
                                                 "location": "openbao:secret/data/cloudflare",
                                                 "expires_at": "2027-01-01"})
            self.assertEqual(saved["expires_at"], "2027-01-01T00:00:00+00:00")
            self.assertEqual(attention.CREDENTIALS.stat().st_mode & 0o777, 0o600)
            self.assertNotIn("do-not-store", attention.CREDENTIALS.read_text())
            self.assertEqual(attention.revoke_credential("cf")["revoked_at"] is not None, True)

    def test_service_items_ignore_one_shot_success_but_flag_real_failures(self):
        runtime = [
            {"service": "forgejo", "state": "running", "status": "Up 3 hours (healthy)"},
            {"service": "register", "state": "exited", "status": "Exited (0) 2 hours ago"},
            {"service": "runner", "state": "exited", "status": "Exited (2) 1 hour ago"},
            {"service": "mirror", "state": "paused", "status": "Up 1 hour (Paused)"},
        ]
        items, source = attention.service_items(runtime)
        self.assertEqual(source["checked"], 4)
        by_title = {i["title"]: i for i in items}
        self.assertEqual(by_title["runner is exited (exit 2)"]["severity"], "action-required")
        self.assertEqual(by_title["mirror is paused"]["severity"], "degraded")
        self.assertNotIn("forgejo is running", by_title)
        self.assertFalse(any("register" in i["id"] for i in items))

    def test_json_and_mono_have_no_escape_codes(self):
        script = str(common.ROOT / "Forge/ops/forge.py")
        env = {**os.environ, "FORCE_COLOR": "1", "TERM": "xterm-256color"}
        raw = subprocess.check_output([sys.executable, script, "--json", "capabilities"], env=env)
        self.assertNotIn(b"\x1b", raw)
        self.assertEqual(len(json.loads(raw)["commands"]), 5)
        raw = subprocess.check_output([sys.executable, script, "ci", "--help"], env=env)
        self.assertIn(b"placement", raw)
        raw = subprocess.check_output([sys.executable, script, "--theme", "mono", "capabilities"], env=env)
        self.assertNotIn(b"\x1b", raw)


if __name__ == "__main__":
    unittest.main()
