#!/usr/bin/env python3
"""
Hype-insamlare (USA). Två jobb:
  python collector.py snapshot   # dagligen ~09:00-09:30 ET: uppmärksamhet + pre-market för kandidater
  python collector.py outcomes   # efter stängning: dagens OHLC för alla loggade kandidater
Lägger inga order. Sparar bara data i data/*.csv (append-only). Källor är oofficiella/gratis och kan ändras -> se data/errors.log.
"""
import os, re, sys, json, time, argparse, datetime as dt, urllib.request, warnings
from zoneinfo import ZoneInfo
import pandas as pd
warnings.filterwarnings("ignore")
DATA = os.environ.get("DATA_DIR", "data"); os.makedirs(DATA, exist_ok=True)
ET = ZoneInfo("America/New_York"); UA = {"User-Agent": "Mozilla/5.0 (research collector)", "Accept": "application/json"}
TICKER = re.compile(r"^[A-Z]{1,5}(-[A-Z])?$")
MAX_UNIVERSE = int(os.environ.get("MAX_UNIVERSE", 150))

def log_err(msg):
    with open(f"{DATA}/errors.log", "a", encoding="utf-8") as f: f.write(f"{dt.datetime.utcnow().isoformat(timespec='seconds')} {msg}\n")
    print("FEL:", msg)

def notify(title, msg):
    topic = os.environ.get("NTFY_TOPIC")
    if not topic: return
    try: urllib.request.urlopen(urllib.request.Request(f"https://ntfy.sh/{topic}", data=msg.encode(), headers={"Title": title.encode("utf-8")}), timeout=20)
    except Exception as e: print("notis misslyckades", e)

def http_json(url, retries=2):
    for i in range(retries + 1):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25))
        except Exception as e:
            if i == retries: raise
            time.sleep(2 * (i + 1))

def append(name, df):
    p = f"{DATA}/{name}"; df.to_csv(p, mode="a", header=not os.path.exists(p), index=False)

# ---------------- uppmärksamhet ----------------
def collect_attention(ts):
    rows = []
    try:
        for pg in (1, 2, 3):
            for r in http_json(f"https://apewisdom.io/api/v1.0/filter/all-stocks/page/{pg}")["results"]:
                rows.append(dict(ts=ts, source="apewisdom", rank=r["rank"], ticker=r["ticker"], name=r.get("name"), mentions=r.get("mentions"),
                                 upvotes=r.get("upvotes"), mentions_24h=r.get("mentions_24h_ago"), rank_24h=r.get("rank_24h_ago"), extra=""))
    except Exception as e: log_err(f"apewisdom: {e}")
    try:
        for i, x in enumerate(http_json("https://api.stocktwits.com/api/2/trending/symbols.json")["symbols"], 1):
            rows.append(dict(ts=ts, source="stocktwits", rank=i, ticker=x["symbol"], name=x.get("title"), mentions=None, upvotes=None, mentions_24h=None,
                             rank_24h=None, extra=json.dumps({"watchlist": x.get("watchlist_count"), "exch": x.get("exchange")})))
    except Exception as e: log_err(f"stocktwits: {e}")
    try:
        qs = http_json("https://query1.finance.yahoo.com/v1/finance/trending/US")["finance"]["result"][0]["quotes"]
        for i, x in enumerate(qs, 1): rows.append(dict(ts=ts, source="yahoo_trending", rank=i, ticker=x["symbol"], name=None, mentions=None, upvotes=None, mentions_24h=None, rank_24h=None, extra=""))
    except Exception as e: log_err(f"yahoo_trending: {e}")
    try:
        import yfinance as yf
        for q in ("day_gainers", "most_actives"):
            for i, x in enumerate(yf.screen(q, count=25).get("quotes", []), 1):
                rows.append(dict(ts=ts, source=f"yahoo_{q}", rank=i, ticker=x["symbol"], name=x.get("shortName"), mentions=None, upvotes=None, mentions_24h=None, rank_24h=None,
                                 extra=json.dumps({"chg": x.get("regularMarketChangePercent"), "vol": x.get("regularMarketVolume"), "adv3m": x.get("averageDailyVolume3Month"), "mcap": x.get("marketCap")})))
    except Exception as e: log_err(f"yahoo_screener: {e}")
    return pd.DataFrame(rows)

