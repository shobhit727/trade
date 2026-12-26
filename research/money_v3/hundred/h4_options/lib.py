"""Multi-leg index option engine. P&L unit = one underlying unit / spot at entry (index notional)."""
from pathlib import Path
import numpy as np, pandas as pd, pickle
from math import erf, log, sqrt
from research.money_v2.costs import option, fo_tax, CAPITAL as C
H = Path(__file__).parent; R = Path("data/nse_full"); CACHE = Path("data/h4/idx.pkl")
SYMS = ["NIFTY", "BANKNIFTY", "SENSEX"]; NAME = {"NIFTY": "nifty 50", "BANKNIFTY": "nifty bank"}
MOVES = np.arange(-.10, .0701, .01); LOTVAL = 1.6e6
def build():
    cols = ["date", "symbol", "expiry", "strike", "type", "open", "high", "low", "close", "settle", "contracts"]
    o = pd.concat(pd.read_parquet(R / f"fo_{y}.parquet", filters=[("inst", "==", "OPTIDX"), ("symbol", "in", ["NIFTY", "BANKNIFTY"])], columns=cols) for y in range(2016, 2027))
    o["symbol"] = o.symbol.astype(str)
    b = pd.read_parquet(R / "bse_opt.parquet"); under = b.groupby("date").under.median(); b = b[b.close != b.strike].copy(); b["symbol"] = "SENSEX"
    for c in ("high", "low"): b[c] = np.nan
    o = pd.concat([o, b[cols]]); del b
    o = o[((o.expiry - o.date).dt.days <= 75) & (o.contracts > 0) & (o.close > 0)]
    i = pd.concat(pd.read_parquet(R / f"idx_{y}.parquet") for y in range(2015, 2027)).drop_duplicates(["date", "index"]); low = i["index"].str.lower()
    nifty = i[low == "nifty 50"].set_index("date").sort_index(); days = nifty.index[nifty.index >= "2016-01-01"]
    vix = i[low == "india vix"].set_index("date").close.sort_index().reindex(days).ffill()
    spot, opn = {}, {}
    for s in SYMS:
        if s == "SENSEX":
            sp = under.reindex(days); first = sp.first_valid_index(); sp = sp.ffill(); gap = nifty.open / nifty.close.shift(); spot[s] = sp.values; opn[s] = (sp.shift() * gap.reindex(days)).fillna(sp).values
        else:
            g = i[low == NAME[s]].set_index("date").sort_index(); spot[s] = g.close.reindex(days).values; opn[s] = g.open.reindex(days).fillna(g.close.reindex(days)).values
    B = {}
    for s in SYMS:
        g = o[o.symbol == s].copy(); g["di"] = days.get_indexer(g.date); g = g[g.di >= 0]
        g["ei"] = np.searchsorted(days.values, g.expiry.values, "right") - 1            # last trading day <= expiry
        g = g[g.expiry <= days[-1] + pd.Timedelta(days=90)]
        g.loc[g.expiry > days[-1], "ei"] = 99999
        g = g.sort_values(["ei", "di", "type", "strike"])
        key = g[["ei", "di", "type"]]; st = np.flatnonzero((key != key.shift()).any(axis=1).values); en = np.r_[st[1:], len(g)]
        A = [g[c].values.astype("float64") for c in ("strike", "open", "high", "low", "close", "settle", "contracts")]
        ei, di, ty = g.ei.values, g.di.values, g.type.astype(str).values
        B[s] = {(int(ei[a]), int(di[a]), ty[a]): np.stack([x[a:b] for x in A]) for a, b in zip(st, en)}
    CACHE.write_bytes(pickle.dumps(dict(B=B, days=days, spot=spot, opn=opn, vix=vix.values), 4))
if not CACHE.exists(): build()
Z = pickle.loads(CACHE.read_bytes()); B, days, spot, opn, vix = Z["B"], Z["days"], Z["spot"], Z["opn"], Z["vix"]; D = len(days)
def di(s): return int(days.searchsorted(pd.Timestamp(s)))
CUT = di("2024-01-01")
EXPS = {s: sorted({k[0] for k in B[s] if k[0] < D}) for s in SYMS}
MONTHLY = {s: sorted({max(e for e in EXPS[s] if (days[e].year, days[e].month) == m) for m in {(days[e].year, days[e].month) for e in EXPS[s]}}) for s in SYMS}
ALLE = {s: sorted({k[0] for k in B[s]}) for s in SYMS}
vpct = pd.Series(vix).rolling(252, min_periods=100).rank(pct=True).values
ncdf = lambda z: .5 * (1 + erf(z / 1.4142135623730951))
def bs(S, K, v, t, cp):
    sd = max(v * sqrt(max(t, 1e-6)), 1e-5); d = log(S / K) / sd + sd / 2; c = S * ncdf(d) - K * ncdf(d - sd)
    return c if cp == "CE" else c - S + K
