"""Every variation at once: side x distance x entry days x richness filter x legs (both/call/put/with-trend/against-trend) x wings x daily-mark stop,
per coin, under nested walk-forward (exhaustive search, pick = best MEDIAN of neighbours on training data) against default and random picks."""
import sys, itertools
import numpy as np, pandas as pd
sys.path.insert(0, "."); sys.path.insert(0, "research/money_v3/o4_crypto_options")
import run
from run import D, DAY, MS, KS, FEE, CAP, SFEE, SLIP, HALFTICK, CAPITAL, fo_tax, stats
RS = (0, .8, 1.0, 1.2, 1.5); LEGS = ("both", "call", "put", "with", "against"); WINGS = (0, 1.0, 2.0); STOPS = (0, 1.0, 3.0); SIDES = (-1, 1)
MASKS = [tuple(k for i, k in enumerate(KS) if m >> i & 1) for m in range(16)]
DIMS = (len(SIDES), len(MS), 16, len(RS), len(LEGS), len(WINGS), len(STOPS))
DEFI = (0, list(MS).index(1.5), MASKS.index((3, 2, 1)), 0, 0, 0, 0)

def arrays(c, book, mkt, costx=1.0):
    px, rv, dl = mkt
    E = [e for e in sorted(book) if pd.Timestamp(e, unit="ms").normalize() in dl]; n = len(E)
    A = np.full((2, len(MS), 4, len(STOPS), len(WINGS), 2, n), np.nan)           # side, M, k, stop, wing, call/put, expiry
    ratio = np.full((4, n), np.nan); trend = np.zeros((4, n)); gap = np.zeros((2, len(MS), 4, len(WINGS), n))   # gap: (-20%, +15%) loss of a short
    for i, e in enumerate(E):
        ST = dl[pd.Timestamp(e, unit="ms").normalize()]; g = book[e]
        calls = sorted(k for t, k in g if t == "call"); puts = sorted(k for t, k in g if t == "put")
        for a, k in enumerate(KS):
            bar = e - k * DAY - 3600000; S = px.get(bar)
            if S is None: continue
            C = {K: g["call", K][bar] for K in calls if bar in g["call", K]}; P = {K: g["put", K][bar] for K in puts if bar in g["put", K]}
            b = [K for K in C if K in P and abs(K - S) < .02 * S]
            if not b: continue
            atm = min(b, key=lambda K: abs(C[K] - P[K])); st = (C[atm] + P[atm]) * S; F = atm + (C[atm] - P[atm]) * S
            ratio[a, i] = st / S / (.8 * rv.get(bar, np.nan) * (k / 365) ** .5); trend[a, i] = np.sign(S - px.get(bar - 7 * DAY, S))
            for m, M in enumerate(MS):
                c_ = [K for K in C if K >= F + M * st]; p_ = [K for K in P if K <= F - M * st]
                if not c_ or not p_: continue
                for h, (typ, K, book_, far) in enumerate((("call", min(c_), C, 1), ("put", max(p_), P, -1))):
                    def path(K):
                        prem = book_[K] * S; pay = max(far * (ST - K), 0); marks = [prem]; last = prem
                        for j in range(k - 1, 0, -1):
                            v = g[typ, K].get(e - j * DAY - 3600000); sj = px.get(e - j * DAY - 3600000, S)
                            last = v * sj if v is not None else max(last, far * (sj - K)); marks.append(last)
                        return marks + [pay]
                    def trade(q, mk, K, j):                                      # q=+1 long/-1 short, closed at mark j
                        prem, x = mk[0], mk[j]; final = j == len(mk) - 1
                        c0 = min(FEE * S, CAP * prem) + max(SLIP * prem, HALFTICK * S)
                        c1 = min(SFEE * ST, CAP * x) if final else min(FEE * S, CAP * x) + max(SLIP * x, HALFTICK * S)
                        return (q * (x - prem) - (c0 + c1) * costx) / S
                    base = path(K)
                    for w, W in enumerate(WINGS):
                        legs = [(1, base, K)]
                        if W:
                            far_ = [x for x in book_ if far * (x - K) >= W * st]
                            if not far_: continue
                            Kw = min(far_, key=lambda x: far * x); legs.append((-1, path(Kw), Kw))
                        sh = S * (.8 if far < 0 else 1.15)
                        gap[0 if far < 0 else 1, m, a, w, i] += (max(far * (sh - K), 0) - (max(far * (sh - legs[-1][2]), 0) if W else 0)) / S
                        credit = sum(s_ * mk[0] for s_, mk, _ in legs)
                        for x, side in enumerate(SIDES):
                            for z, stop in enumerate(STOPS):
                                j = len(base) - 1
                                if stop:                                          # exit at first 08:00 mark where the package loses stop x its premium
                                    for jj in range(1, len(base) - 1):
                                        if side * sum(s_ * (mk[jj] - mk[0]) for s_, mk, _ in legs) <= -stop * abs(credit): j = jj; break
                                A[x, m, a, z, w, h, i] = sum(trade(side * s_, mk, K_, j) for s_, mk, K_ in legs)
    return pd.DatetimeIndex([pd.Timestamp(e, unit="ms").normalize() for e in E]), A, ratio, trend, gap

