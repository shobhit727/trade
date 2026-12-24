"""Same planted data, but pooled / shrunk parameter selection (does pooling lower the detectable edge?)."""
import math, zlib, time
import numpy as np, pandas as pd
import plant, h, rec, run, specs
K, NAMES, S, M = h.K, h.NAMES, h.S, h.M
inst, cal, wins = run.build("nse")
pool = [I for I in inst if len(I.c) >= 3500 and I.liq.mean() > .8 and not I.dead]; pool = pool[:: max(1, len(pool) // 60)][:60]
SMP = {n: specs.samples(n) for n in NAMES}; NB = np.stack([specs.neighbours(n) + i * K for i, n in enumerate(NAMES)]).reshape(M, -1)
N, C, W = len(pool), len(cal), len(wins); t0 = time.time()
for d in (0, 1, 2, 5, 10, 20):
    Ps, Os, Bs = [], [], []; Sc = np.full((N, M, W), np.nan, np.float32)
    for ii, I in enumerate(pool):
        n = len(I.c); rng = np.random.default_rng(zlib.crc32(I.sym.encode())); perm = np.r_[0, rng.permutation(np.arange(1, n))]
        o, hi, lo, c = plant.plant(I.o, I.h, I.l, I.c, perm, d / 1e4); m = np.nan_to_num(I.m, nan=1.0); B = run.bounds(I, wins)
        P = np.zeros((M, n), np.int8)
        for q, name in enumerate(NAMES):
            kern, ps = specs.CAT[name][0], specs.CAT[name][1]
            for k in range(K if ps else 1): P[q * K + k] = kern(o, hi, lo, c, I.v, m, SMP[name][k])
            if not ps: P[q * K + 1:(q + 1) * K] = P[q * K]
        P = np.maximum(P, 0); R = h.acct(o, hi, lo, c, P, I.bc, I.sc, 0.0, 1.0, np.zeros(n), False, 0, False)
        idx = np.unique(np.array([v for b in B for v in b[:3]])); pos = {int(v): j for j, v in enumerate(idx)}; c1, c2, ce = h.wstats(R, P, idx)
        for w, (i0, a, b, ok) in enumerate(B):
            if not ok: continue
            x, y = pos[i0], pos[a]; L = a - i0; mu = (c1[:, y] - c1[:, x]) / L; var = (c2[:, y] - c2[:, x]) / L - mu * mu
            Sc[ii, :, w] = np.where(ce[:, y] - ce[:, x] >= 5, np.where(var > 1e-14, mu / np.sqrt(np.maximum(var, 1e-14)) * math.sqrt(248), 0), np.nan)
        Ps.append(P); Os.append((o, hi, lo, c)); Bs.append(B)
    for l in (0., .5, 1.):
        tot = np.zeros((N, C)); sc = np.full((N, W), -np.inf); elig = np.zeros((N, W), bool)
        for w in range(W):
            T = Sc[:, :, w]; el = np.array([Bs[i][w][3] for i in range(N)]); fin = np.isfinite(T[el]); cnt = fin.sum(0)
            pooled = np.where(cnt >= .5 * el.sum(), np.where(fin, T[el], 0).sum(0) / np.maximum(cnt, 1), -np.inf)
            for ii in np.flatnonzero(el):
                I = pool[ii]; _, a, b, _ = Bs[ii][w]; z = pooled if l == 0 else T[ii] if l == 1 else l * T[ii] + (1 - l) * pooled
                sm = np.median(np.where(np.isfinite(z), z, -np.inf)[NB], axis=1); r = int(sm.argmax())
                if not np.isfinite(sm[r]): continue
                q = np.zeros((1, len(I.c)), np.int8); q[0, a - 1:b - 1] = Ps[ii][r, a - 1:b - 1]
                y = h.acct(*Os[ii], q, I.bc, I.sc, 0.0, 1.0, np.zeros(len(I.c)), False, 0, False)[0, a:b]
                if q[0, b - 2]: y[-1] -= I.sc[b - 1]
                tot[ii, cal.get_indexer(I.dates[a:b])] = y; elig[ii, w] = True
                sc[ii, w] = sm[r] if l > 0 else (T[ii, r] if np.isfinite(T[ii, r]) else -1e9)
        order = np.argsort(-sc, axis=0, kind="stable")
        for top in (20, 60):
            bk = np.zeros(C); test = np.zeros(C, bool)
            for w, (_, a, b) in enumerate(wins):
                m_ = (cal >= a) & (cal < b); sel = [i for i in order[:, w] if np.isfinite(sc[i, w])][:top]; bk[m_] = tot[sel][:, m_].sum(0) / top; test[m_] = True
            x = bk[test]; t = x.mean() / x.std() * len(x) ** .5
            r = dict(id="H17", variant=f"plant_{d:02d}bps_ownweight{l:.1f}_top{top}", n_variants=M, t_test=round(t, 2), net_bps=d, Rs_per_yr_on_21L_pre_tax=round(x.mean() * 248 * 21e5), verdict="found" if t > 3 else "not found", note="planted data, cost x1; 0=pooled params")
            rec.rec([r]); print(r["variant"], r["t_test"], r["Rs_per_yr_on_21L_pre_tax"], flush=True)
    print(d, f"{time.time() - t0:.0f}s", flush=True)
