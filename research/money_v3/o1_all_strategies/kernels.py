"""Numba ports of every price/volume strategy in src/kestrel/strategies. kernel(o,h,l,c,v,m,p) -> target position per bar
(-1/0/1) decided at that bar's close. m = market-proxy close (partner leg / benchmark). p = float64 params.
W=300 is SignalStrategy's deque length."""
import numpy as np
from numba import njit

W = 300
NAN = np.nan

# ---------------- helpers (all causal; output[t] uses x[..t]) ----------------
@njit(cache=True)
def sma(x, p):
    n = len(x); out = np.full(n, NAN); s = 0.0
    for t in range(n):
        s += x[t]
        if t >= p: s -= x[t - p]
        if t >= p - 1: out[t] = s / p
    return out

@njit(cache=True)
def mstd(x, p):
    n = len(x); mu = np.full(n, NAN); sd = np.full(n, NAN)
    for t in range(p - 1, n):
        m = 0.0
        for i in range(t - p + 1, t + 1): m += x[i]
        m /= p; q = 0.0
        for i in range(t - p + 1, t + 1): q += (x[i] - m) ** 2
        mu[t] = m; sd[t] = np.sqrt(q / p)
    return mu, sd

@njit(cache=True)
def rmax(x, p):
    n = len(x); out = np.full(n, NAN)
    for t in range(p - 1, n):
        m = x[t]
        for i in range(t - p + 1, t):
            if x[i] > m: m = x[i]
        out[t] = m
    return out

@njit(cache=True)
def rmin(x, p):
    n = len(x); out = np.full(n, NAN)
    for t in range(p - 1, n):
        m = x[t]
        for i in range(t - p + 1, t):
            if x[i] < m: m = x[i]
        out[t] = m
    return out

@njit(cache=True)
def ema_full(x, p):
    k = 2.0 / (p + 1); out = x.copy()
    for t in range(1, len(x)): out[t] = k * x[t] + (1 - k) * out[t - 1]
    return out

@njit(cache=True)
def ema_win(x, p):
    """EMA restarted at the 300-bar window start, exactly as indicators.ema on a deque; NaN until p bars."""
    f = ema_full(x, p); n = len(x); out = np.full(n, NAN); k = 2.0 / (p + 1)
    for t in range(p - 1, n):
        s = max(0, t - W + 1)
        out[t] = f[t] + (1 - k) ** (t - s) * (x[s] - f[s])
    return out

@njit(cache=True)
def roc(c, p):
    n = len(c); out = np.full(n, NAN)
    for t in range(p, n):
        out[t] = (c[t] - c[t - p]) / c[t - p] if c[t - p] != 0 else 0.0
    return out

@njit(cache=True)
def atr(h, l, c, p):
    n = len(c); tr = np.zeros(n)
    for t in range(1, n): tr[t] = max(h[t] - l[t], abs(h[t] - c[t - 1]), abs(l[t] - c[t - 1]))
    out = sma(tr, p); out[:min(p, n)] = NAN
    return out

@njit(cache=True)
def rsi(c, p):
    n = len(c); out = np.full(n, NAN)
    for t in range(p, n):
        g = 0.0; lo = 0.0
        for i in range(t - p + 1, t + 1):
            d = c[i] - c[i - 1]
            if d > 0: g += d
            else: lo -= d
        out[t] = 100.0 if lo == 0 else 100 - 100 / (1 + g / lo)
    return out

@njit(cache=True)
def sgn2(x, hi, lo, warm):
    """+1 where x>hi, -1 where x<lo (NaN -> 0)."""
    n = len(x); out = np.zeros(n, np.int8)
    for t in range(max(warm - 1, 0), n):
        if x[t] > hi: out[t] = 1
        elif x[t] < lo: out[t] = -1
    return out

@njit(cache=True)
def cross(a, b, warm):
    """sign(a-b), 0 on NaN or tie."""
    n = len(a); out = np.zeros(n, np.int8)
    for t in range(max(warm - 1, 0), n):
        if a[t] > b[t]: out[t] = 1
        elif a[t] < b[t]: out[t] = -1
    return out

@njit(cache=True)
def above(c, b, warm):
    """1 if c>b else -1, 0 when b is NaN."""
    n = len(c); out = np.zeros(n, np.int8)
    for t in range(max(warm - 1, 0), n):
        if b[t] == b[t]: out[t] = 1 if c[t] > b[t] else -1
    return out

# ---------------- catalogue kernels ----------------
@njit(cache=True)
def k_roc_th(o, h, l, c, v, m, p):          # period, threshold
    n = int(p[0]); return sgn2(roc(c, n), p[1], -p[1], n)

@njit(cache=True)
def k_time_series(o, h, l, c, v, m, p):
    n = int(p[0]); x = roc(c, n); out = np.zeros(len(c), np.int8)
    for t in range(n, len(c)): out[t] = 1 if x[t] > p[1] else -1
    return out

@njit(cache=True)
def k_adx(o, h, l, c, v, m, p):             # period, threshold
    per = int(p[0]); n = len(c); out = np.zeros(n, np.int8)
    if n < 2 * per: return out
    ts = 0.0; ps = 0.0; ms = 0.0; adx = 0.0; seed = 0.0; bad = 0
    for t in range(1, n):
        tr = max(h[t] - l[t], abs(h[t] - c[t - 1]), abs(l[t] - c[t - 1]))
        up = h[t] - h[t - 1]; dn = l[t - 1] - l[t]
        pdm = up if (up > dn and up > 0) else 0.0
        mdm = dn if (dn > up and dn > 0) else 0.0
        if t <= per:
            ts += tr; ps += pdm; ms += mdm
            if t < per: continue
            ts /= per; ps /= per; ms /= per
        else:
            ts = ts - ts / per + tr; ps = ps - ps / per + pdm; ms = ms - ms / per + mdm
        k = t - per          # index into dx from first valid
        if ts == 0: continue
        a = 100 * ps / ts; b = 100 * ms / ts
        dx = 100 * abs(a - b) / (a + b) if a + b > 0 else 0.0
        if k < per:
            seed += dx; bad += 1
            if k < per - 1: continue
            adx = seed / per
        else:
            adx = (adx * (per - 1) + dx) / per
        if bad == per and t >= 2 * per - 1 and adx >= p[1]:
            if a > b: out[t] = 1
            elif b > a: out[t] = -1
    return out

