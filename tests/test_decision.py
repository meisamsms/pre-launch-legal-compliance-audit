import json
import unittest

from fixtures import ROOT, check, closed, complete, evidence, item
from changes import compare
from decision import assess, public_reference
from privacy import redact
from record import load, target_id

READY, WAIT, STOP, COND = "READY", "INSUFFICIENT_EVIDENCE", "NOT_READY", "READY_WITH_CONDITIONS"


class Regression(unittest.TestCase):
    def setUp(self):
        self.r = complete()

    def expect(self, verdict, valid=True):
        result = assess(self.r)
        self.assertEqual(result["decision"], verdict, result)
        self.assertEqual(result["record_valid"], valid, result)
        return result

    def test_01_optional(self):
        item(self.r)
        self.expect(READY)

    def test_02_scheduled_optional(self):
        item(self.r).update(owner="UX lead", follow_up="2027-01-05")
        self.expect(READY)

    def test_03_unassigned_condition(self):
        item(self.r, "CONDITION").update(follow_up="2027-01-05")
        self.expect(WAIT)

    def test_04_scheduled_condition(self):
        item(self.r, "CONDITION").update(owner="UX lead", follow_up="2027-01-05")
        self.expect(COND)

    def test_05_fix_without_replay(self):
        item(self.r, "BLOCKER", "POS-01", "HIGH").update(remediation="FIXED_NOT_VERIFIED")
        self.expect(STOP)

    def test_06_known_blocker_wins(self):
        self.r = load(ROOT / "examples/pos.json")
        result = self.expect(STOP)
        self.assertIn("TARGET_UNKNOWN", result["gaps"])
        self.assertIn("OPEN:F-025", result["blockers"])

    def test_07_limited(self):
        self.r["scope"] = "LIMITED"
        self.r["gaps"] = ["Screenshot only. No checkout observations."]
        self.expect(WAIT)

    def test_08_channel_failure(self):
        self.r["checks"].append(dict(id="B15@mobile", scope="Mobile", status="FAIL",
                                     reason="Calendar keyboard trap", evidence=["E-B15@mobile"]))
        evidence(self.r, "E-B15@mobile", "B15@mobile", result="FAIL")
        item(self.r, "BLOCKER", "B15@mobile", "HIGH")
        self.expect(STOP)

    def test_09_scoped_coverage(self):
        self.r["checks"].append(dict(id="B10@uk", scope="UK", status="PASS",
                                     reason="View checked", evidence=["E-uk"]))
        evidence(self.r, "E-uk", "B10@uk")
        c = self.expect(READY)["coverage"]
        self.assertEqual((c["baseline_unique"], c["baseline_rows"], c["scoped_rows"]), (20, 21, 46))

    def test_10_optional_approval(self):
        self.r["approvals"] = [dict(id="A", kind="EDIT", state="PENDING", role="UX",
                                    subject="Optional copy edit", evidence=[])]
        item(self.r).update(approval_ids=["A"])
        self.expect(READY)

    def test_11_vendor_drift(self):
        self.r["target"]["vendors"] = "v2"
        result = self.expect(WAIT, False)
        self.assertIn("TARGET_CHANGED", result["gaps"])
        self.r["context"] = target_id(self.r["target"])
        self.expect(WAIT, False)

    def test_12_no_contact_leak(self):
        data = {"text": "Contact guest@example.org. session_token=secret123",
                "nested": [{"sessionToken": "raw-value", "Cookie": "private"}]}
        safe = json.dumps(redact(data))
        for raw in ("guest@", "secret123", "raw-value", "private"):
            self.assertNotIn(raw, safe)

    def test_13_guidance_cannot_prove_conflict(self):
        f = item(self.r, "BLOCKER")
        f.update(title="Quoted price differs", claim="CONFIRMED_CONFLICT", rule_ids=["R-1"])
        self.assertIn("UNSUPPORTED_CONFLICT:F-1", self.expect(STOP, False)["errors"])
        f["claim"] = "OBSERVATION"
        self.expect(STOP)

    def test_14_missing_delivery(self):
        check(self.r, "CONTRACT-01").update(status="PARTIAL", reason="Signed V3 and template V4 only")
        self.assertIn("UNVERIFIED:CONTRACT-01", self.expect(WAIT)["gaps"])

    def test_15_unsupported_pass(self):
        check(self.r, "B03")["evidence"] = []
        self.assertIn("UNSUPPORTED_PASS:B03", self.expect(WAIT, False)["errors"])

    def test_unknown_approval(self):
        self.r["approvals"] = [dict(id="A", kind="RELEASE", state="UNKNOWN",
                                    role="CEO", subject="Launch", evidence=[])]
        self.expect(WAIT)
        self.r["approvals"][0]["state"] = "PENDING"
        self.expect(STOP)
        self.r["approvals"][0].update(state="GRANTED", evidence=["E-B10"])
        self.expect(WAIT, False)
        receipt = evidence(self.r, "AP", "B10", "OWNER", "GRANTED")
        receipt["grant"] = dict(id="A", kind="RELEASE", role="CEO", subject="Launch")
        self.r["approvals"][0].update(evidence=["AP"])
        self.expect(READY)

    def test_negative_evidence_for_pass(self):
        self.r["evidence"][0]["result"] = "FAIL"
        self.expect(WAIT, False)

    def test_high_closed(self):
        closed(self.r)
        self.expect(READY)

    def test_negative_retest(self):
        closed(self.r)
        self.r["evidence"][-2]["result"] = "FAIL"
        self.expect(STOP, False)

    def test_no_self_approval(self):
        closed(self.r)
        self.r["evidence"][-1]["actor"] = " ENGINEER "
        self.expect(STOP, False)

    def test_earlier_retest(self):
        closed(self.r)
        self.r["evidence"][-2]["date"] = "2026-12-01"
        self.expect(STOP, False)

    def test_incomplete_independent_review(self):
        closed(self.r)["retest"] = ["RETRY"]
        self.expect(STOP, False)

    def test_unverified_fix_cannot_close(self):
        closed(self.r)["remediation"] = "FIXED_NOT_VERIFIED"
        self.expect(STOP)

    def test_invalid_dates(self):
        self.r["as_of"] = "2026-02-29"
        self.expect(WAIT, False)

    def test_overdue(self):
        item(self.r, "CONDITION").update(owner="QA", follow_up="2026-12-01")
        self.expect(WAIT)

    def test_high_misclassified(self):
        item(self.r, severity="CRITICAL")
        self.expect(STOP, False)

    def test_source_dates_and_proposals(self):
        rule = self.r["rules"][0]
        rule.update(category="LAW", effective="2027-12-01")
        self.expect(WAIT)
        rule.update(category="PROPOSAL")
        self.expect(WAIT, False)
        rule.update(category="GUIDANCE", review_by="2026-12-02")
        self.expect(WAIT)

    def test_citation_metadata(self):
        for url in ("http://example.org", "https://127.0.0.1", "https://user@example.org/",
                    "https://localhost", "https://test.invalid", "https://ex ample.org", "ftp://a.b"):
            self.assertFalse(public_reference(url))
        self.assertTrue(public_reference("https://www.ftc.gov/"))
        self.r["rules"][0]["url"] = None
        self.expect(WAIT, False)

    def test_unverified_reference(self):
        self.r["rules"][0]["verified"] = False
        self.expect(WAIT)

    def test_modules_mandatory(self):
        self.r["checks"].pop()
        self.r["evidence"].pop()
        self.expect(WAIT)

    def test_no_false_exclusion(self):
        check(self.r, "B01").update(status="EXCLUDED", evidence=[])
        self.expect(WAIT, False)
        evidence(self.r, "O", "B01", "OWNER", "EXCLUDED")
        check(self.r, "B01").update(evidence=["O"])
        self.expect(READY)

    def test_exclusion_contradicts_rule(self):
        check(self.r, "B10").update(status="EXCLUDED", evidence=["O"])
        evidence(self.r, "O", "B10", "OWNER", "EXCLUDED")
        self.expect(WAIT, False)

    def test_invalid_foreign_keys(self):
        item(self.r).update(evidence=["NONEXISTENT"], approval_ids=["XX"])
        self.expect(WAIT, False)

    def test_duplicate_id(self):
        self.r["checks"].append(self.r["checks"][0].copy())
        self.expect(WAIT, False)

    def test_untracked_fail(self):
        self.r["checks"][0]["status"] = "FAIL"
        self.r["evidence"][0]["result"] = "FAIL"
        self.expect(WAIT, False)

    def test_no_manual_decision_override(self):
        self.r["decision"] = "READY"
        self.expect(WAIT, False)

    def test_source_drift(self):
        self.r["rules"][0]["revision"] = "2"
        delta = compare(complete(), self.r)
        self.assertEqual(delta["reassess"], ["B10"])
        self.assertTrue(delta["reconcile_before_reuse"])

    def test_lost_finding(self):
        item(self.r, "BLOCKER")
        delta = compare(self.r, complete())
        self.assertEqual(delta["missing_open_findings"], ["F-1"])
        self.assertTrue(delta["reconcile_before_reuse"])

    def test_removed_required_approval(self):
        self.r["approvals"] = [dict(id="A", kind="RELEASE", state="PENDING",
                                    subject="Launch", role="QA", evidence=[])]
        diff = compare(self.r, complete())
        self.assertEqual(diff["missing_release_approvals"], ["A"])
        self.assertTrue(diff["reconcile_before_reuse"])

    def test_older_review_than_retest(self):
        closed(self.r)
        self.r["evidence"][-1]["date"] = "2026-12-22"
        self.expect(STOP, False)

    def test_missing_counsel_after_fix(self):
        closed(self.r)["legal_review"] = "REQUIRED"
        self.expect(WAIT)

    def test_no_evidence_from_other_control(self):
        check(self.r, "B15")["evidence"] = ["E-B16"]
        self.expect(WAIT, False)

    def test_exhaustive_optional_and_condition_table(self):
        for effect in ("OPTIONAL", "CONDITION"):
            for owner in (None, "TBD", "Operations lead"):
                for day in (None, "2026-10-02", "2026-12-23", "2027-01-05"):
                    self.r = complete()
                    item(self.r, effect).update(owner=owner, follow_up=day)
                    expected = READY if effect == "OPTIONAL" else (
                        COND if owner == "Operations lead" and day and day >= self.r["as_of"] else WAIT)
                    with self.subTest(effect=effect, owner=owner, day=day):
                        self.expect(expected)
