"""NSE equity long-only track. Run from repo root: python3 research/money_v1/nse_equity/run.py
Select on TRAIN 2009-2018 only; TEST 2019-> once. Harness only for P&L."""
import itertools, json, sys
import numpy as np, pandas as pd
sys.path.insert(0, "src"); sys.path.insert(0, ".")
from nsealgo.data.loader import load_universe
from research.money_v1.harness import backtest, null_test

COST, PER, TAX = 16.16, 244, 0.20
TR = ("2009-01-01", "2018-12-31"); TE = ("2019-01-01", None)
OUT = "research/money_v1/nse_equity"

panel, syms, _ = load_universe("data/nse")
panel.index = panel.index.tz_localize(None) if panel.index.tz is not None else panel.index
def _px(fn):
    d = pd.read_csv(fn); d.index = pd.to_datetime(d.ts, unit="ms").dt.normalize(); return d.close[~d.index.duplicated()]
bees = _px("data/nse_proxies/niftybees_1d.csv")
bees.loc["2019-12-19":"2019-12-20"] *= 10   # vendor bars off by 10x (verified vs ^NSEI); unfixed gives fake -90% DD
nsei = _px("data/nse_proxies/nsei_1d.csv")

def scores(P):
    R = P.pct_change(fill_method=None)
    s = {}
    s["dist200"] = P / P.rolling(200, min_periods=200).mean() - 1
    s["mom12_1"] = P.shift(21) / P.shift(252) - 1
    s["rev20"] = -(P / P.shift(20) - 1)
    s["lowvol"] = -R.rolling(126, min_periods=100).std()
    rk = lambda d: d.rank(axis=1, pct=True)
    s["combo"] = (rk(s["dist200"]) + rk(s["mom12_1"]) + rk(s["rev20"]) + rk(s["lowvol"])) / 4
    for k in s: s[k] = s[k].where(P.notna())
    return s

def reb_dates(idx, clock):
    df = pd.Series(idx, index=idx)
    key = {"monthly": idx.to_period("M"), "quarterly": idx.to_period("Q"), "annual": idx.year}[clock]
    return set(df.groupby(key).last().values)

def make_weights(R, clock, N, buffer):
    """Returns to_weights(score)->daily weights; between rebalances weights drift (no trading)."""
    rv = R.fillna(0.0).values
    def f(score):
        S = score.reindex(index=R.index, columns=R.columns)
        sv = S.values; rd = reb_dates(R.index, clock)
        W = np.zeros_like(rv); cur = np.zeros(rv.shape[1]); first = True
        for i in range(len(rv)):
            if not first:
                cur = cur * (1 + rv[i]); tot = cur.sum()
                cur = cur / tot if tot > 0 else cur
            if R.index[i] in rd and np.isfinite(sv[i]).sum() >= N:
                s = np.where(np.isfinite(sv[i]), sv[i], -np.inf)
                rank = (-s).argsort(kind="stable").argsort()  # 0=best
                held = cur > 0
                keep = held & (rank < N + buffer) & np.isfinite(sv[i]) if buffer else np.zeros_like(held)
                sel = set(np.where(keep)[0])
                if len(sel) > N:  # trim worst-ranked
                    sel = set(sorted(sel, key=lambda j: rank[j])[:N])
                for j in np.argsort(rank):
                    if len(sel) >= N: break
                    if np.isfinite(sv[i, j]): sel.add(j)
                cur = np.zeros_like(cur); cur[list(sel)] = 1.0 / len(sel); first = False
            W[i] = cur
        return pd.DataFrame(W, index=R.index, columns=R.columns)
    return f

def yearly(res, a, b):
    d = res.daily.loc[a:b]; y = d.groupby(d.index.year).apply(lambda x: (1 + x).prod() - 1)
    return y

def run(P, name_filter=None):
    R = P.pct_change(fill_method=None); S = scores(P)
    rows = {}
    for sc, clock, N in itertools.product(S, ["monthly", "quarterly", "annual"], [10, 20]):
        buf = 20 if clock == "annual" else 0
        f = make_weights(R, clock, N, buf)
        res = backtest(f(S[sc]), R, None, COST)
        rows[(sc, clock, N)] = res
    return R, S, rows

