"""Paper record for the frozen results-day short. No orders, no account, public data only.
    PYTHONPATH=. python3 research/money_v3/v11_results_short/paper.py [START=2026-12-28]
Run it any evening after about 19:00 IST. It lists tomorrow's shorts (saved with a timestamp, so the record cannot be rewritten later) and scores past ones on 1-minute prices.
RULE (frozen 2026-12-25): results day r; fall of more than 2% from close r-1 to close r+1; value on r or r+1 above 2x the 60-day median; median value above Rs 2cr; EQ series, no F&O,
on the broker's intraday list; worst 5 falls. Short 09:16-09:20, cover 15:10-15:19, Rs 4.2L each, at most 1% of daily value."""
import datetime as dt, html, io, re, sys, time, zipfile
from pathlib import Path
import numpy as np, pandas as pd, requests
sys.path.insert(0, "research/money_v2"); from fetch import day as nse_day
E = Path("data/events"); D = Path("data/paper"); PICKS = Path("research/money_v3/v11_results_short/paper_picks.csv"); S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0"
start = pd.Timestamp(sys.argv[1] if len(sys.argv) > 1 else "2026-12-28"); replay = "replay" in sys.argv; today = pd.Timestamp(dt.date.today()); D.mkdir(parents=True, exist_ok=True)
def get(u, f):
    if f.exists(): return f.read_bytes()
    time.sleep(.4); r = S.get(u, timeout=60)
    if r.status_code == 404: return None
    if r.status_code != 200: raise SystemExit(f"{u} answered {r.status_code}; run again later")
    f.write_bytes(r.content); return r.content
def cm(d):
    f = D / f"cm_{d:%Y%m%d}.parquet"
    if f.exists(): return pd.read_parquet(f)
    _, x = nse_day(("cm", d.date()))
    if isinstance(x, str): raise SystemExit(f"download failed: cm {d.date()} {x}; run again later")
    if x is None or not len(x): return None
    x = x.assign(date=d); x.to_parquet(f); return x
h = pd.read_parquet("data/nse_full/cm_2026.parquet"); h["date"] = pd.to_datetime(h.date); extra = [x for x in (cm(d) for d in pd.bdate_range(h.date.max() + pd.Timedelta(days=1), today)) if x is not None]
h = pd.concat([h, *extra]); h["symbol"] = h.symbol.str.strip(); h["series"] = h.series.str.strip(); h = h.sort_values("date").drop_duplicates(["date", "symbol"]); cal = pd.DatetimeIndex(sorted(h.date.unique()))
ret = (h.close / h.prevclose).set_axis(pd.MultiIndex.from_frame(h[["date", "symbol"]])).unstack(); val = h.pivot(index="date", columns="symbol", values="value"); med = val.rolling(60, min_periods=20).median()
ser = h.set_index(["date", "symbol"]).series; isin = h.dropna(subset=["isin"]).set_index(["date", "symbol"])["isin"]
corp = set(); note = {}                                                     # (symbol, results date) -> first day the notice was seen
for d in cal[cal >= start - pd.Timedelta(days=75)]:
    b = get(f"https://nsearchives.nseindia.com/archives/equities/bhavcopy/pr/PR{d:%d%m%y}.zip", E / "pr" / f"{d:%Y%m%d}.zip")
    if b is None: print("no notice file for", d.date()); continue
    z = zipfile.ZipFile(io.BytesIO(b))
    for n in z.namelist():
        if n.lower().startswith("bc") and n.lower().endswith(".csv"):
            q = pd.read_csv(io.BytesIO(z.read(n)), encoding="latin1", on_bad_lines="skip", skipinitialspace=True); q.columns = [a.strip().upper() for a in q.columns]
            q = q[q.PURPOSE.astype(str).str.contains("SPL|BONUS|DEMERG|SUB-DIV|CONSOL|RIGHTS|SCHEME", case=False)]; e = q.EX_DT.astype(str).str.strip(); e = pd.to_datetime(e, format="%d/%m/%Y", errors="coerce").fillna(pd.to_datetime(e, format="%Y-%m-%d", errors="coerce")); corp |= set(zip(q.SYMBOL.astype(str).str.strip(), e))
        if n.lower().startswith("bm") and n.lower().endswith(".txt"):
            for l in z.read(n).decode("latin1").split("\n"):
                m = re.search(r"\s([A-Z0-9&\-]+)\s*:\s*(\d{2}-[A-Za-z]{3}-\d{4})\s*:\s*(.*)", l)
                if m and "result" in m[3][:120].lower(): note.setdefault((m[1], pd.to_datetime(m[2], format="%d-%b-%Y", errors="coerce")), d)
