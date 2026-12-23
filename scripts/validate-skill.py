#!/usr/bin/env python3
"""Verify the distributed skill, data, navigation and bundled decision examples."""
import json
import re

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

NAME = "pre-launch-legal-compliance-audit"


def validate():
    from package_integrity import validate as verify_package
    issues = verify_package()
    if issues:
        return issues
    from decision import assess
    from record import CORE, MODULES, load

    def require(condition, message):
        if not condition:
            issues.append(message)

    skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    front = re.match(r"^---\nname: ([a-z0-9-]{1,64})\ndescription: (.+)\n---\n", skill)
    require(front and front[1] == NAME and len(front[2]) <= 1024, "Invalid skill metadata")
    require(len(skill.splitlines()) < 500, "Split the entry point into references")
    for name in ("README.md", "CHANGELOG.md", "agents/openai.yaml", "LICENSE",
                 "schemas/audit.schema.json", "assets/templates/policy-draft.md",
                 "references/jurisdictions/research.md", "assets/templates/report.md",
                 "references/record.md", "references/quality.md"):
        require((ROOT / name).is_file(), "Missing " + name)
    for file in ROOT.rglob("*"):
        rel = file.relative_to(ROOT)
        if any(part.startswith(".") for part in rel.parts):
            continue
        if file.is_symlink():
            issues.append("Unexpected symlink " + str(rel))
            continue
        if file.suffix == ".json":
            load(file)
        if file.suffix != ".md":
            continue
        content = file.read_text(encoding="utf-8")
        for link in re.findall(r"\]\(([^)]+)\)", content):
            if link.startswith(("https://", "#")):
                continue
            target = (file.parent / link.split("#")[0]).resolve()
            require(target.is_relative_to(ROOT) and target.is_file(), f"Bad link in {rel}: {link}")
    for cmd in ("check-coverage", "release-gate", "validate-report", "validate-evidence",
                "verify-references", "render-report", "target-id", "compare-audits", "redact-sensitive-data"):
        require((ROOT / "scripts" / (cmd + ".py")).is_file(), "Missing command " + cmd)
    baseline = (ROOT / "references/baseline.md").read_text(encoding="utf-8")
    ids = re.findall(r"^\| (B\d+) \|", baseline, re.M)
    require(set(ids) == CORE and len(ids) == 20, "Baseline coverage mismatch")
    modules = load(ROOT / "references/modules.json")
    require([m["capability"] for m in modules] == list(range(7, 32)) and len(MODULES) == 25,
            "Product routing mismatch")
    for m in modules:
        group = "industries" if m["guide"] in ("pos", "contracts", "restaurant") else "controls"
        guide = f"references/{group}/{m['guide']}.md"
        line = f"| {m['capability']:02d} | {m['control']} | [{m['name']}]({guide}) | {m['when']} |"
        require(line in skill, "Missing route " + m["control"])
        require(re.search(r"^#{1,2} " + re.escape(m["control"]) + " ",
                          (ROOT / guide).read_text(encoding="utf-8"), re.M),
                "Missing procedure for " + m["control"])
    q = (ROOT / "references/quality.md").read_text(encoding="utf-8")
    require(re.findall(r"^## (\d+) ·", q, re.M) == [str(n) for n in range(32, 46)],
            "Quality section mismatch")
    require("## 01–05" in skill and "## 06" in skill and
            set(re.findall(r"^([1-5])\. ", skill.split("## 06")[0], re.M)) == set("12345"),
            "Missing investigation or decision steps")
    blank = assess(load(ROOT / "assets/templates/audit.json"))
    require(blank["record_valid"] and blank["decision"] == "INSUFFICIENT_EVIDENCE"
            and not blank["coverage"]["missing"], "Unsafe or incomplete starter record")
    sample = assess(load(ROOT / "examples/pos.json"))
    require(sample["record_valid"] and sample["decision"] == "NOT_READY"
            and "OPEN:F-025" in sample["blockers"], "POS example mismatch")
    cases = load(ROOT / "evals/evals.json")
    require(cases["skill_name"] == NAME and len(cases["evals"]) >= 15, "Incomplete evaluations")
    for test in cases["evals"]:
        require(test["assertions"] and all((ROOT / p).is_file() for p in test["files"]),
                "Invalid evaluation input")
    return issues


if __name__ == "__main__":
    try:
        problems = validate()
    except (ImportError, OSError, KeyError, AttributeError, TypeError, ValueError, SyntaxError,
            RuntimeError, RecursionError):
        problems = ["Invalid or incomplete package. Restore the complete release."]
    output = {"valid": not problems, "errors": problems}
    if not problems:
        from record import CORE, MODULES
        output.update(baseline=len(CORE), specialist_modules=len(MODULES))
    print(json.dumps(output, indent=2))
    raise SystemExit(2 if problems else 0)