def matrix(A, ratio, trend):
    """configs (DIMS) x expiries, float32, NaN = no trade."""
    n = A.shape[-1]; X = np.full(DIMS + (n,), np.nan, np.float32)
    Z = np.nan_to_num(A); have = ~np.isnan(A[:, :, :, :, :, 0]) & ~np.isnan(A[:, :, :, :, :, 1])   # side,M,k,stop,wing,expiry
    for l, leg in enumerate(LEGS):
        if leg == "both": uc, up = 1.0, 1.0
        elif leg == "call": uc, up = 1.0, 0.0
        elif leg == "put": uc, up = 0.0, 1.0
        else:
            t = trend if leg == "with" else -trend; uc, up = (t <= 0)[:, None, None, :] * 1.0, (t >= 0)[:, None, None, :] * 1.0   # with: uptrend -> put only
        V = Z[:, :, :, :, :, 0] * uc + Z[:, :, :, :, :, 1] * up
        for r, R in enumerate(RS):
            ok = have & (~(ratio < R) if R else True)[..., None, None, :] if R else have
            Vr = np.where(ok, V, 0)
            for mk, ks in enumerate(MASKS):
                if not ks: continue
                ii = [KS.index(k) for k in ks]; s = Vr[:, :, ii].sum(2) / len(ks); anyk = ok[:, :, ii].any(2)   # side,M,stop,wing,expiry
                X[:, :, mk, r, l] = np.where(anyk, s, np.nan).transpose(0, 1, 3, 2, 4)
    return X

def robust(score):
    """median of a config and its neighbours: one step in M, filter, wing, stop; one entry day toggled; each other legs choice."""
    def step(ax, d):
        y = np.roll(score, d, ax); i = [slice(None)] * 7; i[ax] = 0 if d > 0 else -1; y[tuple(i)] = np.nan; return y
    N = [score] + [step(ax, d) for ax in (1, 3, 5, 6) for d in (1, -1)]
    N += [np.take(score, [m ^ (1 << b) for m in range(16)], axis=2) for b in range(4)] + [np.roll(score, s, 4) for s in range(1, 5)]
    R = np.nanmedian(np.stack(N), axis=0); R[np.isnan(score)] = np.nan; return R

def name(j):
    s, m, mk, r, l, w, z = j
    return f"{'sell' if s == 0 else 'buy'} {MS[m]}x E-{MASKS[mk]} rich>={RS[r]} {LEGS[l]} wing{WINGS[w]} stop{STOPS[z]}"

def size(j, gap, ratio, sel):
    """notional/capital so a -20% or +15% gap on every night of the training window costs <= 15% (short side; long risks only premium)."""
    s, m, mk, r, l, w, z = j; ks = MASKS[mk]
    if s == 1: return 1.0
    tot = []
    for side in ((1,) if LEGS[l] == "call" else (0,) if LEGS[l] == "put" else (0, 1)):   # 0 = put shock, 1 = call shock
        g = sum(np.where(ratio[KS.index(k)][sel] < RS[r], 0, gap[side, m, KS.index(k), w][sel]) for k in ks) / len(ks); tot.append(g.max(initial=0))
    return min(.15 / max(max(tot), 1e-9), 4.0)