@njit(cache=True)
def vwap_w(c, v):
    n = len(c); out = np.full(n, NAN); pv = 0.0; vv = 0.0
    for t in range(n):
        pv += c[t] * v[t]; vv += v[t]
        if t >= W: pv -= c[t - W] * v[t - W]; vv -= v[t - W]
        if vv > 0: out[t] = pv / vv
    return out

@njit(cache=True)
def k_vwap_dev(o, h, l, c, v, m, p):        # period(warmup only), threshold -> fade
    x = c / vwap_w(c, v) - 1.0; return -sgn2(x, p[1], -p[1], int(p[0]))

@njit(cache=True)
def k_atr_breakout(o, h, l, c, v, m, p):    # period, mult
    n = int(p[0]); b = atr(h, l, c, n); s = sma(c, n)
    x = c - s; out = np.zeros(len(c), np.int8)
    for t in range(n, len(c)):
        if x[t] > b[t] * p[1]: out[t] = 1
        elif x[t] < -b[t] * p[1]: out[t] = -1
    return out

@njit(cache=True)
def k_atr_trailing(o, h, l, c, v, m, p):
    per = int(p[0]); n = len(c); out = np.zeros(n, np.int8); a = atr(h, l, c, per)
    hh = rmax(h, per); ll = rmin(l, per); side = 0; peak = 0.0; tro = 0.0
    for t in range(per, n):
        if not (a[t] > 0): continue
        if c[t] > hh[t - 1]:
            side = 1; peak = max(c[t], h[t]); tro = 0.0
        elif c[t] < ll[t - 1]:
            side = -1; tro = min(c[t], l[t]); peak = 0.0
        elif side == 1:
            peak = max(peak, h[t])
            if c[t] < peak - p[1] * a[t]: side = 0; peak = 0.0; tro = 0.0
        elif side == -1:
            tro = min(tro, l[t])
            if c[t] > tro + p[1] * a[t]: side = 0; peak = 0.0; tro = 0.0
        out[t] = side
    return out

@njit(cache=True)
def k_squeeze(o, h, l, c, v, m, p):         # period, width
    n = int(p[0]); mu, sd = mstd(c, n); r = roc(c, 3); out = np.zeros(len(c), np.int8)
    for t in range(max(n - 1, 3), len(c)):
        if sd[t] / mu[t] < p[1]:
            if r[t] > 0: out[t] = 1
            elif r[t] < 0: out[t] = -1
    return out

@njit(cache=True)
def k_bollinger(o, h, l, c, v, m, p):       # period, n_std, entry
    n = int(p[0]); mu, sd = mstd(c, n); out = np.zeros(len(c), np.int8)
    for t in range(n - 1, len(c)):
        x = (c[t] - mu[t]) / (p[1] * sd[t]) if sd[t] > 0 else 0.0
        if x > p[2]: out[t] = -1
        elif x < -p[2]: out[t] = 1
    return out

@njit(cache=True)
def k_breakout_mom(o, h, l, c, v, m, p):    # period, mom_period
    n = int(p[0]); mp = int(p[1]); hh = rmax(h, n); ll = rmin(l, n); r = roc(c, mp); out = np.zeros(len(c), np.int8)
    for t in range(max(n - 1, mp), len(c)):
        if c[t] >= hh[t] and r[t] > 0: out[t] = 1
        elif c[t] <= ll[t] and r[t] < 0: out[t] = -1
    return out

@njit(cache=True)
def k_cci(o, h, l, c, v, m, p):             # period, entry
    n = int(p[0]); tp = (h + l + c) / 3; out = np.zeros(len(c), np.int8)
    for t in range(n - 1, len(c)):
        mu = 0.0
        for i in range(t - n + 1, t + 1): mu += tp[i]
        mu /= n; md = 0.0
        for i in range(t - n + 1, t + 1): md += abs(tp[i] - mu)
        md /= n
        x = (tp[t] - mu) / (0.015 * md) if md > 0 else 0.0
        if x > p[1]: out[t] = -1
        elif x < -p[1]: out[t] = 1
    return out

@njit(cache=True)
def k_cmf(o, h, l, c, v, m, p):             # period, upper, lower
    n = int(p[0]); out = np.zeros(len(c), np.int8)
    for t in range(n - 1, len(c)):
        a = 0.0; b = 0.0
        for i in range(t - n + 1, t + 1):
            if h[i] == l[i]: continue
            a += (c[i] - l[i] - (h[i] - c[i])) / (h[i] - l[i]) * v[i]; b += v[i]
        if b <= 0: continue
        x = a / b
        if x > p[1]: out[t] = 1
        elif x < p[2]: out[t] = -1
    return out

