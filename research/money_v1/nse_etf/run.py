"""NSE ETF track: rotation, 200dma trend (+futures leverage), benchmarks. Run from repo root:
   python3 research/money_v1/nse_etf/run.py
"""
import json, os, sys, itertools
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))
from research.money_v1.harness import backtest, null_test, scramble

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
P = 244; TAX = 0.20
TR = ("2010-01-01", "2018-12-31"); TE = ("2019-01-01", None)
ETF_COST = 3.2 + 5.0
FUT_COST = 4.0 + 2.5   # 4bp/side + STT 0.05% on sells only (=2.5bp avg per side); spec-given

def load(path):
    d = pd.read_csv(path)
    if "ts" in d: d.index = pd.to_datetime(d.ts, unit="ms").dt.normalize()
    else: d.index = pd.to_datetime(d.date).dt.normalize()
    c = d.rename(columns=str.lower)["close"]; c.name = os.path.basename(path)
    c = c[~c.index.duplicated()]; c = c[c > 0]
    return repair(c)
FIXES = []
def repair(c):
    """Known corrupt prints: bars at 1/10 or 1/100 of true for a few days (e.g. 2019-12-19/20).
    Detect a >=50% one-day drop that reverses within 5 bars; rescale the run by the power of 10."""
    c = c.copy(); r = c.pct_change(); v = c.values.copy()
    for j in np.where(r.values <= -0.5)[0]:
        for e in range(j + 1, min(j + 6, len(c))):
            ratio = v[e] / v[j - 1]
            if 0.7 < ratio < 1.4 and v[j - 1] / v[j] > 5:
                k = 10 ** round(np.log10(v[j - 1] / v[j]))
                v[j:e] = v[j:e] * k; FIXES.append((c.name, str(c.index[j].date()), str(c.index[e - 1].date()), k)); break
    return pd.Series(v, index=c.index, name=c.name)
px = {}
for n in ["niftybees","goldbees","liquidbees"]: px[n] = load(f"{ROOT}/data/nse_proxies/{n}_1d.csv")
for n in ["bankbees","juniorbees","mon100","silverbees","itbees","cpseetf","psubnkbees"]:
    px[n] = load(f"{HERE}/data/{n}_1d.csv")
idx_nifty = load(f"{ROOT}/data/nse_proxies/nsei_1d.csv")
P_ = pd.DataFrame(px).sort_index()
P_ = P_[P_.index >= "2009-01-02"]
cal = P_["niftybees"].dropna().index
P_ = P_.reindex(cal)
R = P_.pct_change(fill_method=None)
R = R.where(R.abs() < 0.3)  # post-repair sanity: any >30% move is dropped & counted below
first = {c: str(P_[c].first_valid_index().date()) for c in P_}
big = {c: int((P_[c].pct_change(fill_method=None).abs() >= 0.3).sum()) for c in P_}
liq = R["liquidbees"].fillna(0)
assets = [c for c in P_ if c != "liquidbees"]
cost = pd.Series({c: ETF_COST for c in P_.columns})

def month_ends(ix): return pd.Series(ix, index=ix).groupby([ix.year, ix.month]).last().values
ME = pd.DatetimeIndex(month_ends(cal))
YE = pd.DatetimeIndex(pd.Series(cal, index=cal).groupby(cal.year).last().values)

def mom_score(lb_m, univ):
    n = int(lb_m * 21)
    s = (P_[univ] / P_[univ].shift(n) - 1)
    return s, (P_["liquidbees"] / P_["liquidbees"].shift(n) - 1)

def rot_weights_fn(k, cash_lb, univ):
    def to_w(score):
        W = pd.DataFrame(np.nan, index=cal, columns=P_.columns)
        W.loc[ME] = 0.0
        sc = score.loc[ME]; cb = cash_lb.loc[ME]
        for t in ME:
            row = sc.loc[t].dropna()
            row = row[row > cb.loc[t]]          # absolute momentum vs cash
            if len(row) == 0 or np.isnan(cb.loc[t]): W.loc[t, "liquidbees"] = 1.0; continue
            top = row.sort_values(ascending=False).index[:k]
            W.loc[t, top] = 1.0 / k
            W.loc[t, "liquidbees"] = 1 - len(top) / k
        return W
    return to_w

UNIV = {"core": ["niftybees","goldbees","bankbees","juniorbees","mon100"],
        "full": assets}

def met(res, s, e): return res.metrics(P, TAX, s, e)
def worst_year(res, s, e):
    d = res.daily.loc[s:e]; y = d.groupby(d.index.year).apply(lambda x: (1 + x).prod() - 1)
    w = y.idxmin(); return f"{y.min():.1%} ({w}{'*' if w == d.index[-1].year else ''})", y
def ltcg_cagr(res, s, e):
    d = res.daily.loc[s:e]; g = (1 + d).prod() - 1; yrs = len(d) / P
    return ((1 + g * (1 - 0.125)) ** (1 / yrs) - 1)

rows = []
def rec(name, res, s, e, win, extra=None):
    m = met(res, s, e); w, _ = worst_year(res, s, e)
    r = dict(name=name, window=win, cagr=m["cagr"], cagr_at=m["cagr_after_tax"], sharpe=m["sharpe"],
             maxdd=m["max_dd"], worst_year=w, turn=m["turnover_per_yr"], gross=m["avg_gross"],
             cost_yr=m["cost_drag_per_yr"], end=m["end"])
    if extra: r.update(extra)
    rows.append(r); return r

