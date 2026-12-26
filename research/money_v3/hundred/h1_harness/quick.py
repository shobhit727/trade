"""H04 NIFTY500, H05 momentum reproduction, H20 data audit, H21 v6 sim audit."""
import sys, math
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).parent; ROOT = HERE.parents[3]; sys.path[:0] = [str(HERE), str(ROOT)]
import rec
from research.money_v2.stocks import load
P = load(); c = P["close"].astype("float64"); cal = c.index; val = P["value"].astype("float64")
ix = pd.concat([pd.read_parquet(f, columns=["date", "index", "close", "dy"]) for f in sorted((ROOT / "data/nse_full").glob("idx_*.parquet"))])
ix["k"] = ix["index"].astype(str).str.lower().str.replace("s&p ", "").str.replace("cnx", "nifty").str.replace(" ", ""); ix["date"] = pd.to_datetime(ix.date)
def index(n):
    s = ix[ix.k == n].drop_duplicates("date").set_index("date").sort_index(); return s
def cagr(s): s = s.dropna(); return (s.iloc[-1] / s.iloc[0]) ** (365.25 / (s.index[-1] - s.index[0]).days) - 1
n5 = index("nifty500"); dy = pd.to_numeric(n5.dy, errors="coerce").mean()
print("H04 NIFTY500", n5.index[0].date(), n5.index[-1].date(), f"price CAGR {cagr(n5.close.astype(float))*100:.2f}% mean div yield {dy:.2f}%")
# monthly panel
me = pd.Series(cal, index=cal).groupby(cal.to_period("M")).last().values
cm = c.ffill(limit=10).loc[me]; vm = val.rolling(126, min_periods=80).median().loc[me]
ret = cm.shift(-1) / cm - 1
mom = cm.shift(1) / cm.shift(12) - 1
vol = c.pct_change(fill_method=None).rolling(250, min_periods=150).std().loc[me]
def port(topn, k, score, hold=1, ls=False):
    uni = vm.rank(axis=1, ascending=False) <= topn
    s = score.where(uni & c.loc[me].notna()); out = {}; w = None; to = []
    for i in range(13, len(me) - 1):
        if (i - 13) % hold == 0 or w is None:
            x = s.iloc[i].dropna()
            if len(x) < k: continue
            top = x.nlargest(k).index; bot = x.nsmallest(k).index; new = pd.Series(1 / k, top)
            to.append(1.0 if w is None else new.sub(w, fill_value=0).abs().sum() / 2); w = new; wb = bot
        r = ret.iloc[i]; v = (w * r.reindex(w.index).fillna(0)).sum()
        if ls: v -= r.reindex(wb).fillna(0).mean()
        out[me[i + 1]] = v
    return pd.Series(out), np.mean(to)
def st(x): return x.mean() * 1200, x.mean() / x.std() * len(x) ** .5, ((1 + x).prod() ** (12 / len(x)) - 1) * 100
m30 = index("nifty200momentum30").close.astype(float)
a, to = port(200, 30, mom / vol, hold=6)
idxm = m30.reindex(pd.DatetimeIndex(me)).pct_change(fill_method=None).dropna()
j = pd.concat([a, idxm], axis=1).dropna(); j.columns = ["mine", "idx"]
d = (j.mine - j.idx).abs(); print("H05 corr", round(j.corr().iloc[0,1],2), "spearman", round(j.corr("spearman").iloc[0,1],2), "median abs gap", round(d.median()*100,1), "% worst", [(str(t.date()), round(j.mine[t]*100), round(j.idx[t]*100)) for t in d.nlargest(4).index], "idx rows", len(m30), str(m30.index[0].date()))
g1, to1 = port(200, 30, mom); w, _ = port(500, 50, mom, ls=True); ew, _ = port(200, 200, mom * 0 + 1)
print(f"H05 vs Nifty200 Momentum30 ({j.index[0].date()}..): mine CAGR {st(j['mine'])[2]:.1f}% index(price) {st(j['idx'])[2]:.1f}% corr {j.corr().iloc[0,1]:.2f} turnover/6m {to:.2f}")
print(f"H05 gross 12-1 top30/200 monthly: ann {st(g1)[0]:.1f}% t {st(g1)[1]:.1f} CAGR {st(g1)[2]:.1f} turnover/m {to1:.2f}; top200 EW CAGR {st(ew)[2]:.1f}; WML top/bottom50 of 500: ann {st(w)[0]:.1f}% t {st(w)[1]:.1f}")
for nm, x in (("momentum30 replica", j["mine"]), ("gross 12-1", g1)):
    rows = [dict(id="H05", variant=nm, n_variants=1, t_test=round(st(x)[1], 2), Rs_per_yr_on_21L_pre_tax=round(st(x)[0] / 100 * 21e5), verdict="reproduced", note=f"CAGR {st(x)[2]:.1f}%; index {st(j['idx'])[2]:.1f}% corr {j.corr().iloc[0,1]:.2f}; EW200 CAGR {st(ew)[2]:.1f}%; WML t {st(w)[1]:.1f}")]
    rec.rec(rows)
