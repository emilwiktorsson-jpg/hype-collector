#!/usr/bin/env python3
"""
Automatisk loggbok (papper). För varje kandidat som uppfyller alla 5 villkor (TEST) samt de som uppfyller 4 (KONTROLL)
simuleras testregeln på dagens öppning/hög/låg/stängning så snart utfallet finns (efter stängning).
Regeln: ingång = öppning, stopp -3 %, mål +3 %, annars sälj vid stängning. Stopp först om båda inträffar. Kostnad 0,25 % per sida.
Idempotent (loggar varje dag+aktie en gång). Skriver data/paper_log.csv och data/loggbok.xlsx. Lägger inga order.
Villkoren nedan är samma som i make_workbook.py och evaluate.py. Ändra dem inte för att förbättra utfallet.
"""
import os, sys
import numpy as np, pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.formatting.rule import CellIsRule

DATA = os.environ.get("DATA_DIR", "data")
P = dict(min_dollar_vol=20e6, min_pm_chg=2.0, max_pm_chg=15.0, min_pm_vol_pct_adv=1.5, min_mentions_ratio=1.5, min_sources=2,
         target=0.03, stop=0.03, cost=0.0025)
COLS = ["session_date", "ticker", "kategori", "villkor", "ref_kurs", "open", "high", "low", "close", "ut_orsak", "ut_kurs", "brutto", "netto", "open_vs_ref"]

def score(d):
    liq = d.avg_dollar_vol_20.fillna(0) >= P["min_dollar_vol"]
    mv = d.pm_chg_pct.between(P["min_pm_chg"], P["max_pm_chg"])
    vo = d.pm_vol_pct_adv.fillna(-1) >= P["min_pm_vol_pct_adv"]
    up = (d.dist_ma50 > 0) & (d.ret_20d > 0)
    ratio = d.ape_mentions / d.ape_mentions_24h.clip(lower=1)
    at = (ratio >= P["min_mentions_ratio"]) & (d.n_sources.fillna(0) >= P["min_sources"])
    return liq.astype(int) + mv.astype(int) + vo.astype(int) + up.astype(int) + at.astype(int)

def simulate(r):
    e = r.open; tgt, stp = e * (1 + P["target"]), e * (1 - P["stop"])
    if r.low <= stp: x, w = stp, "stopp"
    elif r.high >= tgt: x, w = tgt, "mål"
    else: x, w = r.close, "tid"
    g = x / e - 1
    return pd.Series(dict(ut_orsak=w, ut_kurs=x, brutto=g, netto=g - 2 * P["cost"]))

def update_csv():
    pc, po = f"{DATA}/candidates.csv", f"{DATA}/outcomes.csv"
    log_p = f"{DATA}/paper_log.csv"
    old = pd.read_csv(log_p) if os.path.exists(log_p) else pd.DataFrame(columns=COLS)
    if os.path.exists(pc) and os.path.exists(po):
        c = pd.read_csv(pc).sort_values("ts").drop_duplicates(["session_date", "ticker"], keep="last")
        o = pd.read_csv(po).drop_duplicates(["session_date", "ticker"], keep="last")
        for col in ["avg_dollar_vol_20", "pm_chg_pct", "pm_vol_pct_adv", "dist_ma50", "ret_20d", "ape_mentions", "ape_mentions_24h", "n_sources", "pm_price"]:
            if col not in c: c[col] = np.nan
        c["villkor"] = score(c); c = c[c.villkor >= 4]
        m = c.merge(o, on=["session_date", "ticker"], how="inner", suffixes=("", "_o")).dropna(subset=["open", "high", "low", "close"])
        done = set(zip(old.session_date, old.ticker))
        m = m[[k not in done for k in zip(m.session_date, m.ticker)]]
        if len(m):
            s = m.apply(simulate, axis=1)
            new = pd.DataFrame(dict(session_date=m.session_date.values, ticker=m.ticker.values, kategori=np.where(m.villkor.values == 5, "TEST", "KONTROLL"),
                                    villkor=m.villkor.values, ref_kurs=m.pm_price.values, open=m.open.values, high=m.high.values, low=m.low.values, close=m.close.values,
                                    ut_orsak=s.ut_orsak.values, ut_kurs=s.ut_kurs.values, brutto=s.brutto.values, netto=s.netto.values,
                                    open_vs_ref=(m.open / m.pm_price - 1).values))
            old = pd.concat([old, new], ignore_index=True)
            print(f"OK: {len(new)} nya rader i loggboken ({int((new.kategori == 'TEST').sum())} TEST, {int((new.kategori == 'KONTROLL').sum())} KONTROLL)")
        else: print("inga nya rader att logga")
    else: print("candidates.csv/outcomes.csv saknas än")
    old = old.sort_values(["session_date", "kategori", "ticker"]).reset_index(drop=True)
    old.to_csv(log_p, index=False); return old

