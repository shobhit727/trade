"""Try to break: every morning short at the open the n stocks with the highest trailing mean overnight return, cover at the close.
Independent of h3_events. PYTHONPATH=. python3 research/money_v3/v7_intraday_short/attack.py
Signal at close t (needs only data to t), trade day t+1. Costs from costs.py; slippage swept. Circuit trap: a short whose stock closes locked at the
day's high near a price band is covered at the NEXT open plus 2% (exchange auction), not at the close. Opens locked at the lower band are not sellable."""
import numpy as np, pandas as pd, glob
from research.money_v2.stocks import load
from research.money_v2.costs import equity, fo_tax, CAPITAL
p = load(); O, H, L, C = (p[k].to_numpy("float64") for k in ("open", "high", "low", "close")); V = p["value"].to_numpy("float64"); BE = p["be"].to_numpy(bool); idx = p["close"].index; col = p["close"].columns; T, N = C.shape
PC = p["close"].ffill().shift(1).to_numpy("float64"); gap = O / PC - 1; idr = C / O - 1; dr = C / PC - 1
FO = np.zeros((T, N), bool)
for f in sorted(glob.glob("data/nse_full/fo_*.parquet")):
    d = pd.read_parquet(f, columns=["date", "symbol", "inst"]); d = d[d.inst.astype(str).str.contains("STK|STF")].drop_duplicates(["date", "symbol"]); a, b = idx.get_indexer(d.date), col.get_indexer(d.symbol.astype(str).str.strip()); k = (a >= 0) & (b >= 0); FO[a[k], b[k]] = True
ADV = pd.DataFrame(V).fillna(0).rolling(60).median().to_numpy()
near = lambda x: np.min([np.abs(x - b) for b in (.02, .05, .10, .20)], 0) < .003
trap = (C >= H * .9995) & near(dr) & ~FO; dead_open = near(-gap) & (O <= L * 1.0005) & ~FO
nxo = np.vstack([O[1:], np.full(N, np.nan)]); trapret = np.where(np.isfinite(nxo), nxo * 1.02 / O - 1, .25)
base_cost = (equity(500, 840, "S", True, 0) + equity(500, 840, "B", True, 0)) / (500 * 840); print("statutory+brokerage round trip bps", round(base_cost * 1e4, 2), "| FO name-days", FO.sum())
def score(w, kind="on"): 
    g = pd.DataFrame(np.clip(np.nan_to_num(gap), -.2, .2)); i = pd.DataFrame(np.clip(np.nan_to_num(idr), -.2, .2)); a = g.rolling(w).mean(); return (a if kind == "on" else a - i.rolling(w).mean() if kind == "tug" else -i.rolling(w).mean()).to_numpy()
def book(s, uni, n, circuit=True, noBE=True, cap=.01, worse=0.0, rnd=None):
    """daily gross return per slot (n slots, equal), number of filled slots"""
    ok = uni & np.isfinite(C); sc = np.where(ok, s, -np.inf)
    if rnd is not None: sc = np.where(ok, rnd.random(sc.shape), -np.inf)
    pick = np.argpartition(-sc, n, 1)[:-1, :n]; good = np.take_along_axis(sc[:-1], pick, 1) > -np.inf
    g = lambda M: np.take_along_axis(M[1:], pick, 1)
    r = -g(idr); good &= np.isfinite(r)
    if noBE: good &= ~g(BE)
    if circuit: r = np.where(g(trap), -np.take_along_axis(trapret[1:], pick, 1), r); good &= ~g(dead_open)
    if worse: r = r - worse * ((g(O) - g(L)) / g(O) + (g(H) - g(C)) / g(O))                  # fills part-way to the day's low (sell) and high (buy)
    size = np.minimum(1 / n, cap * np.take_along_axis(ADV[:-1], pick, 1) / CAPITAL); return np.where(good, r, 0), np.where(good, size, 0), idx[1:], pick
def rep(nm, b, slip=5, show=True):
    r, sz, d, _ = b; x = pd.Series((sz * (r - base_cost - 2 * slip / 1e4)).sum(1), d); o = {}
    for a, e in (("2008", "2015"), ("2016", "2020"), ("2021", "2026")):
        q = x[a:e]; o[a[2:] + "-" + e[2:]] = f"{q.mean()*252*21:6.1f}L t{q.mean()/q.std()*len(q)**.5:5.1f}"
    q = x["2021":]; yr = q.groupby(q.index.year).sum() * CAPITAL; eq = q.cumsum(); k = sz["2021" <= d.astype(str)] if False else sz[-len(q):]; rr = r[-len(q):]
    o |= dict(gross_bps=round((rr * (k > 0)).sum() / (k > 0).sum() * 1e4, 1), net312=round((yr.sum() - sum(fo_tax(yr))) / len(q) * 252 / 1e5, 2), DD=round((eq - eq.cummax()).min() * 100, 1), worst=round(q.min() * 100, 1), used=round(k.sum(1).mean(), 2))
    if show: print(f"{nm:46s}", *[f"{a}:{v}" for a, v in o.items()], flush=True)
    return x
if __name__ == "__main__":
    U = {"2cr": ADV >= 2e7, "20cr": ADV >= 2e8, "100cr": ADV >= 1e9, "FO": FO}; s60 = score(60)
    print("columns: Rs lakh/yr pre-tax on 21L (no leverage) and t, per period; rest is 2021-26")
    rep("E17 as reported (no circuit, 5bp)", book(s60, U["20cr"], 5, False, False)); base = book(s60, U["20cr"], 5); rep("+ circuit trap, no T2T", base)
    for sl in (0, 10, 15, 20, 30): rep(f"  slippage {sl} bp/side", base, sl)
    for w in (.1, .25, .5): rep(f"  fills {w:.0%} toward day low/high", book(s60, U["20cr"], 5, worse=w))
    rng = np.random.default_rng(0); rep("  random 5 names (control)", book(s60, U["20cr"], 5, rnd=rng)); rep("  signal lagged 1 more day", book(np.vstack([s60[:1], s60[:-1]]), U["20cr"], 5)); rep("  opposite: lowest overnight", book(-s60, U["20cr"], 5))
    for u in U:
        for n in (5, 10, 20): rep(f"universe {u} n={n}", book(s60, U[u], n))
    for u in ("20cr", "FO"):
        for kd in ("on", "tug", "id"):
            for w in (20, 120, 250): rep(f"{u} {kd}{w} n=10", book(score(w, kd), U[u], 10))
    x = rep("base again", base); print("by year Rs L:", (x["2008":].groupby(x["2008":].index.year).sum() * 21).round(1).to_dict())
    r, sz, d, pk = base; m = d >= "2021"; e = pd.DataFrame({"s": col[pk[m].ravel()], "r": (r * sz)[m].ravel()}); g = e.groupby("s").r.agg(["sum", "count"]).sort_values("sum"); print("2021+ names used", len(g), "top-10 names' share of gross", round(g["sum"].tail(10).sum() / g["sum"].sum(), 2)); print("trap days 2021+", int(np.take_along_axis(trap[1:], pk, 1)[m].sum()), "of", int((sz[m] > 0).sum()))
