"""Can a real order capture the high opening price? Limit sells placed after 09:16 on the results-day shorts, 1-minute data 2022-26. A limit fills only if a later minute trades at least 2 bps THROUGH it."""
import contextlib, io, sys, numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
sys.path[:0] = [".", "research/money_v3/v11_results_short"]
from pathlib import Path
from research.money_v2.costs import fo_tax
x = pd.read_pickle("data/events/e06_x.pkl"); mis = set(pd.read_csv("data/events/mis.csv").s.astype(str)); x = x[x.s.isin(mis) & ~x.fo.astype(bool)].sort_values(["d", "react"]).groupby("d").head(5)
SM = pd.read_pickle("data/events/symmap.pkl"); cm = pd.concat([pd.read_parquet(f, columns=["date", "symbol", "isin"]) for f in sorted(Path("data/nse_full").glob("cm_202[2-6]*.parquet"))]).dropna(); cm["symbol"] = [SM.get(a, a) for a in cm.symbol.str.strip()]
isin = cm.drop_duplicates(["date", "symbol"]).set_index(["date", "symbol"])["isin"]; G = []
for d, s, adv, pc in zip(x.d, x.s, x.adv, x.pc):
    f = Path(f"data/events/min1/{isin.get((d, s))}_{d.to_period('M')}.pkl")
    if not f.exists(): continue
    y = pd.read_pickle(f); g = y[y.ts.dt.normalize() == d]
    if len(g) < 60: continue
    t = (g.ts.dt.hour * 60 + g.ts.dt.minute).to_numpy(); o, h, l, c, v = (g[k].to_numpy(float) for k in "ohlcv"); tp = (h + l + c) / 3; m = (t >= 910) & (t < 920); e5 = (t >= 556) & (t < 561)
    if v[m].sum() and v[e5].sum():
      w_ = t >= 905; lk = 1.02 if h[w_].max() == l[w_].min() and h[w_].max() >= h.max() * .9999 and h.max() / pc - 1 > .045 else 1.
      G.append((d, min(4.2e5, .01 * adv, .05 * (tp * v)[(t >= 555) & (t < 560)].sum()), t, o, h, v * tp, lk * (tp * v)[m].sum() / v[m].sum(), (tp * v)[e5].sum() / v[e5].sum()))
print("trades", len(G)); cal = pd.read_pickle("data/nse_full/panel.pkl")["close"].index; cal = cal[cal >= "2022"]
def run(ref, off, until, fallback, slip=5):
    P = []; fl = 0; g0 = []
    for d, z, t, o, h, val, ex, vw in G:
        lim = (o[0] if ref == "open" else vw) * (1 + off / 1e4); st = 556 if ref == "open" else 561; w = (t >= st) & (t < until); hit = np.nonzero(w & (h > lim * 1.0002))[0]
        if len(hit) and val[hit[0]:].sum() > 5 * z: px = max(lim, o[hit[0]]); sl = slip * (2 if o[hit[0]] > lim else 1); fl += 1            # already above the limit = a market order, pays slippage; resting order does not
        elif fallback:
            k = (t >= until) & (t < until + 5)
            if not val[k].sum(): continue
            px = np.average(o[k], weights=val[k] + 1e-9); sl = 2 * slip
        else: continue
        r = 1 - ex / px; g0.append(r); P.append((d, z * (r - .00035 - sl / 1e4) - 47))
    p = pd.DataFrame(P, columns=["d", "p"]).groupby("d").p.sum().reindex(cal).fillna(0); f = [f"{q.sum()/len(q)*248/1e5:5.2f} t{q.mean()/q.std()*len(q)**.5:4.1f}" for q in (p, p["2022":"2024"], p["2025"], p["2026"])]
    Y = p.groupby(p.index.year).sum(); return f"filled {fl/len(G):4.0%} gross {np.mean(g0)*1e4:5.0f} bps | " + " | ".join(f) + f" | after tax {(p.sum()-sum(fo_tax(Y)))/len(p)*248/1e5:5.2f} | DD {(p.cumsum()-p.cumsum().cummax()).min()/21e5*100:4.0f}%"
print("pre-tax L/yr, t:                                              2022-26 | 2022-24 | 2025 | 2026")
b = [(d, z * (1 - ex / vw - .00135) - 47) for d, z, t, o, h, val, ex, vw in G]; p = pd.DataFrame(b, columns=["d", "p"]).groupby("d").p.sum().reindex(cal).fillna(0); print("reference: average price 09:16-09:20, 5 bps a side", " | ".join(f"{q.sum()/len(q)*248/1e5:5.2f} t{q.mean()/q.std()*len(q)**.5:4.1f}" for q in (p, p["2022":"2024"], p["2025"], p["2026"])))
for ref in ("open", "vwap"):
    for off in ((-60, -30, 0, 30) if ref == "open" else (0,)):
        for until, fb in ((600, False), (600, True), (720, False)): print(f"limit at {ref}{off:+4d} bps until {until//60}:{until%60:02d}{' then market' if fb else ', else skip  '}", run(ref, off, until, fb))
print("\nstress on limit at open -30 bps until 10:00, else skip")
for sl in (10, 15, 20): print(f"  slippage {sl} bps a side", run("open", -30, 600, False, sl))
G = [g for g in G if g[1] >= 1e5]; print("  only trades over Rs 1L", run("open", -30, 600, False))
