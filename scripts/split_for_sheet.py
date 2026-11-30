#!/usr/bin/env python3
"""Split data/openfoodfacts.csv into fixed-count parts for Google Sheets IMPORTDATA.

IMPORTDATA rejects large files ("resource ... larger than allowed"), so the sheet
imports data/sheet/openfoodfacts_1.csv … _N.csv and stacks them.
Always writes exactly PARTS files (unused parts = header only), so the sheet
formula never changes. Fails if a part would exceed MAX_BYTES.
"""
import csv
import json
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "openfoodfacts.csv"
OUT = ROOT / "data" / "sheet"
PARTS = 6
MAX_BYTES = 700_000
SCHEMA = json.loads((Path(__file__).resolve().parent.parent / "config" / "schema.json").read_text(encoding="utf-8"))
DROP = {c["key"] for c in SCHEMA["products"] if not c.get("sheet", True)}
MAX_ROWS = 999          # sheet places part i at row 2 + (i-1)*1000 (build_sheet_template BLOCK)


def encode(header, rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    return buf.getvalue().encode("utf-8")


def main():
    with open(SRC, newline="", encoding="utf-8") as f:
        r = csv.reader(f)
        header = next(r)
        rows = list(r)
    # columns marked "sheet": false in schema.json (raw OFF category tags, ~1/3 of the bytes)
    # are only needed in off_export -> not in the sheet files
    keep = [i for i, k in enumerate(header) if k not in DROP]
    header = [header[i] for i in keep]
    rows = [[row[i] for i in keep] for row in rows]
    sizes = [len(encode([], [row])) for row in rows]
    target = max(sum(sizes) // PARTS + 1, 1)
    parts, cur, cur_size = [], [], 0
    for row, s in zip(rows, sizes):
        if cur and cur_size + s > target and len(parts) < PARTS - 1:
            parts.append(cur)
            cur, cur_size = [], 0
        cur.append(row)
        cur_size += s
    parts.append(cur)
    parts += [[] for _ in range(PARTS - len(parts))]

    OUT.mkdir(parents=True, exist_ok=True)
    for i, p in enumerate(parts, 1):
        data = encode(header, p)
        if len(data) > MAX_BYTES:
            sys.exit(f"part {i} has {len(data)} bytes > {MAX_BYTES}: raise PARTS")
        if len(p) > MAX_ROWS:
            sys.exit(f"part {i} has {len(p)} rows > {MAX_ROWS}: raise PARTS / BLOCK")
        (OUT / f"openfoodfacts_{i}.csv").write_bytes(data)
        print(f"openfoodfacts_{i}.csv  rows {len(p):>5}  {len(data) // 1024} KB")


if __name__ == "__main__":
    main()
