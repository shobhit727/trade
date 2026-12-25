"""Shared event-study / slot-portfolio engine. Event (t,s,side,score): known after close t, entered t+1 (open|close),
exited at close t+h (h>=1; h=1 with open entry = intraday). Variant chosen on first 75% of days; last 25% read once."""
import sys, glob
from pathlib import Path
import numpy as np, pandas as pd, numba as nb
ROOT = Path(__file__).resolve().parents[4]; sys.path.insert(0, str(ROOT)); HERE = Path(__file__).parent
EV = ROOT / "data/events"; NF = ROOT / "data/nse_full"; C = 2_100_000.0
P = pd.read_pickle(NF / "panel.pkl")
dates = P["close"].index; syms = P["close"].columns; T, N = P["close"].shape
si = {s: i for i, s in enumerate(syms)}
O, H, L = (P[c].to_numpy("float64") for c in ("open", "high", "low"))
CL = P["close"].to_numpy("float64"); CF = P["close"].ffill().to_numpy("float64"); RAW = P["raw"].to_numpy("float64")
BE = P["be"].to_numpy(); VAL = P["value"].to_numpy("float64")
ADV = pd.DataFrame(VAL).rolling(20, min_periods=10).median().to_numpy().copy()        # known after close t
with np.errstate(invalid="ignore"):
    LIQ = (ADV >= 2e7) & (RAW >= 20) & ~np.isnan(CL)
    PREV = np.vstack([np.full((1, N), np.nan), CF[:-1]])
    R1 = CL / PREV - 1
    GAP = O / PREV - 1
m = np.nan_to_num(np.nanmean(np.where(np.vstack([LIQ[:1], LIQ[:-1]]), np.clip(R1, -.3, .3), np.nan)[1:], axis=1))
MKT = np.concatenate([[1], np.cumprod(1 + m)])                                   # equal-weight liquid universe
mg = np.nan_to_num(np.nanmean(np.where(np.vstack([LIQ[:1], LIQ[:-1]]), np.clip(GAP, -.3, .3), np.nan)[1:], axis=1))
MKTO = np.concatenate([[1], MKT[:-1] * (1 + mg)])

with np.errstate(invalid="ignore"):
    LOCKU = (R1 >= .048) & (CL >= H * .999); LOCKD = (R1 <= -.048) & (CL <= L * 1.001)
    OPENU = ((GAP >= .048) & (O >= H * .999)) | (H == L) & (R1 > 0); OPEND = ((GAP <= -.048) & (O <= L * 1.001)) | (H == L) & (R1 < 0)

def nifty():
    x = pd.concat([pd.read_parquet(f, columns=["date", "index", "open", "close"]) for f in sorted(NF.glob("idx_*.parquet"))])
    x = x[x["index"].isin(["Nifty 50", "CNX Nifty"])].drop_duplicates("date").set_index("date")
    b = pd.read_csv(ROOT / "data/nse_proxies/nsei_1d.csv")
    b["date"] = pd.to_datetime(b.ts, unit="ms").dt.normalize() if "ts" in b else pd.to_datetime(b.iloc[:, 0])
    b = b.set_index("date")[["open", "close"]]
    x = x[["open", "close"]].combine_first(b).reindex(dates)
    x["close"] = x.close.ffill().bfill(); x["open"] = x.open.fillna(x.close.shift()).bfill()
    return x
NIF = nifty()

_fo = None
def fo_members():
    """bool T x N: stock had a futures contract that day (from 2008)."""
    global _fo
    if _fo is None:
        c = EV / "fomem.npy"
        if c.exists(): _fo = np.load(c)
        else:
            _fo = np.zeros((T, N), bool)
            for f in sorted(NF.glob("fo_*.parquet")):
                x = pd.read_parquet(f, columns=["date", "inst", "symbol"]); x = x[x.inst == "FUTSTK"].drop_duplicates(["date", "symbol"])
                i = dates.get_indexer(x.date); j = x.symbol.map(si)
                k = (i >= 0) & j.notna().to_numpy(); _fo[i[k], j[k].astype(int)] = True
            np.save(c, _fo)
    return _fo

def mask_events(mask, side=1, score=None):
    t, s = np.nonzero(mask)
    return (t, s, np.full(len(t), side, np.int8), (ADV if score is None else score)[t, s])

def both(a, b): return tuple(np.concatenate([x, y]) for x, y in zip(a, b))

