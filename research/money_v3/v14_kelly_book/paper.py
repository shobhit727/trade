"""Paper record for the frozen pooled same-day short book (REPORT.md). No orders, no account, public data only.
    PYTHONPATH=. python3 research/money_v3/v14_kelly_book/paper.py [START=2026-12-24] [replay]
Run every evening after about 19:30 IST, once the next day's F&O-ban list is out. Lists tomorrow's shorts (saved once, with a timestamp) and scores past ones on 1-minute prices at three entry times.
Order: first F&O-ban day, then results fall (not F&O), then faded gap-up; each source offers 5, the day takes 5. Rs 4.2L each, at most 1% of daily value and 5% of the first five minutes. Cover 15:10-15:19."""
import datetime as dt, hashlib, html, io, re, sys, time, zipfile
from pathlib import Path
import numpy as np, pandas as pd, requests
sys.path.insert(0, "research/money_v2"); from fetch import day as nse_day
E = Path("data/events"); D = Path("data/paper"); PICKS = Path("research/money_v3/v14_kelly_book/paper_picks.csv"); S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0"
# START is the signal day; its trades are on the next trading day
start = pd.Timestamp(sys.argv[1] if len(sys.argv) > 1 else "2026-12-24"); replay = "replay" in sys.argv; today = pd.Timestamp(dt.date.today()); D.mkdir(parents=True, exist_ok=True)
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
A = pd.DataFrame(C, columns=["signal", "symbol", "st", "adv"]); A["st"] *= -1; A["src"] = "results"; A = [A]
W = {k: h.pivot(index="date", columns="symbol", values=k) for k in ("open", "high", "low", "close", "prevclose")}; lr = ret - 1; sd = lr.rolling(60, min_periods=30).std().shift(1)
g = (W["open"] / W["prevclose"] - 1 > .03) & (W["close"] < W["open"]) & ((W["close"] - W["low"]) / (W["high"] - W["low"]).clip(lower=1e-6) < .2) & (med > 2e7) & (W["close"] > 20); g = g[g.index >= start - pd.Timedelta(days=5)]
A.append(pd.DataFrame([(d, k, abs(lr.at[d, k] / sd.at[d, k]), med.at[d, k], "gap") for d, k in g.stack()[lambda q: q].index if k in mis and ser.get((d, k)) == "EQ" and (k, d) not in corp and sd.at[d, k] > 0], columns=["signal", "symbol", "st", "adv", "src"]))
def ban(d):
    if d.date() > today.date() + dt.timedelta(days=5): return None
    b = get(f"https://nsearchives.nseindia.com/archives/fo/sec_ban/fo_secban_{d:%d%m%Y}.csv", E / "ban" / f"{d:%Y%m%d}.csv")
    if b is None: return None
    t = b.decode(errors="ignore"); m = re.search(r"(\d{1,2}-[A-Za-z]{3}-\d{4})", t[:200]); return None if m and pd.Timestamp(m[1]) != d else {p[1].strip() for p in (x.split(",") for x in t.split("\n")[1:]) if len(p) > 1 and p[1].strip()}
B = []; wait = False
for d in cal[cal >= start - pd.Timedelta(days=5)]:
    k = cal.searchsorted(d) + 1; nx = [cal[k]] if k < len(cal) else list(pd.bdate_range(d + pd.Timedelta(days=1), periods=3)); u = ban(d); w = next((q for q in map(ban, nx) if q is not None), None)
    if u is None or w is None: print("no F&O-ban list for the day after", d.date()); wait |= d == cal[-1]; continue
    B += [(d, k, 0., med.at[d, k], "ban") for k in w - u if k in med and k in mis and med.at[d, k] > 2e7]
