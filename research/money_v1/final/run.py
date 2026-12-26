"""Phase 2: clean test of the old BTC/ETH MA lead, and an independent check of the fallback mix.
Reproduce: PYTHONPATH=. python3 research/money_v1/final/run.py"""
import io, zipfile
from pathlib import Path
import numpy as np, pandas as pd, requests
from research.money_v1.harness import backtest

ROOT = Path(__file__).resolve().parents[3]; CACHE = ROOT / "data/crypto/spot_long.csv"
SPECS = {"BTCUSDT": (5, 50), "ETHUSDT": (15, 80)}

def spot_long():
    if CACHE.exists(): return pd.read_csv(CACHE, index_col=0, parse_dates=True)
    out = {}
    for s in SPECS:
        rows = {}
        for m in pd.period_range("2017-08", "2026-11", freq="M"):
            r = requests.get(f"https://data.binance.vision/data/spot/monthly/klines/{s}/1d/{s}-1d-{m}.zip", timeout=30)
            r.raise_for_status()
            z = zipfile.ZipFile(io.BytesIO(r.content))
            for ln in z.read(z.namelist()[0]).decode().splitlines():
                p = ln.split(",")
                if p[0].isdigit():
                    t = int(p[0]); t = t // 1000 if t > 1e14 else t
                    rows[pd.Timestamp(t, unit="ms").normalize()] = float(p[4])
        out[s] = pd.Series(rows)
    d = pd.DataFrame(out); d.to_csv(CACHE); return d

def sig(c, f, s): return (c.rolling(f).mean() > c.rolling(s).mean()).astype(float).where(c.rolling(s).count() == s, 0.0)
KEYS = ("cagr", "cagr_after_tax", "sharpe", "max_dd", "avg_gross")
def show(n, res, a, b, per=365, tax=.312):
    m = res.metrics(per, tax, a, b); print(f"  {n:34s}", {k: m[k] for k in KEYS}); return m

c = spot_long(); R = c.pct_change(fill_method=None)
print("spot", c.index[0].date(), c.index[-1].date(), "missing days", len(pd.date_range(c.index[0], c.index[-1])) - len(c))
S = pd.DataFrame({k: sig(c[k], *v) for k, v in SPECS.items()}) / 2
W = pd.DataFrame(.5, index=c.index, columns=c.columns)
trend = backtest(S, R, cost_bps=15)
for a, b, lab in (("2017-11-15", "2024-07-31", "CLEAN: before the tuning window"), ("2022-01-01", "2024-07-31", "clean, after the 2020-21 bull"),
                  ("2024-08-01", "2026-11-30", "contaminated: tuned here")):
    print(f"{lab} {a}..{b}")
    m = show("MA rule 50/50 BTC+ETH", trend, a, b); show("buy and hold 50/50", backtest(W, R, cost_bps=15), a, b)
    show("hold at the rule's avg exposure", backtest(W * m["avg_gross"], R, cost_bps=15), a, b)
    rng = np.random.default_rng(0); T = c.loc[a:b].index; s0 = S.loc[T]; r0 = R.loc[T]; n = len(T)
    null = [backtest(pd.DataFrame(np.roll(s0.values, k, 0), T, s0.columns), r0, cost_bps=15).metrics()["sharpe"] for k in rng.integers(60, n - 60, 500)]
    real = backtest(s0, r0, cost_bps=15).metrics()["sharpe"]
    print("  shift null p =", round((1 + sum(x >= real for x in null)) / 501, 3), "null mean", round(np.mean(null), 2))
grid = [(f, s) for f in (5, 10, 15, 20, 30) for s in (40, 50, 80, 100, 150, 200)]
g = [backtest(pd.DataFrame({k: sig(c[k], f, s) for k in c}) / 2, R, cost_bps=15).metrics(start="2018-03-01", end="2024-07-31")["sharpe"] for f, s in grid]
bh = backtest(W, R, cost_bps=15).metrics(start="2018-03-01", end="2024-07-31")["sharpe"]
print(f"clean-window grid: {sum(x > bh for x in g)}/{len(g)} MA pairs beat hold Sharpe {bh}; range {min(g)}..{max(g)}")

# ---- fallback mix
def px(n):
    d = pd.read_csv(ROOT / f"data/nse_proxies/{n}_1d.csv"); d.index = pd.to_datetime(d.ts, unit="ms").dt.normalize()
    x = d.close[~d.index.duplicated()]
    for t in pd.to_datetime(["2019-12-19", "2019-12-20"]):       # known vendor scale error
        if t in x.index:
            q = x[x.index < t].iloc[-1] / x[t]; x[t] *= 10 ** round(np.log10(q))
    return x
P = pd.DataFrame({n: px(n) for n in ("niftybees", "goldbees", "liquidbees")}).dropna(subset=["niftybees"]).ffill()
RN = P.pct_change(fill_method=None)
print("max |1d move|", RN.abs().max().round(3).to_dict())
print("liquidbees price-return CAGR 2010+:", round((P.liquidbees.iloc[-1] / P.liquidbees.loc["2010":].iloc[0]) ** (244 / len(P.loc["2010":])) - 1, 4))
btc = (1 + trend.daily).cumprod().reindex(P.index, method="ffill").pct_change(fill_method=None).fillna(0); RN["ma_rule"] = btc
def annual(mix):
    w = pd.DataFrame(np.nan, RN.index, list(mix)); v = np.array(list(mix.values()), float); cur = v.copy(); y = None
    for i, t in enumerate(RN.index):
        cur = cur * (1 + RN[list(mix)].iloc[i].fillna(0).values)
        cash = 1 - v.sum(); cur = cur / (cur.sum() + cash)
        if t.year != y: cur, y = v.copy(), t.year
        w.iloc[i] = cur
    return backtest(w, RN[list(mix)], cost_bps=8.2)
MIX = {"NIFTY only": {"niftybees": 1}, "gold only": {"goldbees": 1}, "NIFTY/gold 50/50": {"niftybees": .5, "goldbees": .5},
       "45/45/10 MA rule": {"niftybees": .45, "goldbees": .45, "ma_rule": .1}}
for a, b in (("2010-01-01", "2018-12-31"), ("2019-01-01", "2026-11-30")):
    print(a, b)
    for n, m in MIX.items():
        if "ma_rule" in m and a < "2018": continue
        show(n, annual(m), a, b, 244, .20)
