"""Realistic fills for the results-day short, on trades with cached 1-minute data. Entry = volume-weighted price of the entry window, exit = 15:10-15:19 VWAP."""
import re, sys, contextlib, io, numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from pathlib import Path
x = pd.read_pickle("data/events/e06_x.pkl"); D1 = Path("data/events/min1"); SM = pd.read_pickle("data/events/symmap.pkl")
cm = pd.concat([pd.read_parquet(f, columns=["date", "symbol", "isin"]) for f in sorted(Path("data/nse_full").glob("cm_202[2-6]*.parquet"))]).dropna(); cm["symbol"] = [SM.get(a, a) for a in cm.symbol.str.strip()]
isin = cm.drop_duplicates(["date", "symbol"]).set_index(["date", "symbol"])["isin"]; R = []; K = {}
LK = []
for d, s, adv, fo, react, pc in zip(x.d, x.s, x.adv, x.fo, x.react, x.pc):
    c = isin.get((d, s)); f = D1 / f"{c}_{d.to_period('M')}.pkl"
    if c is None or not f.exists(): continue
    y = K.setdefault(f, pd.read_pickle(f)); g = y[y.ts.dt.normalize() == d]
    if len(g) < 60: continue
    t = (g.ts.dt.hour * 60 + g.ts.dt.minute).to_numpy(); o, h, l, cc, v = (g[k].to_numpy(float) for k in "ohlcv"); tp = (h + l + cc) / 3
    def vw(a, b, p):
        m = (t >= a) & (t < b); return (p[m] * v[m]).sum() / v[m].sum() if v[m].sum() > 0 else np.nan
    ex, exh = vw(910, 920, tp), vw(910, 920, h); w_ = t >= 905
    if w_.any() and h[w_].max() == l[w_].min() and h[w_].max() >= h.max() * .9999 and h.max() / pc - 1 > .045: ex, exh = ex * 1.02, exh * 1.02; LK.append((s, d.date()))      # locked at the upper limit: exchange auction
    r = dict(d=d, s=s, adv=adv, fo=bool(fo), react=react, val5=(tp * v)[(t >= 555) & (t < 560)].sum(), spread1=np.median((h - l)[(t >= 560) & (t < 600)] / o[(t >= 560) & (t < 600)]) if ((t >= 560) & (t < 600)).any() else np.nan)
    r["open print"] = 1 - ex / o[0]; r["VWAP 09:16-09:20"] = 1 - ex / vw(556, 561, tp); r["  same, sell at lows / buy at highs"] = 1 - exh / vw(556, 561, l); r["VWAP 09:20-09:30"] = 1 - ex / vw(560, 570, tp); r["VWAP 09:30-10:00"] = 1 - ex / vw(570, 600, tp); r["VWAP 10:00-11:00"] = 1 - ex / vw(600, 660, tp); R.append(r)
M = pd.DataFrame(R); print("trades with 1-minute data", len(M), "of", len(x)); cols = [c for c in M if "VWAP" in c or "print" in c or "lows" in c]
def tc(v, d): v = v.dropna(); d = d[v.index]; u = v - v.mean(); return v.mean() * len(v) / np.sqrt((u.groupby(d).sum() ** 2).sum())
mis = set(pd.read_csv("data/events/mis.csv").s) if Path("data/events/mis.csv").exists() else None
G = [("all", M), ("Rs 2-10cr/day", M[M.adv < 1e8]), ("Rs 10-20cr/day", M[M.adv.between(1e8, 2e8)]), ("over Rs 20cr/day", M[M.adv > 2e8]), ("F&O", M[M.fo]), ("not F&O", M[~M.fo]), ("2022-24", M[M.d < "2025"]), ("2025-26", M[M.d >= "2025"])]
if mis: G += [("on broker intraday list today", M[M.s.isin(mis)]), ("not on list", M[~M.s.isin(mis)])]
print("gross bps (t). Statutory cost about 3.5 bps + brokerage round trip; slippage beyond VWAP not included")
for n, q in G: print(f"{n:30s} n{len(q):4d}", " | ".join(f"{c.strip()[:24]} {q[c].mean()*1e4:5.0f} ({tc(q[c], q.d):4.1f})" for c in cols))
print("typical 1-minute high-low range, bps:", {n: round(q.spread1.median() * 1e4, 1) for n, q in G[1:4]}, "| traded 09:15-09:20, Rs lakh median:", {n: round(q.val5.median() / 1e5) for n, q in G[1:4]})