_F = {}
def fwd(s, e, d):
    """(forward, ATM straddle, ATM iv) from that day's close"""
    k = (s, e, d)
    if k not in _F:
        c, p = B[s].get((e, d, "CE")), B[s].get((e, d, "PE")); S = spot[s][d]; out = None
        if c is not None and p is not None and S == S:
            K, ic, ip = np.intersect1d(c[0], p[0], return_indices=True); m = np.abs(K - S) < .025 * S
            if m.any():
                diff = c[4][ic][m] - p[4][ip][m]; j = np.argmin(np.abs(diff)); F = K[m][j] + diff[j]; st = c[4][ic][m][j] + p[4][ip][m][j]
                end = days[e] if e < D else days[-1] + pd.Timedelta(days=21)
                tau = max((end - days[d]).days, .6) / 365; out = (F, st, st / F / (.8 * sqrt(tau)))
        _F[k] = out
    return _F[k]
def strike(s, e, d, cp, target, side="out"):
    """listed (traded) strike at or beyond target, away from the money"""
    z = B[s].get((e, d, cp))
    if z is None: return None
    K = z[0]; x = K[K >= target] if cp == "CE" else K[K <= target]
    if not len(x): return None
    k = x[0] if cp == "CE" else x[-1]
    return float(k) if abs(k / target - 1) < .02 else None
def quote(s, e, d, cp, K, fld=4):
    z = B[s].get((e, d, cp))
    if z is None: return None
    j = np.searchsorted(z[0], K)
    if j < z.shape[1] and z[0, j] == K: return z[:, j]
    return None
_V = {}
def value(s, e, d, cp, K, fld=4):
    """close mark; intrinsic on/after expiry; BS at ATM iv if untraded. returns (value, iv, modelled)"""
    S = spot[s][d]
    if d >= e: return max(S - K, 0) if cp == "CE" else max(K - S, 0), 0.0, False
    q = quote(s, e, d, cp, K); f = fwd(s, e, d)
    iv = f[2] if f else vix[d] / 100
    if q is not None: return q[fld], iv, False
    F = f[0] if f else S
    end = days[e] if e < D else days[-1] + pd.Timedelta(days=21)
    return max(bs(F, K, iv, (end - days[d]).days / 365, cp), .05), iv, True