A.append(pd.DataFrame(B, columns=["signal", "symbol", "st", "adv", "src"])); fund = set(h[h["isin"].astype(str).str.startswith("INF")].symbol); C = pd.concat([q for q in A if len(q)] or A[:1]); C = C[~C.symbol.isin(fund)]; C["p"] = C.src.map({"ban": 0, "results": 1, "gap": 2})
C["h"] = [hashlib.blake2b(f"{a}|{b}".encode(), digest_size=6).hexdigest() for a, b in zip(C.signal, C.symbol)]; C = C.sort_values(["signal", "p", "st", "h"], ascending=[True, True, False, True]).groupby(["signal", "src"], sort=False).head(5).drop_duplicates(["signal", "symbol"]).groupby("signal").head(5)
C["rs"] = np.minimum(4.2e5, .01 * C.adv).round(-3); C = C[["signal", "symbol", "src", "st", "adv", "rs"]]
if replay: P = C[C.signal >= start].copy(); P["made"] = "replay"
else:
    P = pd.read_csv(PICKS, parse_dates=["signal"]) if PICKS.exists() else pd.DataFrame(columns=[*C, "made"]); q = C[(C.signal >= start) & ~((C.signal == cal[-1]) & wait)].copy(); q["made"] = pd.Timestamp.now("UTC").strftime("%F %H:%M"); have = set(map(str, P.signal))
    q = q[~q.signal.astype(str).isin(have)]; P = pd.concat([P, q]) if len(P) else q; P.to_csv(PICKS, index=False)                                                                     # a day's list is written once
    if wait: print("TODAY'S LIST IS NOT SAVED YET: run again once the ban list is out")
    last = P[P.signal == cal[-1]]; print(f"\nSHORTS FOR THE TRADING DAY AFTER {cal[-1].date()}:", "none" if not len(last) else "\n" + last[["symbol", "src", "st", "rs"]].round(3).to_string(index=False))
rows = []
for x in P.itertuples():
    k = cal.searchsorted(x.signal) + 1
    if k >= len(cal): continue
    d = cal[k]; c = isin.get((d, x.symbol)); g = E / "min1" / f"{c}_{d.to_period('M')}.pkl"; y = pd.read_pickle(g) if g.exists() else None
    if c and (y is None or not (y.ts.dt.normalize() == d).any()):
        time.sleep(1); q = S.get(f"https://api.upstox.com/v3/historical-candle/NSE_EQ%7C{c}/minutes/1/{d.date()}/{d.date()}", timeout=60); a = q.json().get("data", {}).get("candles", []) if q.status_code == 200 else []
        y = pd.DataFrame([v[:6] for v in a], columns="ts o h l c v".split()); y["ts"] = pd.to_datetime(y.ts).dt.tz_localize(None)
    y = y[y.ts.dt.normalize() == d] if y is not None and len(y) else pd.DataFrame()
    n = dict(day=d.date(), symbol=x.symbol, src=x.src, rs=x.rs); late = "" if replay or pd.Timestamp(x.made) < d + pd.Timedelta(hours=3, minutes=30) else " LATE"; n["list_made"] = x.made + late
    if len(y):
        t = y.ts.dt.hour * 60 + y.ts.dt.minute; tp = (y.h + y.l + y.c) / 3; vw = lambda a, b: (tp * y.v)[(t >= a) & (t < b)].sum() / max(1, y.v[(t >= a) & (t < b)].sum()); b = vw(910, 920); n["rs"] = round(min(x.rs, .05 * (tp * y.v)[(t >= 555) & (t < 560)].sum()))
        n["open_gap_pct"] = round((y.o.iloc[0] / W["close"].at[x.signal, x.symbol] - 1) * 100, 2)      # v15 filter: only >= 0 has a long record
        up = y[t >= 905]; b *= 1.02 if len(up) and up.h.max() == up.l.min() and up.h.max() >= y.h.max() * .9999 and up.h.max() / y.o.iloc[0] - 1 > .03 else 1      # locked at the upper limit
        for k, e in (("net_auction", y.o.iloc[0]), ("net_0915", vw(555, 556)), ("net_0916_20", vw(556, 561))): n[k] = round(n["rs"] * (1 - b / e - .00135) - 47) if b and e else None
    rows.append(n)
R = pd.DataFrame(rows); N = ["net_auction", "net_0915", "net_0916_20"]; print("\n" + (R.to_string(index=False) if len(R) else "no completed paper trades yet"))
if len(R) and N[0] in R: z = R[~R.list_made.str.contains("LATE")].dropna(subset=N); print("\nnet Rs before tax, 5 bps a side:\n", z.groupby("src")[N].agg("sum").assign(trades=z.groupby("src").size()).to_string(), f"\nTOTAL {len(z)} trades", z[N].sum().astype(int).to_dict(), "| LATE rows not counted")
