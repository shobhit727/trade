"""C4 short-horizon cross-sectional reversal (+ anti-lottery second candidate).
Reproduce: python3 research/money_v1/c4_reversal/run.py   (from repo root)
Stages: TRAIN search (<=40 configs total, counted) -> freeze -> TEST once each (reversal, lottery)."""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[3]; sys.path.insert(0, str(ROOT))
from research.money_v1.crypto_data import load
from research.money_v1.harness import backtest, null_test, after_tax_equity

OUT = Path(__file__).parent
TR = ("2020-06-01", "2023-12-31"); TE = ("2024-01-01", "2026-11-30")
d = load(); R = d.ret
btc = R["BTCUSDT"]
UNI = {n: d.universe(n) for n in (30, 50, 100)}
Q = 0.2  # quantile per side
CAP = 0.10

# ---- signals (computed on full history) ----
beta = R.rolling(90, min_periods=60).cov(btc).div(btc.rolling(90, min_periods=60).var(), axis=0)
resid = R - beta.mul(btc, axis=0)
relvol = d.qv / d.qv.rolling(30, min_periods=20).median()

def rev_score(lb, U, mode, vol):
    x = R if mode == "raw" else resid
    s = -((1 + x).rolling(lb).apply(np.prod, raw=True) - 1) if mode == "raw" else -x.rolling(lb).sum()
    s = s.where(UNI[U])
    if vol == "low":   # fade only low-volume moves: keep names whose lb-day avg relative volume is below xs median
        rv = relvol.rolling(lb, min_periods=1).mean().where(UNI[U])
        s = s.where(rv.lt(rv.median(axis=1), axis=0))
    return s

def to_w(H, q=Q):
    def f(score):
        rk = score.rank(axis=1, pct=True)
        n = score.notna().sum(axis=1)
        lo = (rk > 1 - q).astype(float); sh = (rk <= q).astype(float)   # high score = long
        lo = lo.div(lo.sum(axis=1).replace(0, np.nan), axis=0) * 0.5
        sh = sh.div(sh.sum(axis=1).replace(0, np.nan), axis=0) * 0.5
        w = (lo - sh).clip(-CAP, CAP).fillna(0.0)
        w = w.rolling(H, min_periods=1).mean() if H > 1 else w   # overlapping tranches
        return d.tradeable(w)
    return f

def run(score, H, cost_mult=1.0, q=Q):
    return backtest(to_w(H, q)(score), R, d.funding, d.cost * cost_mult)

def gross_be(score, H, start, end, q=Q):
    """gross (zero-cost, with funding) arithmetic annual return and break-even bps per unit traded notional"""
    r0 = run(score, H, 0.0, q)
    dd = r0.daily.loc[start:end]; t = r0.turnover.loc[start:end]
    ann = dd.mean() * 365
    return ann, float(t.sum() / (len(dd) / 365)), ann / (t.sum() / (len(dd) / 365)) * 1e4

# ---- TRAIN search, counted ----
log = []
def trial(name, score, _H, **kw):
    r = run(score, _H); m = r.metrics(start=TR[0], end=TR[1])
    ann, to, be = gross_be(score, _H, *TR)
    log.append(dict(name=name, n=len(log) + 1, sharpe=m["sharpe"], cagr=m["cagr"], dd=m["max_dd"],
                    gross_ann=round(ann, 3), turn=round(to, 1), be_bps=round(be, 2), **kw))
    print(log[-1], flush=True)
    return m["sharpe"]

S = {}  # sharpe by key
for lb in (1, 2, 3, 5, 7):
    for H in (1, 3, 5):
        S[(lb, H)] = trial(f"rev lb{lb} H{H} U50 raw all", rev_score(lb, 50, "raw", "all"), H, kind="rev", lb=lb, H=H, U=50, mode="raw", vol="all")
# plateau-smoothed pick: own + mean of grid neighbours
lbs, Hs = (1, 2, 3, 5, 7), (1, 3, 5)
def smooth(k):
    lb, H = k; i, j = lbs.index(lb), Hs.index(H)
    nb = [S[(lbs[a], Hs[b])] for a in range(max(0, i-1), min(5, i+2)) for b in range(max(0, j-1), min(3, j+2))]
    return 0.5 * S[k] + 0.5 * np.mean(nb)
best = max(S, key=smooth); LB, H0 = best
print("stage1 pick", best, flush=True)
V = {}
for U in (30, 100):
    V[("U", U)] = trial(f"rev lb{LB} H{H0} U{U} raw all", rev_score(LB, U, "raw", "all"), H0, kind="rev", lb=LB, H=H0, U=U, mode="raw", vol="all")
V["resid"] = trial(f"rev lb{LB} H{H0} U50 resid all", rev_score(LB, 50, "resid", "all"), H0, kind="rev", lb=LB, H=H0, U=50, mode="resid", vol="all")
V["vol"] = trial(f"rev lb{LB} H{H0} U50 raw lowvol", rev_score(LB, 50, "raw", "low"), H0, kind="rev", lb=LB, H=H0, U=50, mode="raw", vol="low")
V["rv"] = trial(f"rev lb{LB} H{H0} U50 resid lowvol", rev_score(LB, 50, "resid", "low"), H0, kind="rev", lb=LB, H=H0, U=50, mode="resid", vol="low")
# stage 3: combine the best U with best mode/vol
bestU = max((30, 50, 100), key=lambda u: V[("U", u)] if u != 50 else S[best])
cm = max([("raw", "all", S[best]), ("resid", "all", V["resid"]), ("raw", "low", V["vol"]), ("resid", "low", V["rv"])], key=lambda x: x[2])
if bestU != 50 and (cm[0], cm[1]) != ("raw", "all"):
    trial(f"rev lb{LB} H{H0} U{bestU} {cm[0]} {cm[1]}", rev_score(LB, bestU, cm[0], cm[1]), H0, kind="rev", lb=LB, H=H0, U=bestU, mode=cm[0], vol=cm[1])
