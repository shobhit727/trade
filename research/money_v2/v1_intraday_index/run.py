"""v1 intraday index futures research. Stages: python run.py train  -> train_table.csv + frozen.json (selection by rule)
                                              python run.py test   -> reads frozen.json, runs TEST once, writes daily.csv, REPORT numbers.
Index levels, traded as futures with costs.future(). TRAIN 2022-01..2024-06, TEST 2024-07+."""
import sys, json, itertools
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]; sys.path.insert(0, str(ROOT))
from research.money_v2 import costs as K
CAP = K.CAPITAL; SPLIT = pd.Timestamp("2024-07-01"); NB = 375; X = 360  # X = bar index of 15:15
DATA = ROOT / "data" / "intraday"

def load(sym):
    d = pd.read_parquet(DATA / f"{sym}_1m.parquet", columns=["ts", "open", "high", "low", "close"]).sort_values("ts")
    t = d.ts.dt.hour * 60 + d.ts.dt.minute - 555
    d = d[(t >= 0) & (t < NB)].assign(m=t, day=d.ts.dt.normalize())
    n = d.groupby("day").size(); d = d[d.day.isin(n[n >= 300].index)]
    days = np.array(sorted(d.day.unique())); di = np.searchsorted(days, d.day.values)
    A = {}
    for c in ["open", "high", "low", "close"]:
        M = np.full((len(days), NB), np.nan); M[di, d.m.values] = d[c].values; A[c] = M
    C = pd.DataFrame(A["close"]).ffill(axis=1).values
    O = np.where(np.isnan(A["open"]), np.roll(C, 1, axis=1), A["open"]); O[:, 0] = np.where(np.isnan(A["open"][:, 0]), C[:, 0], A["open"][:, 0])
    H = np.where(np.isnan(A["high"]), np.maximum(O, C), A["high"]); L = np.where(np.isnan(A["low"]), np.minimum(O, C), A["low"])
    return days, O, H, L, C

days, O, H, L, C = load("NIFTY"); D = len(days)
dow = pd.DatetimeIndex(days).dayofweek.values
prevC = np.r_[np.nan, C[:-1, -1]]

def expiry_days():
    s = pd.Series(np.arange(D), index=pd.DatetimeIndex(days)); out = []
    for _, g in s.groupby([pd.DatetimeIndex(days).isocalendar().year.values, pd.DatetimeIndex(days).isocalendar().week.values]):
        nom = 3 if g.index[0] < pd.Timestamp("2025-09-01") else 1
        ok = g[g.index.dayofweek <= nom]
        if len(ok) and ok.index[-1].dayofweek == nom or (len(ok) and len(g) < 5): out.append(ok.iloc[-1])
        elif len(ok): out.append(ok.iloc[-1])
    return np.array(out)
EXP = expiry_days(); isexp = np.zeros(D, bool); isexp[EXP] = True

# VIX (optional)
try:
    v = pd.read_parquet(DATA / "VIX_1m.parquet", columns=["ts", "close"]).sort_values("ts")
    vd = v.groupby(v.ts.dt.normalize()).close.last().reindex(days).ffill()
    vprev = vd.shift(1); vhi = (vprev > vprev.rolling(60, min_periods=20).median().shift(0)).values & vprev.notna().values
    HAVE_VIX = True
except Exception:
    HAVE_VIX = False; vhi = np.ones(D, bool)

def mov(w):  # |close of bar w-1 / open -1| per day
    return np.abs(C[:, w - 1] / O[:, 0] - 1)
def trail14(x):  # mean of previous 14 days
    s = pd.Series(x).rolling(14, min_periods=14).mean().shift(1).values; return s

# trade = (entry_day, entry_px, exit_day, exit_px, dir)
def T(rows): return pd.DataFrame(rows, columns=["ed", "ep", "xd", "xp", "dir"])

