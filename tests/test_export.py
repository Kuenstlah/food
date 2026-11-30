"""End-to-end off_export.py on a synthetic OFF export in an isolated repo copy."""
import json

import pytest

from conftest import off_row, read_csv, run, write_off

pytest.importorskip("duckdb")


def set_types(repo, types):
    (repo / "config" / "types.json").write_text(json.dumps(types, ensure_ascii=False), encoding="utf-8")


TYPES = [
    {"typ": "Skyr", "kat": "Milch", "off": ["en:skyrs"], "phase": "Alltag", "max": 3},
    {"typ": "Quark", "kat": "Milch", "off": ["en:quarks"], "phase": "Alltag"},
]


def export(repo, rows, includes=""):
    set_types(repo, TYPES)
    crit = json.loads((repo / "config" / "criteria.json").read_text(encoding="utf-8"))
    crit["import"]["max_per_type"] = 2
    (repo / "config" / "criteria.json").write_text(json.dumps(crit), encoding="utf-8")
    (repo / "config" / "include_codes.csv").write_text("code,type,note\n" + includes, encoding="utf-8")
    src = write_off(repo / "off.csv", rows)
    return run(repo, "off_export.py", "--src", str(src))


def codes(repo, type_=None):
    return [r["code"] for r in read_csv(repo / "data" / "openfoodfacts.csv") if type_ in (None, r["type"])]


def report(repo):
    return {(r["type"], r["tag"]): int(r["products"]) for r in read_csv(repo / "data" / "type_report.csv")}


def test_limits_ranking_and_filters(repo):
    rows = [off_row(f"10{i}", f"Skyr {i}", "en:skyrs", sugar=1 + i) for i in range(5)]  # 10,11,12 OK; 13,14 not
    rows += [off_row(f"20{i}", f"Quark {i}", "en:quarks", sugar=6 - i) for i in range(4)]
    rows += [off_row("300", "Quark sweet", "en:quarks", sugar=12),             # above import limit
             off_row("301", "Quark FR", "en:quarks", country="en:france")]     # wrong country
    p = export(repo, rows)
    assert p.returncode == 0, p.stderr
    assert codes(repo, "Skyr") == ["100", "101", "102"]       # per-type max 3, lowest sugar first
    assert codes(repo, "Quark") == ["203", "202"]              # global max 2, OK products first
    assert report(repo)[("Quark", "*selected*")] == 2


def test_duplicates_take_no_slots(repo):
    rows = [off_row("100", "Skyr Natur 450g", "en:skyrs", brand="Lidl"),
            off_row("101", "Skyr Natur 1kg", "en:skyrs", brand="Lidl"),
            off_row("102", "Skyr Vanille", "en:skyrs", brand="Lidl"),
            off_row("103", "Skyr Erdbeere", "en:skyrs", brand="Lidl")]
    assert export(repo, rows).returncode == 0
    assert len(codes(repo, "Skyr")) == 3
    assert len(read_csv(repo / "data" / "duplicates.csv")) == 1


def test_includes_bypass_all_filters(repo):
    rows = [off_row(f"20{i}", f"Quark {i}", "en:quarks") for i in range(3)]
    rows += [off_row("900", "Odd product", "en:other", sugar=30, country="en:france"),
             off_row("901", "Quark 0 copy", "en:quarks", brand="Brand200")]  # would be a duplicate of 200
    p = export(repo, rows, "900,Quark,x\n901,Quark,y\n555,Quark,not in export\n")
    assert p.returncode == 0, p.stderr
    q = codes(repo, "Quark")
    assert {"900", "901"} <= set(q) and len(q) == 4      # 2 included + global max 2
    assert report(repo)[("Quark", "*included*")] == 2
    assert "555" in p.stdout


def test_included_product_only_in_its_type(repo):
    rows = [off_row("100", "Skyr-Quark", "en:skyrs,en:quarks")]
    assert export(repo, rows, "100,Quark,x\n").returncode == 0
    assert codes(repo, "Skyr") == [] and codes(repo, "Quark") == ["100"]


def test_missing_sugar_dropped_missing_fat_kept(repo):
    rows = [off_row("100", "Skyr a", "en:skyrs", sugar=None),
            off_row("101", "Skyr b", "en:skyrs", fat=None)]
    assert export(repo, rows, "102,Skyr,x\n").returncode == 0
    assert codes(repo, "Skyr") == ["101"]


def test_include_without_sugar_kept(repo):
    rows = [off_row("100", "Skyr a", "en:skyrs", sugar=None)]
    assert export(repo, rows, "100,Skyr,x\n").returncode == 0
    assert codes(repo, "Skyr") == ["100"]


@pytest.mark.parametrize("line,msg", [("abc,Quark,x", "barcode"), ("123,Nope,x", "unknown type")])
def test_invalid_includes_fail(repo, line, msg):
    p = export(repo, [off_row("100", "Skyr", "en:skyrs")], line + "\n")
    assert p.returncode != 0 and msg in p.stderr
