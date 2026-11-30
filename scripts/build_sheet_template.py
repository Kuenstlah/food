#!/usr/bin/env python3
"""Build templates/Food.xlsx (Google Sheets import) and
docs/sheet-formulas.md (same formulas in German-locale syntax for pasting).

Formulas use bounded ranges only (A2:A6000): open ranges like A2:A do not
survive the xlsx import ("Unbekannter Bereichsname").
"""
import json
from pathlib import Path

from openpyxl import Workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter as L
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parent.parent
S = json.loads((ROOT / "config" / "schema.json").read_text(encoding="utf-8"))
SHEET_PRODUCTS = [c for c in S["products"] if c.get("sheet", True)]  # without raw OFF categories
OWN_COLS = SHEET_PRODUCTS + S["own_extra"]                    # 37 columns A..AK
IDX = {c["key"]: i + 1 for i, c in enumerate(OWN_COLS)}       # key -> column number
NOWN = len(OWN_COLS)
NOFF = len(SHEET_PRODUCTS)                                    # 29
REC = S["recipes"]
TYPES = json.loads((ROOT / "config" / "types.json").read_text(encoding="utf-8"))
NTYP = len(TYPES)
BASE = "https://raw.githubusercontent.com/Kuenstlah/food/main/data/"
ROWS_OFF, ROWS_OWN, ROWS_REC = 6000, 2000, 2000
LAST_OWN = L(NOWN)

# ---------------------------------------------------------------- overview layout
c = lambda k: f"INDEX(dRes,0,{IDX[k]})"
VIEW = [  # (header, expression over dRes columns); col A = link formula of its own (see LINK)
    ("Barcode", None),
    ("Produkt", c("product_name")),
    ("Marke", c("brands")),
    ("Kategorie", c("category")),
    ("Typ", c("type")),
    ("Status", "dStatus"),
    ("Status man.", c("status_manual")),
    ("Zucker g", c("sugars")),
    ("Fett g", c("fat")),
    ("Eiweiß g", c("proteins")),
    ("Märkte", f'MAP({c("stores")},{c("available_at")},LAMBDA(pS,pA,IF(pS<>"",pS,pA)))'),
    ("Hinweis", c("note")),
    ("Preis", c("price")),
    # own phase wins, else default phase of the type (config/types.json -> hidden tab Listen F:G)
    ("Phase", f'MAP({c("phase")},{c("type")},LAMBDA(pP,pT,IF(pP<>"",pP,'
              f'IFERROR(XLOOKUP(pT,Listen!$F$1:$F${NTYP},Listen!$G$1:$G${NTYP}),""))))'),
    ("KH g", c("carbohydrates")),
    ("Ballast. g", c("fiber")),
    ("ges. FS g", c("saturated_fat")),
    ("Salz g", c("salt")),
    ("kcal", c("energy_kcal")),
    ("Polyole g", c("polyols")),
    ("Süßstoffe", c("sweeteners")),
    ("Zuckeralk.", c("sugar_alcohols")),
    ("Laktosefrei", c("lactose_free")),
    ("Weglassen → OK", c("omit_ok")),
    ("Portion", f'MAP({c("portion_g")},{c("serving_size")},LAMBDA(pG,pT,IF(pG<>"",pG&" g",pT)))'),
    ("Allergene", c("allergens")),
    ("Spuren", c("traces")),
    ("Labels", c("labels")),
    ("Nutri", c("nutriscore")),
    ("NOVA", c("nova")),
    ("Packung", c("quantity")),
    ("Länder", c("countries")),
    ("Zutaten", c("ingredients")),
    ("Stand OFF", c("last_modified")),
    ("Quelle", c("source")),
    ("Code", c("code")),  # raw barcode for the link column, hidden
]
COLNO = {h: i + 1 for i, (h, _) in enumerate(VIEW)}

