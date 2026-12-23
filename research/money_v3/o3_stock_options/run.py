"""Stock-option tests: pre-registered rule, then 7 families under nested walk-forward (train 2016..Y-1, trade Y=2020..2026).
The optimiser is an EXHAUSTIVE grid scored by the median monthly Sharpe of each set and its one-step neighbours (stronger than TPE
on these small spaces). Random book = average of every set in the grid. All t-stats are on monthly portfolio P&L."""
from itertools import product
from math import erf, erfc, log, sqrt
from pathlib import Path
import sys, numpy as np, pandas as pd
from research.money_v2.costs import fo_tax, CAPITAL, SEBI
from research.money_v2.stocks import load
H = Path(__file__).parent
T = pd.read_pickle(H / "data/rows.pkl").reset_index(drop=True)
MON = pd.period_range("2016-01", "2026-11", freq="M"); NM = len(MON); YEAR = MON.year.values
T["mi"] = MON.get_indexer(T.month); T = T[T.mi >= 0].reset_index(drop=True)
MARGIN = .22; G = .6 * CAPITAL / MARGIN        # 57L of notional = 60% margin
NN = 7
col = lambda c: T[c].to_numpy(dtype="float64") if c in T else np.full(len(T), np.nan)
S, LOT, VOL, MI, K_, IDXF = col("S"), col("lot"), col("vol_"), T.mi.to_numpy(), T.k.to_numpy(), T.idx.to_numpy()
LOT = np.where(IDXF, np.where(T.symbol.to_numpy() == "NIFTY", 65., 30.), LOT)
TIER = np.where(IDXF, .005, np.where(col("rank") <= 30, .02, .04))
BYK = {k: np.flatnonzero((K_ == k) & ~IDXF) for k in range(2, 16)}
BYKI = {(k, s): np.flatnonzero((K_ == k) & (T.symbol == s).to_numpy()) for k in range(2, 16) for s in ("NIFTY", "BANKNIFTY")}
COST = ["head"]                                  # "idx" (0.5% spread), "head" (2%/4%), "x2" (double everything)
CACHE = {}
def c(n):
    if n not in CACHE: CACHE[n] = col(n)
    return CACHE[n]
def cost(i, prem, sell, extra):
    sl = .005 if COST[0] == "idx" else TIER[i]
    slip = np.maximum(.10, sl * prem)
    v = 23.6 / LOT[i] + prem * 1.18 * (.0003553 + SEBI) + prem * (.0015 if sell else .00003) + slip * (1 + extra)
    return v * (2 if COST[0] == "x2" else 1)
def leg(i, cp, m, x, short, minc=100):
    """return per unit notional of one option held from entry to exit x, net; NaN if not tradable"""
    e, v = c(f"e{cp}{m}")[i], c(f"x{x}{cp}{m}")[i]; u = np.nan_to_num(c(f"u{x}{cp}{m}")[i])
    pnl = (e - v) if short else (v - e)
    r = (pnl - cost(i, e, short, 0) - cost(i, v, not short, u)) / S[i]
    r[~((c(f"n{cp}{m}")[i] >= minc) | IDXF[i])] = np.nan
    return r
def pair(i, m, x, short=True, wing=0):
    r = leg(i, "CE", m, x, short) + leg(i, "PE", m, x, short)
    if wing:
        if m + wing > 8: return r * np.nan
        r = r + leg(i, "CE", m + wing, x, not short, 10) + leg(i, "PE", m + wing, x, not short, 10)
    return r
def monthly(i, r, top=None, minn=3):
    """equal-notional monthly portfolio return; returns (series over MON, trades per month)"""
    ok = np.isfinite(r); i, r = i[ok], r[ok]; m = MI[i]
    if top:
        o = np.lexsort((-VOL[i], m)); m, r = m[o], r[o]
        first = np.searchsorted(m, m); sel = np.arange(len(m)) - first < top; m, r = m[sel], r[sel]
    n = np.bincount(m, minlength=NM); s = np.bincount(m, r, NM)
    out = np.where(n >= (1 if top else minn), s / np.maximum(n, 1), 0.0)
    return out, np.where(n >= (1 if top else minn), n, 0)
