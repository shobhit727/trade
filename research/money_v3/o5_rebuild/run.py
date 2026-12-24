"""Independent rebuild: monthly stock-option short strangle, E-5 close to E-1 close. PYTHONPATH=. python3 research/money_v3/o5_rebuild/run.py"""
import time
import numpy as np, pandas as pd
T0 = time.time()
from pathlib import Path
from research.money_v2 import costs
D = Path("data/nse_full"); CAP = 48e5; Y = range(2016, 2027); KEY = ["symbol", "em"]

def read(kind, y):
    d = pd.read_parquet(D / f"{kind}_{y}.parquet", columns=["date", "inst", "symbol", "expiry", "strike", "type", "open", "high", "low", "close", "settle", "contracts", "lot"])
    if kind == "fo": d = d[d.inst == "FUTSTK"]
    d["symbol"] = d.symbol.astype(str).str.strip(); d["type"] = d.type.astype(str); d["date"] = d.date.astype("datetime64[ns]")
    d["em"] = d.expiry.dt.year * 12 + d.expiry.dt.month - 1
    return d

fo = pd.concat([read("fo", y) for y in Y], ignore_index=True)
cal = np.array(sorted(fo.date.unique())); last = fo.groupby("em").date.max()
ems = [m for m in last.index if 2016 * 12 <= m <= 2026 * 12 + 10]
idx = {d: i for i, d in enumerate(cal)}
E = {m: idx[last[m].to_datetime64()] for m in ems}
win = pd.DataFrame([(m, cal[E[m] - k], k) for m in ems for k in range(1, 7)], columns=["em", "date", "off"])
opts, grid, act, lots = [], [], [], []
for y in Y:
    o = read("so", y); o = o[o.contracts > 0]
    grid.append(o.groupby(KEY + ["strike"]).date.min().reset_index())
    o["ntl"] = o.contracts * o.lot * o.strike
    act.append(o.groupby(["date", "symbol"]).ntl.sum().reset_index().assign(all=1))
    lots.append(o.groupby(KEY + ["date"]).lot.median().round().reset_index())
    opts.append(o.merge(win, on=["em", "date"])[["date", "em", "off", "symbol", "strike", "type", "high", "low", "close", "settle", "contracts", "lot", "ntl"]])
o = pd.concat(opts, ignore_index=True); act = pd.concat(act).drop(columns="all")
grid = pd.concat(grid).groupby(KEY + ["strike"]).date.min().reset_index(); lots = pd.concat(lots)
act["rank_all"] = act.groupby("date").ntl.rank(ascending=False, method="first")
front = o.groupby(["date", "symbol"]).ntl.sum().reset_index()
print("data end", cal[-1], "months", len(ems), "first/last expiry", last[ems[0]].date(), last[ems[-1]].date())

# corporate actions, with the same ISIN renaming as stocks.load so F&O tickers match
from research.money_v2.stocks import load
ev = load()["events"]
cm = pd.concat([pd.read_parquet(f, columns=["symbol", "isin", "date"]) for f in sorted(D.glob("cm_*.parquet"))]).dropna().sort_values("date")
cm["symbol"] = cm.symbol.astype(str).str.strip()
new = cm.drop_duplicates("isin", keep="last").set_index("isin").symbol
ren = cm.drop_duplicates("symbol", keep="last").set_index("symbol")["isin"].map(new).to_dict()
evd = {}
for r in ev.itertuples(): evd.setdefault(r.symbol, []).append((r.date, r.factor))

fc = fo[fo.em.isin(ems)].drop_duplicates(["date", "symbol", "em"], keep="last").set_index(["date", "symbol", "em"]).close
ob = o.set_index(["em", "off"]).sort_index()
gridg = {k: g for k, g in grid.groupby(KEY)}

Om = dict(tuple(o.groupby("em"))); A = dict(tuple(act[act.date.isin(cal)].groupby("date"))); fcd = fc.to_dict(); L = dict(tuple(lots[lots.em.isin(ems)].groupby("em")))

