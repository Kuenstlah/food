#!/usr/bin/env python3
"""Extract a filtered product list from the Open Food Facts CSV export.

Reads config/types.json (optional per-type "max" overrides import.max_per_type),
config/criteria.json and config/include_codes.csv (code,type,note: always imported into that
type, ignoring country, category, nutrient limits, duplicates and the per-type limit), writes:
  data/openfoodfacts.csv   products (schema.json "products" columns)
  data/type_report.csv     hits per type and per OFF category tag
  data/duplicates.md/.csv  near-duplicates removed before the per-type limit
Usage:
  python scripts/off_export.py [--src PATH_OR_URL] [--keep-download]
"""
import argparse
import csv
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dedupe  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CFG = ROOT / "config"
DATA = ROOT / "data"
UA = "KFood/1.0"

OFF_COLS = [
    "code", "product_name", "brands", "stores", "countries_tags", "quantity",
    "serving_size", "energy-kcal_100g", "fat_100g", "saturated-fat_100g",
    "carbohydrates_100g", "sugars_100g", "fiber_100g", "proteins_100g",
    "salt_100g", "polyols_100g", "alcohol_100g", "additives_tags", "labels_tags",
    "allergens", "traces_tags", "nutriscore_grade", "nova_group",
    "categories_tags", "ingredients_text", "last_modified_t",
]

SWEETENERS = {
    "en:e420": "Sorbit", "en:e421": "Mannit", "en:e950": "Acesulfam-K",
    "en:e951": "Aspartam", "en:e952": "Cyclamat", "en:e953": "Isomalt",
    "en:e954": "Saccharin", "en:e955": "Sucralose", "en:e957": "Thaumatin",
    "en:e959": "Neohesperidin", "en:e960": "Steviolglycoside",
    "en:e960a": "Steviolglycoside", "en:e961": "Neotam", "en:e962": "Aspartam-Acesulfam",
    "en:e964": "Polyglycitol", "en:e965": "Maltit", "en:e966": "Lactit",
    "en:e967": "Xylit", "en:e968": "Erythrit", "en:e969": "Advantam",
}
LACTOSE_FREE = {"en:no-lactose", "en:lactose-free", "de:laktosefrei"}


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def download(url: str, dest: Path) -> Path:
    if dest.exists() and time.time() - dest.stat().st_mtime < 20 * 3600:
        log("using cached", dest)
        return dest
    log("downloading", url)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    tmp = dest.with_suffix(".part")
    with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done, last = 0, 0
        while chunk := r.read(1 << 20):
            f.write(chunk)
            done += len(chunk)
            if done - last > 100 << 20:
                last = done
                log(f"  {done >> 20} MB" + (f" / {total >> 20} MB" if total else ""))
    tmp.replace(dest)
    return dest


def num(v):
    if v in (None, ""):
        return None
    try:
        x = float(str(v).replace(",", "."))
    except ValueError:
        return None
    return x if x >= 0 else None


def fmt(x):
    return "" if x is None else (f"{x:.2f}".rstrip("0").rstrip("."))


def tags(v):
    return [t.strip() for t in (v or "").split(",") if t.strip()]


def clean(v, limit=None):
    s = " ".join(str(v or "").replace("\\n", " ").replace("\\t", " ").split())
    return s[:limit] if limit else s

COUNTRY = {"en:germany": "DE", "en:netherlands": "NL", "en:austria": "AT", "en:switzerland": "CH",
           "en:belgium": "BE", "en:france": "FR", "en:luxembourg": "LU", "en:denmark": "DK",
           "en:poland": "PL", "en:italy": "IT", "en:spain": "ES", "en:united-kingdom": "UK"}


def short_tags(v, mapping=None, limit=300):
    """'en:no-lactose,de:bio' -> 'no lactose, bio' (country tags -> ISO codes)."""
    out = []
    for t in tags(v):
        if mapping and t in mapping:
            out.append(mapping[t])
        else:
            out.append(t.split(":", 1)[-1].replace("-", " "))
    return ", ".join(dict.fromkeys(out))[:limit]


