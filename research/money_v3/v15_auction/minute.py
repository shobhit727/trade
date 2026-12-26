"""Two-sided auction trade on 1-minute prices: every day of every F&O stock-month we hold (months were fetched for event trades, so the sample is not random). Entry at the print, during 09:15, or later; exits through the day.
Signal needs only the auction price and yesterday's data: |stock gap - median F&O gap| > 0.5 sigma. Sell high openers, buy low openers."""
import sys, glob, os, numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore"); from multiprocessing import Pool
P = pd.read_pickle("data/nse_full/panel.pkl"); o, c = (P[k].to_numpy(np.float32) for k in ("open", "close")); cal = P["close"].index; nm = P["close"].columns; fo = np.load("data/events/fomem.npy").astype(bool)
pc = np.vstack([np.full((1, c.shape[1]), np.nan), c[:-1]]); gap = np.where(fo & (np.abs(o / pc - 1) < .15), o / pc - 1, np.nan); rel = gap - np.nanmedian(gap, axis=1, keepdims=True); oc = np.where(fo, c / o - 1, np.nan); sig = pd.DataFrame(oc).rolling(60, min_periods=30).std().shift(1).to_numpy(); mkt = np.nanmedian(oc, axis=1)
SM = pd.read_pickle("data/events/symmap.pkl"); a = pd.concat([pd.read_parquet(f, columns=["symbol", "isin"]).drop_duplicates() for f in sorted(glob.glob("data/nse_full/cm_202[2-6]*.parquet"))]).dropna(); col = {k: i for i, k in enumerate(nm)}; I = {i: col.get(s.strip(), col.get(SM.get(s.strip(), ""), -1)) for s, i in zip(a.symbol, a["isin"])}
def one(f):
    b = os.path.basename(f)[:-4]; j = I.get(b[:12], -1)
    if j < 0: return []
    k0 = cal.searchsorted(pd.Period(b[13:]).start_time); k1 = cal.searchsorted((pd.Period(b[13:]) + 1).start_time)
    if not fo[k0:k1, j].any(): return []
    y = pd.read_pickle(f); R = []
    if not len(y): return []
    for d, g in y.groupby(y.ts.dt.normalize()):
        t = cal.get_indexer([d])[0]
        if t < 0 or not np.isfinite(rel[t, j]) or not np.isfinite(sig[t, j]) or abs(rel[t, j]) < .5 * sig[t, j]: continue
        m = (g.ts.dt.hour * 60 + g.ts.dt.minute).to_numpy(); O, H, L, Cc, V = (g[k].to_numpy(float) for k in "ohlcv")
        if m[0] != 555 or len(m) < 200: continue
        tp = (H + L + Cc) / 3; w = lambda u, v, q=tp: np.average(q[(m >= u) & (m < v)], weights=V[(m >= u) & (m < v)] + 1e-9) if ((m >= u) & (m < v)).any() else np.nan; s = -np.sign(rel[t, j])
        R.append((d, nm[j], s, abs(rel[t, j]) / sig[t, j], O[0] / float(o[t, j] / c[t, j]) / Cc[-1] - 1, O[0], w(555, 556), L[0] if s < 0 else H[0], w(556, 557), w(556, 561), w(560, 570), w(570, 575), w(600, 610), w(910, 920), V[0] * tp[0], mkt[t]))
    return R
if __name__ == "__main__":
    with Pool(4) as p: R = [r for q in p.imap_unordered(one, sorted(glob.glob("data/events/min1/*.pkl")), 50) for r in q]
    M = pd.DataFrame(R, columns="d s side z err auction m0915 worst0915 m0916 m0916_20 m0920_30 x0930 x1000 x1510 val0 mkt".split()); M.to_pickle("data/events/auction_min.pkl"); print("stock-days", len(M), "days", M.d.nunique(), "stocks", M.s.nunique(), "| short share", round((M.side < 0).mean(), 2), "| first-minute value Rs L 10/50 pct", (M.val0.quantile([.1, .5]) / 1e5).round(0).tolist())
    def tc(v): u = v - v.mean(); return v.mean() * len(v) / np.sqrt((u.groupby(M.d.reindex(v.index)).sum() ** 2).sum())
    print("gross bps (day-clustered t), side-signed"); T = {}
    for e in ("auction", "m0915", "worst0915", "m0916", "m0916_20", "m0920_30"): T[e] = {x: (lambda v: f"{v.mean()*1e4:5.1f} ({tc(v):4.1f})")((M.side * (M[x] / M[e] - 1)).dropna()) for x in ("x0930", "x1000", "x1510")}
    print(pd.DataFrame(T).T.to_string()); v = lambda q, e: (q.side * (q.x1510 / q[e] - 1)).mean() * 1e4
    print("to 15:10 by year   ", {y: (round(v(q, "auction")), round(v(q, "m0915")), len(q)) for y, q in M.groupby(M.d.dt.year)}); print("sell side / buy side", {s: (round(v(q, "auction")), round(v(q, "m0915"))) for s, q in M.groupby("side")}); print("by size of miss     ", {str(b): (round(v(q, "auction")), round(v(q, "m0915")), len(q)) for b, q in M.groupby(pd.cut(M.z, [.5, .75, 1, 1.5, 3, 99]))})