def run(trades, cost=1.0, fld=4, nxt=False, stressmargin=False, want=False, minc=0):
    """trades: (sym, d0, d1, [(e, cp, K, q)]). exit at close of d1 (or settlement). returns dict"""
    pnl = np.zeros(D); gap = np.zeros((D, len(MOVES))); mar = np.zeros(D); tp = []; nmod = nleg = nthin = 0
    for s, d0, d1, legs in trades:
        S0 = spot[s][d0]; n = LOTVAL / S0; tot = 0.0; vals = []; ok = True
        for e, cp, K, q in legs:
            z = quote(s, e, d0, cp, K)
            if z is None or z[6] < minc: ok = False; break
        if not ok: continue
        for e, cp, K, q in legs:
            z = quote(s, e, d0, cp, K); entry = z[fld]
            if nxt:                                     # fill at next day's open
                z2 = quote(s, e, d0 + 1, cp, K) if d0 + 1 < e else None
                if z2 is not None and z2[1] > 0: entry = z2[1]
            nleg += 1; nthin += z[6] < 100
            c = option(z[4], n * abs(q), "B" if q > 0 else "S", cost) * cost ** 0 / n + (cost - 1) * (option(z[4], n * abs(q), "B" if q > 0 else "S", 0) / n)
            prev = z[4]; pnl[d0] -= c / S0; tot -= c / S0
            adj = q * (z[4] - entry); pnl[d0] += adj / S0; tot += adj / S0
            last = min(d1, e, D - 1); path = [z[4]]
            for d in range(d0 + 1, last + 1):
                v, iv, mod = value(s, e, d, cp, K, fld); path.append(v); nmod += mod
                x = q * (v - prev) / S0; pnl[d] += x; tot += x; prev = v
            if last == e:
                if q > 0 and prev > 0: x = .0015 * prev * q / S0 * cost; pnl[last] -= x; tot -= x
            elif last == d1:
                x = (option(prev, n * abs(q), "S" if q > 0 else "B", cost) + (cost - 1) * option(prev, n * abs(q), "S" if q > 0 else "B", 0)) / n / S0; pnl[last] -= x; tot -= x
            vals.append((e, cp, K, q, path, last))
        tp.append((d0, tot, s))
        for d in range(d0, min(d1, D - 1)):             # nights held
            live = [(e, cp, K, q, path[d - d0]) for e, cp, K, q, path, last in vals if d < last]
            if not live: continue
            S = spot[s][d]; shocked = np.zeros(len(MOVES)); now = 0.0
            for e, cp, K, q, v in live:
                now += q * v; Sg = S * (1 + MOVES)
                end = days[e] if e < D else days[-1] + pd.Timedelta(days=21)
                left = (end - days[d]).days
                if left <= 7: val = np.maximum(Sg - K, 0) if cp == "CE" else np.maximum(K - Sg, 0)
                else:
                    f = fwd(s, e, d); iv = f[2] if f else vix[d] / 100
                    val = np.array([bs(x, K, iv * (1.0 if m < 0 else .8), (left - 1) / 365, cp) for x, m in zip(Sg, MOVES)])
                shocked += q * val
            loss = -shocked + max(now, 0)
            gap[d] += loss / S0
            side = []
            for t, sg in (("CE", 1), ("PE", -1)):
                sh = sorted([[K, -q, e] for e, cp, K, q, v in live if cp == t and q < 0], key=lambda x: sg * x[0])
                lo = [[K, q, e] for e, cp, K, q, v in live if cp == t and q > 0]
                m = 0.0
                for K, qs, e in sh:
                    for l in lo:
                        use = min(qs, l[1])
                        if use > 0 and l[2] >= e:
                            w = max(sg * (l[0] - K), 0) / S
                            later = l[2] > e
                            u = min(.13, w + (.05 if later else .02))
                            if later and (stressmargin or d + 1 >= e): u = .13
                            m += use * u; qs -= use; l[1] -= use
                    m += qs * .13
                side.append(m)
            mar[d] += max(side) + max(now, 0) / S0
    return dict(pnl=pnl, gap=np.maximum(gap.max(1), 0), mar=mar, tp=tp, modfrac=nmod / max(nleg, 1), thin=nthin / max(nleg, 1))
def summ(r, a, b):
    """Rs/yr at min(15% gap, 60% margin) sizing over entry window [a,b)"""
    tr = [t for t in r["tp"] if a <= t[0] < b]
    if len(tr) < 20: return None
    a_ = min(t[0] for t in tr); q = r["pnl"][a_:b]; y = (b - a_) / 248
    g, m = r["gap"].max(), r["mar"].max()          # size is mechanical: worst positions of the whole run
    L = min(.15 / max(g, 1e-9), .60 / max(m, 1e-9))
    x = pd.Series(q * L * C, index=days[a_:b]); yr = x.groupby(x.index.year).sum(); eq = x.cumsum()
    v = np.array([t[1] for t in tr])
    return dict(n=len(tr), y=y, bps=v.mean() * 1e4, t=v.mean() / (v.std() + 1e-15) * len(v) ** .5, gapu=g, marg=m, L=L, bind="gap" if .15 / max(g, 1e-9) <= .6 / max(m, 1e-9) else "mgn",
                rs=x.sum() / y, per_gap=q.sum() / y / max(g, 1e-9), flat=(x.sum() - sum(fo_tax(yr))) / y, slab=(x.sum() - sum(fo_tax(yr, 0))) / y,
                dd=(eq - eq.cummax().clip(lower=0)).min() / C, worst=x.min() / C)
def cyc(s, k, hold=None):
    """(d0, e, exit day) for entry k trading days before each expiry"""
    out = []
    for e in EXPS[s]:
        d0 = e - k
        if d0 < 1 or (s == "NIFTY" and days[e] < pd.Timestamp("2019-02-11")): continue
        out.append((d0, e, e if hold is None else min(d0 + hold, e)))
    return out
def nxt_exp(s, e, gap=5, monthly=False, nth=0):
    pool = MONTHLY[s] if monthly else ALLE[s]
    c = [x for x in (pool if monthly else ALLE[s]) if x > e and (x >= D or e >= D or (days[x] - days[e]).days >= gap)]
    return c[nth] if len(c) > nth else None
