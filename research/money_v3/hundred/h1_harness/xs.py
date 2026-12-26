"""Pooled-parameter, cross-sectional version of o1. python xs.py {plant|nse|crypto}. Checkpoints every 100 names.
Book per (strategy,k): equal weight over names with a signal (max 5% a name), next-open fill; costs kept separate so any multiple is free."""
import sys, os, math, zlib, pickle, time
from pathlib import Path
import numpy as np, pandas as pd
from numba import njit
HERE = Path(__file__).parent; sys.path[:0] = [str(HERE), str(HERE.parents[1] / "o1_all_strategies"), str(HERE.parents[3])]
import run, specs, h, plant, rec
K, NAMES, S, M = h.K, h.NAMES, h.S, h.M; CAPN = 20; CAP = 21e5; MULT = (0., .5, 1., 2.)
SMP = {n: specs.samples(n) for n in NAMES}; NB = [specs.neighbours(n) for n in NAMES]

@njit(cache=True)
def add(G, Cs, Na, Ns, R, cid, o, h_, l, c, P, el, bc, sc, x, perp, dead):
    m, n = P.shape
    for i in range(m):
        held = 0
        for t in range(1, n):
            want = int(P[i, t - 1]) if el[t] else 0
            if not perp and want < 0: want = 0
            if want == 0 and held == 0: continue
            if not perp and want != held and h_[t] == l[t]: want = held
            cost = 0.0
            if perp:
                r = want * x[t]; cost = abs(want - held) * bc[t - 1]; live = want if want != 0 else held
            else:
                if held and want: r = c[t] / c[t - 1] - 1
                elif want: r = c[t] / o[t] - 1; cost = bc[t - 1]
                elif held: r = o[t] / c[t - 1] - 1; cost = sc[t - 1]
                else: continue
                live = 1
                if dead and t == n - 1: r = (1 + r) * 0.5 - 1
            d = cid[t]
            G[i, d] += r; Cs[i, d] += cost; Na[i, d] += 1; Ns[i, d] += live; R[i, t] = r - cost
            held = want

def positions(I, o, hi, lo, c, m):
    P = np.zeros((M, len(c)), np.int8)
    for q, name in enumerate(NAMES):
        kern, ps = specs.CAT[name][0], specs.CAT[name][1]
        for k in range(K if ps else 1): P[q * K + k] = kern(o, hi, lo, c, I.v, m, SMP[name][k])
        if not ps: P[q * K + 1:(q + 1) * K] = P[q * K]
    return P

def engine(items, cal, wins, ann, perp, ckpt=None, picks=None):
    """items: (I, o,h,l,c). picks: per instrument [S,W] param row (shrinkage second pass)."""
    C, W, N = len(cal), len(wins), len(items)
    st = dict(done=0, G=np.zeros((M if picks is None else S, C), np.float32))
    for k in ("Cs", "Na", "Ns"): st[k] = st["G"].copy()
    st.update(ew=np.zeros(C), ewn=np.zeros(C), Sc=None if picks is not None else np.full((N, M, W), np.nan, np.float16), B=[None] * N)
    if ckpt and ckpt.exists(): st = pickle.load(open(ckpt, "rb"))
    t0 = time.time()
    for ii in range(st["done"], N):
        I, o, hi, lo, c = items[ii]; n = len(c); cid = cal.get_indexer(I.dates); B = run.bounds(I, wins); st["B"][ii] = B
        el = np.r_[False, I.liq[:-1]]
        m = np.nan_to_num(I.m, nan=1.0)
        if picks is None: P = positions(I, o, hi, lo, c, m)
        else:
            P = np.zeros((S, n), np.int8); cache = {}
            for q in range(S):
                for w, (_, a, b, ok) in enumerate(B):
                    r = picks[ii][q, w]
                    if r < 0 or b <= a: continue
                    if r not in cache:
                        name = NAMES[q]; cache[r] = specs.CAT[name][0](o, hi, lo, c, I.v, m, SMP[name][r - q * K if specs.CAT[name][1] else 0])
                    P[q, max(a - 1, 0):b - 1] = cache[r][max(a - 1, 0):b - 1]
        R = np.zeros(P.shape, np.float32)
        add(st["G"], st["Cs"], st["Na"], st["Ns"], R, cid, o, hi, lo, c, P, el, I.bc, I.sc, I.x if perp else c, perp, bool(I.dead))
        g = I.x.copy() if perp else np.r_[0.0, c[1:] / c[:-1] - 1]
        if I.dead: g[-1] = (1 + g[-1]) * .5 - 1
        st["ew"][cid[el]] += g[el]; st["ewn"][cid[el]] += 1
        if picks is None:
            idx = np.unique(np.array([v for b in B for v in b[:3]])); pos = {int(v): j for j, v in enumerate(idx)}; c1, c2, ce = h.wstats(R, P, idx)
            for w, (i0, a, b, ok) in enumerate(B):
                L = a - i0
                if not ok or L < 2: continue
                x, y = pos[i0], pos[a]; mu = (c1[:, y] - c1[:, x]) / L; var = (c2[:, y] - c2[:, x]) / L - mu * mu
                st["Sc"][ii, :, w] = np.where(ce[:, y] - ce[:, x] >= 5, np.where(var > 1e-14, mu / np.sqrt(np.maximum(var, 1e-14)) * math.sqrt(ann), 0), np.nan)
        st["done"] = ii + 1
        if ckpt and ((ii + 1) % 100 == 0 or ii + 1 == N):
            tmp = ckpt.with_suffix(".tmp"); pickle.dump(st, open(tmp, "wb"), protocol=5); tmp.rename(ckpt); print(ii + 1, N, f"{time.time() - t0:.0f}s", flush=True)
    return st

