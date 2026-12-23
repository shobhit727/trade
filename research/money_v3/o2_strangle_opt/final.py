"""Whole-lot plans on Rs 21L at today's contract values, fill sensitivity, per-index test. Run after run.py's inputs exist."""
import itertools, numpy as np, pandas as pd, math
from research.money_v3.o2_strangle_opt import engine as E, run as R
from research.money_v2.costs import CAPITAL as C, fo_tax
under = pd.read_parquet("data/nse_full/bse_opt.parquet").under.iloc[-1]
VAL = {"NIFTY": 65 * 25560, "SENSEX": 25 * float(under)}; A = E.di("2021-01-01")
def one(i, offs, cost=1.0):
    p = dict(E.v6(offs), w_NIFTY=VAL["NIFTY"] / C * (i == "NIFTY"), w_SENSEX=VAL["SENSEX"] / C * (i == "SENSEX"))
    return E.run(p, 0, E.D, cost)[:3]
def plan(no, so, cost=1.0):
    z = [one(i, o, cost) for i, o in (("NIFTY", no), ("SENSEX", so)) if o]
    return [sum(v[k] for v in z) for k in range(3)]
def row(s, g, m, a, b):
    x = pd.Series(s[a:b] * C, index=pd.to_datetime(E.days[a:b])); y = (b - a) / 248; yr = x.groupby(x.index.year).sum(); eq = x.cumsum()
    return f"Rs/yr {x.sum()/y:8,.0f} flat {(x.sum()-sum(fo_tax(yr)))/y:8,.0f} slab {(x.sum()-sum(fo_tax(yr,0)))/y:8,.0f} day {x.min()/C:6.1%} DD {(eq-eq.cummax().clip(lower=0)).min()/C:6.1%} gap {g[a:b].max():5.1%} mgn {m[a:b].max():4.0%}"
print("== maximal one-lot-per-tranche plans with gap <= 15% and margin <= 60% (all history)")
subs = [c for k in range(4) for c in itertools.combinations((3, 2, 1), k)]
ok = []
for no in subs:
    for so in subs:
        if no or so:
            s, g, m = plan(no, so)
            if g.max() <= .15 and m.max() <= .6: ok.append((no, so, s, g, m))
for no, so, s, g, m in ok:
    if not any(set(no) <= set(a) and set(so) <= set(b) and (no, so) != (a, b) for a, b, *_ in ok):
        print(f"NIFTY {no} SENSEX {so}\n   2021-26 {row(s,g,m,A,E.D)}\n   2024-26 {row(s,g,m,E.di('2024-01-01'),E.D)}")
def nooverlap(cost=1.0):
    """CHOSEN: NIFTY E-3 + SENSEX E-2, one lot, never two strangles overnight at once (first come)."""
    T = []
    for i, off in (("NIFTY", 3), ("SENSEX", 2)):
        p = dict(E.v6((off,)), w_NIFTY=VAL["NIFTY"] / C * (i == "NIFTY"), w_SENSEX=VAL["SENSEX"] / C * (i == "SENSEX"))
        r, w, pnl, held, legs, K, S = E.run(p, 0, E.D, cost, rows_out=True)[4]
        for n, rr in enumerate(r):
            one_ = dict(Z=None); days_ = E.DAY[rr][held[n]]
            T.append((E.DAY[rr, 0], days_, E.DAY[rr], pnl[n] * w[n], held[n] * w[n], S[n], [(q, K[j][n], l) for j, (l, q) in enumerate(legs)], E.EXP[rr]))
    busy, s, g, m, tr, skipped = set(), np.zeros(E.D), np.zeros(E.D), np.zeros(E.D), {}, 0
    for t0, nights, dd, pn, hw, S, ll, exp in sorted(T, key=lambda z: z[0]):
        if busy & set(nights.tolist()): skipped += exp >= A; continue
        busy |= set(nights.tolist()); np.add.at(s, dd, pn)
        loss = np.max([-sum(q * np.maximum((S * (1 + x) - k) * (1 if l < E.NM else -1), 0) for q, k, l in ll) for x in E.MOVES], axis=0)
        np.add.at(g, dd, loss * hw); np.add.at(m, dd, .13 * hw)
        if exp >= A: tr[(t0, exp)] = pn.sum()
    return s, g, m, np.array(list(tr.values())), skipped
