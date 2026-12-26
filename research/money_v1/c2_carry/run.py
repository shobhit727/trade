"""C2 funding carry. Reproduce: `python3 research/money_v1/c2_carry/run.py` from repo root
(stage `train` freezes, stage `test` touches TEST once; no arg = both, in that order).
A = delta-neutral spot+perp carry (hysteresis, top-k). B = cross-sectional perps funding long/short.
Config budget (TRAIN): A 24 grid + 4 threshold variants, B 12 = 40."""
from __future__ import annotations
import json, sys, itertools
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from research.money_v1.crypto_data import load
from research.money_v1.harness import backtest, null_test, after_tax_equity

OUT = Path(__file__).parent
TR = ("2020-06-01", "2023-12-31"); TE = ("2024-01-01", "2026-11-30")
SPOT_COST = 15.0; REB = 7
WINS = [3, 7, 14, 30]; UNIVS = [30, 50, 100]; KS = [5, 10]
THR_DEFAULT = (0.20, 0.05)                                  # (enter, exit) annualised funding
THR_VARIANTS = [(0.10, 0.0), (0.30, 0.10), (0.40, 0.15), (0.20, 0.10)]
KB = 10

d = load()
COINS = [c for c in d.close.columns if d.spot_ret[c].notna().any()]          # perps with a spot pair
mism = ((d.spot_ret - d.ret).abs() > 0.20)                                    # contract/ticker mismatch
EXCL = mism.rolling(30, min_periods=1).max().fillna(0).astype(bool)           # PIT: flagged day t and 30d after
SPOT_OK = d.spot_ret.notna().rolling(10).sum() == 10

def ann_funding(w): return d.funding.rolling(w, min_periods=w).mean() * 365

def eligibleA(n): return (d.universe(n) & SPOT_OK & ~EXCL & d.close.notna())[COINS]

def scoreA(w, n):
    return ann_funding(w)[COINS].where(eligibleA(n))
def scoreB(w, n):
    return ann_funding(w).where(d.universe(n) & d.close.notna())

# ---- combined panel for A ----
sp = ["SPOT_" + c for c in COINS]; pp = ["PERP_" + c for c in COINS]
RA = pd.concat([d.spot_ret[COINS].set_axis(sp, axis=1), d.ret[COINS].set_axis(pp, axis=1)], axis=1)
FA = pd.concat([pd.DataFrame(0.0, index=d.close.index, columns=sp), d.funding[COINS].set_axis(pp, axis=1)], axis=1)
CA = pd.concat([pd.Series(SPOT_COST, index=sp), d.cost[COINS].set_axis(pp)])
TRADEA = pd.concat([d.spot_ret[COINS].notna().set_axis(sp, axis=1), d.close[COINS].notna().set_axis(pp, axis=1)], axis=1)
RAv = RA.fillna(0.0).values

def pathA(score, enter, exit_, k):
    S = score[COINS].values; T, N = S.shape
    W = np.zeros((T, 2 * N)); prev = np.zeros(2 * N); held = np.zeros(N, bool)
    for t in range(T):
        if t:
            r = RAv[t]; port = prev @ r
            if 1 + port > 0: prev = prev * (1 + r) / (1 + port)
        s = S[t]; ch = False
        if held.any():
            drop = held & ~(s >= exit_)
            if drop.any(): held &= ~drop; ch = True
        free = k - held.sum()
        if free > 0:
            cand = np.where((s > enter) & ~held)[0]
            if len(cand):
                held[cand[np.argsort(-s[cand])][:free]] = True; ch = True
        if ch or t % REB == 0:
            prev = np.zeros(2 * N); prev[:N][held] = 0.5 / k; prev[N:][held] = -0.5 / k
        W[t] = prev
    W = pd.DataFrame(W, index=score.index, columns=sp + pp)
    return W.where(TRADEA, 0.0)

