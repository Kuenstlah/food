#!/usr/bin/env python3
"""Check data/*.csv for duplicate barcodes and schema errors.

Rules:
  - ownproducts.csv: code (or own id like M-001) must be unique.
  - ownproducts.csv code also in openfoodfacts.csv -> conflict, unless the row
    only carries own fields (note/phase/price/...) = annotation row.
  - Header must match config/schema.json.
Writes data/problems.md; exit code 1 if problems were found.
"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
schema = json.loads((ROOT / "config" / "schema.json").read_text(encoding="utf-8"))
prod_keys = [c["key"] for c in schema["products"]]
# ownproducts.csv = sheet columns (products without "sheet": false) + own_extra
own_keys = [c["key"] for c in schema["products"] if c.get("sheet", True)] + [c["key"] for c in schema["own_extra"]]
recipe_keys = [c["key"] for c in schema["recipes"]]
PRODUCT_DATA = [k for k in prod_keys if k not in ("code", "source")]


def read(name, expected):
    p = DATA / name
    if not p.exists():
        return [], [f"`{name}` fehlt"]
    with open(p, newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        rows = list(r)
        head = r.fieldnames or []
    errs = [] if head == expected else [f"`{name}`: Spalten weichen von schema.json ab"]
    return rows, errs


problems = []
off, e = read("openfoodfacts.csv", prod_keys); problems += e
own, e = read("ownproducts.csv", own_keys); problems += e
rec, e = read("recipes.csv", recipe_keys); problems += e

for name, rows, key in (("openfoodfacts.csv", off, "code"), ("ownproducts.csv", own, "code"), ("recipes.csv", rec, "id")):
    empty = [i + 2 for i, r in enumerate(rows) if not (r.get(key) or "").strip()]
    if empty:
        problems.append(f"`{name}`: leere `{key}` in Zeile(n) {empty[:20]}")
    for k, n in Counter(r[key] for r in rows if r.get(key)).items():
        if n > 1:
            problems.append(f"`{name}`: `{key}` {k} kommt {n}× vor")

off_codes = {r["code"] for r in off}
for i, r in enumerate(own, start=2):
    if r["code"] in off_codes and any((r.get(k) or "").strip() for k in PRODUCT_DATA):
        problems.append(f"`ownproducts.csv` Zeile {i}: Barcode {r['code']} existiert in OFF – "
                        "nur eigene Felder (Hinweis, Phase, Preis …) erlaubt")

out = DATA / "problems.md"
if problems:
    out.write_text("# Probleme\n\n" + "\n".join(f"- {p}" for p in problems) + "\n", encoding="utf-8")
    print("\n".join(problems))
    sys.exit(1)
out.write_text("# Probleme\n\nKeine.\n", encoding="utf-8")
print("OK")