def quant(i, score, q, high=True):
    """mask: top (or bottom) q fraction of score within each month"""
    ok = np.isfinite(score); out = np.zeros(len(i), bool); j = np.flatnonzero(ok); m = MI[i[j]]
    o = np.lexsort((-score[j] if high else score[j], m)); ms = m[o]
    rank = np.arange(len(o)) - np.searchsorted(ms, ms); n = np.bincount(ms, minlength=NM)
    out[j[o]] = rank < np.ceil(n[ms] * q)
    return out
# ---------- families: fn(params, top) -> (monthly returns, trade counts)
def fa(p, top=None):
    k, x, m, w = p; i = BYK[k]; return monthly(i, pair(i, m, x, True, w), top)
def fb(p, top=None):
    k, x, m, q, win, meas = p; i = BYK[k]; iv, rv = c("iv")[i], c(f"rv{win}")[i]
    sc = iv / rv if meas == "ratio" else iv - rv
    s, l = pair(i, m, x, True), pair(i, m, x, False); sc = np.where(np.isfinite(s) & np.isfinite(l) & np.isfinite(sc), sc, np.nan)
    hi, lo = quant(i, sc, q, True), quant(i, sc, q, False); t = (top + 1) // 2 if top else None
    a, na = monthly(i[hi], s[hi], t); b, nb = monthly(i[lo], l[lo], t); ok = (na > 0) & (nb > 0)
    return np.where(ok, a + b, 0), np.where(ok, na + nb, 0)
_o = T.sort_values(["symbol", "k", "mi"]); _g = _o.groupby(["symbol", "k"])
JUMP = (_o.iv / _g.iv.shift(1)).where(_o.mi - _g.mi.shift(1) == 1).sort_index().to_numpy(dtype="float64")
SEASON = np.isin(T.date.dt.month.to_numpy(), (1, 4, 5, 7, 10))
def fc(p, top=None):
    season, side, th, k, x, m = p; i = BYK[k]; j = JUMP[i] > th
    if season != "all": j &= SEASON[i] == (season == "results")
    i = i[j]; return monthly(i, pair(i, m, x, side == "sell"), top)
# dispersion members: NIFTY proxy = top-N F&O stocks by trailing 126d cash value; BANKNIFTY = fixed bank list (not point-in-time)
_p = load(); _v = _p["value"].rolling(126, min_periods=60).median()
_fno = set(T.symbol)
_v = _v[[s for s in _v.columns if s in _fno]]; _r = _v.rank(axis=1, ascending=False)
_di, _si = _r.index.get_indexer(T.date), _r.columns.get_indexer(T.symbol)
CASHRANK = np.where(_si >= 0, _r.to_numpy()[_di, np.maximum(_si, 0)], np.nan)
BANKS = T.symbol.isin("HDFCBANK ICICIBANK SBIN AXISBANK KOTAKBANK INDUSINDBK BANKBARODA PNB AUBANK IDFCFIRSTB FEDERALBNK BANDHANBNK YESBANK CANBK".split()).to_numpy()
def fd(p, top=None):
    ind, direc, k, x, m, ratio, n = p; i = BYK[k]
    i = i[BANKS[i]] if ind == "BANKNIFTY" else i[CASHRANK[i] <= n]
    j = BYKI[(k, ind)]; short_idx = direc == "short_index"
    a, na = monthly(j, pair(j, m, x, short_idx), minn=1); b, nb = monthly(i, pair(i, m, x, not short_idx), top)
    ok = (na > 0) & (nb > 0); return np.where(ok, a + ratio * b, 0), np.where(ok, na + nb, 0)
