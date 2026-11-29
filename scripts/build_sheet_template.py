import json
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.utils import get_column_letter as L
from openpyxl.formatting.rule import FormulaRule
from openpyxl.worksheet.datavalidation import DataValidation

S=json.load(open('config/schema.json',encoding='utf-8'))
P=S["products"]; O=S["own_extra"]; R=S["recipes"]
de_prod=[c["short"] for c in P]+[c["short"] for c in O]          # 38 columns A..AL
de_rec=[c["short"] for c in R]                                 # 8 columns A..H
BASE="https://raw.githubusercontent.com/Kuenstlah/food/main/data/"
F=Font(name="Arial",size=10); B=Font(name="Arial",size=10,bold=True)
HF=PatternFill("solid",fgColor="DDE7F0"); IN=PatternFill("solid",fgColor="FFF6CC")

wb=Workbook(); ws0=wb.active; ws0.title="Übersicht"
names=["Übersicht","Eigene","Rezepte Übersicht","Rezepte eigene","Kriterien","OFF","Repo-Eigene","Rezepte Repo","Anleitung"]
ws={n:(ws0 if n=="Übersicht" else wb.create_sheet(n)) for n in names}

def header(sh,cols,fill=HF):
    for i,h in enumerate(cols,1):
        c=sh.cell(1,i,h); c.font=B; c.fill=fill
    sh.freeze_panes="B2"

# import tabs (raw, English keys come from CSV header)
for n,f in (("Repo-Eigene","ownproducts.csv"),("Rezepte Repo","recipes.csv")):
    ws[n]["A1"]=f'=IMPORTDATA("{BASE}{f}",",","en_US")'
    ws[n].freeze_panes="B2"
PARTS=6
part=lambda i: f'IMPORTDATA("{BASE}sheet/openfoodfacts_{i}.csv",",","en_US")'
ws["OFF"]["A1"]="=VSTACK("+part(1)+"".join(f",IFERROR(DROP({part(i)},1),\"\")" for i in range(2,PARTS+1))+")"
ws["OFF"].freeze_panes="B2"

# editable tabs
header(ws["Eigene"],de_prod,IN)
header(ws["Rezepte eigene"],de_rec,IN)

# Kriterien
k=ws["Kriterien"]
rows=[("Zucker max. (g/100 g) – Status OK darunter","ZMax",4.5),("Fett max. (g/100 g)","FMax",20),
      ("Zucker max. Getränke (g/100 ml)","ZMaxG",4.5),("Fett max. Getränke (g/100 ml)","FMaxG",20)]
k["A1"]="Kriterium"; k["B1"]="Wert"; k["C1"]="Name"; k["D1"]="Quelle"
for c in ("A1","B1","C1","D1"): k[c].font=B; k[c].fill=HF
for i,(lab,nm,v) in enumerate(rows,2):
    k[f"A{i}"]=lab; k[f"B{i}"]=v; k[f"C{i}"]=nm; k[f"B{i}"].fill=IN; k[f"B{i}"].font=Font(name="Arial",size=10,color="0000FF")
    k[f"D{i}"]="Vorgabe User (Getränke: Annahme = wie Lebensmittel)" if nm.endswith("G") else "Vorgabe User"
    wb.defined_names[nm]=DefinedName(nm,attr_text=f"Kriterien!$B${i}")