# ---------------- pre-market (Nasdaq) ----------------
def parse_pm(d):
    out = {}
    m = re.search(r"\$([\d,\.]+)", (d.get("previousInfo") or "")); out["prev_close"] = float(m.group(1).replace(",", "")) if m else None
    rows = (d.get("infoTable") or {}).get("rows") or []
    if not rows: return out
    r = rows[0]; m = re.search(r"\$([\d,\.]+)\s+([+-]?[\d,\.]+)\s+\(([+-]?[\d\.]+)%\)", r.get("consolidated") or "")
    if m: out.update(pm_price=float(m.group(1).replace(",", "")), pm_chg=float(m.group(2).replace(",", "")), pm_chg_pct=float(m.group(3)))
    try: out["pm_volume"] = int(str(r.get("volume", "0")).replace(",", ""))
    except Exception: out["pm_volume"] = None
    for k, key in (("highPrice", "pm_high"), ("lowPrice", "pm_low")):
        m = re.search(r"\$([\d,\.]+)", r.get(k) or ""); out[key] = float(m.group(1).replace(",", "")) if m else None
    return out

def premarket(ticker):
    for ac in ("stocks", "etf"):
        try:
            d = http_json(f"https://api.nasdaq.com/api/quote/{ticker}/extended-trading?markettype=pre&assetclass={ac}", retries=1).get("data")
            if d: return parse_pm(d)
        except Exception: pass
    return {}

def context(tickers):
    import yfinance as yf
    out = {}
    try:
        h = yf.download(tickers, period="4mo", interval="1d", auto_adjust=False, group_by="ticker", progress=False, threads=True)
    except Exception as e: log_err(f"yahoo_context: {e}"); return out
    for t in tickers:
        try:
            x = h[t].dropna(subset=["Close"]) if len(tickers) > 1 else h.dropna(subset=["Close"])
            today_et = dt.datetime.now(ET).date()
            x = x[x.index.date < today_et]
            if len(x) < 25: continue
            c, v = x["Close"], x["Volume"]
            out[t] = dict(y_prev_close=float(c.iloc[-1]), avg_vol_20=float(v.tail(20).mean()), avg_dollar_vol_20=float((c * v).tail(20).mean()),
                          ret_5d=float(c.iloc[-1] / c.iloc[-6] - 1), ret_20d=float(c.iloc[-1] / c.iloc[-21] - 1),
                          dist_ma50=float(c.iloc[-1] / c.tail(50).mean() - 1) if len(c) >= 50 else None)
        except Exception: pass
    return out

