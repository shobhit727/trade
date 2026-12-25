import sys, warnings, gc; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from lib import *
from combo import subsets

p = Panel(24)
keep = np.nanmin(np.where(p.live, p.rank, np.nan), axis=0) <= 150
def sub(a): return a
C1 = p.lag(p.C)                                   # last close known at bar start
ret = lambda k: C1 / p.lag(C1, k) - 1
r1 = ret(1)
vol = roll(r1, 30, "std", 15)
uni = {n: (p.rank <= n) & p.live for n in (10, 30, 60, 150)}
F = p.lag(p.F)
fund = {k: roll(F, k, "mean", 1) for k in (1, 3, 7)}
do = sys.argv[1:] or "C02 C03 C16 C20 C11".split()

if "C02" in do:
    tbr = p.lag((p.tb / np.where(p.qv > 0, p.qv, np.nan)).astype(np.float32))
    q = p.lag(p.qv)
    sig = {"mom1": r1, "mom3": ret(3), "mom7": ret(7), "mom14": ret(14), "mom30": ret(30), "mom90": ret(90),
           "carry": -fund[3], "lowvol": -vol, "lowmax": -roll(r1, 14, "max"), "volsurge": roll(q, 3) / roll(q, 30),
           "taker": roll(tbr, 3), "nearhigh": C1 / roll(C1, 60, "max"), "size": roll(q, 30), "skew": -roll(r1, 30, "skew")}
    base = {}
    for u in (30, 60, 150):
        for h in (1, 3, 7):
            S = {}
            for n, s in sig.items():
                S[n] = xs(s, uni[u], 0.2, h); S["-" + n] = -S[n]
            D = pd.DataFrame({n: fast(p, W) for n, W in S.items()})
            tr = D[(D.index >= TRAIN[0]) & (D.index < TRAIN[1])]
            ts = tr.apply(lambda x: tstat(x.to_numpy()))
            # sign of each signal chosen on train, then all 2^14 blends
            chosen = [n if ts[n] >= ts["-" + n] else "-" + n for n in sig]
            names, nsub = subsets(D[chosen])
            W = sum(S[n] for n in names) / len(names)
            Wall = sum(S[n] for n in chosen) / len(chosen)
            base[f"u{u}h{h}_" + "+".join(names)] = W.astype(np.float32)
            base[f"u{u}h{h}_allsigned"] = Wall.astype(np.float32)
    select(p, "C02", {k: (lambda W=W: W) for k, W in base.items()}, "u60h3_allsigned", note="signs+subset of 14 signals chosen on train (16k blends x 9 grids)")
    del base, S; gc.collect()

if "C03" in do:
    mom = {0: None, 3: ret(3), 7: ret(7), 30: ret(30)}
    V = {}
    for fk, f in fund.items():
        for mk, m in mom.items():
            for q_ in (0.1, 0.2, 0.3):
                for u in (30, 60, 150):
                    for h in (1, 3, 7):
                        def fn(f=f, m=m, q_=q_, u=u, h=h):
                            W = xs(-f, uni[u], q_)
                            if m is not None:   # drop shorts that are rising, longs that are falling
                                W = np.where(((W < 0) & (m > 0)) | ((W > 0) & (m < 0)), 0, W).astype(np.float32)
                            return smooth(W, h)
                        V[f"f{fk}m{mk}q{q_}u{u}h{h}"] = fn
    select(p, "C03", V, "f3m7q0.2u60h3", note="2025-26 carry seen by v1")

if "C16" in do:
    V = {}
    iv = 0.02 / np.maximum(vol, 0.01)
    looks = {"5": [5], "10": [10], "20": [20], "40": [40], "80": [80], "160": [160], "ens": [10, 20, 40, 80], "ma": None}
    for ln, l in looks.items():
        if l is None:
            sg = sum(np.sign(roll(C1, a) - roll(C1, b)) for a, b in ((5, 20), (10, 50), (20, 100))) / 3
        else:
            sg = sum(np.sign(ret(k)) for k in l) / len(l)
        for u in (10, 30, 50):
            uu = (p.rank <= u) & p.live
            for h in (1, 3, 7):
                for cap in ("iv", "eq"):
                    def fn(sg=sg, uu=uu, h=h, cap=cap, u=u):
                        W = np.where(uu, np.nan_to_num(sg) * (np.nan_to_num(iv) / u if cap == "iv" else 1.0 / u), 0).astype(np.float32)
                        g = np.abs(W).sum(1, keepdims=True); W /= np.maximum(g, 1)
                        return every(W, h)
                    V[f"{ln}_u{u}h{h}{cap}"] = fn
    select(p, "C16", V, "ens_u50h1iv")

