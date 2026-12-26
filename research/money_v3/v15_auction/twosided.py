"""Provide liquidity to the opening auction on both sides: sell stocks opening above their expected price, buy those opening below, equal rupees, out at the close. F&O stocks only (no circuit locks).
Expected open = previous close x (1 + median F&O-stock gap that morning), which the exchange shows live as the indicative price. Chosen on 2010-21; 2022-26 printed for the rule chosen."""
import sys, numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore"); sys.path.insert(0, ".")
P = pd.read_pickle("data/nse_full/panel.pkl"); o, h, l, c, v = (P[k].to_numpy(np.float32) for k in ("open", "high", "low", "close", "value")); cal = P["close"].index; fo = np.load("data/events/fomem.npy").astype(bool); C = 21e5
pc = np.vstack([np.full((1, c.shape[1]), np.nan), c[:-1]]); gap = o / pc - 1; gap = np.where(fo & (np.abs(gap) < .15), gap, np.nan); rel = gap - np.nanmedian(gap, axis=1, keepdims=True); oc = c / o - 1; sig = pd.DataFrame(np.where(fo, oc, np.nan)).rolling(60, min_periods=30).std().shift(1).to_numpy(); z = rel / sig; r1 = pd.DataFrame(c / pc - 1).shift(1).to_numpy()
i0, i1, i2 = (int(cal.searchsorted(a)) for a in ("2010-11", "2022", "2027")); mk = np.nanmedian(np.where(fo, oc, np.nan), axis=1)
def run(lo, hi, K, a, b, side="both", slip=5, cont=None, gross=2.):
    out = np.zeros(b - a); bps = []
    for n, t in enumerate(range(a, b)):
        ok = np.isfinite(z[t]) & np.isfinite(oc[t]) & (np.abs(z[t]) > lo) & (np.abs(z[t]) < hi)
        if cont is not None: ok &= (np.sign(r1[t]) == np.sign(rel[t])) == cont
        S = np.nonzero(ok & (rel[t] > 0))[0]; L = np.nonzero(ok & (rel[t] < 0))[0]; S = S[np.argsort(-z[t, S])][:K]; L = L[np.argsort(z[t, L])][:K]
        if side == "both": k = min(len(S), len(L)); S, L = S[:k], L[:k]
        if side == "short": L = L[:0]
        if side == "long": S = S[:0]
        w = C * gross / (2 * K); e = np.r_[-oc[t, S], oc[t, L]]; bps += list(e); out[n] = (w * (e - .00035 - slip / 1e4) - 47).sum()                        # auction entry: no spread paid; slip is the exit
    s = pd.Series(out, cal[a:b]); return s, np.mean(bps) * 1e4 if bps else 0, len(bps)
f = lambda s: f"{s.sum()/len(s)*248/1e5:6.2f} t{s.mean()/max(s.std(),1e-9)*len(s)**.5:5.1f}"; Q = []
for lo, hi in ((.5, 9), (1, 9), (1.5, 9), (.5, 1.5)):
    for K in (5, 15):
        for sd in ("both", "short", "long"):
            for ct in (None, True, False): s, g, n = run(lo, hi, K, i0, i1, sd, 5, ct); Q.append((s.mean() / s.std(), lo, hi, K, sd, ct, g, n, f(s)))
Q.sort(key=lambda q: -q[0]); print("TRAIN 2010-21 at 5 bps exit slippage, L/yr pre-tax on 2x gross:"); [print(" ", *q[1:6], f"gross {q[6]:.0f} bps n {q[7]} | {q[8]}") for q in Q[:6]]; print("  worst", *Q[-1][1:6], Q[-1][8])
_, lo, hi, K, sd, ct, *_ = Q[0]; print("CHOSEN on 2022-26:", lo, hi, K, sd, ct)
for sl in (0, 5, 10): s, g, n = run(lo, hi, K, i1, min(i2, len(cal)), sd, sl, ct); print(f"  slip {sl}: gross {g:.0f} bps n {n} |", " | ".join(f(q) for q in (s, s["2022":"2024"], s["2025":])))