@nb.njit(cache=True)
def sim(t, s, side, ep, xi, xp, cin, cout, size, O_, CF_, K, atopen, nifr, nifo, hedge):
    """events pre-sorted by (entry day, -score). Returns daily pnl, pnl at 2x cost, gross exposure, trades."""
    T = CF_.shape[0]; pnl = np.zeros(T); cost = np.zeros(T); gross = np.zeros(T)
    sx = np.full(K, -1); ex = np.full(K, -1); sh = np.zeros(K); mark = np.zeros(K); z = np.zeros(K); en = np.zeros(K, np.int64); xx = np.zeros(K); sd = np.zeros(K); co = np.zeros(K)
    ne = len(t); k = 0; trades = 0
    for d in range(T):
        while k < ne and t[k] + 1 < d: k += 1
        while k < ne and t[k] + 1 == d:
            free = -1; dup = False
            for q in range(K):
                if sx[q] == s[k]: dup = True
                elif sx[q] < 0 and free < 0: free = q
            p = ep[k]
            if not dup and free >= 0 and p > 0 and size[k] > 1000:
                sx[free] = s[k]; ex[free] = xi[k]; sh[free] = side[k] * size[k] / p; mark[free] = p; z[free] = size[k]; sd[free] = side[k]; co[free] = cout[k]; en[free] = d; xx[free] = xp[k]
                cost[d] += size[k] * cin[k]; trades += 1
                if hedge: cost[d] += size[k] * 0.0008
            k += 1
        for q in range(K):
            if sx[q] >= 0:
                c = xx[q] if d >= ex[q] else CF_[d, sx[q]]
                pnl[d] += sh[q] * (c - mark[q]); gross[d] += z[q]
                if hedge:
                    hr = nifr[d] if d > en[q] else (nifo[d] if atopen else 0.0)     # hedge starts when the stock leg does
                    pnl[d] -= sd[q] * z[q] * hr
                mark[q] = c
                if d >= ex[q]:
                    cost[d] += z[q] * co[q]; sx[q] = -1
    return pnl - cost, pnl - 2 * cost, gross, trades

def costs_bps(t, s, side, h, atopen):
    """one-way (in, out) cost fractions and tax rate per event."""
    a = ADV[t, s]; liq = a >= 1e8
    if h == 1 and atopen:                        # intraday MIS
        slip = np.where(liq, 5e-4, 10e-4)
        buy = .00004 + .00003 + slip; sell = .00004 + .00025 + slip
        cin = np.where(side > 0, buy, sell); cout = np.where(side > 0, sell, buy)
        tax = np.full(len(t), .312)
    else:
        slip = np.where(liq, 5e-4, 15e-4)
        cin = np.where(side > 0, .00119 + slip, .00005 * 1.0 + 0.00058 + np.where(liq, 3e-4, 8e-4))
        cout = np.where(side > 0, .00104 + .0001 + slip, .00006 + np.where(liq, 3e-4, 8e-4))
        tax = np.where(side > 0, .208, .312)
    return cin, cout, tax

def prep(ev, h, entry):
    t, s, side, score = (np.asarray(x) for x in ev)
    atopen = entry == "o"
    k = (t >= 0) & (t + 1 < T)
    t, s, side, score = t[k].astype(np.int64), s[k].astype(np.int64), side[k].astype(np.int64), score[k]
    ep = (O if atopen else CL)[t + 1, s]
    k = LIQ[t, s] & (ep > 0)
    k &= (side > 0) | (h == 1 and atopen) | fo_members()[t, s]        # overnight shorts only via futures
    t, s, side, score, ep = t[k], s[k], side[k], score[k], ep[k]
    intra = h == 1 and atopen; e = t + 1
    bad = np.where(side > 0, (OPENU if atopen else LOCKU)[e, s], (OPEND if atopen else LOCKD)[e, s])
    if intra: bad |= BE[e, s]
    t, s, side, score, ep = (x[~bad] for x in (t, s, side, score, ep))
    o = np.lexsort((-np.nan_to_num(score), t))
    t, s, side, ep = t[o], s[o], side[o], ep[o]
    xi = np.minimum(t + (h if atopen else h + 1), T - 1)
    xp = CF[xi, s].copy()
    if intra:                                   # locked at exit: short -> auction (next open +2%), long -> next open -2%
        k = np.where(side > 0, LOCKD[xi, s], LOCKU[xi, s]) & (xi < T - 1)
        nx = O[np.minimum(xi + 1, T - 1), s]; nx = np.where(np.isnan(nx), CF[xi, s] * np.where(side > 0, .93, 1.07), nx)
        xp = np.where(k, nx * np.where(side > 0, .98, 1.02), xp); xi = xi + k
    else:                                       # delivery long cannot sell while locked down: wait
        for j in np.nonzero((side > 0) & LOCKD[xi, s])[0]:
            while xi[j] < T - 1 and (LOCKD[xi[j], s[j]] or np.isnan(CL[xi[j], s[j]])): xi[j] += 1
            xp[j] = CF[xi[j], s[j]]
    return t, s, side, ep, xi, xp

