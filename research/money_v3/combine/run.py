"""Every combination of every strategy stream, walk-forward. PYTHONPATH=. python3 research/money_v3/combine/run.py
Streams are net daily returns per 1x capital/notional. For each year Y: score ALL 2^N risk-parity subsets on data before Y, trade the pick in Y."""
import glob, os, numpy as np, pandas as pd
from numba import njit, prange
from research.money_v2.costs import CAPITAL, fo_tax
START, YEARS = "2020-06-01", range(2022, 2027)
def rd(f, col="ret", scale=1.0):
    d = pd.read_csv(f, index_col=0, parse_dates=True); return d[col] * scale if col in d else d.iloc[:, 0] * scale
def streams():
    a, b = "research/money_v1/", "research/money_v2/"; S = {}; I = {}                # I: (gap loss per 1x at index -10% / BTC -20%, capital or margin per 1x, funded?)
    def add(n, s, gap, cap): S[n] = s[~s.index.duplicated()].sort_index(); I[n] = (gap, cap)
    from research.money_v2.v6_strangle.sim import daily, legs, sensex, nifty
    T = pd.read_pickle("data/nse_full/v6_paths.pkl")
    for ix, tr in T.items():
        for off in (3, 2, 1):
            q = [x for x in tr if x[1] == off]; add(f"strangle_{ix}_E{off}", daily(q, "naked") * 3, .085, .15)
        add(f"winged_{ix}", daily(tr, "winged"), .035, .06)
    for n, k in (("nifty", "niftybees"), ("gold", "goldbees"), ("junior", "juniorbees"), ("bank", "bankbees")):
        f = f"data/nse_proxies/{k}_1d.csv"; f = f if os.path.exists(f) else f"research/money_v1/nse_etf/data/{k}_1d.csv"
        d = pd.read_csv(f); d.index = pd.to_datetime(d.ts, unit="ms").dt.normalize() if "ts" in d else pd.to_datetime(d.iloc[:, 0]); q = d["close"] if "close" in d else d["Close"]; q = q[~q.index.duplicated()]; r = q.pct_change(fill_method=None); add(n, r.where(r.abs() < .3, 0), dict(gold=.03).get(n, .11), 1.)
        ma = (q > q.rolling(200).mean()).shift(1) == True; add(n + "_200d", (r.where(r.abs() < .3, 0) * ma), dict(gold=.03).get(n, .11), 1.)
    add("stock_strangle", rd("research/money_v3/o3_stock_options/daily.csv", "pnl_rs", 1 / 4.8e6), .066, .22)      # booked at monthly exit
    x = S["nifty"]; m = x.index.to_series(); k = m.groupby([m.dt.year, m.dt.month]).cumcount(); kr = m.groupby([m.dt.year, m.dt.month]).cumcount(ascending=False)
    on = (k < 3) | (kr < 1); add("month_turn", x * on - on.astype(int).diff().abs().fillna(0) * 4e-4, .10, .13)
    c = pd.read_csv("data/crypto/spot_long.csv", index_col=0, parse_dates=True)
    for s, (f, l) in dict(BTCUSDT=(5, 50), ETHUSDT=(15, 80)).items():
        g = (c[s].rolling(f).mean() > c[s].rolling(l).mean()).astype(float).shift(1).fillna(0); add("ma_" + s[:3], g * c[s].pct_change() - g.diff().abs().fillna(0) * .0015, .20, 1.)
    add("carry_hedged", rd(a + "c2_carry/daily_A.csv"), .01, 1.); add("carry_xs", rd(a + "c2_carry/daily_B.csv"), .05, .4)
    add("crypto_mom", rd(a + "c1_xsmom/daily.csv"), .05, .4); add("crypto_trend", rd(a + "c3_trend/daily.csv"), .10, .4)
    add("crypto_rev", rd(a + "c4_reversal/daily.csv"), .05, .4); add("crypto_lottery", rd(a + "c4_reversal/daily_lottery.csv"), .05, .4)
    add("nse_momlowvol", rd(b + "v4_stocks/daily.csv"), .12, 1.); add("intraday_expiry", rd(b + "v1_intraday_index/daily.csv", "pnl_1x", 1 / CAPITAL), 0., .13)
    return S, I
@njit(parallel=True, fastmath=True)
def allsubsets(s, C, out):
    n = len(s)
    for m in prange(1, len(out)):
        a = 0.0; q = 0.0
        for i in range(n):
            if m >> i & 1:
                a += s[i]; q += C[i, i]
                for j in range(i):
                    if m >> j & 1: q += 2 * C[i, j]
        out[m] = a / np.sqrt(max(q, 1e-9))
