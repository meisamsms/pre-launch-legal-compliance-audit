"""Compare two records without disclosing their narrative content."""
from decision import assess
from record import shape


def compare(before, after):
    if shape(before) or shape(after):
        raise ValueError("invalid record")
    changed_target = sorted(k for k, v in before["target"].items() if v != after["target"][k])
    impacted = set()
    changed = {}
    for group in ("checks", "evidence", "rules", "approvals", "findings"):
        left, right = ({v["id"]: v for v in r[group]} for r in (before, after))
        keys = sorted(k for k in left.keys() | right.keys() if left.get(k) != right.get(k))
        changed[group] = keys
        for k in keys:
            if group == "checks":
                impacted.add(k)
            for obj in (left.get(k, {}), right.get(k, {})):
                impacted.update(obj.get("checks", []))
    if changed_target:
        impacted.update(c["id"] for c in after["checks"])
    old, new = assess(before), assess(after)
    unresolved = {f["id"] for f in before["findings"] if f["remediation"] != "VERIFIED_CLOSED"}
    disappeared = sorted(unresolved - {f["id"] for f in after["findings"]})
    removed_approvals = sorted({a["id"] for a in before["approvals"] if a["kind"] == "RELEASE"}
                               - {a["id"] for a in after["approvals"] if a["kind"] == "RELEASE"})
    return {"target_fields_changed": changed_target, "missing_release_approvals": removed_approvals, "changed_ids": changed,
            "reassess": sorted(impacted), "missing_open_findings": disappeared,
            "prior_decision": old["decision"], "current_record_decision": new["decision"],
            "new_gaps": sorted(set(new["gaps"]) - set(old["gaps"])),
            "prior_valid": old["record_valid"], "current_valid": new["record_valid"],
            "reconcile_before_reuse": bool(disappeared or removed_approvals or not old["record_valid"] or
                                           not new["record_valid"] or changed["rules"] or changed_target)}