STATUS = (
    f'MAP({c("status_manual")},{c("sugars")},{c("fat")},{c("category")},{c("omit_ok")},{c("sugar_alcohols")},'
    'LAMBDA(pM,pZ,pF,pK,pW,pP,IF(pM<>"",pM,IF(OR(pZ="",pF=""),"Prüfen",'
    'IF(AND(pZ<IF(pK="Getränke",ZMaxG,ZMax),pF<IF(pK="Getränke",FMaxG,FMax)),'
    'IF(pP="Ja","Grenzfall","OK"),IF(pW<>"","Grenzfall","Raus"))))))'
)
# HYPERLINK computed inside LET/MAP loses the link in Google Sheets -> own top-level ARRAYFORMULA
# in column A over the raw "Code" column of the main result.
def link_formula(col, last):
    x = f"{col}2:{col}{last}"
    return (f'=ARRAYFORMULA(IF({x}="","",IF(LEFT({x},2)="M-",{x},'
            f'HYPERLINK("https://world.openfoodfacts.org/product/"&'
            f'IF(ISNUMBER({x})*(LEN({x})>8)*(LEN({x})<13),TEXT({x},"0000000000000"),{x}),'
            f'IF(ISNUMBER({x})*(LEN({x})>8)*(LEN({x})<13),TEXT({x},"0000000000000"),{x})))))')


OVERVIEW = (
    "=LET("
    f'dOff,IFNA(FILTER(OFF!A2:{L(NOFF)}{ROWS_OFF},IFERROR(OFF!A2:A{ROWS_OFF}<>"",FALSE)),MAKEARRAY(1,{NOFF},LAMBDA(rr,cc,""))),'
    f'dOffP,HSTACK(dOff,MAKEARRAY(ROWS(dOff),{NOWN - NOFF},LAMBDA(rr,cc,""))),'
    f"dOwn,VSTACK(Eigene!A2:{LAST_OWN}{ROWS_OWN},'Repo-Eigene'!A2:{LAST_OWN}{ROWS_OWN}),"
    "dAll,VSTACK(dOffP,dOwn),"
    f'dCty,INDEX(dAll,0,{IDX["countries"]}),'
    f'dProd,IFNA(FILTER(dAll,(INDEX(dAll,0,2)<>"")*((Land="")+(dCty="")+ISNUMBER(SEARCH(Land,dCty))>0)),'
    f'MAKEARRAY(1,{NOWN},LAMBDA(rr,cc,""))),'
    f'dNotes,IFNA(FILTER(dOwn,INDEX(dOwn,0,1)<>""),MAKEARRAY(1,{NOWN},LAMBDA(rr,cc,""))),'
    f"dMerged,MAKEARRAY(ROWS(dProd),{NOWN - NOFF},LAMBDA(rr,cc,LET("
    f"vOwn,INDEX(dProd,rr,{NOFF}+cc),"
    f'vNote,IFERROR(XLOOKUP(INDEX(dProd,rr,1),INDEX(dNotes,0,1),INDEX(dNotes,0,{NOFF}+cc)),""),'
    'IF(vNote<>"",vNote,vOwn)))),'
    f"dRes,HSTACK(ARRAY_CONSTRAIN(dProd,ROWS(dProd),{NOFF}),dMerged),"
    f"dStatus,{STATUS},"
    "HSTACK(" + ",".join(e for _, e in VIEW if e) + "))"
)
RECIPES = (
    f"=LET(dAll,VSTACK('Rezepte eigene'!A2:H{ROWS_REC},'Rezepte Repo'!A2:H{ROWS_REC}),"
    'IFNA(FILTER(dAll,INDEX(dAll,0,2)<>""),""))'
)
# One IMPORTDATA per cell (errors stay visible per part), header row dropped:
# row 1 of every import tab carries the same German headers as the edit tabs.
PARTS, BLOCK = 6, 1000          # OFF part i lands in row 2 + (i-1)*BLOCK; split_for_sheet caps rows
# Google Sheets has no DROP -> skip the CSV header with FILTER/SEQUENCE (header-only file -> empty)
imp = lambda f: (f'=LET(dI,IMPORTDATA("{BASE}{f}",",","en_US"),'
                 'IFNA(FILTER(dI,SEQUENCE(ROWS(dI))>1),""))')