@njit(cache=True)
def k_coint(o, h, l, c, v, m, p):           # period, entry ; partner = market proxy
    n = int(p[0]); la = np.log(c); lb = np.log(m); out = np.zeros(len(c), np.int8)
    for t in range(n, len(c)):
        ma = 0.0; mb = 0.0
        for i in range(t - n + 1, t + 1): ma += la[i]; mb += lb[i]
        ma /= n; mb /= n; cov = 0.0; var = 0.0
        for i in range(t - n + 1, t + 1): cov += (la[i] - ma) * (lb[i] - mb); var += (lb[i] - mb) ** 2
        if not (var > 0): continue
        beta = cov / var; mu = ma - beta * mb; q = 0.0
        for i in range(t - n + 1, t + 1): q += (la[i] - beta * lb[i] - mu) ** 2
        sd = np.sqrt(q / n)
        z = (la[t] - beta * lb[t] - mu) / sd if sd > 0 else 0.0
        if z <= -p[1]: out[t] = 1
        elif z >= p[1]: out[t] = -1
    return out

@njit(cache=True)
def k_corr_gate(o, h, l, c, v, m, p):       # period, threshold, min_corr ; benchmark = market proxy
    n = int(p[0]); s = sma(c, n); r = roc(c, n); out = np.zeros(len(c), np.int8)
    x = np.zeros(len(c)); y = np.zeros(len(c))
    for t in range(1, len(c)): x[t] = c[t] / c[t - 1] - 1; y[t] = m[t] / m[t - 1] - 1
    for t in range(n + 1, len(c)):
        mx = 0.0; my = 0.0
        for i in range(t - n + 1, t + 1): mx += x[i]; my += y[i]
        mx /= n; my /= n; a = 0.0; b = 0.0; d = 0.0
        for i in range(t - n + 1, t + 1): a += (x[i] - mx) * (y[i] - my); b += (x[i] - mx) ** 2; d += (y[i] - my) ** 2
        if not (b > 0 and d > 0): continue
        if abs(a / np.sqrt(b * d)) < p[2]: continue
        if r[t] > p[1] and c[t] > s[t]: out[t] = 1
        elif r[t] < -p[1] and c[t] < s[t]: out[t] = -1
    return out

@njit(cache=True)
def k_cum_delta(o, h, l, c, v, m, p):
    n = int(p[0]); d = np.zeros(len(c))
    for t in range(1, len(c)): d[t] = np.sign(c[t] - c[t - 1]) * v[t]
    x = sma(d, n); x[:min(n, len(c))] = NAN
    return sgn2(x, 0.0, 0.0, n)

@njit(cache=True)
def k_dema(o, h, l, c, v, m, p):
    n = int(p[0]); a = ema_full(c, n); return above(c, 2 * a - ema_full(a, n), n)

@njit(cache=True)
def k_tema(o, h, l, c, v, m, p):
    n = int(p[0]); a = ema_full(c, n); b = ema_full(a, n); return above(c, 3 * a - 3 * b + ema_full(b, n), n)

@njit(cache=True)
def zwin(c):
    """zscore of last close against the whole (<=300 bar) window, as indicators.zscore(closes)."""
    n = len(c); out = np.full(n, NAN)
    for t in range(1, n):
        s = max(0, t - W + 1); k = t - s + 1; mu = 0.0
        for i in range(s, t + 1): mu += c[i]
        mu /= k; q = 0.0
        for i in range(s, t + 1): q += (c[i] - mu) ** 2
        sd = np.sqrt(q / k)
        out[t] = (c[t] - mu) / sd if sd > 0 else 0.0
    return out

@njit(cache=True)
def k_dispersion(o, h, l, c, v, m, p):      # period, entry
    n = int(p[0]); z = zwin(c); s = sma(c, n); out = np.zeros(len(c), np.int8)
    for t in range(n - 1, len(c)):
        if z[t] >= p[1] and c[t] > s[t]: out[t] = 1
        elif z[t] <= -p[1] and c[t] < s[t]: out[t] = -1
    return out

@njit(cache=True)
def k_zscore(o, h, l, c, v, m, p):          # period (warmup only), entry
    z = zwin(c); out = np.zeros(len(c), np.int8)
    for t in range(int(p[0]) - 1, len(c)):
        if z[t] >= p[1]: out[t] = -1
        elif z[t] <= -p[1]: out[t] = 1
    return out

@njit(cache=True)
def k_dist_fade(o, h, l, c, v, m, p):       # period, threshold -> fade distance from SMA
    n = int(p[0]); return -sgn2(c / sma(c, n) - 1.0, p[1], -p[1], n)

@njit(cache=True)
def k_dist_follow(o, h, l, c, v, m, p):     # period, threshold -> follow
    n = int(p[0]); return sgn2(c / sma(c, n) - 1.0, p[1], -p[1], n)

@njit(cache=True)
def k_donchian(o, h, l, c, v, m, p):
    n = int(p[0]); hh = rmax(h, n); ll = rmin(l, n); out = np.zeros(len(c), np.int8)
    for t in range(n, len(c)):
        if c[t] > hh[t - 1]: out[t] = 1
        elif c[t] < ll[t - 1]: out[t] = -1
    return out

@njit(cache=True)
def k_ema_cross(o, h, l, c, v, m, p):       # fast, slow
    a = int(p[0]); b = int(p[1]); return cross(ema_win(c, a), ema_win(c, b), max(a, b))

@njit(cache=True)
def k_sma_cross(o, h, l, c, v, m, p):
    a = int(p[0]); b = int(p[1]); return cross(sma(c, a), sma(c, b), max(a, b))

@njit(cache=True)
def k_roll_cross(o, h, l, c, v, m, p):
    a = int(p[0]); b = int(p[1]); return above(sma(c, a), sma(c, b), max(a, b))

@njit(cache=True)
def k_ensemble(o, h, l, c, v, m, p):        # period, rsip, min_votes
    n = int(p[0]); s = sma(c, n); e = ema_win(c, n); r = rsi(c, int(p[1])); out = np.zeros(len(c), np.int8)
    for t in range(n - 1, len(c)):
        if r[t] != r[t]: continue
        q = (1 if c[t] > s[t] else -1) + (1 if c[t] > e[t] else -1) + (1 if r[t] > 55 else (-1 if r[t] < 45 else 0))
        if q >= p[2]: out[t] = 1
        elif q <= -p[2]: out[t] = -1
    return out

