"""Shared panel prep, signals, event-driven delivery simulator (FIFO = one lot per name) and tax."""
import sys; from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import numpy as np, pandas as pd
from research.money_v2.stocks import load
from research.money_v2 import costs
CAP = 2_100_000.0
P = load(); C = P["close"]; D = C.index; S = C.columns; T, M = C.shape
c = C.values.astype(float); o = P["open"].values.astype(float); h = P["high"].values.astype(float); l = P["low"].values.astype(float)
raw = P["raw"].values; be = P["be"].reindex(index=D, columns=S).fillna(False).values.astype(bool)
cf = C.ffill().values.astype(float)
prev = np.vstack([np.full(M, np.nan), cf[:-1]])
val = P["value"].rolling(60, min_periods=40).median().values
nobs = C.notna().cumsum().values
up_lock = (o >= 1.045 * prev) & (h == l); dn_lock = (o <= .955 * prev) & (h == l)
last = T - 1 - np.argmax(~np.isnan(c[::-1]), axis=0)          # last traded row per name
ma200 = C.ffill().rolling(200, min_periods=100).mean().values
dead_px = np.where(cf[last, range(M)] > ma200[last, range(M)], 1.0, 0.5)   # exit multiplier if stopped trading
# daily returns incl. death haircut (for benchmark)
R = cf / prev - 1; R[np.isnan(c)] = 0.0
for j in np.where(last < T - 1)[0]: R[last[j] + 1, j] = dead_px[j] - 1
R = np.nan_to_num(R)
elig2 = (val > 2e7) & (raw > 20) & (nobs >= 252) & ~be & ~np.isnan(c)
vrank = pd.DataFrame(np.where(elig2, val, np.nan)).rank(axis=1, ascending=False).values
def universe(u):
    if u == "all2": return elig2
    if u == "all5": return elig2 & (val > 5e7)
    a, b = {"top200": (1, 200), "mid": (201, 500), "small": (501, 1000)}[u]
    return elig2 & (vrank >= a) & (vrank <= b)
# market proxy: equal-weight daily return of top-500 by traded value (yesterday's membership)
top500 = elig2 & (vrank <= 500)
mret = np.zeros(T)
for t in range(1, T):
    m = top500[t - 1]
    if m.any(): mret[t] = R[t, m].mean()
mkt = np.cumprod(1 + mret)
gate_on = mkt > pd.Series(mkt).rolling(200, min_periods=100).mean().values     # True = invested
month_end = np.zeros(T, bool); month_end[:-1] = D.month[:-1] != D.month[1:]
lr = np.where(np.isnan(c) | np.isnan(prev), np.nan, np.log(cf / prev))
vol = pd.DataFrame(lr).rolling(252, min_periods=180).std().values * np.sqrt(248)

def z(x, m):
    v = np.where(m, x, np.nan); mu = np.nanmean(v); sd = np.nanstd(v)
    return np.clip((v - mu) / sd, -3, 3)

def signal(name, t, m):
    """Scores (higher=better) at close of row t, NaN outside mask m."""
    if t < 252: return np.full(M, np.nan)
    r = lambda a, b: cf[t - b] / cf[t - a] - 1          # return from t-a to t-b
    if name == "m121": s = r(252, 21)
    elif name == "m61": s = r(126, 21)
    elif name == "hi52": s = cf[t] / np.nanmax(cf[t - 251:t + 1], axis=0)
    elif name == "lowvol": s = -vol[t]
    elif name.startswith("nse"):
        sk = 21 if name == "nse_skip" else 0
        s = (z(r(252, sk) / vol[t], m) + z(r(126, sk) / vol[t], m)) / 2
    elif name == "blend": s = z(signal("nse", t, m), m) + z(-vol[t], m)
    elif name == "resid":
        y = np.nan_to_num(lr[t - 251:t + 1]); x = mret[t - 251:t + 1]; xd = x - x.mean()
        beta = xd @ (y - y.mean(0)) / (xd @ xd); e = y - y.mean(0) - np.outer(xd, beta)
        e = e + y.mean(0)                                 # keep alpha
        s = e[:-21].sum(0) / e[:-21].std(0)
    elif name == "strev":                                 # worst last month among top-20% momentum
        mo = np.where(m, r(252, 21), np.nan); q = np.nanquantile(mo, .8)
        s = np.where(mo >= q, -r(21, 0), np.nan)
    return np.where(m & np.isfinite(s), s, np.nan)

