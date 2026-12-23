"""Compare the prior audit to this candidate. A digest binds records, not identities."""
from record import shape, target_id
from assurance import known


SEVERITY = ("INFO", "LOW", "MEDIUM", "HIGH", "CRITICAL")
EFFECT = ("OPTIONAL", "CONDITION", "BLOCKER")


def indexed(record, group):
    return {r["id"]: r for r in record[group]}


def lowered(old, new):
    return (SEVERITY.index(new["severity"]) < SEVERITY.index(old["severity"])
            or EFFECT.index(new["effect"]) < EFFECT.index(old["effect"]))


def authorized_change(old, new, before, confirmed, approvals, fresh):
    if (not known(new.get("reclassification_reason"))
            or new["remediation"] == "VERIFIED_CLOSED"
            or set(old["checks"]) != set(new["checks"])):
        return False
    subject = (f'{new["id"]} {old["severity"]}/{old["effect"]} -> '
               f'{new["severity"]}/{new["effect"]}')
    for key in new["approval_ids"]:
        if key not in confirmed or key in {a["id"] for a in before["approvals"]}:
            continue
        approval = approvals[key]
        if (approval["kind"] == "RECLASSIFY" and approval["subject"] == subject
                and all(r["id"] in fresh and set(new["checks"]) <= set(r["checks"])
                        for r in confirmed[key])):
            return True
    return False


def reconcile(record, before, confirmed, approvals, gaps, blockers, errors):
    link = record["previous_audit"]
    if before is None:
        if link != "FIRST":
            gaps.add("PREVIOUS_AUDIT_REQUIRED")
        return
    if shape(before):
        gaps.add("INVALID_PREVIOUS_AUDIT")
        return
    if before == record and link == "FIRST":
        return
    linked = link == target_id(before)
    if not linked:
        gaps.add("PREVIOUS_AUDIT_MISMATCH")
    if before["as_of"] > record["as_of"]:
        errors.append("PRIOR_DATE_AFTER_CURRENT")
    if before["target"]["product"] != record["target"]["product"]:
        gaps.add("DIFFERENT_PRODUCT")
    for group in ("findings", "approvals", "evidence", "rules", "checks"):
        if len(indexed(before, group)) != len(before[group]):
            errors.append("AMBIGUOUS_PRIOR:" + group)
    old_approvals = indexed(before, "approvals")
    for key, a in old_approvals.items():
        if a["kind"] != "RELEASE":
            continue
        current = approvals.get(key)
        if not current or any(current[k] != a[k] for k in ("kind", "role", "subject")):
            blockers.add("RELEASE_APPROVAL_CHANGED:" + key)
    active = indexed(record, "findings")
    old_proof, new_proof = (indexed(r, "evidence") for r in (before, record))
    prior_locations = {r["locator"].strip() for r in old_proof.values()}
    fresh = {k for k, r in new_proof.items() if k not in old_proof
             and r["date"] >= before["as_of"] and r["locator"].strip() not in prior_locations}
    for key, old in indexed(before, "findings").items():
        if old["remediation"] == "VERIFIED_CLOSED":
            continue
        was_blocker = old["effect"] == "BLOCKER" or old["severity"] in ("HIGH", "CRITICAL")
        disposition = blockers if was_blocker else gaps
        new = active.get(key)
        if not new:
            disposition.add("FINDING_REMOVED:" + key)
            continue
        if not set(old["checks"]) <= set(new["checks"]):
            disposition.add("SCOPE_REMOVED:" + key)
        if any(k not in new["evidence"] or k not in old_proof or old_proof[k] != new_proof.get(k)
               for k in old["evidence"]):
            disposition.add("FINDING_PROOF_CHANGED:" + key)
        if lowered(old, new) and not (linked and authorized_change(
                old, new, before, confirmed, approvals, fresh)):
            disposition.add("UNAPPROVED_DOWNGRADE:" + key)
        if new["remediation"] == "VERIFIED_CLOSED":
            if set(new["retest"]) - fresh:
                disposition.add("REUSED_CLOSURE_PROOF:" + key)