# also the slowest holding (H=5) at the freeze lb is already in grid; add neighbours for plateau on the chosen combo
cfgs = [l for l in log if l["kind"] == "rev"]
froz = max(cfgs, key=lambda l: l["sharpe"])
print("FROZEN rev:", froz, flush=True)

# ---- lottery (anti-lottery MAX) TRAIN: second candidate, separate, small grid ----
mx = R.rolling(30, min_periods=25).max()
def lot_score(U): return (-mx).where(UNI[U])
LS = []
for U in (50, 100):
    for H in (5, 10, 21):
        n0 = len(log)
        s = trial(f"lottery MAX30 U{U} H{H}", lot_score(U), H, kind="lot", U=U, H=H); LS.append((s, U, H))
lfroz = max([l for l in log if l["kind"] == "lot"], key=lambda l: l["sharpe"])
print("FROZEN lot:", lfroz, "| total TRAIN configs:", len(log), flush=True)
assert len(log) <= 40
pd.DataFrame(log).to_csv(OUT / "train_configs.csv", index=False)

# ---- TEST: once each ----
def report(name, score, H, start, end):
    r = run(score, H); r2 = run(score, H, 2.0)
    m = r.metrics(start=start, end=end); m2 = r2.metrics(start=start, end=end)
    ann, to, be = gross_be(score, H, start, end)
    dd = r.daily.loc[start:end]
    w = to_w(H)(score).shift(1).reindex(R.index).fillna(0.0)
    pnl = (w * R.fillna(0)).loc[start:end]
    contrib = pnl.sum().sort_values()
    tot = contrib.sum()
    top3 = contrib.abs().sort_values(ascending=False).head(3)
    ew = R.where(UNI[50]).mean(axis=1).loc[start:end]
    X = lambda y: np.polyfit(y.loc[dd.index], dd, 1)[0]
    mon = (1 + dd).groupby([dd.index.year, dd.index.month]).prod() - 1
    yr = ((1 + dd).groupby(dd.index.year).prod() - 1).round(3).to_dict()
    wd = dd.idxmin()
    wc = (w.loc[wd] * R.loc[wd]).sort_values()
    out = dict(name=name, **m, cagr_2x_cost=m2["cagr"], sharpe_2x=m2["sharpe"],
               gross_ann_nocost=round(ann, 4), breakeven_bps_per_side=round(be, 2),
               avg_net_exposure=round(float(w.loc[start:end].sum(axis=1).mean()), 4),
               beta_btc=round(float(X(btc)), 3), beta_ew50=round(float(X(ew)), 3),
               worst_month=round(float(mon.min()), 4), per_year=yr,
               top3_names=[(k, round(float(contrib[k]), 3)) for k in top3.index], total_pnl_sum=round(float(tot), 3),
               worst_day=str(wd.date()), worst_day_ret=round(float(dd.min()), 4),
               worst_day_movers=[(k, round(float(w.loc[wd, k]), 3), round(float(R.loc[wd, k]), 3)) for k in list(wc.index[:3])],
               names_traded=int((w.loc[start:end] != 0).any().sum()),
               min_med_qv_musd=round(float((d.qv.where(w.abs() > 0).loc[start:end].median().median()) / 1e6), 1))
    return out, r

def nulls(score, H, n=200):
    return null_test(score, to_w(H), R, d.funding, d.cost, start=TE[0], end=TE[1], n=n)

def full(name, f, U, H, lb=None):
    pass

res = {}
# train metrics of frozen
def score_of(c):
    return rev_score(c["lb"], c["U"], c["mode"], c["vol"]) if c["kind"] == "rev" else lot_score(c["U"])
for tag, c in (("reversal", froz), ("lottery", lfroz)):
    sc = score_of(c); H = c["H"]
    tr, _ = report(tag + "_TRAIN", sc, H, *TR)
    te, r = report(tag + "_TEST", sc, H, *TE)
    nl = nulls(sc, H)
    te["null"] = nl
    res[tag] = dict(config={k: v for k, v in c.items()}, train=tr, test=te)
    if tag == "reversal":
        r.daily.rename("ret").rename_axis("date").to_csv(OUT / "daily.csv")
    else:
        r.daily.rename("ret").rename_axis("date").to_csv(OUT / "daily_lottery.csv")
    print(tag, json.dumps(res[tag], indent=1, default=str), flush=True)
btc_te = ((1 + btc.loc[TE[0]:TE[1]]).prod()) ** (365 / len(btc.loc[TE[0]:TE[1]])) - 1
res["btc_hold_test_cagr"] = round(float(btc_te), 4)
json.dump(res, open(OUT / "results.json", "w"), indent=1, default=str)