def evaluate(st, cal, wins, ann, taxr, select=True):
    """-> {(how, mult): per-strategy stitched arrays}."""
    C = len(cal); ew = st["ew"] / np.maximum(st["ewn"], 1); test = np.zeros(C, bool)
    spans = [tuple(cal.searchsorted([tr, a, b])) for tr, a, b in wins]
    for i0, i1, i2 in spans: test[i1:i2] = True
    hows = ("pooled", "default", "random") if select else ("shrunk",)
    out = {(hw, m): dict(r=np.zeros((S, C)), ex=np.zeros((S, C)), gx=np.zeros((S, C)), tr=np.full((S, len(wins)), -np.inf)) for hw in hows for m in MULT}
    for q in range(S):
        sl = slice(q * K, (q + 1) * K) if select else slice(q, q + 1)
        den = np.maximum(st["Na"][sl], CAPN).astype(np.float64); G = st["G"][sl] / den; Cs = st["Cs"][sl] / den; gx = st["Na"][sl] / den; ex = st["Ns"][sl] / den
        for m in MULT:
            port = G - m * Cs
            for w, (i0, i1, i2) in enumerate(spans):
                T = port[:, i0:i1]; sd = T.std(1); sh = np.where(sd > 1e-7, T.mean(1) / np.maximum(sd, 1e-9) * math.sqrt(ann), 0)
                if select:
                    k = int(np.median(sh[NB[q]], axis=1).argmax()); kk = dict(pooled=[k], default=[0], random=list(range(K)))
                else: kk = dict(shrunk=[0])
                for hw, v in kk.items():
                    o = out[hw, m]; o["r"][q, i1:i2] = port[v, i1:i2].mean(0); o["ex"][q, i1:i2] = ex[v, i1:i2].mean(0); o["gx"][q, i1:i2] = gx[v, i1:i2].mean(0); o["tr"][q, w] = sh[v].mean()
    return out, ew, test, spans

def stat(r, ex, gx, ew, test, cal, ann, taxr):
    cash = (1 - gx).clip(0, 1) * .06 / ann; tot = (r + cash)[test]; act = (r - ex * ew)[test]; d = cal[test]; n = len(tot)
    yr = pd.Series(tot, index=d).groupby(d.year).sum() * CAP; cf = tax = 0
    for p in yr: v = p + cf; cf = min(v, 0); tax += max(v, 0) * taxr
    e = np.cumprod(1 + tot); tt = lambda x: x.mean() / x.std() * math.sqrt(len(x)) if x.std() > 0 else 0.0
    ya = pd.Series(act, index=d).groupby(d.year).sum()
    return dict(pre=tot.mean() * ann * CAP, post=(yr.sum() - tax) / (n / ann), t=tt(tot), t_xcash=tt(tot - .06 / ann), act=act.mean() * ann * 100, t_act=tt(act), dd=(e / np.maximum.accumulate(np.maximum(e, 1)) - 1).min() * 100,
                top=ya.max() / ya.sum() if ya.sum() > 0 else float("nan"), ex=ex[test].mean(), bench=(ex * ew + cash)[test].mean() * ann * CAP)

def bh(p, q=.05):
    o = np.argsort(p); ok = np.flatnonzero(p[o] <= q * np.arange(1, len(p) + 1) / len(p)); s = np.zeros(len(p), bool)
    if len(ok): s[o[:ok[-1] + 1]] = True
    return s
pv = lambda t: np.array([.5 * math.erfc(v / 2 ** .5) for v in t])