@njit(cache=True)
def k_fisher(o, h, l, c, v, m, p):          # period, entry
    n = int(p[0]); hh = rmax(c, n); ll = rmin(c, n); out = np.zeros(len(c), np.int8)
    for t in range(n - 1, len(c)):
        x = 0.0
        if hh[t] != ll[t]:
            y = max(-0.999, min(0.999, 2 * ((c[t] - ll[t]) / (hh[t] - ll[t]) - 0.5))); x = 0.5 * np.log((1 + y) / (1 - y))
        if x >= p[1]: out[t] = -1
        elif x <= -p[1]: out[t] = 1
    return out

@njit(cache=True)
def k_flag(o, h, l, c, v, m, p):
    q = int(p[0]); hh = rmax(h, q); ll = rmin(l, q); out = np.zeros(len(c), np.int8)
    for t in range(2 * q, len(c)):
        move = c[t - q - 1] - c[t - 2 * q]
        rng = hh[t - q - 1] - ll[t - q - 1]
        if move == 0 or rng <= 0: continue
        if hh[t - 1] - ll[t - 1] >= rng: continue
        if move > 0 and c[t] > hh[t - 1]: out[t] = 1
        elif move < 0 and c[t] < ll[t - 1]: out[t] = -1
    return out

@njit(cache=True)
def k_trend_roc(o, h, l, c, v, m, p):       # period, threshold: roc and side of sma
    n = int(p[0]); s = sma(c, n); r = roc(c, n); out = np.zeros(len(c), np.int8)
    for t in range(n, len(c)):
        if r[t] > p[1] and c[t] > s[t]: out[t] = 1
        elif r[t] < -p[1] and c[t] < s[t]: out[t] = -1
    return out

@njit(cache=True)
def k_gap(o, h, l, c, v, m, p):             # period, threshold (opens fed)
    n = int(p[0]); x = np.full(len(c), NAN)
    for t in range(n, len(c)): x[t] = o[t] / c[t - n] - 1
    return sgn2(x, p[1], -p[1], n + 1)

@njit(cache=True)
def k_garch(o, h, l, c, v, m, p):           # period, multiplier
    n = int(p[0]); a = atr(h, l, c, n); out = np.zeros(len(c), np.int8)
    for t in range(n + 1, len(c)):
        if a[t - 1] > 0 and a[t] / a[t - 1] > p[1]: out[t] = 1 if c[t] > c[t - 1] else -1
    return out