rec.rec([dict(id="H04", variant="NIFTY500", n_variants=1, verdict="reproduced", note=f"price CAGR {cagr(n5.close.astype(float))*100:.2f}% from {n5.index[0].date()}, dy {dy:.2f}% (excluded in o1 benchmarks)")])
# H20 audit
e = P["events"]; liq = val.rolling(60, min_periods=30).median() > 2e7
e = e[[bool(liq.at[d, s]) if s in liq.columns else False for d, s in zip(e.date, e.symbol)]]
import pickle
SP = pickle.load(open(ROOT / "data/nse_full/yahoo_splits.pkl", "rb"))
def split(d, s):
    y = SP.get(s); return y is not None and len(y) > 0 and bool((abs((y.index.tz_localize(None) if getattr(y.index, "tz", None) else y.index) - d).days <= 5).any())
e = e.assign(sp=[split(d, s) for d, s in zip(e.date, e.symbol)])
odd = e[(e.factor == e.ratio) & ~e.sp]
nyrs = (cal[-1] - cal[0]).days / 365.25; nliq = liq.sum(axis=1).mean()
dn, up = odd[odd.ratio < .8], odd[odd.ratio >= 1.8]
bias_dn = (1 - dn.ratio).sum() / nliq / nyrs * 100; bias_up = (up.ratio - 1).sum() / nliq / nyrs * 100
print(f"H20 liquid events {len(e)}, with yahoo split {e.sp.sum()}, non-simple unsplit: down {len(dn)} (med ratio {dn.ratio.median():.2f}) up {len(up)}; if ALL down were real losses EW overstated {bias_dn:.2f}%/yr; up neutralised {bias_up:.2f}%/yr; mean liquid names {nliq:.0f}")
print("  biggest neutralised drops:", dn.nsmallest(8, "ratio")[["date", "symbol", "ratio"]].assign(date=lambda d: d.date.dt.date).values.tolist())
rec.rec([dict(id="H20", variant="corp_action_neutralisation", n_variants=1, verdict="possible defect (upper bound)", note=f"{len(dn)} liquid overnight drops >22% with no split/simple ratio erased; upper bound bias +{bias_dn:.2f}%/yr EW; {len(up)} up-jumps erased -{bias_up:.2f}%/yr")])
# dead stocks
last = c.apply(pd.Series.last_valid_index); dead = last[last < cal[-1] - pd.Timedelta(days=30)].index
R = []
for s in dead:
    x = c[s].dropna()
    if len(x) < 250 or not liq[s].any(): continue
    R.append((x.iloc[-1] / x.iloc[-250:].max() - 1, x.iloc[-1] / x.iloc[-60] - 1, float(P["raw"][s].dropna().iloc[-1])))