OFF_CELLS = {f"A{2 + (i - 1) * BLOCK}": imp(f"sheet/openfoodfacts_{i}.csv") for i in range(1, PARTS + 1)}
IMPORTS = {  # tab -> ({cell: formula}, headers, last data row)
    "OFF": (OFF_CELLS, [c["short"] for c in SHEET_PRODUCTS], ROWS_OFF),
    "Repo-Eigene": ({"A2": imp("ownproducts.csv")}, [c["short"] for c in OWN_COLS], ROWS_OWN),
    "Rezepte Repo": ({"A2": imp("recipes.csv")}, [c["short"] for c in REC], ROWS_REC),
}


def to_de(f: str) -> str:
    """Comma syntax -> German locale (; separators), keeping commas inside strings."""
    out, q = [], False
    for ch in f:
        if ch == '"':
            q = not q
        out.append(";" if ch == "," and not q else ch)
    return "".join(out)


# ---------------------------------------------------------------- workbook
FONT = Font(name="Arial", size=10)
BOLD = Font(name="Arial", size=10, bold=True)
HEAD = PatternFill("solid", fgColor="DDE7F0")
EDIT = PatternFill("solid", fgColor="FFF6CC")
TAB_EDIT, TAB_AUTO = "2E9E44", "C0392B"   # green = edit here, red = formulas / imports

wb = Workbook()
order = ["Übersicht", "Eigene", "Rezepte Übersicht", "Rezepte eigene", "Kriterien",
         "OFF", "Repo-Eigene", "Rezepte Repo", "Anleitung", "Listen"]
ws = {}
for i, n in enumerate(order):
    ws[n] = wb.active if i == 0 else wb.create_sheet(n)
    ws[n].title = n
    ws[n].sheet_properties.tabColor = TAB_EDIT if n in ("Eigene", "Rezepte eigene", "Kriterien") else TAB_AUTO


def header(sh, cols, fill=HEAD, freeze="B2"):
    for i, h in enumerate(cols, 1):
        cell = sh.cell(1, i, h)
        cell.font, cell.fill = BOLD, fill
    sh.freeze_panes = freeze


for n, (cells, cols, last) in IMPORTS.items():
    header(ws[n], cols)
    for ref, f in cells.items():
        ws[n][ref] = f
    # marker below the import area: makes the imported grid big enough for the results
    ws[n].cell(last + 1, 1, "Ende Importbereich").font = Font(name="Arial", size=8, color="999999")

header(ws["Eigene"], [c["short"] for c in OWN_COLS], EDIT, "C2")
header(ws["Rezepte eigene"], [c["short"] for c in REC], EDIT)

k = ws["Kriterien"]
header(k, ["Kriterium", "Wert", "Name", "Quelle"], freeze="A2")
for i, (lab, nm, v, src) in enumerate([
    ("Zucker max. (g/100 g), OK darunter", "ZMax", 4.5, "Vorgabe User"),
    ("Fett max. (g/100 g)", "FMax", 20, "Vorgabe User"),
    ("Zucker max. Getränke (g/100 ml)", "ZMaxG", 4.5, "Annahme: wie Lebensmittel"),
    ("Fett max. Getränke (g/100 ml)", "FMaxG", 20, "Annahme: wie Lebensmittel"),
    ("Übersicht: Land enthält (leer = alle)", "Land", "DE", "Vorgabe User; Produkte ohne Land immer"),
], 2):
    k[f"A{i}"], k[f"B{i}"], k[f"C{i}"], k[f"D{i}"] = lab, v, nm, src
    k[f"B{i}"].fill, k[f"B{i}"].font = EDIT, Font(name="Arial", size=10, color="0000FF")
    wb.defined_names[nm] = DefinedName(nm, attr_text=f"Kriterien!$B${i}")
