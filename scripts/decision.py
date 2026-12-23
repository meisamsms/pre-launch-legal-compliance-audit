"""Decision policy. A recommendation never authorizes deployment."""
import ipaddress
import re
from urllib.parse import urlsplit

from record import CORE, MODULES, coverage, shape, target_id
from assurance import (approval_checks, check_evidence_links, confirmed_rules,
                       definitive_failures, known, market_checks, verified_review)
from history import reconcile


def public_reference(url):
    """Check syntax only. No fetching, DNS, or inference of authority."""
    try:
        u = urlsplit(url)
        host = u.hostname or ""
        if (u.scheme != "https" or u.username is not None or u.password is not None
                or u.port not in (None, 443) or re.search(r"[\s\\\x00-\x1f]", url)
                or "." not in host or host.endswith((".local", ".internal", ".invalid", ".localhost"))
                or not re.fullmatch(r"[a-z0-9.-]+", host) or not host[-1:].isalpha()
                or ".." in host):
            return False
        try:
            ipaddress.ip_address(host)
        except ValueError:
            return True
        return False
    except ValueError:
        return False


def assess(record, previous=None, *, initial_confirmed=True):
    """Assess a supplied record. CLI callers explicitly confirm first-use history."""
    errors = shape(record)
    if errors:
        return {"decision": "INSUFFICIENT_EVIDENCE", "record_valid": False,
                "errors": errors[:40], "blockers": [], "gaps": ["INVALID_INPUT"],
                "conditions": [], "coverage": None}
    gaps, blockers, conditions = set(), set(), set()
    today = record["as_of"]
    target = record["target"]
    launch = target["launch"]
    context = target_id(target)
    if record["previous_audit"] == "FIRST" and not initial_confirmed:
        gaps.add("CONFIRM_FIRST_REVIEW")
    if record["scope"] != "FULL":
        gaps.add("LIMITED_SCOPE")
    if record["context"] != context:
        gaps.add("TARGET_CHANGED")
    if any(not known(str(v)) for v in
           [*target.values(), *target["markets"]]):
        gaps.add("TARGET_UNKNOWN")
    if today > launch:
        gaps.add("REASSESS_LAUNCH_DATE")
    if record["gaps"]:
        gaps.add("DECLARED_GAPS")
    for name, complete in record["attestations"].items():
        if not complete:
            gaps.add(name.upper() + "_MISSING")

    def index(collection):
        out = {}
        for row in record[collection]:
            if row["id"] in out:
                errors.append("DUPLICATE_ID:" + collection)
            out[row["id"]] = row
        return out

    checks = index("checks")
    evidence = index("evidence")
    rules = index("rules")
    approvals = index("approvals")
    index("findings")
    cover = coverage(record["checks"])
    if cover["missing"]:
        gaps.add("MISSING_COVERAGE")
    for group in ("rules", "evidence", "findings"):
        for item in record[group]:
            if set(item["checks"]) - checks.keys():
                errors.append("BROKEN_CHECK_REF:" + item["id"])
    for e in evidence.values():
        if e["date"] > today:
            errors.append("FUTURE_EVIDENCE:" + e["id"])

    def proof(ids, kinds=None, bound=None, current=True):
        result = []
        for key in ids:
            e = evidence.get(key)
            if not e:
                errors.append("BROKEN_EVIDENCE_REF:" + key)
                continue
            if current and (e["build"] != target["build"] or e["context"] != context):
                continue
            if kinds and e["kind"] not in kinds:
                continue
            if bound is not None and bound not in e["checks"]:
                continue
            result.append(e)
        return result

    check_evidence_links(evidence, errors)
    confirmed = approval_checks(approvals, proof, errors, blockers, gaps)
    reconcile(record, previous, confirmed, approvals, gaps, blockers, errors)
    current_failures = definitive_failures(evidence, target["build"], context)

    current_rules = set()
    for key, rule in rules.items():
        public = rule["category"] in ("LAW", "GUIDANCE", "STANDARD", "PROPOSAL")
        if (public or rule["url"]) and not public_reference(rule["url"] or ""):
            errors.append("REFERENCE_URL:" + key)
        if rule["checked"] > today:
            errors.append("FUTURE_RESEARCH:" + key)
        if rule["category"] == "PROPOSAL" and rule["applicability"] == "APPLICABLE":
            errors.append("PROPOSAL_AS_DUTY:" + key)
        if (not rule["verified"] or rule["applicability"] in ("UNKNOWN", "POTENTIAL")
                or (rule["review_by"] and rule["review_by"] < launch)
                or (not rule["review_by"] and rule["checked"] != launch)):
            gaps.add("RECHECK_RULE:" + key)
        elif (rule["category"] == "LAW" and rule["applicability"] == "APPLICABLE"
              and (not rule["effective"] or rule["effective"] > launch)):
            gaps.add("LAW_DATE:" + key)
        elif (not public or public_reference(rule["url"] or "")) and rule["checked"] <= today:
            current_rules.add(key)
    market_checks(rules, current_rules, target["markets"], errors, gaps)

    linked_failures = {key: set() for key in checks}
    for f in record["findings"]:
        key = f["id"]
        linked = set(f["checks"])
        if set(f["approval_ids"]) - approvals.keys():
            errors.append("BROKEN_APPROVAL_REF:" + key)
        if set(f["rule_ids"]) - rules.keys():
            errors.append("BROKEN_RULE_REF:" + key)
        if f["claim"] == "CONFIRMED_CONFLICT":
            if not confirmed_rules(f, rules, current_rules):
                errors.append("UNSUPPORTED_CONFLICT:" + key)
        high = f["severity"] in ("HIGH", "CRITICAL")
        if f["claim"] == "CONFIRMED_CONFLICT" and f["effect"] == "OPTIONAL":
            errors.append("CONFLICT_AS_OPTIONAL:" + key)
        if f.get("reclassification_reason") and record["previous_audit"] in ("FIRST", "UNKNOWN"):
            gaps.add("RECLASSIFICATION_NEEDS_HISTORY:" + key)
        if high and f["effect"] != "BLOCKER":
            errors.append("HIGH_DOWNGRADED:" + key)
        original = proof(f["evidence"], current=False)
        if any(not any(c in e["checks"] for e in original) for c in linked):
            errors.append("FINDING_PROOF:" + key)
        latest = max((e["date"] for e in original), default=today)
        retests = [e for e in proof(f["retest"], {"RETEST", "REVIEW"})
                   if e["result"] == "PASS" and latest <= e["date"] <= today
                   and e["id"] not in f["evidence"]]
        closed = f["remediation"] == "VERIFIED_CLOSED"
        if closed:
            if not original or len(set(f["retest"])) != len(retests):
                errors.append("INCOMPLETE_RETEST:" + key)
                closed = False
            for c in linked:
                tests = [e for e in retests if c in e["checks"] and e["kind"] == "RETEST"]
                independent = verified_review(f, c, tests, retests, evidence)
                current_check = checks.get(c, {})
                if (current_check.get("status") != "PASS" or not tests
                        or not any(t["id"] in current_check.get("evidence", []) for t in tests)
                        or (high and not independent)):
                    errors.append("CLOSURE_PROOF:" + key)
                    closed = False
        if f["legal_review"] == "REQUIRED":
            gaps.add("LEGAL_REVIEW:" + key)
        if closed:
            for t in retests:
                if t["kind"] != "RETEST":
                    continue
                for c in linked.intersection(t["checks"]):
                    if t["id"] in checks[c]["evidence"]:
                        resolved = set(t.get("supersedes", [])) & set(f["evidence"])
                        current_failures[c].difference_update(resolved)
            continue
        if f["effect"] != "OPTIONAL":
            for control in linked & checks.keys():
                linked_failures[control].update(f["evidence"])
        if high or f["effect"] == "BLOCKER":
            blockers.add("OPEN:" + key)
        elif f["effect"] == "CONDITION":
            if (not known(f["owner"])
                    or not f["follow_up"] or f["follow_up"] < today):
                gaps.add("CONDITION_DETAILS:" + key)
            else:
                conditions.add(key)

    for key, check in checks.items():
        base = key.split("@")[0]
        if base not in CORE | MODULES or key.count("@") > 1 or key.endswith("@"):
            errors.append("UNKNOWN_CONTROL:" + key)
        state = check["status"]
        kinds = {"OBSERVATION", "TEST", "RETEST", "REVIEW", "RECORD"}
        if state == "EXCLUDED":
            kinds.add("OWNER")
        matched = proof(check["evidence"], kinds, key)
        if state in ("PASS", "EXCLUDED") and current_failures[key]:
            errors.append("CONFLICTING_PROOF:" + key)
        if state in ("PASS", "FAIL", "EXCLUDED") and not any(e["result"] == state for e in matched):
            errors.append("UNSUPPORTED_" + state + ":" + key)
        if state in ("PARTIAL", "UNKNOWN"):
            gaps.add("UNVERIFIED:" + key)
        if state == "EXCLUDED" and any(key in r["checks"] and r["applicability"] == "APPLICABLE"
                                       for r in rules.values()):
            errors.append("EXCLUDED_APPLICABLE:" + key)
        if state == "FAIL" and current_failures[key] - set(check["evidence"]):
            errors.append("UNLINKED_FAILURE:" + key)
        if state == "FAIL" and current_failures[key] - linked_failures[key]:
            errors.append("UNTRACKED_FAILURE:" + key)
    if errors:
        gaps.add("INVALID_INPUT")
    decision = ("NOT_READY" if blockers else "INSUFFICIENT_EVIDENCE" if gaps
                else "READY_WITH_CONDITIONS" if conditions else "READY")
    return {"decision": decision, "record_valid": not errors, "errors": sorted(set(errors)),
            "blockers": sorted(blockers), "gaps": sorted(gaps), "conditions": sorted(conditions),
            "coverage": cover}