def pathB(score, k=KB):
    S = score.values; T, N = S.shape
    W = np.zeros((T, N)); prev = np.zeros(N); Rv = d.ret.fillna(0.0).values
    for t in range(T):
        if t:
            r = Rv[t]; port = prev @ r
            if 1 + port > 0: prev = prev * (1 + r) / (1 + port)
        if t % REB == 0:
            s = S[t]; ok = np.where(~np.isnan(s))[0]
            prev = np.zeros(N)
            if len(ok) >= 2 * k:
                o = ok[np.argsort(s[ok], kind="stable")]
                prev[o[-k:]] = -0.5 / k; prev[o[:k]] = 0.5 / k
        W[t] = prev
    return d.tradeable(pd.DataFrame(W, index=score.index, columns=score.columns))

def runA(cfg, mult=1.0):
    w, n, k, en, ex = cfg
    return backtest(pathA(scoreA(w, n), en, ex, k), RA, FA, CA * mult)
def runB(cfg, mult=1.0):
    w, n = cfg
    return backtest(pathB(scoreB(w, n)), d.ret, d.funding, d.cost * mult)

def plateau(rows, axes):
    """neighbour-averaged TRAIN Sharpe over +-1 grid step per axis (plateau centre preferred)."""
    sh = {r["cfg"]: r["sharpe"] for r in rows}; out = {}
    for c in sh:
        vals = [sh[c]]
        for i, ax in enumerate(axes):
            j = ax.index(c[i])
            for dj in (-1, 1):
                if 0 <= j + dj < len(ax):
                    cc = list(c); cc[i] = ax[j + dj]; vals.append(sh[tuple(cc)])
        out[c] = float(np.mean(vals))
    return out

def train():
    rows = []
    for c in itertools.product(WINS, UNIVS, KS):
        m = runA(c + THR_DEFAULT).metrics(start=TR[0], end=TR[1]); rows.append({"cfg": c, "sharpe": m["sharpe"], "cagr": m["cagr"], "mdd": m["max_dd"]})
    pl = plateau(rows, [WINS, UNIVS, KS]); best = max(pl, key=pl.get)
    for r in rows: r["plateau"] = round(pl[r["cfg"]], 3)
    thr = []
    for th in [THR_DEFAULT] + THR_VARIANTS:
        m = runA(best + th).metrics(start=TR[0], end=TR[1]); thr.append({"thr": th, "sharpe": m["sharpe"], "cagr": m["cagr"], "mdd": m["max_dd"]})
    bt = max(thr, key=lambda r: (r["sharpe"], r["thr"] == THR_DEFAULT)); fa = list(best) + list(bt["thr"])
    rb = []
    for c in itertools.product(WINS, UNIVS):
        m = runB(c).metrics(start=TR[0], end=TR[1]); rb.append({"cfg": c, "sharpe": m["sharpe"], "cagr": m["cagr"], "mdd": m["max_dd"]})
    plb = plateau(rb, [WINS, UNIVS]); bb = max(plb, key=plb.get)
    for r in rb: r["plateau"] = round(plb[r["cfg"]], 3)
    n_cfg = len(rows) + len(THR_VARIANTS) + len(rb)
    json.dump({"A": fa, "B": list(bb), "n_configs_train": n_cfg, "A_grid": rows, "A_thr": thr, "B_grid": rb},
              open(OUT / "frozen.json", "w"), indent=1, default=str)
    print("A grid"); [print(r) for r in rows]; print("A thr", thr); print("B grid"); [print(r) for r in rb]
    print("FROZEN A", fa, "B", list(bb), "n_configs", n_cfg)

def block(res, W, R, F, start, end, extra=None):
    m = res.metrics(start=start, end=end); dd = res.daily.loc[start:end]
    mo = ((1 + dd).groupby([dd.index.year, dd.index.month]).prod() - 1)
    m["worst_month"] = round(float(mo.min()), 4)
    m["per_year"] = {int(y): round(float((1 + g).prod() - 1), 4) for y, g in dd.groupby(dd.index.year)}
    return m

