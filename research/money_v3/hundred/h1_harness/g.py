"""Books and tables from data/grid_{mkt}.pkl. python g.py {nse|crypto}"""
import sys, pickle, math, zlib
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).parent; sys.path[:0] = [str(HERE), str(HERE.parents[1] / "o1_all_strategies"), str(HERE.parents[3])]
import run, specs, h, rec
mkt = sys.argv[1]; D = pickle.load(open(HERE / "data" / f"grid_{mkt}.pkl", "rb")); K, S, M, NAMES = h.K, h.S, h.M, h.NAMES
inst, cal, _ = run.build(mkt); inst = inst[::D["step"]]; N = len(inst); C = len(cal); ann = inst[0].ann; CAP = 21e5
TAXR = .208 if mkt == "nse" else .312
W0 = D["W"]["base"]
test = np.zeros(C, bool)
for _, a, b in W0: test |= (cal >= a) & (cal < b)
ew = np.zeros(C); cnt = np.zeros(C)
for I in inst:
    g = np.r_[0.0, I.c[1:] / I.c[:-1] - 1] if mkt == "nse" else I.x.copy()
    if I.dead: g[-1] = (1 + g[-1]) * .5 - 1
    for _, a, b, ok in run.bounds(I, W0):
        if ok: j = cal.get_indexer(I.dates[a:b]); ew[j] += g[a:b]; cnt[j] += 1
ew = ew / np.maximum(cnt, 1)
def stats(x, mask=test):
    x = x[mask]; d = cal[mask]; yr = pd.Series(x, index=d).groupby(d.year).sum() * CAP; n = len(x); e = np.cumprod(1 + x)
    cf = 0; tax = 0
    for p in yr: v = p + cf; cf = min(v, 0); tax += max(v, 0) * TAXR
    return dict(pre=x.mean() * ann * CAP, post=(yr.sum() - tax) / (n / ann), t=x.mean() / x.std() * math.sqrt(n) if x.std() > 0 else 0, dd=(e / np.maximum.accumulate(np.maximum(e, 1)) - 1).min() * 100)
def book(pr, pe, sc, W, top=20):
    tot = np.zeros(C); ex = np.zeros(C)
    order = np.argsort(-sc, axis=0, kind="stable")
    for w, (_, a, b) in enumerate(W):
        m = (cal >= a) & (cal < b); sel = [i for i in order[:, w] if np.isfinite(sc[i, w])]
        if top: sel = sel[:top]
        nslot = top or max(len(sel), 1)
        tot[m] = pr[sel][:, m].sum(0, dtype=np.float64) / nslot; ex[m] = pe[sel][:, m].sum(0, dtype=np.float64) / nslot
    return tot, ex
def row(i, variant, x, note="", nv=M, **kw):
    s = stats(x)
    r = dict(id=i, variant=f"{mkt}:{variant}", n_variants=nv, t_train="", t_test=round(s["t"], 2), Rs_per_yr_on_21L_pre_tax=round(s["pre"]), Rs_after_tax=round(s["post"]), maxDD=round(s["dd"], 1),
             verdict="pass" if s["t"] > 3 and s["pre"] > 0 else "fail", note=note); r.update(kw); return r
ID = {"base": "H08", "cost0": "H08", "charges_only": "H08", "cost_half": "H08", "leak_-1d": "H06", "delay_+1d": "H06", "fill_sameclose": "H09", "fill_ohlc4": "H09", "fill_nextclose": "H09",
      "dead0": "H10", "dead100": "H10", "longshort": "H13", "longshort_cost0": "H13", "peak": "H15", "meanret": "H15", "mintr1": "H15", "mintr20": "H15", "train2": "H14", "train8": "H14", "trainall": "H14",
      "test6m": "H14", "test24m": "H14", "no_window_lookahead": "H20"}
rows = []; books = {}
for v in D["pr"]:
    W = D["W"][v] if v in h.SEL else W0
    pooled = D["pooled"][v]; po = [pooled[b, :, 0].sum() / max(pooled[b, :, 1].sum(), 1) * ann * 100 for b in range(3)]
    x = {}
    for b, nm in enumerate(("opt", "def", "rnd")):
        x[nm] = book(D["pr"][v][b].astype(np.float32), D["pe"][v][b], D["psc"][v][b], W)
    books[v] = x
    def ps(y): return stats(y[0])
    rows.append(row(ID[v], v, x["opt"][0], f"pooled-all-pairs %/yr opt {po[0]:.2f} def {po[1]:.2f} rnd {po[2]:.2f}; top20 def Rs {ps(x['def'])['pre']:.0f} t {ps(x['def'])['t']:.2f}; rnd Rs {ps(x['rnd'])['pre']:.0f} t {ps(x['rnd'])['t']:.2f}; exposure {x['opt'][1][test].mean():.2f}"))
    rec.rec(rows)
# H11 cash, H19 benchmarks, H12 slots
for v in ("base", "cost0"):
    for b, nm in enumerate(("opt", "def", "rnd")):
        y, ex = books[v][nm]; cash = np.where(test, (1 - np.abs(ex)).clip(0, 1) * .06 / ann, 0)
        rows.append(row("H11", f"{v}_{nm}_cash6", y + cash, f"cash adds Rs {stats(cash)['pre']:.0f}/yr; full cash 6% would be Rs {.06*CAP:.0f}"))
        same = ex * ew; rows.append(row("H19", f"{v}_{nm}_minus_same_exposure_EW", y - same, f"same-exposure EW earns Rs {stats(same)['pre']:.0f} t {stats(same)['t']:.2f}; exposure {ex[test].mean():.2f}"))
    for top in (5, 10, 20, 50, 100, 0):
        y, ex = book(D["pr"][v][0].astype(np.float32), D["pe"][v][0], D["psc"][v][0], W0, top)
        rows.append(row("H12", f"{v}_slots{top or 'all'}", y, f"exposure {ex[test].mean():.2f}; per-slot Rs {CAP/(top or N):.0f}"))
