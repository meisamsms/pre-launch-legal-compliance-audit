"""Synthetic inputs for exercising the decision table only. Never use as audit evidence."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from record import load, target_id


def evidence(r, key, control, kind="TEST", result="PASS", actor="Reviewer"):
    row = dict(id=key, kind=kind, build=r["target"]["build"], context=r["context"],
               date=r["as_of"], actor=actor, locator="fixture/" + key,
               observation="Synthetic " + result + " for " + control, checks=[control], result=result)
    r["evidence"].append(row)
    return row


def check(r, key):
    return next(c for c in r["checks"] if c["id"] == key)


def complete():
    r = load(ROOT / "assets/templates/audit.json")
    r["scope"] = "FULL"
    r["previous_audit"] = "FIRST"
    r["target"].update(product="Test suite", build="RC7", environment="simulated",
                       configuration="v1", vendors="v1", policies="v1", markets=["Fixture"])
    r["context"] = target_id(r["target"])
    r["attestations"] = dict.fromkeys(r["attestations"], True)
    r["gaps"] = []
    for row in r["checks"]:
        key = row["id"]
        row.update(status="PASS", reason="Synthetic release decision input", evidence=["E-" + key])
        evidence(r, "E-" + key, key)
    r["rules"] = [dict(id="R-1", jurisdiction="Fixture", category="GUIDANCE",
                       citation="Offline synthetic rule for decision testing only",
                       url="https://example.org/fixture", revision="1", checked=r["as_of"],
                       effective=None, review_by=None, applicability="APPLICABLE",
                       basis="Assumed for unit testing only", verified=True, checks=["B10"])]
    return r


def item(r, effect="OPTIONAL", key="B10", severity="LOW"):
    f = dict(id="F-1", title="Fixture issue", checks=[key], severity=severity, effect=effect,
             remediation="OPEN", evidence=["E-" + key], rule_ids=[], claim="OBSERVATION",
             legal_review="NONE", impact="Fictional", fix="Proposed change", owner=None,
             follow_up=None, retest=[], likelihood="Unknown", confidence="Test assumption",
             effort="Unknown", residual="Open", change_author=None, approval_ids=[])
    r["findings"].append(f)
    return f


def closed(r):
    f = item(r, "BLOCKER", "POS-01", "HIGH")
    f.update(remediation="VERIFIED_CLOSED", retest=["RETRY", "REVIEW"], change_author="Engineer")
    original = next(e for e in r["evidence"] if e["id"] == "E-POS-01")
    original.update(result="FAIL", build="RC6", context="prior", date="2026-12-21")
    evidence(r, "RETRY", "POS-01", "RETEST")
    evidence(r, "REVIEW", "POS-01", "REVIEW", actor="Finance reviewer")["reviews"] = ["RETRY"]
    check(r, "POS-01").update(evidence=["RETRY"])
    return f
