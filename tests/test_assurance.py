"""Regression cases from the release review. Every input is synthetic."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from fixtures import ROOT, check, closed, complete, evidence, item
from changes import compare
from decision import assess
from privacy import redact
from record import target_id


def grant(r, key="A-release", kind="RELEASE", subject="Release RC7", role="Release owner",
          control="B10"):
    binding = dict(id=key, kind=kind, subject=subject, role=role)
    receipt = evidence(r, "Receipt-" + key, control, "OWNER", "GRANTED", "Owner A")
    receipt["grant"] = binding
    approval = dict(binding, state="GRANTED", evidence=[receipt["id"]])
    r["approvals"].append(approval)
    return approval, receipt


def rerun(previous):
    r = deepcopy(previous)
    r["previous_audit"] = target_id(previous)
    return r


class Evidence(unittest.TestCase):
    def setUp(self):
        self.r = complete()

    def test_D01_reverse_conflict(self):
        evidence(self.r, "late-failure", "POS-01", result="FAIL")
        result = assess(self.r)
        self.assertEqual(result["decision"], "INSUFFICIENT_EVIDENCE")
        self.assertIn("CONFLICTING_PROOF:POS-01", result["errors"])

    def test_unrelated_build_is_historical(self):
        evidence(self.r, "older", "POS-01", result="FAIL")["build"] = "RC5"
        self.assertEqual(assess(self.r)["decision"], "READY")

    def test_current_failure_requires_explicit_resolution(self):
        closed(self.r)
        fail = next(e for e in self.r["evidence"] if e["id"] == "E-POS-01")
        fail.update(build="RC7", context=self.r["context"])
        self.assertNotEqual(assess(self.r)["decision"], "READY")
        self.r["evidence"][-2]["supersedes"] = [fail["id"]]
        self.assertEqual(assess(self.r)["decision"], "READY")
        evidence(self.r, "separate", "POS-01", result="FAIL")
        self.assertNotEqual(assess(self.r)["decision"], "READY")

    def test_D02_D03_unknown_actors(self):
        f = closed(self.r)
        for name in ("UNKNOWN", "T.B.D.", "Unassigned", "N/A", "   nOne ", "To be determined"):
            with self.subTest(name=name):
                f["change_author"] = name
                self.assertEqual(assess(self.r)["decision"], "NOT_READY")
                f["change_author"] = "Engineer"
                self.r["evidence"][-1]["actor"] = name
                self.assertEqual(assess(self.r)["decision"], "NOT_READY")
                self.r["evidence"][-1]["actor"] = "Finance reviewer"

    def test_D07_reused_locator_or_unrelated_review(self):
        closed(self.r)
        reviewer = self.r["evidence"][-1]
        reviewer["locator"] = self.r["evidence"][-2]["locator"]
        self.assertEqual(assess(self.r)["decision"], "NOT_READY")
        reviewer.update(locator="review-2", reviews=["E-B15"])
        self.assertEqual(assess(self.r)["decision"], "NOT_READY")

    def test_D04_shared_edit_receipt(self):
        a, _ = grant(self.r, "A-edit", "EDIT", "Fix label", "Design lead", "B13")
        self.assertEqual(assess(self.r)["decision"], "READY")
        self.r["approvals"].append(dict(a, id="A-release", subject="Release", kind="RELEASE",
                                        role="Launch committee"))
        self.assertNotEqual(assess(self.r)["decision"], "READY")

    def test_grant_bound_to_all_fields_and_target(self):
        a, receipt = grant(self.r)
        self.assertEqual(assess(self.r)["decision"], "READY")
        for field, value in [("id", "B"), ("kind", "EDIT"), ("role", "CFO"), ("subject", "Different")]:
            old = a[field]
            a[field] = value
            self.assertNotEqual(assess(self.r)["decision"], "READY")
            a[field] = old
        receipt["context"] = "other-release"
        self.assertNotEqual(assess(self.r)["decision"], "READY")

    def test_D08_unscheduled_owner(self):
        item(self.r, "CONDITION").update(owner="Unassigned", follow_up="2027-01-01")
        self.assertEqual(assess(self.r)["decision"], "INSUFFICIENT_EVIDENCE")

    def test_D05_market_coverage(self):
        self.r["target"]["markets"] = ["Fixture", "Other"]
        self.r["context"] = target_id(self.r["target"])
        for e in self.r["evidence"]:
            e["context"] = self.r["context"]
        self.r["rules"][0]["applicability"] = "EXCLUDED"
        self.assertEqual(assess(self.r)["decision"], "INSUFFICIENT_EVIDENCE")
        self.r["rules"].append(dict(self.r["rules"][0], id="R-2", jurisdiction="National",
                                    markets=["Other"], applicability="APPLICABLE"))
        self.assertEqual(assess(self.r)["decision"], "READY")

    def test_D06_expired_source_review(self):
        self.r["rules"][0]["checked"] = "2000-01-01"
        self.assertEqual(assess(self.r)["decision"], "INSUFFICIENT_EVIDENCE")

    def test_D09_each_asserted_control_needs_authority(self):
        rule = self.r["rules"][0]
        rule.update(category="LAW", effective="2025-11-10")
        f = item(self.r, "CONDITION")
        f.update(checks=["B10","CONTRACT-01"], claim="CONFIRMED_CONFLICT",
                 evidence=["E-B10","E-CONTRACT-01"], rule_ids=["R-1"],
                 owner="QA", follow_up="2027-01-07")
        self.assertFalse(assess(self.r)["record_valid"])
        rule["checks"].append("CONTRACT-01")
        self.assertTrue(assess(self.r)["record_valid"])


class History(unittest.TestCase):
    def setUp(self):
        self.old = complete()
        item(self.old, "BLOCKER", "POS-01", "HIGH")
        self.new = rerun(self.old)
        self.new["findings"][0].update(effect="OPTIONAL", severity="LOW")

    def test_X01_downgrade(self):
        delta = compare(self.old, self.new)
        self.assertTrue(delta["reconcile_before_reuse"])
        self.assertEqual(delta["current_record_decision"], "NOT_READY")

    def test_X02_denied(self):
        a = complete()
        a["approvals"] = [dict(id="A", kind="RELEASE", state="PENDING",
                               subject="Launch", role="Owner", evidence=[])]
        b = rerun(a)
        b["approvals"][0]["state"] = "DENIED"
        self.assertTrue(compare(a, b)["reconcile_before_reuse"])

    def test_X03_scope(self):
        a = complete()
        b = rerun(a)
        b["scope"] = "LIMITED"
        self.assertTrue(compare(a, b)["reconcile_before_reuse"])

    def test_prior_required_if_linked(self):
        self.assertEqual(assess(self.new)["decision"], "INSUFFICIENT_EVIDENCE")
        self.assertNotEqual(assess(self.new, complete())["decision"], "READY")
        self.assertEqual(assess(self.new, self.old)["decision"], "NOT_READY")

    def test_missing_old_blocker_is_retained(self):
        self.new["findings"] = []
        self.assertEqual(assess(self.new, self.old)["decision"], "NOT_READY")

    def test_documented_owner_decision(self):
        f = self.new["findings"][0]
        f.update(reclassification_reason="Two receipts represent the same capture on review.",
                 approval_ids=["A-change"])
        _, receipt = grant(self.new, "A-change", "RECLASSIFY", "F-1 HIGH/BLOCKER -> LOW/OPTIONAL",
                           "Owner", "POS-01")
        self.assertEqual(assess(self.new, self.old)["decision"], "READY")
        receipt["grant"]["subject"] = "Wrong subject"
        self.assertEqual(assess(self.new, self.old)["decision"], "NOT_READY")

    def test_clean_followup(self):
        a = complete()
        self.assertEqual(assess(rerun(a), a)["decision"], "READY")


class Distribution(unittest.TestCase):
    def test_P01_P02_mask_values_in_nested_fields(self):
        data = [{"userPassword":"TEST1","clientSecret":"TEST2","privateKey":"TEST3",
                 "customerPhone":"TEST4","rawValue":4111111111111111, "count":25,
                 "ok":True, "label":"Retain me"}]
        clean = redact(data)
        self.assertNotIn("TEST", json.dumps(clean))
        self.assertNotIn("4111111111111111", json.dumps(clean))
        self.assertEqual(clean[0]["count"], 25)
        self.assertIs(clean[0]["ok"], True)
        self.assertEqual(clean[0]["label"], "Retain me")

    def test_K01_K02_missing_release_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "candidate"
            shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(".git", "__pycache__", ".venv"))
            for folder in (".github", "tests"):
                with self.subTest(folder=folder):
                    (copy / folder).rename(Path(tmp) / folder)
                    p = subprocess.run([sys.executable, "-B", str(copy / "scripts/validate-skill.py")],
                                       capture_output=True, text=True, timeout=10)
                    self.assertNotEqual(p.returncode, 0)
                    self.assertFalse(json.loads(p.stdout)["valid"])
                    (Path(tmp) / folder).rename(copy / folder)


class AdditionalCases(unittest.TestCase):
    def test_next_release_requires_review_period(self):
        r = complete()
        r["target"]["launch"] = "2027-01-01"
        r["context"] = target_id(r["target"])
        for entry in r["evidence"]:
            entry["context"] = r["context"]
        self.assertIn("RECHECK_RULE:R-1", assess(r)["gaps"])
        r["rules"][0]["review_by"] = "2027-01-01"
        self.assertEqual(assess(r)["decision"], "READY")

    def test_supersession_cannot_cross_checks(self):
        r = complete()
        closed(r)
        evidence(r, "F2", "B12", result="FAIL")
        r["evidence"][-3]["supersedes"] = ["F2"]
        result = assess(r)
        self.assertIn("INVALID_PROOF_LINK:RETRY", result["errors"])
        self.assertIn("CONFLICTING_PROOF:B12", result["errors"])

    def test_reviewer_must_be_independent_of_tester(self):
        r = complete()
        closed(r)
        r["evidence"][-1]["actor"] = r["evidence"][-2]["actor"]
        self.assertEqual(assess(r)["decision"], "NOT_READY")

    def test_duplicate_grant_locator(self):
        r = complete()
        _, a = grant(r)
        _, b = grant(r, "A-other", subject="Approve communications")
        b["locator"] = a["locator"]
        self.assertIn("RECEIPT_REUSE:A-other", assess(r)["errors"])

    def test_material_failure_cannot_be_removed_from_scope(self):
        r = complete()
        item(r, "BLOCKER", "B10", "HIGH")
        after = rerun(r)
        after["findings"][0]["checks"] = ["B09"]
        after["findings"][0]["evidence"] = ["E-B09"]
        result = assess(after, r)
        self.assertIn("SCOPE_REMOVED:F-1", result["blockers"])
        self.assertIn("FINDING_PROOF_CHANGED:F-1", result["blockers"])

    def test_history_preserves_mandatory_approval(self):
        r = complete()
        grant(r)
        after = rerun(r)
        after["approvals"] = []
        self.assertEqual(assess(after, r)["decision"], "NOT_READY")

    def test_verified_closure_with_same_build_retest(self):
        before = complete()
        item(before, "BLOCKER", "POS-01", "HIGH")
        check(before, "POS-01")["status"] = "FAIL"
        next(e for e in before["evidence"] if e["id"] == "E-POS-01")["result"] = "FAIL"
        after = rerun(before)
        after["findings"][0].update(remediation="VERIFIED_CLOSED", retest=["RT","RV"],
                                    change_author="Engineer")
        evidence(after, "RT", "POS-01", "RETEST")["supersedes"] = ["E-POS-01"]
        evidence(after, "RV", "POS-01", "REVIEW", actor="QA2")["reviews"] = ["RT"]
        check(after, "POS-01").update(status="PASS", evidence=["RT"])
        self.assertEqual(assess(after, before)["decision"], "READY")


class CrossRecordEvidence(unittest.TestCase):
    def test_fresh_id_cannot_reuse_a_previous_receipt(self):
        before = complete()
        item(before, "BLOCKER", "POS-01", "HIGH")
        _, old_receipt = grant(before, "A-edit", "EDIT", "Change a label")
        after = rerun(before)
        after["approvals"].clear()
        after["findings"][0].update(effect="OPTIONAL", severity="LOW",
                                    reclassification_reason="Receipt reviewed", approval_ids=["A-change"])
        _, receipt = grant(after, "A-change", "RECLASSIFY", "F-1 HIGH/BLOCKER -> LOW/OPTIONAL",
                           "Owner", "POS-01")
        receipt["locator"] = old_receipt["locator"]
        self.assertEqual(assess(after, before)["decision"], "NOT_READY")

    def test_copied_prior_artifact_cannot_be_a_fresh_retest(self):
        before = complete()
        item(before, "BLOCKER", "POS-01", "HIGH")
        old = evidence(before, "prior-test", "POS-01")
        after = rerun(before)
        after["findings"][0].update(remediation="VERIFIED_CLOSED", retest=["RT", "RV"],
                                    change_author="Engineer")
        evidence(after, "RT", "POS-01", "RETEST")["locator"] = old["locator"]
        evidence(after, "RV", "POS-01", "REVIEW", actor="QA2")["reviews"] = ["RT"]
        check(after, "POS-01").update(status="PASS", evidence=["RT"])
        self.assertIn("REUSED_CLOSURE_PROOF:F-1", assess(after, before)["blockers"])

    def test_unrelated_condition_does_not_explain_a_second_failure(self):
        r = complete()
        check(r, "B10").update(status="FAIL", evidence=["F-one", "F-two"])
        for code in ("F-one", "F-two"):
            evidence(r, code, "B10", result="FAIL")
        issue = item(r, "CONDITION")
        issue.update(owner="Design", follow_up="2027-01-05", evidence=["F-one"])
        self.assertIn("UNTRACKED_FAILURE:B10", assess(r)["errors"])
        issue["evidence"].append("F-two")
        self.assertEqual(assess(r)["decision"], "READY_WITH_CONDITIONS")

    def test_reviewers_must_be_independent_across_a_multi_control_finding(self):
        r = complete()
        issue = closed(r)
        issue["checks"].append("PAY-01")
        issue["evidence"].append("E-PAY-01")
        issue["retest"].extend(["RT2", "RV2"])
        evidence(r, "RT2", "PAY-01", "RETEST", actor="Finance reviewer")
        evidence(r, "RV2", "PAY-01", "REVIEW", actor="QA2")["reviews"] = ["RT2"]
        check(r, "PAY-01").update(evidence=["RT2"])
        self.assertEqual(assess(r)["decision"], "NOT_READY")
        next(e for e in r["evidence"] if e["id"] == "RT2")["actor"] = "Tester 2"
        self.assertEqual(assess(r)["decision"], "READY")
