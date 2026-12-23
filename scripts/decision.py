"""Decision policy. A recommendation never authorizes deployment."""
import ipaddress
import re
from urllib.parse import urlsplit

from record import CORE, MODULES, coverage, shape, target_id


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


def assess(record):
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
    if record["scope"] != "FULL":
        gaps.add("LIMITED_SCOPE")
    if record["context"] != context:
        gaps.add("TARGET_CHANGED")
    if any(str(v).strip().upper() in ("UNKNOWN", "UNSET", "TBD") for v in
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

    for a in approvals.values():
        valid = proof(a["evidence"], {"OWNER", "RECORD", "REVIEW"})
        if a["state"] == "GRANTED" and not any(e["result"] == "GRANTED" for e in valid):
            errors.append("APPROVAL_WITHOUT_EVIDENCE:" + a["id"])
        if a["kind"] == "RELEASE":
            if a["state"] in ("DENIED", "PENDING"):
                blockers.add("MANDATORY_APPROVAL:" + a["id"])
            elif a["state"] == "UNKNOWN":
                gaps.add("APPROVAL_UNKNOWN:" + a["id"])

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
                or (rule["review_by"] and rule["review_by"] < launch)):
            gaps.add("RECHECK_RULE:" + key)
        elif (rule["category"] == "LAW" and rule["applicability"] == "APPLICABLE"
              and (not rule["effective"] or rule["effective"] > launch)):
            gaps.add("LAW_DATE:" + key)
        elif (not public or public_reference(rule["url"] or "")) and rule["checked"] <= today:
            current_rules.add(key)
    if not any(rules[k]["category"] in ("LAW", "GUIDANCE") for k in current_rules):
        gaps.add("NO_PRIMARY_REVIEW")

    linked_failures = set()
    for f in record["findings"]:
        key = f["id"]
        linked = set(f["checks"])
        if set(f["approval_ids"]) - approvals.keys():
            errors.append("BROKEN_APPROVAL_REF:" + key)
        if set(f["rule_ids"]) - rules.keys():
            errors.append("BROKEN_RULE_REF:" + key)
        if f["claim"] == "CONFIRMED_CONFLICT":
            if not any(k in current_rules and rules[k]["category"] in ("LAW", "CONTRACT")
                       and rules[k]["applicability"] == "APPLICABLE"
                       and linked.intersection(rules[k]["checks"]) for k in f["rule_ids"]):
                errors.append("UNSUPPORTED_CONFLICT:" + key)
        high = f["severity"] in ("HIGH", "CRITICAL")
        if f["claim"] == "CONFIRMED_CONFLICT" and f["effect"] == "OPTIONAL":
            errors.append("CONFLICT_AS_OPTIONAL:" + key)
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
                independent = [e for e in retests if c in e["checks"] and e["kind"] == "REVIEW"
                               and tests and e["date"] >= max(t["date"] for t in tests)
                               and f["change_author"] and e["actor"].casefold().strip()
                               != f["change_author"].casefold().strip()]
                current_check = checks.get(c, {})
                if (current_check.get("status") != "PASS" or not tests
                        or not any(t["id"] in current_check.get("evidence", []) for t in tests)
                        or (high and not independent)):
                    errors.append("CLOSURE_PROOF:" + key)
                    closed = False
        if f["legal_review"] == "REQUIRED":
            gaps.add("LEGAL_REVIEW:" + key)
        if closed:
            continue
        if f["effect"] != "OPTIONAL":
            linked_failures.update(linked)
        if high or f["effect"] == "BLOCKER":
            blockers.add("OPEN:" + key)
        elif f["effect"] == "CONDITION":
            if (not f["owner"] or f["owner"].strip().upper() in ("TBD", "UNKNOWN", "UNSET", "NONE")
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
        if state in ("PASS", "EXCLUDED") and any(e["result"] == "FAIL" for e in matched):
            errors.append("CONFLICTING_PROOF:" + key)
        if state in ("PASS", "FAIL", "EXCLUDED") and not any(e["result"] == state for e in matched):
            errors.append("UNSUPPORTED_" + state + ":" + key)
        if state in ("PARTIAL", "UNKNOWN"):
            gaps.add("UNVERIFIED:" + key)
        if state == "EXCLUDED" and any(key in r["checks"] and r["applicability"] == "APPLICABLE"
                                       for r in rules.values()):
            errors.append("EXCLUDED_APPLICABLE:" + key)
        if state == "FAIL" and key not in linked_failures:
            errors.append("UNTRACKED_FAILURE:" + key)
    if errors:
        gaps.add("INVALID_INPUT")
    decision = ("NOT_READY" if blockers else "INSUFFICIENT_EVIDENCE" if gaps
                else "READY_WITH_CONDITIONS" if conditions else "READY")
    return {"decision": decision, "record_valid": not errors, "errors": sorted(set(errors)),
            "blockers": sorted(blockers), "gaps": sorted(gaps), "conditions": sorted(conditions),
            "coverage": cover}