def order_cost(v, side, medval):
    slip = 10 if medval > 5e8 else 25 if medval > 1e8 else 50
    return costs.equity(v, 1, side, False, slip) * order_cost.mult
order_cost.mult = 1.0
TAX = [1.0]      # 0 => pre-tax run

def run(cfg, start, end, rng=None, nsell=None):
    """cfg: sig,u,n,q(months between rebalances),buf,gate. Signal at close t, trade at open t+1.
    rng+nsell -> random null: random entries, sells the same number of random names per rebalance."""
    idx = np.where((D >= start) & (D <= end))[0]; a, b = idx[0], idx[-1]
    U = universe(cfg["u"]); N = cfg["n"]
    cash = CAP; pos = {}; pend = None; sellq = set(); trades = []; eq = np.zeros(len(idx)); invested = np.zeros(len(idx))
    st_cf, lt_cf = [], []; fy_st = fy_lt = 0.0; taxes = 0.0; me = 0; sells_log = []; k_reb = 0
    def close_pos(j, t, proceeds, cost):
        nonlocal cash, fy_st, fy_lt
        p = pos.pop(j); net = proceeds - cost; cash += net; gain = net - p["basis"]
        if (D[t] - D[p["t"]]).days > 365: fy_lt += gain
        else: fy_st += gain
        trades.append((S[j], D[p["t"]], D[t], p["basis"], gain, j, p["t"], t))
    def year_tax(y):
        nonlocal fy_st, fy_lt, st_cf, lt_cf
        st, lt = fy_st, fy_lt; fy_st = fy_lt = 0.0
        st_cf = [(yy, v) for yy, v in st_cf if y - yy <= 8]; lt_cf = [(yy, v) for yy, v in lt_cf if y - yy <= 8]
        newst, newlt = max(-st, 0), max(-lt, 0); st, lt = max(st, 0), max(lt, 0)
        def use(book, amt):
            out = []
            for yy, v in book:
                x = min(v, amt); amt -= x; out.append((yy, v - x))
            return [(yy, v) for yy, v in out if v > 0], amt
        # current-year losses first, then brought forward; STCL may offset LTCG
        x = min(newst, lt); lt -= x; newst -= x
        lt_cf, lt = use(lt_cf, lt); st_cf, st = use(st_cf, st); st_cf, lt = use(st_cf, lt)
        if newst: st_cf.append((y, newst))
        if newlt: lt_cf.append((y, newlt))
        return TAX[0] * (.208 * st + .13 * max(lt - 125000, 0))
    for i, t in enumerate(idx):
        if i:
            cash *= 1 + max(cash, 0) / cash * .05 * (1 - .312 * TAX[0]) / 248 if cash > 0 else 1
            if D[t].month == 4 and D[idx[i - 1]].month == 3:
                tx = year_tax(D[t].year - 1); cash -= tx; taxes += tx
        # 1. stopped trading
        for j in [j for j in pos if t > last[j]]:
            close_pos(j, t, pos[j]["sh"] * cf[last[j], j] * dead_px[j], 0.0); sellq.discard(j)
        # 2. sells at open (carried if locked / not traded)
        if pend is not None: sellq |= pend[0]
        for j in list(sellq):
            if j not in pos: sellq.discard(j); continue
            if np.isnan(o[t, j]) or dn_lock[t, j]: continue
            v = pos[j]["sh"] * o[t, j]; close_pos(j, t, v, order_cost(v, "S", val[t - 1, j])); sellq.discard(j)
        # 3. buys at open
        if pend is not None and pend[1]:
            total = cash + sum(p["sh"] * (o[t, j] if not np.isnan(o[t, j]) else cf[t, j]) for j, p in pos.items())
            slots = N - len(pos)
            for j in pend[1]:
                if slots <= 0: break
                if j in pos or np.isnan(o[t, j]) or up_lock[t, j] or be[t, j]: continue
                alloc = min(total / N, cash / slots)
                if alloc < 2000: break
                cost = order_cost(alloc, "B", val[t - 1, j]); v = alloc - cost
                pos[j] = {"sh": v / o[t, j], "basis": alloc, "t": t}; cash -= alloc; slots -= 1
        pend = None
        hold = sum(p["sh"] * cf[t, j] for j, p in pos.items()); eq[i] = cash + hold; invested[i] = hold / eq[i]
        # 4. signal at close
        if (month_end[t] or i == 0) and t < b:
            me += 1
            if not (i == 0 or D[t].month % cfg["q"] == 0): continue
            if cfg["gate"] and not gate_on[t]:
                sells_log.append(len(pos)); pend = (set(pos), []); continue
            if rng is None:
                s = signal(cfg["sig"], t, U[t]); order = np.argsort(np.where(np.isnan(s), np.inf, -s), kind="stable")
                order = order[:np.isfinite(s).sum()]; rank = {j: r for r, j in enumerate(order)}
                sell = {j for j in pos if rank.get(j, 10**9) >= cfg["buf"] * N}
                buys = [j for j in order if j not in pos][:N]
            else:
                k = nsell[k_reb] if k_reb < len(nsell) else 0
                held = list(pos); sell = set(rng.choice(held, min(k, len(held)), replace=False)) if held and k else set()
                buys = [j for j in rng.permutation(np.where(U[t])[0]) if j not in pos][:N]
            k_reb += 1
            sells_log.append(len(sell)); pend = (sell, buys)
    # terminal liquidation value (after costs and tax)
    liq = eq[-1]
    open_gain = []
    for j, p in pos.items():
        v = p["sh"] * cf[b, j]; k = order_cost(v, "S", val[b, j]); liq -= k; g = v - k - p["basis"]
        open_gain.append(g)
        if (D[b] - D[p["t"]]).days > 365: fy_lt += g
        else: fy_st += g
        trades.append((S[j], D[p["t"]], D[b], p["basis"], g, j, p["t"], b))
    tx = year_tax(D[b].year); liq -= tx; taxes += tx
    s = pd.Series(eq, index=D[idx])
    return dict(eq=s, liq=liq, trades=pd.DataFrame(trades, columns=["sym", "in", "out", "basis", "gain", "j", "ti", "to"]),
                taxes=taxes, sells=sells_log, invested=invested.mean())

