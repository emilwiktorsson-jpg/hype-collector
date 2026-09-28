#!/usr/bin/env python3
"""
Utvärdera ett förhandsdefinierat urval mot slumpen. Kräver data/candidates.csv + data/outcomes.csv (minst ~60 handelsdagar).
VIKTIGT: fastställ parametrarna nedan INNAN du tittar på resultatet och ändra dem inte för att förbättra siffrorna
(annars mäter du bara hur väl du anpassat dig till historien). Utvärdera på en senare, orörd period.
Antaganden: ingång vid dagens öppning (grov proxy för 'efter öppning'), mål/stopp prövas på dagsstaplarna, stopp först om båda inträffar.
"""
import os, sys, numpy as np, pandas as pd
DATA = os.environ.get("DATA_DIR", "data")
P = dict(min_dollar_vol=20e6, min_pm_chg=2.0, max_pm_chg=15.0, min_pm_vol_pct_adv=1.5, min_mentions_ratio=1.5, min_sources=2,
         require_uptrend=True, target=0.03, stop=0.03, cost_side=0.0025, min_n=30)

def load():
    c = pd.read_csv(f"{DATA}/candidates.csv"); o = pd.read_csv(f"{DATA}/outcomes.csv")
    c = c.sort_values("ts").drop_duplicates(["session_date", "ticker"], keep="last")
    return c.merge(o, on=["session_date", "ticker"], how="inner", suffixes=("", "_o"))

def trade(r):
    e = r.open; tgt, stp = e * (1 + P["target"]), e * (1 - P["stop"])
    if r.low <= stp: x, w = stp, "stopp"
    elif r.high >= tgt: x, w = tgt, "mål"
    else: x, w = r.close, "tid"
    return pd.Series(dict(gross=x / e - 1, why=w))

def summarize(name, d):
    if len(d) < P["min_n"]: print(f"{name:34s} n={len(d):4d}  (för få observationer, min {P['min_n']})"); return
    t = d.apply(trade, axis=1); net = t.gross - 2 * P["cost_side"]
    day = net.groupby(d.session_date.values).mean(); tstat = day.mean() / (day.std() / np.sqrt(len(day))) if len(day) > 2 else np.nan
    sh = t.why.value_counts(normalize=True)
    print(f"{name:34s} n={len(d):4d} brutto {t.gross.mean()*100:+5.2f}%  netto {net.mean()*100:+5.2f}%  träff {(net>0).mean()*100:3.0f}%  "
          f"mål/stopp/tid {sh.get('mål',0)*100:.0f}/{sh.get('stopp',0)*100:.0f}/{sh.get('tid',0)*100:.0f}  dag-t {tstat:+.1f}")

def main():
    d = load(); d["ape_ratio"] = d.ape_mentions / d.ape_mentions_24h.clip(lower=1)
    print(f"Observationer: {len(d)}, handelsdagar: {d.session_date.nunique()}, kandidater/dag: {len(d)/max(d.session_date.nunique(),1):.0f}")
    liq = d[d.avg_dollar_vol_20 >= P["min_dollar_vol"]]            # filtrerar bort ord-som-tickers (IT, AM, JUST...) och illikvida
    move = liq[(liq.pm_chg_pct >= P["min_pm_chg"]) & (liq.pm_chg_pct <= P["max_pm_chg"])]
    up = (move.dist_ma50 > 0) & (move.ret_20d > 0) if P["require_uptrend"] else True
    att = (move.ape_ratio >= P["min_mentions_ratio"]) & (move.n_sources >= P["min_sources"])
    vol = move.pm_vol_pct_adv >= P["min_pm_vol_pct_adv"]
    print(f"Parametrar: {P}\n")
    summarize("A) alla likvida kandidater", liq)
    summarize("B) likvida med pre-market-rörelse", move)
    summarize("C) B + upptrend + pre-market-volym", move[up & vol])
    summarize("D) C + uppmärksamhet (HELA REGELN)", move[up & vol & att])
    summarize("E) B + uppmärksamhet (utan volym)", move[att])
    print("\nTolkning: D måste slå B och A med marginal OCH hålla i en senare orörd period. Annars tillför uppmärksamheten ingenting.")

if __name__ == "__main__": main()