def nif_r():
    c = NIF.close.to_numpy(); return np.concatenate([[0], c[1:] / c[:-1] - 1])
NR = nif_r(); NRO = (NIF.close / NIF.open - 1).fillna(0).to_numpy()

def event_stats(ev, h, entry, lo=0, hi=T):
    """per-event net return in excess of the equal-weight market, t clustered by date."""
    t, s, side, ep, xi, xp = prep(ev, h, entry)
    k = (t >= lo) & (xi < hi); t, s, side, ep, xi, xp = t[k], s[k], side[k], ep[k], xi[k], xp[k]
    if len(t) < 10: return len(t), np.nan, np.nan
    ci, co, _ = costs_bps(t, s, side, h, entry == "o")
    r = np.clip(xp / ep - 1, -.95, 3)
    mr = MKT[xi] / (MKTO if entry == "o" else MKT)[t + 1] - 1
    e = side * (r - mr) - ci - co
    u = e - e.mean(); g = np.bincount(t, weights=u); G = len(np.unique(t))
    return len(t), e.mean(), e.mean() / (np.sqrt((g ** 2).sum() * G / max(G - 1, 1)) / len(e) + 1e-12)

def run_port(ev, h, entry, K, hedge):
    t, s, side, ep, xi, xp = prep(ev, h, entry)
    ci, co, tax = costs_bps(t, s, side, h, entry == "o")
    size = np.minimum(C / K, .01 * ADV[t, s])
    p1, p2, g, n = sim(t, s, side, ep, xi, xp, ci, co, size, O, CF, K, entry == "o", NR, NRO, hedge)
    tr = .312 if (h == 1 and entry == "o") or (side < 0).mean() > .5 else .208
    return p1, p2, g, n, tr, (t, s, side, ep, xi)

def stats(p, lo, hi):
    x = p[lo:hi]; sd = x.std()
    return (x.mean() / sd * np.sqrt(len(x)) if sd > 0 else 0.0), x.mean() * 248, (x.mean() / sd * np.sqrt(248) if sd > 0 else 0.0)

def after_tax(p, lo, hi, rate):
    y = pd.Series(p[lo:hi], index=dates[lo:hi]).groupby(dates[lo:hi].year).sum()
    cf, tot = 0.0, 0.0
    for v in y:
        n = v + cf; cf = min(n, 0); tot += v - max(n, 0) * rate
    return tot / ((hi - lo) / 248)

COLS = "id,variant,n_variants,t_train,t_test,ev_t_test,n_test,net_bps,Rs_per_yr_on_21L_pre_tax,Rs_after_tax,x2cost_Rs,maxDD,gap_loss,corr_with_NIFTY,sharpe_train,sharpe_test,train_Rs,verdict,note".split(",")

def save(row):
    f = HERE / "results.csv"
    d = pd.read_csv(f) if f.exists() else pd.DataFrame(columns=COLS)
    d = d[d.id != row["id"]]; d = pd.concat([d, pd.DataFrame([row])], ignore_index=True)[COLS].sort_values("id")
    d.to_csv(f, index=False)

def finish(i, name, p1, p2, g, lo, split, hi, rate, nvar, train_t, train_s, train_rs, evt=(0, np.nan, np.nan), note="", ntrades=None):
    tt, yr, sh = stats(p1, split, hi); yr2 = stats(p2, split, hi)[1]; at = after_tax(p1, split, hi, rate)
    eq = np.cumsum(p1[split:hi]); dd = (eq - np.maximum.accumulate(np.maximum(eq, 0))).min()
    corr = np.corrcoef(p1[split:hi], NR[split:hi])[0, 1] if p1[split:hi].std() > 0 else 0
    gap = .1 * np.percentile(g[lo:hi], 99)
    verdict = "pass" if tt > 3 and yr2 > 0 and train_t > 2 and at > .12 * C else ("shelf" if tt > 1 and yr2 > 0 and train_t > 1 else "fail")
    if verdict != "fail" and evt[2] < 0: verdict = "fail"; note = "beta only (event excess negative in test); " + note
    row = dict(zip(COLS, [i, name, nvar, round(train_t, 2), round(tt, 2), round(float(evt[2]), 2), evt[0], round(float(evt[1]) * 1e4, 1),
               round(yr), round(at), round(yr2), round(dd), round(gap), round(float(corr), 2), round(train_s, 2), round(sh, 2), round(train_rs), verdict, note]))
    save(row)
    if verdict != "fail": pd.DataFrame({"date": dates[lo:hi], "pnl_rs": p1[lo:hi].round()}).to_csv(HERE / f"daily_{i}.csv", index=False)
    print(i, verdict, "var", nvar, "train t", row["t_train"], "Rs", row["train_Rs"], "| test t", row["t_test"], "evt", row["ev_t_test"], "n", evt[0], "bps", row["net_bps"],
          "Rs/yr", row["Rs_per_yr_on_21L_pre_tax"], "AT", row["Rs_after_tax"], "x2", row["x2cost_Rs"], "|", name, flush=True)