@njit(cache=True)
def k_hull(o, h, l, c, v, m, p):
    per = int(p[0]); half = max(1, per // 2); sq = max(1, int(round(per ** 0.5))); n = len(c)
    raw = np.full(n, NAN)
    for t in range(per - 1, n):
        a = 0.0; b = 0.0
        for i in range(per): a += c[t - per + 1 + i] * (i + 1)
        for i in range(half): b += c[t - half + 1 + i] * (i + 1)
        raw[t] = 2 * b / (half * (half + 1) / 2) - a / (per * (per + 1) / 2)
    hu = np.full(n, NAN)
    for t in range(per - 1 + sq - 1, n):
        a = 0.0
        for i in range(sq): a += raw[t - sq + 1 + i] * (i + 1)
        hu[t] = a / (sq * (sq + 1) / 2)
    return above(c, hu, per)

@njit(cache=True)
def k_impl_real(o, h, l, c, v, m, p):       # period, threshold
    n = int(p[0]); a = atr(h, l, c, n); out = np.zeros(len(c), np.int8)
    for t in range(n, len(c)):
        if a[t] / c[t] > p[1]:
            if c[t] > c[t - 1]: out[t] = 1
            elif c[t] < c[t - 1]: out[t] = -1
    return out

@njit(cache=True)
def k_inside_bar(o, h, l, c, v, m, p):      # no effective parameter
    out = np.zeros(len(c), np.int8)
    for t in range(2, len(c)):
        cur = h[t] - l[t]; prev = h[t - 1] - l[t - 1]
        if prev <= 0 or cur > prev * 1.3: continue
        if c[t] > h[t - 1]: out[t] = 1
        elif c[t] < l[t - 1]: out[t] = -1
    return out

@njit(cache=True)
def k_kama(o, h, l, c, v, m, p):
    per = int(p[0]); n = len(c); e = np.full(n, NAN); f = 2.0 / 3; s = 2.0 / 31
    if n > per:
        vol = 0.0
        for j in range(1, per + 1): vol += abs(c[j] - c[j - 1])
        k = c[per]; e[per] = k
        for i in range(per + 1, n):
            vol = vol - abs(c[i - per] - c[i - per - 1]) + abs(c[i] - c[i - 1])
            er = 0.0 if vol == 0 else abs(c[i] - c[i - per]) / vol
            k += (er * (f - s) + s) ** 2 * (c[i] - k); e[i] = k
    return above(c, e, per + 1)

@njit(cache=True)
def k_keltner_fade(o, h, l, c, v, m, p):    # period, multiplier
    n = int(p[0]); mid = ema_win(c, n); a = atr(h, l, c, n); out = np.zeros(len(c), np.int8)
    for t in range(n, len(c)):
        if c[t] > mid[t] + p[1] * a[t]: out[t] = -1
        elif c[t] < mid[t] - p[1] * a[t]: out[t] = 1
    return out

@njit(cache=True)
def k_keltner_mom(o, h, l, c, v, m, p):
    return -k_keltner_fade(o, h, l, c, v, m, p)

@njit(cache=True)
def ols(c, per):
    n = len(c); sl = np.full(n, NAN); lv = np.full(n, NAN); xb = (per - 1) / 2.0; sxx = 0.0
    for i in range(per): sxx += (i - xb) ** 2
    for t in range(per - 1, n):
        mu = 0.0
        for i in range(per): mu += c[t - per + 1 + i]
        mu /= per; sxy = 0.0
        for i in range(per): sxy += (i - xb) * (c[t - per + 1 + i] - mu)
        sl[t] = sxy / sxx; lv[t] = mu
    return sl, lv

@njit(cache=True)
def k_linreg(o, h, l, c, v, m, p):          # period, multiplier
    per = int(p[0]); sl, mu = ols(c, per); out = np.zeros(len(c), np.int8); xb = (per - 1) / 2.0
    for t in range(per - 1, len(c)):
        level = mu[t] + sl[t] * (per - 1 - xb); q = 0.0
        for i in range(per): q += (c[t - per + 1 + i] - (level + sl[t] * (i - (per - 1)))) ** 2
        half = p[1] * np.sqrt(q / per)
        if sl[t] > 0 and c[t] > level + half: out[t] = 1
        elif sl[t] < 0 and c[t] < level - half: out[t] = -1
    return out

@njit(cache=True)
def k_regression(o, h, l, c, v, m, p):
    per = int(p[0]); sl, mu = ols(c, per); out = np.zeros(len(c), np.int8)
    for t in range(per - 1, len(c)):
        if sl[t] > 0 and c[t] > mu[t]: out[t] = 1
        elif sl[t] < 0 and c[t] < mu[t]: out[t] = -1
    return out

@njit(cache=True)
def k_liq_hunt(o, h, l, c, v, m, p):        # period
    n = int(p[0]); a = atr(h, l, c, n); out = np.zeros(len(c), np.int8)
    for t in range(n, len(c)): out[t] = 1 if (c[t] > c[t - 1] and a[t] > 0) else -1
    return out

@njit(cache=True)
def k_macd(o, h, l, c, v, m, p):            # fast, slow, signal
    f = int(p[0]); sl = int(p[1]); sg = int(p[2]); n = len(c); out = np.zeros(n, np.int8)
    ef = ema_full(c, f); es = ema_full(c, sl); kf = 2.0 / (f + 1); ks = 2.0 / (sl + 1)
    for t in range(sl + sg - 1, n):
        s = max(0, t - W + 1); q = 0.0; last = 0.0
        for i in range(t - sg + 1, t + 1):
            last = ef[i] + (1 - kf) ** (i - s) * (c[s] - ef[s]) - es[i] - (1 - ks) ** (i - s) * (c[s] - es[s])
            q += last
        q /= sg
        if last > q: out[t] = 1
        elif last < q: out[t] = -1
    return out

@njit(cache=True)
def k_meta(o, h, l, c, v, m, p):
    n = int(p[0]); return above(c, sma(c, n), n)

@njit(cache=True)
def k_mfi(o, h, l, c, v, m, p):             # period, upper, lower
    n = int(p[0]); tp = (h + l + c) / 3; out = np.zeros(len(c), np.int8)
    for t in range(n, len(c)):
        a = 0.0; b = 0.0
        for i in range(t - n + 1, t + 1):
            if tp[i] > tp[i - 1]: a += tp[i] * v[i]
            elif tp[i] < tp[i - 1]: b += tp[i] * v[i]
        x = 100.0 if b == 0 else 100 - 100 / (1 + a / b)
        if x > p[1]: out[t] = -1
        elif x < p[2]: out[t] = 1
    return out

@njit(cache=True)
def k_mom_vol(o, h, l, c, v, m, p):         # period, momperiod, threshold
    n = int(p[0]); mp = int(p[1]); a = atr(h, l, c, n); r = roc(c, mp); out = np.zeros(len(c), np.int8)
    for t in range(max(n, mp), len(c)):
        if r[t] > p[2] and a[t] > 0: out[t] = 1
        elif r[t] < -p[2] and a[t] > 0: out[t] = -1
    return out

@njit(cache=True)
def k_multi_factor(o, h, l, c, v, m, p):    # period, rsip
    n = int(p[0]); s = sma(c, n); r = rsi(c, int(p[1])); out = np.zeros(len(c), np.int8)
    for t in range(n - 1, len(c)):
        if r[t] != r[t]: continue
        q = (1 if c[t] > s[t] else -1) + (1 if r[t] > 50 else -1)
        if q >= 2: out[t] = 1
        elif q <= -2: out[t] = -1
    return out

@njit(cache=True)
def k_nr4(o, h, l, c, v, m, p):
    per = int(p[0]); r = h - l; out = np.zeros(len(c), np.int8)
    for t in range(per, len(c)):
        mn = r[t - 1]
        for i in range(t - per, t):
            if r[i] < mn: mn = r[i]
        if r[t] <= mn: out[t] = 1 if c[t] > c[t - 1] else -1
    return out

@njit(cache=True)
def k_obv(o, h, l, c, v, m, p):
    out = np.zeros(len(c), np.int8)
    for t in range(max(int(p[0]) - 1, 1), len(c)):
        x = np.sign(c[t] - c[t - 1]) * v[t]
        if x > 0: out[t] = 1
        elif x < 0: out[t] = -1
    return out

@njit(cache=True)
def k_open_range(o, h, l, c, v, m, p):      # period: range of the OLDEST bars in the 300 window
    per = int(p[0]); hh = rmax(h, per); ll = rmin(l, per); out = np.zeros(len(c), np.int8)
    for t in range(per - 1, len(c)):
        e = max(0, t - W + 1) + per - 1
        if c[t] >= hh[e]: out[t] = 1
        elif c[t] <= ll[e]: out[t] = -1
    return out

@njit(cache=True)
def k_price_channel(o, h, l, c, v, m, p):   # also rectangle
    per = int(p[0]); hh = rmax(h, per); ll = rmin(l, per); out = np.zeros(len(c), np.int8)
    for t in range(per - 1, len(c)):
        if c[t] >= hh[t]: out[t] = 1
        elif c[t] <= ll[t]: out[t] = -1
    return out

@njit(cache=True)
def k_resistance(o, h, l, c, v, m, p):
    per = int(p[0]); hh = rmax(h, per); out = np.zeros(len(c), np.int8)
    for t in range(per - 1, len(c)):
        if c[t] >= hh[t]: out[t] = 1
    return out

@njit(cache=True)
def k_support(o, h, l, c, v, m, p):
    per = int(p[0]); ll = rmin(l, per); out = np.zeros(len(c), np.int8)
    for t in range(per - 1, len(c)):
        if c[t] <= ll[t]: out[t] = -1
    return out

@njit(cache=True)
def k_regime(o, h, l, c, v, m, p):          # period, adx_p
    n = int(p[0]); ap = int(p[1]); s = sma(c, n); out = np.zeros(len(c), np.int8)
    for t in range(max(n - 1, ap, 1), len(c)):
        up = c[t] > s[t]
        if up and c[t] > c[t - 1]: out[t] = 1
        elif (not up) and c[t] < c[t - 1]: out[t] = -1
    return out

@njit(cache=True)
def k_rsi_mom(o, h, l, c, v, m, p):         # period, upper, lower
    n = int(p[0]); return sgn2(rsi(c, n), p[1], p[2], n)

@njit(cache=True)
def k_rsi(o, h, l, c, v, m, p):             # period, lower, upper
    n = int(p[0]); x = rsi(c, n); out = np.zeros(len(c), np.int8)
    for t in range(n, len(c)):
        if x[t] < p[1]: out[t] = 1
        elif x[t] > p[2]: out[t] = -1
    return out

@njit(cache=True)
def k_zfade(o, h, l, c, v, m, p):           # period, entry: spot_futures, gaussian
    n = int(p[0]); mu, sd = mstd(c, n); out = np.zeros(len(c), np.int8)
    for t in range(n - 1, len(c)):
        x = (c[t] - mu[t]) / sd[t] if sd[t] > 0 else 0.0
        if x > p[1]: out[t] = -1
        elif x < -p[1]: out[t] = 1
    return out

@njit(cache=True)
def k_gaussian(o, h, l, c, v, m, p):
    out = k_zfade(o, h, l, c, v, m, p); out[:min(int(p[0]), len(c))] = 0
    return out

@njit(cache=True)
def k_stoch(o, h, l, c, v, m, p):           # period, lower, upper
    n = int(p[0]); hh = rmax(h, n); ll = rmin(l, n); out = np.zeros(len(c), np.int8)
    for t in range(n - 1, len(c)):
        k = 50.0 if hh[t] == ll[t] else (c[t] - ll[t]) / (hh[t] - ll[t]) * 100
        if k <= p[1]: out[t] = 1
        elif k >= p[2]: out[t] = -1
    return out

@njit(cache=True)
def k_williams(o, h, l, c, v, m, p):        # period, lower, upper
    n = int(p[0]); hh = rmax(h, n); ll = rmin(l, n); out = np.zeros(len(c), np.int8)
    for t in range(n - 1, len(c)):
        k = -50.0 if hh[t] == ll[t] else (hh[t] - c[t]) / (hh[t] - ll[t]) * -100
        if k <= p[1]: out[t] = 1
        elif k >= p[2]: out[t] = -1
    return out

@njit(cache=True)
def k_supertrend(o, h, l, c, v, m, p):      # period, multiplier
    per = int(p[0]); a = atr(h, l, c, per); out = np.zeros(len(c), np.int8)
    fu = 0.0; fd = 0.0; tr = 0; started = False
    for i in range(per, len(c)):
        mid = (h[i] + l[i]) / 2; up = mid + p[1] * a[i]; dn = mid - p[1] * a[i]
        if not started:
            fu = up; fd = dn; tr = 1 if c[i] > dn else -1; started = True
        else:
            fu = up if (up < fu or c[i - 1] > fu) else fu
            fd = dn if (dn > fd or c[i - 1] < fd) else fd
            line = fd if tr > 0 else fu
            if c[i] > line: tr = 1
            elif c[i] < line: tr = -1
        out[i] = tr
    return out

@njit(cache=True)
def k_trend_cont(o, h, l, c, v, m, p):      # slow, period, entry
    sl = int(p[0]); n = int(p[1]); s = sma(c, sl); mu, sd = mstd(c, n); out = np.zeros(len(c), np.int8)
    for t in range(max(sl, n) - 1, len(c)):
        z = (c[t] - mu[t]) / sd[t] if sd[t] > 0 else 0.0
        if z > p[2] and c[t] > s[t]: out[t] = 1
        elif z < -p[2] and c[t] < s[t]: out[t] = -1
    return out

@njit(cache=True)
def k_trend_mom(o, h, l, c, v, m, p):       # fast, slow, momperiod, threshold
    f = int(p[0]); sl = int(p[1]); mp = int(p[2]); a = sma(c, f); b = sma(c, sl); r = roc(c, mp); out = np.zeros(len(c), np.int8)
    for t in range(max(f, sl, mp + 1) - 1, len(c)):
        if a[t] > b[t] and r[t] > p[3]: out[t] = 1
        elif a[t] < b[t] and r[t] < -p[3]: out[t] = -1
    return out

@njit(cache=True)
def k_trend_volume(o, h, l, c, v, m, p):    # period, vol_ratio
    n = int(p[0]); s = sma(c, n); av = sma(v, n); out = np.zeros(len(c), np.int8)
    for t in range(n - 1, len(c)):
        if v[t] > av[t] * p[1]:
            if c[t] > s[t]: out[t] = 1
            elif c[t] < s[t]: out[t] = -1
    return out

@njit(cache=True)
def k_triple_ma(o, h, l, c, v, m, p):       # fast, mid, slow
    a = sma(c, int(p[0])); b = sma(c, int(p[1])); d = sma(c, int(p[2])); out = np.zeros(len(c), np.int8)
    for t in range(int(max(p[0], p[1], p[2])) - 1, len(c)):
        if a[t] > b[t] and b[t] > d[t]: out[t] = 1
        elif a[t] < b[t] and b[t] < d[t]: out[t] = -1
    return out

@njit(cache=True)
def k_vol_expansion(o, h, l, c, v, m, p):   # period(unused), multiplier
    r = h - l; out = np.zeros(len(c), np.int8)
    for t in range(3, len(c)):
        base = (r[t - 1] + r[t - 2] + r[t - 3]) / 3
        if base > 0 and r[t] / base > p[1]:
            if c[t] > c[t - 1]: out[t] = 1
            elif c[t] < c[t - 1]: out[t] = -1
    return out

@njit(cache=True)
def k_vol_scaling(o, h, l, c, v, m, p):     # period, min_vol
    return k_impl_real(o, h, l, c, v, m, p)

@njit(cache=True)
def k_vol_target(o, h, l, c, v, m, p):      # period, target
    n = int(p[0]); a = atr(h, l, c, n); out = np.zeros(len(c), np.int8)
    for t in range(n, len(c)):
        if a[t] / c[t] < p[1] * 2:
            if c[t] > c[t - 1]: out[t] = 1
            elif c[t] < c[t - 1]: out[t] = -1
    return out

@njit(cache=True)
def k_volume_momentum(o, h, l, c, v, m, p): # period, threshold
    n = int(p[0]); r = roc(c, n); out = np.zeros(len(c), np.int8); d = np.zeros(len(c)); q = 0.0
    for t in range(1, len(c)):
        d[t] = np.sign(c[t] - c[t - 1]) * v[t]; q += d[t]
        if t >= W: q -= d[t - W + 1]
        if t >= n:
            if r[t] > p[1] and q > 0: out[t] = 1
            elif r[t] < -p[1] and q < 0: out[t] = -1
    return out

@njit(cache=True)
def k_volume_spike(o, h, l, c, v, m, p):    # period, mult
    n = int(p[0]); out = np.zeros(len(c), np.int8)
    for t in range(n - 1, len(c)):
        a = 0.0
        for i in range(t - n + 1, t): a += v[i]
        a /= n - 1
        if a <= 0 or (v[t] > a * p[1] and t > 0 and c[t] > c[t - 1]): out[t] = 1
    return out

@njit(cache=True)
def k_vw_momentum(o, h, l, c, v, m, p):     # period, threshold
    n = int(p[0]); pv = sma(c * v, n); vv = sma(v, n); x = np.full(len(c), NAN)
    for t in range(2 * n, len(c)):
        if vv[t] > 0 and vv[t - n] > 0:
            x[t] = (pv[t] / vv[t]) / (pv[t - n] / vv[t - n]) - 1
    return sgn2(x, p[1], -p[1], 2 * n + 1)

# ---------------- top-level (non-catalogue) strategies ----------------
@njit(cache=True)
def k_trend_following(o, h, l, c, v, m, p):  # fast, slow, adx_p, adx_thr, atr_p, atr_mult  (long only, stateful)
    f = int(p[0]); sl = int(p[1]); ap = int(p[2]); tp = int(p[4]); n = len(c); out = np.zeros(n, np.int8)
    kf = 2.0 / (f + 1); ks = 2.0 / (sl + 1); ef = c[0]; es = c[0]
    tr = np.zeros(n); pl = np.zeros(n); mi = np.zeros(n); dxs = np.zeros(n)
    ts = 0.0; ps = 0.0; ms = 0.0; a = 0.0; adx = 0.0; nd = 0; dsum = 0.0; inpos = False; stop = 0.0
    for t in range(n):
        if t > 0:
            ef = c[t] * kf + ef * (1 - kf); es = c[t] * ks + es * (1 - ks)
            up = h[t] - h[t - 1]; dn = l[t - 1] - l[t]
            pl[t] = up if (up > dn and up > 0) else 0.0
            mi[t] = dn if (dn > up and dn > 0) else 0.0
            tr[t] = max(h[t] - l[t], h[t] - c[t - 1], l[t] - c[t - 1])
            ts += tr[t]; ps += pl[t]; ms += mi[t]
            # t = number of TRs so far; windows drop the oldest
            if t > tp: ts -= tr[t - tp]
            if t > ap: ps -= pl[t - ap]; ms -= mi[t - ap]
            if t >= tp: a = ts / tp
            if t >= ap and t + 1 >= 2 * ap + 1:
                pdi = 100 * ps / ts if ts > 0 else 0.0
                mdi = 100 * ms / ts if ts > 0 else 0.0
                dx = 100 * abs(pdi - mdi) / (pdi + mdi) if pdi + mdi > 0 else 0.0
                dxs[nd] = dx; dsum += dx
                if nd >= ap: dsum -= dxs[nd - ap]
                nd += 1
                if nd >= ap: adx = dsum / ap
        if t + 1 >= sl:
            if ef > es and adx > p[3] and not inpos: inpos = True; stop = c[t] - p[5] * a
            elif ef < es and inpos: inpos = False
            elif inpos and c[t] <= stop: inpos = False
        out[t] = 1 if inpos else 0
    return out

@njit(cache=True)
def k_mean_reversion(o, h, l, c, v, m, p):
    # lookback, z_entry, z_exit, rsi_period, oversold, overbought, bb_period, bb_std, trend_period, tp, sl, max_hold
    lb = int(p[0]); rp = int(p[3]); bp = int(p[6]); trp = int(p[8]); n = len(c); out = np.zeros(n, np.int8)
    size = max(lb, bp, rp + 1, trp); warm = max(bp, trp); pos = 0; entry = 0.0; held = 0
    for t in range(warm - 1, n):
        k = min(size, t + 1)
        mb = 0.0
        for i in range(t - bp + 1, t + 1): mb += c[i]
        mb /= bp; q = 0.0
        for i in range(t - bp + 1, t + 1): q += (c[i] - mb) ** 2
        bs = np.sqrt(q / bp)
        kl = min(lb, k); mu = 0.0
        for i in range(t - kl + 1, t + 1): mu += c[i]
        mu /= kl; q = 0.0
        for i in range(t - kl + 1, t + 1): q += (c[i] - mu) ** 2
        sd = np.sqrt(q / kl)
        if not (sd > 0): out[t] = pos; continue
        z = (c[t] - mu) / sd
        kr = min(rp, k - 1); g = 0.0; lo = 0.0
        for i in range(t - kr + 1, t + 1):
            d = c[i] - c[i - 1]
            if d > 0: g += d
            else: lo -= d
        r = 100.0 if lo == 0 else 100 - 100 / (1 + g / lo)
        up = True; dnok = True
        if trp > 0:
            tm = 0.0
            for i in range(t - trp + 1, t + 1): tm += c[i]
            up = c[t] > tm / trp; dnok = not up
        if pos != 0:
            held += 1
            pnl = (c[t] - entry) / entry * pos
            if abs(z) <= p[2] or (p[9] > 0 and pnl >= p[9]) or (p[10] > 0 and pnl <= -p[10]) or (p[11] > 0 and held >= p[11]):
                pos = 0
        elif z <= -p[1] and r <= p[4] and c[t] <= mb - p[7] * bs and up:
            pos = 1; entry = c[t]; held = 0
        elif z >= p[1] and r >= p[5] and c[t] >= mb + p[7] * bs and dnok:
            pos = -1; entry = c[t]; held = 0
        out[t] = pos
    return out

@njit(cache=True)
def k_stat_arb(o, h, l, c, v, m, p):        # lookback, z_entry, z_exit, min_corr ; leg B = market proxy, only leg A traded
    lb = int(p[0]); n = len(c); out = np.zeros(n, np.int8); pos = 0
    for t in range(lb - 1, n):
        ma = 0.0; mb = 0.0
        for i in range(t - lb + 1, t + 1): ma += c[i]; mb += m[i]
        ma /= lb; mb /= lb; saa = 0.0; sbb = 0.0; sab = 0.0
        for i in range(t - lb + 1, t + 1): saa += (c[i] - ma) ** 2; sbb += (m[i] - mb) ** 2; sab += (c[i] - ma) * (m[i] - mb)
        if not (saa > 0 and sbb > 0) or sab / np.sqrt(saa * sbb) < p[3]: out[t] = pos; continue
        beta = max(0.0, sab / sbb); mu = ma - beta * mb; q = 0.0
        for i in range(t - lb + 1, t + 1): q += (c[i] - beta * m[i] - mu) ** 2
        sd = np.sqrt(q / lb); z = (c[t] - beta * m[t] - mu) / sd if sd > 0 else 0.0
        if z >= p[1]: pos = -1
        elif z <= -p[1]: pos = 1
        elif abs(z) <= p[2]: pos = 0
        out[t] = pos
    return out

@njit(cache=True)
def k_ml(o, h, l, c, v, m, p):              # lookback, horizon, threshold : numba logistic regression, refit every 20 bars
    lb = int(p[0]); hz = int(p[1]); thr = p[2]; n = len(c); out = np.zeros(n, np.int8); X = np.zeros((n, 6))
    for t in range(20, n):
        X[t, 0] = 1.0
        X[t, 1] = (c[t] / c[t - 1] - 1) * 30
        X[t, 2] = (c[t] / c[t - 5] - 1) * 15
        X[t, 3] = (c[t] / c[t - 20] - 1) * 7
        s = 0.0; g = 0.0; lo = 0.0
        for i in range(t - 19, t + 1): s += c[i]
        for i in range(t - 13, t + 1):
            d = c[i] - c[i - 1]
            if d > 0: g += d
            else: lo -= d
        X[t, 4] = (c[t] / (s / 20) - 1) * 15
        X[t, 5] = (g / (g + lo) - 0.5) * 3 if g + lo > 0 else 0.0
    w = np.zeros(6); fit = False
    for t in range(20 + 50 + hz, n):
        if not fit or t % 20 == 0:
            a = max(20, t - lb); b = t - hz          # labels known only up to t
            w[:] = 0.0
            for it in range(20):
                gr = np.zeros(6)
                for i in range(a, b + 1):
                    z = 0.0
                    for j in range(6): z += w[j] * X[i, j]
                    e = 1 / (1 + np.exp(-z)) - (1.0 if c[i + hz] > c[i] else 0.0)
                    for j in range(6): gr[j] += e * X[i, j]
                for j in range(6): w[j] -= 0.8 * (gr[j] / (b - a + 1) + 0.01 * w[j])
            fit = True
        z = 0.0
        for j in range(6): z += w[j] * X[t, j]
        pr = 1 / (1 + np.exp(-z))
        if pr > thr: out[t] = 1
        elif pr < 1 - thr: out[t] = -1
    return out
