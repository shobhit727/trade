"""Pooled v14 shorts, taken only if the stock opens at or above yesterday's close (known at 09:08, before any 09:16 order). Found on 2022-26 1-minute data, so checked for direction on 2010-21 daily bars, which had no part in finding it."""
import sys; sys.path[:0] = [".", "research/money_v3/v14_kelly_book", "research/money_v3/v11_results_short"]
import contextlib, io, numpy as np, pandas as pd, test as T, design as D
from research.money_v2.costs import fo_tax
P = pd.read_pickle("data/nse_full/panel.pkl"); O, pcal = P["open"], P["close"].index
def og(x): return x.op / x.pc - 1
X = D.load(); x = D.book5(X[X.d < "2022"], "source", 5, 1.); x["og"] = og(x); print("2010-21 daily bars, short 25 bps below the print, gross bps (t) by opening gap"); x["b"] = pd.cut(x.og, [-1, -.01, 0, .01, .03, 1]); print(x.groupby(["src", "b"], observed=True).g.agg(lambda a: f"{a.mean()*1e4:.0f} ({a.mean()/a.std()*len(a)**.5:.1f})").unstack(0).to_string())
cal = pcal[(pcal >= "2010") & (pcal < "2022")]
for n, m in (("all", x.og > -9), ("open >= prev close", x.og >= 0), ("open < prev close", x.og < 0)): s = D.stats(D.pnl(x[m]), cal); print(f"  {n:20s} L/yr {s[0]:5.2f} t {s[1]:4.1f} Sharpe {s[2]:.2f} DD {s[3]:.0f}%")
print("\n1-minute 2022-26, pre-tax L/yr, t: all | 2022-24 | 2025 | 2026"); base = T.X.assign(og=og(T.X)); R = {}
def bk(m, slip, K=5, first=False):                                       # rank first (evening list of 5), or refill from the evening list after the open is known
    y = base[m(base)] if first else base; p, q, cov = T.book(y, K, 1., "source", slip)
    if first: return p, q, cov
    q = q[m(q)]; return q.groupby("d").p.sum().reindex(T.cal).fillna(0), q, cov
up = lambda q: q.og >= 0; dn = lambda q: q.og < 0
for sl in (5, 10, 15): R[sl] = T.show(f"filter, evening list of 5, {sl} bps", bk(up, sl)); 
for sl in (5, 10, 15): R[f"refill {sl}"] = T.show(f"filter, refilled up to 5, {sl} bps", bk(up, sl, first=True))
T.show("the dropped trades (open below), 5 bps", bk(dn, 5)); T.show("filter without gap trades, 10 bps", bk(lambda q: (q.og >= 0) & (q.src != "gap"), 10, first=True)); T.show("filter +0.5%, refilled, 10 bps", bk(lambda q: q.og >= .005, 10, first=True))
with contextlib.redirect_stdout(io.StringIO()): import combine as A
print("\nACCOUNT after tax: 22-26 | 25-26 | 2026 | max DD % | Sharpe over 6%")
for k, q in R.items(): print(f"{k}", [float(a) for a in A.line((.3, .3, .4), 1, q.reindex(A.E.index).fillna(0))])
pd.DataFrame(R).to_csv("research/money_v3/v15_auction/filter_daily.csv")
