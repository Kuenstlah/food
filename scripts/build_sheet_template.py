import json
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.utils import get_column_letter as L

S=json.load(open('config/schema.json',encoding='utf-8'))
P=S["products"]; O=S["own_extra"]; R=S["recipes"]
de_prod=[c["de"] for c in P]+[c["de"] for c in O]          # 38 columns A..AL
de_rec=[c["de"] for c in R]                                 # 8 columns A..H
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
u["A2"]=("=ARRAYFORMULA(LET("
 "off,FILTER(OFF!A2:AD,OFF!A2:A<>\"\"),"
 "offp,HSTACK(off,MAKEARRAY(ROWS(off),8,LAMBDA(r,c,\"\"))),"
 "own,VSTACK(Eigene!A2:AL,'Repo-Eigene'!A2:AL),"
 "all,VSTACK(offp,own),"
 "prod,FILTER(all,CHOOSECOLS(all,2)<>\"\"),"
 "notes,FILTER(own,CHOOSECOLS(own,1)<>\"\"),"
 "codes,CHOOSECOLS(prod,1),"
 "merged,MAKEARRAY(ROWS(prod),8,LAMBDA(r,c,LET(v,INDEX(prod,r,30+c),"
   "n,IFERROR(XLOOKUP(INDEX(codes,r),CHOOSECOLS(notes,1),CHOOSECOLS(notes,30+c)),\"\"),IF(n<>\"\",n,v)))),"
 "HSTACK(CHOOSECOLS(prod,SEQUENCE(1,30)),merged)))")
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
ws["Eigene"].sheet_properties.tabColor="F2C94C"; ws["Rezepte eigene"].sheet_properties.tabColor="F2C94C"; ws["Kriterien"].sheet_properties.tabColor="F2C94C"
wb.save("templates/Zuckerarme_Produktliste.xlsx")
print("ok")
