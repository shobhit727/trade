"""Sizing, slippage and base-portfolio combination for the frozen strangle rule. Needs v6_paths.pkl from sim.py."""
import numpy as np, pandas as pd
from research.money_v2.v6_strangle.sim import daily, trade_stats, OFFS
from research.money_v2.costs import CAPITAL, fo_tax
T = pd.read_pickle("data/nse_full/v6_paths.pkl"); A, B = "2019-02-15", "2026-11-30"
for s, tr in T.items():
    c = np.mean([x[3] for x in tr if x[2]["naked"]]); lvl = {"NIFTY": 20000, "SENSEX": 78000}[s]
    b = trade_stats(tr, "naked")["bps"]; print(s, "net bps", b, "cost bps ~", round(c / lvl * 1e4, 2), "| at 2x/4x costs", round(b - c / lvl * 1e4, 2), round(b - 3 * c / lvl * 1e4, 2))
n, x = daily(T["NIFTY"], "naked"), daily(T["SENSEX"], "naked")
p = {}
for k in ("niftybees", "goldbees"):
    d = pd.read_csv(f"data/nse_proxies/{k}_1d.csv"); d.index = pd.to_datetime(d.ts, unit="ms").dt.normalize(); q = d.close[~d.index.duplicated()]
    for t in pd.to_datetime(["2019-12-19", "2019-12-20"]): q[t] *= 10 ** round(np.log10(q[q.index < t].iloc[-1] / q[t]))
    p[k] = q.pct_change()
R = pd.DataFrame(p).loc[A:B].fillna(0); R["liq"] = 0.06 / 244
BASE = {"liquid only": (0, 0, 1), "25N/25G/50L": (.25, .25, .5), "50N/50G": (.5, .5, 0)}
def run(w, lev, a, b=B, both=True):
    """fixed-rupee option book re-set yearly to current equity; base rebalanced yearly; taxes paid at year end (two cases)."""
    o = n * lev if not both else pd.concat([n[:"2023-12-31"], n["2024":].add(x["2024":], fill_value=0) / 2]) * lev
    eq = {"pre": 1., "nojob": 1., "slab30": 1.}; path = []; cf = dict(nojob=0., slab30=0.)
    for y, g in R.loc[a:b].groupby(R.loc[a:b].index.year):
        opt = o.reindex(g.index).fillna(0); bs = ((1 + g[["niftybees", "goldbees", "liq"]]).cumprod() * w).sum(axis=1) - 1; pnl = opt.cumsum() + bs
        path += list(zip(g.index, eq["pre"] * (1 + pnl))); cg = max(sum(w[i] * ((1 + g.iloc[:, i]).prod() - 1) for i in (0, 1)), 0) * .13; liq = w[2] * ((1 + g.liq).prod() - 1)
        eq["pre"] *= 1 + pnl.iloc[-1]
        for k in cf:
            inc = (opt.sum() + cf[k]) * eq[k] * CAPITAL; cf[k] = min(inc, 0) / CAPITAL / eq[k]; inc = max(inc, 0) + liq * eq[k] * CAPITAL
            tax = fo_tax([inc], None if k == "slab30" else 0)[0] / CAPITAL / eq[k]; g1 = 1 + pnl.iloc[-1] - tax - cg; cf[k] /= g1; eq[k] *= g1
    e = pd.Series(dict(path)); yrs = (e.index[-1] - e.index[0]).days / 365.25; c = {k: round((v ** (1 / yrs) - 1) * 100, 1) for k, v in eq.items()}
    return c | dict(DD=round((e / e.cummax().clip(lower=1) - 1).min() * 100, 1), gap10=round(-((.10 - .018) * lev + .10 * w[0]) * 100))
if __name__ == "__main__":
  for a in (A, "2022-01-01", "2024-01-01"):
      print(a)
      for nm, w in BASE.items():
          for lev in (0, 1.5, 3, 4.5): print(f"  {nm:12s} options {lev}x", run(w, lev, a))