def fe(p, top=None):
    k, x, m, mode, q = p; i = BYK[k]; sk = (c(f"ePE{m}")[i] - c(f"eCE{m}")[i]) / c("st")[i]
    if mode in ("rr", "rich_side"):
        putrich = sk > 0
        sp, sc_ = leg(i, "PE", m, x, True), leg(i, "CE", m, x, True)
        rich = np.where(putrich, sp, sc_)
        if mode == "rr": rich = rich + np.where(putrich, leg(i, "CE", m, x, False), leg(i, "PE", m, x, False))
        sel = quant(i, np.where(np.isfinite(rich), np.abs(sk), np.nan), q, True)
    else:
        rich = pair(i, m, x, True); sel = quant(i, np.where(np.isfinite(rich), sk, np.nan), q, mode == "strangle_hi")
    return monthly(i[sel], rich[sel], top)
def futcost(i, x):   # per notional, round trip, stock future: STT 0.05% sell, txn, stamp, 3 bps (top30) / 5 bps slippage each side
    v = .0005 + .00002 + 2 * .0000183 * 1.18 + 2 * np.where(TIER[i] <= .02, 3e-4, 5e-4) + 47.2 / (S[i] * LOT[i])
    return v * (2 if COST[0] == "x2" else 1)
DAYS = {x: None for x in (1, 2, 4)}
def fut(i, x):
    held = (T.expiry - T.date).dt.days.to_numpy()[i] - x * 1.4
    return c(f"S{x}")[i] / S[i] - 1 - .065 * held / 365 - futcost(i, x)     # futures long = spot move minus carry
def ff(p, top=None, call=True, stock=True):
    k, x, m, n = p; i = BYK[k]; r = leg(i, "CE", m, x, True)
    i, r = i[np.isfinite(r)], r[np.isfinite(r)]
    tot = (r if call else 0) + (fut(i, x) if stock else 0)
    return monthly(i, tot, min(n, top) if top else n)
XS, KK = (1, 2, 4), (3, 5, 8, 10, 15)
FAM = {
 "a_strangle": (fa, [tuple(range(3, 16)), XS, (0, 1, 2, 3, 4, 5), (0, 2, 4)], (5, 1, 3, 0)),
 "b_iv_rv_LS": (fb, [KK, XS, (0, 1, 2), (.1, .2, .33), (10, 20, 60), ("ratio", "diff")], (5, 1, 0, .2, 20, "ratio")),
 "c_earnings": (fc, [("results", "non", "all"), ("sell", "buy"), (1.0, 1.15, 1.3, 1.5), KK, XS, (0, 2, 3)], ("results", "sell", 1.15, 5, 1, 0)),
 "d_dispersion": (fd, [("NIFTY", "BANKNIFTY"), ("short_index", "long_index"), KK, XS, (0, 2), (.5, 1.0), (10, 25, 50)], ("NIFTY", "short_index", 10, 1, 0, 1.0, 25)),
 "e_skew": (fe, [KK, XS, (1, 2, 3), ("rr", "rich_side", "strangle_hi", "strangle_lo"), (.1, .2, .33, 1.0)], (5, 1, 2, "rr", .2)),
 "f_covered_call": (ff, [(5, 8, 10, 15), XS, (1, 2, 3, 4), (5, 7, 15, 30)], (15, 1, 2, 7)),
 "g_buy_cheap": (None, [(.6, .8, 1.0, 1.2), (10, 20, 60), KK, XS, (0, 1, 2)], (.8, 20, 10, 1, 0)),
}
def fg(p, top=None):
    th, win, k, x, m = p; i = BYK[k]; i = i[c("iv")[i] < th * c(f"rv{win}")[i]]; return monthly(i, pair(i, m, x, False), top)