def summ(res, a, b):
    m = res.metrics(PER, TAX, a, b); y = yearly(res, a, b)
    m["worst_year"] = round(float(y.min()), 4); m["worst_yr"] = int(y.idxmin()); return m

if __name__ == "__main__":
    out = {}
    variants = {"all47": panel, "ex_techm": panel.drop(columns=["techm"])}
    store = {}
    for vn, P in variants.items():
        R, S, rows = run(P); store[vn] = (P, R, S, rows)
        out[vn] = {"|".join(map(str, k)): summ(r, *TR) for k, r in rows.items()}
    # ---- selection on TRAIN Sharpe, all47 universe (techm kept as primary)
    tr = out["all47"]; ranked = sorted(tr, key=lambda k: -tr[k]["sharpe"])
    pick, runner = ranked[0], next(k for k in ranked if k.split("|")[0] != ranked[0].split("|")[0])
    ntrain = sum(len(v) for v in out.values())
    print("TRAIN top5 (all47):"); [print(k, tr[k]["cagr"], tr[k]["sharpe"], tr[k]["max_dd"], tr[k]["worst_year"]) for k in ranked[:5]]
    print("pick", pick, "runner(other score)", runner, "n_train", ntrain)
    # ---- TEST once for: pick, runner, pick ex-techm, plus bench
    test = {}
    P, R, S, rows = store["all47"]
    for lab, k in [("pick", pick), ("runner", runner)]:
        test[lab + ":" + k] = summ(rows[tuple(int(x) if x.isdigit() else x for x in k.split("|"))], *TE)
    P2, R2, S2, rows2 = store["ex_techm"]
    kt = tuple(int(x) if x.isdigit() else x for x in pick.split("|"))
    test["pick_ex_techm:" + pick] = summ(rows2[kt], *TE)
    br = bees.reindex(R.index).pct_change(fill_method=None).fillna(0.0)
    bw = pd.DataFrame({"b": 1.0}, index=R.index); bres = backtest(bw, pd.DataFrame({"b": br}), None, COST)
    test["NIFTYBEES_BH"] = summ(bres, *TE)
    nr = nsei.reindex(R.index).ffill().pct_change(fill_method=None).fillna(0.0)
    test["NSEI_price_index_BH"] = summ(backtest(bw, pd.DataFrame({"b": nr}), None, COST), *TE)
    wp = f_pick = make_weights(R, kt[1], kt[2], 20 if kt[1] == "annual" else 0)(S[kt[0]])
    test["_pick_ever_holds_techm"] = bool((wp["techm"] > 0).any())
    ew = pd.DataFrame(1.0, index=R.index, columns=["x"]); ewr = R.mean(axis=1, skipna=True).to_frame("x")
    test["EW47_dailyrebal_survivor"] = summ(backtest(ew, ewr, None, 0.0), *TE)
    bm_tr = summ(bres, *TR)
    # ---- null on frozen pick (200 scrambles, TEST window, Sharpe + also CAGR)
    f = make_weights(R, kt[1], kt[2], 20 if kt[1] == "annual" else 0)
    nul = {m: null_test(S[kt[0]], f, R, None, COST, TE[0], None, n=200, periods=PER, metric=m)
           for m in ("sharpe", "cagr")}
    # ---- prior baseline for reference: dist200 annual N20 (already in grid)
    base = "dist200|annual|20"
    test["baseline_dist200_annual_N20:" + base] = summ(rows[("dist200", "annual", 20)], *TE)
    json.dump({"train": out, "test": test, "bench_train": bm_tr, "null": nul, "pick": pick,
               "runner": runner, "n_train": ntrain,
               "test_all_grid_FYI_not_selected": {"|".join(map(str, k)): summ(r, *TE) for k, r in rows.items()}},
              open(f"{OUT}/results.json", "w"), indent=1, default=str)
    for k, v in test.items():
        if not isinstance(v, dict): print(k, v); continue
        print(k, {a: v[a] for a in ("cagr", "cagr_after_tax", "sharpe", "max_dd", "worst_year", "worst_yr", "turnover_per_yr")})
    print("null", nul); print("bench train", bm_tr["cagr"], bm_tr["sharpe"])