def main():
    S, I = streams(); names = list(S); cal = pd.bdate_range(START, "2026-11-30")
    def onto(s):                                                                        # weekend crypto P&L rolls into the next business day
        z = s.fillna(0)[START:"2026-11-30"].cumsum(); return z.reindex(z.index.union(cal)).ffill().fillna(0).reindex(cal).diff().fillna(z.iloc[0] if len(z) else 0)
    R = pd.DataFrame({n: onto(S[n]) for n in names}); W5 = R.rolling(5).sum()          # 5-day sums: robust to calendar mismatch in correlations
    full = R.apply(lambda z: round(z.mean() / z.std() * 252 ** .5, 2)); print("full-window Sharpe:", full.sort_values(ascending=False).to_dict())
    gap, cap = (np.array([I[n][k] for n in names]) for k in (0, 1)); M = len(names); print("streams", M, "subsets", 2 ** min(M, 26))
    books = {}; pers = []; picks = {}
    for Y in YEARS:
        tr, te = R.loc[:f"{Y-1}-12-31"], R.loc[f"{Y}"]; act = [i for i in range(M) if (tr.iloc[:, i] != 0).sum() > 15]
        sh = np.array([tr.iloc[:, i].mean() / tr.iloc[:, i].std() * 252 ** .5 for i in act]); act = [act[i] for i in np.argsort(-sh)[:24]]        # 2^24 subsets per fold
        vol = tr.iloc[:, act].std().values * 252 ** .5; mu = tr.iloc[:, act].mean().values * 252 / vol; C = W5.iloc[:len(tr), act].corr().fillna(0).values * .9 + np.eye(len(act)) * .1
        out = np.zeros(2 ** len(act)); allsubsets(mu, C, out); top = np.argsort(-out)[:5000]; bits = lambda m: np.array([(m >> i) & 1 for i in range(len(act))], float)
        teS = te.iloc[:, act].values / vol; rnd = np.random.default_rng(0).integers(1, 2 ** len(act), 4000); B = np.array([bits(m) for m in rnd]); X = teS @ B.T; pers.append(np.corrcoef(out[rnd], X.mean(0) / X.std(0))[0, 1])
        shr = np.clip(np.linalg.solve(C * .5 + np.eye(len(act)) * .5, mu), 0, None)
        W = {"best single": np.eye(len(act))[0], "best of all subsets": bits(top[0]), "average of top 5000 subsets": np.mean([bits(m) for m in top], 0), "max-Sharpe (shrunk)": shr, "all, equal risk": np.ones(len(act)),
             "index strangles + stock strangle": np.array([float(names[i] in ("strangle_NIFTY_E3", "strangle_NIFTY_E2", "strangle_SENSEX_E3", "strangle_SENSEX_E2")) / 2 + float(names[i] == "stock_strangle") for i in act]),
             "+ gold + NIFTY": np.array([float(names[i] in ("strangle_NIFTY_E3", "strangle_NIFTY_E2", "strangle_SENSEX_E3", "strangle_SENSEX_E2")) / 2 + float(names[i] == "stock_strangle") + .5 * float(names[i] in ("gold", "nifty")) for i in act]),
             "index strangles only": np.array([float(names[i] in ("strangle_NIFTY_E3", "strangle_NIFTY_E2", "strangle_SENSEX_E3", "strangle_SENSEX_E2")) for i in act])}
        W |= {f"random subset {k}": bits(m) for k, m in enumerate(rnd[:200])}
        for k, w in W.items():
            w = w / vol
            if w.sum() == 0: continue
            t = tr.iloc[:, act].values @ w; eq = np.cumsum(t); dd = -(eq - np.maximum.accumulate(eq)).min(); f = min(.15 / (w @ gap[act]), 1 / (w @ cap[act]), .20 / max(dd, 1e-9))   # gap 15%, capital 100%, training DD 20%
            idle = max(0, 1 - f * (w @ cap[act])) * .8 * .06 / 252; books.setdefault(k, []).append(pd.Series(te.iloc[:, act].values @ w * f + 0 * idle, te.index)); books.setdefault(k + "|idle", []).append(pd.Series(idle, te.index))
            if not k.startswith("random"): picks.setdefault(k, {})[Y] = {names[act[i]]: round(float(w[i] * f), 2) for i in np.argsort(-w * vol) if w[i] * f > .005}
    print("does training rank predict next year? corr per year:", np.round(pers, 2)); rows = []; rs = []
    for k, v in books.items():
        if k.endswith("|idle"): continue
        r = pd.concat(v); i = pd.concat(books[k + "|idle"]); y = len(r) / 252; yr = r.groupby(r.index.year).sum() * CAPITAL; eq = r.cumsum()
        z = dict(book=k, sharpe=r.mean() / r.std() * 252 ** .5, t=r.mean() / r.std() * len(r) ** .5, Rs_L_yr=r.sum() * CAPITAL / y / 1e5, idle_L=i.sum() * CAPITAL / y / 1e5, at312_L=(yr.sum() - sum(fo_tax(yr))) / y / 1e5, DD=(eq - eq.cummax()).min() * 100, worst_day=r.min() * 100, losing_yrs=int((yr < 0).sum()))
        (rs if k.startswith("random") else rows).append(z)
        if k == "average of top 5000 subsets": r.mul(CAPITAL).rename("pnl_rs").to_csv(os.path.dirname(__file__) + "/daily.csv", index_label="date")
    print(pd.DataFrame(rows).round(2).to_string(index=False)); q = pd.DataFrame(rs); print("random subsets median/90%:", q[["sharpe", "Rs_L_yr", "DD"]].quantile([.5, .9]).round(2).to_dict("list"))
    for k in ("best of all subsets", "average of top 5000 subsets"): print(k, picks[k].get(2022), "\n   2026:", picks[k].get(2026))
main()
