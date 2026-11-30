import csv
import json

from conftest import read_csv, run


def write_products(repo, n):
    schema = json.loads((repo / "config" / "schema.json").read_text(encoding="utf-8"))
    keys = [c["key"] for c in schema["products"]]
    with open(repo / "data" / "openfoodfacts.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for i in range(n):
            w.writerow({k: f"{k}-{i}" for k in keys} | {"code": str(1000 + i)})
    return schema


def test_split_keeps_all_rows_in_order_and_drops_hidden_columns(repo):
    schema = write_products(repo, 2500)
    p = run(repo, "split_for_sheet.py")
    assert p.returncode == 0, p.stderr
    import split_for_sheet
    parts = [read_csv(repo / "data" / "sheet" / f"openfoodfacts_{i}.csv")
             for i in range(1, split_for_sheet.PARTS + 1)]
    rows = [r for part in parts for r in part]
    assert [r["code"] for r in rows] == [str(1000 + i) for i in range(2500)]
    hidden = {c["key"] for c in schema["products"] if not c.get("sheet", True)}
    assert hidden and not hidden & set(rows[0])


def test_split_fails_above_sheet_capacity(repo):
    import split_for_sheet
    write_products(repo, split_for_sheet.PARTS * split_for_sheet.MAX_ROWS + 50)
    p = run(repo, "split_for_sheet.py")
    assert p.returncode != 0 and "rows" in p.stderr
