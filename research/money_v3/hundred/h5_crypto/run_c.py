"""C01 residual, C09 premium, C15 breakout, C17 maker, C18 grid, C10 lead-lag 1m. All rule-based."""
import sys, warnings, gc; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from numba import njit
from lib import *
from run_b_eval import evaluate, days
do = sys.argv[1:] or "C01 C09 C15 C17 C18 C10".split()

if "C01" in do:
    V = {}
    for step in (24,):
        p = Panel(step)
        C1 = p.lag(p.C); r = C1 / p.lag(C1) - 1
        b = r[:, p.j["BTCUSDT"]][:, None]
        for L in (30, 90):
            beta = np.clip(np.nan_to_num(roll(r * b, L) - roll(r, L) * roll(np.broadcast_to(b, r.shape), L)) / np.maximum(roll(np.broadcast_to(b * b, r.shape), L) - roll(np.broadcast_to(b, r.shape), L) ** 2, 1e-8), 0, 3)
            res = r - p.lag(beta) * b
            sd = roll(res, L, "std")
            for k in (1, 3, 7, 14, 30):
                s = roll(res, k, "sum", 1) / np.maximum(sd * np.sqrt(k), 1e-4)
                for u in (30, 60, 150):
                    uu = (p.rank <= u) & p.live
                    for q in (0.1, 0.3):
                        for h in (1, 3, 7):
                            for sgn, nm in ((1, "mom"), (-1, "rev")):
                                V[f"{nm}L{L}k{k}u{u}q{q}h{h}"] = lambda s=s, uu=uu, q=q, h=h, sgn=sgn: xs(sgn * s, uu, q, h)
    select(p, "C01", V, "revL90k3u60q0.3h3")
    del p, V; gc.collect()

def premium_matrix(p):
    M = np.full((len(p.t), len(p.syms)), np.nan, np.float32)
    for f in (X / "premium").glob("*.parquet"):
        if f.stem in p.j:
            d = pd.read_parquet(f).drop_duplicates("ts").set_index("ts").c
            M[:, p.j[f.stem]] = d.resample(f"{p.step}h").last().reindex(p.t).to_numpy()
    return p.lag(M)

if "C09" in do:
    V = {}
    p = Panel(4)
    pm = premium_matrix(p)
    for sm in (1, 6, 18):
        s = roll(pm, sm, "mean", 1)
        for u in (30, 150):
            uu = (p.rank <= u) & p.live
            for q in (0.1, 0.2):
                for h in (1, 6, 18, 42):
                    V[f"xs_s{sm}u{u}q{q}h{h}"] = lambda s=s, uu=uu, q=q, h=h: xs(-s, uu, q, h)
    for L in (42, 180):
        z = (pm - roll(pm, L)) / roll(pm, L, "std")
        for ze in (2, 3, 4):
            for h in (1, 6, 18):
                for u in (30, 150):
                    def fn(z=z, ze=ze, h=h, u=u):
                        W = np.where((p.rank <= u) & p.live, np.where(z > ze, -1.0, np.where(z < -ze, 1.0, 0.0)), 0).astype(np.float32)
                        W = smooth(W, h); g = np.abs(W).sum(1, keepdims=True); return W / np.maximum(g, 10)
                    V[f"ts_L{L}z{ze}h{h}u{u}"] = fn
    select(p, "C09", V, "xs_s6u30q0.2h6")
    del p, pm, V; gc.collect()

