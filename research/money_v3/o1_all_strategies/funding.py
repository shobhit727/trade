"""funding_arb (crypto, two legs): long spot + short perp on daily bars; return on 2 units of capital. Same walk-forward."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
from numba import njit
HERE = Path(__file__).parent; ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(ROOT)]
import run
from research.money_v1.crypto_data import load, _panel

@njit(cache=True)
def sig(rate, basis, mn, ein, eout):
    out = np.zeros(len(rate), np.int8); on = 0
    for t in range(len(rate)):
        if basis[t] == basis[t]:
            if not on:
                if rate[t] <= 0.005 and rate[t] >= mn and basis[t] >= ein: on = 1
            elif basis[t] <= eout or rate[t] <= 0: on = 0
        else: on = 0
        out[t] = on
    return out

if __name__ == "__main__":
    inst, cal, wins = run.build("crypto"); D = load(); spot, _ = _panel("spot_1d.parquet")
    rng = np.random.default_rng(7); N = 60; U = rng.random((N, 3))
    S = np.c_[np.exp(np.log(1e-5) + U[:, 0] * np.log(100)), -5 + 35 * U[:, 1], -10 + 20 * U[:, 2]]; S[0] = (1e-4, 5.0, 1.5)
    Z = (S - S.min(0)) / (S.max(0) - S.min(0)); NB = np.argsort(((Z[:, None] - Z[None]) ** 2).sum(-1), axis=1)[:, :7]
    W = len(wins); daily = {b: np.zeros(len(cal)) for b in range(3)}; cnt = np.zeros(len(cal))
    cands = [[[] for _ in range(W)] for _ in range(4)]; nevals = 0
    for I in inst:
        if I.sym not in spot.columns: continue
        d = pd.DatetimeIndex(I.dates); s = spot[I.sym].reindex(d).values; p = I.c
        basis = (p / s - 1) * 1e4; basis[~(np.abs(basis) < 2000)] = np.nan      # >20% apart = not the same asset
        ok = basis == basis
        fund = D.funding[I.sym].reindex(d).fillna(0).values
        pr = np.r_[0, p[1:] / p[:-1] - 1]; sr = np.r_[0, s[1:] / s[:-1] - 1]
        x = np.nan_to_num(sr - pr + fund); x[~(ok & np.r_[False, ok[:-1]])] = 0; x[np.abs(x) > 0.2] = 0; x[np.r_[False, np.diff(d.values) > np.timedelta64(3, 'D')]] = 0
        cost = I.cost + 15e-4
        P = np.array([sig(fund / 3, basis, *q) for q in S])
        pl = np.c_[np.zeros(N), P[:, :-1]]; ch = np.abs(np.diff(np.c_[np.zeros(N), pl], axis=1))
        nets = (pl * x - ch * cost) / 2
        ent = np.c_[np.zeros(N), (np.diff(P.astype(int), axis=1) == 1)]
        B = run.bounds(I, wins); ci = cal.get_indexer(d); used = False
        for w, (i0, a, b, el) in enumerate(B):
            if not el or ok[i0:a].sum() < 300: continue
            tr = nets[:, i0:a]; sd = tr.std(1); sh = np.where(sd > 1e-9, tr.mean(1) / np.maximum(sd, 1e-9) * np.sqrt(365), 0)
            ne = ent[:, i0:a].sum(1); sm = np.where(ne >= 5, np.median(sh[NB], axis=1), -np.inf)
            best = int(np.argmax(sm)); r = int(rng.integers(1, N)); nevals += N
            picks = (best if np.isfinite(sm[best]) else -1, 0, r)
            scores = (sm[best], sh[0] if ne[0] >= 5 else -np.inf, sh[r] if ne[r] >= 5 else -np.inf)
            cnt[ci[a:b]] += 1
            for bk, (k, sc) in enumerate(zip(picks, scores)):
                if k < 0: continue
                q = np.zeros(len(p)); q[a:b] = P[k, a - 1:b - 1]
                rr = ((q * x - np.abs(np.diff(np.r_[0, q])) * cost) / 2)[a:b]; rr[-1] -= q[b - 1] * cost / 2
                daily[bk][ci[a:b]] += rr
                if np.isfinite(sc):
                    cands[bk][w].append((sc, I.sym, ci[a:b], rr))
                    if bk == 0:
                        r2 = ((q * x - 2 * np.abs(np.diff(np.r_[0, q])) * cost) / 2)[a:b]; r2[-1] -= q[b - 1] * cost
                        cands[3][w].append((sc, I.sym, ci[a:b], r2))
    import report
    m = cnt > 0
    print("funding_arb evaluations", nevals)
    for bk, name in enumerate(("optimised", "default", "random")):
        allp = pd.Series(daily[bk][m] / cnt[m], index=cal[m])
        top = np.zeros(len(cal))
        for w in range(W):
            for sc, sym, idx, rr in sorted(cands[bk][w], key=lambda t: -t[0])[:20]: top[idx] += rr / 20
        print(f"{name:9s} all-symbol avg:", report.line(allp, "crypto")); print(f"{name:9s} top20:", report.line(pd.Series(top[m], index=cal[m]), "crypto"))
    for bk, nm in ((0, "daily.csv"), (3, "")):
        top = np.zeros(len(cal))
        for w in range(W):
            for sc, sym, idx, rr in sorted(cands[bk][w], key=lambda t: -t[0])[:20]: top[idx] += rr / 20
        x = pd.Series(top[m], index=cal[m])
        if nm: (x * report.CAP).rename("pnl_rs").rename_axis("date").to_csv(HERE / nm)
        else: print("optimised top20 x2 cost:", report.line(x, "crypto"))
    y = x.groupby(x.index.year).sum() * 100; print("x2 yearly %", y.round(2).to_dict())
