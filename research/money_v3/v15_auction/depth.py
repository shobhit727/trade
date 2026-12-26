"""Auction depth without auction data: exchange daily quantity minus the sum of 1-minute quantities. Then: does a limit order in the auction pick the better trades? Pooled v14 picks, 2022-26."""
import sys; sys.path[:0] = [".", "research/money_v3/v14_kelly_book"]
import numpy as np, pandas as pd, test as T
from pathlib import Path
cm = pd.concat([pd.read_parquet(f, columns=["date", "symbol", "series", "qty", "open", "prevclose", "value"]) for f in sorted(Path("data/nse_full").glob("cm_202[2-6]*.parquet"))]); cm["symbol"] = [T.SM.get(a, a) for a in cm.symbol.str.strip()]; cm["date"] = pd.to_datetime(cm.date); cm = cm[cm.series.str.strip() == "EQ"].drop_duplicates(["date", "symbol"]).set_index(["date", "symbol"])
x = T.book5(T.X, "source", 5, 1.); R = []
for d, s, src, z in zip(x.d, x.s, x.src, x.z):
    r = T.fill(d, s)
    if r is None or (d, s) not in cm.index: continue
    y = pd.read_pickle(f"data/events/min1/{T.isin.get((d, s))}_{d.to_period('M')}.pkl"); g = y[y.ts.dt.normalize() == d]; q = cm.loc[(d, s)]; adj = g.o.iloc[0] / q.open; R.append((d, s, src, z, q.open / q.prevclose - 1, r[1], adj, q.qty / (g.v.sum() * adj), (q.qty - g.v.sum() * adj) * q.open, g.v.iloc[0] * adj * q.open, g.v.iloc[0] / g.v.sum(), q.value))
M = pd.DataFrame(R, columns="d s src z gap g adj ratio resid first fshare val".split()); print("trades", len(M), "| minute open = exchange open within 0.1%:", round(((M.adj - 1).abs() < .001).mean(), 3)); m = M[(M.adj - 1).abs() < .02]
print("daily qty / sum of minutes, 5/25/50/75/95 pct", m.ratio.quantile([.05, .25, .5, .75, .95]).round(4).tolist()); print("residual Rs L", (m.resid.quantile([.05, .25, .5, .75, .95]) / 1e5).round(2).tolist(), "| first minute Rs L", (m["first"].quantile([.05, .25, .5, .75, .95]) / 1e5).round(1).tolist(), "| first minute share", round(m.fshare.median(), 3))
M["b"] = pd.cut(M.gap, [-1, -.03, -.01, 0, .01, .03, 1]); print("\nshort at the auction price -> 15:10, gross bps by opening gap"); print(M.groupby(["src", "b"], observed=True).agg(n=("g", "size"), bps=("g", lambda a: a.mean() * 1e4), t=("g", lambda a: a.mean() / a.std() * len(a) ** .5)).round(1).unstack(0).to_string())
