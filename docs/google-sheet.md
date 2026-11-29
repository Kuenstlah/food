# Google Sheet setup

Assumption: sheet locale **Deutschland** → formula separator `;`, decimal comma.
`IMPORTDATA(...; ","; "en_US")` parses the repo CSVs with decimal points correctly.
IMPORTDATA refreshes about every hour.

Base URL: `https://raw.githubusercontent.com/Kuenstlah/food/main/data/`

## Tabs

| Tab | Content | Editable |
|---|---|---|
| `Übersicht` | all products combined + status + OFF link | no (formula) |
| `Eigene` | own products / notes, same columns as `ownproducts.csv` | yes |
| `OFF` | `openfoodfacts.csv` | no |
| `Repo-Eigene` | `ownproducts.csv` | no |
| `Kriterien` | thresholds as named ranges | yes |
| `Rezepte Übersicht` | all recipes combined | no |
| `Rezepte eigene` | own recipes, same columns as `recipes.csv` | yes |
| `Rezepte Repo` | `recipes.csv` | no |

Column layout (A–AL, from `config/schema.json`):
A code · B product_name · C brands · D type · E category · F sugars · G fat · H proteins ·
I carbohydrates · J fiber · K saturated_fat · L salt · M energy_kcal · N polyols · O alcohol ·
P sweeteners · Q lactose_free · R allergens · S traces · T labels · U nutriscore · V nova ·
W quantity · X serving_size · Y stores · Z countries · AA off_categories · AB ingredients ·
AC last_modified · AD source · **own:** AE note · AF phase · AG price · AH status_manual ·
AI omit_ok · AJ available_at · AK portion_g · AL sugar_alcohols

## 1. Import tabs

`OFF!A1` – IMPORTDATA rejects the full file (too large), so the Action writes 6 parts to `data/sheet/`:
```
=VSTACK(IMPORTDATA("https://raw.githubusercontent.com/Kuenstlah/food/main/data/sheet/openfoodfacts_1.csv"; ","; "en_US");
 IFERROR(DROP(IMPORTDATA("https://raw.githubusercontent.com/Kuenstlah/food/main/data/sheet/openfoodfacts_2.csv"; ","; "en_US"); 1); "");
 IFERROR(DROP(IMPORTDATA("https://raw.githubusercontent.com/Kuenstlah/food/main/data/sheet/openfoodfacts_3.csv"; ","; "en_US"); 1); "");
 IFERROR(DROP(IMPORTDATA("https://raw.githubusercontent.com/Kuenstlah/food/main/data/sheet/openfoodfacts_4.csv"; ","; "en_US"); 1); "");
 IFERROR(DROP(IMPORTDATA("https://raw.githubusercontent.com/Kuenstlah/food/main/data/sheet/openfoodfacts_5.csv"; ","; "en_US"); 1); "");
 IFERROR(DROP(IMPORTDATA("https://raw.githubusercontent.com/Kuenstlah/food/main/data/sheet/openfoodfacts_6.csv"; ","; "en_US"); 1); ""))
```

`Repo-Eigene!A1`
```
=IMPORTDATA("https://raw.githubusercontent.com/Kuenstlah/food/main/data/ownproducts.csv"; ","; "en_US")
```

`Rezepte Repo!A1`
```
=IMPORTDATA("https://raw.githubusercontent.com/Kuenstlah/food/main/data/recipes.csv"; ","; "en_US")
```

## 2. Editable tabs

`Eigene!A1`: enter `='Repo-Eigene'!A1:AL1`, then copy row 1 and *Paste special → values only*.
`Rezepte eigene!A1`: same with `='Rezepte Repo'!A1:H1`.

Rules (same as repo):
- Own product without barcode → id `M-001` … in column A.
- Note for an OFF product → only column A (barcode) + AE–AL, leave B–AD empty.
- Same barcode in `Eigene` and `Repo-Eigene` = problem; `Eigene` wins.