def s_orb(N, vixf=False):
    rows = []; hi = H[:, :N].max(1); lo = L[:, :N].min(1)
    for d in range(D):
        if vixf and not vhi[d]: continue
        done = False
        for m in range(N, 316):
            if C[d, m] > hi[d] or C[d, m] < lo[d]:
                dr = 1 if C[d, m] > hi[d] else -1; ep = O[d, m + 1]; stop = lo[d] if dr == 1 else hi[d]; xp = O[d, X]
                for k in range(m + 1, X):
                    if (dr == 1 and L[d, k] <= stop) or (dr == -1 and H[d, k] >= stop): xp = min(stop, O[d, k]) if dr == 1 else max(stop, O[d, k]); break
                rows.append((d, ep, d, xp, dr)); break
    return T(rows)

def s_fixed(fn, entry, exit_):  # fn(d)->dir (0 none); trade O[entry]->O[exit]
    rows = [(d, O[d, entry], d, O[d, exit_], dr) for d in range(D) if (dr := fn(d))]
    return T(rows)

def s_mom(sig, entry, vixf=False):
    # sig: ('first30',) ret open->bar 29 close; ('to', m) ret open->bar m-1 close; exit at 15:25 (bar 370)
    def fn(d):
        if vixf and not vhi[d]: return 0
        r = C[d, 29] / O[d, 0] - 1 if sig == "first30" else C[d, sig] / O[d, 0] - 1
        return int(np.sign(r))
    return s_fixed(fn, entry, 370)

def s_gap(thr, follow):
    def fn(d):
        if d == 0: return 0
        g = O[d, 0] / prevC[d] - 1
        if abs(g) < thr: return 0
        return int(np.sign(g)) * (1 if follow else -1)
    return s_fixed(fn, 1, X)

def s_mr(w, k):
    base = trail14(mov(w))
    def fn(d):
        if np.isnan(base[d]): return 0
        r = C[d, w - 1] / O[d, 0] - 1
        return -int(np.sign(r)) if abs(r) > k * base[d] else 0
    return s_fixed(fn, w, X)

def s_overnight(long_, overnight, short=False, vixf=False):
    rows = []
    for d in range(D):
        if vixf and not vhi[d]: continue
        dr = -1 if short else 1
        if overnight:
            if d + 1 < D: rows.append((d, O[d, X], d + 1, O[d + 1, 5], dr))
        else: rows.append((d, O[d, 5], d, O[d, X], dr))
    return T(rows)

def s_exp(kind):
    rows = []
    for d in range(D):
        if kind in ("long", "short") and isexp[d]: rows.append((d, O[d, 5], d, O[d, X], 1 if kind == "long" else -1))
        if kind == "eve" and d + 1 < D and isexp[d + 1]: rows.append((d, O[d, X], d + 1, O[d + 1, 5], 1))
        if kind == "mom" and isexp[d]:
            r = C[d, 314] / O[d, 0] - 1; rows.append((d, O[d, 315], d, O[d, 370], int(np.sign(r))))
    return T(rows)

def s_vband(mult, step, vixf=False):
    mv = np.abs(C / O[:, [0]] - 1); sig = pd.DataFrame(mv).rolling(14, min_periods=14).mean().shift(1).values
    rows = []; chk = list(range(step - 1, 345, step))  # decision at close of these bars (>= 09:45 start by filter below)
    chk = [m for m in chk if m >= 29]
    for d in range(1, D):
        if np.isnan(sig[d, 0]) or (vixf and not vhi[d]): continue
        ref_hi = max(O[d, 0], prevC[d]); ref_lo = min(O[d, 0], prevC[d])
        pos = 0; used = {1: False, -1: False}; ep = 0
        for m in chk:
            ub = ref_hi * (1 + mult * sig[d, m]); lb = ref_lo * (1 - mult * sig[d, m]); c = C[d, m]
            if pos == 1 and c < ub: rows.append((d, ep, d, O[d, m + 1], 1)); pos = 0
            elif pos == -1 and c > lb: rows.append((d, ep, d, O[d, m + 1], -1)); pos = 0
            if pos == 0:
                if c > ub and not used[1]: pos = 1; used[1] = True; ep = O[d, m + 1]
                elif c < lb and not used[-1]: pos = -1; used[-1] = True; ep = O[d, m + 1]
        if pos: rows.append((d, ep, d, O[d, X], pos))
    return T(rows)