def snapshot(guard):
    now_et = dt.datetime.now(ET)
    if guard and not (now_et.weekday() < 5 and dt.time(8, 30) <= now_et.time() <= dt.time(9, 29)):
        print(f"utanför fönstret (ET {now_et:%H:%M}) - hoppar över"); return
    ts = dt.datetime.utcnow().isoformat(timespec="seconds"); att = collect_attention(ts)
    if att.empty: notify("Hype-insamlare FEL", "Inga uppmärksamhetsdata hämtades."); sys.exit(1)
    append("attention.csv", att)
    a = att.copy(); a["ticker"] = a["ticker"].astype(str).str.upper()
    ape = a[a.source == "apewisdom"].set_index("ticker"); st = a[a.source == "stocktwits"].set_index("ticker")
    cand = []
    for src, n in (("apewisdom", 60), ("stocktwits", 30), ("yahoo_trending", 30), ("yahoo_day_gainers", 25), ("yahoo_most_actives", 25)):
        s = a[a.source == src].sort_values("rank").head(n)
        if src == "stocktwits": s = s[~s.extra.str.contains("CRYPTO")]
        cand += [t for t in s.ticker if TICKER.match(t)]
    universe = list(dict.fromkeys(cand))[:MAX_UNIVERSE]; ctx = context(universe); rows = []
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=6) as ex: pms = list(ex.map(premarket, universe))
    for t, pm in zip(universe, pms):
        r = dict(ts=ts, session_date=str(now_et.date()), ticker=t, **pm, **ctx.get(t, {}))
        if t in ape.index:
            e = ape.loc[t]; e = e.iloc[0] if isinstance(e, pd.DataFrame) else e
            r.update(ape_rank=e["rank"], ape_mentions=e["mentions"], ape_mentions_24h=e["mentions_24h"], ape_rank_24h=e["rank_24h"])
        if t in st.index: r["st_rank"] = st.loc[[t]]["rank"].iloc[0]
        r["n_sources"] = int((a[a.ticker == t].source.nunique()))
        if r.get("pm_volume") is not None and r.get("avg_vol_20"): r["pm_vol_pct_adv"] = r["pm_volume"] / r["avg_vol_20"] * 100
        rows.append(r)
    df = pd.DataFrame(rows); append("candidates.csv", df)
    append("heartbeat.csv", pd.DataFrame([dict(ts=ts, attention_rows=len(att), candidates=len(df), with_premarket=int(df.get("pm_volume", pd.Series(dtype=float)).notna().sum()))]))
    print(f"OK: {len(att)} uppmärksamhetsrader, {len(df)} kandidater, {int(df['pm_volume'].notna().sum()) if 'pm_volume' in df else 0} med pre-market-data")
    done = dt.datetime.now(ET); print(f"Klar {done:%H:%M} ET ({(done - now_et).seconds} s)")
    if guard and done.time() > dt.time(9, 30): notify("Hype-insamlare SEN", f"Snapshot klar {done:%H:%M} ET, efter USA-öppning.")

# ---------------- utfall ----------------
def outcomes(only_date=None):
    import yfinance as yf
    p = f"{DATA}/candidates.csv"
    if not os.path.exists(p): print("ingen candidates.csv än"); return
    c = pd.read_csv(p, usecols=["session_date", "ticker"]).drop_duplicates()
    if only_date: c = c[c.session_date == only_date]
    done = pd.read_csv(f"{DATA}/outcomes.csv", usecols=["session_date", "ticker"]) if os.path.exists(f"{DATA}/outcomes.csv") else pd.DataFrame(columns=["session_date", "ticker"])
    c = c.merge(done.assign(d=1), how="left", on=["session_date", "ticker"]); c = c[c.d.isna()].drop(columns="d")
    now_et = dt.datetime.now(ET); c = c[(pd.to_datetime(c.session_date).dt.date < now_et.date()) | (now_et.time() > dt.time(17, 0))]
    if c.empty: print("inga nya utfall att hämta"); return
    tk = sorted(c.ticker.unique()); d0 = pd.to_datetime(c.session_date).min() - pd.Timedelta(days=3)
    h = yf.download(tk, start=d0.strftime("%Y-%m-%d"), interval="1d", auto_adjust=False, group_by="ticker", progress=False, threads=True)
    rows = []
    for _, r in c.iterrows():
        try:
            x = (h[r.ticker] if len(tk) > 1 else h).dropna(subset=["Close"]); x.index = pd.to_datetime(x.index).normalize()
            d = pd.Timestamp(r.session_date)
            if d not in x.index: continue
            i = x.index.get_loc(d); row = x.iloc[i]; prv = x.iloc[i - 1] if i > 0 else None; nxt = x.iloc[i + 1] if i + 1 < len(x) else None
            rows.append(dict(session_date=r.session_date, ticker=r.ticker, open=row.Open, high=row.High, low=row.Low, close=row.Close, volume=row.Volume,
                             prev_close=None if prv is None else prv.Close, next_open=None if nxt is None else nxt.Open, next_close=None if nxt is None else nxt.Close))
        except Exception: continue
    if rows: append("outcomes.csv", pd.DataFrame(rows)); print(f"OK: {len(rows)} utfall sparade")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("job", choices=["snapshot", "outcomes"]); ap.add_argument("--no-guard", action="store_true"); ap.add_argument("--date")
    a = ap.parse_args()
    try:
        snapshot(guard=not a.no_guard) if a.job == "snapshot" else outcomes(a.date)
    except SystemExit: raise
    except Exception as e: log_err(f"{a.job}: {e}"); notify("Hype-insamlare FEL", f"{a.job} kraschade: {e}"); sys.exit(1)
