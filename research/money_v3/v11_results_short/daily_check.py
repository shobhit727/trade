"""Independent check of h3 E06: results reaction below -2% on >2x volume, short next open, cover that close. Own code from raw parsed meeting dates and the panel."""
import glob, sys, numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
sys.path.insert(0, "."); from research.money_v2.costs import fo_tax
P = pd.read_pickle("data/nse_full/panel.pkl"); O, C_, H, L, V = (P[k] for k in ("open", "close", "high", "low", "value")); cal = O.index; C = 21e5
M = pd.read_pickle("data/events/sym.pkl") if False else pd.read_pickle("data/events/symmap.pkl"); BM = pd.read_pickle("data/events/pr.pkl")[0]
b = BM[BM.purpose.str.contains("result", case=False)].copy(); b["md"] = pd.to_datetime(b.mdate, format="%d-%b-%Y", errors="coerce"); b["s"] = [x if x in O.columns else M.get(x) for x in b.symbol.str.strip()]
b = b[b.s.isin(O.columns)].dropna(subset=["md"]); b["r"] = cal.searchsorted(b.md); b = b[(b.r > b.i) & (b.r < len(cal) - 3) & (b.r > 60)].drop_duplicates(["s", "r"])
o, c, h, l, v = (x.to_numpy(float) for x in (O, C_, H, L, V)); adv = V.rolling(60, min_periods=20).median().to_numpy(); j = O.columns.get_indexer(b.s); r = b.r.to_numpy()
fo = np.load("data/events/fomem.npy"); fo = fo if fo.shape == o.shape else None
ser = pd.concat([pd.read_parquet(f, columns=["date", "symbol", "series"]) for f in sorted(glob.glob("data/nse_full/cm_20[12]*.parquet"))]); ser = ser[ser.series.str.strip() == "BE"]; be = set(zip(ser.date, ser.symbol.str.strip()))
# reaction uses closes r-1 -> r+1; entry open r+2, exit close r+2
react = c[r+1, j] / c[r-1, j] - 1; vs = np.maximum(v[r, j], v[r+1, j]) / adv[r-1, j]; e = r + 2
D = pd.DataFrame(dict(d=cal[e], s=b.s.to_numpy(), react=react, vs=vs, adv=adv[r, j], op=o[e, j], cl=c[e, j], hi=h[e, j], pc=c[r+1, j], lo=l[e, j], fo=fo[e, j] if fo is not None else False)).dropna()
D["g"] = 1 - D.cl / D.op; D["lock"] = (D.cl >= D.hi * .9999) & (D.cl / D.pc - 1 > .045); D["be"] = [(a, s) in be for a, s in zip(D.d, D.s)]
nx = o[np.minimum(e + 1, len(o) - 1), j]; D["nx"] = pd.Series(nx, index=b.index if False else range(len(nx))).reindex(D.index).to_numpy()
D["real"] = np.where(D.lock, 1 - D.nx * 1.02 / D.op, D.g); X = D[(D.react < -.02) & (D.vs > 2) & (D.adv > 2e7) & (D.d >= "2010")]
mk = (1 - C_ / O).where(pd.DataFrame(adv, cal, O.columns) > 2e7).median(axis=1); X = X.assign(ctl=mk.reindex(X.d).to_numpy())
def tc(v, d): u = v - v.mean(); return v.mean() * len(v) / np.sqrt((u.groupby(np.asarray(d)).sum() ** 2).sum())
g = X.groupby(X.d.dt.year); print(pd.DataFrame(dict(n=g.size(), gross=g.g.mean() * 1e4, vs_mkt=(X.g - X.ctl).groupby(X.d.dt.year).mean() * 1e4, median=g.g.median() * 1e4)).round(0).T.to_string())
def book(x, col, slip, K=5, own=.01):
    x = x.assign(z=np.minimum(C / K, own * x.adv)).sort_values(["d", "react"]).groupby("d").head(K); p = (x.z * (x[col] - .0006 - 2 * slip / 1e4) - 47).groupby(x.d).sum().reindex(cal[cal >= "2010"]).fillna(0); return p
def show(n, p):
    f = []
    for a, z in (("2010", "2016"), ("2017", "2021"), ("2022", "2024"), ("2025", "2026")):
        q = p[a:z]; Y = q.groupby(q.index.year).sum(); y = len(q) / 248; f.append(f"{q.sum()/y/1e5:6.2f} ({(q.sum()-sum(fo_tax(Y)))/y/1e5:5.2f}) t{q.mean()/q.std()*len(q)**.5:5.1f}")
    eq = p["2017":].cumsum(); print(f"{n:52s}", " | ".join(f), f"| DD {(eq-eq.cummax()).min()/C*100:.0f}%")
print("\npre-tax L/yr (after tax), t:   2010-16 | 2017-21 | 2022-24 | 2025-26"); N = X[~X.be]; F = X[X.fo.astype(bool)]
show("as reported, 5 bps/side", book(X, "g", 5)); show("circuit locks + no trade-to-trade, 5 bps", book(N, "real", 5)); show("  same, 10 bps", book(N, "real", 10)); show("  same, 20 bps", book(N, "real", 20))
show("F&O stocks only, 5 bps", book(F, "real", 5)); show("F&O stocks only, 10 bps", book(F, "real", 10)); show("liquid Rs20cr+, 5 bps", book(N[N.adv > 2e8], "real", 5)); show("opposite: long after the same fall", book(N.assign(real=-N.real), "real", 5))
x = D[(D.react > .02) & (D.vs > 2) & (D.adv > 2e7) & (D.d >= "2010") & ~D.be]; show("short after a RISE instead", book(x, "real", 5))
print("locked share", round(X.lock.mean(), 3), "trade-to-trade share", round(X.be.mean(), 3), "F&O share", round(X.fo.mean(), 2), "t F&O event 2022+", round(tc(F[F.d >= "2022"].g, F[F.d >= "2022"].d), 2))
