#!/usr/bin/env python3
"""
Bygger data/idag.xlsx (en arbetsbok att öppna i Excel) från den senaste raden-uppsättningen i data/candidates.csv.
Kör efter collector.py. Lägger inga order. Formler räknas ut av Excel när filen öppnas.
"""
import os, sys
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.utils import get_column_letter

DATA = os.environ.get("DATA_DIR", "data")
OUT = os.environ.get("OUT_FILE", f"{DATA}/idag.xlsx")
F = "Arial"
HDR = PatternFill("solid", fgColor="1F3864"); HFONT = Font(name=F, bold=True, color="FFFFFF", size=10)
BASE = Font(name=F, size=10); BOLD = Font(name=F, size=10, bold=True); TITLE = Font(name=F, size=14, bold=True)
BLUE = Font(name=F, size=10, color="0000FF"); NOTE = Font(name=F, size=9, italic=True, color="595959")
YEL = PatternFill("solid", fgColor="FFFF00"); GREEN = PatternFill("solid", fgColor="C6EFCE"); AMBER = PatternFill("solid", fgColor="FFEB9C")
thin = Side(style="thin", color="BFBFBF"); BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
INST = "'Inställningar'"
try:
    import yfinance as yf
    FX = round(float(yf.Ticker("USDSEK=X").history(period="5d").Close.dropna().iloc[-1]), 2)
except Exception:
    FX = None

# standardvärden = samma som i evaluate.py (P). Fastställ före utvärdering, ändra inte för att förbättra siffror.
DEFAULTS = [("Minsta snittomsättning per dag (Mkr USD, 20 dagar)", 20, "0", "min_dollar_vol = 20 miljoner USD"),
            ("Minsta pre-market-rörelse", 0.02, "0.0%", "min_pm_chg = +2 %"),
            ("Största pre-market-rörelse", 0.15, "0.0%", "max_pm_chg = +15 %"),
            ("Minsta pre-market-volym som andel av en normal dag", 0.015, "0.0%", "min_pm_vol_pct_adv = 1,5 %"),
            ("Minsta ökning i Reddit-omnämnanden (nu / för 24 h sedan)", 1.5, "0.0", "min_mentions_ratio = 1,5 gånger"),
            ("Minsta antal olika källor som nämner bolaget", 2, "0", "min_sources = 2")]