def to_row(t, r):
    """OFF export row -> schema "products" row."""
    add = tags(r["additives_tags"])
    lab = tags(r["labels_tags"])
    lm = r["last_modified_t"]
    return {
        "code": r["code"], "product_name": clean(r["product_name"], 200),
        "brands": clean(r["brands"], 120), "type": t["typ"], "category": t["kat"],
        "sugars": fmt(r["_sugar"]), "fat": fmt(r["_fat"]), "proteins": fmt(r["_prot"]),
        "carbohydrates": fmt(num(r["carbohydrates_100g"])),
        "fiber": fmt(num(r["fiber_100g"])),
        "saturated_fat": fmt(num(r["saturated-fat_100g"])),
        "salt": fmt(num(r["salt_100g"])),
        "energy_kcal": fmt(num(r["energy-kcal_100g"])),
        "polyols": fmt(num(r["polyols_100g"])),
        "alcohol": fmt(num(r["alcohol_100g"])),
        "sweeteners": ", ".join(dict.fromkeys(SWEETENERS[a] for a in add if a in SWEETENERS)),
        "lactose_free": "Ja" if LACTOSE_FREE & set(lab) else "",
        "allergens": short_tags(r["allergens"], limit=200), "traces": short_tags(r["traces_tags"], limit=200),
        "labels": short_tags(r["labels_tags"]),
        "nutriscore": clean(r["nutriscore_grade"]).upper() if (r["nutriscore_grade"] or "") in "abcde" and r["nutriscore_grade"] else "",
        "nova": clean(r["nova_group"]),
        "quantity": clean(r["quantity"], 60), "serving_size": clean(r["serving_size"], 60),
        "stores": clean(r["stores"], 150), "countries": short_tags(r["countries_tags"], COUNTRY, 200),
        "off_categories": clean(r["categories_tags"], 400),
        "ingredients": clean(r["ingredients_text"], 800),
        "last_modified": datetime.fromtimestamp(int(lm), timezone.utc).strftime("%Y-%m-%d") if (lm or "").isdigit() else "",
        "source": "OFF",
    }


def load_includes(types, path=CFG / "include_codes.csv"):
    """-> {code: type name}; non-barcode codes or unknown types stop the run."""
    inc = {}
    if not path.exists():
        return inc
    names = {t["typ"] for t in types}
    with path.open(encoding="utf-8", newline="") as f:
        for n, r in enumerate(csv.DictReader(f), 2):
            code, typ = (r.get("code") or "").strip(), (r.get("type") or "").strip()
            if not code:
                continue
            if not code.isdigit():
                sys.exit(f"{path.name}:{n}: code must be a barcode: {code!r}")
            if typ not in names:
                sys.exit(f"{path.name}:{n}: unknown type {typ!r} (see config/types.json)")
            inc[code] = typ
    return inc