for col, w in {"A": 42, "B": 8, "C": 8, "D": 30}.items():
    k.column_dimensions[col].width = w

u = ws["Übersicht"]
header(u, [h for h, _ in VIEW], freeze="C2")
u["B2"] = OVERVIEW
last = L(len(VIEW))
LINK = link_formula(L(COLNO["Code"]), ROWS_OFF)
u["A2"] = LINK
u.column_dimensions[L(COLNO["Code"])].hidden = True
u.auto_filter.ref = f"A1:{last}{ROWS_OFF}"
WIDTH = {"Produkt": 38, "Marke": 18, "Kategorie": 17, "Status": 10, "Status man.": 10, "Hinweis": 40,
         "Märkte": 22, "Preis": 16, "Phase": 16, "Typ": 18, "Süßstoffe": 18, "Portion": 12,
         "Allergene": 18, "Spuren": 18, "Labels": 22, "Packung": 10, "Länder": 10, "Zutaten": 40,
         "Stand OFF": 11, "Quelle": 9, "Barcode": 15}
for h, n in COLNO.items():
    u.column_dimensions[L(n)].width = WIDTH.get(h, 8)

st, src = L(COLNO["Status"]), L(COLNO["Quelle"])
COLORS = {"OK": ("C6EFCE", "006100"), "Grenzfall": ("FFEB9C", "9C5700"),
          "Raus": ("FFC7CE", "9C0006"), "Prüfen": ("E7E6E6", "3A3A3A")}
for val, (bg, fg) in COLORS.items():
    u.conditional_formatting.add(f"{st}2:{st}{ROWS_OFF}", FormulaRule(
        formula=[f'${st}2="{val}"'], fill=PatternFill("solid", fgColor=bg),
        font=Font(name="Arial", color=fg, bold=True)))
    pr = L(COLNO["Produkt"])
    u.conditional_formatting.add(f"{pr}2:{pr}{ROWS_OFF}", FormulaRule(
        formula=[f'${st}2="{val}"'], font=Font(name="Arial", color=fg)))
u.conditional_formatting.add(f"{L(COLNO['Produkt'])}2:{L(COLNO['Marke'])}{ROWS_OFF}", FormulaRule(
    formula=[f'AND(${L(COLNO["Produkt"])}2<>"",${src}2<>"OFF")'], font=Font(name="Arial", italic=True)))

ru = ws["Rezepte Übersicht"]
header(ru, [c["short"] for c in REC])
ru["A2"] = RECIPES
ru.auto_filter.ref = f"A1:H{ROWS_REC}"
for sh in (ru, ws["Rezepte eigene"]):
    for col, w in {"A": 8, "B": 30, "C": 16, "D": 9, "E": 45, "F": 60, "G": 30, "H": 15}.items():
        sh.column_dimensions[col].width = w

e = ws["Eigene"]
for i in range(1, NOWN + 1):
    e.column_dimensions[L(i)].width = 9
for key, w in {"code": 15, "product_name": 38, "brands": 18, "category": 17, "note": 40,
               "available_at": 22, "price": 16, "phase": 16, "ingredients": 30}.items():
    e.column_dimensions[L(IDX[key])].width = w

# dropdown sources
lists = ws["Listen"]
CATS = ["Getränke", "Suppen & Brühen", "Gläschen & Quetschies", "Milchprodukte", "Fleisch, Fisch, Ei",
        "Protein & Tofu", "Gemüse", "Obst", "Brot & Beilagen", "Gebäck & Kuchen", "Fertiggerichte (TK)",
        "Süßes & Aufstriche", "Snacks", "Saucen & Dressings", "Restaurant & Fast Food", "Pizza"]
