#!/usr/bin/env python3
"""
Återskapar perioden då den dagliga insamlingen stod still (från 2026-10-26) ur Yahoos 5-minutersdata med förhandel.
Lägger inga order. Skriver data/backfill/recon.csv och data/backfill/summary.md.

Vad som GÅR att återskapa: förhandelskurs och -volym kl 09:25 ET, likviditet, trend, dagens kursbana i 5-minuterssteg.
Vad som INTE går: Reddit/Stocktwits-uppmärksamheten (ingen historik) och dagens faktiska hype-lista.
Urvalet är därför alla aktier som någon gång legat i candidates.csv, och villkor 5 (uppmärksamhet) saknas.
Dagarna 6-23 okt återskapas också, som facit mot de riktiga loggarna.
Regeln är densamma som i paper_log.py: köp öppning, stopp -3 %, mål +3 %, annars stängning, 0,25 % per sida.
"""
import os, sys, datetime as dt, warnings
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd
import yfinance as yf
warnings.filterwarnings("ignore")

DATA = os.environ.get("DATA_DIR", "data"); OUT = f"{DATA}/backfill"; os.makedirs(OUT, exist_ok=True)
ET = ZoneInfo("America/New_York")
P = dict(min_dollar_vol=20e6, min_pm_chg=2.0, max_pm_chg=15.0, min_pm_vol_pct_adv=1.5, min_mentions_ratio=1.5, min_sources=2,
         target=0.03, stop=0.03, cost=0.0025)
SNAP_MIN = 9 * 60 + 25      # ögonblicksbild 09:25 ET, som de riktiga körningarna 6-23 okt
GAP_START = "2026-10-26"
CHUNK = 80


def chunks(a, n):
    for i in range(0, len(a), n): yield a[i:i + n]


def pick(h, t, many):
    try:
        x = h[t] if many else h
        return x.dropna(subset=["Close"])
    except Exception:
        return pd.DataFrame()


def daily_feats(x):
    c, v = x["Close"], x["Volume"]
    f = pd.DataFrame(index=x.index)
    f["prev_close"] = c.shift(1)
    f["avg_vol_20"] = v.rolling(20).mean().shift(1)
    f["avg_dollar_vol_20"] = (c * v).rolling(20).mean().shift(1)
    f["ret_20d"] = (c / c.shift(20) - 1).shift(1)
    f["dist_ma50"] = (c / c.rolling(50).mean() - 1).shift(1)
    f["open"], f["high"], f["low"], f["close"] = x["Open"], x["High"], x["Low"], x["Close"]
    f["next_close"] = c.shift(-1)
    f.index = pd.to_datetime(f.index).tz_localize(None).normalize()
    return f


def intraday_feats(x):
    out = {}
    if x.empty: return out
    idx = x.index
    idx = idx.tz_localize("UTC") if idx.tz is None else idx
    x = x.copy(); x.index = idx.tz_convert(ET)
    mins = x.index.hour * 60 + x.index.minute
    for d, g in x.groupby(x.index.date):
        m = mins[x.index.date == d]
        pm = g[(m >= 240) & (m < SNAP_MIN)]
        rg = g[(m >= 570) & (m < 960)]
        r = {}
        if len(pm):
            r.update(pm_price=float(pm["Close"].iloc[-1]), pm_volume=float(pm["Volume"].sum()), pm_bars=len(pm))
        if len(rg) >= 6:
            r["bars"] = rg[["High", "Low", "Close"]].values
        out[pd.Timestamp(d)] = r
    return out


def sim_daily(o, h, l, c):
    """Som paper_log.py: stopp räknas först om både stopp och mål nåtts under dagen."""
    tgt, stp = o * (1 + P["target"]), o * (1 - P["stop"])
    if l <= stp: return "stopp", stp / o - 1
    if h >= tgt: return "mål", tgt / o - 1
    return "tid", c / o - 1


def sim_path(o, bars):
    """Följer dagens 5-minutersstaplar i tidsordning. Stopp först om båda nås i samma stapel."""
    tgt, stp = o * (1 + P["target"]), o * (1 - P["stop"])
    for h, l, c in bars:
        if l <= stp: return "stopp", stp / o - 1
        if h >= tgt: return "mål", tgt / o - 1
    return "tid", bars[-1][2] / o - 1


