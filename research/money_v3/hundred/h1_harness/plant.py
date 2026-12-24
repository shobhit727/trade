"""Positive/negative control: plant drift d*(2s-1) per day, s = close>SMA37 (the in-grid rule meta_strategy), on shuffled real bars; run the o1 grid."""
import sys, time, zlib, math
from pathlib import Path
import numpy as np, pandas as pd
from numba import njit
HERE = Path(__file__).parent; sys.path[:0] = [str(HERE), str(HERE.parents[1] / "o1_all_strategies"), str(HERE.parents[3])]
import run, specs, h, rec
K, NAMES, S, M = h.K, h.NAMES, h.S, h.M
P37 = 37
@njit(cache=True)
def plant(o, hi, lo, c, perm, d):
    n = len(c); O = o.copy(); H = hi.copy(); L = lo.copy(); C = c.copy()
    for t in range(1, n):
        j = perm[t]
        s = 0.0
        if t >= P37:
            m = 0.0
            for i in range(t - P37, t): m += C[i]
            s = 1.0 if C[t - 1] > m / P37 else -1.0
        g = min(max(c[j] / c[j - 1], 0.7), 1.4)
        C[t] = C[t - 1] * (g + d * s); O[t] = C[t - 1] * min(max(o[j] / c[j - 1], 0.7), 1.4)
        H[t] = max(O[t], C[t], C[t - 1] * min(hi[j] / c[j - 1], 1.4)); L[t] = min(O[t], C[t], C[t - 1] * max(lo[j] / c[j - 1], 0.7))
    return O, H, L, C