PHASES = ["Flüssig", "Brei", "Alltag", "Brei, Alltag", "Flüssig, Brei, Alltag", "Ab Brei, in Maßen", "prüfen"]
for col, vals in enumerate([CATS, ["OK", "Grenzfall", "Raus"], ["Ja", "Nein", "Prüfen"], PHASES, [],
                            [t["typ"] for t in TYPES], [t.get("phase", "") for t in TYPES]], 1):
    for r, v in enumerate(vals, 1):
        lists.cell(r, col, v)
lists.sheet_state = "hidden"


def dropdown(sh, col, src_col, n, strict=True):
    d = DataValidation(type="list", formula1=f"=Listen!${src_col}$1:${src_col}${n}",
                       allow_blank=True, showErrorMessage=strict, errorStyle="warning")
    sh.add_data_validation(d)
    d.add(f"{col}2:{col}{ROWS_OWN}")


dropdown(e, L(IDX["category"]), "A", len(CATS))
dropdown(e, L(IDX["status_manual"]), "B", 3)
dropdown(e, L(IDX["lactose_free"]), "C", 2)
dropdown(e, L(IDX["sugar_alcohols"]), "C", 3)
dropdown(e, L(IDX["phase"]), "D", len(PHASES), strict=False)
dropdown(ws["Rezepte eigene"], "C", "D", len(PHASES), strict=False)

a = ws["Anleitung"]
notes = [
    "Zuckerarme Produktliste",
    "Grüne Tabs bearbeiten: Eigene, Rezepte eigene, Kriterien (Spalte B). Rote Tabs = Formeln/Import, nicht bearbeiten.",
    "Daten: github.com/Kuenstlah/food – OFF monatlich per GitHub Action, IMPORTDATA aktualisiert ca. stündlich.",
    "Eigene: Produkt ohne Barcode → ID M-xxx in Spalte A. Notiz zu OFF-Produkt → nur Barcode + eigene Spalten (Hinweis … Zuckeralk.).",
    "Gleicher Barcode in Eigene und Repo-Eigene → Eigene gewinnt; bitte vermeiden.",
    "Phase leer → Standard-Phase des Typs (Repo config/types.json). Eigene Phase in Eigene hat Vorrang.",
    "Kriterien → Land: Übersicht zeigt nur Produkte mit diesem Land (leer = alle).",
    "Formel kaputt nach Import? Text aus docs/sheet-formulas.md (Repo) neu einfügen – dort in deutscher ;-Syntax.",
]
for i, t in enumerate(notes, 1):
    a.cell(i, 1, t).font = BOLD if i == 1 else FONT
a.column_dimensions["A"].width = 120

for sh in wb.worksheets:
    for row in sh.iter_rows():
        for cell in row:
            if not cell.font or cell.font.name != "Arial":
                cell.font = Font(name="Arial", size=10, bold=bool(cell.font and cell.font.b))

out = ROOT / "templates" / "Food.xlsx"
out.parent.mkdir(exist_ok=True)
wb.save(out)

# German-locale formulas for manual pasting
md = ["# Sheet formulas (German locale)", "",
      "Generated by `scripts/build_sheet_template.py`. Paste into an empty cell.", ""]
for title, f in [("Übersicht!A2", LINK), ("Übersicht!B2", OVERVIEW), ("Rezepte Übersicht!A2", RECIPES)] + [
        (f"{tab}!{ref}", f) for tab, (cells, _, _) in IMPORTS.items() for ref, f in cells.items()]:
    md += [f"## {title}", "", "```", to_de(f).replace("en_US", "en_US"), "```", ""]
md += ["## Übersicht columns", "", "| # | Column |", "|---|---|"] + [f"| {L(n)} | {h} |" for h, n in COLNO.items()]
(ROOT / "docs" / "sheet-formulas.md").write_text("\n".join(md) + "\n", encoding="utf-8")
print("ok", len(VIEW), "columns")
