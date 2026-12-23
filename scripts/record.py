"""Local data contract for v2. No network, executable input, or dynamic schema retrieval."""
import hashlib
import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORE = {f"B{n:02d}" for n in range(1, 21)}


def _object(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate object key")
        out[key] = value
    return out


def _invalid(_):
    raise ValueError("non-finite number")


def load(path):
    with Path(path).open("rb") as f:
        raw = f.read(12_000_001)
    if len(raw) > 12_000_000:
        raise ValueError("input exceeds 12 MB")
    return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_object, parse_constant=_invalid)


SCHEMA = load(ROOT / "schemas/audit.schema.json")
MODULES = {m["control"] for m in load(ROOT / "references/modules.json")}


def target_id(target):
    """A change detector, never proof of authorship or evidence integrity."""
    raw = json.dumps(target, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


def shape(value, spec=SCHEMA, path="$"):
    """Check the exact subset of JSON Schema used by the bundled closed schema."""
    if "$ref" in spec:
        return shape(value, SCHEMA["$defs"][spec["$ref"].split("/")[-1]], path)
    if "anyOf" in spec:
        return [] if any(not shape(value, v, path) for v in spec["anyOf"]) else [path + ": invalid value"]
    if "const" in spec:
        return [] if value == spec["const"] else [path + ": unsupported version"]
    kind = spec["type"]
    if type(value) is not {"object": dict, "array": list, "string": str,
                           "null": type(None), "boolean": bool}[kind]:
        return [path + ": expected " + kind]
    errors = []
    if kind == "object":
        props = spec["properties"]
        if value.keys() - props.keys():
            errors.append(path + ": unexpected field")
        for key in spec["required"]:
            if key not in value:
                errors.append(f"{path}.{key}: missing")
        for key, sub in props.items():
            if key in value:
                errors.extend(shape(value[key], sub, path + "." + key))
    elif kind == "array":
        if len(value) < spec.get("minItems", 0):
            errors.append(path + ": empty array")
        if spec.get("uniqueItems") and len(value) != len({json.dumps(v, sort_keys=True) for v in value}):
            errors.append(path + ": duplicate item")
        for index, item in enumerate(value):
            errors.extend(shape(item, spec["items"], f"{path}[{index}]"))
    elif kind == "string":
        if len(value) < spec.get("minLength", 0) or not re.search(spec.get("pattern", ""), value):
            errors.append(path + ": invalid text or ID")
        if spec.get("pattern", "").startswith("^") and not re.fullmatch(spec["pattern"], value):
            errors.append(path + ": malformed identifier")
        if "enum" in spec and value not in spec["enum"]:
            errors.append(path + ": unknown option")
        if spec.get("format") == "date":
            try:
                if date.fromisoformat(value).isoformat() != value:
                    raise ValueError()
            except ValueError:
                errors.append(path + ": expected valid YYYY-MM-DD")
    return errors


def coverage(checks):
    ids = {row["id"].split("@")[0] for row in checks}
    return {"baseline_unique": len(CORE & ids), "module_unique": len(MODULES & ids),
            "baseline_rows": sum(row["id"].split("@")[0] in CORE for row in checks),
            "scoped_rows": len(checks), "missing": sorted((CORE | MODULES) - ids),
            "status_counts": {s: sum(c["status"] == s for c in checks)
                              for s in ("PASS", "FAIL", "EXCLUDED", "PARTIAL", "UNKNOWN")}}