#!/usr/bin/env python3
"""
Hype-insamlare (USA). Två jobb:
  python collector.py snapshot   # dagligen ~09:00-09:30 ET: uppmärksamhet + pre-market för kandidater
  python collector.py outcomes   # efter stängning: dagens OHLC för alla loggade kandidater
Lägger inga order. Sparar bara data i data/*.csv (append-only). Källor är oofficiella/gratis och kan ändras -> se data/errors.log.
"""
import os, re, sys, json, time, argparse, datetime as dt, urllib.request, warnings
from zoneinfo import ZoneInfo
import pandas as pd
warnings.filterwarnings("ignore")
DATA = os.environ.get("DATA_DIR", "data"); os.makedirs(DATA, exist_ok=True)
ET = ZoneInfo("America/New_York"); UA = {"User-Agent": "Mozilla/5.0 (research collector)", "Accept": "application/json"}
TICKER = re.compile(r"^[A-Z]{1,5}(-[A-Z])?$")
MAX_UNIVERSE = int(os.environ.get("MAX_UNIVERSE", 150))

def log_err(msg):
    with open(f"{DATA}/errors.log", "a", encoding="utf-8") as f: f.write(f"{dt.datetime.utcnow().isoformat(timespec='seconds')} {msg}\n")
    print("FEL:", msg)

def notify(title, msg):
    topic = os.environ.get("NTFY_TOPIC")
    if not topic: return
    try: urllib.request.urlopen(urllib.request.Request(f"https://ntfy.sh/{topic}", data=msg.encode(), headers={"Title": title.encode("utf-8")}), timeout=20)
    except Exception as e: print("notis misslyckades", e)

def http_json(url, retries=2):
    for i in range(retries + 1):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25))
        except Exception as e:
            if i == retries: raise
            time.sleep(2 * (i + 1))

def append(name, df):
    p = f"{DATA}/{name}"; df.to_csv(p, mode="a", header=not os.path.exists(p), index=False)

# ---------------- uppmärksamhet ----------------
def collect_attention(ts):
    rows = []
    try:
        for pg in (1, 2, 3):
            for r in http_json(f"https://apewisdom.io/api/v1.0/filter/all-stocks/page/{pg}")["results"]:
                rows.append(dict(ts=ts, source="apewisdom", rank=r["rank"], ticker=r["ticker"], name=r.get("name"), mentions=r.get("mentions"),
                                 upvotes=r.get("upvotes"), mentions_24h=r.get("mentions_24h_ago"), rank_24h=r.get("rank_24h_ago"), extra=""))
    except Exception as e: log_err(f"apewisdom: {e}")
    try:
        for i, x in enumerate(http_json("https://api.stocktwits.com/api/2/trending/symbols.json")["symbols"], 1):
            rows.append(dict(ts=ts, source="stocktwits", rank=i, ticker=x["symbol"], name=x.get("title"), mentions=None, upvotes=None, mentions_24h=None,
                             rank_24h=None, extra=json.dumps({"watchlist": x.get("watchlist_count"), "exch": x.get("exchange")})))
    except Exception as e: log_err(f"stocktwits: {e}")
    try:
        qs = http_json("https://query1.finance.yahoo.com/v1/finance/trending/US")["finance"]["result"][0]["quotes"]
        for i, x in enumerate(qs, 1): rows.append(dict(ts=ts, source="yahoo_trending", rank=i, ticker=x["symbol"], name=None, mentions=None, upvotes=None, mentions_24h=None, rank_24h=None, extra=""))
    except Exception as e: log_err(f"yahoo_trending: {e}")
    try:
        import yfinance as yf
        for q in ("day_gainers", "most_actives"):
            for i, x in enumerate(yf.screen(q, count=25).get("quotes", []), 1):
                rows.append(dict(ts=ts, source=f"yahoo_{q}", rank=i, ticker=x["symbol"], name=x.get("shortName"), mentions=None, upvotes=None, mentions_24h=None, rank_24h=None,
                                 extra=json.dumps({"chg": x.get("regularMarketChangePercent"), "vol": x.get("regularMarketVolume"), "adv3m": x.get("averageDailyVolume3Month"), "mcap": x.get("marketCap")})))
    except Exception as e: log_err(f"yahoo_screener: {e}")
    return pd.DataFrame(rows)