# Übersicht
u=ws["Übersicht"]
header(u,de_prod+["Status","OFF"])
u["A2"]='=ARRAYFORMULA(LET( dOff, FILTER(OFF!A2:AD, OFF!A2:A<>""), dOffP, HSTACK(dOff, MAKEARRAY(ROWS(dOff), 8, LAMBDA(rr, cc, ""))), dOwn, VSTACK(Eigene!A2:AL, \'Repo-Eigene\'!A2:AL), dAll, VSTACK(dOffP, dOwn), dProd, FILTER(dAll, INDEX(dAll, 0, 2)<>""), dNotes, FILTER(dOwn, INDEX(dOwn, 0, 1)<>""), dCodes, INDEX(dProd, 0, 1), dMerged, MAKEARRAY(ROWS(dProd), 8, LAMBDA(rr, cc, LET(vOwn, INDEX(dProd, rr, 30+cc), vNote, IFERROR(XLOOKUP(INDEX(dCodes, rr), INDEX(dNotes, 0, 1), INDEX(dNotes, 0, 30+cc)), ""), IF(vNote<>"", vNote, vOwn)))), HSTACK(ARRAY_CONSTRAIN(dProd, ROWS(dProd), 30), dMerged) ))'
u["AM2"]=("=ARRAYFORMULA(MAP(A2:A,E2:E,F2:F,G2:G,AH2:AH,AI2:AI,AL2:AL,LAMBDA(c,k,z,f,m,w,p,"
 "IF(c=\"\",\"\",IF(m<>\"\",m,IF(OR(z=\"\",f=\"\"),\"Prüfen\","
 "IF(AND(z<IF(k=\"Getränke\",ZMaxG,ZMax),f<IF(k=\"Getränke\",FMaxG,FMax)),IF(p=\"Ja\",\"Grenzfall\",\"OK\"),"
 "IF(w<>\"\",\"Grenzfall\",\"Raus\"))))))))")
u["AN2"]=("=ARRAYFORMULA(MAP(A2:A,LAMBDA(c,IF(OR(c=\"\",LEFT(c,2)=\"M-\"),\"\","
 "LET(t,IF(AND(ISNUMBER(c),LEN(c)>8,LEN(c)<13),TEXT(c,\"0000000000000\"),c),"
 "HYPERLINK(\"https://world.openfoodfacts.org/product/\"&t,\"OFF\"))))))")

ru=ws["Rezepte Übersicht"]
header(ru,de_rec)
ru["A2"]="=ARRAYFORMULA(LET(all,VSTACK('Rezepte eigene'!A2:H,'Rezepte Repo'!A2:H),IFNA(FILTER(all,CHOOSECOLS(all,2)<>\"\"),\"\")))"

# Anleitung incl. fallback formula texts
a=ws["Anleitung"]
lines=[("Zuckerarme Produktliste – Aufbau",None),
("Bearbeiten nur in den gelben Tabs: Eigene, Rezepte eigene, Kriterien (Spalte B).",None),
("Übersicht, Rezepte Übersicht, OFF, Repo-Eigene, Rezepte Repo = Formeln, nicht bearbeiten.",None),
("Quelle: github.com/Kuenstlah/food – OFF-Daten monatlich per GitHub Action, IMPORTDATA aktualisiert ca. stündlich.",None),
("Eigene: Produkt ohne Barcode → ID M-xxx in Spalte A. Notiz zu OFF-Produkt → nur Barcode + Spalten AE–AL.",None),
("Beispiel Notizzeile: A=4061463915030, AE=„Etikett prüfen“, AF=„Alltag“ (Spalten B–AD leer).",None),
("Gleicher Barcode in Eigene und Repo-Eigene → Eigene gewinnt; bitte vermeiden.",None),
("",None),
("Falls eine Formel nach dem Import fehlt/#NAME zeigt: Text unten in die Zelle kopieren (Komma-Syntax; bei deutscher Gebietseinstellung , durch ; ersetzen).",None),
]
for cell,src in (("OFF!A1",ws["OFF"]["A1"]),("Repo-Eigene!A1",ws["Repo-Eigene"]["A1"]),("Rezepte Repo!A1",ws["Rezepte Repo"]["A1"]),
                 ("Übersicht!A2",u["A2"]),("Übersicht!AM2",u["AM2"]),("Übersicht!AN2",u["AN2"]),("Rezepte Übersicht!A2",ru["A2"])):
    lines.append((cell,"'"+src.value))
for i,(t,f) in enumerate(lines,1):
    a.cell(i,1,t).font=B if i==1 or f else F
    if f: a.cell(i,2," "+f[1:]).font=Font(name="Courier New",size=9); a.cell(i,2).data_type="s"
a.column_dimensions["A"].width=60; a.column_dimensions["B"].width=120

for sh in wb.worksheets:
    for row in sh.iter_rows():
        for c in row:
            if c.font is None or c.font.name!="Arial" and sh.title!="Anleitung": c.font=Font(name="Arial",size=10,bold=c.font.bold if c.font else False)
    if sh.title not in ("Anleitung","Kriterien"):
        for i in range(1,sh.max_column+1): sh.column_dimensions[L(i)].width=14
