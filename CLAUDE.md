# Project memory – Kuenstlah/food

Low-sugar product database for a strict diet (sugar < 4.5 g/100 g, fat < 20 g/100 g).
Talk to the user in German, telegram style; code, comments, commits in English.
Commit messages: no Claude attribution lines (no `Co-Authored-By: Claude`, no `Claude-Session:`).

## Architecture (decided 2026-11-29)

- Source of truth = this repo. Google Sheet = view + manual notes. Old Claude Sheet artifact
  "Zuckerarme Produktliste" (claude.ai/artifact/KAtHSwNCpV6jRnE8ckzujG) is legacy, migrated.
- `data/openfoodfacts.csv`: extract from the OFF CSV export (DuckDB), DE + NL, per type max 100,
  sugar ≤ 10 g (products without sugar value dropped, missing fat kept: criteria.json
  keep_missing_*), OK products ranked first. Built by `scripts/off_export.py` in the GitHub Action
  (monthly, manual dispatch, on `config/` change). ~4.5k products, ~2 min run.
- `data/sheet/openfoodfacts_1..6.csv`: same data split for Google IMPORTDATA (size limit ~2 MB fails),
  without columns marked `"sheet": false` in schema.json (`off_categories`, ~1/3 of bytes). Same
  column set in OFF / Eigene / Repo-Eigene tabs and in `ownproducts.csv` (removed 2026-11-30).
- Action runs the export when any file under `config/` or `scripts/off_export.py` / `dedupe.py`
  was added/modified/removed in any commit of the push (git diff before..sha), plus monthly / manual.
- `tests/` (pytest, ~2 s, no download): dedupe rules, export end-to-end on synthetic OFF TSV in a
  tmp repo copy (limits, per-type max, includes, ranking), split, config consistency incl. worst
  case Σ max + includes ≤ sheet capacity. Runs first in the Action; failure = no data commit.
  Run locally: `pip install duckdb pytest && python -m pytest -q tests`.
- `data/ownproducts.csv`: own products (`M-xxx` ids or barcodes) + annotation rows for OFF barcodes
  (only own fields filled). 261 rows migrated from the old sheet: 11 annotations, 250 own products.
  `type` filled 2026-11-30 by name rules for 200 own products (Claude's proposal, user reviews);
  50 stay empty (fresh fruit/veg, eggs, alcohol, restaurant, honey, rice: no matching type).
- `data/recipes.csv`: empty so far.
- `scripts/dedupe.py` (used by off_export, per type, before the max-100 limit): near-duplicates =
  same brand+type, nutrients ±0.5 g/±5 kcal, name ratio ≥ 0.75, same variant words (synonyms,
  compounds; natur/original/bio ignored); star clustering, kept = DE > most complete > newest.
  Removed rows → `data/duplicates.md` + `.csv`. Overrides: `config/dup_overrides.csv`
  (`code,,note` = keep, `code,main,note` = force). Decided 2026-11-29: remove, not just mark.
- `scripts/validate.py`: duplicate barcodes → `data/problems.md` + GitHub issue, run fails.
- `config/types.json` (48 product types → OFF category tags), `criteria.json`, `schema.json`
  (column keys, German `short` labels). Changing schema shifts sheet columns → regenerate template.
- `scripts/build_sheet_template.py` → `templates/Food.xlsx` + `docs/sheet-formulas.md`
  (German `;` syntax). Edit the generator, never the outputs.

## Decisions

- Duplicate barcode = problem to report, no silent precedence (sheet `Eigene` wins only in the view).
- Notes live in `ownproducts.csv` or sheet tab `Eigene`; user uploads `Eigene` as CSV when Claude needs it.
- Alcohol % and raw OFF categories hidden in the overview; stores (OFF) and available_at merged into "Märkte".
- Workspace cannot reach static.openfoodfacts.org or Google APIs (proxy) → heavy jobs run in the Action.
- Data license: ODbL (OFF), attribution in README.

## Google Sheet lessons (formulas imported from xlsx)

- Open ranges (`A2:A`) break on import → always bounded (`A2:A6000`).
- ARRAYFORMULA around LET/MAKEARRAY broke column counts → use MAP/LAMBDA instead.
- Avoid LET names equal to tab names (`off` vs tab `OFF`); use prefixed names (`dOff`, `pB`).
- FILTER without hits errors → wrap in IFNA.
- Google Sheets has NO DROP/TAKE (Excel-only) → skip header via LET(dI,IMPORTDATA(…),FILTER(dI,SEQUENCE(ROWS(dI))>1)).
  This was why only OFF part 1 showed (762 rows): IFERROR swallowed #NAME of DROP for parts 2–6.
- One IMPORTDATA per cell: OFF part i at OFF!A{2+(i-1)*1000}; row 1 = German headers (same as edit
  tabs); marker "Ende Importbereich" below forces grid size.
- HYPERLINK inside LET/MAP lost its link after import → Übersicht!A2 = own top-level
  ARRAYFORMULA(HYPERLINK) over hidden raw "Code" column; main LET result starts in B2.
- Testing via Google Sheets connector (test account, sheet "Food" 1oc_-Ydq-RKvk78FEs4jq3Udzb4K5EyEBoSGeHE0ze4c,
  no create/Drive tool): API formulas need locale syntax (de_DE: `;`), English function names.
  Tested 2026-11-30 OK with Eigene test rows: status, country filter, phase fallback, notes, hyperlink.
  IMPORTDATA needs a one-time "Zugriff erlauben" per spreadsheet in a desktop browser (else #REF!).
- LibreOffice lacks IMPORTDATA/MAKEARRAY/MAP.

## Open (as of 2026-11-30)

- User's real sheet: re-import current `templates/Food.xlsx` (structure changed: no OFF categories
  column, barcode link in A, Food.xlsx name); check imports after "Zugriff erlauben".
- Test sheet: IMPORTDATA not yet allowed by user → import + overview speed with real data untested.
  Test rows M-T1..M-T3 + 4056489108351 still in its tab Eigene.
- Phase defaults per type in config/types.json: proposed by Claude, user to correct (unclear:
  carbonated drinks, tofu).
- OFF tags must be canonical taxonomy ids (OFF categories.txt on GitHub, reachable from workspace;
  synonyms like `en:cooked-hams` never match). Verified 2026-11-30 via type_report.
- Own products also in OFF (12 candidates found 2026-11-30, brand + name ≥ 0.75 + same variants):
  user to confirm; confirmed → barcode into include_codes.csv, own row becomes annotation row.
- Rejected 2026-11-30: merge own products in Python (sheet must stay editable), status in Python
  (sheet flexibility), limit only on OK products.
- 2026-11-30: per-type `max` in types.json (200 for Skyr, Griech. Joghurt, Quark, Hüttenkäse,
  Frischkäse, Mozzarella, Kochschinken, Wurstaufschnitt; Claude's pick, user may adjust). Sheet holds
  max 6×999 rows (split_for_sheet fails above) → keep total < ~5.9k. `config/include_codes.csv`
  (code,type,note) forces OFF barcodes into a type, outside the limit; included rows count as
  `*included*` in type_report.
- Optimisation backlog (not decided): duplicates own vs OFF; ingredients cut to ~300 chars in sheet files; run summary issue.
- Usage estimate (% of Claude limits for import/updates) still owed.