def stats(res):
    e = res["eq"]; e2 = e.copy(); e2.iloc[-1] = res["liq"]
    r = e2.pct_change(); r.iloc[0] = e2.iloc[0] / CAP - 1
    yrs = (e.index[-1] - e.index[0]).days / 365.25
    return dict(cagr=(res["liq"] / CAP) ** (1 / yrs) - 1, sharpe=r.mean() / r.std() * np.sqrt(248),
                dd=(e2 / e2.cummax() - 1).min(), wm=e2.resample("ME").last().pct_change().min(),
                inv=res["invested"], ntr=len(res["trades"]))

def ew_bench(u, start, end):
    U = universe(u); idx = np.where((D >= start) & (D <= end))[0]
    out = np.zeros(len(idx)); members = None
    for i, t in enumerate(idx):
        if members is not None: out[i] = R[t, members].mean()
        if members is None or month_end[t]: members = U[t] if U[t].any() else None
    return pd.Series(out, index=D[idx])

def rstats(r):
    e = (1 + r).cumprod(); yrs = (r.index[-1] - r.index[0]).days / 365.25
    return dict(cagr=e.iloc[-1] ** (1 / yrs) - 1, sharpe=r.mean() / r.std() * np.sqrt(248), dd=(e / e.cummax() - 1).min())

TRAIN = ("2007-01-01", "2016-12-31"); VALID = ("2017-01-01", "2021-12-31"); TEST = ("2022-01-01", "2026-12-31")
def cfg(sig="nse", u="all5", n=25, q=1, buf=2.0, gate=False): return dict(sig=sig, u=u, n=n, q=q, buf=buf, gate=gate)
