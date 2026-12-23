"""Checks on structured evidence. Humans still verify identities and source meaning."""
import unicodedata
from collections import defaultdict


def canonical(value):
    normalized = unicodedata.normalize("NFKC", value or "").casefold()
    return " ".join(normalized.split())


def known(value):
    label = "".join(c for c in canonical(value) if c.isalnum())
    return bool(label) and label not in {
        "na", "none", "null", "tba", "tbd", "unset", "unknown", "unassigned", "nobody",
        "unavailable", "pending", "unconfirmed", "unspecified", "anonymous", "missing",
        "notapplicable", "notassigned", "notknown", "notset", "notprovided", "tobedetermined",
        "tobeassigned", "tobeconfirmed", "placeholder", "todo", "ownerinputrequired",
    }


def definitive_failures(evidence, build, context):
    failures = defaultdict(set)
    for row in evidence.values():
        if row["result"] == "FAIL" and row["build"] == build and row["context"] == context:
            for check in row["checks"]:
                failures[check].add(row["id"])
    return failures


def approval_checks(approvals, proof, errors, blockers, gaps):
    """Bind each granted approval to its own evidence and prevent receipt reuse."""
    used = {}
    confirmed = {}
    for key, a in approvals.items():
        rows = proof(a["evidence"], {"OWNER", "RECORD", "REVIEW"})
        if a["state"] == "GRANTED":
            expected = {k: a[k] for k in ("id", "kind", "role", "subject")}
            valid = bool(rows) and len(rows) == len(a["evidence"])
            for row in rows:
                receipt = row["locator"].strip()
                if (row["result"] != "GRANTED" or row.get("grant") != expected
                        or not all(known(x) for x in (row["actor"], receipt, a["role"], a["subject"]))
                        or (a["kind"] == "RECLASSIFY" and row["kind"] != "OWNER")):
                    valid = False
                if receipt in used and used[receipt] != key:
                    errors.append("RECEIPT_REUSE:" + key)
                    confirmed.pop(used[receipt], None)
                    valid = False
                used[receipt] = key
            if valid:
                confirmed[key] = rows
            else:
                errors.append("APPROVAL_WITHOUT_EVIDENCE:" + key)
        if a["kind"] == "RELEASE":
            if a["state"] in ("DENIED", "PENDING"):
                blockers.add("MANDATORY_APPROVAL:" + key)
            elif a["state"] == "UNKNOWN":
                gaps.add("APPROVAL_UNKNOWN:" + key)
    return confirmed


def verified_review(finding, control, tests, reviews, evidence):
    """A review must name each actual retest, be current and independent."""
    author = finding["change_author"]
    if not tests or not known(author):
        return False
    original_paths = {evidence[k]["locator"].strip() for k in finding["evidence"] if k in evidence}
    all_tests = [t for t in reviews if t["kind"] == "RETEST"]
    test_paths = {t["locator"].strip() for t in all_tests}
    if (test_paths & original_paths or any(not known(t["actor"]) or not known(t["locator"])
                                           for t in all_tests)):
        return False
    actors = {canonical(author), *(canonical(t["actor"]) for t in all_tests)}
    for r in reviews:
        if (r["kind"] == "REVIEW" and control in r["checks"]
                and known(r["actor"]) and canonical(r["actor"]) not in actors
                and known(r["locator"]) and r["locator"].strip() not in test_paths | original_paths
                and r["date"] >= max(t["date"] for t in tests)
                and {t["id"] for t in tests} <= set(r.get("reviews", []))):
            return True
    return False


def check_evidence_links(evidence, errors):
    for key, row in evidence.items():
        if not known(row["locator"]):
            errors.append("MISSING_LOCATOR:" + key)
        if "grant" in row and row["result"] != "GRANTED":
            errors.append("INVALID_GRANT_RESULT:" + key)
        for field, source, target, outcome in (("reviews", "REVIEW", "RETEST", "PASS"),
                                               ("supersedes", "RETEST", None, "FAIL")):
            for dest in row.get(field, []):
                linked = evidence.get(dest)
                if (not linked or row["kind"] != source or row["result"] != "PASS"
                        or (target and linked["kind"] != target) or linked["result"] != outcome
                        or linked["date"] > row["date"]
                        or not set(row["checks"]).intersection(linked["checks"])
                        or row["locator"].strip() == linked["locator"].strip()
                        or any(row[x] != linked[x] for x in ("build", "context"))):
                    errors.append("INVALID_PROOF_LINK:" + key)


def confirmed_rules(f, rules, current_rules):
    supporting = set()
    for key in f["rule_ids"]:
        if key not in current_rules:
            continue
        r = rules[key]
        if r["category"] in ("LAW", "CONTRACT") and r["applicability"] == "APPLICABLE":
            supporting.update(r["checks"])
    return set(f["checks"]) <= supporting


def market_checks(rules, current_rules, markets, errors, gaps):
    required = {canonical(m) for m in markets}
    covered = set()
    for key in current_rules:
        rule = rules[key]
        if rule["category"] not in ("LAW", "GUIDANCE"):
            continue
        selected = {canonical(m) for m in rule.get("markets", [rule["jurisdiction"]])}
        if "markets" in rule and selected - required:
            errors.append("UNDECLARED_MARKET:" + key)
        if not all(known(rule[k]) for k in ("basis", "jurisdiction", "citation", "revision")):
            gaps.add("SOURCE_DETAILS:" + key)
            continue
        covered.update(selected & required)
    if not covered:
        gaps.add("NO_PRIMARY_REVIEW")
    for index, market in enumerate(markets):
        if canonical(market) not in covered:
            gaps.add(f"UNREVIEWED_MARKET:{index+1}")
