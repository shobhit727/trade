"""Best mix in whole lots on Rs 21L. PYTHONPATH=. python3 research/money_v3/combine/wholelots.py
Index: o2 plan (1 NIFTY lot E-3 + 1 SENSEX lot E-2, never both overnight). Stocks: k most liquid names, one lot each at the median 2025-26 lot value (Rs 6.4L).
Hindsight: both rules were known before this mix was built, so nothing here is a clean out-of-sample test."""
import contextlib, io, numpy as np, pandas as pd
with contextlib.redirect_stdout(io.StringIO()):
    from research.money_v3.o3_stock_options.run import *
    from research.money_v2.v6_strangle.robust import R as ETF
from research.money_v2.costs import CAPITAL, fo_tax
LOT = 6.4e5; IDXGAP, IDXMGN = .107, .13; SGAP = .177 * 21 / 57                       # worst stock-book gap loss per Rs of notional (o3 report)
i = BYK[5]; r = pair(i, 3, 1); ok = np.isfinite(r); j, r = i[ok], r[ok]; o = np.lexsort((-VOL[j], MI[j])); j, r = j[o], r[o]; m = MI[j]; rank = np.arange(len(m)) - np.searchsorted(m, m)
cal = load()["close"].index; ex = cal[cal.get_indexer(T.date.iloc[j]) + 4]
ix = pd.read_csv("research/money_v3/o2_strangle_opt/daily.csv", index_col=0, parse_dates=True).iloc[:, 0]
g = ETF.loc["2021":"2026-11-30", ["niftybees", "goldbees", "liq"]].fillna(0); W = np.array([.15, .15, .70]); base = (g @ W) * CAPITAL
rows = []
for lab, a, b in (("2021-26", "2021", "2026-11-30"), ("2024-26", "2024", "2026-11-30")):
    for idx in (0, 1):
        for k in range(0, 8):
            st = pd.Series(r[rank < k] * LOT, index=ex[rank < k]).groupby(level=0).sum(); f = (st.reindex(g.index).fillna(0) + idx * ix.reindex(g.index).fillna(0)).loc[a:b]; e = base.loc[a:b]
            y = len(f) / 248; yr = f.groupby(f.index.year).sum(); ey = e.groupby(e.index.year).sum().clip(lower=0); t = f + e; eq = t.cumsum(); gap = idx * IDXGAP + k * LOT * SGAP / CAPITAL; mg = idx * IDXMGN + k * LOT * .22 / CAPITAL
            etf = .15 * .10 + .15 * .03
            rows.append(dict(window=lab, index=idx, names=k, FO_L=f.sum() / y / 1e5, total_L=t.sum() / y / 1e5, net312_L=(t.sum() - sum(fo_tax(yr)) - .15 * ey.sum()) / y / 1e5, net_noinc_L=(t.sum() - sum(fo_tax(yr, 0)) - .13 * ey.sum()) / y / 1e5,
                             DD=(eq - eq.cummax().clip(lower=0)).min() / CAPITAL * 100, worst_m=t.resample("ME").sum().min() / CAPITAL * 100, gap_opt=gap * 100, gap_all=(gap + etf) * 100, margin=mg * 100, ok=gap <= .15 and mg <= .6))
print(pd.DataFrame(rows).round(2).to_string(index=False))
st = {k: pd.Series(r[rank < k] * LOT, index=ex[rank < k])[:"2020"].sum() / 5e5 for k in (2, 4, 7)}; print("stock legs alone 2016-20, Rs L/yr by names:", {k: round(v, 2) for k, v in st.items()})
