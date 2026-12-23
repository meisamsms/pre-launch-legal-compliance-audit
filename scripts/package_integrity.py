"""Check the curated release inventory before importing the audit engine."""
import argparse
import ast
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "schemas/package-manifest.json"
REQUIRED = {
    "LICENSE", "SKILL.md", "README.md", "CHANGELOG.md", ".gitignore",
    ".github/workflows/test.yml", "agents/openai.yaml", "schemas/audit.schema.json",
    "tests/fixtures.py", "tests/test_decision.py", "tests/test_cli.py", "tests/test_assurance.py",
    "references/modules.json", "assets/templates/audit.json", "evals/evals.json",
    "scripts/validate-skill.py", "scripts/package_integrity.py", "scripts/audit-id.py",
    "scripts/decision.py", "scripts/changes.py", "scripts/history.py", "scripts/assurance.py",
}


def test_methods(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = {(node.name, fn.name) for node in tree.body if isinstance(node, ast.ClassDef)
             for fn in node.body if isinstance(fn, ast.FunctionDef) and fn.name.startswith("test_")}
    return len(names)


def validate(write=False):
    if not MANIFEST.is_file() or MANIFEST.is_symlink() or MANIFEST.parent.is_symlink():
        return ["Missing or invalid release manifest"]
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    files = manifest["files"]
    if manifest.get("version") != "2.1.0" or not isinstance(files, dict):
        return ["Invalid release inventory"]
    issues = ["Missing manifest entry " + name for name in sorted(REQUIRED - files.keys())]
    count = 0
    for name in sorted(files):
        path = ROOT / name
        if (not path.resolve().is_relative_to(ROOT) or path == MANIFEST
                or any(part in (".", "..", "") for part in name.split("/"))
                or path.is_symlink() or not path.is_file()
                or any(p.is_symlink() for p in path.parents if p.is_relative_to(ROOT))):
            issues.append("Missing or invalid release file " + name)
            continue
        raw = path.read_bytes().replace(b"\r\n", b"\n")
        digest = hashlib.sha256(raw).hexdigest()
        if write:
            files[name] = digest
        elif files[name] != digest:
            issues.append("Changed release file " + name)
        if name.startswith("tests/test_") and name.endswith(".py"):
            count += test_methods(path)
    if count < 55 or (not write and count != manifest["test_methods"]):
        issues.append("Missing regression tests or stale test inventory")
    if write and not issues:
        manifest["test_methods"] = count
        MANIFEST.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return issues


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Refresh listed digests after review")
    problems = validate(parser.parse_args().write)
    print(json.dumps({"valid": not problems, "errors": problems}))
    raise SystemExit(2 if problems else 0)