def build():
    p = f"{DATA}/candidates.csv"
    if not os.path.exists(p): print("ingen candidates.csv än - inget att bygga"); return
    c = pd.read_csv(p)
    if c.empty: print("candidates.csv är tom"); return
    latest = c.session_date.max(); d = c[c.session_date == latest].sort_values("ts").drop_duplicates("ticker", keep="last").copy()
    snap_ts = d.ts.max()
    for col in ["pm_chg_pct", "pm_volume", "pm_vol_pct_adv", "avg_dollar_vol_20", "ape_mentions", "ape_mentions_24h", "n_sources", "dist_ma50", "ret_20d"]:
        if col not in d: d[col] = pd.NA
    # ordning: fler uppfyllda kriterier först (samma logik som formlerna), sedan fler källor
    liq = d.avg_dollar_vol_20.fillna(0) / 1e6 >= DEFAULTS[0][1]
    mv = d.pm_chg_pct.between(DEFAULTS[1][1] * 100, DEFAULTS[2][1] * 100)
    vo = d.pm_vol_pct_adv.fillna(-1) >= DEFAULTS[3][1] * 100
    up = (d.dist_ma50.fillna(-1) > 0) & (d.ret_20d.fillna(-1) > 0)
    ratio = d.ape_mentions / d.ape_mentions_24h.clip(lower=1)
    at = (ratio.fillna(-1) >= DEFAULTS[4][1]) & (d.n_sources.fillna(0) >= DEFAULTS[5][1])
    d["_score"] = liq.astype(int) + mv.astype(int) + vo.astype(int) + up.astype(int) + at.astype(int)
    d = d.sort_values(["_score", "n_sources", "pm_chg_pct"], ascending=[False, False, False]).reset_index(drop=True)

    wb = Workbook()
    # ---------------- Börja här ----------------
    ws0 = wb.active; ws0.title = "Börja här"
    lines = [("Arbetsbok: hype-datan", TITLE),
             (f"Innehåller kandidater för handelsdag {latest} (ögonblicksbild {snap_ts} UTC). Skapas om automatiskt efter varje insamling.", NOTE), ("", BASE),
             ("Vad är det här?", BOLD),
             ("En lista över aktier som just nu nämns mycket på nätet (Reddit/Stocktwits/Yahoo) eller rör sig mycket, med siffror från före USA-börsens öppning.", BASE),
             ("Bladet 'Idag' kontrollerar varje aktie mot fem fasta villkor. Det är ett underlag för att se mönster, inte en köp- eller säljrekommendation.", BASE), ("", BASE),
             ("Så använder du den (3 steg)", BOLD),
             ("1. Öppna bladet 'Idag'. Aktierna med flest gröna ettor står överst.", BASE),
             ("2. Kolumnen 'Antal uppfyllda' visar hur många av de fem villkoren som stämmer. 'Uppfyller alla 5' = hela regeln.", BASE),
             ("3. Kolumnen 'Regelutfall' säger TESTKANDIDAT bara när alla 5 villkor stämmer. Då visas stopp, mål, storlek och sista säljtid enligt testregeln (stopp -3 %, mål +3 %, sälj före stängning).", BASE),
             ("4. Fyll i dina siffror på bladet 'Inställningar' (kapital, max förlust, max andel) för att få storlek i kronor. Skriv sedan affärerna i Hype_dagbok.xlsx.", BASE), ("", BASE),
             ("Viktigt att veta", BOLD),
             ("• Villkoren är inte testade än. Datan samlas i minst 60 handelsdagar innan vi vet om regeln har något värde (se README i repot).", BASE),
             ("• Ändra inte villkoren på bladet 'Inställningar' för att få fler träffar. Då mäter du bara hur väl du anpassat dig till historien.", BASE),
             ("• Några 'aktier' är vanliga ord som Reddit-räknaren missuppfattat (t.ex. IT, AM, JUST). De faller bort på likviditetsvillkoret.", BASE),
             ("• Pre-market-volymen är ofta liten och kan vara ofullständig. Spreadarna är större före öppning, och Avanza tillåter inte stop-loss då.", BASE),
             ("• Du kan bara köpa aktier på ISK (ingen blankning). Kostnaden i testet är 0,25 % per affär, alltså 0,5 % för en rundtur.", BASE),
             ("• Detta är historik och siffror, inte investeringsråd.", BASE), ("", BASE),
             ("Blad i den här filen: Idag, Inställningar, Ordlista.", NOTE)]
    for i, (t, f) in enumerate(lines, 1):
        ws0.cell(i, 1, t).font = f; ws0.cell(i, 1).alignment = Alignment(wrap_text=True, vertical="top")
    ws0.column_dimensions["A"].width = 120

    # ---------------- Inställningar ----------------
    ws2 = wb.create_sheet("Inställningar")
    ws2["A1"] = "Villkor för regeln (fastställda i förväg)"; ws2["A1"].font = TITLE
    ws2["A2"] = "Blå värden är inmatade antaganden. De motsvarar 'P' i evaluate.py. Ändra inte för att förbättra utfallet; fastställ först, utvärdera på en senare period."; ws2["A2"].font = NOTE
    for j, h in enumerate(["Villkor", "Värde", "Motsvarar i evaluate.py"], 1):
        cc = ws2.cell(3, j, h); cc.font = HFONT; cc.fill = HDR
    for i, (lab, val, fmt, src) in enumerate(DEFAULTS, 4):
        ws2.cell(i, 1, lab).font = BASE; v = ws2.cell(i, 2, val); v.font = BLUE; v.number_format = fmt; v.fill = YEL; ws2.cell(i, 3, src).font = NOTE
    ws2["A10"] = "Upptrend-villkoret är fast: kursen över sitt 50-dagarsmedel OCH positiv 20-dagarsavkastning."; ws2["A10"].font = NOTE
    ws2["A12"] = "Testposition (kalkylator - fyll i själv)"; ws2["A12"].font = TITLE
    ws2["A13"] = "Det här är en räknehjälp för att testa regeln, inte en rekommendation. Tomma gula rutor = fyll i dina egna siffror."; ws2["A13"].font = NOTE
    for j, h in enumerate(["Inställning", "Värde", "Kommentar"], 1):
        cc = ws2.cell(14, j, h); cc.font = HFONT; cc.fill = HDR
    CALC = [("Kapital för testet (kr)", None, "#,##0", "Det belopp du avsätter för testet (kan vara ett pappersbelopp)."),
            ("Max förlust per affär (kr)", None, "#,##0", "Det belopp du på förhand accepterar att förlora på en affär, om stoppet träffas."),
            ("Max andel av kapitalet i en position", None, "0%", "Tak för hur stor en enskild position får vara."),
            ("Stopp-avstånd (fast testregel)", 0.03, "0.0%", "stop = 3 % i evaluate.py"),
            ("Mål-avstånd (fast testregel)", 0.03, "0.0%", "target = 3 % i evaluate.py"),
            ("Kostnad per sida", 0.0025, "0.00%", "0,25 % per affär (courtage + ev. valutaväxling)"),
            ("USD/SEK", FX, "0.00", "Hämtades vid bygget; ändra vid behov")]
    for i, (lab, val, fmt, src) in enumerate(CALC, 15):
        ws2.cell(i, 1, lab).font = BASE; v = ws2.cell(i, 2, val); v.font = BLUE; v.number_format = fmt; v.fill = YEL; ws2.cell(i, 3, src).font = NOTE
    ws2["A23"] = "Storlek = det minsta av (max förlust / stopp-avstånd) och (kapital x max andel). Exempel: 2 000 kr max förlust och 3 % stopp ger 66 700 kr."; ws2["A23"].font = NOTE
    ws2.column_dimensions["A"].width = 62; ws2.column_dimensions["B"].width = 14; ws2.column_dimensions["C"].width = 62

    # ---------------- Idag ----------------
    ws = wb.create_sheet("Idag", 1)
    ws["A1"] = f"Kandidater {latest}"; ws["A1"].font = TITLE
    ws["A2"] = f"Ögonblicksbild {snap_ts} UTC. Sorterad efter antal uppfyllda villkor. 1 = villkoret stämmer. Regelutfall är en testregel, inte en rekommendation."; ws["A2"].font = NOTE
    heads = ["Ticker", "Pre-market-rörelse", "Pre-market-volym (aktier)", "Pre-market-volym / normal dag", "Snittomsättning 20d (Mkr USD)", "Reddit-omnämnanden nu",
             "Reddit 24 h sedan", "Ökning i omnämnanden (x)", "Antal källor", "Avstånd till 50d-medel", "Avkastning 20d",
             "Likvid?", "Rörelse?", "Volym?", "Upptrend?", "Uppmärksamhet?", "Antal uppfyllda", "Regelutfall (testregel, ej rekommendation)",
             "Ref.-kurs USD (pre-market)", "Stopp USD (-3 %)", "Mål USD (+3 %)", "Storlek (kr)", "Antal aktier", "Kostnad rundtur (kr)", "Sälj senast"]
    for j, h in enumerate(heads, 1):
        cc = ws.cell(4, j, h); cc.font = HFONT; cc.fill = HDR; cc.alignment = Alignment(wrap_text=True, horizontal="center", vertical="center"); cc.border = BOX
    ws.row_dimensions[4].height = 44
    def num(x, scale=1.0):
        return None if pd.isna(x) else float(x) * scale
    for i, r in d.iterrows():
        n = 5 + i
        vals = [r.ticker, num(r.pm_chg_pct, 0.01), num(r.pm_volume), num(r.pm_vol_pct_adv, 0.01), num(r.avg_dollar_vol_20, 1e-6),
                num(r.ape_mentions), num(r.ape_mentions_24h),
                f'=IF(OR(F{n}="",G{n}=""),"",F{n}/MAX(G{n},1))', num(r.n_sources), num(r.dist_ma50), num(r.ret_20d),
                f'=IF(E{n}="",0,IF(E{n}>={INST}!$B$4,1,0))',
                f'=IF(B{n}="",0,IF(AND(B{n}>={INST}!$B$5,B{n}<={INST}!$B$6),1,0))',
                f'=IF(D{n}="",0,IF(D{n}>={INST}!$B$7,1,0))',
                f'=IF(OR(J{n}="",K{n}=""),0,IF(AND(J{n}>0,K{n}>0),1,0))',
                f'=IF(OR(H{n}="",I{n}=""),0,IF(AND(H{n}>={INST}!$B$8,I{n}>={INST}!$B$9),1,0))',
                f"=SUM(L{n}:P{n})", f'=IF(Q{n}=5,"TESTKANDIDAT (alla 5)",IF(Q{n}=4,"Nästan (4 av 5) - ingen testaffär","Ingen testaffär"))',
                num(r.pm_price),
                f'=IF(AND(LEFT(R{n},4)="TEST",ISNUMBER(S{n})),S{n}*(1-{INST}!$B$18),"")',
                f'=IF(AND(LEFT(R{n},4)="TEST",ISNUMBER(S{n})),S{n}*(1+{INST}!$B$19),"")',
                f'=IF(LEFT(R{n},4)<>"TEST","",IF(AND(ISNUMBER({INST}!$B$15),ISNUMBER({INST}!$B$16),ISNUMBER({INST}!$B$17)),MIN({INST}!$B$16/{INST}!$B$18,{INST}!$B$15*{INST}!$B$17),"fyll i Inställningar"))',
                f'=IF(ISNUMBER(V{n}),IF(AND(ISNUMBER(S{n}),ISNUMBER({INST}!$B$21)),IF(S{n}*{INST}!$B$21>0,INT(V{n}/(S{n}*{INST}!$B$21)),""),"fyll i kurs/USD-SEK"),"")',
                f'=IF(ISNUMBER(V{n}),V{n}*2*{INST}!$B$20,"")',
                f'=IF(LEFT(R{n},4)="TEST","Före stängning (tidsstopp)","")']
        for j, v in enumerate(vals, 1):
            cc = ws.cell(n, j, v); cc.font = BOLD if j in (1, 17, 18) else BASE; cc.border = BOX
        fm = {2: "0.0%", 3: "#,##0", 4: "0.00%", 5: "#,##0", 6: "0", 7: "0", 8: "0.0", 9: "0", 10: "0.0%", 11: "0.0%", 19: "#,##0.00", 20: "#,##0.00", 21: "#,##0.00", 22: "#,##0", 23: "#,##0", 24: "#,##0"}
        for j, f in fm.items(): ws.cell(n, j).number_format = f
        for j in range(12, 18): ws.cell(n, j).alignment = Alignment(horizontal="center")
    last = 4 + len(d)
    ws.conditional_formatting.add(f"L5:P{last}", CellIsRule(operator="equal", formula=["1"], fill=GREEN))
    ws.conditional_formatting.add(f"Q5:Q{last}", CellIsRule(operator="equal", formula=["5"], fill=GREEN))
    ws.conditional_formatting.add(f"Q5:Q{last}", CellIsRule(operator="equal", formula=["4"], fill=AMBER))
    ws.conditional_formatting.add(f"R5:R{last}", FormulaRule(formula=['LEFT(R5,4)="TEST"'], fill=GREEN))
    ws.cell(last + 2, 1, "Antal kandidater som uppfyller alla 5:").font = BOLD; ws.cell(last + 2, 5, f'=COUNTIF(Q5:Q{last},5)').font = BOLD
    ws.cell(last + 3, 1, "Antal kandidater totalt:").font = BOLD; ws.cell(last + 3, 5, f'=COUNTA(A5:A{last})').font = BOLD
    ws.cell(last + 5, 1, "Tomma rutor betyder att uppgiften saknas (t.ex. ingen pre-market-handel än, eller inte omnämnd på Reddit).").font = NOTE
    widths = [9, 11, 14, 14, 14, 12, 12, 12, 9, 12, 11, 8, 8, 8, 9, 13, 10, 34, 13, 12, 12, 14, 10, 12, 24]
    for j, w in enumerate(widths, 1): ws.column_dimensions[get_column_letter(j)].width = w
    ws["A3"] = f'=IF(COUNTIF(Q5:Q{last},5)=0,"Ingen aktie uppfyller alla 5 idag: ingen testaffär enligt regeln.",COUNTIF(Q5:Q{last},5)&" aktie(r) uppfyller alla 5: se Regelutfall och kolumnerna till höger.")'
    ws["A3"].font = BOLD
    ws.freeze_panes = "B5"; ws.auto_filter.ref = f"A4:Y{last}"

    # ---------------- Ordlista ----------------
    ws3 = wb.create_sheet("Ordlista")
    ws3["A1"] = "Ordlista"; ws3["A1"].font = TITLE
    gl = [("Pre-market", "Handel med amerikanska aktier före ordinarie öppning (15:30 svensk tid). Låg volym och större spread."),
          ("Pre-market-rörelse", "Hur mycket kursen ändrats före öppning jämfört med förra stängningen."),
          ("Normal dag (snittvolym 20d)", "Genomsnittlig volym per dag de senaste 20 dagarna. Pre-market-volym / normal dag visar hur stor del av en vanlig dags handel som redan skett."),
          ("Snittomsättning (Mkr USD)", "Kurs x volym per dag. Låg siffra = illikvid aktie som är svår att handla."),
          ("Reddit-omnämnanden", "Hur många gånger bolaget nämns på Reddits aktieforum (räknat av ApeWisdom). Kvoten jämför nu mot för 24 timmar sedan."),
          ("Antal källor", "I hur många av fem listor bolaget förekommer: Reddit, Stocktwits, Yahoo trending, dagens vinnare, mest handlade."),
          ("50d-medel / upptrend", "Aktiens genomsnittskurs de senaste 50 dagarna. Upptrend här = kursen ligger över den OCH 20-dagarsavkastningen är positiv."),
          ("Rundtur", "Ett köp och ett sälj. Med 0,25 % per sida kostar en rundtur 0,5 %."),
          ("ISK", "Investeringssparkonto. Skatt på kapitalet, inte per affär. Ingen blankning."),
          ("Bedömning", "Bara en räkning av hur många villkor som stämmer. Ingen prognos.")]
    for i, (a, b) in enumerate(gl, 3):
        ws3.cell(i, 1, a).font = BOLD; x = ws3.cell(i, 2, b); x.font = BASE; x.alignment = Alignment(wrap_text=True, vertical="top")
    ws3.column_dimensions["A"].width = 30; ws3.column_dimensions["B"].width = 100
    os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True); wb.save(OUT); print(f"OK: {OUT} skriven ({len(d)} kandidater, dag {latest})")

if __name__ == "__main__":
    try: build()
    except Exception as e: print("make_workbook misslyckades:", e); sys.exit(1)