def candidates(off):
    rows = []
    for m in ems:
        ent, ex = pd.Timestamp(cal[E[m] - off]), pd.Timestamp(cal[E[m] - 1])
        days = [pd.Timestamp(cal[E[m] - k]) for k in range(off, 0, -1)]
        X = Om[m]; X = X[X.off <= off]; lm = L[m]; lm = lm[(lm.date > ent) & (lm.date <= ex)].groupby("symbol").lot.agg(["min", "max"])
        px = {s: g.set_index(["type", "strike", "date"])[["close", "settle"]] for s, g in X.groupby("symbol") if len(g)}
        e = X[X.off == off]
        tot = e.groupby("symbol").ntl.sum().sort_values(ascending=False)
        allr = A[ent].set_index("symbol")["rank_all"]; exr = A[ex].set_index("symbol")["rank_all"]
        prevr = A[pd.Timestamp(cal[E[m] - off - 1])].set_index("symbol")["rank_all"]; e_k = {a: set(b.strike) for a, b in e.groupby("symbol")}
        for s, g in e.groupby("symbol"):
            F = fcd.get((ent, s, m))
            if F is None or not F > 0: continue
            qc = dict(zip(zip(g.type, g.strike), zip(g.close, g.settle, g.contracts, g.low)))
            hi = X[(X.symbol == s) & (X.date == ex)]; hi = dict(zip(zip(hi.type, hi.strike), hi.high))
            gr = gridg[(s, m)]; ks = np.sort(gr[gr.date <= ent].strike.unique())   # listed = traded at least once up to entry
            atm = ks[np.argmin(abs(ks - F))]
            if ("CE", atm) not in qc or ("PE", atm) not in qc: continue
            S = qc[("CE", atm)][0] + qc[("PE", atm)][0]
            up, dn = ks[ks >= F + 1.5 * S], ks[ks <= F - 1.5 * S]
            if not len(up) or not len(dn): continue
            legs = [("CE", up[0]), ("PE", dn[-1])]
            if any(l not in qc or qc[l][2] < 100 for l in legs): continue
            lot = float(round(g.lot.median()))
            p = dict(zip(px[s].index, zip(px[s].close, px[s].settle))); Fp = [fcd.get((d, s, m), np.nan) for d in days]
            V = np.zeros((2, len(days))); Vs = np.zeros((2, len(days))); traded = np.ones(2, bool); intr = [0, 0]
            for i, (t, k) in enumerate(legs):
                lc = qc[(t, k)][0]
                for j, d in enumerate(days):
                    iv = max((Fp[j] - k) if t == "CE" else (k - Fp[j]), 0) if Fp[j] == Fp[j] else 0
                    if (t, k, d) in p: lc, st = p[(t, k, d)]; V[i, j], Vs[i, j] = lc, st
                    else: V[i, j] = Vs[i, j] = max(iv, lc)
                    if j == len(days) - 1: traded[i] = (t, k, d) in p; intr[i] = iv
            a = evd.get(ren.get(s, s), []) + (evd.get(s, []) if ren.get(s, s) != s else [])
            hit = [f for d, f in a if ent < d <= ex]
            l2 = lm.loc[s] if s in lm.index else None
            rows.append(dict(em=m, ent=ent, ex=ex, symbol=s, F=F, lot=lot, ntl=tot[s], ntl_all=-allr.get(s, 1e9), ntl_prev=-prevr.get(s, 1e9), minc=min(qc[l][2] for l in legs), elow=sum(qc[l][3] for l in legs), xhigh=sum(max(hi.get(l, 0), V[i, -1]) for i, l in enumerate(legs)), entry_day_only=all(k in e_k[s] for k in (up[0], dn[-1])), top30=tot.index.get_loc(s) < 30,
                             top30x=exr.get(s, 999) <= 30, kc=up[0], kp=dn[-1], S=S, c0=qc[legs[0]][0], p0=qc[legs[1]][0], s0c=qc[legs[0]][1], s0p=qc[legs[1]][1],
                             V=V, Vs=Vs, tc=traded[0], tp=traded[1], ic=intr[0], ip=intr[1], ev=bool(hit), lotchg=bool(l2 is not None and max(abs(l2["min"] / lot - 1), abs(l2["max"] / lot - 1)) > .03), Fx=Fp[-1]))
    return pd.DataFrame(rows)