f = D / f"mis_{today:%Y%m%d}.csv"
if not f.exists(): t = S.get("https://zerodha.com/margin-calculator/Equity/", timeout=60).text; pd.Series(sorted({html.unescape(a).replace(":EQ", "").strip() for a in re.findall(r'data-scrip="([^"]+)"', t)}), name="s").to_csv(f, index=False)
mis = set(pd.read_csv(f).s.astype(str)); fo = pd.read_parquet("data/nse_full/fo_2026.parquet", columns=["symbol", "inst"]); fo = set(fo[fo.inst == "FUTSTK"].symbol.str.strip())
C = []
for (s, md), seen in note.items():
    if pd.isna(md) or s not in ret or s in fo or s not in mis: continue
    r = cal.searchsorted(md)
    if r + 1 >= len(cal) or r < 1 or cal[r] <= seen: continue
    a, b = cal[r], cal[r + 1]
    if (s, a) in corp or (s, b) in corp: continue            # split, bonus or demerger: the price drop is not a loss
    react = ret.at[a, s] * ret.at[b, s] - 1; adv = med.at[a, s]; vs = max(val.at[a, s], val.at[b, s]) / med.at[cal[r - 1], s]
    if react < -.02 and vs > 2 and adv > 2e7 and ser.get((b, s)) == "EQ": C.append((b, s, react, adv))
C = pd.DataFrame(C, columns=["signal", "symbol", "react", "adv"]).sort_values(["signal", "react"]).groupby("signal").head(5); C["rs"] = np.minimum(4.2e5, .01 * C.adv).round(-3)
if replay: P = C[C.signal >= start].copy(); P["made"] = "replay"
else:
    P = pd.read_csv(PICKS, parse_dates=["signal"]) if PICKS.exists() else pd.DataFrame(columns=[*C, "made"]); q = C[C.signal >= start].copy(); q["made"] = pd.Timestamp.now("UTC").strftime("%F %H:%M"); have = set(map(str, P.signal))
    q = q[~q.signal.astype(str).isin(have)]; P = pd.concat([P, q]) if len(P) else q; P.to_csv(PICKS, index=False)                                                                     # a day's list is written once
    last = P[P.signal == cal[-1]]; print(f"\nSHORTS FOR THE TRADING DAY AFTER {cal[-1].date()}:", "none" if not len(last) else "\n" + last[["symbol", "react", "rs"]].round(3).to_string(index=False))
rows = []
for x in P.itertuples():
    k = cal.searchsorted(x.signal) + 1
    if k >= len(cal): continue
    d = cal[k]; c = isin.get((d, x.symbol)); g = E / "min1" / f"{c}_{d.to_period('M')}.pkl"; y = pd.read_pickle(g) if g.exists() else None
    if c and (y is None or not (y.ts.dt.normalize() == d).any()):
        time.sleep(1); q = S.get(f"https://api.upstox.com/v3/historical-candle/NSE_EQ%7C{c}/minutes/1/{d.date()}/{d.date()}", timeout=60); a = q.json().get("data", {}).get("candles", []) if q.status_code == 200 else []
        y = pd.DataFrame([v[:6] for v in a], columns="ts o h l c v".split()); y["ts"] = pd.to_datetime(y.ts).dt.tz_localize(None)
    y = y[y.ts.dt.normalize() == d] if y is not None and len(y) else pd.DataFrame()
    if not len(y): rows.append((d.date(), x.symbol, x.rs, None, None, None, None, x.made)); continue
    t = y.ts.dt.hour * 60 + y.ts.dt.minute; tp = (y.h + y.l + y.c) / 3; vw = lambda a, b: (tp * y.v)[(t >= a) & (t < b)].sum() / max(1, y.v[(t >= a) & (t < b)].sum()); a, b = vw(556, 561), vw(910, 920)
    rs = min(x.rs, .05 * (tp * y.v)[(t >= 555) & (t < 560)].sum())      # same volume cap as book.py
    ok = pd.Timestamp(x.made) < d + pd.Timedelta(hours=3, minutes=45) if x.made != "replay" else False; rows.append((d.date(), x.symbol, round(rs), a, b, rs * (1 - b / a - .00035 - .0010) - 47 if a and b else None, rs * (1 - b / y.o.iloc[0] - .00135) - 47 if b else None, x.made + ("" if ok or replay else " LATE")))
R = pd.DataFrame(rows, columns=["day", "symbol", "rs", "short_at", "cover_at", "net_rs", "net_if_sold_at_open", "list_made"]); print("\n" + (R.round(2).to_string(index=False) if len(R) else "no completed paper trades yet"))
if len(R): z = R[~R.list_made.str.contains("LATE")]; print(f"\n{z.net_rs.notna().sum()} scored trades, net before tax Rs {z.net_rs.sum():,.0f} (Rs {z.net_if_sold_at_open.sum():,.0f} if sold in the opening auction); the backtest expects about Rs 800-900 a trade at 5 bps slippage. LATE = list made after the market opened, not counted.")
