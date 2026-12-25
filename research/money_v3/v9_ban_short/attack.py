"""Independent rebuild of h3 E04: short a stock intraday on its first F&O-ban day. Own parser, own fills, own costs. Reads raw ban files + 1-minute bars."""
import re, sys, glob, warnings
from pathlib import Path
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
R = Path(__file__).resolve().parents[3]; sys.path.insert(0, str(R)); EV = R / "data/events"
from research.money_v2.costs import fo_tax
C = 2_100_000
# 1. raw ban lists: does the date inside the file equal the file name (list is published the evening before)?
ban = {}; bad = 0; nohead = 0
for f in sorted((EV / "ban").glob("*.csv")):
    t = f.read_text(errors="ignore"); d = pd.Timestamp(f.stem); m = re.search(r"(\d{1,2}-[A-Za-z]{3}-\d{4})", t[:200])
    if not m: nohead += 1
    elif pd.Timestamp(m.group(1)) != d: bad += 1; continue
    ban[d] = {p[1].strip() for p in (l.split(",") for l in t.split("\n")[1:]) if len(p) > 1 and p[1].strip()}
print(f"ban files {len(ban)+bad}, header date differs {bad} (dropped), no header date {nohead}; first {min(ban).date()} last {max(ban).date()}")
P = pd.read_pickle(R / "data/nse_full/panel.pkl"); cal = P["close"].index; days = list(cal)
ev = []; gapd = 0
for i in range(1, len(days)):
    a, b = ban.get(days[i-1]), ban.get(days[i])
    if b is None: continue
    if a is None: gapd += 1; continue                       # previous list missing: "new" unknown, skip
    ev += [(days[i], s) for s in b - a]
print("events", len(ev), "days skipped because previous list missing", gapd)
# 2. all years on daily bars, today's symbols
O, CL, H, V = (P[k] for k in ("open", "close", "high", "value")); adv = V.rolling(60, min_periods=20).median().shift(1); ok = [(d, s) for d, s in ev if s in CL.columns]
D = pd.DataFrame([(d, s, 1 - CL.at[d, s] / O.at[d, s], H.at[d, s] / O.at[d, s] - 1, adv.at[d, s]) for d, s in ok], columns="d s r run adv".split()).dropna(subset=["r"])
mk = (1 - CL / O).where(adv > 2e8); D["ex"] = D.r - mk.median(axis=1).reindex(D.d).to_numpy()
def tc(v, d): u = v - v.mean(); return v.mean() * len(v) / np.sqrt((u.groupby(np.asarray(d)).sum() ** 2).sum())
print("DAILY bars, short open->close gross bps by year"); g = D.groupby(D.d.dt.year); print(pd.DataFrame({"n": g.size(), "bps": g.r.mean() * 1e4, "vs_market": g.ex.mean() * 1e4, "win%": g.r.apply(lambda x: (x > 0).mean() * 100)}).round(0).astype(int).T.to_string())
for a, b in ((2008, 2015), (2016, 2021), (2022, 2024), (2025, 2026)):
    x = D[D.d.dt.year.between(a, b)]; print(a, b, "n", len(x), "bps", round(x.r.mean() * 1e4, 1), "t(day clustered)", round(tc(x.r, x.d), 2)) if len(x) else None