FAM["g_buy_cheap"] = (fg,) + FAM["g_buy_cheap"][1:]
def sh(x): return x.mean() / x.std() * sqrt(12) if x.std() > 0 else -9.0
def tstat(x): return x.mean() / x.std(ddof=1) * sqrt(len(x)) if x.std() > 0 else 0.0
TEST = YEAR >= 2020
def money(r, g):
    p = pd.Series(r[TEST] * g, index=MON[TEST]); yr = p.groupby(p.index.year).sum(); n = TEST.sum() / 12; eq = p.cumsum()
    return dict(Rs_yr=round(p.sum() / n), flat=round((p.sum() - sum(fo_tax(yr))) / n), noinc=round((p.sum() - sum(fo_tax(yr, 0))) / n),
                t=round(tstat(p.values), 2), worst_m=round(p.min()), DD=round((eq - eq.cummax().clip(lower=0)).min()), top_yr=round(yr.max() / yr.sum(), 2) if yr.sum() > 0 else None)
def run_family(name):
    fn, axes, default = FAM[name]; cfg = list(product(*[range(len(a)) for a in axes]))
    par = lambda z: tuple(a[j] for a, j in zip(axes, z))
    cfg = [z for z in cfg if not (name in ("a_strangle",) and par(z)[1] >= par(z)[0])]
    COST[0] = "head"; res = [fn(par(z)) for z in cfg]; R = np.array([r for r, n in res]); N = np.array([n for r, n in res]); pos = {z: j for j, z in enumerate(cfg)}
    nb = [[j] + [pos[y] for d in range(len(axes)) for s in (-1, 1) if (y := z[:d] + (z[d] + s,) + z[d + 1:]) in pos] for j, z in enumerate(cfg)]
    pick = {}
    for Y in range(2020, 2027):
        tr = YEAR < Y; s = np.array([sh(x) for x in R[:, tr]]); okk = (N[:, tr].sum(1) >= 200) & ((N[:, tr] > 0).sum(1) >= 24)
        s = np.where(okk, s, -9); sm = np.array([np.median(s[b]) if okk[j] else -9 for j, b in enumerate(nb)]); pick[Y] = int(sm.argmax())
    di = cfg.index(tuple(a.index(v) for a, v in zip(axes, default))); rng = np.random.default_rng(7)
    rnd = {Y: int(rng.integers(len(cfg))) for Y in range(2020, 2027)}
    def stitch(choose, top, cm="head"):
        COST[0] = cm; out = np.zeros(NM)
        for Y in range(2020, 2027): out[YEAR == Y] = fn(par(cfg[choose[Y]]), top)[0][YEAR == Y]
        COST[0] = "head"; return out
    out = {}
    dd = {Y: di for Y in range(2020, 2027)}
    for top, lab in ((None, "broad"), (NN, "7names")):
        for bk, ch in (("opt", pick), ("def", dd), ("rnd1", rnd)): out[lab, bk] = stitch(ch, top)
        for cm in ("idx", "x2"): out[lab, "opt_" + cm] = stitch(pick, top, cm); out[lab, "def_" + cm] = stitch(dd, top, cm)
    out["broad", "rndavg"] = np.where(TEST, R.mean(0), 0)
    picks = {Y: par(cfg[j]) for Y, j in pick.items()}
    nulls = dict(n_cfg=len(cfg), evals=len(cfg) * 7, pos_test=round(float((R[:, TEST].mean(1) > 0).mean()), 2), best_insample_sh=round(float(max(sh(x) for x in R[:, ~TEST])), 2))
    return out, picks, nulls
if __name__ == "__main__":
    ALL = {}
    for name in FAM:
        out, picks, info = run_family(name); ALL[name] = (out, picks, info)
        print(f"\n== {name} {info}"); print("picks", picks)
        for k_, r in out.items():
            print(f"{k_[0]:6s} {k_[1]:8s} sh {sh(r[TEST]):5.2f}", money(r, G), flush=True)
    pd.to_pickle(ALL, H / "data/results.pkl")