def leg_cost(prem, qty, side, top):
    return costs.option(prem, qty, side, slip_mult=0) + max(0.10, (0.02 if top else 0.04) * prem) * qty

def price(t, worse=0.0, settle=False, exitmode="stale"):
    """adds net/gross bps and the daily path (fraction of notional)."""
    path, net, cost = [], [], []
    for r in t.itertuples():
        V = (r.Vs if settle else r.V).copy(); e = np.array([r.s0c, r.s0p] if settle else [r.c0, r.p0])
        if exitmode == "intrinsic":
            for i, (tr, iv) in enumerate(((r.tc, r.ic), (r.tp, r.ip))):
                if not tr: V[i, -1] = iv
        fill = e * (1 - worse)
        cin = sum(leg_cost(x, r.lot, "S", r.top30) for x in fill); cout = sum(leg_cost(x, r.lot, "B", r.top30x) for x in V[:, -1])
        n = r.F * r.lot
        p = (fill.sum() - V.sum(0)) / r.F - cin / n; p[-1] -= cout / n
        path.append(p); net.append(p[-1]); cost.append((cin + cout) / n)
    return t.assign(path=path, net=net, cost=cost)

def pick(t, rank="ntl", k=7, drop="spec"):
    u = t[~t.ev] if drop == "spec" else t[~t.lotchg] if drop == "lot" else t
    return u.sort_values(["em", rank, "symbol"], ascending=[True, False, True]).groupby("em").head(k)

def stats(t, col="net", redistribute=False):
    g = t.groupby("em")[col]
    mon = (g.mean() if redistribute else g.sum() / 7).reindex(ems, fill_value=0.0)
    return dict(n=len(t), bps=t[col].mean() * 1e4, t=mon.mean() / mon.std() * len(mon) ** .5, rs=mon.sum() * CAP / (len(mon) / 12)), mon

def show(name, s): print(f"{name:34s} n={s['n']:4d} bps={s['bps']:6.1f} t={s['t']:5.2f} Rs/yr={s['rs']:9,.0f}")

C = {}
for off in (5, 4, 6):
    C[off] = candidates(off); print("candidates E-%d done" % off, len(C[off]), int(time.time() - T0), "s", flush=True)