rows.append(row("H19", "EW_universe_hold", ew, "no costs"))
rec.rec(rows)
# H18 portfolio-level objective
NB = np.stack([specs.neighbours(n) + i * K for i, n in enumerate(NAMES)]).reshape(M, -1)
cnt_p = D["PCNT"]
for a in h.POOL:
    R = D["PORT"][a] / np.maximum(cnt_p, 1)
    for how in ("nb", "peak"):
        x = np.zeros(C); xs = np.zeros(C); x5 = np.zeros(C); tr_sh = []
        for tr, a_, b in W0:
            i0, i1, i2 = cal.searchsorted([tr, a_, b]); T = R[:, i0:i1].astype(np.float64); sd = T.std(1)
            sh = np.where(sd > 1e-7, T.mean(1) / np.maximum(sd, 1e-9) * math.sqrt(ann), 0)
            sm = sh if how == "peak" else np.median(sh[NB], axis=1)
            best = int(sm.argmax()); x[i1:i2] = R[best, i1:i2]; tr_sh.append(sm[best])
            per = sm.reshape(S, K).argmax(1) + np.arange(S) * K
            x5[i1:i2] = R[per[np.argsort(-sm[per])[:5]], i1:i2].mean(0); xs[i1:i2] = R[per, i1:i2].mean(0)
        for nm, y in (("best1", x), ("top5", x5), ("all87", xs)):
            rows.append(row("H18", f"{a}_{how}_{nm}", y, f"EW over all instruments (not tradeable at 21L); mean train Sharpe of best {np.mean(tr_sh):.2f}; EW hold Rs {stats(ew)['pre']:.0f}"))
rec.rec(rows)
# H17 pooled / shrinkage
SMP = {n: specs.samples(n) for n in NAMES}; cache = {}
def pos(ii, r):
    if (ii, r) not in cache:
        I = inst[ii]; s, k = divmod(r, K); cache[ii, r] = specs.CAT[NAMES[s]][0](I.o, I.h, I.l, I.c, I.v, I.m, SMP[NAMES[s]][k if specs.CAT[NAMES[s]][1] else 0])
    return cache[ii, r]
B = [run.bounds(I, W0) for I in inst]
for a in h.POOL:
    Sc = D["SCORES"][a]; lam = (0., .25, .5, .75, 1.)
    pr = {l: np.zeros((N, C), np.float16) for l in lam}; pe = {l: np.zeros((N, C), np.int8) for l in lam}; sc = {l: np.full((N, len(W0)), -np.inf) for l in lam}
    for w, (_, a_, b) in enumerate(W0):
        T = Sc[:, :, w].astype(np.float32); el = np.array([B[i][w][3] for i in range(N)])
        if not el.any(): continue
        fin = np.isfinite(T[el]); n_ = fin.sum(0); pooled = np.where(n_ >= .5 * el.sum(), np.where(fin, T[el], 0).sum(0) / np.maximum(n_, 1), -np.inf)
        for ii in np.flatnonzero(el):
            I = inst[ii]; _, aa, bb, _ = B[ii][w]; own = T[ii]
            for l in lam:
                z = pooled if l == 0 else l * own + (1 - l) * pooled if l < 1 else own
                z = np.where(np.isfinite(z), z, -np.inf); sm = np.median(z[NB], axis=1); r = int(sm.argmax())
                if not np.isfinite(sm[r]): continue
                q = np.zeros((1, len(I.c)), np.int8); p = pos(ii, r)[aa - 1:bb - 1]; q[0, aa - 1:bb - 1] = p if mkt == "crypto" else np.maximum(p, 0)
                if mkt == "nse": y = h.acct(I.o, I.h, I.l, I.c, q, I.bc, I.sc, .5 if I.dead else 0.0, float(a == "base"), I.c, False, 0, False)[0, aa:bb]
                else: y = h.acct(I.o, I.h, I.l, I.c, q, I.bc, I.sc, 0.0, float(a == "base"), I.x, True, 0, False)[0, aa:bb]
                if q[0, bb - 2]: y[-1] -= I.sc[bb - 1] * (a == "base")
                j = cal.get_indexer(I.dates[aa:bb]); pr[l][ii, j] = y; pe[l][ii, j] = q[0, aa - 1:bb - 1]
                sc[l][ii, w] = sm[r] if l > 0 else (own[r] if np.isfinite(own[r]) else -1e9)
        cache = {k_: v for k_, v in cache.items() if len(cache) < 20000}
    for l in lam:
        y20, e20 = book(pr[l].astype(np.float32), pe[l], sc[l], W0); yall, eall = book(pr[l].astype(np.float32), pe[l], sc[l], W0, 0)
        for nm, y in (("top20", y20), ("all", yall)):
            rows.append(row("H17", f"{a}_own_weight_{l:.2f}_{nm}", y, "0=fully pooled params, 1=per-instrument (best over all strategies)", nv=M))
        rec.rec(rows)
print(pd.DataFrame(rows)[["id", "variant", "t_test", "Rs_per_yr_on_21L_pre_tax", "maxDD"]].to_string(index=False))