def build():
    cand = pd.read_csv(f"{DATA}/candidates.csv")
    cand = cand.sort_values("ts").drop_duplicates(["session_date", "ticker"], keep="last")
    tickers = sorted(cand.ticker.dropna().astype(str).unique())
    ever_hype = set(cand[cand.urval == "hype"].ticker)
    print(f"{len(tickers)} aktier i urvalet, {len(ever_hype)} har varit hype-kandidater")
    rows = []
    for n, ch in enumerate(chunks(tickers, CHUNK), 1):
        many = len(ch) > 1
        try:
            hd = yf.download(ch, period="9mo", interval="1d", auto_adjust=False, group_by="ticker", progress=False, threads=True)
            hi = yf.download(ch, period="60d", interval="5m", prepost=True, auto_adjust=False, group_by="ticker", progress=False, threads=True)
        except Exception as e:
            print("FEL nedladdning", n, e); continue
        for t in ch:
            xd, xi = pick(hd, t, many), pick(hi, t, many)
            if len(xd) < 60 or xi.empty: continue
            f, intr = daily_feats(xd), intraday_feats(xi)
            for d, r in intr.items():
                if d not in f.index or "bars" not in r: continue
                q = f.loc[d]
                if isinstance(q, pd.DataFrame): q = q.iloc[-1]
                if not (q.open > 0 and q.prev_close > 0): continue
                row = dict(session_date=d.strftime("%Y-%m-%d"), ticker=t, ever_hype=int(t in ever_hype), prev_close=q.prev_close,
                           pm_price=r.get("pm_price"), pm_volume=r.get("pm_volume"), pm_bars=r.get("pm_bars", 0),
                           avg_vol_20=q.avg_vol_20, avg_dollar_vol_20=q.avg_dollar_vol_20, ret_20d=q.ret_20d, dist_ma50=q.dist_ma50,
                           open=q.open, high=q.high, low=q.low, close=q.close, next_close=q.next_close)
                ea, ga = sim_daily(q.open, q.high, q.low, q.close); eb, gb = sim_path(q.open, r["bars"])
                row.update(exit_a=ea, net_a=ga - 2 * P["cost"], exit_b=eb, net_b=gb - 2 * P["cost"], oc_ret=q.close / q.open - 1)
                rows.append(row)
        print(f"del {n}: {len(rows)} rader hittills", flush=True)
    d = pd.DataFrame(rows)
    if d.empty: print("ingen data hämtad"); sys.exit(1)
    d["pm_chg_pct"] = (d.pm_price / d.prev_close - 1) * 100
    d["pm_vol_pct_adv"] = d.pm_volume / d.avg_vol_20 * 100
    d["liq"] = (d.avg_dollar_vol_20.fillna(0) >= P["min_dollar_vol"]).astype(int)
    d["mv"] = d.pm_chg_pct.between(P["min_pm_chg"], P["max_pm_chg"]).astype(int)
    d["vo"] = (d.pm_vol_pct_adv.fillna(-1) >= P["min_pm_vol_pct_adv"]).astype(int)
    d["up"] = ((d.dist_ma50 > 0) & (d.ret_20d > 0)).astype(int)
    d["k4"] = d.liq + d.mv + d.vo + d.up
    # riktiga loggade värden där de finns (facit 6-23 okt)
    ratio = cand.ape_mentions / cand.ape_mentions_24h.clip(lower=1)
    cand["at_real"] = ((ratio >= P["min_mentions_ratio"]) & (cand.n_sources.fillna(0) >= P["min_sources"])).astype(int)
    real = cand[["session_date", "ticker", "urval", "pm_chg_pct", "pm_volume", "at_real"]].rename(
        columns=dict(urval="urval_real", pm_chg_pct="pm_chg_pct_real", pm_volume="pm_volume_real"))
    d = d.merge(real, on=["session_date", "ticker"], how="left")
    d = d.sort_values(["session_date", "ticker"]).reset_index(drop=True)
    d.to_csv(f"{OUT}/recon.csv", index=False, float_format="%.6g")
    return d


def line(d, col):
    x = d[col].dropna()
    if not len(x): return "0 | – | – | –"
    return f"{len(x)} | {x.mean() * 100:+.2f} % | {x.median() * 100:+.2f} % | {(x > 0).mean() * 100:.0f} %"


