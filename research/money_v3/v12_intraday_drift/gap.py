"""Faded gap-up short on 1-minute prices, 2022-26. Rule fixed beforehand on 2010-21 daily bars: gap up >3%, close below open and in the bottom fifth of the day's range; short next morning, cover 15:10-15:20.
Same size caps, costs and locked-cover rule as v11_results_short/entry.py. Primary test: average price 09:16-09:20, 5 bps a side; the rest are variants."""
import sys, numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
sys.path.insert(0, "."); from pathlib import Path
from research.money_v2.costs import fo_tax
q = pd.read_pickle("data/events/gap_x.pkl"); cal = pd.read_pickle("data/nse_full/panel.pkl")["close"].index; cal = cal[cal >= "2022"]; G = []
for d, s, adv, fo, pc, f in zip(q.d, q.s, q.adv, q.fo, q.pc, q.f):
    if not Path(f).exists(): continue
    y = pd.read_pickle(f); g = y[y.ts.dt.normalize() == d] if len(y) else y
    if len(g) < 60: continue
    t = (g.ts.dt.hour * 60 + g.ts.dt.minute).to_numpy(); o, h, l, c, v = (g[k].to_numpy(float) for k in "ohlcv"); tp = (h + l + c) / 3; m = (t >= 910) & (t < 920); e = (t >= 556) & (t < 561); w = t >= 905
    if not (v[m].sum() and v[e].sum()): continue
    k = 1.02 if h[w].max() == l[w].min() and h[w].max() >= h.max() * .9999 and h.max() / o[0] - 1 > .03 else 1.
    z = min(4.2e5, .01 * adv, .05 * (tp * v)[(t >= 555) & (t < 560)].sum()); G.append((d, z, bool(fo), o[0], np.average(tp[e], weights=v[e]), k * np.average(tp[m], weights=v[m]), h, t, o, v * tp))
print(f"picks {len(q)} with minute data {len(G)} ({len(G)/len(q):.0%})")
def run(name, slip, entry="vwap", keep=lambda g: True):
    P = []; gr = []
    for g in G:
        d, z, fo, op, vw, ex, h, t, o, val = g; sl = 2 * slip
        if not keep(g): continue
        if entry == "vwap": px = vw
        elif entry == "open": px = op
        else:
            lim = op * .997; hit = np.nonzero((t >= 556) & (t < 600) & (h > lim * 1.0002))[0]
            if not len(hit) or val[hit[0]:].sum() < 5 * z: continue
            px = max(lim, o[hit[0]]); sl = slip * (2 if o[hit[0]] > lim else 1)
        r = 1 - ex / px; gr.append(r); P.append((d, z * (r - .00035 - sl / 1e4) - 47))
    p = pd.DataFrame(P, columns=["d", "p"]).groupby("d").p.sum().reindex(cal).fillna(0); Y = p.groupby(p.index.year).sum()
    f = [f"{a.sum()/len(a)*248/1e5:6.2f} t{a.mean()/a.std()*len(a)**.5:5.1f}" for a in (p, p["2022":"2024"], p["2025"], p["2026"])]
    print(f"{name:44s} n{len(P):5d} gross {np.mean(gr)*1e4:5.0f} bps | " + " | ".join(f) + f" | after tax {(p.sum()-sum(fo_tax(Y)))/len(p)*248/1e5:5.2f} | DD {(p.cumsum()-p.cumsum().cummax()).min()/21e5*100:4.0f}% worst {p.min()/21e5*100:5.1f}%"); return p
print("pre-tax L/yr, t: 2022-26 | 2022-24 | 2025 | 2026")
b = run("PRIMARY average price 09:16-09:20, 5 bps", 5); run("  no slippage", 0); run("  10 bps", 10); run("  not F&O, 5 bps", 5, keep=lambda g: not g[2]); run("  F&O only, 5 bps", 5, keep=lambda g: g[2]); run("  limit at open -30 bps until 10:00, 5 bps", 5, "limit"); run("  opening print, 10 bps", 10, "open")
b.to_csv("research/money_v3/v12_intraday_drift/gap_daily.csv"); r = pd.read_csv("research/money_v3/v11_results_short/daily.csv", index_col=0, parse_dates=True).iloc[:, 0].reindex(b.index).fillna(0); print("correlation with results-day short", round(b.corr(r), 2), "| without 10 best days", round((b.sum() - b.nlargest(10).sum()) / len(b) * 248 / 1e5, 2))
