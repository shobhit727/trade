"""C1 cross-sectional momentum on USDT perps. Usage (repo root):
    python3 research/money_v1/c1_xsmom/run.py train   # 40 TRAIN configs -> train_results.csv, frozen.json
    python3 research/money_v1/c1_xsmom/run.py test    # ONE frozen config on TEST + null + report numbers
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from research.money_v1.crypto_data import load  # noqa: E402
from research.money_v1.harness import after_tax_equity, backtest, null_test  # noqa: E402

HERE = Path(__file__).parent
TR0, TR1 = "2020-06-01", "2023-12-31"
TE0, TE1 = "2024-01-01", "2026-11-30"
Q, CAP = 0.2, 0.10
LOOKS = [7, 14, 30, 60, 90]

# ---- 40 declared configs: (lookback, skip, universe, rebal, weighting, mode, neutral)
CONFIGS: list[tuple] = []
CONFIGS += [(L, 0, U, "W", "ew", "ls", "dollar") for L, U in itertools.product(LOOKS, [30, 50, 100])]  # 15
CONFIGS += [(L, 1, 50, "W", "ew", "ls", "dollar") for L in LOOKS]    # skip last day          5
CONFIGS += [(L, 0, 50, "D", "ew", "ls", "dollar") for L in LOOKS]    # daily rebalance        5
CONFIGS += [(L, 0, 50, "W", "iv", "ls", "dollar") for L in LOOKS]    # inverse-vol weights    5
CONFIGS += [(L, 0, 50, "W", "ew", "long", "dollar") for L in LOOKS]  # long-only top          5
CONFIGS += [(L, 0, 50, "W", "ew", "ls", "beta") for L in LOOKS]      # beta-neutral           5
assert len(CONFIGS) == 40

d = load()
RET = d.ret
BTC = RET["BTCUSDT"]
VOL30 = RET.rolling(30, min_periods=20).std()
BETA = (RET.rolling(90, min_periods=60).cov(BTC) / BTC.rolling(90, min_periods=60).var().values[:, None]
        if False else None)
_var = BTC.rolling(90, min_periods=60).var()
BETA = RET.rolling(90, min_periods=60).cov(BTC).div(_var, axis=0).clip(0.2, 3.0)
_U = {n: d.universe(n) for n in (30, 50, 100)}


def score_for(cfg) -> pd.DataFrame:
    L, skip, U = cfg[0], cfg[1], cfg[2]
    s = d.close.shift(skip) / d.close.shift(skip + L) - 1
    return s.where(_U[U])


def to_weights_factory(cfg):
    L, skip, U, reb, wt, mode, neu = cfg

    def to_w(score: pd.DataFrame) -> pd.DataFrame:
        idx, cols = score.index, score.columns
        S = score.values
        R = RET.reindex(index=idx, columns=cols).fillna(0.0).values
        V = VOL30.reindex(index=idx, columns=cols).values
        B = BETA.reindex(index=idx, columns=cols).values
        out = np.zeros_like(S)
        held = np.zeros(S.shape[1])
        dow = idx.dayofweek
        for i in range(len(idx)):
            if i > 0:  # drift previous weights through day i
                port = float(held @ R[i])
                den = 1 + port
                held = held * (1 + R[i]) / den if den > 0 else held * 0
            if reb == "D" or dow[i] == 0:
                held = _target(S[i], V[i], B[i], wt, mode, neu)
            out[i] = held
        return d.tradeable(pd.DataFrame(out, index=idx, columns=cols))
    return to_w


def _leg_w(idx, wt, v):
    w = np.ones(len(idx)) if wt == "ew" else 1.0 / np.where(np.isfinite(v[idx]) & (v[idx] > 0), v[idx], np.nanmedian(v))
    return w / w.sum()


def _target(s, v, b, wt, mode, neu):
    ok = np.where(np.isfinite(s))[0]
    n = len(ok)
    w = np.zeros(len(s))
    if n < 10:
        return w
    k = max(1, int(round(Q * n)))
    order = ok[np.argsort(s[ok], kind="stable")]
    short_i, long_i = order[:k], order[-k:]
    lw = _leg_w(long_i, wt, v)
    sw = _leg_w(short_i, wt, v)
    if mode == "long":
        a, c = 1.0, 0.0
    elif neu == "beta":
        bl = float(lw @ np.nan_to_num(b[long_i], nan=1.0))
        bs = float(sw @ np.nan_to_num(b[short_i], nan=1.0))
        a = bs / (bl + bs)
        c = 1 - a
    else:
        a = c = 0.5
    w[long_i] = a * lw
    if mode != "long":
        w[short_i] = -c * sw
    if k >= 10 or True:  # cap 10% of gross, unless <10 names in the book
        if (np.count_nonzero(w)) >= 10:
            w = np.clip(w, -CAP, CAP)
    return w


def run(cfg, start, end, cost_mult=1.0, funding=True):
    sc = score_for(cfg)
    w = to_weights_factory(cfg)(sc)
    r = backtest(w, RET, d.funding if funding else None, d.cost * cost_mult)
    return r, w


def train():
    rows = []
    for cfg in CONFIGS:
        r, _ = run(cfg, TR0, TR1)
        m = r.metrics(start=TR0, end=TR1)
        rows.append(dict(zip(["L", "skip", "U", "reb", "wt", "mode", "neu"], cfg)) | {
            k: m[k] for k in ("cagr", "cagr_after_tax", "sharpe", "max_dd", "turnover_per_yr")})
        print(rows[-1], flush=True)
    df = pd.DataFrame(rows)
    # plateau-aware freeze: smooth Sharpe across adjacent lookbacks within the same family
    fam = ["skip", "U", "reb", "wt", "mode", "neu"]
    df["sh_smooth"] = np.nan
    for _, g in df.groupby(fam):
        g = g.sort_values("L")
        df.loc[g.index, "sh_smooth"] = g.sharpe.rolling(3, center=True, min_periods=2).mean().values
    df.to_csv(HERE / "train_results.csv", index=False)
    # freeze only among the track's own strategy (dollar-neutral long-short); long-only has ~-90% MaxDD (beta book)
    # and beta-neutral is a variant; both stay in train_results.csv as comparisons.
    elig = df[(df["mode"] == "ls") & (df.neu == "dollar")]
    best = df.loc[elig.sh_smooth.idxmax()]
    cfg = [int(best.L), int(best.skip), int(best.U), best.reb, best.wt, best["mode"], best.neu]
    (HERE / "frozen.json").write_text(json.dumps(cfg))
    print("FROZEN", cfg, "smoothSharpe", best.sh_smooth, "ownSharpe", best.sharpe)


def stats(r, w, cfg, a, b):
    m = r.metrics(start=a, end=b)
    d_ = r.daily.loc[a:b]
    yrs = len(d_) / 365
    mm = (1 + d_).resample("ME").prod() - 1
    m["worst_month"] = round(float(mm.min()), 4)
    m["avg_net_exposure"] = round(float(w.shift(1).loc[a:b].sum(axis=1).mean()), 3)
    ew = RET.where(_U[50].shift(1, fill_value=False)).mean(axis=1).loc[a:b]
    for nm, x in (("btc", BTC.loc[a:b]), ("ew50", ew)):
        xx = pd.concat([d_, x], axis=1).dropna()
        m[f"beta_{nm}"] = round(float(np.cov(xx.iloc[:, 0], xx.iloc[:, 1])[0, 1] / xx.iloc[:, 1].var()), 3)
    m["btc_bh_cagr"] = round(float((1 + BTC.loc[a:b]).prod() ** (1 / yrs) - 1), 4)
    m["ew50_cagr"] = round(float((1 + ew).prod() ** (1 / yrs) - 1), 4)
    h = w.shift(1).loc[a:b]
    pn = (h * RET.loc[a:b].fillna(0) - h * d.funding.loc[a:b]).sum()
    tot = pn.sum()
    m["top3_pnl_share"] = round(float(pn.abs().nlargest(3).sum() / pn.abs().sum()), 3)
    m["top3_names"] = list(pn.abs().nlargest(3).index)
    r2, _ = run(cfg, a, b, cost_mult=2.0)
    m2 = r2.metrics(start=a, end=b)
    m["cagr_2x_cost"], m["sharpe_2x_cost"] = m2["cagr"], m2["sharpe"]
    m["per_year"] = {int(y): round(float((1 + x).prod() - 1), 4) for y, x in d_.groupby(d_.index.year)}
    m["tot_pnl_sum"] = round(float(tot), 3)
    return m


def test():
    cfg = tuple(json.loads((HERE / "frozen.json").read_text()))
    r, w = run(cfg, TE0, TE1)
    out = {"cfg": cfg, "TRAIN": stats(r, w, cfg, TR0, TR1), "TEST": stats(r, w, cfg, TE0, TE1)}
    sc = score_for(cfg)
    out["null_TEST"] = null_test(sc, to_weights_factory(cfg), RET, d.funding, d.cost, TE0, TE1, n=200)
    r.daily.loc[TR0:TE1].rename("ret").rename_axis("date").to_csv(HERE / "daily.csv")
    (HERE / "test_results.json").write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    {"train": train, "test": test}[sys.argv[1]]()
