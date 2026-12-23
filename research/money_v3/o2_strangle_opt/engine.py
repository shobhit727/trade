"""Vectorised strangle-book evaluator on data/o2/arr.npz. Unit = index notional per tranche."""
import numpy as np
from research.money_v3.o2_strangle_opt.build import MG, WG, NM, NW, IDX
Z = dict(np.load("data/o2/arr.npz")); days = Z.pop("days"); D = len(days)
idx, off, EXP, DAY = Z["idx"].astype(int), Z["off"].astype(int), Z["exp"], Z["day"]
year = days.astype("datetime64[Y]").astype(int) + 1970
def di(s): return int(np.searchsorted(days, np.datetime64(s)))
MOVES = (-.10, -.07, -.05, -.03, .02, .03, .05, .07)
HCOST = 3.6e-4                                    # futures per side: statutory + brokerage + 1 bp slip
WCH = [None, None, 0, 1, 2, 3, 4]; RAT = [.5, 1, 1, 2]
TP = [None, None, .5, .7, .8, .9]; SL = [None, None, 1, 1.5, 2, 3, 5]; THR = [None, None, 0, .0025, .005, .01]
VMAX = [None, None, 18, 22, 28, 35]; VPMIN = [0, 0, .1, .2, .3]; RMIN = [None, None, .8, 1.0, 1.2]
HF = [0, 0, .25, .5, 1]; HB = [0, .1, .2]
NAMES = ["call_dist", "put_dist", "call_wing", "put_wing", "call_ratio", "put_ratio", "d4", "d3", "d2", "d1"] + ["w_" + s for s in IDX] + ["tp", "stop", "threat", "k_rich", "k_vix", "rv_win", "vix_max", "vixpct_min", "rich_min", "hedge", "band"]
ND = len(NAMES)
def pick(u, l): return l[min(int(u * len(l)), len(l) - 1)]
def decode(x):
    x = np.asarray(x); w = lambda u: float(np.clip(u * 1.4 - .4, 0, 1))
    v = [float(pick(x[0], MG)), float(pick(x[1], MG)), pick(x[2], WCH), pick(x[3], WCH), pick(x[4], RAT), pick(x[5], RAT), *[w(u) for u in x[6:15]],
         pick(x[15], TP), pick(x[16], SL), pick(x[17], THR), float(-1 + 3 * x[18]), float(-1.5 + 3 * x[19]), pick(x[20], [0, 1, 2]), pick(x[21], VMAX), pick(x[22], VPMIN), pick(x[23], RMIN), pick(x[24], HF), pick(x[25], HB)]
    return dict(zip(NAMES, v))
def v6(offs=(3, 2), sensex=1.0):
    p = dict(zip(NAMES, [1.5, 1.5, None, None, 1, 1] + [float(k in offs) for k in (4, 3, 2, 1)] + [1, 0, sensex, 0, 0] + [None, None, None, 0, 0, 1, None, 0, None, 0, 0]))
    return p
def available(end):
    """indices with >= 40 expiries of history before day index `end`"""
    return [len(np.unique(EXP[(idx == i) & (EXP < end)])) >= 40 for i in range(5)]