## 3. Kriterien (named ranges)

| Cell | Value | Named range |
|---|---|---|
| B1 | 4,5 | `ZMax` |
| B2 | 20 | `FMax` |
| B3 | 4,5 | `ZMaxG` (drinks) |
| B4 | 20 | `FMaxG` (drinks) |

*Data → Named ranges* for each cell.

## 4. Übersicht

> Imported from `.xlsx`, Google may evaluate formulas in single-cell mode (error like
> "CHOOSECOLS … valid values -1 to 1"). Wrap the formula: `=ARRAYFORMULA(<formula without =>)`.

`Übersicht!A1` (header)
```
=HSTACK('Repo-Eigene'!A1:AL1; "status"; "off")
```

`Übersicht!A2` (products: OFF + repo own + sheet own, annotation rows dropped, notes merged)
```
=LET(
  dOff; FILTER(OFF!A2:AD; OFF!A2:A<>"");
  dOffP; HSTACK(dOff; MAKEARRAY(ROWS(dOff); 8; LAMBDA(rr; cc; "")));
  dOwn; VSTACK(Eigene!A2:AL; 'Repo-Eigene'!A2:AL);
  dAll; VSTACK(dOffP; dOwn);
  dProd; FILTER(dAll; INDEX(dAll; 0; 2)<>"");
  dNotes; FILTER(dOwn; INDEX(dOwn; 0; 1)<>"");
  dCodes; INDEX(dProd; 0; 1);
  dMerged; MAKEARRAY(ROWS(dProd); 8; LAMBDA(rr; cc;
    LET(vOwn; INDEX(dProd; rr; 30+cc);
        vNote; IFERROR(XLOOKUP(INDEX(dCodes; rr); INDEX(dNotes; 0; 1); INDEX(dNotes; 0; 30+cc)); "");
        IF(vNote<>""; vNote; vOwn))));
  HSTACK(ARRAY_CONSTRAIN(dProd; ROWS(dProd); 30); dMerged)
)
```

`Übersicht!AM2` (status)
```
=MAP(A2:A; E2:E; F2:F; G2:G; AH2:AH; AI2:AI; AL2:AL; LAMBDA(c; k; z; f; m; w; p;
  IF(c=""; "";
  IF(m<>""; m;
  IF(OR(z=""; f=""); "Prüfen";
  IF(AND(z<IF(k="Getränke"; ZMaxG; ZMax); f<IF(k="Getränke"; FMaxG; FMax)); IF(p="Ja"; "Grenzfall"; "OK");
  IF(w<>""; "Grenzfall"; "Raus")))))))
```

`Übersicht!AN2` (OFF link; pads codes that lost leading zeros to 13 digits)
```
=MAP(A2:A; LAMBDA(c; IF(OR(c=""; LEFT(c; 2)="M-"); "";
  LET(t; IF(AND(ISNUMBER(c); LEN(c)>8; LEN(c)<13); TEXT(c; "0000000000000"); c);
  HYPERLINK("https://world.openfoodfacts.org/product/"&t; "OFF")))))
```

Filter: *Data → Create filter view* on `Übersicht`, e.g. status = OK, countries contains `en:germany`.

## 5. Rezepte Übersicht

`Rezepte Übersicht!A1`
```
='Rezepte Repo'!A1:H1
```
`Rezepte Übersicht!A2`
```
=ARRAYFORMULA(LET(all; VSTACK('Rezepte eigene'!A2:H; 'Rezepte Repo'!A2:H); IFNA(FILTER(all; CHOOSECOLS(all; 2)<>""); "")))
```

## Known limits

- IMPORTDATA converts barcodes to numbers → leading zeros get lost (~2.5 % of codes).
  Lookups still match (both sides lose them the same way); the OFF link pads them.
- Notes in the sheet are not visible to Claude; upload the `Eigene` tab as CSV when needed.
