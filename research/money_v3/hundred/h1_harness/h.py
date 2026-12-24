"""Grid re-run with harness variants. python h.py {nse|crypto} [step]. 1 process."""
import sys, pickle, time, zlib
from pathlib import Path
import numpy as np, pandas as pd
from numba import njit
HERE = Path(__file__).parent; O1 = HERE.parents[1] / "o1_all_strategies"; ROOT = HERE.parents[3]
sys.path[:0] = [str(O1), str(ROOT)]
import run, specs
K = specs.N; NAMES = run.NAMES; S = len(NAMES); M = S * K

@njit(cache=True)
def acct(f, h, l, c, P, bc, sc, dead, cm, x, perp, lag, short):
    """P [M,n] targets. NSE: target P[t-1-lag] filled at f[t]. short: allow -1 (gross long/short)."""
    m, n = P.shape; R = np.zeros((m, n), np.float32)
    for i in range(m):
        held = 0
        for t in range(1, n):
            j = t - 1 - lag
            j = min(max(j, 0), n - 1)
            want = int(P[i, j])
            if not perp and not short and want < 0: want = 0
            if perp:
                R[i, t] = max(want * x[t] - abs(want - held) * bc[j] * cm, -1.0); held = want; continue
            if want != held and h[t] == l[t]: want = held
            was = held != 0 or want != 0
            if want == held:
                r = held * (c[t] / c[t - 1] - 1)
            else:
                r = held * (f[t] / c[t - 1] - 1) + want * (c[t] / f[t] - 1)
                if want > held: r -= bc[j] * cm * (want - held)
                else: r -= sc[j] * cm * (held - want)
            held = want
            if dead > 0 and t == n - 1 and was: r = (1 + r) * (1 - dead) - 1
            R[i, t] = r
    return R

@njit(cache=True)
def wstats(R, Q, idx):
    """prefix sum / sum of squares / entry count at the boundary bars idx only."""
    m, n = R.shape; nb = len(idx); c1 = np.zeros((m, nb)); c2 = np.zeros((m, nb)); ce = np.zeros((m, nb))
    for i in range(m):
        a = 0.0; b = 0.0; e = 0.0; j = 0
        while j < nb and idx[j] == 0: j += 1
        for t in range(n):
            v = R[i, t]; a += v; b += v * v
            if t > 0 and Q[i, t] != 0 and Q[i, t] != Q[i, t - 1]: e += 1
            while j < nb and idx[j] == t + 1:
                c1[i, j] = a; c2[i, j] = b; ce[i, j] = e; j += 1
    return c1, c2, ce

# accounting variants: name -> (fill, lag, costmult, slipbps override, dead, short)
ACC = {"base": ("open", 0, 1, None, .5, False), "cost0": ("open", 0, 0, None, .5, False), "charges_only": ("open", 0, 1, 0, .5, False),
       "cost_half": ("open", 0, .5, None, .5, False), "leak_-1d": ("open", -1, 1, None, .5, False), "delay_+1d": ("open", 1, 1, None, .5, False),
       "fill_sameclose": ("close", 0, 1, None, .5, False), "fill_ohlc4": ("ohlc4", 0, 1, None, .5, False), "fill_nextclose": ("nclose", 0, 1, None, .5, False),
       "dead0": ("open", 0, 1, None, 0., False), "dead100": ("open", 0, 1, None, 1., False), "longshort": ("open", 0, 1, None, .5, True),
       "longshort_cost0": ("open", 0, 0, None, .5, True)}
CRYPTO_ACC = ("base", "cost0", "cost_half", "leak_-1d", "delay_+1d", "longshort")
# selection variants (on base accounting): (train_years(0=all), test_months, score, mintrades, min_test_bars)
SEL = {"base": (4, 12, "nb", 5, 20), "peak": (4, 12, "peak", 5, 20), "meanret": (4, 12, "mean", 5, 20), "mintr1": (4, 12, "nb", 1, 20),
       "mintr20": (4, 12, "nb", 20, 20), "train2": (2, 12, "nb", 5, 20), "train8": (8, 12, "nb", 5, 20), "trainall": (0, 12, "nb", 5, 20),
       "test6m": (4, 6, "nb", 5, 20), "test24m": (4, 24, "nb", 5, 20), "no_window_lookahead": (4, 12, "nb", 5, 1)}