def run(p, a, b, cost=1.0, moves=MOVES, rows_out=False):
    """trades whose expiry day index is in [a, b). Returns daily pnl, worst gap loss per night, margin per night (all per unit), trade count."""
    iw = np.array([p["w_" + s] for s in IDX]); dw = np.array([0, p["d1"], p["d2"], p["d3"], p["d4"]])
    w = iw[idx] * dw[off]; r = np.flatnonzero((w > 0) & (EXP >= a) & (EXP < b) & ((idx != 0) | (EXP >= di("2019-02-11"))))
    ci = int(round((p["call_dist"] - .7) * 10)); pi = NM + int(round((p["put_dist"] - .7) * 10))
    legs = [(ci, -1.0), (pi, -1.0)]
    if p["call_wing"] is not None: legs.append((2 * NM + p["call_wing"], p["call_ratio"]))
    if p["put_wing"] is not None: legs.append((2 * NM + NW + p["put_wing"], p["put_ratio"]))
    K = [Z["K"][l, r] for l, _ in legs]; ok = np.all(np.isfinite(K), axis=0)
    if p["call_wing"] is not None: ok &= K[2] > K[0]
    if p["put_wing"] is not None: ok &= K[-1] < K[1]
    m = np.ones(len(r))
    if len(r):
        rich = Z["rich"][r, p["rv_win"]]; vp = Z["vpct"][r]; vx = Z["vix"][r]
        m = np.clip(1 + p["k_rich"] * (rich - 1.2) + p["k_vix"] * (vp - .5), 0, 2)
        if p["vix_max"]: m = m * (vx <= p["vix_max"])
        m = m * (vp >= p["vixpct_min"])
        if p["rich_min"]: m = m * (rich >= p["rich_min"])
    w = w[r] * m; keep = ok & (w > .02); r, w = r[keep], w[keep]; K = [k[keep] for k in K]
    n = len(r); o = off[r]; t = np.arange(5)
    V = sum(q * Z["V"][l, r] for l, q in legs); S = Z["S"][r]; before = t[None, :] < o[:, None]
    trig = np.zeros((n, 5), bool)
    if p["stop"] is not None or p["tp"] is not None:
        L = -V; C = L[:, :1]; good = C > 0
        if p["stop"] is not None: trig[:, 1:] |= ((L >= (1 + p["stop"]) * C) & good)[:, 1:]
        if p["tp"] is not None: trig[:, 1:] |= ((L <= (1 - p["tp"]) * C) & good)[:, 1:]
    if p["threat"] is not None: trig |= (S > K[0][:, None] * (1 - p["threat"])) | (S < K[1][:, None] * (1 + p["threat"]))
    trig &= before
    x = np.where(trig.any(1), trig.argmax(1), 9)                                    # decided at close x, filled at open x+1
    held = before & (t[None, :] <= x[:, None])
    pnl = np.zeros((n, 5)); pnl[:, 1:] = V[:, 1:] - V[:, :-1]; pnl[t[None, :] > (x + 1)[:, None]] = 0
    ex = np.flatnonzero(x < 9); 
    if len(ex):
        j = x[ex] + 1
        Oc = sum(q * Z["O"][l, r[ex], j] for l, q in legs); EXc = sum(abs(q) * Z["EX"][l, r[ex], j] for l, q in legs)
        pnl[ex, j] = Oc - V[ex, x[ex]] - cost * EXc
    pnl[:, 0] -= cost * sum(abs(q) * Z["EN"][l, r] for l, q in legs)
    if len(legs) > 2:
        itm = cost * sum(q * Z["ITM"][l, r] for l, q in legs[2:]); hold = x == 9; pnl[np.flatnonzero(hold), o[hold]] -= itm[hold]
    h = None
    if p["hedge"]:
        Dl = sum(q * Z["DL"][l, r] for l, q in legs); h = np.where(held & (np.abs(Dl) > p["band"]), -p["hedge"] * Dl, 0.0); Op = Z["Op"][r]
        h1 = np.zeros((n, 5)); h1[:, 1:] = h[:, :-1]; h2 = np.zeros((n, 5)); h2[:, 2:] = h[:, :-2]
        prevS = np.zeros((n, 5)); prevS[:, 1:] = S[:, :-1]
        pnl[:, 1:] += h2[:, 1:] * (Op[:, 1:] - prevS[:, 1:]) + h1[:, 1:] * (S[:, 1:] - Op[:, 1:])
        pnl -= cost * HCOST * (np.abs(h1 - h2) + np.where(t[None, :] == o[:, None], np.abs(h1), 0))
    dd = DAY[r].ravel(); wm = w[:, None]
    series = np.bincount(dd, (pnl * wm).ravel(), D)
    # common overnight move applied to every open position: intrinsic value only, credit ignored
    hw = (held * wm).ravel(); gap = np.zeros(D)
    for g in moves:
        Sg = S * (1 + g); loss = np.zeros((n, 5))
        for (l, q), k in zip(legs, K):
            d = Sg - k[:, None]; loss -= q * np.maximum(d if l < NM or 2 * NM <= l < 2 * NM + NW else -d, 0)
        if h is not None:
            hp = np.zeros((n, 5)); hp[:, 1:] = h[:, :-1]; loss -= hp * S * g
        gap = np.maximum(gap, np.bincount(dd, loss.ravel() * hw, D))
    m1 = np.full(n, .13)
    if p["call_wing"] is not None and p["put_wing"] is not None and p["call_ratio"] >= 1 and p["put_ratio"] >= 1:
        m1 = np.minimum(.13, np.maximum(K[2] - K[0], K[1] - K[3]) + .02)
    margin = np.bincount(dd, np.repeat(m1, 5) * hw, D)
    if rows_out: return series, gap, margin, n, (r, w, pnl, held, legs, K, S)
    return series, gap, margin, n
def start(p, avail_bank=True): return di("2016-01-01") if p["w_BANKNIFTY"] > 0 else di("2019-02-11")
def stats(p, b, cost=1.0):
    """training statistics on [start, b): (Rs/yr as fraction at the 15% gap / 60% margin limits, Sharpe, leverage)"""
    a = start(p); s, g, m, n = run(p, a, b, cost)
    yrs = (b - a) / 248
    if n / yrs < 30: return -1.0, -5.0, 0.0
    q = s[a:b]; gm, mm = g[a:b].max(), m[a:b].max()
    L = min(.15 / max(gm, 1e-9), .60 / max(mm, 1e-9))
    return float(q.mean() * 250 * L), float(q.mean() / (q.std() + 1e-12) * 250 ** .5), float(L)