def load_rows(src: Path, countries, all_tags, include=()):
    cols = ", ".join(f'"{c}"' for c in OFF_COLS)
    where = " OR ".join(f"countries_tags LIKE '%{c}%'" for c in countries)
    cats = " OR ".join(f"list_contains(string_split(categories_tags, ','), '{t}')" for t in sorted(all_tags))
    match = f"({where}) AND ({cats})"
    if include:  # digits only (load_includes) -> safe to inline
        match = f"({match}) OR code IN ({', '.join(repr(c) for c in sorted(include))})"
    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    log("scanning export with DuckDB …")
    q = f"""
        SELECT {cols} FROM read_csv('{src.as_posix()}',
            delim='\t', header=true, quote='', escape='', all_varchar=true,
            ignore_errors=true, null_padding=true, strict_mode=false,
            max_line_size=10000000)
        WHERE ({match}) AND coalesce(product_name,'') <> ''
    """
    cur = con.execute(q)
    names = [d[0] for d in cur.description]
    rows = [dict(zip(names, r)) for r in cur.fetchall()]
    log(f"{len(rows)} products in {countries} matching type tags")
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", help="local .csv/.csv.gz or URL (default: criteria.source_url)")
    ap.add_argument("--cache", default=str(ROOT / ".cache"), help="download folder")
    args = ap.parse_args()

    types = json.loads((CFG / "types.json").read_text(encoding="utf-8"))
    crit = json.loads((CFG / "criteria.json").read_text(encoding="utf-8"))
    schema = json.loads((CFG / "schema.json").read_text(encoding="utf-8"))
    imp, st = crit["import"], crit["status"]

    src = args.src or crit["source_url"]
    if src.startswith("http"):
        cache = Path(args.cache)
        cache.mkdir(parents=True, exist_ok=True)
        src = download(src, cache / Path(src).name)
    include = load_includes(types)
    rows = load_rows(Path(src), crit["countries"], {t for x in types for t in x["off"]}, include)
    found = {r["code"] for r in rows}
    missing_inc = sorted(set(include) - found)
    if missing_inc:
        log("include_codes not in OFF export (or without name):", ", ".join(missing_inc))

    for r in rows:
        r["_cats"] = set(tags(r["categories_tags"]))
        r["_sugar"] = num(r["sugars_100g"])
        r["_fat"] = num(r["fat_100g"])
        r["_prot"] = num(r["proteins_100g"])

    def in_limits(r):
        s, f = r["_sugar"], r["_fat"]
        if s is None or f is None:
            if imp["keep_missing_nutrients"] and not (s is not None and s > imp["sugar_max_100g"]):
                return True
            if s is None:
                return False
        if imp["sugar_max_100g"] is not None and s is not None and s > imp["sugar_max_100g"]:
            return False
        if imp["fat_max_100g"] is not None and f is not None and f > imp["fat_max_100g"]:
            return False
        return True

    def rank(r, cat):
        drink = cat == st["drinks_category"]
        smax = st["drinks_sugar_ok_below"] if drink else st["sugar_ok_below"]
        fmax = st["drinks_fat_ok_below"] if drink else st["fat_ok_below"]
        s, f = r["_sugar"], r["_fat"]
        missing = s is None or f is None
        ok = not missing and s < smax and f < fmax
        return (0 if ok else (2 if missing else 1), s if s is not None else 99,
                f if f is not None else 99, -(r["_prot"] or 0))

    keep, force = dedupe.load_overrides()
    all_dups, by_code = {}, {}
    inc_rows = {r["code"]: r for r in rows if r["code"] in include}
    seen, out, report = set(inc_rows), [], []  # included products belong only to their configured type
    for t in types:
        want = set(t["off"])
        for tag in t["off"]:
            report.append({"type": t["typ"], "tag": tag,
                           "products": sum(1 for r in rows if tag in r["_cats"] and r["code"] not in include)})
        forced = sorted((r for c, r in inc_rows.items() if include[c] == t["typ"]), key=lambda r: rank(r, t["kat"]))
        cand = [r for r in rows if r["_cats"] & want and r["code"] not in seen and in_limits(r)]
        built = {r["code"]: to_row(t, r) for r in forced + cand}
        # before the limit: duplicates take no slots; included products are never removed
        dups = dedupe.find(list(built.values()), keep | {r["code"] for r in forced}, force)
        uniq = [r for r in cand if r["code"] not in dups]
        uniq.sort(key=lambda r: rank(r, t["kat"]))
        pick = forced + uniq[: t.get("max", imp["max_per_type"])]
        picked = {r["code"] for r in pick}
        report.append({"type": t["typ"], "tag": "*included*", "products": len(forced)})
        report.append({"type": t["typ"], "tag": "*selected*", "products": len(pick)})
        report.append({"type": t["typ"], "tag": "*duplicates*", "products": len(dups)})
        for r in pick:
            seen.add(r["code"])
            out.append(built[r["code"]])
        seen.update(dups)
        for c, (m, why) in dups.items():
            if m in picked:  # report only duplicates of products that made it into the list
                all_dups[c] = (m, why)
                by_code[c], by_code[m] = built[c], built[m]
        log(f"{t['typ']:<38} candidates {len(cand):>5}  duplicates {len(dups):>4}  "
            f"included {len(forced):>2}  selected {len(pick):>3}")

    keys = [c["key"] for c in schema["products"]]
    DATA.mkdir(exist_ok=True)
    with open(DATA / "openfoodfacts.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")  # dedupe adds _helper keys
        w.writeheader()
        for row in out:
            w.writerow(row)
    with open(DATA / "type_report.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["type", "tag", "products"])
        w.writeheader()
        w.writerows(report)
    dedupe.write_report(all_dups, by_code, keep, len(out))
    log(f"wrote {len(out)} products -> data/openfoodfacts.csv, {len(all_dups)} duplicates -> data/duplicates.md")
    zero = [x for x in report if not x["tag"].startswith("*") and x["products"] == 0]
    if zero:
        log("tags without products:", ", ".join(x["tag"] for x in zero))


if __name__ == "__main__":
    sys.exit(main())