# ---------------- pre-market (Nasdaq) ----------------
def parse_pm(d):
    out = {}
    m = re.search(r"\$([\d,\.]+)", (d.get("previousInfo") or "")); out["prev_close"] = float(m.group(1).replace(",", "")) if m else None
    rows = (d.get("infoTable") or {}).get("rows") or []
    if not rows: return out
    r = rows[0]; m = re.search(r"\$([\d,\.]+)\s+([+-]?[\d,\.]+)\s+\(([+-]?[\d\.]+)%\)", r.get("consolidated") or "")
    if m: out.update(pm_price=float(m.group(1).replace(",", "")), pm_chg=float(m.group(2).replace(",", "")), pm_chg_pct=float(m.group(3)))
    try: out["pm_volume"] = int(str(r.get("volume", "0")).replace(",", ""))
    except Exception: out["pm_volume"] = None
    for k, key in (("highPrice", "pm_high"), ("lowPrice", "pm_low")):
        m = re.search(r"\$([\d,\.]+)", r.get(k) or ""); out[key] = float(m.group(1).replace(",", "")) if m else None
    return out

def premarket(ticker):
    for ac in ("stocks", "etf"):
        try:
            d = http_json(f"https://api.nasdaq.com/api/quote/{ticker}/extended-trading?markettype=pre&assetclass={ac}", retries=1).get("data")
            if d: return parse_pm(d)
        except Exception: pass
    return {}

def context(tickers):
    import yfinance as yf
    out = {}
    try:
        h = yf.download(tickers, period="4mo", interval="1d", auto_adjust=False, group_by="ticker", progress=False, threads=True)
    except Exception as e: log_err(f"yahoo_context: {e}"); return out
    for t in tickers:
        try:
            x = h[t].dropna(subset=["Close"]) if len(tickers) > 1 else h.dropna(subset=["Close"])
            today_et = dt.datetime.now(ET).date()
            x = x[x.index.date < today_et]
            if len(x) < 25: continue
            c, v = x["Close"], x["Volume"]
            out[t] = dict(y_prev_close=float(c.iloc[-1]), avg_vol_20=float(v.tail(20).mean()), avg_dollar_vol_20=float((c * v).tail(20).mean()),
                          ret_5d=float(c.iloc[-1] / c.iloc[-6] - 1), ret_20d=float(c.iloc[-1] / c.iloc[-21] - 1),
                          dist_ma50=float(c.iloc[-1] / c.tail(50).mean() - 1) if len(c) >= 50 else None)
        except Exception: pass
    return out