CONFIGS = {  # name: (family, thunk)
    **{f"orb{n}": ("orb", (lambda n=n: s_orb(n))) for n in (15, 30, 60)},
    "mom_f30_1430": ("mom", lambda: s_mom("first30", 316)), "mom_f30_1500": ("mom", lambda: s_mom("first30", 345)),
    "mom_to1430_1431": ("mom", lambda: s_mom(315, 316)), "mom_to1500_1501": ("mom", lambda: s_mom(345, 346)),
    "gap_fade_.25": ("gap", lambda: s_gap(.0025, False)), "gap_fade_.5": ("gap", lambda: s_gap(.005, False)),
    "gap_follow_.25": ("gap", lambda: s_gap(.0025, True)), "gap_follow_.5": ("gap", lambda: s_gap(.005, True)),
    "mr30_1.5": ("mr", lambda: s_mr(30, 1.5)), "mr30_2.5": ("mr", lambda: s_mr(30, 2.5)),
    "mr60_1.5": ("mr", lambda: s_mr(60, 1.5)), "mr60_2.5": ("mr", lambda: s_mr(60, 2.5)),
    "on_long": ("overnight", lambda: s_overnight(1, True)), "on_short": ("overnight", lambda: s_overnight(1, True, True)),
    "intra_long": ("overnight", lambda: s_overnight(1, False)), "intra_short": ("overnight", lambda: s_overnight(1, False, True)),
    "vb_0.8_30": ("vband", lambda: s_vband(.8, 30)), "vb_1.0_30": ("vband", lambda: s_vband(1.0, 30)),
    "vb_1.2_30": ("vband", lambda: s_vband(1.2, 30)), "vb_1.0_15": ("vband", lambda: s_vband(1.0, 15)),
    "exp_long": ("expiry", lambda: s_exp("long")), "exp_short": ("expiry", lambda: s_exp("short")),
    "exp_eve_long": ("expiry", lambda: s_exp("eve")), "exp_mom1430": ("expiry", lambda: s_exp("mom")),
}
if HAVE_VIX:
    CONFIGS.update({"orb30_vixhi": ("vix", lambda: s_orb(30, True)), "vb_1.0_30_vixhi": ("vix", lambda: s_vband(1.0, 30, True)),
                    "mom_to1430_vixhi": ("vix", lambda: s_mom(315, 316, True)), "on_long_vixhi": ("vix", lambda: s_overnight(1, True, False, True))})
assert len(CONFIGS) <= 40

def cost_frac(tr, lev=1.0, mult=1.0):
    out = np.empty(len(tr))
    for i, (ep, xp, dr) in enumerate(zip(tr.ep.values, tr.xp.values, tr.dir.values)):
        q = lev * CAP / ep; se, sx = ("B", "S") if dr == 1 else ("S", "B")
        out[i] = mult * (K.future(ep, q, se) + K.future(xp, q, sx)) / (ep * q)
    return out

def daily(tr, lev=1.0, mult=1.0, carry=0.0):
    """P&L in Rs on CAP per exit day (full-length D array). Gross fraction * lev * CAP minus costs."""
    g = tr.dir.values * (tr.xp.values / tr.ep.values - 1)
    if carry: g = g - tr.dir.values * carry * (days[tr.xd.values] - days[tr.ed.values]).astype("timedelta64[D]").astype(float) / 365.0
    net = (g - cost_frac(tr, lev, mult)) * lev * CAP
    p = np.zeros(D); np.add.at(p, tr.xd.values, net); return p