if __name__ == "__main__":
    rng = np.random.default_rng(7); cuts = pd.date_range("2021-07-01", "2027-01-01", freq="6MS"); keep = {}
    mk = {c: run.market(c) for c in ("BTC", "ETH")}; bk = {c: run.load(c) for c in mk}
    for c in mk:
        weeks, A, ratio, trend, gap = arrays(c, bk[c], mk[c]); X = matrix(A, ratio, trend)
        X2 = matrix(arrays(c, bk[c], mk[c], 2.0)[1], ratio, trend)
        opt, opt2, dft, lev, rnd, picks = [], [], [], [], [], []
        flat = X.reshape(-1, len(weeks)); valid = np.flatnonzero((~np.isnan(flat)).any(1)); draws = rng.choice(valid, (13, 500))
        for q, (a, b) in enumerate(zip(cuts[:-1], cuts[1:])):
            tr = np.asarray(weeks < a - pd.Timedelta(days=7)); te = np.asarray((weeks >= a) & (weeks < b))
            if not te.any(): continue
            T = flat[:, tr]; cnt = (~np.isnan(T)).sum(1); Z = np.nan_to_num(T); m = Z.mean(1); s = Z.std(1, ddof=1)
            sc = np.where((cnt >= 26) & (s > 0), m / np.where(s > 0, s, 1) * 52 ** .5, np.nan).reshape(DIMS)
            R = robust(sc); j = np.unravel_index(np.nanargmax(R), DIMS); picks.append((str(a.date()), name(j), round(float(R[j]), 2)))
            opt.append(pd.Series(np.nan_to_num(X[j][te]), weeks[te])); opt2.append(pd.Series(np.nan_to_num(X2[j][te]), weeks[te]))
            dft.append(pd.Series(np.nan_to_num(X[DEFI][te]), weeks[te]))
            L = size(j, gap, ratio, tr); lev.append(pd.Series(L, weeks[te])); rnd.append(np.nan_to_num(flat[draws[q]][:, te]))
        o, o2, d, L = (pd.concat(v) for v in (opt, opt2, dft, lev)); r = np.concatenate(rnd, 1) * 1e4
        rm = r.mean(1); rt = rm / (r.std(1, ddof=1) + 1e-9) * r.shape[1] ** .5
        p = o * L * CAPITAL; yr = p.groupby(p.index.year).sum(); y = len(o) / 52
        print(f"== {c}: {len(valid)} configs with trades, walk-forward {o.index[0].date()}..{o.index[-1].date()}")
        print(" optimised", stats(o), "x2 costs", stats(o2), "\n default  ", stats(d))
        print(f" random: median bps {np.median(rm):.1f} median t {np.median(rt):.2f} share with t>2 {np.mean(rt > 2):.2f}; optimised beats {np.mean(rm < o.mean() * 1e4):.0%}")
        print(" optimised Rs/yr", round(p.sum() / y), "after 31.2%", round((p.sum() - sum(fo_tax(yr))) / y), "avg size x", round(float(L.mean()), 2), "years", {int(k): int(v) for k, v in yr.items()})
        for x in picks: print("   ", x)
        keep[c] = dict(o=o, L=L, d=d, p=p)
        W = np.nan_to_num(flat); full = (~np.isnan(flat)).sum(1); ok = full >= 150
        t = np.where(ok, W.mean(1) / (W.std(1, ddof=1) + 1e-12) * len(weeks) ** .5, -99).reshape(DIMS)
        print(" IN-SAMPLE (description, not results): configs t>3:", int((t > 3).sum()), "of", int(ok.reshape(DIMS).sum()), "| sell", int((t[0] > 3).sum()), "buy", int((t[1] > 3).sum()))
        print("  best sell:", name(np.unravel_index(t[0].argmax(), (1,) + DIMS[1:])), round(float(t[0].max()), 2), "| best buy:", name((1,) + np.unravel_index(t[1].argmax(), DIMS[1:])), round(float(t[1].max()), 2))
        for ax, lab, vals in ((4, "legs", LEGS), (5, "wing", WINGS), (6, "stop", STOPS), (3, "rich", RS)):   # one change from the frozen rule
            out = []
            for i, v in enumerate(vals):
                j = list(DEFI); j[ax] = i; x = pd.Series(np.nan_to_num(X[tuple(j)]), weeks); out.append(f"{v}: {stats(x).get('bps')}/{stats(x).get('t')}")
            print("  default with", lab, "bps/t ->", "; ".join(out))
    pd.to_pickle(keep, f"{D}/wf.pkl")