def summary(d):
    L = ["# Återskapad period – hype-collector", "",
         f"Skapad {dt.datetime.utcnow():%Y-%m-%d %H:%M} UTC. Dagar: {d.session_date.min()} – {d.session_date.max()} ({d.session_date.nunique()} handelsdagar), {d.ticker.nunique()} aktier.",
         "Uppmärksamhetsvillkoret (Reddit) går inte att återskapa. \"4 av 4\" = likviditet, förhandel +2..15 %, förhandelsvolym, trend.",
         "Netto = efter 0,25 % per sida. A = dagsdata, stopp först (som paper_log.py). B = 5-minutersbana i tidsordning.", ""]
    ov = d[d.session_date < GAP_START]; gp = d[d.session_date >= GAP_START]
    # facit
    v = ov.dropna(subset=["pm_chg_pct", "pm_chg_pct_real"])
    L += ["## Facit: återskapat mot riktigt loggat (6–23 okt)", ""]
    if len(v) > 20:
        L += [f"- Rader med båda värdena: {len(v)}",
              f"- Förhandelsrörelse: korrelation {v.pm_chg_pct.corr(v.pm_chg_pct_real):.2f}, medianavvikelse {(v.pm_chg_pct - v.pm_chg_pct_real).abs().median():.2f} procentenheter",
              f"- Villkoret +2..15 % stämmer i {((v.pm_chg_pct.between(2, 15)) == (v.pm_chg_pct_real.between(2, 15))).mean() * 100:.0f} % av raderna"]
        w = v[(v.pm_volume_real > 0)]
        if len(w): L += [f"- Förhandelsvolym Yahoo / Nasdaq: median {(w.pm_volume / w.pm_volume_real).median():.2f}, andel rader där Yahoo visar noll: {(w.pm_volume == 0).mean() * 100:.0f} %"]
    else: L += ["- För få överlappande rader för jämförelse."]
    L += [""]
    for name, x in (("Facitperiod 6–23 okt", ov), (f"Luckan {GAP_START} –", gp)):
        lq = x[x.liq == 1]
        L += [f"## {name} ({x.session_date.nunique()} dagar)", "", "| Grupp | Mått | Antal | Snitt | Median | Andel plus |", "|---|---|---|---|---|---|"]
        groups = [("Alla likvida", lq), ("Likvida, varit hype-kandidat", lq[lq.ever_hype == 1]), ("Likvida, aldrig hype (jämförelse)", lq[lq.ever_hype == 0]),
                  ("4 av 4 villkor", x[x.k4 == 4]), ("4 av 4, varit hype-kandidat", x[(x.k4 == 4) & (x.ever_hype == 1)]),
                  ("3 av 4 villkor", x[x.k4 == 3]),
                  ("Likvid + förhandel +2..15 % (utan volym/trend)", lq[lq.mv == 1]),
                  ("Likvid, förhandel +2..5 %", lq[lq.pm_chg_pct.between(2, 5)]), ("Likvid, förhandel +5..15 %", lq[(lq.pm_chg_pct > 5) & (lq.pm_chg_pct <= 15)]),
                  ("Likvid, förhandel över +15 %", lq[lq.pm_chg_pct > 15]), ("Likvid, förhandel under -2 %", lq[lq.pm_chg_pct < -2]),
                  ("Likvid, förhandel under -5 %", lq[lq.pm_chg_pct < -5])]
        for g, y in groups:
            L += [f"| {g} | öppning→stängning, ingen kostnad | {line(y, 'oc_ret')} |", f"| {g} | regel A netto | {line(y, 'net_a')} |", f"| {g} | regel B netto | {line(y, 'net_b')} |"]
        L += [""]
    k = gp[gp.k4 == 4]
    L += ["## Luckan dag för dag: 4 av 4 villkor, regel B netto", "", "| Dag | Antal | Snitt | Mål | Stopp | Tid |", "|---|---|---|---|---|---|"]
    for day, y in k.groupby("session_date"):
        L += [f"| {day} | {len(y)} | {y.net_b.mean() * 100:+.2f} % | {(y.exit_b == 'mål').sum()} | {(y.exit_b == 'stopp').sum()} | {(y.exit_b == 'tid').sum()} |"]
    if len(k):
        dm = k.groupby("session_date").net_b.mean()
        L += ["", f"Dagssnitt: {dm.mean() * 100:+.2f} % per dag, {int((dm > 0).sum())} av {len(dm)} dagar plus, sämsta dag {dm.min() * 100:+.2f} %, bästa {dm.max() * 100:+.2f} %."]
    open(f"{OUT}/summary.md", "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    summary(build())