def stats(p, mask, lev=1.0):
    x = p[mask]; eq = CAP + np.cumsum(x); pk = np.maximum.accumulate(np.r_[CAP, eq])[1:]
    dd = ((pk - eq) / pk).max() if len(x) else 0
    sd = x.std(); yrs = mask.sum() / 244
    return dict(rs_yr=x.sum() / yrs, ret_yr=x.sum() / yrs / CAP, sharpe=x.mean() / sd * np.sqrt(244) if sd > 0 else 0,
                t=x.mean() / sd * np.sqrt(len(x)) if sd > 0 else 0, maxdd=dd, worst_day=x.min(), worst_month=pd.Series(x, index=days[mask]).resample("ME").sum().min())

def aftertax(p, mask):
    s = pd.Series(p[mask], index=days[mask]); fy = s.groupby(np.where(s.index.month >= 4, s.index.year, s.index.year - 1)).sum().values
    yrs = mask.sum() / 244
    return {"flat": (fy.sum() - sum(K.fo_tax(list(fy)))) / yrs, "slab": (fy.sum() - sum(K.fo_tax(list(fy), 0.0))) / yrs}

TRAIN = days < SPLIT; TEST = ~TRAIN

def luck(tr, mask_days, n=2000, seed=1):
    """Signal strategies: same trades and hold windows, direction randomly signed. Single-direction (always long/short)
    strategies: random entry days, same count, same entry/exit minute and hold."""
    rng = np.random.default_rng(seed); sub = tr[mask_days[tr.xd.values]]
    g = sub.xp.values / sub.ep.values - 1; c = cost_frac(sub); obs = (sub.dir.values * g - c).mean()
    if sub.dir.nunique() > 1:
        null = np.array([(rng.choice([-1, 1], len(g)) * g - c).mean() for _ in range(n)])
    else:
        t0 = sub.iloc[0]; e = int(np.where(O[int(t0.ed)] == t0.ep)[0][0]); x = int(np.where(O[int(t0.xd)] == t0.xp)[0][0])
        h = int(t0.xd - t0.ed > 0); idx = np.where(mask_days[: D - h] if h == 0 else mask_days[h:])[0]
        pool = t0.dir * (O[idx + h, x] / O[idx, e] - 1)
        null = np.array([rng.choice(pool, len(g), replace=False).mean() - c.mean() for _ in range(n)])
    return float((null >= obs).mean()), obs

def run_all(mask):
    rows = []; P = {}; TR = {}
    for nm, (fam, th) in CONFIGS.items():
        tr = th(); TR[nm] = tr
        gross_bps = 1e4 * (tr.dir.values * (tr.xp.values / tr.ep.values - 1))[mask[tr.xd.values]].mean()
        cb = 1e4 * cost_frac(tr)[mask[tr.xd.values]].mean()
        p = daily(tr); P[nm] = p; s = stats(p, mask)
        rows.append(dict(name=nm, fam=fam, trades=int(mask[tr.xd.values].sum()), gross_bps=gross_bps, cost_bps=cb, be_bps=gross_bps, **s))
    return pd.DataFrame(rows), P, TR

