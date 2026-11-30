"""Static checks of config/ and of constants shared between scripts."""
import ast
import csv
import json
import re

from conftest import ROOT

CFG = ROOT / "config"
TYPES = json.loads((CFG / "types.json").read_text(encoding="utf-8"))
CRIT = json.loads((CFG / "criteria.json").read_text(encoding="utf-8"))
SCHEMA = json.loads((CFG / "schema.json").read_text(encoding="utf-8"))


def template_consts():
    """PARTS/BLOCK/ROWS_OFF from build_sheet_template.py without running it (it writes files on import)."""
    out = {}
    for node in ast.parse((ROOT / "scripts" / "build_sheet_template.py").read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Tuple):
            for t, v in zip(node.targets[0].elts, node.value.elts):
                if isinstance(v, ast.Constant):
                    out[t.id] = v.value
    return out


def test_types():
    names = [t["typ"] for t in TYPES]
    assert len(names) == len(set(names))
    for t in TYPES:
        assert t["off"] and t["kat"], t["typ"]
        assert all(re.fullmatch(r"[a-z]{2}:[a-z0-9-]+", x) for x in t["off"]), t["typ"]
        assert len(t["off"]) == len(set(t["off"])), t["typ"]
        assert isinstance(t.get("max", 1), int) and t.get("max", 1) > 0, t["typ"]


def test_worst_case_fits_sheet():
    import split_for_sheet
    with open(CFG / "include_codes.csv", newline="", encoding="utf-8") as f:
        includes = sum(1 for r in csv.DictReader(f) if (r.get("code") or "").strip())
    worst = sum(t.get("max", CRIT["import"]["max_per_type"]) for t in TYPES) + includes
    assert worst <= split_for_sheet.PARTS * split_for_sheet.MAX_ROWS, f"{worst} products possible"


def test_sheet_constants_consistent():
    import split_for_sheet
    c = template_consts()
    assert c["PARTS"] == split_for_sheet.PARTS
    assert split_for_sheet.MAX_ROWS < c["BLOCK"]
    assert c["PARTS"] * c["BLOCK"] <= c["ROWS_OFF"]


def test_include_codes():
    names = {t["typ"] for t in TYPES}
    with open(CFG / "include_codes.csv", newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        assert r.fieldnames == ["code", "type", "note"]
        rows = [x for x in r if (x["code"] or "").strip()]
    assert all(x["code"].strip().isdigit() and x["type"].strip() in names for x in rows)
    assert len({x["code"] for x in rows}) == len(rows)


def test_dup_overrides():
    with open(CFG / "dup_overrides.csv", newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        assert r.fieldnames[:2] == ["code", "dup_of"]
        rows = list(r)
    assert all(x["code"].strip() and x["code"] != x["dup_of"] for x in rows)


def test_schema_keys_unique():
    for part in ("products", "own_extra", "recipes"):
        keys = [c["key"] for c in SCHEMA[part]]
        assert len(keys) == len(set(keys)), part
