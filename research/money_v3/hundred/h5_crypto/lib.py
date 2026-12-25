"""Shared panel + backtester. A weight set at bar boundary t uses data up to t only and trades at the open of the next bar
(signal arrays are lagged inside `panel`); it earns open->open, pays funding, cost per unit turnover."""
import json, os
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
X = ROOT / "data" / "crypto_extra"
NPY = ROOT / "research/money_v2/v3_crypto_hourly/data"
CAP, TAX = 2_100_000, 0.312
T0, TEND = pd.Timestamp("2020-01-01"), pd.Timestamp("2026-12-01")
TIMES = pd.date_range(T0, TEND, freq="h", inclusive="left")
TRAIN = (pd.Timestamp("2020-07-01"), pd.Timestamp("2025-01-01"))
TEST = (pd.Timestamp("2025-01-01"), TEND)
EXCL = {'BLUEBIRDUSDT','DEFIUSDT','USD1USDT','BTCDOMUSDT','ALLUSDT','USDCUSDT','FOOTBALLUSDT','USDEUSDT','FDUSDUSDT','BUSDUSDT','TUSDUSDT'}
SYMS = sorted(p.stem for p in (ROOT / "data/crypto_1h").glob("*.parquet") if p.stem not in EXCL)

def low():
    f = X / "L.npy"
    if not f.exists():
        L = np.full((len(TIMES), len(SYMS)), np.nan, np.float32)
        for j, s in enumerate(SYMS):
            d = pd.read_parquet(ROOT / f"data/crypto_1h/{s}.parquet", columns=["ts", "low", "qv"])
            d = d[(d.qv > 0) & (d.ts >= T0) & (d.ts < TEND)]
            L[((d.ts - T0) // pd.Timedelta("1h")).to_numpy(), j] = d.low
        np.save(f, L)
    return np.load(f)

def raw(k):
    return np.load(NPY / f"{k}.npy")

def tradfi_mask():
    """Stock/ETF/commodity perps: weekend volume collapses. Judged on first 60 days traded."""
    qv = raw("qv"); wk = np.asarray(TIMES.dayofweek >= 5); bad = []
    for j in range(len(SYMS)):
        i = np.flatnonzero(np.isfinite(qv[:, j]))[:24 * 60]
        if len(i) and i[0] > 24 * 1800 and wk[i].any() and (~wk[i]).any():
            bad.append(np.nanmean(qv[i[wk[i]], j]) < 0.3 * np.nanmean(qv[i[~wk[i]], j]))
        else:
            bad.append(False)
    return np.array(bad)

class Panel:
    """Bars of `step` hours. O[i]=open of bar i. All features at row i use bars < i (known at O[i], trade assumed at O[i]
    plus slippage; with step>=4 the one-tick delay is covered by the slippage charge; `lag=1` adds a full bar)."""
    def __init__(self, step=24, top=150):
        self.step = step
        O, C, qv, F, tb = (raw(k) for k in ("O", "C", "qv", "F", "tb"))
        keep = ~tradfi_mask()
        if top:                                   # only symbols ever in the top-`top` by trailing 30d volume
            dq = np.nansum(qv[: len(qv) // 24 * 24].reshape(-1, 24, qv.shape[1]), 1)
            r = pd.DataFrame(dq).replace(0, np.nan).rolling(30, min_periods=15).median().rank(axis=1, ascending=False)
            keep &= (r.min() <= top).to_numpy()
        n = len(TIMES) // step
        self.t = TIMES[::step][:n]
        def blk(a): return a[: n * step][:, keep].reshape(n, step, -1)
        o = blk(O); c = blk(C)
        traded = np.isfinite(o)
        first = np.where(traded.any(1), traded.argmax(1), 0)
        self.O = np.take_along_axis(o, first[:, None, :], 1)[:, 0, :]
        self.live = np.isfinite(self.O)
        cf = pd.DataFrame(c.reshape(n * step, -1)).ffill().to_numpy(np.float32).reshape(n, step, -1)
        self.C = np.where(self.live, cf[:, -1, :], np.nan)
        lastc = np.vstack([np.full((1, cf.shape[2]), np.nan, np.float32), cf[:-1, -1, :]])
        self.P = np.where(self.live, self.O, lastc)            # mark for dead bars
        self.qv = np.nansum(blk(qv), 1)
        self.tb = np.nansum(blk(tb), 1)
        f = blk(F).sum(1)
        self.F = f                                             # funding paid inside bar i
        nx = np.vstack([self.P[1:], self.P[-1:]])
        with np.errstate(invalid="ignore", divide="ignore"):
            self.R = np.nan_to_num(nx / self.P - 1).astype(np.float32)   # return of holding bar i
        self.syms = [s for s, k in zip(SYMS, keep) if k]
        # liquidity rank from prior 30 days of dollar volume
        d = max(1, 24 // step)
        liq = pd.DataFrame(self.qv).replace(0, np.nan).rolling(30 * d, min_periods=15 * d).median().shift(1)
        liq = liq.where(pd.DataFrame(self.live).shift(1).fillna(False).astype(bool))
        self.rank = liq.rank(axis=1, ascending=False, method="first").to_numpy(np.float32)
        r = self.rank
        self.cost = np.where(r <= 10, 6.9e-4, np.where(r <= 50, 8.9e-4, 13.9e-4)).astype(np.float32)
        self.j = {s: k for k, s in enumerate(self.syms)}
        self.bpd = d

    def lag(self, a, k=1):
        out = np.full_like(a, np.nan, dtype=np.float32)
        out[k:] = a[:-k]
        return out

def tstat(x):
    s = x.std()
    return 0.0 if s == 0 or len(x) < 30 else float(x.mean() / s * np.sqrt(len(x)))

def sim(p, W, cm=1.0):
    """returns per-bar per-symbol pnl (fraction of capital)."""
    W = np.nan_to_num(W).astype(np.float32)
    prev = np.vstack([np.zeros((1, W.shape[1]), np.float32), W[:-1]])
    gross = W * p.R
    fund = -W * p.F
    cost = np.abs(W - prev) * p.cost * cm
    return gross + fund - cost, gross, cost

def daily(p, v):
    s = pd.Series(v, index=p.t)
    return s.resample("D").sum()

def taxes(p, W, net, mask):
    """after-tax Rs/yr: netted 31.2% per Apr-Mar year, and no-offset (each winning episode taxed, losses ignored)."""
    idx = np.flatnonzero(mask); w = np.nan_to_num(W[idx]); v = net[idx]
    yrs = (p.t[idx[-1]] - p.t[idx[0]]).days / 365.25
    fy = (p.t[idx] - pd.DateOffset(months=3)).year
    pre = v.sum() / yrs * CAP
    tn = sum(max(v[fy == y].sum(), 0) for y in np.unique(fy)) * TAX / yrs * CAP
    sg = np.sign(w)
    chg = np.vstack([np.ones((1, sg.shape[1]), bool), sg[1:] != sg[:-1]])
    chg |= np.r_[True, fy[1:] != fy[:-1]][:, None]
    ep = np.cumsum(chg.T.ravel()) - 1
    s = np.bincount(ep, weights=v.T.ravel())
    tg = s[s > 0].sum() * TAX / yrs * CAP
    return pre, pre - tn, pre - tg

def stats(p, W, win):
    net, g, c = sim(p, W)
    d = daily(p, net.sum(1))
    d = d[(d.index >= win[0]) & (d.index < win[1])]
    m = (p.t >= win[0]) & (p.t < win[1])
    pre, nt, no = taxes(p, W, net, m)
    eq = d.cumsum()
    turn = float(np.abs(np.diff(np.nan_to_num(W[m]), axis=0)).sum())
    yrs = len(d) / 365.25
    return dict(t=tstat(d.to_numpy()), pre=pre, net_tax=nt, nooff=no,
                x2=pre - float(c[m].sum()) / yrs * CAP, dd=float((eq - eq.cummax()).min()), worst=float(d.min()),
                bps=float(net[m].sum() / turn * 1e4) if turn else 0.0, turn=turn / yrs), d

def fast(p, W):
    """daily portfolio returns only (for selection across many variants)."""
    W = np.nan_to_num(W).astype(np.float32)
    v = np.einsum("ij,ij->i", W, p.R - p.F)
    v -= np.einsum("ij,ij->i", np.abs(np.diff(W, axis=0, prepend=0)), p.cost)
    return daily(p, v)

# ---------- selection with overlays ----------
def gates(p):
    """Boolean per-bar gates known at bar start."""
    b = pd.Series(p.P[:, p.j["BTCUSDT"]], index=p.t).ffill()
    d = max(1, 24 // p.step); prev = b  # P is the open of the bar: known
    ma = prev.rolling(200 * d, min_periods=50 * d).mean()
    vol = prev.pct_change().rolling(30 * d, min_periods=10 * d).std()
    vm = vol.rolling(365 * d, min_periods=60 * d).median()
    f = pd.Series(np.where(p.rank <= 30, p.F, np.nan).astype(float).mean(1) if False else np.nanmean(np.where(p.rank <= 30, p.F, np.nan), axis=1), index=p.t)
    f7 = f.rolling(7 * d, min_periods=d).mean().shift(1)
    wk = p.t.dayofweek >= 5
    return {"all": np.ones(len(p.t), bool), "bull": (prev > ma).to_numpy(), "bear": (prev < ma).to_numpy(),
            "hivol": (vol > vm).to_numpy(), "lovol": (vol <= vm).to_numpy(),
            "hifund": (f7 > 1e-4 * p.step / 8).to_numpy(), "lofund": (f7 <= 1e-4 * p.step / 8).to_numpy(),
            "wkend": np.asarray(wk), "wkday": np.asarray(~wk)}

def side(W, s):
    if s == "ls": return W
    return np.clip(W, 0, None) if s == "long" else np.clip(W, None, 0)

def stress(p, idea, W):
    net = sim(p, W)[0]; d = daily(p, net.sum(1)); d = d[d.index >= TRAIN[0]]
    by = d.groupby(d.index.year).sum() * CAP
    te = lambda x: (round(tstat(x[x.index >= TEST[0]].to_numpy()), 2), round(float(x[x.index >= TEST[0]].sum()) / ((TEND - TEST[0]).days / 365.25) * CAP))
    tot = net[p.t >= TRAIN[0]].sum(0); best = np.argsort(-tot)[:10]; W2 = W.copy(); W2[:, best] = 0
    l18 = d[d.index >= TEND - pd.DateOffset(months=18)].sum() * CAP
    print(f"STRESS {idea}: test {te(d)} | x2 {te(daily(p, sim(p, W, 2)[0].sum(1)))} | lag1 {te(daily(p, sim(p, np.nan_to_num(p.lag(W)))[0].sum(1)))} | drop10 {te(daily(p, sim(p, W2)[0].sum(1)))} | last18m Rs {l18:.0f} | years",
          {int(a): round(b / 1e3) for a, b in by.items()}, "(Rs000)", flush=True)

def select(p, idea, variants, default, overlay=True, note="", seen=""):
    """variants: {name: fn()->W}. Pick best TRAIN t over variants x gates x sides; TEST run once for the pick, the
    default, and the median of all variants (a 'random parameter' book)."""
    G = gates(p)
    rows = []
    for name, fn in variants.items():
        W = np.nan_to_num(fn()).astype(np.float32)
        for sd in (("ls", "long", "short") if overlay else ("ls",)):
            Ws = side(W, sd)
            if sd != "ls" and (not Ws.any() or np.array_equal(Ws, W)): continue
            for gn in (G if overlay else ["all"]):
                Wg = Ws if gn == "all" else Ws * G[gn][:, None]
                d = fast(p, Wg)
                tr = d[(d.index >= TRAIN[0]) & (d.index < TRAIN[1])]
                te = d[(d.index >= TEST[0])]
                act = (tr != 0).mean()
                rows.append((name, sd, gn, tstat(tr.to_numpy()) if act > 0.05 else -9, tr.sum(), tstat(te.to_numpy()), te.sum()))
    r = pd.DataFrame(rows, columns=["v", "side", "gate", "t_tr", "r_tr", "t_te", "r_te"])
    r.to_csv(HERE / "variants" / f"{idea}.csv", index=False, float_format="%.4g")
    base = r[(r.side == "ls") & (r.gate == "all")]
    picks = {"pick": r.loc[r.t_tr.idxmax()], "base": base.loc[base.t_tr.idxmax()]}
    out = {}
    for k, q in picks.items():
        W = np.nan_to_num(variants[q.v]()).astype(np.float32)
        W = side(W, q.side)
        if q.gate != "all": W = W * G[q.gate][:, None]
        a, _ = stats(p, W, TRAIN); b, d = stats(p, W, TEST)
        net = sim(p, W)[0]
        m = p.t >= TEST[0]
        lag = stats(p, p.lag(W), TEST)[0]["pre"]
        out[k] = (q, a, b, d, stats(p, W, TRAIN)[1], lag, float(net[m].min()))
        if k == "pick": stress(p, idea, W)
    dflt = base[base.v == default].iloc[0]
    extra = dict(n=len(r), med_te=float(base.t_te.median()), dflt_te=float(dflt.t_te), pos_te=float((base.r_te > 0).mean()))
    for k, (q, a, b, d, dtr, lag, wn) in out.items():
        extra.update(lag=lag, wname=wn)
        report(idea + ("" if k == "pick" else "b"), f"{q.v}|{q.side}|{q.gate}", extra, a, b, d, dtr, note, seen)

def report(idea, pick, extra, a, b, d, dtr, note="", seen=""):
    ok = b["t"] > 3 and b["x2"] > 0 and b["nooff"] > 0.12 * CAP
    near = b["t"] > 1.3 and a["t"] > 2 and b["net_tax"] > 0 and b["x2"] > 0
    verdict = "pass" if ok else "shelf" if near else "fail"
    row = dict(id=idea, pick=pick, n_variants=extra.get("n", 1), t_train=round(a["t"], 2), t_test=round(b["t"], 2),
               net_bps=round(b["bps"], 1), Rs_per_yr_on_21L_pre_tax=round(b["pre"]), Rs_after_tax=round(b["net_tax"]),
               Rs_no_offset=round(b["nooff"]), x2cost_Rs=round(b["x2"]), maxDD=round(b["dd"], 3), gap_loss=round(b["worst"], 3),
               corr_with_NIFTY=np.nan, med_variant_t_test=round(extra.get("med_te", np.nan), 2),
               default_t_test=round(extra.get("dflt_te", np.nan), 2), frac_variants_pos_test=round(extra.get("pos_te", np.nan), 2),
               verdict=verdict, note=note)
    pd.concat([dtr, d]).mul(CAP).rename("pnl_rs").rename_axis("date").to_csv(HERE / "daily" / f"daily_{idea}.csv", float_format="%.0f")
    f = HERE / "results.csv"
    old = pd.read_csv(f) if f.exists() else pd.DataFrame()
    if len(old): old = old[old.id != idea]
    pd.concat([old, pd.DataFrame([row])]).to_csv(f, index=False)
    print(f"{idea} {pick} n={row['n_variants']} t={row['t_train']}/{row['t_test']} pre={b['pre']/1e5:.2f}L tax={b['net_tax']/1e5:.2f}L nooff={b['nooff']/1e5:.2f}L x2={b['x2']/1e5:.2f}L dd={b['dd']:.2f} med={row['med_variant_t_test']} {verdict}", flush=True)

def xs(sig, uni, q=0.2, hold=1, gross=1.0, minn=10):
    """cross-sectional long top / short bottom quantile of `sig` within boolean universe, staggered over `hold` bars."""
    s = np.where(uni & np.isfinite(sig), sig, np.nan)
    n = np.isfinite(s).sum(1)
    o = np.argsort(np.argsort(np.where(np.isfinite(s), s, np.inf), axis=1, kind="stable"), axis=1)
    k = np.maximum((n * q).astype(int), 1)[:, None]
    lo = (o < k) & np.isfinite(s); hi = (o >= n[:, None] - k) & np.isfinite(s)
    W = ((hi.astype(np.float32) - lo) / (2 * k / gross)).astype(np.float32)
    W[n < minn] = 0
    return smooth(W, hold)

def smooth(W, hold):
    if hold <= 1: return W
    c = np.cumsum(np.nan_to_num(W), axis=0, dtype=np.float32 if len(W) < 3000 else np.float64)
    out = c.copy(); out[hold:] -= c[:-hold]
    return (out / hold).astype(np.float32)

def every(W, k):
    """only change positions every k bars."""
    return W[(np.arange(len(W)) // k) * k]

def roll(a, n, how="mean", mp=None):
    r = pd.DataFrame(a).rolling(n, min_periods=mp or max(2, n // 2))
    return getattr(r, how)().to_numpy(np.float32)
