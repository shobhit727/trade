"""c3_trend: daily time-series trend per coin, vol-targeted, perps.
Usage (repo root):  python3 research/money_v1/c3_trend/run.py train     # TRAIN grid only
                    python3 research/money_v1/c3_trend/run.py test      # frozen config ONCE on TEST + null + report numbers
"""
from __future__ import annotations
import itertools, json, sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from research.money_v1.crypto_data import load
from research.money_v1.harness import backtest, after_tax_equity, scramble

OUT = Path(__file__).parent
TR = ("2020-06-01", "2023-12-31"); TE = ("2024-01-01", "2026-11-30")
TARGET_VOL = 0.20; GROSS_CAP = 2.0; VOL_LB = 60; REBAL = 7
d = load()
ALLUNI = {n: d.universe(n) for n in (2, 10, 20, 50)}

# ---------- signals (date x symbol, in [-1,1]) ----------
def sig_ma(f, s): return np.sign(d.close.rolling(f).mean() - d.close.rolling(s).mean())
def sig_ret(n): return np.sign(d.close / d.close.shift(n) - 1)
def sig_don(n):
    hh = d.close.shift(1).rolling(n).max(); ll = d.close.shift(1).rolling(n).min()
    raw = pd.DataFrame(np.where(d.close > hh, 1.0, np.where(d.close < ll, -1.0, np.nan)),
                       index=d.close.index, columns=d.close.columns)
    return raw.ffill().where(d.close.rolling(n + 1).count() > n).fillna(0.0)
MA = [(10, 50), (20, 100), (50, 200)]; DON = [20, 55, 100]; RET = [30, 90, 180]
def signal(fam: str, speed=None) -> pd.DataFrame:
    if fam == "ma": return sig_ma(*speed)
    if fam == "don": return sig_don(speed)
    if fam == "ret": return sig_ret(speed)
    if fam == "ens_ma": return sum(sig_ma(*s) for s in MA) / len(MA)
    if fam == "ens_don": return sum(sig_don(n) for n in DON) / len(DON)
    if fam == "ens_ret": return sum(sig_ret(n) for n in RET) / len(RET)
    if fam == "ens_all": return (signal("ens_ma") + signal("ens_don") + signal("ens_ret")) / 3
    raise ValueError(fam)

_btc200 = (d.close["BTCUSDT"] > d.close["BTCUSDT"].rolling(200).mean())
def apply_mode(S: pd.DataFrame, mode: str) -> pd.DataFrame:
    if mode == "LS": return S
    S = S.clip(lower=0)
    if mode == "LFG": S = S.mul(_btc200.astype(float), axis=0)
    return S

# ---------- construction ----------
COINVOL = d.ret.rolling(VOL_LB, min_periods=VOL_LB).std() * np.sqrt(365)

def targets(S: pd.DataFrame, uni: int) -> pd.DataFrame:
    """Daily target weights: S/coinvol (equal risk budget per universe name), portfolio vol-targeted
    on trailing 60d vol of the (lagged-weight) raw book, gross<=2, 10% name cap if >=10 active names."""
    m = ALLUNI[uni]
    S = S.where(m).fillna(0.0)
    raw = (S / COINVOL.where(COINVOL > 0.05)).replace([np.inf, -np.inf], np.nan).fillna(0.0) / uni
    pr = (raw.shift(1) * d.ret.fillna(0.0)).sum(axis=1)       # raw book return using yesterday's weights
    pvol = pr.rolling(VOL_LB, min_periods=VOL_LB).std() * np.sqrt(365)
    g = raw.abs().sum(axis=1)
    k = (TARGET_VOL / pvol).clip(upper=GROSS_CAP / g.where(g > 0)).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    w = raw.mul(k, axis=0)
    if uni >= 10:
        v = w.to_numpy().copy(); act = (np.abs(v) > 0).sum(axis=1) >= 10
        for _ in range(5):
            cap = 0.10 * np.abs(v).sum(axis=1, keepdims=True)
            v = np.where(act[:, None], np.clip(v, -cap, cap), v)
        w = pd.DataFrame(v, index=w.index, columns=w.columns)
    return d.tradeable(w)

def drift_weekly(T: pd.DataFrame) -> pd.DataFrame:
    """Rebalance to target every REBAL days; drift between. Returns weights to feed harness (held-after-close)."""
    t = T.to_numpy(); r = d.ret.reindex_like(T).fillna(0.0).to_numpy(); f = d.funding.reindex_like(T).fillna(0.0).to_numpy()
    out = np.zeros_like(t); h = np.zeros(t.shape[1])
    for i in range(len(t)):
        port = h @ r[i] - h @ f[i]
        h = h * (1 + r[i]) / (1 + port) if (1 + port) > 0 else h * 0
        if i % REBAL == 0: h = t[i].copy()
        out[i] = h
    return pd.DataFrame(out, index=T.index, columns=T.columns)

