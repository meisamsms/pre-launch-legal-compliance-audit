import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from fixtures import ROOT, complete, item
from privacy import redact
from record import SCHEMA, load, shape


class CommandLine(unittest.TestCase):
    def command(self, script, *args, code=0):
        process = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts" / (script + ".py")), *map(str, args)],
            text=True, capture_output=True, timeout=20, check=False)
        self.assertEqual(process.returncode, code, process.stdout + process.stderr)
        return json.loads(process.stdout or process.stderr)

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "test audit.json"
        self.r = complete()
        self.save()

    def save(self):
        self.path.write_text(json.dumps(self.r), encoding="utf-8")

    def test_commands(self):
        before = self.path.read_bytes()
        for tool in ["validate-report", "validate-evidence", "verify-references", "release-gate"]:
            self.assertEqual(self.command(tool, self.path, "--first-review")["decision"], "READY")
        self.assertEqual(self.command("target-id", self.path)["context"], self.r["context"])
        self.assertEqual(self.command("check-coverage", self.path)["coverage"]["module_unique"], 25)
        self.assertFalse(self.command("compare-audits", self.path, self.path)["reconcile_before_reuse"])
        self.assertEqual(before, self.path.read_bytes())

    def test_release_codes(self):
        self.command("release-gate", ROOT / "examples/pos.json", code=1)
        self.command("release-gate", ROOT / "assets/templates/audit.json", code=2)
        item(self.r, "CONDITION").update(owner="Lead", follow_up="2026-12-31")
        self.save()
        self.command("release-gate", self.path, "--first-review", code=3)

    def test_package(self):
        self.assertTrue(self.command("validate-skill")["valid"])

    def test_compare(self):
        d = self.command("compare-audits", self.path, ROOT / "examples/pos.json", code=2)
        self.assertIn("vendors", d["target_fields_changed"])

    def test_redact(self):
        data = self.command("redact-sensitive-data", ROOT / "evals/minimized-log.json")
        self.assertIn("[EMAIL]", data["details"])
        self.assertEqual(data["sessionToken"], "[REDACTED]")
        self.assertEqual(data["request"]["Cookie"], "[REDACTED]")

    def test_redact_patterns(self):
        for s in ["Bearer abc_xyz", "guest@invalid.example", "123-45-6789",
                  "4111 1111 1111 1111", "+1 501-555-0100", "https://example.org/?ticket=abc",
                  "https://guest:pw@example.org", "Authorization: sample"]:
            self.assertNotIn(s, redact(s))

    def test_unreadable_no_echo(self):
        for value in ['{"id":"secret123","id":"test"}', '{"x":NaN}', '{"secret123":']:
            self.path.write_text(value, encoding="utf-8")
            result = self.command("release-gate", self.path, code=2)
            self.assertNotIn("secret123", str(result))
            self.assertIn("error", result)

    def test_no_metric_for_invalid_input(self):
        self.path.write_text("[]", encoding="utf-8")
        data = self.command("validate-report", self.path, code=2)
        self.assertFalse(data["record_valid"])

    def test_validator_failures(self):
        self.r["rules"][0]["verified"] = False
        self.r["checks"][1]["status"] = "UNKNOWN"
        self.save()
        for cmd in ("verify-references", "validate-evidence"):
            self.command(cmd, self.path, code=2)

    def test_schema_keyword_coverage(self):
        def walk(node):
            allowed = {"$schema", "title", "$defs", "$ref", "enum", "const", "type", "format",
                       "pattern", "anyOf", "properties", "additionalProperties", "required",
                       "items", "minItems", "uniqueItems", "minLength"}
            self.assertFalse(node.keys() - allowed)
            for field in ("$defs", "properties"):
                for child in node.get(field, {}).values():
                    walk(child)
            for child in node.get("anyOf", []):
                walk(child)
            if "items" in node:
                walk(node["items"])
        walk(SCHEMA)
        self.assertEqual(shape(load(ROOT / "examples/pos.json")), [])

    def test_private_renderer(self):
        item(self.r).update(title="Contact guest@example.org", impact="<b>Sample</b>")
        self.save()
        p = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/render-report.py"),
                            str(self.path), "--first-review"], check=True, capture_output=True, timeout=15)
        output = p.stdout.decode("utf-8")
        self.assertIn("**READY**", output)
        self.assertNotIn("guest@example.org", output)
        self.assertNotIn("<b>", output)
        self.assertIn("F-1", output)

    def test_invalid_render_rejected(self):
        self.r["checks"][0]["evidence"] = []
        self.save()
        p = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/render-report.py"),
                            str(self.path)], capture_output=True, timeout=15)
        self.assertEqual(p.returncode, 2)
        self.assertFalse(p.stdout)

    def test_initial_history_must_be_confirmed(self):
        verdict = self.command("release-gate", self.path, code=2)
        self.assertIn("CONFIRM_FIRST_REVIEW", verdict["gaps"])
        self.command("release-gate", self.path, "--first-review")
        verdict = self.command("release-gate", self.path, "--previous", self.path, code=2)
        self.assertFalse(verdict["decision"].startswith("READY"))

    def test_cli_followup_and_downgrade(self):
        old = self.path.parent / "old.json"
        new = self.path
        f = item(self.r, "BLOCKER", "POS-01", "HIGH")
        old.write_text(json.dumps(self.r), encoding="utf-8")
        self.r.update(self.command("audit-id", old))
        f.update(effect="OPTIONAL", severity="LOW")
        self.save()
        self.command("release-gate", new, code=2)
        self.command("release-gate", new, "--first-review", code=2)
        self.command("release-gate", new, "--previous", old, code=1)
        delta = self.command("compare-audits", old, new, code=2)
        self.assertEqual(delta["risk_reductions"], ["F-1"])
        self.assertEqual(delta["current_record_decision"], "NOT_READY")
        result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/render-report.py"),
                                 str(new), "--previous", str(old)], capture_output=True, timeout=15)
        self.assertIn(b"**NOT_READY**", result.stdout)
        self.assertIn(b"UNAPPROVED_DOWNGRADE", result.stdout)

    def test_incompatible_prior_record(self):
        self.r["schema_version"] = "2.0"
        self.save()
        result = self.command("release-gate", self.path, "--first-review", code=2)
        self.assertFalse(result["record_valid"])

    def test_reference_checker_requires_market_support(self):
        self.r["rules"][0]["jurisdiction"] = "Unrelated scope"
        self.save()
        result = self.command("verify-references", self.path, "--first-review", code=2)
        self.assertIn("UNREVIEWED_MARKET:1", result["gaps"])
