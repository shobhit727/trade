"""Frozen pooled short book on 1-minute prices 2022-26 (rules in REPORT.md), alone and inside the account."""
import contextlib, io, sys, numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
sys.path[:0] = [".", "research/money_v3/v14_kelly_book", "research/money_v3/v11_results_short"]
from pathlib import Path
from research.money_v2.costs import fo_tax
from design import book5, C
X = pd.read_pickle("data/events/short_x.pkl"); X = X[X.d >= "2022"]; mis = set(pd.read_csv("data/events/mis.csv").s.astype(str)); X = X[X.s.isin(mis)]
cal = pd.read_pickle("data/nse_full/panel.pkl")["close"].index; cal = cal[cal >= "2022"]; SM = pd.read_pickle("data/events/symmap.pkl")
cm = pd.concat([pd.read_parquet(f, columns=["date", "symbol", "isin"]) for f in sorted(Path("data/nse_full").glob("cm_202[2-6]*.parquet"))]).dropna(); cm["symbol"] = [SM.get(a, a) for a in cm.symbol.str.strip()]; isin = cm.drop_duplicates(["date", "symbol"]).set_index(["date", "symbol"])["isin"].to_dict(); memo = {}
def fill(d, s):
    if (d, s) in memo: return memo[d, s]
    memo[d, s] = r = None; f = Path(f"data/events/min1/{isin.get((d, s))}_{d.to_period('M')}.pkl")
    if f.exists():
        y = pd.read_pickle(f); g = y[y.ts.dt.normalize() == d] if len(y) else y
        if len(g) >= 60:
            t = (g.ts.dt.hour * 60 + g.ts.dt.minute).to_numpy(); o, h, l, c, v = (g[k].to_numpy(float) for k in "ohlcv"); tp = (h + l + c) / 3; m = (t >= 910) & (t < 920); e = (t >= 556) & (t < 561); w = t >= 905
            if v[m].sum() and v[e].sum():
                k = 1.02 if w.any() and h[w].max() == l[w].min() and h[w].max() >= h.max() * .9999 and h.max() / o[0] - 1 > .03 else 1.; ex = k * np.average(tp[m], weights=v[m]); r = (1 - ex / np.average(tp[e], weights=v[e]), 1 - ex / o[0], .05 * (tp * v)[(t >= 555) & (t < 560)].sum())
    memo[d, s] = r; return r
def book(x, K, gross, rank, slip, col=0):
    x = book5(x, rank, K, gross); q = [fill(d, s) for d, s in zip(x.d, x.s)]; ok = np.array([a is not None for a in q]); x = x[ok].assign(r=[a[col] for a in q if a], cap=[a[2] for a in q if a]); x["z"] = np.minimum(x.z, x.cap); x["p"] = x.z * (x.r - .00035 - 2 * slip / 1e4) - 47
    return x.groupby("d").p.sum().reindex(cal).fillna(0), x, ok.mean()
def show(n, a):
    p, x, cov = a; Y = p.groupby(p.index.year).sum(); e = p.cumsum(); f = [f"{q.sum()/len(q)*248/1e5:6.2f} t{q.mean()/q.std()*len(q)**.5:5.1f}" for q in (p, p["2022":"2024"], p["2025"], p["2026"])]
    print(f"{n:44s} cov {cov:.0%} n{len(x):5d} {x.r.mean()*1e4:4.0f}bps | " + " | ".join(f) + f" | tax'd {(p.sum()-sum(fo_tax(Y)))/len(p)*248/1e5:5.2f} | DD {(e-e.cummax()).min()/C*100:5.1f}% worst {p.min()/C*100:5.1f}%"); return p
if __name__ == "__main__":
    print("pre-tax L/yr, t: 2022-26 | 2022-24 | 2025 | 2026"); R = {}
    for nm, a in (("PRIMARY 5 names", (5, 1., "source")), ("SECONDARY 10 names, 2x", (10, 2., "turns"))):
        for sl in (5, 10, 15): R[nm, sl] = show(f"{nm}, {sl} bps", book(X, *a, sl))
        show(f"{nm}, opening print, 10 bps", book(X, *a, 10, 1))
    S = {s: show(f"  {s} alone, 5 names, 5 bps", book(X[X.src == s], 5, 1., "source", 5)) for s in ("results", "gap", "ban")}; show("  results + ban", book(X[X.src != "gap"], 5, 1., "source", 5)); print(pd.DataFrame(S).corr().round(2).to_string())
    p = R["PRIMARY 5 names", 5]; print("without 10 best days L/yr", round((p.sum() - p.nlargest(10).sum()) / len(p) * 248 / 1e5, 2)); pd.DataFrame({f"{a[0][:9].strip()}_{a[1]}": b for a, b in R.items()}).to_csv("research/money_v3/v14_kelly_book/daily.csv")
    with contextlib.redirect_stdout(io.StringIO()): import combine as A
    print("\nACCOUNT after tax, 30/30/40 + index strangle, crash loss 14.6%: L/yr 22-26 | 25-26 | 2026 | max DD % | Sharpe over 6%"); print(f"{'no short':32s}", A.line((.3, .3, .4), 1, A.Z)); print(f"{'results short only, 5 bps':32s}", A.line((.3, .3, .4), 1, A.S["VWAP + 5 bps"]))
    for k, q in R.items(): print(f"{k[0]+', '+str(k[1])+' bps':32s}", A.line((.3, .3, .4), 1, q.reindex(A.E.index).fillna(0)))