POOL = ("base", "cost0")

def windows(mkt, ty, tm):
    if mkt == "nse":
        starts = pd.date_range("2010-01-01", "2026-12-01", freq=f"{tm}MS")
        return [(pd.Timestamp("2000-01-01") if ty == 0 else s - pd.DateOffset(years=ty), s, s + pd.DateOffset(months=tm)) for s in starts]
    starts = pd.date_range("2021-07-01", "2026-11-01", freq=f"{max(tm // 2, 1)}MS")     # crypto: half the NSE lengths (base 18m/6m)
    off = None if ty == 0 else pd.DateOffset(months=int(ty * 4.5))
    return [(pd.Timestamp("2000-01-01") if ty == 0 else s - off, s, s + pd.DateOffset(months=max(tm // 2, 1))) for s in starts]

if __name__ == "__main__":
    mkt = sys.argv[1]; step = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    inst, cal, _ = run.build(mkt); inst = inst[::step]; N = len(inst); C = len(cal); ann = inst[0].ann
    SMP = {n: specs.samples(n) for n in NAMES}; NB = np.stack([specs.neighbours(n) + i * K for i, n in enumerate(NAMES)]).reshape(M, -1)
    acc = list(ACC) if mkt == "nse" else list(CRYPTO_ACC)
    V = [("acc", a) for a in acc] + [("sel", s) for s in SEL if s != "base"]
    W = {s: windows(mkt, v[0], v[1]) for s, v in SEL.items()}
    BK = ("opt", "def", "rnd")
    pooled = {v[1]: np.zeros((3, S, 2)) for v in V}                  # sum of daily r, count, per strategy
    pr = {v[1]: np.zeros((3, N, C), np.float16) for v in V}; pe = {v[1]: np.zeros((3, N, C), np.int8) for v in V}
    psc = {v[1]: np.full((3, N, len(W[v[1] if v[0] == "sel" else "base"])), -np.inf, np.float32) for v in V}
    PORT = {a: np.zeros((M, C)) for a in POOL}; PCNT = np.zeros(C)
    SCORES = {a: np.full((N, M, len(W["base"])), np.nan, np.float16) for a in POOL}
    t0 = time.time()
    for ii, I in enumerate(inst):
        n = len(I.c); ix = cal.get_indexer(I.dates)
        perp = mkt == "crypto"
        sym = I.sym
        wb = {s: run.bounds(I, W[s]) for s in SEL}
        for s, v in SEL.items():
            if v[4] != 20:
                wb[s] = [(i, j, k, j - i >= I.min_train and k - j >= v[4] and j > 0 and bool(I.liq[j - 1]) and (np.datetime64(W[s][q][1]) - I.dates[j - 1]) <= np.timedelta64(10, "D")) for q, (i, j, k, _) in enumerate(wb[s])]
        if not any(b[3] for s in SEL for b in wb[s]): continue
        P = np.zeros((M, n), np.int8)
        for s, name in enumerate(NAMES):
            kern, ps = specs.CAT[name][0], specs.CAT[name][1]
            for k in range(K if ps else 1): P[s * K + k] = kern(I.o, I.h, I.l, I.c, I.v, I.m, SMP[name][k])
            if not ps: P[s * K + 1:(s + 1) * K] = P[s * K]
        Plong = P if perp else np.maximum(P, 0)
        rk = np.array([np.random.default_rng(zlib.crc32(f"{sym}|{nm}".encode())).integers(1, K) for nm in NAMES])
        BIDX = np.unique(np.array([v for sn in SEL for bb in wb[sn] for v in bb[:3]], dtype=np.int64)); POS = {int(v): j for j, v in enumerate(BIDX)}
        x = I.x if perp else np.zeros(n)
        fills = {} if perp else {"open": I.o, "close": np.r_[I.c[0], I.c[:-1]], "ohlc4": (I.o + I.h + I.l + I.c) / 4, "nclose": I.c}
        slip0 = None
        if not perp:
            med = None
            slip0 = run.side_cost(0)
        def params(a):
            fl, lag, cm, slip, dead, short = ACC[a]
            bc, sc = I.bc, I.sc
            if slip == 0: bc, sc = np.full(n, slip0[0]), np.full(n, slip0[1])
            return (I.o if perp else fills[fl]), bc, sc, (dead if I.dead else 0.0), cm, lag, short
        def A(a, Q):
            f, bc, sc, dead, cm, lag, short = params(a)
            return acct(f, I.h, I.l, I.c, Q, bc, sc, dead, float(cm), x, perp, lag, short)
        def evaluate(vn, a, R, Q, c1, c2, ce, c1m, sel):
            ty, tm, how, mintr, _ = SEL[sel]; B = wb[sel]
            for w, (i0, a_, b, ok) in enumerate(B):
                if not ok: continue
                L = a_ - i0; q0, q1 = POS[i0], POS[a_]
                m = (c1[:, q1] - c1[:, q0]) / L; var = (c2[:, q1] - c2[:, q0]) / L - m * m
                sh = np.where(var > 1e-14, m / np.sqrt(np.maximum(var, 1e-14)) * np.sqrt(ann), 0.0)
                tr = ce[:, q1] - ce[:, q0]
                raw = m * ann if how == "mean" else sh
                sm = raw if how == "peak" else np.median(raw[NB], axis=1)
                sm = np.where(tr >= mintr, sm, -np.inf)
                ch = sm.reshape(S, K).argmax(1) + np.arange(S) * K
                chs = sm[ch]
                if a in POOL and vn == a: SCORES[a][ii, :, w] = np.where(tr >= mintr, sh, np.nan)
                dflt = np.arange(S) * K; rnd = dflt + rk
                for bk, rows, scr, valid in ((0, ch, chs, np.isfinite(chs)), (1, dflt, np.where(tr[dflt] >= 5, sh[dflt], -np.inf), np.ones(S, bool)), (2, rnd, np.where(tr[rnd] >= 5, sh[rnd], -np.inf), np.ones(S, bool))):
                    pooled[vn][bk, :, 0] += np.where(valid, R[rows, a_:b].sum(1), 0); pooled[vn][bk, :, 1] += b - a_
                    best = int(np.argmax(scr))
                    if not np.isfinite(scr[best]): continue
                    q = np.zeros((1, n), np.int8); q[0, a_ - 1:b - 1] = Q[rows[best], a_ - 1:b - 1]
                    r = A(a, q)[0, a_:b]; f, bc, sc, dead, cm, lag, short = params(a)
                    last = q[0, b - 2] if perp or short else max(q[0, b - 2], 0)
                    if last != 0: r[-1] -= sc[b - 1] * cm
                    pr[vn][bk, ii, ix[a_:b]] = r
                    pe[vn][bk, ii, ix[a_:b]] = q[0, a_ - 1:b - 1] if perp or short else np.maximum(q[0, a_ - 1:b - 1], 0)
                    psc[vn][bk, ii, w] = scr[best]
        for a in acc:
            R = A(a, P); short = ACC[a][5]
            Q = P if (perp or short) else Plong
            c1, c2, ce = wstats(R, Q, BIDX)
            evaluate(a, a, R, P, c1, c2, ce, None, "base")
            if a in POOL:
                el = np.zeros(n, bool)
                for _, a_, b, ok in wb["base"]:
                    if ok: el[a_:b] = True
                PORT[a][:, ix] += R * el
                if a == "base":
                    PCNT[ix] += el
            if a == "base":
                for sel in SEL:
                    if sel != "base": evaluate(sel, "base", R, P, c1, c2, ce, None, sel)
        # training scores for windows need the 4y history before 2010 only; done above
        if ii % 50 == 0: print(ii, N, f"{time.time() - t0:.0f}s", flush=True)
    pickle.dump(dict(cal=cal, syms=[i.sym for i in inst], step=step, pooled=pooled, pr=pr, pe=pe, psc=psc, PORT={a: PORT[a].astype(np.float32) for a in POOL}, PCNT=PCNT,
                     SCORES=SCORES, W=W), open(HERE / "data" / f"grid_{mkt}.pkl", "wb"), protocol=5)
    print("done", time.time() - t0)