def build_workbook(log):
    F = "Arial"; HDR = PatternFill("solid", fgColor="1F3864"); HF = Font(name=F, bold=True, color="FFFFFF", size=10)
    B = Font(name=F, size=10); BB = Font(name=F, size=10, bold=True); T = Font(name=F, size=14, bold=True); NT = Font(name=F, size=9, italic=True, color="595959")
    GR = PatternFill("solid", fgColor="C6EFCE"); RD = PatternFill("solid", fgColor="FFC7CE")
    thin = Side(style="thin", color="BFBFBF"); BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
    wb = Workbook(); w0 = wb.active; w0.title = "Börja här"
    L = [("Automatisk loggbok (papper)", T), ("Uppdateras av sig själv varje natt efter USA-stängning. Du behöver inte fylla i något.", NT), ("", B),
         ("Vad är det här?", BB),
         ("För varje aktie som uppfyllde alla 5 villkor (TEST) simuleras vad testregeln hade gett: köp vid öppning, stopp -3 %, mål +3 %, annars sälj vid stängning, 0,25 % kostnad per sida.", B),
         ("Aktier med 4 av 5 villkor loggas som KONTROLL, så att man kan se om det femte villkoret tillför något.", B), ("", B),
         ("Så läser du den", BB), ("• Bladet 'Sammanfattning' visar antal, träffprocent och snitt per grupp. Bladet 'Loggbok' visar varje affär.", B),
         ("• 'Öppning mot ref.' visar hur långt öppningskursen låg från pre-market-kursen som listan bygger på. Ju större, desto sämre fyllnad.", B), ("", B),
         ("Att tänka på", BB),
         ("• Det är simulerade papperaffärer, inte dina riktiga. Fyllnad vid öppning och fyllnad vid stopp/mål är optimistiska antaganden (ingen slippage, stopp först vid samma dag).", B),
         ("• Med få affärer (under ~30 per grupp) går inga slutsatser att dra. En bra vecka bevisar ingenting.", B),
         ("• Detta är historik och siffror, inte investeringsråd.", B)]
    for i, (t, f) in enumerate(L, 1):
        c = w0.cell(i, 1, t); c.font = f; c.alignment = Alignment(wrap_text=True, vertical="top")
    w0.column_dimensions["A"].width = 120
    ws = wb.create_sheet("Loggbok")
    heads = ["Datum", "Ticker", "Grupp", "Villkor (av 5)", "Ref.-kurs USD", "Öppning", "Hög", "Låg", "Stängning", "Utgång", "Utgångskurs", "Brutto %", "Netto %", "Öppning mot ref."]
    for j, h in enumerate(heads, 1):
        c = ws.cell(1, j, h); c.font = HF; c.fill = HDR; c.border = BOX; c.alignment = Alignment(wrap_text=True, horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 32
    for i, r in log.iterrows():
        n = 2 + i
        vals = [r.session_date, r.ticker, r.kategori, int(r.villkor), r.ref_kurs, r.open, r.high, r.low, r.close, r.ut_orsak, r.ut_kurs, r.brutto, r.netto, r.open_vs_ref]
        for j, v in enumerate(vals, 1):
            if isinstance(v, float) and pd.isna(v): v = None
            c = ws.cell(n, j, v); c.font = BB if j in (2, 3) else B; c.border = BOX
        for j in (5, 6, 7, 8, 9, 11): ws.cell(n, j).number_format = "#,##0.00"
        for j in (12, 13, 14): ws.cell(n, j).number_format = "0.00%"
    last = max(len(log) + 1, 2)
    ws.conditional_formatting.add("M2:M5000", CellIsRule(operator="greaterThan", formula=["0"], fill=GR))
    ws.conditional_formatting.add("M2:M5000", CellIsRule(operator="lessThan", formula=["0"], fill=RD))
    for col, w in zip("ABCDEFGHIJKLMN", [12, 9, 12, 9, 12, 10, 10, 10, 10, 9, 12, 10, 10, 12]): ws.column_dimensions[col].width = w
    ws.freeze_panes = "A2"; ws.auto_filter.ref = f"A1:N{last}"
    s = wb.create_sheet("Sammanfattning", 1)
    s["A1"] = "Sammanfattning per grupp"; s["A1"].font = T
    s["A2"] = "TEST = alla 5 villkor. KONTROLL = 4 av 5. Under ~30 affärer per grupp går inga slutsatser att dra."; s["A2"].font = NT
    hh = ["Nyckeltal", "TEST (5 av 5)", "KONTROLL (4 av 5)"]
    for j, h in enumerate(hh, 1):
        c = s.cell(4, j, h); c.font = HF; c.fill = HDR; c.border = BOX; c.alignment = Alignment(horizontal="center")
    R = "Loggbok!$C$2:$C$5000"; NET = "Loggbok!$M$2:$M$5000"; EX = "Loggbok!$J$2:$J$5000"; DAY = "Loggbok!$A$2:$A$5000"
    def row(i, label, fm, nf):
        s.cell(i, 1, label).font = B
        for j, g in ((2, "TEST"), (3, "KONTROLL")):
            c = s.cell(i, j, fm.replace("{g}", g)); c.font = BB; c.number_format = nf; c.border = BOX; c.alignment = Alignment(horizontal="center")
    row(5, "Antal affärer", f'=COUNTIF({R},"{{g}}")', "0")
    row(6, "Träffprocent (netto > 0)", f'=IF(COUNTIF({R},"{{g}}")=0,"",COUNTIFS({R},"{{g}}",{NET},">0")/COUNTIF({R},"{{g}}"))', "0%")
    row(7, "Snitt netto per affär", f'=IF(COUNTIF({R},"{{g}}")=0,"",AVERAGEIFS({NET},{R},"{{g}}"))', "0.00%")
    row(8, "Summa netto (enkel summa, ej ränta på ränta)", f'=IF(COUNTIF({R},"{{g}}")=0,"",SUMIFS({NET},{R},"{{g}}"))', "0.00%")
    row(9, "Antal som nådde mål", f'=COUNTIFS({R},"{{g}}",{EX},"mål")', "0")
    row(10, "Antal som träffade stopp", f'=COUNTIFS({R},"{{g}}",{EX},"stopp")', "0")
    row(11, "Antal som såldes vid stängning", f'=COUNTIFS({R},"{{g}}",{EX},"tid")', "0")
    s["A13"] = "Antal handelsdagar med minst en loggad affär:"; s["A13"].font = B
    s["B13"] = f'=SUMPRODUCT(({DAY}<>"")/COUNTIF({DAY},{DAY}&""))'; s["B13"].font = BB; s["B13"].number_format = "0"
    s.column_dimensions["A"].width = 46; s.column_dimensions["B"].width = 18; s.column_dimensions["C"].width = 20
    out = f"{DATA}/loggbok.xlsx"; wb.save(out); print(f"OK: {out} skriven ({len(log)} rader)")

if __name__ == "__main__":
    try: build_workbook(update_csv())
    except Exception as e: print("paper_log misslyckades:", e); sys.exit(1)
