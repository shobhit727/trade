"""Trade-list evaluation shared by event/fill ideas."""
import numpy as np, pandas as pd
from lib import *
days = pd.date_range(T0, TEND, freq="D", inclusive="left")

def evaluate(idea, trades_by_variant, default, note="", size_note=""):
    """trades: {v: DataFrame(day, pnl(fraction of capital), trade)} -> select on train, report on test."""
    rows, D = [], {}
    for v, (d, tr) in trades_by_variant.items():
        s = pd.Series(d, index=days); D[v] = s
        a = s[(s.index >= TRAIN[0]) & (s.index < TRAIN[1])]; b = s[s.index >= TEST[0]]
        rows.append((v, tstat(a.to_numpy()) if (a != 0).mean() > 0.03 else -9, a.sum(), tstat(b.to_numpy()), b.sum()))
    r = pd.DataFrame(rows, columns=["v", "t_tr", "r_tr", "t_te", "r_te"]); r.to_csv(HERE / "variants" / f"{idea}.csv", index=False, float_format="%.4g")
    q = r.loc[r.t_tr.idxmax()]
    s = D[q.v]; tr = trades_by_variant[q.v][1]
    def summ(win):
        d = s[(s.index >= win[0]) & (s.index < win[1])]; yrs = len(d) / 365.25
        t = tr[(tr.day >= win[0]) & (tr.day < win[1])]
        fy = lambda x: (x - pd.DateOffset(months=3)).year
        pre = d.sum() / yrs * CAP
        net = pre - sum(max(g.sum(), 0) for _, g in d.groupby(fy(d.index))) * TAX / yrs * CAP
        no = pre - t.pnl[t.pnl > 0].sum() * TAX / yrs * CAP
        eq = d.cumsum()
        cost = t.cost.sum() / yrs * CAP
        return dict(t=tstat(d.to_numpy()), pre=pre, net_tax=net, nooff=no, x2=pre - cost, dd=float((eq - eq.cummax()).min()),
                    worst=float(d.min()), bps=float(t.pnl.sum() / max(t.notional.sum(), 1e-9) * 1e4)), d
    a, da = summ(TRAIN); b, db = summ(TEST)
    lag = trades_by_variant[q.v][2] if len(trades_by_variant[q.v]) > 2 else None
    extra = dict(n=len(r), med_te=float(r.t_te.median()), dflt_te=float(r[r.v == default].t_te.iloc[0]), pos_te=float((r.r_te > 0).mean()),
                 wname=float(tr.pnl.min()))
    report(idea, q.v, extra, a, b, db, da, note=note)