def snapshot(guard):
    now_et = dt.datetime.now(ET)
    if guard and not (now_et.weekday() < 5 and dt.time(8, 45) <= now_et.time() <= dt.time(9, 29)):
        print(f"utanför fönstret (ET {now_et:%H:%M}) - hoppar över"); return
    ts = dt.datetime.utcnow().isoformat(timespec="seconds"); att = collect_attention(ts)
    if att.empty: notify("Hype-insamlare FEL", "Inga uppmärksamhetsdata hämtades."); sys.exit(1)
    append("attention.csv", att)
    a = att.copy(); a["ticker"] = a["ticker"].astype(str).str.upper()
    ape = a[a.source == "apewisdom"].set_index("ticker"); st = a[a.source == "stocktwits"].set_index("ticker")
    cand = []
    for src, n in (("apewisdom", 60), ("stocktwits", 30), ("yahoo_trending", 30), ("yahoo_day_gainers", 25), ("yahoo_most_actives", 25)):
        s = a[a.source == src].sort_values("rank").head(n)
        if src == "stocktwits": s = s[~s.extra.str.contains("CRYPTO")]
        cand += [t for t in s.ticker if TICKER.match(t)]
    universe = list(dict.fromkeys(cand))[:MAX_UNIVERSE]; ctx = context(universe); rows = []
    for t in universe:
        pm = premarket(t); time.sleep(0.2)
        r = dict(ts=ts, session_date=str(now_et.date()), ticker=t, **pm, **ctx.get(t, {}))
        if t in ape.index:
            e = ape.loc[t]; e = e.iloc[0] if isinstance(e, pd.DataFrame) else e
            r.update(ape_rank=e["rank"], ape_mentions=e["mentions"], ape_mentions_24h=e["mentions_24h"], ape_rank_24h=e["rank_24h"])
        if t in st.index: r["st_rank"] = st.loc[[t]]["rank"].iloc[0]
        r["n_sources"] = int((a[a.ticker == t].source.nunique()))
        if r.get("pm_volume") is not None and r.get("avg_vol_20"): r["pm_vol_pct_adv"] = r["pm_volume"] / r["avg_vol_20"] * 100
        rows.append(r)
    df = pd.DataFrame(rows); append("candidates.csv", df)
    append("heartbeat.csv", pd.DataFrame([dict(ts=ts, attention_rows=len(att), candidates=len(df), with_premarket=int(df.get("pm_volume", pd.Series(dtype=float)).notna().sum()))]))
    print(f"OK: {len(att)} uppmärksamhetsrader, {len(df)} kandidater, {int(df['pm_volume'].notna().sum()) if 'pm_volume' in df else 0} med pre-market-data")

# ---------------- utfall ----------------
def outcomes(only_date=None):
    import yfinance as yf
    p = f"{DATA}/candidates.csv"
    if not os.path.exists(p): print("ingen candidates.csv än"); return
    c = pd.read_csv(p, usecols=["session_date", "ticker"]).drop_duplicates()
    if only_date: c = c[c.session_date == only_date]
    done = pd.read_csv(f"{DATA}/outcomes.csv", usecols=["session_date", "ticker"]) if os.path.exists(f"{DATA}/outcomes.csv") else pd.DataFrame(columns=["session_date", "ticker"])
    c = c.merge(done.assign(d=1), how="left", on=["session_date", "ticker"]); c = c[c.d.isna()].drop(columns="d")
    now_et = dt.datetime.now(ET); c = c[(pd.to_datetime(c.session_date).dt.date < now_et.date()) | (now_et.time() > dt.time(17, 0))]
    if c.empty: print("inga nya utfall att hämta"); return
    tk = sorted(c.ticker.unique()); d0 = pd.to_datetime(c.session_date).min() - pd.Timedelta(days=3)
    h = yf.download(tk, start=d0.strftime("%Y-%m-%d"), interval="1d", auto_adjust=False, group_by="ticker", progress=False, threads=True)
    rows = []
    for _, r in c.iterrows():
        try:
            x = (h[r.ticker] if len(tk) > 1 else h).dropna(subset=["Close"]); x.index = pd.to_datetime(x.index).normalize()
            d = pd.Timestamp(r.session_date)
            if d not in x.index: continue
            i = x.index.get_loc(d); row = x.iloc[i]; prv = x.iloc[i - 1] if i > 0 else None; nxt = x.iloc[i + 1] if i + 1 < len(x) else None
            rows.append(dict(session_date=r.session_date, ticker=r.ticker, open=row.Open, high=row.High, low=row.Low, close=row.Close, volume=row.Volume,
                             prev_close=None if prv is None else prv.Close, next_open=None if nxt is None else nxt.Open, next_close=None if nxt is None else nxt.Close))
        except Exception: continue
    if rows: append("outcomes.csv", pd.DataFrame(rows)); print(f"OK: {len(rows)} utfall sparade")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("job", choices=["snapshot", "outcomes"]); ap.add_argument("--no-guard", action="store_true"); ap.add_argument("--date")
    a = ap.parse_args()
    try:
        snapshot(guard=not a.no_guard) if a.job == "snapshot" else outcomes(a.date)
    except SystemExit: raise
    except Exception as e: log_err(f"{a.job}: {e}"); notify("Hype-insamlare FEL", f"{a.job} kraschade: {e}"); sys.exit(1)