base = price(pick(C[5])); s, mon = stats(base); show("BASE", s)
print("months with <7:", int((base.groupby('em').size().reindex(ems, fill_value=0) < 7).sum()), "qualifiers/month mean", round(C[5].groupby('em').size().mean(), 1))
show("gross (no cost)", stats(base.assign(g=base.net + base.cost), "g")[0]); print("mean cost bps", round(base.cost.mean() * 1e4, 1))
show("double cost", stats(base.assign(d=base.net - base.cost), "d")[0])
show("redistribute empty slots", stats(base, redistribute=True)[0])
for off in (6, 4): show(f"entry E-{off}", stats(price(pick(C[off])))[0])
for w in (.05, .10): show(f"entry {int(w*100)}% worse", stats(price(pick(C[5]), worse=w))[0])
show("price at settle (entry+exit)", stats(price(pick(C[5]), settle=True))[0])
show("untraded exit at intrinsic", stats(price(pick(C[5]), exitmode="intrinsic"))[0])
show("rank by all-expiry notional", stats(price(pick(C[5], rank="ntl_all")))[0])
show("keep events w/o lot change", stats(price(pick(C[5], drop="lot")))[0])
show("keep ALL events", stats(price(pick(C[5], drop="none")))[0])
yr = base.em // 12
m = mon.groupby(mon.index // 12)
print("year: n, bps, Rs"); print("  ".join(f"{y}:{int((yr==y).sum())},{base.net[yr==y].mean()*1e4:.0f},{v*CAP:,.0f}" for y, v in m.sum().items()))
for a, b in ((2016, 2019), (2020, 2026)):
    x = mon[(mon.index // 12 >= a) & (mon.index // 12 <= b)]; print(f"{a}-{b} Rs/yr {x.sum()*CAP/len(x)*12:,.0f} t {x.mean()/x.std()*len(x)**.5:.2f}")
print("excl best 3 months t %.2f Rs/yr %.0f" % ((lambda x: (x.mean() / x.std() * len(x) ** .5, x.sum() * CAP / len(ems) * 12))(mon.sort_values()[:-3])))
for k in (1, 2, 4, 6, 7):
    t = price(pick(C[5], k=k)); t = t.assign(rs=t.net * t.F * t.lot); mm = t.groupby("em").rs.sum().reindex(ems, fill_value=0)
    print(f"k={k} one lot: Rs/yr {mm.sum()/len(ems)*12:,.0f} t {mm.mean()/mm.std()*len(mm)**.5:.2f} avg notional {t.F.mul(t.lot).groupby(t.em).sum().mean():,.0f} worst month {mm.min():,.0f}")
b = pick(C[5])
print("exit leg untraded: share of legs %.3f, of trades %.3f" % ((~b.tc).mean() / 2 + (~b.tp).mean() / 2, (~(b.tc & b.tp)).mean()))
print("entry close!=settle share %.3f; mean (close-settle)/close sold legs %.4f" % (((abs(b.c0 - b.s0c) > .01).mean() + (abs(b.p0 - b.s0p) > .01).mean()) / 2, ((b.c0 - b.s0c) / b.c0).add((b.p0 - b.s0p) / b.p0).mean() / 2))
print("sold premium (bps of F) %.1f; wing dist %% %.1f/%.1f; win rate %.2f" % (((b.c0 + b.p0) / b.F).mean() * 1e4, (b.kc / b.F - 1).mean() * 100, (1 - b.kp / b.F).mean() * 100, (base.net > 0).mean()))
print("--- ten worst")
for r in base.nsmallest(10, "net").itertuples():
    print(f"{r.ent:%Y-%m-%d} {r.symbol:10s} {r.net*1e4:7.0f}bps F {r.F:.1f}->{r.Fx:.1f} ({(r.Fx/r.F-1)*100:+.1f}%) K {r.kp:g}/{r.kc:g} prem {r.c0+r.p0:.2f}->{r.V[:, -1].sum():.2f} lossRs/slot {r.net*CAP/7:,.0f}")
print("--- dropped for events (would have ranked top 7)")
a = price(pick(C[5], drop="none"))
for r in a[a.ev].itertuples(): print(f"{r.ent:%Y-%m-%d} {r.symbol} {r.net*1e4:.0f}bps move {(r.Fx/r.F-1)*100:+.0f}% lotchg={r.lotchg}")
print("--- extra stresses")
def alt(t, ent=None, exitp=None):
    n = []
    for r in t.itertuples():
        a = (r.c0 + r.p0) if ent is None else ent(r); z = r.V[:, -1].sum() if exitp is None else exitp(r)
        n.append(r.net + (a - (r.c0 + r.p0) - z + r.V[:, -1].sum()) / r.F)
    return t.assign(net=n)
show("sell at mid(low,close), buy mid(high,close)", stats(alt(base, lambda r: (r.c0 + r.p0 + r.elow) / 2, lambda r: (r.V[:, -1].sum() + r.xhigh) / 2))[0])
show("sell at day low, buy at day high", stats(alt(base, lambda r: r.elow, lambda r: r.xhigh))[0])
show("rank by PREVIOUS day's notional", stats(price(pick(C[5], rank="ntl_prev")))[0])
for mc in (250, 500): show(f"min {mc} contracts per leg", stats(price(pick(C[5][C[5].minc >= mc])))[0])
show("name must have >=1 trade both wings", stats(price(pick(C[5][C[5].entry_day_only])))[0])
for o_ in (4, 5, 6):
    x = price(pick(C[o_])); mm = stats(x)[1]; print(f"E-{o_}: 2016-19 {mm[mm.index//12<2020].sum()*CAP/4:,.0f}/yr, 2020-26 {mm[mm.index//12>=2020].sum()*CAP/(83/12):,.0f}/yr, worst month {mm.min()*CAP:,.0f}")
print("months positive", round((mon > 0).mean(), 2), "worst month Rs", round(mon.min() * CAP), "best 3 Rs", [int(v * CAP) for v in mon.nlargest(3)])
# daily mark to market
rows = [(d, r.em, p * CAP / 7) for r in base.itertuples() for d, p in zip(cal[E[r.em] - 5:E[r.em]], r.path)]
q = pd.DataFrame(rows, columns=["d", "em", "v"]).groupby(["em", "d"]).v.sum().reset_index()
done = mon.cumsum().shift(1, fill_value=0) * CAP
q["equity"] = q.v + q.em.map(done); peak = np.maximum(q.equity.cummax(), 0); dd = q.equity - peak
close_eq = mon.cumsum() * CAP; dd0 = (close_eq - np.maximum(close_eq.cummax(), 0)).min()
w = q.loc[q.v.idxmin()]
print(f"maxDD at exits {dd0:,.0f}; daily MTM {dd.min():,.0f} ({dd.min()/CAP*100:.1f}% of 48L) on {q.d[dd.idxmin()]:%Y-%m-%d}; worst intramonth open loss {w.v:,.0f} on {w.d:%Y-%m-%d}")
i = base.path.map(np.min).idxmin(); r = base.loc[i]
print(f"worst single-trade intralife mark {r.symbol} {r.ent:%Y-%m-%d} {r.path.min()*CAP/7:,.0f} (final {r.net*CAP/7:,.0f})")
# overnight gaps on front-month stock futures; exclude lot changes (corporate actions)
f = fo[(fo.date >= "2016-01-01") & (fo.open > 0) & (fo.contracts > 0)].sort_values(["symbol", "em", "date"])
g = f.groupby(["symbol", "em"]); f = f.assign(pc=g.close.shift(), pd_=g.date.shift())
f = f[f.em == f.groupby(["symbol", "date"]).em.transform("min")].dropna(subset=["pc"])
f = f.merge(lots, on=["symbol", "em", "date"], how="left", suffixes=("_f", "")).merge(lots.rename(columns={"lot": "plot", "date": "pd_"}), on=["symbol", "em", "pd_"], how="left")
f["gap"] = f.open / f.pc - 1
f = f[(abs(f.lot / f["plot"] - 1) < .03)]
# demergers (identified by hand, not from data): lot unchanged, so the lot filter cannot see them
DEMERGER = "SINTEX2017-05 CROMPGREAV2016-03 ARVIND2018-11 ABFRL2025-05 VEDL2026-04 TATACHEM2020-03 ABIRLANUVO2016-01 CENTURYTEX2019-10 SIEMENS2025-04 PEL2022-08 KPIT2019-01 TATAMOTORS2025-10 ADANIENT2018-09 NMDC2022-10 CESC2018-10 GRASIM2017-07 RELCAPITAL2017-09".split()
f = f[~(f.symbol + f.date.dt.strftime("%Y-%m")).isin(DEMERGER)]
dist, prem = (b.kc / b.F - 1).median(), ((b.c0 + b.p0) / b.F).median()
for r in f.loc[f.gap.abs().sort_values(ascending=False).index[:5]].itertuples():
    n = r.pc * r.lot
    print(f"gap {r.date:%Y-%m-%d} {r.symbol} {r.gap*100:+.1f}% {r.pc}->{r.open}: one-lot strangle loss ~Rs {(abs(r.gap)-dist-prem)*n:,.0f} on notional {n:,.0f}")
base.drop(columns=["V", "Vs", "path"]).to_csv("research/money_v3/o5_rebuild/trades.csv", index=False)