if __name__ == "__main__":
    stage = sys.argv[1]
    if stage == "train":
        tab, P, TR = run_all(TRAIN); tab.to_csv(HERE / "train_table.csv", index=False)
        pd.set_option("display.width", 250); print(tab.round(3).to_string()); print("configs tried:", len(CONFIGS), "VIX:", HAVE_VIX)
        # selection rule (stated before TEST): per family take best TRAIN net Sharpe; families with best t>=1.5 and trades>=100 -> equal-weight blend
        # (each leg at 1/n of capital); if none qualifies, freeze the single highest TRAIN net Sharpe config (expected to fail).
        best = tab.sort_values("sharpe", ascending=False).groupby("fam").head(1)
        q = best[(best.t >= 1.5) & (best.trades >= 100)]
        frozen = list(q.name) if len(q) >= 1 else [tab.sort_values("sharpe", ascending=False).name.iloc[0]]
        if len(q) == 1: frozen = list(q.name)
        json.dump(frozen, open(HERE / "frozen.json", "w")); print("FROZEN:", frozen)
    else:
        frozen = json.load(open(HERE / "frozen.json")); n = len(frozen); out = {}
        trs = {k: CONFIGS[k][1]() for k in frozen}
        def comb(lev, mult=1.0, carry=0.0): return sum(daily(trs[k], lev / n, mult, carry) for k in frozen)
        # leverage chosen on TRAIN only
        Lm = 0
        for lev in np.arange(0.5, 5.01, 0.5):
            if stats(comb(lev), TRAIN)["maxdd"] < 0.20: Lm = lev
        out["frozen"] = frozen; out["max_lev_train"] = float(Lm)
        for lev in sorted({1.0, Lm} - {0}):
            for mult in (1.0, 2.0):
                p = comb(lev, mult)
                for nm, mask in (("TRAIN", TRAIN), ("TEST", TEST)):
                    out[f"{nm}_lev{lev}_cost{mult}"] = {**stats(p, mask), "aftertax": aftertax(p, mask)}
        p1 = comb(1.0); pL = comb(Lm if Lm else 1.0)
        pd.DataFrame({"date": days, "pnl_1x": p1, "pnl_maxlev": pL, "split": np.where(TRAIN, "TRAIN", "TEST")}).to_csv(HERE / "daily.csv", index=False)
        # luck on TEST for the frozen strategy (first frozen leg or pooled legs)
        pooled = pd.concat([trs[k] for k in frozen]); lp, obs = luck(pooled, TEST) if len(frozen) == 1 else (max(luck(trs[k], TEST)[0] for k in frozen), np.nan); out["luck_p_TEST"] = lp; out["luck_obs_net_ret_per_trade_bps"] = obs * 1e4
        lp2 = max(luck(trs[k], TRAIN)[0] for k in frozen); out["luck_p_TRAIN"] = lp2
        for k in frozen:
            t = trs[k]; mk = TEST[t.xd.values]
            out[f"leg_{k}_TEST"] = dict(trades=int(mk.sum()), gross_bps=float(1e4 * (t.dir * (t.xp / t.ep - 1))[mk].mean()), cost_bps=float(1e4 * cost_frac(t)[mk].mean()),
                                       overnight_share=float((t.xd != t.ed)[mk].mean()))
        # stress: overnight gaps on held-overnight legs
        ov = sum(float(((trs[k].xd != trs[k].ed) & TEST[trs[k].xd.values]).sum()) for k in frozen)
        out["stress_note"] = "overnight legs present" if ov else "no overnight exposure; gap stress = 0 (intraday-only), intraday stop-through not modelled"
        for gap in (-.10, .07):
            for lev in sorted({1.0, Lm} - {0}):
                loss = 0
                for k in frozen:
                    if (trs[k].xd != trs[k].ed).any():
                        d_ = trs[k].dir.mean(); loss += d_ * gap * (lev / n) * CAP
                out[f"stress_gap{gap}_lev{lev}_Rs"] = loss
        # benchmark: buy&hold index (NIFTYBEES proxy) and carry sensitivity for overnight legs
        r = C[-1, -1] / O[TEST][0, 0] - 1
        out["bench_buyhold_TEST_total"] = float(r); out["bench_yrs"] = float(TEST.sum() / 244)
        out["carry_adj_TEST_1x_rs_yr"] = float(comb(1.0, 1.0, 0.045)[TEST].sum() / (TEST.sum() / 244))
        json.dump(out, open(HERE / "test_out.json", "w"), indent=1, default=float); print(json.dumps(out, indent=1, default=float))
