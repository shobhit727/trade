"""Frozen configs: run TEST once, plus diagnostics. Frozen on TRAIN+VALID (trainvalid.csv, 40 configs)."""
import json, warnings; warnings.filterwarnings("ignore")
from multiprocessing import Pool
from lib import *
import lib
FROZEN = {"primary": cfg("blend", gate=True), "runnerup": cfg("blend", gate=False)}
HERE = Path(__file__).parent
def pre(c_, per, mult=1.0):
    lib.TAX[0] = 0; order_cost.mult = mult; r = run(c_, *per); lib.TAX[0] = 1; order_cost.mult = 1.0; return r
def null_one(a):
    c_, sells, seed = a
    s = stats(run(c_, *TEST, rng=np.random.default_rng(seed), nsell=sells)); return s["cagr"], s["sharpe"], s["dd"]
def daily(r):
    e = r["eq"]; x = e.pct_change(); x.iloc[0] = e.iloc[0] / CAP - 1; return x
if __name__ == "__main__":
    for name, c_ in FROZEN.items():
        print("=====", name, c_)
        for per_name, per in (("TRAIN", TRAIN), ("VALID", VALID), ("TEST", TEST)):
            r = run(c_, *per); s = stats(r); p = pre(c_, per); ps = stats(p)
            order_cost.mult = 2; s2 = stats(run(c_, *per)); order_cost.mult = 1
            b = ew_bench(c_["u"], *per); bs = rstats(b)
            x = daily(p); A = np.vstack([np.ones(len(b)), b.values]).T
            coef = np.linalg.lstsq(A, x.values, rcond=None)[0]; e = x.values - A @ coef
            se = np.sqrt(e @ e / (len(b) - 2) * np.linalg.inv(A.T @ A)[0, 0])
            tr = r["trades"]; top10 = tr.gain.nlargest(10).sum() / tr.gain.sum()
            print(f"{per_name}: aftertax {s['cagr']:.3f} sh {s['sharpe']:.2f} dd {s['dd']:.3f} wm {s['wm']:.3f} final {r['liq']:,.0f} | pretax {ps['cagr']:.3f} sh {ps['sharpe']:.2f} dd {ps['dd']:.3f} | x2cost {s2['cagr']:.3f} | EW {bs['cagr']:.3f} sh {bs['sharpe']:.2f} dd {bs['dd']:.3f} | alpha {coef[0]*248:.3f} t {coef[0]/se:.2f} beta {coef[1]:.2f} | inv {s['inv']:.2f} trades {len(tr)} top10 {top10:.2f} win {(tr.gain>0).mean():.2f}")
        sells = run(c_, *TEST)["sells"]
        with Pool(2) as pool: nl = np.array(pool.map(null_one, [(c_, sells, k) for k in range(200)], chunksize=10))
        s = stats(run(c_, *TEST))
        print(f"NULL TEST: cagr mean {nl[:,0].mean():.3f} q95 {np.quantile(nl[:,0],.95):.3f} max {nl[:,0].max():.3f} p={(1+(nl[:,0]>=s['cagr']).sum())/201:.3f} | sharpe mean {nl[:,1].mean():.2f} p={(1+(nl[:,1]>=s['sharpe']).sum())/201:.3f} | dd mean {nl[:,2].mean():.3f}")
    # daily file + per-year + indices
    parts = [daily(pre(FROZEN["primary"], per)) for per in (TRAIN, VALID, TEST)]
    d = pd.concat(parts); d.rename("ret").rename_axis("date").to_csv(HERE / "daily.csv")
    d2 = pd.concat([daily(pre(FROZEN["runnerup"], per)) for per in (TRAIN, VALID, TEST)])
    ix = pd.concat([pd.read_parquet(f, columns=["date", "index", "close"]) for f in sorted((HERE.parents[2] / "data/nse_full").glob("idx_*.parquet"))])
    ix["k"] = ix["index"].astype(str).str.lower().str.replace("s&p ", "").str.replace("cnx", "nifty")
    ix["date"] = pd.to_datetime(ix.date)
    W = {"N500": "nifty 500", "Mom30": "nifty200 momentum 30", "MidMom50": "nifty midcap150 momentum 50"}
    I = {k: ix[ix.k == v].drop_duplicates("date").set_index("date").close.astype(float).sort_index() for k, v in W.items()}
    yr = lambda x: (1 + x).groupby(x.index.year).prod() - 1
    tab = pd.DataFrame({"strat": yr(d), "runner": yr(d2), "EW": yr(pd.concat([ew_bench("all5", *p) for p in (TRAIN, VALID, TEST)])), "proxy500": yr(pd.Series(mret, index=D)[d.index])})
    for k, s in I.items():
        e = s.resample("YE").last(); rr = e.pct_change(); rr.index = rr.index.year; tab[k] = rr
        print(k, "from", s.index[0].date(), len(s))
    print((tab * 100).round(1).to_string())
    for k, s in I.items():
        s = s[s.index >= "2022-01-01"]
        if len(s) < 100: continue
        yrs = (s.index[-1] - s.index[0]).days / 365.25; mult = s.iloc[-1] / s.iloc[0] * (1 - .004) ** yrs
        final = CAP * mult; final -= .13 * max(final - CAP - 125000, 0); r = s.pct_change().dropna()
        print(f"TEST {k} price index fund after tax/0.4% fee: cagr {(final/CAP)**(1/yrs)-1:.3f} sh {r.mean()/r.std()*np.sqrt(248):.2f} dd {(s/s.cummax()-1).min():.3f} from {s.index[0].date()}")
    # data check, capacity
    ev = P["events"]
    for per_name, per in (("ALL", ("2007-01-01", "2026-12-31")), ("TEST", TEST)):
        r = run(FROZEN["primary"], *per); tr = r["trades"].copy(); tr["ret"] = tr.gain / tr.basis
        rows = []
        for _, q in tr.iterrows():
            seg = cf[q.ti:q.to + 1, q.j]; dr = seg[1:] / seg[:-1] - 1
            e = ev[(ev.symbol == q.sym) & (ev.date > q["in"]) & (ev.date <= q.out)]
            rows.append((dr.max() if len(dr) else 0, dr.min() if len(dr) else 0, ";".join(f"{a.date().isoformat()}:{b:.3f}->{f:.3f}" for a, b, f in zip(e.date, e.ratio, e.factor)),
                         ((e.factor < 1) & np.isclose(e.ratio, e.factor)).sum()))
        tr[["maxd", "mind", "events", "unsnapped"]] = pd.DataFrame(rows, index=tr.index)
        print(per_name, "top15 winners"); print(tr.nlargest(15, "gain")[["sym", "in", "out", "basis", "gain", "ret", "maxd", "mind", "events"]].round(2).to_string(index=False))
        u = tr[tr.unsnapped > 0]; print(f"{per_name} trades spanning an unsnapped down-adjustment: {len(u)}, gain share {u.gain.sum()/tr.gain.sum():.3f}")
        print(u[["sym", "in", "out", "ret", "events"]].head(12).to_string(index=False))
        tr["mv"] = val[tr.ti.values - 1, tr.j.values]
        q10, q50 = tr.mv.quantile([.1, .5]); print(f"{per_name} median daily value of names bought: p10 {q10/1e7:.1f}cr p50 {q50/1e7:.1f}cr -> AUM at 2% ADV x25: p10 {q10*.02*25/1e7:.1f}cr p50 {q50*.02*25/1e7:.1f}cr")
