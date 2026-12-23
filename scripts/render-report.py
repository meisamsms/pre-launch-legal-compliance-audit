#!/usr/bin/env python3
"""Render a local Markdown summary from a validated record. Review privately."""
import argparse
import html
import re
import sys

from commands import assess_input, history_options
from privacy import redact
from record import load


def text(value):
    # Keep observations inert when viewed as Markdown. Do not emit private links.
    value = " ".join(str(value).split())
    value = re.sub(r"(?i)\b(?:https?://|www\.)\S+", "[private link]", value)
    return re.sub(r"([\\|*_\x60\[\]~])", r"\\\1", html.escape(redact(value)))


def render(data, result):
    target = data["target"]
    c = result["coverage"]
    lines = ["# Pre-launch review", "",
             f'**{result["decision"]}** · {text(target["product"])} · {text(target["build"])}',
             "", f'Reviewed {data["as_of"]} for {target["launch"]} · {data["scope"]} scope',
             "", "Private engineering recommendation. Review redaction and evidence before use.",
             "", "## Release reasons", ""]
    for field in ("blockers", "gaps", "conditions"):
        codes = [f'\x60{code}\x60' for code in result[field] if not code.startswith("UNVERIFIED:")]
        lines.append("- **" + field.capitalize() + "** " + (", ".join(codes) or "None listed"))
    unresolved = [row["id"] for row in data["checks"] if row["status"] in ("PARTIAL", "UNKNOWN")]
    if unresolved:
        lines.append("- **Unverified controls** " + ", ".join(unresolved))
    for gap in data["gaps"]:
        lines.append("- " + text(gap))
    lines.extend(["", "## Coverage", "",
                  f'{c["baseline_unique"]}/20 baseline IDs across {c["baseline_rows"]} baseline rows. '
                  f'{c["module_unique"]}/25 product module IDs. {c["scoped_rows"]} total rows.',
                  "", " · ".join(f"{s} {n}" for s, n in c["status_counts"].items())])
    if c["missing"]:
        lines.extend(["", "Missing IDs — " + ", ".join(c["missing"])])
    lines.extend(["", "## Findings and next actions", ""])
    if not data["findings"]:
        lines.append("No findings recorded. Check scope and evidence gaps above.")
    priority = {"BLOCKER": 0, "CONDITION": 1, "OPTIONAL": 2}
    for f in sorted(data["findings"], key=lambda x: (x["remediation"] == "VERIFIED_CLOSED",
                                                     priority[x["effect"]], x["id"])):
        lines += [f'### {text(f["id"])} · {text(f["title"])}', "",
                  f'{f["severity"]} · {f["effect"]} · {f["remediation"]} · {f["claim"]}', "",
                  "- Impact — " + text(f["impact"]), "- Action — " + text(f["fix"]),
                  "- Owner — " + text(f["owner"] or "Unassigned") + " · " + (f["follow_up"] or "No date"),
                  "- Residual risk — " + text(f["residual"]),
                  "- Controls — " + ", ".join(f["checks"]),
                  "- Evidence — " + ", ".join(f["evidence"] + f["retest"]),
                  "- Legal review — " + f["legal_review"], ""]
    if data["approvals"]:
        lines.extend(["## Approvals", ""])
        for a in data["approvals"]:
            lines.append(f'- {a["id"]} · {a["kind"]} · {a["state"]} · {text(a["subject"])}')
    lines.extend(["", "## Source records", ""])
    if not data["rules"]:
        lines.append("No authorities recorded.")
    for r in data["rules"]:
        state = "review recorded" if r["verified"] else "unverified"
        lines.append(f'- {r["id"]} · {r["category"]} · {text(r["citation"])} · '
                     f'{r["applicability"]} · {r["checked"]} · {state}')
    lines.extend(["", "Keep the underlying record for citations, evidence locations and detailed tests."])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record")
    history_options(parser)
    args = parser.parse_args()
    try:
        data = load(args.record)
        result = assess_input(data, args)
        if not result["record_valid"]:
            print("Invalid record. Run validate-report.py privately first.", file=sys.stderr)
            return 2
        sys.stdout.buffer.write((render(data, result) + "\n").encode("utf-8"))
    except (OSError, ValueError, TypeError, RecursionError, OverflowError):
        print("Unable to render private input.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