if "C20" in do:
    j = [p.j["BTCUSDT"], p.j["ETHUSDT"]]
    V = {}
    def mk(sig, js):
        W = np.zeros_like(p.R)
        for k in js: W[:, k] = np.nan_to_num(sig[:, k]) / len(js)
        return W
    for js, jn in (([j[0]], "BTC"), (j, "BTCETH")):
        for a in (1, 3, 5, 10, 15, 20, 30, 50):
            for b in (20, 30, 50, 80, 100, 150, 200):
                if a < b:
                    V[f"{jn}_ma{a}_{b}"] = lambda a=a, b=b, js=js: mk((roll(C1, a, mp=a) > roll(C1, b, mp=b)).astype(np.float32), js)
        for n in (10, 20, 40, 55, 100):
            for m in (5, 10, 20):
                def fn(n=n, m=m, js=js):
                    hi = roll(p.lag(C1), n, "max", n); lo = roll(p.lag(C1), m, "min", m)
                    st = np.where(C1 > hi, 1.0, np.where(C1 < lo, 0.0, np.nan))
                    return mk(pd.DataFrame(st).ffill().to_numpy(np.float32), js)
                V[f"{jn}_don{n}_{m}"] = fn
        V[f"{jn}_hold"] = lambda js=js: mk(np.ones_like(p.R), js)
    p.cost[:, j] = 15e-4                                  # spot taker + spread
    Fk = p.F[:, j].copy(); p.F[:, j] = 0                  # spot: no funding
    select(p, "C20", V, "BTC_ma5_50", overlay=False, note="spot-only long/cash; no-offset column is the legal tax for VDA", seen="v1")
    p.F[:, j] = Fk

if "C11" in do:
    lc = np.log(np.where(p.live, C1, np.nan))
    def pairs(top, look, ze, zx, beta, mincorr):
        cols = np.flatnonzero(np.nanmin(np.where(p.live, p.rank, np.nan), axis=0) <= top)
        A = pd.DataFrame(lc[:, cols])
        rk = p.rank[:, cols] <= top
        rets = A.diff()
        W = np.zeros_like(p.R); used = 0
        sumw = np.zeros((len(p.t), len(cols)), np.float32)
        nopen = np.zeros(len(p.t), np.float32)
        for a in range(len(cols) - 1):
            both = rk[:, a + 1:] & rk[:, a:a + 1]
            act = np.flatnonzero(both.sum(0) > 120)
            if not len(act): continue
            bs = a + 1 + act
            x = A[a].to_numpy()[:, None]; Y = A.iloc[:, bs].to_numpy()
            corr = rets.iloc[:, bs].rolling(90, min_periods=60).corr(rets[a]).to_numpy()
            if beta:
                rb = rets.iloc[:, bs].rolling(90, min_periods=60)
                bet = np.clip(np.nan_to_num(corr * rets[a].rolling(90, min_periods=60).std().to_numpy()[:, None] / rb.std().to_numpy(), nan=1), 0.3, 3)
            else:
                bet = 1.0
            sp = pd.DataFrame(x - bet * Y)
            z = ((sp - sp.rolling(look).mean()) / sp.rolling(look).std()).to_numpy()
            st = np.full(z.shape, np.nan, np.float32)
            st[(z > ze) & (corr > mincorr)] = -1; st[(z < -ze) & (corr > mincorr)] = 1
            st[(np.abs(z) < zx) | (np.abs(z) > 4.5) | ~both[:, act] | ~np.isfinite(z)] = 0
            st = pd.DataFrame(st).ffill().fillna(0).to_numpy(np.float32)
            b_ = np.broadcast_to(bet, z.shape) if beta else 1.0
            sumw[:, a] += st.sum(1); sumw[:, bs] -= (st * b_ / 1).astype(np.float32)
            nopen += np.abs(st).sum(1); used += len(bs)
        W[:, cols] = sumw / np.maximum(nopen, 10)[:, None] / 2   # gross <= 1 (beta=1)
        return W
    V = {f"top{t}L{l}z{ze}x{zx}b{int(b)}c{c}": (lambda t=t, l=l, ze=ze, zx=zx, b=b, c=c: pairs(t, l, ze, zx, b, c))
         for t in (20,) for l in (10, 20, 40, 90) for ze in (1.5, 2.0, 2.5) for zx in (0.0, 0.75) for b in (False, True) for c in (0.5, 0.75)}
    cache = {}
    def memo(k, f): 
        def g():
            if k not in cache: cache[k] = f()
            return cache[k]
        return g
    select(p, "C11", {k: memo(k, f) for k, f in V.items()}, "top20L20z2.0x0.0b0c0.5")
