"""How fast does the high opening price decay? Pooled PRIMARY picks, 1-minute data 2022-26. Run AFTER the frozen test: description, not a new pass. Size capped at 5% of the entry window's own traded value."""
import sys; sys.path[:0] = [".", "research/money_v3/v14_kelly_book"]
import numpy as np, pandas as pd, test as T
from pathlib import Path
x = T.book5(T.X, "source", 5, 1.); R = []
for d, s, src, z in zip(x.d, x.s, x.src, x.z):
    r = T.fill(d, s)
    if r is None: continue
    y = pd.read_pickle(f"data/events/min1/{T.isin.get((d, s))}_{d.to_period('M')}.pkl"); g = y[y.ts.dt.normalize() == d]; t = (g.ts.dt.hour * 60 + g.ts.dt.minute).to_numpy(); o, h, l, c, v = (g[k].to_numpy(float) for k in "ohlcv"); tp = (h + l + c) / 3; ex = o[0] * (1 - r[1]); q = dict(d=d, src=src, z=z, first=t[0])
    for n, a, b, col in (("auction print", 555, 556, o), ("09:15 minute avg", 555, 556, tp), ("09:15 minute low", 555, 556, l), ("09:16", 556, 557, tp), ("09:17", 557, 558, tp), ("09:18-09:20", 558, 561, tp), ("09:20-09:30", 560, 570, tp)):
        k = (t >= a) & (t < b); val = (tp * v)[k].sum(); q[n] = 1 - ex / np.average(col[k], weights=v[k]) if val else np.nan; q[n + "|v"] = val
    R.append(q)
M = pd.DataFrame(R); print("trades", len(M), "| first bar at 09:15:", round((M["first"] == 555).mean(), 3)); print("entry: gross bps all | results | gap | ban || median Rs L traded in window || L/yr pre-tax at 5 / 10 bps, t at 10 | 2025-26 L/yr at 10")
for n in [k[:-2] for k in M if k.endswith("|v")]:
    a = M.dropna(subset=[n]); f = []
    for sl in (5, 10): p = (np.minimum(a.z, .05 * a[n + "|v"]) * (a[n] - .00035 - 2 * sl / 1e4) - 47).groupby(a.d).sum().reindex(T.cal).fillna(0); f.append(p)
    L = lambda p: p.sum() / len(p) * 248 / 1e5; m = a.groupby("src")[n].mean() * 1e4; print(f"{n:18s} {a[n].mean()*1e4:4.0f} | {m['results']:4.0f} | {m['gap']:4.0f} | {m['ban']:4.0f} || {a[n+'|v'].median()/1e5:6.1f} || {L(f[0]):5.2f} / {L(f[1]):5.2f} t{f[1].mean()/f[1].std()*len(f[1])**.5:4.1f} | {L(f[1]['2025':]):5.2f}")