def stress(i, ev, h, entry, K, hd, lo, split):
    """x2 cost, signal one bar late, entry one bar later, by year, last 18m, 10 best names out, halted exits -30%."""
    p1, p2, g, n, rate, (t, s, side, ep, xi) = run_port(ev, h, entry, K, hd)
    yr = lambda p: p[lo:].sum() / ((T - lo) / 248)
    te = lambda p: (round(stats(p, split, T)[0], 2), round(stats(p, split, T)[1]))
    by = pd.Series(p1[lo:], index=dates[lo:]).groupby(dates[lo:].year).sum()
    l18 = p1[dates >= dates[-1] - pd.DateOffset(months=18)].sum()
    late = run_port((ev[0] + 1, ev[1], ev[2], ev[3]), h, entry, K, hd)[0]
    later = run_port(ev, max(h, 2) if entry == "o" else h, "c", K, hd)[0]
    t_, s_, sd_, ep_, xi_, xp_ = prep(ev, h, entry)
    ci, co, _ = costs_bps(t_, s_, sd_, h, entry == "o")
    best = pd.Series(sd_ * np.clip(xp_ / ep_ - 1, -.95, 3) - ci - co).groupby(s_).sum().nlargest(10).index.to_numpy()
    k = ~np.isin(ev[1], best); drop = run_port(tuple(x[k] for x in ev), h, entry, K, hd)[0]
    halted = np.isnan(CL[xi_, s_]) & (sd_ > 0)
    ci2, co2, _ = costs_bps(t, s, side, h, entry == "o")
    size = np.minimum(C / K, .01 * ADV[t, s])
    xpp = CF[xi, s].copy(); bad = np.isnan(CL[xi, s]) & (side > 0); xpp[bad] *= .7
    hp = sim(t, s, side, ep, xi, xpp, ci2, co2, size, O, CF, K, entry == "o", NR, NRO, hd)[0] if bad.any() else p1
    print(f"STRESS {i}: full Rs/yr {yr(p1):.0f} test {te(p1)} | x2 {te(p2)} | sig+1 {te(late)} | close-entry {te(later)} | drop10 {te(drop)} full {yr(drop):.0f} | halted {int(bad.sum())} {te(hp)} | last18m Rs {l18:.0f} | years",
          {int(a): round(b / 1e3) for a, b in by.items()}, "(Rs000)", flush=True)

def evaluate(i, variants, start=None, Ks=(5, 15), hedges=(False, True), note="", min_tr=60):
    """variants: dict name -> (events, h, entry). start: first day of data for this idea."""
    lo = 0 if start is None else int(dates.searchsorted(start))
    split = lo + int(.75 * (T - lo))
    best = None; nvar = 0
    for name, (ev, h, entry) in variants.items():
        ev = tuple(np.asarray(x) for x in ev); k = (ev[0] >= lo); ev = tuple(x[k] for x in ev)
        if len(ev[0]) == 0: continue
        for K in Ks:
            for hd in hedges:
                nvar += 1
                t_, s_, side_, _, xi_, _ = prep(ev, h, entry)
                if (xi_ < split).sum() < min_tr: continue
                p1, p2, g, n, rate, _ = run_port(ev, h, entry, K, hd)
                tt, yr, sh = stats(p1, lo, split)
                sc = min(sh, stats(p2, lo, split)[2] + .3)            # penalise cost fragility
                if best is None or sc > best[0]: best = (sc, name, ev, h, entry, K, hd, tt, sh, yr)
    if best is None: print(i, "no variant with enough events"); return
    sc, name, ev, h, entry, K, hd, tt, sh, yr = best
    p1, p2, g, n, rate, _ = run_port(ev, h, entry, K, hd)
    finish(i, f"{name} K={K} hedge={int(hd)}", p1, p2, g, lo, split, T, rate, nvar, tt, sh, yr, event_stats(ev, h, entry, split, T), note)
    stress(i, ev, h, entry, K, hd, lo, split)
