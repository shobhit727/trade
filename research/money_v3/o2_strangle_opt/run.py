"""Stitched walk-forward record 2021-2026. Order: build.py, opt.py, run.py (repo root, PYTHONPATH=.)."""
import json, numpy as np, pandas as pd
from research.money_v3.o2_strangle_opt import engine as E
from research.money_v2.costs import CAPITAL as C, fo_tax
YRS = range(2021, 2027); A, B = E.di("2021-01-01"), E.D; NY = (B - A) / 248
P = {Y: json.load(open(f"data/o2/picks_{Y}.json")) for Y in range(2021, 2028)}
def st(Y): return E.di(f"{Y}-01-01"), E.di(f"{Y+1}-01-01")
def avail(Y): return E.available(E.di(f"{Y}-01-01") if Y < 2027 else E.D)
def masked(p, Y):
    p = dict(p)
    for s, ok in zip(E.IDX, avail(Y)):
        if not ok: p["w_" + s] = 0.0
    return p
def book(plan, cost=1.0):
    """plan(Y) -> (params, leverage). Returns stitched daily pnl (fraction of capital), gap, margin, per-expiry pnl"""
    s, g, m, tr = np.zeros(E.D), np.zeros(E.D), np.zeros(E.D), {}
    for Y in YRS:
        p, L = plan(Y); a, b = st(Y)
        x, gg, mm, n, (r, w, pnl, *_) = E.run(p, a, b, cost, rows_out=True)
        s += x * L; g += gg * L; m += mm * L
        for k, v in zip(zip(E.idx[r], E.EXP[r]), pnl.sum(1) * w * L): tr[k] = tr.get(k, 0) + v
    return s[A:], g[A:], m[A:], np.array(list(tr.values()))
def metrics(s, g, m, tr):
    x = pd.Series(s * C, index=pd.to_datetime(E.days[A:])); eq = x.cumsum(); yr = x.groupby(x.index.year).sum(); mo = x.resample("ME").sum()
    return dict(Rs_yr=x.sum() / NY, flat=(x.sum() - sum(fo_tax(yr))) / NY, slab=(x.sum() - sum(fo_tax(yr, 0))) / NY, sharpe=s.mean() / (s.std() + 1e-12) * 250 ** .5,
                t=tr.mean() / tr.std() * len(tr) ** .5 if len(tr) > 2 else 0, n=len(tr), DD=(eq - eq.cummax().clip(lower=0)).min() / C, wday=x.min() / C, wmonth=mo.min() / C, gap=g.max(), margin=m.max(), years={int(k): int(v) for k, v in yr.items()})
def opt(key): return lambda Y: (P[Y][key]["p"], P[Y][key]["L"])
def fixed(p):
    def f(Y):
        q = masked(p, Y); tr = E.stats(q, E.di(f"{Y}-01-01"))[2]        # leverage from training gap
        L = tr
        full = dict(p)
        if p["w_SENSEX"] > 0 and not avail(Y)[2] and Y >= 2024: q = full; L = tr / 2   # second index, unseen in training: halve
        return q, L
    return f
KEYS = [f"{a}_{o}" for o in ("ret", "sharpe") for a in ("TPE", "DE", "NSGA")]
BOOKS = {k: opt(k) for k in KEYS} | {"v6_medium": fixed(E.v6((3, 2))), "v6_large": fixed(E.v6((3, 2, 1))), "v6_med_NIFTY": fixed(E.v6((3, 2), 0))}
def show(nm, r):
    print(f"{nm:13s} Rs/yr {r['Rs_yr']:>9,.0f} flat {r['flat']:>9,.0f} slab {r['slab']:>9,.0f} Sh {r['sharpe']:5.2f} t {r['t']:5.2f} n {r['n']:4d} DD {r['DD']:6.1%} day {r['wday']:6.1%} mon {r['wmonth']:6.1%} gap {r['gap']:6.1%} mgn {r['margin']:5.0%}")
if __name__ == "__main__":
    OUT = {}
    for k, plan in BOOKS.items():
        r = {c: metrics(*book(plan, c)) for c in (1, 2, 4)}; OUT[k] = r
        show(k, r[1]); print("    x2", round(r[2]["Rs_yr"]), "x4", round(r[4]["Rs_yr"]), "years", r[1]["years"])
    rng = np.random.default_rng(1); R = []
    while len(R) < 300:
        x = rng.random(E.ND); p = E.decode(x); got = {Y: (masked(p, Y), E.stats(masked(p, Y), E.di(f"{Y}-01-01"))) for Y in YRS}
        if any(v[1][2] == 0 for v in got.values()): continue
        R.append(metrics(*book(lambda Y: (got[Y][0], got[Y][1][2]))))
    for f in ("Rs_yr", "sharpe", "gap"):
        v = np.array([r[f] for r in R]); print("random", f, "p5/25/50/75/95", np.percentile(v, [5, 25, 50, 75, 95]).round(3), "| pctile of books", {k: int((v < OUT[k][1][f]).mean() * 100) for k in BOOKS})
    print("random share positive", np.mean([r["Rs_yr"] > 0 for r in R]))
    for o in ("ret", "sharpe"):
        for a in ("TPE", "DE", "NSGA"):
            print("\nparams", a, o, "train (ret%, Sharpe) by fold", [tuple(np.round([P[Y][f"{a}_{o}"]["train"][0] * 100, P[Y][f"{a}_{o}"]["train"][1]], 1)) for Y in P])
            t = pd.DataFrame({Y: P[Y][f"{a}_{o}"]["p"] for Y in P}); print(t.map(lambda v: "-" if v is None or v != v else round(v, 2)).to_string())
    print("evals", sum(P[Y]["_meta"]["evals"] for Y in P))