# ---------- 1. rotation: TRAIN grid ----------
grid = list(itertools.product(UNIV, [3, 6, 12], [1, 2]))
rot = {}
for u, lb, k in grid:
    sc, cb = mom_score(lb, UNIV[u]); f = rot_weights_fn(k, cb, UNIV[u])
    res = backtest(f(sc), R.fillna(0), None, cost)
    rot[(u, lb, k)] = (res, sc, cb, f)
    rec(f"rot_{u}_lb{lb}_k{k}", res, *TR, "TRAIN")
train_rot = pd.DataFrame([r for r in rows if r["window"] == "TRAIN"])
best = {}
for u in UNIV:
    sub = train_rot[train_rot.name.str.contains(f"rot_{u}_")]
    best[u] = sub.sort_values("sharpe").iloc[-1]["name"]
# ---------- 2. trend ----------
sig_ix = idx_nifty.reindex(cal).ffill()
def trend_sig(n): return (sig_ix > sig_ix.rolling(n).mean()).astype(float)
def trend_w(sig, L):
    W = pd.DataFrame(0.0, index=cal, columns=list(P_.columns) + ["fut"])
    W["niftybees"] = sig; W["liquidbees"] = 1 - sig; W["fut"] = sig * (L - 1) if L > 1 else 0.0
    return W
R2 = R.fillna(0).copy(); R2["fut"] = (R["niftybees"] - liq).fillna(0)
cost2 = pd.concat([cost, pd.Series({"fut": FUT_COST})])
for n in [100, 150, 200, 250]:
    rec(f"trend{n}_L1", backtest(trend_w(trend_sig(n), 1), R2, None, cost2), *TR, "TRAIN")
for L in [1, 1.5, 2]:
    rec(f"trend200_L{L}", backtest(trend_w(trend_sig(200), L), R2, None, cost2), *TR, "TRAIN")
    ones = pd.Series(1.0, index=cal)
    rec(f"always_L{L}", backtest(trend_w(ones, L), R2, None, cost2), *TR, "TRAIN")
# benchmarks
def bh(): 
    W = pd.DataFrame(np.nan, index=cal, columns=P_.columns); W.iloc[0] = 0.0; W.iloc[0, W.columns.get_loc("niftybees")] = 1.0; return W
def b6040():
    W = pd.DataFrame(np.nan, index=cal, columns=P_.columns)
    for t in [cal[0], *YE]: W.loc[t] = 0.0; W.loc[t, "niftybees"] = .5; W.loc[t, "goldbees"] = .5
    return W
res_bh = backtest(bh(), R.fillna(0), None, cost); res_64 = backtest(b6040(), R.fillna(0), None, cost)
rec("BH_niftybees", res_bh, *TR, "TRAIN"); rec("5050_nifty_gold", res_64, *TR, "TRAIN")

# ---------- TEST (frozen; each run once) ----------
test_names = []
for u in UNIV:
    nm = best[u]; _, lb, k = [x for x in nm.replace("rot_", "").split("_")][0], int(nm.split("lb")[1].split("_")[0]), int(nm.split("_k")[1])
    res = rot[(u, lb, k)][0]; rec(nm, res, *TE, "TEST", {"note": "frozen best-train in universe " + u})
for L in [1, 1.5, 2]:
    rec(f"trend200_L{L}", backtest(trend_w(trend_sig(200), L), R2, None, cost2), *TE, "TEST")
    rec(f"always_L{L}", backtest(trend_w(pd.Series(1.0, index=cal), L), R2, None, cost2), *TE, "TEST")
rec("BH_niftybees", res_bh, *TE, "TEST", {"cagr_ltcg125_terminal": round(ltcg_cagr(res_bh, *TE), 4)})
rec("5050_nifty_gold", res_64, *TE, "TEST", {"cagr_ltcg125_terminal": round(ltcg_cagr(res_64, *TE), 4)})
# yearly table for key strategies
yr = {}
for nm, res in [("BH", res_bh), ("6040", res_64), ("trend200_L1", backtest(trend_w(trend_sig(200), 1), R2, None, cost2)),
                ("trend200_L2", backtest(trend_w(trend_sig(200), 2), R2, None, cost2)),
                ("always_L2", backtest(trend_w(pd.Series(1.0, index=cal), 2), R2, None, cost2))] + \
               [(best[u], rot[tuple([u, int(best[u].split("lb")[1].split("_")[0]), int(best[u].split("_k")[1])])][0]) for u in UNIV]:
    yr[nm] = worst_year(res, "2010-01-01", None)[1].round(3).to_dict()
# ---------- null for rotation (per universe best), TEST ----------
nulls = {}
for u in UNIV:
    nm = best[u]; lb = int(nm.split("lb")[1].split("_")[0]); k = int(nm.split("_k")[1])
    _, sc, cb, f = rot[(u, lb, k)]
    nulls[nm] = null_test(sc, f, R.fillna(0), None, cost, TE[0], None, n=200, periods=P)
out = dict(repairs=FIXES, first_date=first, corrupt_prints=big, best_train=best, nulls=nulls, rows=rows, yearly=yr)
json.dump(out, open(f"{HERE}/results.json", "w"), indent=1, default=str)
df = pd.DataFrame(rows)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30); pd.set_option("display.max_rows", 200)
print(df[["name","window","cagr","cagr_at","sharpe","maxdd","worst_year","turn","gross","cost_yr"]].to_string())
print(FIXES); print(json.dumps(nulls, indent=1)); print(first); print(big); print(best)
