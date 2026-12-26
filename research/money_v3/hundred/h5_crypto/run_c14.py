"""C14 hour-of-day / weekday / weekend seasonality. Market orders at hourly opens; no limit fills."""
import warnings; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from lib import *
p = Panel(1, top=100)
n = len(p.t); how = np.asarray(p.t.hour); dow = np.asarray(p.t.dayofweek)
uni = {"BTC": np.zeros(p.R.shape, bool), "ETH": np.zeros(p.R.shape, bool)}
for s in ("BTC", "ETH"): uni[s][:, p.j[s + "USDT"]] = True
for u in (10, 30, 100): uni[f"top{u}"] = p.rank <= u
uni["alt11-100"] = (p.rank > 10) & (p.rank <= 100)
def series(mask):
    k = np.maximum((mask & p.live).sum(1), 1)[:, None]; W = np.where(mask & p.live, 1 / k, 0)
    return (W * p.R).sum(1), (W * p.F).sum(1), (W * p.cost).sum(1), W
S = {k: series(v) for k, v in uni.items()}
# relative books: long alts, short BTC (half each)
for k in ("top30", "alt11-100"):
    W = (S[k][3] - S["BTC"][3]) / 2
    S[k + "-BTC"] = ((W * p.R).sum(1), (W * p.F).sum(1), (np.abs(W) * p.cost).sum(1), W)
days = {"all": range(7), "wkday": range(5), "wkend": (5, 6), **{f"d{i}": (i,) for i in range(7)}}
def position(start, dur, dd):
    base = (how == start) & np.isin(dow, list(dd))
    c = np.r_[0, np.cumsum(base)]; i = np.arange(n)
    return (c[i + 1] - c[np.maximum(i + 1 - dur, 0)]) > 0
POS = {(st, du, dn): position(st, du, dd) for st in range(24) for du in (1, 2, 4, 8, 12, 24, 48) for dn, dd in days.items()
       if not (du == 48 and dn in ("all", "wkday"))}
keys = list(POS); M = np.stack([POS[k] for k in keys]).astype(np.float32)
di = pd.date_range(T0, TEND, freq="D", inclusive="left"); nd = len(di)
tr = np.asarray((di >= TRAIN[0]) & (di < TRAIN[1])); te = np.asarray(di >= TEST[0])
rows = []
def pnl(P_, u, sg, cm=1.0):
    r, f, c, _ = S[u]
    return sg * P_ * (r - f) - np.abs(np.diff(P_, axis=-1, prepend=0)) * c * cm
for u in S:
    for sg in (1, -1):
        for a in range(0, len(keys), 256):
            X_ = pnl(M[a:a + 256], u, sg)[:, : nd * 24].reshape(-1, nd, 24).sum(2)
            x = X_[:, tr]; y = X_[:, te]
            t1 = x.mean(1) / np.maximum(x.std(1), 1e-12) * np.sqrt(x.shape[1]); t2 = y.mean(1) / np.maximum(y.std(1), 1e-12) * np.sqrt(y.shape[1])
            rows += [(u, sg, *keys[a + i], t1[i], t2[i], y[i].sum()) for i in range(len(t1))]
r = pd.DataFrame(rows, columns="u sg start dur days t_tr t_te r_te".split())
r.to_csv(HERE / "variants/C14.csv", index=False, float_format="%.4g")
q = r.loc[r.t_tr.idxmax()]
W = (S[q.u][3] * (q.sg * POS[(q.start, q.dur, q.days)])[:, None]).astype(np.float32)
a, _ = stats(p, W, TRAIN); b, d = stats(p, W, TEST); dtr = stats(p, W, TRAIN)[1]
stress(p, "C14", W)
extra = dict(n=len(r), med_te=float(r.t_te.median()), dflt_te=float(r[(r.u == "BTC") & (r.sg == 1) & (r.start == 21) & (r.dur == 2) & (r.days == "all")].t_te.iloc[0]), pos_te=float((r.r_te > 0).mean()))
report("C14", f"{q.u}|{'long' if q.sg > 0 else 'short'}|h{q.start}+{q.dur}|{q.days}", extra, a, b, d, dtr,
       "UTC hours, market orders at hourly open, funding charged in every held hour", "")