def contrib(W, R, F):
    Wv = W.reindex(index=R.index, columns=R.columns).fillna(0.0)
    held = Wv.shift(1).fillna(0.0)
    return held * R.fillna(0.0) - held * F.reindex_like(R).fillna(0.0)

def beta(daily, W, start, end):
    btc = d.ret["BTCUSDT"]; ew = d.ret.where(d.universe(50).shift(1, fill_value=False)).mean(axis=1)
    y = daily.loc[start:end]; out = {}
    for nm, x in (("btc", btc), ("ew50", ew)):
        xx = x.loc[start:end].fillna(0.0); out["beta_" + nm] = round(float(np.cov(y, xx)[0, 1] / xx.var()), 3)
    net = W.shift(1).sum(axis=1).loc[start:end]; out["avg_net_exposure"] = round(float(net.mean()), 3)
    return out

def tax_legs(res, W, R, F, c, spot_cols, start, end):
    """Per-leg yearly P&L (spot vs perp), each taxed 31.2% on positive years, no cross offset."""
    cols = R.columns; Wv = W.reindex(index=R.index, columns=cols).fillna(0.0).values
    Rv = R.fillna(0.0).values; Fv = F.reindex_like(R).fillna(0.0).values; cv = (c.reindex(cols).values / 1e4)
    sm = np.array([x in spot_cols for x in cols]); held = np.zeros(len(cols))
    ls = np.zeros(len(R)); lp = np.zeros(len(R))
    for i in range(len(R)):
        gp = held * Rv[i]; fp = -held * Fv[i]; port = gp.sum() + fp.sum()
        drift = held * (1 + Rv[i]) / (1 + port) if 1 + port > 0 else held * 0
        cst = np.abs(Wv[i] - drift) * cv
        ls[i] = gp[sm].sum() - cst[sm].sum(); lp[i] = (gp[~sm].sum() + fp[~sm].sum()) - cst[~sm].sum()
        held = Wv[i].copy()
    ls = pd.Series(ls, R.index).loc[start:end]; lp = pd.Series(lp, R.index).loc[start:end]
    eq = (1 + res.daily.loc[start:end]).cumprod(); lvl = 1.0; rows = {}
    for y in sorted(set(ls.index.year)):
        m = ls.index.year == y; e0 = eq[m].iloc[0] / (1 + res.daily.loc[start:end][m].iloc[0])
        prev = eq.shift(1).fillna(1.0)[m]
        sp_, pp_ = (prev * ls[m]).sum() / e0, (prev * lp[m]).sum() / e0
        yr = eq[m].iloc[-1] / e0 - 1; tax = 0.312 * (max(sp_, 0) + max(pp_, 0))
        rows[int(y)] = {"ret": round(float(yr), 4), "spot_leg": round(float(sp_), 4), "perp_leg": round(float(pp_), 4), "tax": round(float(tax), 4)}
        lvl *= 1 + yr - tax
    yrs = len(ls) / 365
    return {"cagr_after_tax_legs": round(float(lvl ** (1 / yrs) - 1), 4) if lvl > 0 else -1.0, "years": rows,
            "spot_total": round(float(ls.sum()), 4), "perp_total": round(float(lp.sum()), 4)}

def tail(res, C, start, end, by_coin):
    dd = res.daily.loc[start:end]; day = dd.idxmin(); row = C.loc[day]
    g = row.groupby(by_coin).sum().sort_values()
    return {"worst_day": str(day.date()), "ret": round(float(dd.min()), 4),
            "worst_coin": g.index[0], "coin_pnl": round(float(g.iloc[0]), 4),
            "legs": {k: round(float(v), 4) for k, v in row[[c for c in row.index if by_coin(c) == g.index[0]]].items()},
            "top3_dd_days": [str(x.date()) for x in dd.nsmallest(3).index]}

def top3(C, start, end, by_coin):
    g = C.loc[start:end].sum().groupby(by_coin).sum().sort_values(ascending=False)
    tot = g.sum(); return {"names": list(g.index[:3]), "share": round(float(g.iloc[:3].sum() / tot), 3) if tot > 0 else None}