def report(tag, st, cal, wins, ann, taxr, select=True, idrow="X2"):
    out, ew, test, spans = evaluate(st, cal, wins, ann, taxr, select)
    res = {}; rows = []; per = []
    for (hw, m), o in out.items():
        T = [stat(o["r"][q], o["ex"][q], o["gx"][q], ew, test, cal, ann, taxr) for q in range(S)]
        t = pd.DataFrame(T, index=NAMES); t["pass_bh"] = bh(pv(t.t_act.values)); res[hw, m] = t
        per.append(t.assign(how=hw, cost=m))
        # tradable-style book: each window the 5 strategies with the best training Sharpe
        bk = {k: np.zeros(len(cal)) for k in ("r", "ex", "gx")}
        for w, (i0, i1, i2) in enumerate(spans):
            top = np.argsort(-o["tr"][:, w], kind="stable")[:5]
            for k in bk: bk[k][i1:i2] = o[k][top, i1:i2].mean(0)
        b = stat(bk["r"], bk["ex"], bk["gx"], ew, test, cal, ann, taxr)
        npass = int((t.pass_bh & (t.t_act > 3)).sum())
        note = (f"of 87: active>0 {int((t.act > 0).sum())}, BH q<.05 {int(t.pass_bh.sum())}, t_act>3 {npass}, beat cash t>3 {int((t.t_xcash > 3).sum())}; best {t.t_act.idxmax()} act {t.act.max():.2f}%/yr t {t.t_act.max():.2f}; "
                f"meta t_act {t.t_act['meta_strategy']:.2f}; mean act {t.act.mean():.2f}%/yr; top5 book: t {b['t']:.2f} active {b['act']:.2f}%/yr t_act {b['t_act']:.2f}; same-exposure bench Rs {b['bench']:.0f}")
        rows.append(dict(id=idrow, variant=f"{tag}:{hw}_cost{m}", n_variants=M if select else S, t_test=round(b["t_act"], 2), Rs_per_yr_on_21L_pre_tax=round(b["pre"]), Rs_after_tax=round(b["post"]), maxDD=round(b["dd"], 1),
                         verdict="pass" if npass else "fail", note=note))
    rows.append(dict(id=idrow, variant=f"{tag}:EW_universe", n_variants=1, Rs_per_yr_on_21L_pre_tax=round(ew[test].mean() * ann * CAP), verdict="bench", note="no costs"))
    rec.rec(rows)
    for r in rows: print(r["variant"], r.get("t_test"), r["Rs_per_yr_on_21L_pre_tax"], r["note"], flush=True)
    pd.concat(per).rename_axis("strategy").round(3).to_csv(HERE / f"xs_{tag.replace(':', '_')}.csv")
    return res

def shrink(items, cal, wins, ann, perp, st, lam=.5):
    Sc = st["Sc"].astype(np.float32); N, _, W = Sc.shape
    el = np.array([[b[3] for b in st["B"][i]] for i in range(N)]); picks = [np.full((S, W), -1) for _ in range(N)]
    for w in range(W):
        if not el[:, w].any(): continue
        T = Sc[el[:, w], :, w]; f = np.isfinite(T); pooled = np.where(f.sum(0) >= .5 * len(T), np.where(f, T, 0).sum(0) / np.maximum(f.sum(0), 1), np.nan)
        for i in np.flatnonzero(el[:, w]):
            z = lam * Sc[i, :, w] + (1 - lam) * pooled; z = np.where(np.isfinite(z), z, -np.inf)
            for q in range(S):
                sm = np.median(z[q * K:(q + 1) * K][NB[q]], axis=1); k = int(sm.argmax())
                if np.isfinite(sm[k]): picks[i][q, w] = q * K + k
    return engine(items, cal, wins, ann, perp, picks=picks)

if __name__ == "__main__":
    mode = sys.argv[1]; D = HERE / "data"
    if mode == "plant":
        inst, cal, wins = run.build("nse")
        old = [I for I in inst if len(I.c) >= 3500 and I.liq.mean() > .8 and not I.dead]
        full = [I for I in inst if len(I.c) >= .97 * len(cal) and not I.dead and I.liq.mean() > .5]
        pools = {"indep60": (old[:: max(1, len(old) // 60)][:60], False), "common60": (full[:: max(1, len(full) // 60)][:60], True), "common_wide": (full[::2], True)}
        print({k: len(v[0]) for k, v in pools.items()})
        for tag, (pool, common) in pools.items():
            for d in (0, .5, 1, 2, 5, 10):
                items = []; key = np.random.default_rng(7).random(len(cal))
                for I in pool:
                    n = len(I.c)
                    if common: perm = np.r_[0, 1 + np.argsort(key[cal.get_indexer(I.dates)[1:]], kind="stable")]
                    else: perm = np.r_[0, np.random.default_rng(zlib.crc32(I.sym.encode())).permutation(np.arange(1, n))]
                    items.append((I, *plant.plant(I.o, I.h, I.l, I.c, perm, d / 1e4)))
                st = engine(items, cal, wins, 248, False)
                report(f"plant_{tag}_{d:04.1f}bps", st, cal, wins, 248, .208, idrow="X1")
                report(f"plant_{tag}_{d:04.1f}bps", shrink(items, cal, wins, 248, False, st), cal, wins, 248, .208, select=False, idrow="X1")
    else:
        inst, cal, wins = run.build(mode); perp = mode == "crypto"; ann = inst[0].ann
        items = [(I, I.o, I.h, I.l, I.c) for I in inst]
        st = engine(items, cal, wins, ann, perp, ckpt=D / f"xs_{mode}.pkl")
        report(mode, st, cal, wins, ann, .312 if perp else .208)
        report(mode, shrink(items, cal, wins, ann, perp, st), cal, wins, ann, .312 if perp else .208, select=False)
