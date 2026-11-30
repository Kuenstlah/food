# food

Low-sugar product list (sugar < 4.5 g / 100 g, fat < 20 g) built from Open Food Facts plus own entries.

## Files

| Path | Content | Updated by |
|---|---|---|
| `data/openfoodfacts.csv` | extract from the OFF export (DE + NL, per type, max 100) | GitHub Action, monthly + manual |
| `data/ownproducts.csv` | own products and annotation rows for OFF barcodes | manual / chat |
| `data/recipes.csv` | recipes, ingredients as `code:grams` or `type:grams`, separated by `;` | manual / chat |
| `data/type_report.csv` | hits per type and OFF category tag | Action |
| `data/duplicates.md` / `.csv` | near-duplicates removed from the export (same brand/type, close nutrients, similar name, same variant) | Action |
| `config/dup_overrides.csv` | manual fixes: `code,,note` = no duplicate, `code,main_code,note` = duplicate | manual |
| `data/problems.md` | duplicate barcodes, schema errors | Action (also opened as issue) |
| `config/types.json` | product type → OFF category tags, optional `max` (per-type limit, default `max_per_type`) | manual |
| `config/include_codes.csv` | `code,type,note`: OFF barcode always imported into that type (ignores country, category, nutrient limits, duplicates, per-type limit) | manual |
| `config/criteria.json` | countries, import limits, status thresholds | manual |
| `config/schema.json` | column schema for all CSVs | manual |

## Rules

- `ownproducts.csv`: a barcode that exists in `openfoodfacts.csv` may only carry own fields
  (note, phase, price, status_manual, omit_ok, available_at, portion_g). Anything else = conflict.
- Products without barcode get an own id: `M-001`, `M-002`, …
- Duplicates are removed before the per-type limit, so they take no slots. Wrong match → `config/dup_overrides.csv`.
- Do not edit `openfoodfacts.csv` by hand – it is overwritten on every run.

## Run locally

```
pip install duckdb
python scripts/off_export.py              # downloads ~1 GB export to .cache/
python scripts/split_for_sheet.py
python scripts/validate.py
```

## License

Product data from [Open Food Facts](https://world.openfoodfacts.org), available under the
[Open Database License (ODbL)](https://opendatacommons.org/licenses/odbl/1-0/).
Individual contents under the Database Contents License. This derived database is
published under the ODbL as well.