def run_cfg(S, uni, mode, cost_mult=1.0):
    W = drift_weekly(targets(apply_mode(S, mode), uni))
    return W, backtest(W, d.ret, d.funding, d.cost * cost_mult)

def m(res, a, b, key=None):
    x = res.metrics(start=a, end=b); return x if key is None else x[key]

# ---------- TRAIN grid (<=40 configs, declared & counted) ----------
STAGE1 = [("ma", s) for s in MA] + [("don", n) for n in DON] + [("ret", n) for n in RET] + \
         [("ens_ma", None), ("ens_don", None), ("ens_ret", None), ("ens_all", None)]   # 13, top10 LF
STAGE2_UNI = [2, 10, 20, 50]; STAGE2_MODE = ["LF", "LS", "LFG"]                          # 12 (1 overlaps)
def train():
    rows = []
    for fam, sp in STAGE1:
        W, r = run_cfg(signal(fam, sp), 10, "LF"); x = m(r, *TR)
        rows.append(dict(stage=1, fam=fam, speed=str(sp), uni=10, mode="LF", **{k: x[k] for k in ("cagr", "sharpe", "max_dd", "avg_gross")}))
    s1 = pd.DataFrame(rows); print(s1.to_string()); s1.to_csv(OUT / "train_stage1.csv", index=False)
    return s1

def train2(fam, sp):
    rows = []
    S = signal(fam, sp)
    for uni, mode in itertools.product(STAGE2_UNI, STAGE2_MODE):
        W, r = run_cfg(S, uni, mode); x = m(r, *TR)
        rows.append(dict(stage=2, fam=fam, speed=str(sp), uni=uni, mode=mode, **{k: x[k] for k in ("cagr", "cagr_after_tax", "sharpe", "max_dd", "avg_gross", "turnover_per_yr")}))
    s2 = pd.DataFrame(rows); print(s2.to_string()); s2.to_csv(OUT / "train_stage2.csv", index=False)

# ---------- full report for one config ----------
def full_report(name, W, res, bench_ret):
    out = {}
    for lab, (a, b) in (("TRAIN", TR), ("TEST", TE)):
        x = res.metrics(start=a, end=b)
        x2 = backtest(W, d.ret, d.funding, d.cost * 2).metrics(start=a, end=b)
        dd = res.daily.loc[a:b]
        mon = (1 + dd).groupby([dd.index.year, dd.index.month]).prod() - 1
        yr = (1 + dd).groupby(dd.index.year).prod() - 1
        Wp = W.loc[a:b]; Rp = d.ret.reindex_like(W).fillna(0.0).loc[a:b]; Fp = d.funding.reindex_like(W).fillna(0.0).loc[a:b]
        pn = (Wp.shift(1) * (Rp - Fp)).sum()          # per-name P&L (gross of costs)
        top3 = float(pn.abs().nlargest(3).sum() / pn.abs().sum()) if pn.abs().sum() > 0 else 0
        top3pos = float(pn.nlargest(3).sum() / pn.sum()) if pn.sum() > 0 else float("nan")
        net = Wp.sum(axis=1).shift(1).fillna(0)
        ew = d.ret.loc[a:b].where(ALLUNI[50].loc[a:b].shift(1, fill_value=False)).mean(axis=1).fillna(0)
        b_btc = np.polyfit(d.ret["BTCUSDT"].loc[a:b].fillna(0), dd, 1)[0]; b_ew = np.polyfit(ew, dd, 1)[0]
        x.update(worst_month=round(float(mon.min()), 4), cagr_2x_cost=x2["cagr"], sharpe_2x_cost=x2["sharpe"],
                 top3_pnl_share_abs=round(top3, 3), top3_pnl_share_of_net=round(top3pos, 3),
                 avg_net_exp=round(float(net.mean()), 3), max_gross=round(float(res.gross.loc[a:b].max()), 3),
                 beta_btc=round(float(b_btc), 3), beta_ew50=round(float(b_ew), 3),
                 per_year={int(k): round(float(v), 3) for k, v in yr.items()})
        out[lab] = x
    return out

