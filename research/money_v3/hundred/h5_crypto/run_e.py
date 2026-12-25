"""Everything with everything: (1) all subsets of the frozen idea streams (train-chosen), equal and inverse-vol weights."""
import numpy as np, pandas as pd
from lib import *
from combo import subsets
res = pd.read_csv(HERE / "results.csv")
S = {}
for i in res.id:
    f = HERE / "daily" / f"daily_{i}.csv"
    if f.exists() and i.startswith("C") and not i.startswith("COMBO"):
        d = pd.read_csv(f, index_col=0, parse_dates=True).pnl_rs / CAP
        S[i] = d
D = pd.DataFrame(S).fillna(0)
D = D.loc[:, D[(D.index >= TRAIN[0]) & (D.index < TRAIN[1])].std() > 0]
D = D.loc[:, ~D.T.duplicated()]
tr = D[(D.index >= TRAIN[0]) & (D.index < TRAIN[1])]
rows = []
def ev(name, x, names, n):
    a = x[(x.index >= TRAIN[0]) & (x.index < TRAIN[1])]; b = x[x.index >= TEST[0]]
    yrs = len(b) / 365.25; pre = b.sum() / yrs * CAP
    fy = (b.index - pd.DateOffset(months=3)).year
    nt = pre - sum(max(g.sum(), 0) for _, g in b.groupby(fy)) * TAX / yrs * CAP
    no = pre - b[b > 0].sum() * TAX / yrs * CAP     # per-day proxy: at least this harsh on winning legs
    eq = b.cumsum()
    print(f"{name}: k={len(names)} {'+'.join(names)} t={tstat(a.to_numpy()):.2f}/{tstat(b.to_numpy()):.2f} pre={pre/1e5:.2f}L tax={nt/1e5:.2f}L nooff_daily={no/1e5:.2f}L dd={(eq-eq.cummax()).min():.2f} subsets={n}")
    rows.append(dict(id=name, pick="+".join(names), n_variants=n, t_train=round(tstat(a.to_numpy()), 2), t_test=round(tstat(b.to_numpy()), 2),
                     Rs_per_yr_on_21L_pre_tax=round(pre), Rs_after_tax=round(nt), maxDD=round(float((eq - eq.cummax()).min()), 3),
                     verdict="shelf" if tstat(b.to_numpy()) > 1.3 and nt > 0 else "fail", note="combination of frozen picks; weights chosen on train"))
    x.mul(CAP).rename("pnl_rs").to_csv(HERE / "daily" / f"daily_{name}.csv", float_format="%.0f")
for name, Z in (("COMBO_eq", D), ("COMBO_ivol", D * (0.005 / tr.std()).clip(upper=3))):
    names, n = subsets(Z[Z.columns[:18]] if Z.shape[1] <= 18 else Z)
    x = Z[names].mean(axis=1)
    ev(name, x, names, n)
    ev(name + "_all", Z.mean(axis=1), list(Z.columns), 1)
print("streams", list(D.columns))
pd.concat([res[~res.id.isin([r["id"] for r in rows])], pd.DataFrame(rows)]).to_csv(HERE / "results.csv", index=False)
