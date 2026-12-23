"""Whole-lot plans on Rs 21L: one lot per tranche per index. Historic P&L is scaled to today's contract value (NIFTY 65 x 25,560; SENSEX lot x level).
Overnight gap loss is computed from the strikes actually held each night, index -10% / +7%, both indices together, intrinsic only, credit ignored."""
import sys, numpy as np, pandas as pd
from research.money_v2.v6_strangle.sim import nifty, sensex, M
from research.money_v2.costs import CAPITAL
from research.money_v2.v6_strangle.robust import R
from research.money_v2.costs import fo_tax
T = pd.read_pickle("data/nse_full/v6_paths.pkl"); SX = int(sys.argv[1]) if len(sys.argv) > 1 else 20
VAL = {"NIFTY": 65 * 25560, "SENSEX": SX * float(pd.read_parquet("data/nse_full/bse_opt.parquet").under.iloc[-1])}
PLANS = {"Small (E-2)": (2,), "Medium (E-3,E-2)": (3, 2), "Large (E-3,E-2,E-1)": (3, 2, 1)}
print("contract values", {k: round(v) for k, v in VAL.items()})
def pnl(offs):
    r, expo = {}, {}
    for s, tr in T.items():
        for e, off, res, _ in tr:
            if off not in offs or not res["naked"]: continue
            for i, (d, v) in enumerate(res["naked"]):
                r[d] = r.get(d, 0) + v * VAL[s]
                if d < e: expo[d] = expo.get(d, 0) + VAL[s]
    return pd.Series(r).sort_index(), pd.Series(expo).sort_index()
W = (.25, .25, .5)
for nm, offs in PLANS.items():
    p, x = pnl(offs); cur = x["2025-10-01":]
    print(f"\n{nm}: overnight notional now: median {cur.median()/CAPITAL:.1f}x max {cur.max()/CAPITAL:.1f}x; margin at 13% max {cur.max()*.13/CAPITAL:.0%}; -10% gap about {-(.10-.015)*cur.max()/CAPITAL:.0%}, +7% gap {-(.07-.015)*cur.max()/CAPITAL:.0%} (options only)")
    for a, b in (("2019-02-15", "2023-12-31"), ("2024-01-01", "2026-11-30"), ("2025-10-01", "2026-11-30")):
        q = p[a:b]; y = (pd.Timestamp(b) - pd.Timestamp(a)).days / 365.25; g = R.loc[a:b]; o = q.reindex(g.index).fillna(0) / CAPITAL
        base = (((1 + g[["niftybees", "goldbees", "liq"]]).cumprod() * W).sum(axis=1) - 1).diff().fillna(0); tot = (base + o).cumsum(); dd = (tot - tot.cummax().clip(lower=0)).min()
        yr = q.groupby(q.index.year).sum(); print(f"  {a[:7]}..{b[:7]} options Rs/yr {q.sum()/y:,.0f}; after 31.2% {(q.sum()-sum(fo_tax(yr)))/y:,.0f}; worst day {q.min():,.0f}; worst month {q.resample('ME').sum().min():,.0f}; losing months {(q.resample('ME').sum()<0).mean():.0%}; total DD with base {dd:.1%}")