def report(tag, res, res2x, W, R, F, by_coin, spot_cols=None, cost=None, nullr=None):
    out = {}
    C = contrib(W, R, F)
    for nm, (s, e) in (("TRAIN", TR), ("TEST", TE)):
        m = block(res, W, R, F, s, e); m["cagr_2x_cost"] = res2x.metrics(start=s, end=e)["cagr"]
        m["sharpe_2x_cost"] = res2x.metrics(start=s, end=e)["sharpe"]
        m.update(beta(res.daily, W if spot_cols is None else W[[c for c in W.columns if c.startswith("PERP_")]], s, e))
        m["top3"] = top3(C, s, e, by_coin); m["tail"] = tail(res, C, s, e, by_coin)
        if spot_cols is not None: m["tax_legs"] = tax_legs(res, W, R, F, cost, spot_cols, s, e)
        out[nm] = m
    out["null_test"] = nullr
    return out

def test():
    fz = json.load(open(OUT / "frozen.json")); out = {"frozen": {k: fz[k] for k in ("A", "B", "n_configs_train")}}
    btc = d.ret["BTCUSDT"]
    out["BTC_hold"] = {nm: round(float((1 + btc.loc[s:e]).prod() ** (365 / len(btc.loc[s:e])) - 1), 4) for nm, (s, e) in (("TRAIN", TR), ("TEST", TE))}
    # ---- A ----
    w, n, k, en, ex = fz["A"]; w, n, k = int(w), int(n), int(k)
    sc = scoreA(w, n); WA = pathA(sc, en, ex, k)
    resA = backtest(WA, RA, FA, CA); resA2 = backtest(WA, RA, FA, CA * 2)
    by = lambda c: c.split("_", 1)[1]  # noqa: E731
    f = lambda s_: pathA(s_, en, ex, k)  # noqa: E731
    nl = null_test(sc, f, RA, FA, CA, TE[0], TE[1], n=200)
    out["A"] = report("A", resA, resA2, WA, RA, FA, by, set(sp), CA, nl)
    out["A"]["mismatch"] = {"coin_days_flagged_total": int(mism.sum().sum()), "excluded_coin_days": int(EXCL[COINS].sum().sum())}
    out["A"]["avg_names_held"] = round(float((WA[pp] < 0).sum(axis=1).loc[TE[0]:TE[1]].mean()), 2)
    out["A"]["pct_days_flat"] = {"TRAIN": round(float((WA[pp].abs().sum(axis=1).loc[TR[0]:TR[1]] == 0).mean()), 3),
                                 "TEST": round(float((WA[pp].abs().sum(axis=1).loc[TE[0]:TE[1]] == 0).mean()), 3)}
    resA.daily.rename("ret").rename_axis("date").to_csv(OUT / "daily_A.csv")
    # ---- B ----
    w, n = int(fz["B"][0]), int(fz["B"][1]); scb = scoreB(w, n); WB = pathB(scb)
    resB = backtest(WB, d.ret, d.funding, d.cost); resB2 = backtest(WB, d.ret, d.funding, d.cost * 2)
    nlb = null_test(scb, pathB, d.ret, d.funding, d.cost, TE[0], TE[1], n=200)
    out["B"] = report("B", resB, resB2, WB, d.ret, d.funding, lambda c: c, None, None, nlb)
    resB.daily.rename("ret").rename_axis("date").to_csv(OUT / "daily_B.csv")
    resA.daily.rename("ret").rename_axis("date").to_csv(OUT / "daily.csv")   # headline = A
    json.dump(out, open(OUT / "results.json", "w"), indent=1, default=str)
    print(json.dumps(out, indent=1, default=str))

if __name__ == "__main__":
    st = sys.argv[1] if len(sys.argv) > 1 else "all"
    if st in ("train", "all"): train()
    if st in ("test", "all"): test()