def benchmarks(res):
    out = {}
    btc = d.ret[["BTCUSDT"]]
    for lab, (a, b) in (("TRAIN", TR), ("TEST", TE)):
        bh = backtest(pd.DataFrame(1.0, index=btc.index, columns=["BTCUSDT"]), btc, d.funding[["BTCUSDT"]], 0.0)  # buy&hold spot-like perp, w/ funding
        bh_nf = (1 + btc["BTCUSDT"].loc[a:b]).prod()
        x = bh.metrics(start=a, end=b)
        sv = res.daily.loc[a:b].std(); bv = btc["BTCUSDT"].loc[a:b].std(); k = sv / bv
        sc = backtest(pd.DataFrame(k, index=btc.index, columns=["BTCUSDT"]), btc, d.funding[["BTCUSDT"]], d.cost[["BTCUSDT"]])
        out[lab] = {"btc_bh": {kk: x[kk] for kk in ("cagr", "cagr_after_tax", "sharpe", "max_dd")},
                    "btc_scaled_same_vol": {**{kk: sc.metrics(start=a, end=b)[kk] for kk in ("cagr", "cagr_after_tax", "sharpe", "max_dd")}, "scale": round(float(k), 3)}}
    return out

def reference():
    """Prior repo lead: BTC dual-MA(5,50) / ETH(15,80), long/flat, 50/50, unlevered (gross<=1), daily. Tuned on 2024-08..2026-08 => TEST contaminated."""
    S = pd.DataFrame(0.0, index=d.close.index, columns=d.close.columns)
    S["BTCUSDT"] = 0.5 * (d.close["BTCUSDT"].rolling(5).mean() > d.close["BTCUSDT"].rolling(50).mean())
    S["ETHUSDT"] = 0.5 * (d.close["ETHUSDT"].rolling(15).mean() > d.close["ETHUSDT"].rolling(80).mean())
    r = backtest(d.tradeable(S), d.ret, d.funding, d.cost)
    return {lab: {k: r.metrics(start=a, end=b)[k] for k in ("cagr", "cagr_after_tax", "sharpe", "max_dd", "avg_gross", "turnover_per_yr")}
            for lab, (a, b) in (("TRAIN", TR), ("TEST", TE))}

def null_tests(S, uni, mode, n=200):
    a, b = TE
    real = backtest(drift_weekly(targets(apply_mode(S, mode), uni)), d.ret, d.funding, d.cost).metrics(start=a, end=b)["sharpe"]
    rng = np.random.default_rng(0); sh, sc = [], []
    L = len(S)
    for k in range(n):
        Sn = np.array(S.to_numpy(), copy=True)
        for j in range(Sn.shape[1]): Sn[:, j] = np.roll(Sn[:, j], int(rng.integers(60, 601)))
        Sn = pd.DataFrame(Sn, index=S.index, columns=S.columns)
        sh.append(backtest(drift_weekly(targets(apply_mode(Sn, mode), uni)), d.ret, d.funding, d.cost).metrics(start=a, end=b)["sharpe"])
        Sc = scramble(S.where(ALLUNI[uni]), k).fillna(0.0)
        sc.append(backtest(drift_weekly(targets(apply_mode(Sc, mode), uni)), d.ret, d.funding, d.cost).metrics(start=a, end=b)["sharpe"])
    p = lambda v: float((1 + np.sum(np.array(v) >= real)) / (1 + len(v)))  # noqa: E731
    return {"real_sharpe": real, "p_shift": p(sh), "shift_mean": float(np.mean(sh)), "shift_p95": float(np.percentile(sh, 95)),
            "p_scramble": p(sc), "scramble_mean": float(np.mean(sc)), "scramble_p95": float(np.percentile(sc, 95)), "n": n}

# FROZEN after TRAIN (filled in before running `test`)
FROZEN = dict(fam="ens_don", speed=None, uni=10, mode="LFG")   # frozen from TRAIN (25 configs tried)

def test():
    assert FROZEN, "freeze config first"
    S = signal(FROZEN["fam"], FROZEN["speed"])
    W, res = run_cfg(S, FROZEN["uni"], FROZEN["mode"])
    rep = full_report("frozen", W, res, None)
    rep["bench"] = benchmarks(res); rep["reference_btc5_50_eth15_80"] = reference()
    rep["null"] = null_tests(S, FROZEN["uni"], FROZEN["mode"])
    rep["frozen"] = {k: (list(v) if isinstance(v, tuple) else v) for k, v in FROZEN.items()}
    res.daily.rename("ret").rename_axis("date").to_csv(OUT / "daily.csv")
    json.dump(rep, open(OUT / "test_results.json", "w"), indent=1, default=str)
    print(json.dumps(rep, indent=1, default=str))

if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "train": train()
    elif cmd == "train2": train2(sys.argv[2], json.loads(sys.argv[3]) if len(sys.argv) > 3 else None)
    elif cmd == "test": test()
