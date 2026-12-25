"""E04 on real 1-minute prices 2022+: short at 09:16 on a stock's first F&O-ban day, cover 15:15. Sizing, slippage, drawdown, tax."""
import numpy as np, pandas as pd, sys, warnings; warnings.filterwarnings("ignore")
from lib import *
from research.money_v2.costs import fo_tax
r = pd.read_pickle(EV / "e04_min.pkl"); e = r[r.ctl == 0].copy(); e["d"] = e.d.astype(int); e["s"] = e.s.astype(int)
a = ADV[e.d - 1, e.s]; lo = int(dates.searchsorted("2022-01-01")); yrs = (T - lo) / 248
def run(col="0916-1515", slip=5, lev=1.0, per=0.25, flt=None):
    x = e if flt is None else e[flt(e)]
    n = x.groupby("d").d.transform("size").to_numpy()
    size = np.minimum(C * lev * np.minimum(per, 1 / n), .01 * np.nan_to_num(ADV[x.d - 1, x.s]))
    pnl = size * (x[col].to_numpy() - .0006 - 2 * slip / 1e4)        # 6 bps = brokerage, STT, txn, stamp, GST
    d = pd.Series(pnl).groupby(x.d.to_numpy()).sum().reindex(range(lo, T)).fillna(0); d.index = dates[lo:]
    y = d.groupby(d.index.year).sum(); at = (y.sum() - sum(fo_tax(y))) / yrs; eq = d.cumsum()
    return dict(pre=round(d.sum() / yrs / 1e5, 2), after_tax=round(at / 1e5, 2), t=round(d.mean() / d.std() * len(d) ** .5, 2),
                maxDD=round((eq - eq.cummax()).min() / 1e5, 2), worst_day=round(d.min() / 1e5, 2), trades_yr=round(len(x) / yrs), years={k: round(v / 1e5, 1) for k, v in y.items()}), d
print("events per day:", e.d.value_counts().value_counts().sort_index().to_dict())
for per in (.2, .5, 1.0):
    for lev in (1, 3, 5):
        o, _ = run(lev=lev, per=per); print(f"lev{lev} maxname{per}", {k: v for k, v in o.items() if k != "years"})
for sl in (0, 10, 20, 30): o, _ = run(slip=sl, per=.5); print("slip", sl, o["pre"], o["after_tax"], o["t"])
for col in ("0915-1515", "0916-1100", "0916-1300", "0920-1515", "0930-1515"): o, _ = run(col, per=.5); print(col, o["pre"], o["after_tax"], o["t"], o["maxDD"])
o, d = run(per=.5); print("base per0.5 lev1 years", o["years"])
pd.DataFrame({"date": d.index, "pnl_rs": d.round().to_numpy()}).to_csv(HERE / "daily_E04_1min.csv", index=False)
print("--- gap filter: chosen on daily bars 2011-2021, checked on 1-minute 2022+")
from b_flow import day_i, J
ban = np.zeros((T, N), bool)
for f in (EV / "ban").glob("*.csv"):
    i = day_i.get(f.stem)
    for l in (f.read_text(errors="ignore").split("\n")[1:] if i is not None else []):
        p = l.strip().split(",")
        if len(p) > 1 and J(p[1].strip()) is not None: ban[i, J(p[1].strip())] = True
new = np.zeros_like(ban); new[1:] = ban[1:] & ~ban[:-1]; dd, ss = np.nonzero(new); k = dd < lo; dd, ss = dd[k], ss[k]
g = GAP[dd, ss]; y = -(CL[dd, ss] / O[dd, ss] - 1)
for nm, m_ in (("all", g > -9), ("gap>0", g > 0), ("gap<=0", g <= 0), ("gap>1%", g > .01), ("prev day up>5%", R1[dd - 1, ss] > .05)):
    v = y[m_ & ~np.isnan(y)]; o, _ = run(per=.5, flt={"all": None, "gap>0": lambda x: GAP[x.d, x.s] > 0, "gap<=0": lambda x: GAP[x.d, x.s] <= 0, "gap>1%": lambda x: GAP[x.d, x.s] > .01, "prev day up>5%": lambda x: R1[x.d - 1, x.s] > .05}[nm])
    print(f"{nm:16s} train bps {v.mean()*1e4:.1f} t {v.mean()/v.std()*len(v)**.5:.1f} n {len(v)} | test 1-min lev1 {o['after_tax']}L t {o['t']}")