ws["Kriterien"].column_dimensions["A"].width=45; ws["Kriterien"].column_dimensions["D"].width=50
for n,col in (("Übersicht","FFFFFF"),):
    pass

# ---- formatting: widths, filter, status colours, dropdowns ----
COLW={"A":15,"B":38,"C":18,"D":18,"E":18,"AB":40,"AE":40,"AF":16,"AJ":22,"AM":11,"AN":7}
NARROW=[L(i) for i in range(6,23)]+["AK","AL","AH","AI"]
for n in ("Übersicht","Eigene"):
    sh=ws[n]
    for col in NARROW: sh.column_dimensions[col].width=9
    for col,w in COLW.items(): sh.column_dimensions[col].width=w
    sh.column_dimensions["AA"].hidden=True      # raw OFF category tags
    sh.freeze_panes="C2"
u.auto_filter.ref="A1:AN6000"
ws["Rezepte Übersicht"].auto_filter.ref="A1:H2000"
for col,w in {"B":30,"E":45,"F":60,"G":30}.items(): ws["Rezepte Übersicht"].column_dimensions[col].width=w; ws["Rezepte eigene"].column_dimensions[col].width=w

COL={"OK":("C6EFCE","006100"),"Grenzfall":("FFEB9C","9C5700"),"Raus":("FFC7CE","9C0006"),"Prüfen":("E7E6E6","3A3A3A")}
for val,(bg,fg) in COL.items():
    rule=FormulaRule(formula=[f'$AM2="{val}"'],fill=PatternFill("solid",fgColor=bg),font=Font(name="Arial",color=fg,bold=True))
    u.conditional_formatting.add("AM2:AM6000",rule)
    u.conditional_formatting.add("B2:B6000",FormulaRule(formula=[f'$AM2="{val}"'],font=Font(name="Arial",color=fg)))
# own rows (no OFF data) in italics
u.conditional_formatting.add("A2:AD6000",FormulaRule(formula=['$AD2<>"OFF"'],font=Font(name="Arial",italic=True)))

CATS=["Getränke","Suppen & Brühen","Gläschen & Quetschies","Milchprodukte","Fleisch, Fisch, Ei","Protein & Tofu",
      "Gemüse","Obst","Brot & Beilagen","Gebäck & Kuchen","Fertiggerichte (TK)","Süßes & Aufstriche","Snacks",
      "Saucen & Dressings","Restaurant & Fast Food","Pizza"]
lists=wb.create_sheet("Listen")
for i,cname in enumerate(CATS,1): lists.cell(i,1,cname)
for i,v in enumerate(["OK","Grenzfall","Raus"],1): lists.cell(i,2,v)
for i,v in enumerate(["Ja","Nein","Prüfen"],1): lists.cell(i,3,v)
PH=["Flüssig","Brei","Alltag","Brei, Alltag","Flüssig, Brei, Alltag","Ab Brei, in Maßen","prüfen"]
for i,v in enumerate(PH,1): lists.cell(i,4,v)
for c,h in zip("ABCD",["Kategorie","Status","Ja/Nein","Phase"]): pass
lists.sheet_state="hidden"
def dv(sh,rng,src,strict=True):
    d=DataValidation(type="list",formula1=src,allow_blank=True,showErrorMessage=strict,errorStyle="warning")
    sh.add_data_validation(d); d.add(rng)
e=ws["Eigene"]
dv(e,"E2:E2000",f"=Listen!$A$1:$A${len(CATS)}")
dv(e,"AH2:AH2000","=Listen!$B$1:$B$3")
dv(e,"Q2:Q2000","=Listen!$C$1:$C$2")
dv(e,"AL2:AL2000","=Listen!$C$1:$C$3")
dv(e,"AF2:AF2000",f"=Listen!$D$1:$D${len(PH)}",strict=False)   # free text allowed
dv(ws["Rezepte eigene"],"C2:C2000",f"=Listen!$D$1:$D${len(PH)}",strict=False)

ws["Eigene"].sheet_properties.tabColor="F2C94C"; ws["Rezepte eigene"].sheet_properties.tabColor="F2C94C"; ws["Kriterien"].sheet_properties.tabColor="F2C94C"
wb.save("templates/Zuckerarme_Produktliste.xlsx")
print("ok")
