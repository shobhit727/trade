"""Attack E04 (short at open of first F&O ban day, cover at close)."""
import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from b_flow import *
ban = np.zeros((T, N), bool); have = np.zeros(T, bool)
for f in (EV / "ban").glob("*.csv"):
    i = day_i.get(f.stem)
    if i is None: continue
    have[i] = True
    for l in f.read_text(errors="ignore").split("\n")[1:]:
        p = l.strip().split(",")
        if len(p) > 1 and J(p[1].strip()) is not None: ban[i, J(p[1].strip())] = True
ID = CL / O - 1; fo = fo_members(); base = np.nanmean(np.where(fo & LIQ, np.clip(ID, -.2, .2), np.nan), axis=1)
def rows(mask, lag=0):
    d, s = np.nonzero(mask); d = d + lag; k = (d < T) & (d >= 1200); d, s = d[k], s[k]
    r = pd.DataFrame({"d": d, "s": s, "raw": -ID[d, s], "ex": -(ID[d, s] - base[d]), "gap": GAP[d, s], "hl": (H[d, s] - O[d, s]) / O[d, s]}).dropna(); r["y"] = dates[r.d].year; return r
def tc(r, c="ex"):
    e = r[c] - r[c].mean(); g = e.groupby(r.d).sum(); return r[c].mean() / np.sqrt((g**2).sum()) * len(r)
new = np.zeros_like(ban); new[1:] = ban[1:] & ~ban[:-1]
for nm, m_, lag in (("first day", new, 0), ("lag1", new, 1), ("lag2", new, 2), ("day before list (not tradable)", new, -1), ("all ban days", ban, 0), ("day after leaving", ~ban & np.vstack([ban[:1], ban[:-1]]), 0)):
    r = rows(m_, lag); print(f"{nm:32s} n={len(r)} short raw {r.raw.mean()*1e4:.1f}bps excess {r.ex.mean()*1e4:.1f} t={tc(r):.1f} median {r.raw.median()*1e4:.1f} win {(r.raw>0).mean():.2f}")
r = rows(new); print(r.groupby("y").agg(n=("raw", "size"), raw=("raw", "mean"), ex=("ex", "mean")).mul([1, 1e4, 1e4]).round(1).T.to_string())
for lbl, q in (("gap>2%", r.gap > .02), ("gap 0..2%", (r.gap > 0) & (r.gap <= .02)), ("gap<0", r.gap <= 0)): print(lbl, int(q.sum()), round(r[q].raw.mean()*1e4, 1), round(tc(r[q]), 1))
for bps in (0, 10, 20, 30): print("extra open slippage", bps, "net bps", round(r[r.y >= 2022].raw.mean()*1e4 - 14 - bps, 1))
x = r[r.y >= 2022]; top = x.groupby("s").raw.sum().nlargest(5); print("2022+ n", len(x), "names", x.s.nunique(), "share top5", round(top.sum() / x.raw.sum(), 2), "trimmed mean bps", round(x.raw.clip(x.raw.quantile(.02), x.raw.quantile(.98)).mean()*1e4, 1), "worst", round(x.raw.min()*100, 1))