if __name__ == "__main__":
    inst, cal, wins = run.build("nse")
    pool = [I for I in inst if len(I.c) >= 3500 and I.liq.mean() > .8 and not I.dead]
    pool = pool[:: max(1, len(pool) // 60)][:60]
    SMP = {n: specs.samples(n) for n in NAMES}; NB = np.stack([specs.neighbours(n) + i * K for i, n in enumerate(NAMES)]).reshape(M, -1)
    im = NAMES.index("meta_strategy")
    LV = [0, 1, 2, 5, 10, 20, 40]
    t0 = time.time(); out = []
    for d in LV:
        C = len(cal); acc = {cm: dict(book=np.zeros((len(pool), C)), rb=np.zeros((len(pool), C)), sc=np.full((len(pool), len(wins)), -np.inf), rsc=None,
                                      pl=np.zeros((len(pool), S)), rl=np.zeros((len(pool), S)), oracle=np.zeros(C), ocnt=np.zeros(C), ew=np.zeros(C),
                                      z=[], bt=[], hit=[]) for cm in (1, 0)}
        ic = []; hold = []; sig = []
        for ii, I in enumerate(pool):
            n = len(I.c); rng = np.random.default_rng(zlib.crc32(I.sym.encode()))
            perm = np.r_[0, rng.permutation(np.arange(1, n))]
            o, hi, lo, c = plant(I.o, I.h, I.l, I.c, perm, d / 1e4)
            sma = pd.Series(c).rolling(P37).mean().values; s = (c > sma).astype(np.int8)
            ret = np.r_[0.0, c[1:] / c[:-1] - 1]; x = np.where(s[:-1] > 0, 1.0, -1.0); ic.append(np.corrcoef(x[P37:], ret[1:][P37:])[0, 1]); sig.append(ret.std())
            ent = ((s[1:] == 1) & (s[:-1] == 0)).sum(); hold.append(s.sum() / max(ent, 1))
            ix = cal.get_indexer(I.dates); B = run.bounds(I, wins)
            P = np.zeros((M, n), np.int8)
            m = np.nan_to_num(I.m, nan=1.0)
            for q, name in enumerate(NAMES):
                kern, ps = specs.CAT[name][0], specs.CAT[name][1]
                for k in range(K if ps else 1): P[q * K + k] = kern(o, hi, lo, c, I.v, m, SMP[name][k])
                if not ps: P[q * K + 1:(q + 1) * K] = P[q * K]
            P = np.maximum(P, 0)
            rk = np.array([np.random.default_rng(zlib.crc32(f"{I.sym}|{nm}".encode())).integers(1, K) for nm in NAMES]) + np.arange(S) * K
            mask = np.zeros(n, bool)
            for _, a, b, ok in B:
                if ok: mask[a:b] = True
            idx = np.flatnonzero(mask); N = len(idx)
            gross = ret[idx]; Fg = np.fft.rfft(gross)
            for cm, A in acc.items():
                R = h.acct(o, hi, lo, c, P, I.bc, I.sc, 0.0, float(cm), np.zeros(n), False, 0, False)
                Rb = R.astype(np.float64)
                c1 = np.zeros((M, n + 1)); np.cumsum(Rb, axis=1, out=c1[:, 1:]); c2 = np.zeros((M, n + 1)); np.cumsum(Rb * Rb, axis=1, out=c2[:, 1:])
                e = np.zeros((M, n + 1)); e[:, 2:] = (P[:, 1:] > P[:, :-1]); np.cumsum(e, axis=1, out=e)
                stitched = np.zeros((S, n), np.int8); rst = np.zeros((S, n), np.int8)
                for w, (i0, a, b, ok) in enumerate(B):
                    if not ok: continue
                    mu = (c1[:, a] - c1[:, i0]) / (a - i0); var = (c2[:, a] - c2[:, i0]) / (a - i0) - mu * mu
                    sh = np.where(var > 1e-14, mu / np.sqrt(np.maximum(var, 1e-14)) * math.sqrt(248), 0.0)
                    sm = np.where(e[:, a] - e[:, i0] >= 5, np.median(sh[NB], axis=1), -np.inf)
                    ch = sm.reshape(S, K).argmax(1) + np.arange(S) * K
                    good = np.isfinite(sm[ch])
                    stitched[good, a - 1:b - 1] = P[ch[good], a - 1:b - 1]; rst[:, a - 1:b - 1] = P[rk, a - 1:b - 1]
                    best = int(np.argmax(sm))
                    for key, row, sc in (("book", best, sm[best]), ("rb", int(rk[rng.integers(S)]), 0)):
                        if key == "book" and not np.isfinite(sc): continue
                        q = np.zeros((1, n), np.int8); q[0, a - 1:b - 1] = P[row, a - 1:b - 1]
                        r = h.acct(o, hi, lo, c, q, I.bc, I.sc, 0.0, float(cm), np.zeros(n), False, 0, False)[0, a:b]
                        if q[0, b - 2]: r[-1] -= I.sc[b - 1] * cm
                        A[key][ii, ix[a:b]] = r
                    A["sc"][ii, w] = sm[best]
                SR = h.acct(o, hi, lo, c, stitched, I.bc, I.sc, 0.0, float(cm), np.zeros(n), False, 0, False)[:, idx]
                RR = h.acct(o, hi, lo, c, rst, I.bc, I.sc, 0.0, float(cm), np.zeros(n), False, 0, False)[:, idx]
                bh = h.acct(o, hi, lo, c, np.ones((1, n), np.int8), I.bc, I.sc, 0.0, float(cm), np.zeros(n), False, 0, False)[0, idx]
                A["pl"][ii] = SR.mean(1) * 248; A["rl"][ii] = RR.mean(1) * 248
                pos = stitched[:, idx - 1].astype(float)
                cc = np.fft.irfft(np.conj(np.fft.rfft(pos, axis=1)) * Fg, N, axis=1); q = cc[:, 1:].std(1)
                A["z"].append(np.where(q > 1e-12, (cc[:, 0] - cc[:, 1:].mean(1)) / np.maximum(q, 1e-12), np.nan))
                D = SR - bh; sd = D.std(1); A["bt"].append(np.where(sd > 0, D.mean(1) / np.maximum(sd, 1e-12) * math.sqrt(N), np.nan))
                A["oracle"][ix[idx]] += R[im * K][idx]  # placeholder replaced below
                A["ocnt"][ix[idx]] += 1; A["ew"][ix[idx]] += bh
                A["oracle"][ix[idx]] -= R[im * K][idx]
                orc = h.acct(o, hi, lo, c, s[None, :], I.bc, I.sc, 0.0, float(cm), np.zeros(n), False, 0, False)[0, idx]
                A["oracle"][ix[idx]] += orc
                # share of selected picks that track the planted signal
                A["hit"].append(np.mean([np.corrcoef(pos[q], s[idx - 1])[0, 1] > .5 if pos[q].std() > 0 else False for q in range(S)]))
        for cm, A in acc.items():
            live = A["ocnt"] > 0; ann = lambda v: v[live].mean() * 248 * 21; tt = lambda v: v[live].mean() / v[live].std() * math.sqrt(live.sum())
            order = np.argsort(-A["sc"], axis=0)[:20]
            def book(key):
                tot = np.zeros(C)
                for w, (tr, a, b) in enumerate(wins):
                    m_ = (cal >= a) & (cal < b); sel = [i for i in order[:, w] if np.isfinite(A["sc"][i, w])]
                    tot[m_] = A[key][sel][:, m_].sum(0) / 20
                return tot
            bk, rb = book("book"), book("rb")
            allbest = A["book"].sum(0) / np.maximum(A["ocnt"], 1); oracle = A["oracle"] / np.maximum(A["ocnt"], 1); ew = A["ew"] / np.maximum(A["ocnt"], 1)
            z = np.concatenate(A["z"]); bt = np.concatenate(A["bt"]); ok = np.isfinite(z) & np.isfinite(bt)
            p = np.array([max(.5 * math.erfc(a / 2 ** .5), .5 * math.erfc(b / 2 ** .5)) for a, b in zip(z[ok], bt[ok])])
            ps = np.sort(p); w_ = np.flatnonzero(ps <= .05 * np.arange(1, len(ps) + 1) / len(ps)); bhn = 0 if not len(w_) else int(w_[-1]) + 1
            pn = np.array([.5 * math.erfc(a / 2 ** .5) for a in z[ok]]); ps = np.sort(pn); w_ = np.flatnonzero(ps <= .05 * np.arange(1, len(ps) + 1) / len(ps)); bhz = 0 if not len(w_) else int(w_[-1]) + 1
            od = (A["pl"] - A["rl"]).mean(1)                    # per instrument opt-rnd, ann
            row = dict(id="H02" if d else "H03", variant=f"plant_{d:02d}bps_cost{cm}", n_variants=M, t_test=round(tt(bk), 2),
                       net_bps=d, Rs_per_yr_on_21L_pre_tax=round(ann(bk) * 1e5), x2cost_Rs="", verdict="found" if tt(bk) > 3 else "not found",
                       note=f"IC {np.mean(ic):.3f}; bps/trade {d*np.mean(hold):.0f}; oracle Rs {ann(oracle)*1e5:.0f} t {tt(oracle):.1f}; EW hold Rs {ann(ew)*1e5:.0f}; random book Rs {ann(rb)*1e5:.0f} t {tt(rb):.1f}; "
                            f"all-60 best Rs {ann(allbest)*1e5:.0f} t {tt(allbest):.1f}; opt-rnd {od.mean()*100:.2f}%/yr t {od.mean()/od.std()*len(od)**.5:.1f}; "
                            f"pairs {ok.sum()} null-raw {(pn<.05).sum()} null-BH {bhz} both-BH {bhn}; picks tracking signal {np.mean(A['hit']):.2f}")
            out.append(row); rec.rec([row]); print(row["variant"], row["t_test"], row["Rs_per_yr_on_21L_pre_tax"], row["note"], flush=True)
        print(d, f"{time.time() - t0:.0f}s", flush=True)