if "C15" in do:
    p = Panel(4, top=60)
    C1 = p.lag(p.C); r = C1 / p.lag(C1) - 1; vol = roll(r, 180, "std", 60)
    @njit
    def trail(C, up, dn, atr, k, ex_lo, ex_hi):
        T, m = C.shape
        out = np.zeros((T, m), np.float32)
        for j in range(m):
            pos = 0; best = 0.0
            for i in range(T):
                c = C[i, j]
                if not np.isfinite(c): pos = 0; continue
                if pos == 1:
                    best = max(best, c)
                    if c < best * (1 - k * atr[i, j]) or c < ex_lo[i, j]: pos = 0
                elif pos == -1:
                    best = min(best, c)
                    if c > best * (1 + k * atr[i, j]) or c > ex_hi[i, j]: pos = 0
                if pos == 0:
                    if c > up[i, j]: pos = 1; best = c
                    elif c < dn[i, j]: pos = -1; best = c
                out[i, j] = pos
        return out
    C64 = C1.astype(np.float64); V = {}
    for N_ in (30, 60, 120, 330):
        up = roll(p.lag(C1), N_, "max", N_).astype(np.float64); dn = roll(p.lag(C1), N_, "min", N_).astype(np.float64)
        for k in (2.0, 4.0, 8.0, 16.0):
            for xn in (0, 4):
                ex_lo = roll(p.lag(C1), N_ // xn, "min", N_ // xn).astype(np.float64) if xn else np.full(up.shape, -np.inf)
                ex_hi = roll(p.lag(C1), N_ // xn, "max", N_ // xn).astype(np.float64) if xn else np.full(up.shape, np.inf)
                sg = trail(C64, up, dn, vol.astype(np.float64), k, ex_lo, ex_hi)
                for u in (20, 50):
                    def fn(sg=sg, u=u):
                        W = np.where(p.rank <= u, sg * np.minimum(0.01 / np.nan_to_num(vol, nan=1.0), 3) / u, 0).astype(np.float32)
                        W /= np.maximum(np.abs(W).sum(1, keepdims=True), 1)
                        return every(W, 6)            # resize once a day
                    V[f"n{N_}k{int(k)}x{xn}u{u}"] = fn
    select(p, "C15", V, "n120k4x0u50")
    del p, V, C64; gc.collect()

if "C17" in do or "C18" in do:
    O, C, F = (raw(k) for k in ("O", "C", "F")); H = raw("H"); L = low()
    tf = tradfi_mask()
    dq = np.nansum(raw("qv")[: len(TIMES) // 24 * 24].reshape(-1, 24, len(SYMS)), 1)
    liq = pd.DataFrame(dq).replace(0, np.nan).rolling(30, min_periods=15).median().shift(1)
    rank = liq.rank(axis=1, ascending=False).to_numpy(np.float32)
    keep = np.flatnonzero((np.nanmin(rank, axis=0) <= 300) & ~tf)
    O, C, F, H, L = (np.ascontiguousarray(a[:, keep]) for a in (O, C, F, H, L)); gc.collect()
    rank = np.repeat(rank[:, keep], 24, axis=0)[: len(O)]
    rk = np.where(np.isfinite(rank), rank, 9999).astype(np.float32)
    sig = pd.DataFrame(C).ffill(limit=2).pct_change(fill_method=None).rolling(168, min_periods=72).std().to_numpy(np.float32)

if "C17" in do:
    @njit
    def maker(O, H, L, C, F, rk, sig, lo, hi, d, h, side, K, through, xcost, acc, costacc):
        T, m = O.shape
        busy = np.zeros(K, np.int64); held = np.zeros(m, np.int64)
        trades = np.zeros((600000, 4)); nt = 0
        np.random.seed(1); perm = np.random.permutation(m)
        for i in range(200, T - h - 1):
            start = (i * 7919) % m
            for jj in range(m):
                j = perm[(start + jj) % m]
                if rk[i, j] < lo or rk[i, j] > hi or held[j] > i: continue
                c = C[i - 1, j]; s = sig[i - 1, j]
                if not (np.isfinite(c) and np.isfinite(s) and np.isfinite(O[i, j]) and np.isfinite(L[i, j])): continue
                for sd in (1, -1):
                    if side != 0 and sd != side: continue
                    lim = c * (1 - sd * d * s)
                    fill = (L[i, j] < lim * (1 - through)) if sd == 1 else (H[i, j] > lim * (1 + through))
                    if not fill: continue
                    slot = -1
                    for k in range(K):
                        if busy[k] <= i: slot = k; break
                    if slot < 0 or nt >= len(trades): break
                    ent = min(lim, O[i, j]) if sd == 1 else max(lim, O[i, j])
                    size = 1.0 / K
                    prev = ent; tot = 0.0; last = i
                    for u in range(i, i + h):
                        nxt = O[u + 1, j]
                        if not np.isfinite(nxt): nxt = C[u, j] * (1 - sd * 0.02) if np.isfinite(C[u, j]) else prev * (1 - sd * 0.02)
                        g = sd * size * (nxt - prev) / ent - sd * size * F[u, j]
                        acc[u] += g; tot += g; prev = nxt; last = u
                        if not np.isfinite(O[u + 1, j]): break
                    fee = size * (2.4e-4 + xcost)
                    acc[i] -= size * 2.4e-4; acc[last] -= size * xcost
                    costacc[i] += fee
                    busy[slot] = last + 1; held[j] = last + 1
                    trades[nt, 0] = last; trades[nt, 1] = tot - fee; trades[nt, 2] = fee; trades[nt, 3] = size; nt += 1
                    break
        return trades[:nt]
    def go(lo, hi, d, h, side, through=1e-4, xm=1.0):
        acc = np.zeros(len(O)); cost = np.zeros(len(O))
        x = (8.9e-4 if hi <= 50 else 13.9e-4) * xm
        tr = maker(O, H, L, C, F, rk, sig, lo, hi, d, h, side, 20, through, x, acc, cost)
        dd = acc[: len(days) * 24].reshape(-1, 24).sum(1)
        return dd, pd.DataFrame({"day": TIMES[tr[:, 0].astype(int)].normalize(), "pnl": tr[:, 1], "cost": tr[:, 2], "notional": tr[:, 3]})
    V = {}
    for lo, hi in ((0, 20), (0, 50), (0, 150), (100, 300)):
        for d in (1.0, 2.0, 3.0, 5.0, 8.0):
            for h in (1, 4, 12, 24, 72):
                for side in (1, -1, 0):
                    V[f"r{lo}-{hi}d{d}h{h}s{side}"] = go(lo, hi, d, h, side)
    evaluate("C17", V, "r0-50d3.0h4s0", note="filled only if price trades 1bp through; exit taker")
    q = pd.read_csv(HERE / "variants/C17.csv"); v = q.loc[q.t_tr.idxmax()].v
    a, b = v[1:].split("d"); lo, hi = map(int, a.split("-")); d, rest = b.split("h"); h, side = rest.split("s")
    for th, xm in ((1e-3, 1), (3e-3, 1), (1e-4, 3)):
        dd, t = go(lo, hi, float(d), int(h), int(side), th, xm); s = pd.Series(dd, index=days); s = s[s.index >= TEST[0]]
        print("C17 stress through", th, "exitcost x", xm, "pre", round(s.sum() / (len(s) / 365.25) * CAP), "t", round(tstat(s.to_numpy()), 2))

if "C18" in do:
    @njit
    def grid(o, h, l, c, g, K, span, cap, fee_m, fee_t, acc, costacc):
        """inventory grid around EMA of past closes; limit fills need trade-through; units closed one spacing in profit
        (maker) or all flushed at next open (taker) when price leaves the grid; halted/delisted: 2% haircut."""
        T = len(o); ema = 0.0; started = False; pos = 0; ent = np.zeros(K + 1); last = 0.0; unit = cap / K; sgn = 0; cool = 0
        al = 2.0 / (span + 1)
        for i in range(1, T):
            if not (np.isfinite(o[i]) and np.isfinite(c[i - 1])):
                if pos: acc[i] -= unit * pos * 0.02; pos = 0
                started = False; continue
            ema = c[i - 1] if not started else ema + al * (c[i - 1] - ema); started = True
            if pos: acc[i] += sgn * unit * pos * (o[i] - last) / last
            px = o[i]
            if pos and sgn * (px - ema) / ema < -(K + 1) * g:
                acc[i] -= unit * pos * fee_t; costacc[i] += unit * pos * fee_t; pos = 0; cool = i + span // 4
            while pos:
                tp = ent[pos - 1] * (1 + sgn * g)
                if (sgn == 1 and h[i] > tp * 1.0001) or (sgn == -1 and l[i] < tp * 0.9999):
                    fill = max(tp, o[i]) if sgn == 1 else min(tp, o[i])
                    acc[i] += sgn * unit * (fill - px) / px - unit * fee_m; costacc[i] += unit * fee_m; pos -= 1
                else: break
            held_before = pos
            if held_before: acc[i] += sgn * unit * held_before * (c[i] - px) / px      # old units, open to close
            if i >= cool:
                for sd in (1, -1):
                    if pos and sd != sgn: continue
                    while pos < K:
                        lvl = ema * (1 - sd * g * (pos + 1))
                        if (sd == 1 and l[i] < lvl * 0.9999) or (sd == -1 and h[i] > lvl * 1.0001):
                            fill = min(lvl, o[i]) if sd == 1 else max(lvl, o[i])
                            sgn = sd; ent[pos] = fill; pos += 1
                            acc[i] += sd * unit * (c[i] - fill) / fill - unit * fee_m; costacc[i] += unit * fee_m   # new unit, fill to close
                        else: break
                    if pos: break
            last = c[i]
    def pack(acc, cost, mult):
        return acc, pd.DataFrame({"day": days, "pnl": acc, "cost": cost, "notional": cost / (2.4e-4 * mult)})
    def run1h(lo, hi, g, K, span, mult=1.0):
        acc = np.zeros(len(O)); cost = np.zeros(len(O))
        for j in range(O.shape[1]):
            m = (rk[:, j] >= lo) & (rk[:, j] <= hi)
            if m.sum() < 500: continue
            grid(np.where(m, O[:, j], np.nan).astype(np.float64), H[:, j].astype(np.float64), L[:, j].astype(np.float64),
                 C[:, j].astype(np.float64), g, K, span, 1.0 / 40, 2.4e-4 * mult, 13.9e-4 * mult, acc, cost)
        n = len(days) * 24
        return pack(acc[:n].reshape(-1, 24).sum(1), cost[:n].reshape(-1, 24).sum(1), mult)
    M1 = {}
    for f in sorted((X / "m1").glob("*.parquet")):
        d = pd.read_parquet(f).drop_duplicates("ts").set_index("ts").reindex(pd.date_range("2022-01-01", "2026-11-30 23:59", freq="min"))
        M1[f.stem] = tuple(d[k].to_numpy(np.float64) for k in "ohlc")
    mdays = pd.date_range("2022-01-01", "2026-11-30", freq="D")
    def run1m(g, K, span, mult=1.0):
        acc = np.zeros(len(mdays) * 1440); cost = np.zeros(len(acc))
        for s, (o_, h_, l_, c_) in M1.items():
            grid(o_, h_, l_, c_, g, K, span, 1.0 / len(M1), 2.4e-4 * mult, 6.9e-4 * mult, acc, cost)
        d, c = (pd.Series(a.reshape(-1, 1440).sum(1), index=mdays).reindex(days).fillna(0).to_numpy() for a in (acc, cost))
        return pack(d, c, mult)
    V = {}; args = {}
    for lo, hi in ((50, 150), (100, 300), (0, 50)):
        for g in (0.01, 0.02, 0.04, 0.08):
            for K in (3, 6):
                for span in (24, 168, 720):
                    k = f"h_r{lo}-{hi}g{g}K{K}s{span}"; args[k] = (run1h, (lo, hi, g, K, span)); V[k] = run1h(lo, hi, g, K, span)
    for g in (0.001, 0.0025, 0.005, 0.01, 0.02):
        for K in (3, 6):
            for span in (60, 240, 1440):
                k = f"m_g{g}K{K}s{span}"; args[k] = (run1m, (g, K, span)); V[k] = run1m(g, K, span)
    evaluate("C18", V, "h_r100-300g0.02K6s168", note="trade-through fills; no queue/ADL model")
    q = pd.read_csv(HERE / "variants/C18.csv"); v = q.loc[q.t_tr.idxmax()].v
    fn, a = args[v]; dd, t = fn(*a, mult=3.0); s = pd.Series(dd, index=days); s = s[s.index >= TEST[0]]
    print("C18 stress cost x3 pre", round(s.sum() / (len(s) / 365.25) * CAP), "t", round(tstat(s.to_numpy()), 2))

if "C10" in do:
    idx = pd.date_range("2022-01-01", "2026-11-30 23:59", freq="min"); mdays = pd.date_range("2022-01-01", "2026-11-30", freq="D")
    D = {f.stem: pd.read_parquet(f, columns=["ts", "o", "h", "l", "c"]).drop_duplicates("ts").set_index("ts").reindex(idx) for f in sorted((X / "m1").glob("*.parquet"))}
    alts = [s for s in D if s not in ("BTCUSDT", "ETHUSDT")]
    AO, AH, AL, AC = (np.stack([D[s][k].to_numpy(np.float64) for s in alts], 1) for k in "ohlc")
    @njit
    def ll(sigv, AO, AH, AL, AC, h, sd, mode, fee, acc, costacc):
        T, m = AO.shape; tr = np.zeros((2000000, 4)); n = 0; busy = 0
        for i in range(1, T - h - 2):
            s = sigv[i]
            if s == 0 or busy > i: continue
            d = s * sd
            for j in range(m):
                e = i + 1; px = AO[e, j]
                if not np.isfinite(px) or not np.isfinite(AO[e + h, j]) or not np.isfinite(AC[i, j]): continue
                if mode == 1:   # maker at signal close, only on trade-through in next minute
                    px = AC[i, j]
                    if not ((d > 0 and AL[e, j] < px * 0.9999) or (d < 0 and AH[e, j] > px * 1.0001)): continue
                    f_in = 2.4e-4
                else: f_in = fee
                g = d * (AO[e + h, j] / px - 1) / m
                c = (f_in + fee) / m
                acc[e] += g - c; costacc[e] += c
                if n < len(tr): tr[n, 0] = e; tr[n, 1] = g - c; tr[n, 2] = c; tr[n, 3] = 1.0 / m; n += 1
            busy = i + h
        return tr[:n]
    SIG = {}
    for lead in ("BTCUSDT", "ETHUSDT"):
        lc = D[lead].c
        for w in (1, 5, 15, 60):
            r = lc / lc.shift(w) - 1; sd_ = r.rolling(1440 * 3, min_periods=1440).std().shift(1)
            for z in (2, 3, 5, 8):
                SIG[(lead, w, z)] = np.nan_to_num(np.where(r > z * sd_, 1.0, np.where(r < -z * sd_, -1.0, 0.0)))
    del D; gc.collect()
    def go(key, h, sd, mode, mult=1.0, lag=0):
        acc = np.zeros(len(idx)); cost = np.zeros(len(idx))
        sv = SIG[key]
        if lag: sv = np.r_[np.zeros(lag), sv[:-lag]]
        tr = ll(sv, AO, AH, AL, AC, h, sd, mode, 8.9e-4 * mult, acc, cost)
        d = pd.Series(acc.reshape(-1, 1440).sum(1), index=mdays).reindex(days).fillna(0).to_numpy()
        return d, pd.DataFrame({"day": idx[tr[:, 0].astype(int)].normalize(), "pnl": tr[:, 1], "cost": tr[:, 2], "notional": tr[:, 3]})
    V = {}; keys = {}
    for key in SIG:
        for h in (1, 5, 15, 60, 240):
            for sd in (1, -1):
                for mode in (0, 1):
                    v = f"{key[0][:3]}w{key[1]}z{key[2]}h{h}{'follow' if sd > 0 else 'fade'}{'maker' if mode else 'taker'}"
                    keys[v] = (key, h, sd, mode); V[v] = go(*keys[v])
    evaluate("C10", V, "BTCw5z3h15followtaker", note="1m, 14 liquid alts; 2022-2024 train")
    q = pd.read_csv(HERE / "variants/C10.csv"); v = q.loc[q.t_tr.idxmax()].v
    for mult, lag in ((3, 0), (1, 1)):
        dd, t = go(*keys[v], mult=mult, lag=lag); s = pd.Series(dd, index=days); s = s[s.index >= TEST[0]]
        print("C10 stress cost x", mult, "lag", lag, "pre", round(s.sum() / (len(s) / 365.25) * CAP), "t", round(tstat(s.to_numpy()), 2))