# 3. 1-minute bars with pessimistic fills
S = {}; 
isin = pd.concat([pd.read_parquet(f, columns=["date", "symbol", "isin"]) for f in sorted((R / "data/nse_full").glob("cm_202[2-6]*.parquet"))]).dropna()
isin["symbol"] = isin.symbol.str.strip(); isin = isin.drop_duplicates(["date", "symbol"]).set_index(["date", "symbol"])["isin"]
rows = []; miss = 0
for d, s in ev:
    if d.year < 2022: continue
    c = isin.get((d, s)); f = EV / "min1" / f"{c}_{d.to_period('M')}.pkl"
    if c is None or not f.exists(): miss += 1; continue
    if f not in S: S[f] = pd.read_pickle(f)
    g = S[f]; g = g[g.ts.dt.normalize() == d]
    if len(g) < 100: miss += 1; continue
    t = (g.ts.dt.hour * 60 + g.ts.dt.minute).to_numpy(); o, h, l, v = (g[k].to_numpy(float) for k in "ohlv")
    i = lambda hm: min(np.searchsorted(t, hm), len(t) - 1)
    e, x = i(556), i(915); r = dict(d=d, s=s, mid=1 - o[x] / o[e], bad=1 - h[x] / l[e], late=1 - o[x] / o[i(570)], avg=1 - np.mean((o[x:x+5] + h[x:x+5]) / 2) / np.mean((o[e:e+5] + l[e:e+5]) / 2), val=(v[e:e+5] * o[e:e+5]).sum(), up=h[e:x+1].max() / o[e] - 1, prev=o[0])
    for sl in (.03, .05):
        k = np.nonzero(h[e:x] >= o[e] * (1 + sl))[0]; r[f"stop{int(sl*100)}"] = r["mid"] if not len(k) else -max(sl, o[e + k[0]] / o[e] - 1) - .002
    rows.append(r)
M = pd.DataFrame(rows); M.to_pickle(EV / "v9_min.pkl"); print(f"\n1-MINUTE 2022+: events {len(M)}, missing {miss}, days {M.d.nunique()}, names {M.s.nunique()}")
yrs = len(cal[cal >= "2022-01-01"]) / 248; idx = cal[cal >= "2022-01-01"]
def book(col, slip=0, per=.5, lev=1., x=None, cap=.05):
    x = M if x is None else x; n = x.groupby("d").d.transform("size"); z = np.minimum(C * lev * np.minimum(per, 1 / n), cap * x.val)
    q = z * (x[col] - .0006 - 2 * slip / 1e4) - 47.2 * (z > 0); p = q.groupby(x.d).sum().reindex(idx).fillna(0); y = p.groupby(p.index.year).sum(); eq = p.cumsum()
    return dict(pre=p.sum() / yrs / 1e5, net=(y.sum() - sum(fo_tax(y))) / yrs / 1e5, t=p.mean() / p.std() * len(p) ** .5, dd=(eq - eq.cummax()).min() / 1e5, worst=p.min() / 1e5, size=z.mean() / 1e5), p, y
show = lambda n, o: print(f"{n:46s}", " ".join(f"{k} {v:6.2f}" for k, v in o.items()))
for c, sl in (("mid", 0), ("mid", 5), ("mid", 10), ("mid", 20), ("avg", 0), ("avg", 5), ("bad", 0), ("late", 5), ("stop3", 5), ("stop5", 5)): show(f"{c} fill, slip {sl} bps/side", book(c, sl)[0])
o, p, y = book("mid", 5); print("years Rs L", (y / 1e5).round(1).to_dict())
for lev, per in ((1, .25), (2, .5), (3, .5), (3, 1.)): show(f"leverage {lev}, max {per} per name", book("mid", 5, per, lev)[0])
print("gross bps mid", round(M.mid.mean() * 1e4, 1), "median", round(M.mid.median() * 1e4, 1), "win", round((M.mid > 0).mean(), 2), "worst", round(M.mid.min() * 100, 1), "worst run-up inside day %", round(M.up.max() * 100, 1), "clustered t", round(tc(M.mid, M.d), 2))
k = M.groupby("s").mid.sum().nlargest(10).index; show("without 10 best names", book("mid", 5, x=M[~M.s.isin(k)])[0]); k = p.nlargest(10).index; show("without 10 best days", book("mid", 5, x=M[~M.d.isin(k)])[0])
rng = np.random.default_rng(0); b = [rng.choice(p.to_numpy(), len(p)).sum() / yrs / 1e5 for _ in range(5000)]; print("bootstrap pre-tax L/yr 5%/50%/95%", np.percentile(b, [5, 50, 95]).round(2))
print("first-5-minute traded value Rs L, 10/50 pct", (M.val.quantile([.1, .5]) / 1e5).round(0).tolist())
