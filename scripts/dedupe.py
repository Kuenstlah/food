#!/usr/bin/env python3
"""Near-duplicate detection, used by off_export.py before the per-type limit.

Same product, several barcodes (pack sizes, relabels, re-entries). Two rows are
duplicates when they share brand + type, their nutrients are close, their names
are similar (brand words and amounts ignored) and they name the same variants
(zero/light, flavours, meat, herbs … – synonyms and compounds count as one).

Clustering is star-shaped, not transitive: rows are ranked (DE first, most
complete, newest); each row is compared with the main rows found so far only.

Manual overrides: config/dup_overrides.csv
  code,dup_of,note
  4056489108351,20067397,same buttermilk   -> always a duplicate of 20067397
  8711327550919,,peach is its own product   -> never treated as duplicate

CLI: python scripts/dedupe.py  -> counts near-duplicates left in openfoodfacts.csv
"""
import csv
import re
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OVERRIDES = ROOT / "config" / "dup_overrides.csv"
OFF_URL = "https://world.openfoodfacts.org/product/"

# max absolute difference per 100 g
TOLERANCE = {"sugars": 0.5, "fat": 0.5, "proteins": 0.5, "energy_kcal": 5}
NAME_RATIO = 0.75
WORD = r"[a-zäöüßéèàç]+"

# variant words: same group = same variant; words not listed (natur, original, bio …) are ignored
VARIANT_GROUPS = """
zero zuckerfrei sugarfree suikervrij | light leicht lite | laktosefrei lactosevrij lactosefree | vegan
peach pfirsich perzik | mango | lemon zitrone citroen | lime limette | orange sinaasappel
apple apfel appel | cherry kirsch kirsche kers | strawberry erdbeer erdbeere aardbei
raspberry himbeer himbeere framboos | vanilla vanille vaniglia | chocolate schoko schokolade chocolade choco
caramel karamell | coconut kokos | banana banane | blueberry heidelbeer heidelbeere blaubeer
green grün gruen groen | black schwarz | white weiß weiss | sparkling spritzig | hot scharf
curry | paprika | garlic knoblauch | herbs kräuter kruiden | chicken huhn hähnchen kip poulet
beef rind rinder | turkey pute puten truthahn | vegetable gemüse groente | salted gesalzen
unsalted ungesalzen | mint minze | ginger ingwer | koriander coriander | passionfruit maracuja passion
"""
SYN = {w: grp.split()[0] for grp in VARIANT_GROUPS.replace("\n", "|").split("|") if grp.strip()
       for w in grp.split()}
SYN_KEYS = sorted(SYN, key=len, reverse=True)


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def brand_key(brands):
    return (brands or "").split(",")[0].strip().lower()


def name_key(name, brands):
    s = re.sub(r"\d+[.,]?\d*\s*(%|g|kg|ml|cl|l)\b", " ", (name or "").lower())
    brand_words = set(re.findall(WORD, (brands or "").lower()))
    return " ".join(w for w in re.findall(WORD, s) if w not in brand_words)


def variants(name):
    out = set()
    for w in re.findall(WORD, (name or "").lower()):
        for k in SYN_KEYS:  # also inside compounds: rindfleisch, tuinkruidenbouillon
            if w == k or (len(k) >= 4 and k in w):
                out.add(SYN[k])
                break
    return out


def _prep(r):
    if "_n" not in r:
        r["_n"] = {k: num(r.get(k)) for k in TOLERANCE}
        r["_name"] = name_key(r["product_name"], r["brands"])
        r["_var"] = variants(r["product_name"])
    return r


def close(a, b):
    for k, tol in TOLERANCE.items():
        x, y = a["_n"][k], b["_n"][k]
        if x is None or y is None or abs(x - y) > tol:
            return False
    if a["_var"] != b["_var"]:
        return False
    return SequenceMatcher(None, a["_name"], b["_name"]).ratio() >= NAME_RATIO


def main_rank(r):
    """Higher = better main candidate."""
    filled = sum(1 for k, v in r.items() if not k.startswith("_") and isinstance(v, str) and v.strip())
    return ("DE" in (r.get("countries") or "").split(", "), filled, r.get("last_modified") or "")


def load_overrides(path=OVERRIDES):
    """-> (keep: set of codes, force: {code: main_code})"""
    keep, force = set(), {}
    if path.exists():
        with path.open(encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                code, main = (r.get("code") or "").strip(), (r.get("dup_of") or "").strip()
                if not code:
                    continue
                if main:
                    force[code] = main
                else:
                    keep.add(code)
    return keep, force


def find(rows, keep=frozenset(), force=None):
    """rows: product dicts (schema keys). -> {dup_code: (main_code, "auto"|"manual")}"""
    force = force or {}
    dups = {c: (m, "manual") for c, m in force.items()}
    buckets = defaultdict(list)
    for r in rows:
        if r["code"] in force:
            continue
        b = brand_key(r["brands"])
        if b:
            buckets[(b, r["type"])].append(_prep(r))
    for items in buckets.values():
        mains = []
        for r in sorted(items, key=main_rank, reverse=True):
            if r["code"] not in keep:
                hit = next((g for g in mains if close(g, r)), None)
                if hit is not None:
                    dups[r["code"]] = (hit["code"], "auto")
                    continue
            mains.append(r)
    present = {r["code"] for r in rows}
    return {c: v for c, v in dups.items() if c in present}


def write_report(dups, by_code, keep, total):
    """dups: {code: (main, reason)} for removed rows; by_code: code -> row (dups and mains)."""
    groups = defaultdict(list)
    for c, (m, why) in dups.items():
        groups[m].append((c, why))
    with (DATA / "duplicates.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["code", "dup_of", "reason", "product_name", "main_name"])
        for m in sorted(groups):
            for c, why in groups[m]:
                w.writerow([c, m, why, by_code[c]["product_name"], by_code.get(m, {}).get("product_name", "")])

    def cell(code):
        r = by_code.get(code)
        if not r:
            return f"{code} (not in export)"
        return (f"[{code}]({OFF_URL}{code}) {r['product_name']} "
                f"({r.get('countries') or '-'}, {(r.get('last_modified') or '')[:7]})").replace("|", "/")

    order = sorted(groups, key=lambda m: (by_code.get(m, {}).get("type", ""), by_code.get(m, {}).get("brands", "").lower()))
    lines = [
        "# Duplicates",
        "",
        f"{len(dups)} rows removed as duplicates, {len(groups)} groups, {total} products kept. "
        f"{len(keep)} codes marked as no duplicate. Generated by `scripts/off_export.py` (`scripts/dedupe.py`).",
        "",
        "Wrong? Add a line to `config/dup_overrides.csv`: `code,,note` = no duplicate, "
        "`code,main_code,note` = duplicate.",
        "",
        "| Type | Brand | Kept | Removed | Zucker / Fett / kcal |",
        "|---|---|---|---|---|",
    ]
    for m in order:
        r = by_code.get(m, {})
        removed = "<br>".join(cell(c) + (" *manual*" if why == "manual" else "") for c, why in groups[m])
        lines.append(f"| {r.get('type', '')} | {(r.get('brands') or '').split(',')[0]} | {cell(m)} | {removed} | "
                     f"{r.get('sugars', '')} / {r.get('fat', '')} / {r.get('energy_kcal', '')} |")
    (DATA / "duplicates.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    with (DATA / "openfoodfacts.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    keep, force = load_overrides()
    print(f"{len(find(rows, keep, force))} near-duplicates left in openfoodfacts.csv ({len(rows)} rows)")