s, g, m, tr, sk = nooverlap(); print("== CHOSEN NIFTY E-3 + SENSEX E-2, no overlap | skipped 2021-26:", sk, "trades", len(tr), "t", round(tr.mean() / tr.std(ddof=1) * len(tr) ** .5, 2), "win", round((tr > 0).mean(), 2))
for c in (1, 2, 4): z = nooverlap(c); print(" cost x", c, row(*z[:3], A, E.D))
print(" 2024-26", row(s, g, m, E.di("2024-01-01"), E.D))
q = s[A:]; x = pd.Series(s * C, index=pd.to_datetime(E.days))
print(" sharpe 2021-26", round(q.mean() / q.std() * 250 ** .5, 2), "worst month", round(x["2021":].resample("ME").sum().min()), "years", x["2021":].groupby(x["2021":].index.year).sum().round().to_dict())
mar = x["2020-02-20":"2020-04-10"]; print(" (training only) Feb20-Apr10 2020 total", round(mar.sum()), "worst day", round(mar.min()), str(mar.idxmin().date()), "| March 2020", round(x["2020-03"].sum()), "| full 2019- worst day", round(x.min()), str(x.idxmin().date()))
pd.DataFrame({"date": x["2021":].index.date, "pnl_rs": x["2021":].round().values}).to_csv("research/money_v3/o2_strangle_opt/daily.csv", index=False)
print("== entry at next day's open instead of same close (stitched 2021-26)")
for k in ("v6_medium", "NSGA_ret", "DE_ret", "DE_sharpe", "NSGA_sharpe"):
    a_, b_, prem = 0.0, 0.0, []
    for Y in R.YRS:
        p, L = R.BOOKS[k](Y); a, b = R.st(Y)
        ser, gg, mm, n, (r, w, pnl, held, legs, K, S) = E.run(p, a, b, rows_out=True)
        adj = -sum(q * (E.Z["O"][l, r, 1] - E.Z["V"][l, r, 0]) for l, q in legs)
        a_ += ser.sum() * L; b_ += (ser.sum() + (adj * w).sum()) * L
        prem += list(np.r_[E.Z["V"][legs[0][0], r, 0], E.Z["V"][legs[1][0], r, 0]])
    print(f" {k:12s} same close {a_*C/R.NY:8,.0f} next open {b_*C/R.NY:8,.0f} median short premium {np.median(prem)*1e4:.1f} bps (Rs {np.median(prem)*25560:.1f} at NIFTY today), 10th pct {np.percentile(prem,10)*25560:.1f}")
print("== v6 rule per index, 2021-26 by expiry: n, bps, t, one-sided p")
res = []
for i in E.IDX:
    p = dict(E.v6((3, 2, 1)), **{"w_" + j: float(j == i) for j in E.IDX})
    r, w, pnl = E.run(p, A, E.D, rows_out=True)[4][:3]
    v = pd.Series(pnl.sum(1)).groupby(E.EXP[r]).mean().values * 1e4; t = v.mean() / v.std(ddof=1) * len(v) ** .5
    res.append((i, len(v), round(v.mean(), 1), round(t, 2), .5 * math.erfc(t / 2 ** .5)))
q = sorted(r[4] for r in res); k = max([j + 1 for j, p in enumerate(q) if p <= .05 * (j + 1) / 5], default=0)
for r in res: print(" ", r[:4], f"p {r[4]:.4f}")
print(" pass FDR q<0.05:", k, "of 5 (chance about 0.25)")