R = np.array(R)
q = f"{len(R)} dead liquid names: last price vs 1y high median {np.median(R[:,0])*100:.0f}%; {np.mean(R[:,0]>-.2)*100:.0f}% within 20% of high (merger-like); {np.mean(R[:,0]<-.6)*100:.0f}% down >60%; last raw price <Rs10: {np.mean(R[:,2]<10)*100:.0f}%; last-60d median {np.median(R[:,1])*100:.0f}%"
print("H10", q); rec.rec([dict(id="H10", variant="dead_stock_profile", n_variants=1, verdict="info", note=q)])
# H21 v6
sys.path.insert(0, str(ROOT / "research/money_v2/v6_strangle"))
import os; os.chdir(ROOT)
import sim
def nifty(traded):
    o = pd.concat(pd.read_parquet(f"data/nse_full/fo_{y}.parquet", filters=[("inst", "==", "OPTIDX"), ("symbol", "==", "NIFTY")], columns=["date", "expiry", "strike", "type", "close", "contracts"]) for y in range(2019, 2027))
    if traded: o = o[o.contracts > 0]
    i = pd.concat(pd.read_parquet(f"data/nse_full/idx_{y}.parquet") for y in range(2019, 2027))
    return o[(o.expiry - o.date).dt.days <= 7], i[i["index"].str.lower() == "nifty 50"].drop_duplicates("date").set_index("date").close.sort_index()
def sensex(traded):
    o = pd.read_parquet("data/nse_full/bse_opt.parquet")
    S = o.groupby("date").under.last().sort_index()
    if traded: o = o[o.contracts > 0]
    return o[(o.expiry - o.date).dt.days <= 7], S
for nm, fn in (("NIFTY", nifty), ("SENSEX", sensex)):
    for mode in ("asis", "traded_only", "cost0", "cost_x3"):
        o0 = sim.option
        if mode == "cost0": sim.option = lambda *a, **k: 0.0
        if mode == "cost_x3": sim.option = lambda *a, **k: 3 * o0(*a, **k)
        tr = sim.legs(*fn(mode == "traded_only")); sim.option = o0
        for kind in ("naked", "winged"):
            s = sim.trade_stats(tr, kind); d = sim.daily(tr, kind); ac = sim.acct(d, 4, str(d.index[0].date()), "2026-12-22")
            print("H21", nm, kind, mode, s, "4x Rs/yr", ac["Rs_yr"], "DD", ac["DD"])
            rec.rec([dict(id="H21", variant=f"v6_{nm}_{kind}_{mode}", n_variants=1, t_test=s["t"], net_bps=s["bps"], Rs_per_yr_on_21L_pre_tax=ac["Rs_yr"], maxDD=ac["DD"], verdict="info", note=f"weeks {s['weeks']} win {s['win']} worst {s['worst']}bps; 4x notional")])

# panel integrity: rebuild EW indices from the panel and compare with NSE's own
for nm, n in (("nifty500equalweight", 500), ("nifty500", 500), ("nifty100equalweight", 100), ("nifty50equalweight", 50)):
    s = index(nm).close.astype(float)
    if len(s) < 100: continue
    im = s.reindex(pd.DatetimeIndex(me)).pct_change(fill_method=None).dropna()
    mine, _ = port(n, n // 2 + 1, mom * 0 + 1) if False else (None, None)
    uni = (vm.rank(axis=1, ascending=False) <= n) & c.loc[me].notna()
    r = ret.where(uni)
    ew = pd.Series(r.mean(axis=1).values[:-1], index=me[1:])
    j = pd.concat([ew, im], axis=1).dropna(); j.columns = ["a", "b"]
    f = lambda x: ((1 + x).prod() ** (12 / len(x)) - 1) * 100
    note = f"panel EW top{n}-by-turnover CAGR {f(j.a):.1f}% vs {nm} {f(j.b):.1f}% corr {j.corr().iloc[0,1]:.2f} months {len(j)} from {j.index[0].date()}"
    print("H05b", note); rec.rec([dict(id="H05", variant="panel_vs_" + nm, n_variants=1, verdict="check", note=note)])
