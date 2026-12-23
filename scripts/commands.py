"""Shared command-line front end. Never print untrusted values from errors."""
import argparse
import json
import sys

from changes import compare
from decision import assess
from privacy import redact
from record import load, shape, target_id


def history_options(parser):
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--first-review", action="store_true",
                      help="Confirm this product has no previous review")
    mode.add_argument("--previous", help="Prior private audit record for a follow-up")


def assess_input(data, args):
    previous = load(args.previous) if args.previous else None
    return assess(data, previous, initial_confirmed=args.first_review)


def main(command):
    descriptions = {
        "release-gate": "Compute an advisory decision for a private JSON audit.",
        "validate-report": "Check schema, relationships and proof requirements.",
        "validate-evidence": "Check evidence links, scope, build and retest consistency.",
        "verify-references": "Check citation records offline. Does not verify live content.",
        "check-coverage": "Count unique baseline IDs, module decisions and scoped rows.",
        "audit-id": "Compute the identifier for a complete previous JSON record.",
        "target-id": "Compute the target context ID. Does not approve evidence.",
        "compare-audits": "Compare BEFORE and AFTER records. Review all reported drift.",
        "redact-sensitive-data": "Mask common identifiers in JSON. Check output manually."
    }
    parser = argparse.ArgumentParser(description=descriptions[command])
    parser.add_argument("record", help="Input JSON file")
    if command == "compare-audits":
        parser.add_argument("after", help="Newer JSON file")
    if command in ("release-gate", "validate-report", "check-coverage",
                   "validate-evidence", "verify-references"):
        history_options(parser)
    args = parser.parse_args()
    code = 0
    try:
        data = load(args.record)
        if command == "redact-sensitive-data":
            output = redact(data)
        elif command == "audit-id":
            if shape(data):
                raise ValueError("Invalid audit")
            output = {"previous_audit": target_id(data)}
        elif command == "target-id":
            if not isinstance(data, dict) or shape(data.get("target"), {"$ref": "#/$defs/target"}):
                raise ValueError("invalid target")
            output = {"context": target_id(data["target"])}
        elif command == "compare-audits":
            output = compare(data, load(args.after))
            code = 2 if output["reconcile_before_reuse"] else 0
        else:
            result = assess_input(data, args)
            output = result.copy()
            code = 2 if not result["record_valid"] else 0
            if command == "release-gate":
                code = {"READY": 0, "NOT_READY": 1, "INSUFFICIENT_EVIDENCE": 2,
                        "READY_WITH_CONDITIONS": 3}[result["decision"]]
            elif command == "check-coverage":
                output = {"coverage": result["coverage"], "errors": result["errors"]}
                if not result["coverage"] or result["coverage"]["missing"]:
                    code = 2
            elif command in ("validate-evidence", "verify-references"):
                refs = command == "verify-references"
                if not result["errors"]:
                    focus = ("RECHECK_RULE", "LAW_DATE", "NO_PRIMARY", "RESEARCH", "SOURCE_DETAILS", "UNREVIEWED_MARKET") if refs else (
                        "UNVERIFIED", "TARGET_", "MISSING_COVERAGE", "DECLARED_GAPS")
                    if any(s.startswith(focus) for s in result["gaps"]):
                        code = 2
                output["check"] = "reference metadata only" if refs else "evidence metadata only"
        print(json.dumps(output, indent=2, ensure_ascii=True, allow_nan=False))
    except (ValueError, TypeError, OSError, RecursionError, OverflowError):
        print(json.dumps({"error": "Unreadable or invalid input. No clearance issued."}), file=sys.stderr)
        return 2
    return code
