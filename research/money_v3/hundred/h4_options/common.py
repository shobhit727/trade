import numpy as np, pandas as pd, itertools, json
from research.money_v3.hundred.h4_options.lib import *
OFFS = {"s": [("NIFTY", 3), ("NIFTY", 2), ("BANKNIFTY", 3), ("BANKNIFTY", 2), ("SENSEX", 3), ("SENSEX", 2)]}
CY = {(s, k): cyc(s, k) for s in SYMS for k in range(0, 11)}
def build(legs, syms, offs, exit="exp", when=None):
    """legs: (tenor 0=near 1=next expiry 2=next monthly 3=monthly after, cp, dist in near straddles, q, [pct])"""
    T = []
    for s in syms:
        for k in offs:
            for d0, e, _ in CY[s, k]:
                f = fwd(s, e, d0)
                if f is None or (when is not None and not when(s, d0, e)): continue
                F, st, _iv = f; out = []; ex = {0: e}
                for leg in legs:
                    ten, cp, dist, q = leg[:4]
                    if ten not in ex:
                        ex[ten] = nxt_exp(s, e, monthly=ten >= 2, nth=1 if ten == 3 else 0)
                    ee = ex[ten]
                    if ee is None: break
                    sg = 1 if cp == "CE" else -1
                    K = strike(s, ee, d0, cp, F + sg * dist * st) if dist != 0 else strike(s, ee, d0, cp, F * (1 - sg * .001))
                    if K is None: break
                    out.append((ee, cp, K, q))
                else:
                    if len({(x[0], x[1], x[2]) for x in out}) < len(out): continue
                    d1 = e if exit == "exp" else e - exit
                    if d1 <= d0: continue
                    T.append((s, d0, d1, out))
    return T
def strangle(k=1.5): return [(0, "CE", k, -1), (0, "PE", k, -1)]
def ev(trades, **kw):
    r = run(trades, **kw); return r, summ(r, 0, CUT)
_B = {}
def base(syms, offs, part):
    k = (tuple(syms), tuple(offs))
    if k not in _B:
        r = run(build(strangle(), syms, offs)); _B[k] = (summ(r, 0, CUT), summ(r, CUT, D), r)
    return _B[k][part]
def fmt(x): return "n/a" if x is None else f"rs {x['rs']/1e3:6.0f}k flat {x['flat']/1e3:5.0f} slab {x['slab']/1e3:5.0f} R {x['per_gap']:5.2f} t {x['t']:5.1f} gapu {x['gapu']*100:4.1f}% mg {x['marg']*100:4.0f}% {x.get('bind', '')} dd {x['dd']*100:5.1f} n {x['n']}"
def idea(id_, variants, note="", top=1, tag="", fixed_base=None):
    """variants: list of (name, kwargs for trade builder). pick best TRAIN Rs/yr; open test once for the pick"""
    res = []
    for name, spec in variants:
        T = spec["trades"]() 
        if len(T) < 40: continue
        r, tr = ev(T)
        if tr is None or tr["n"] < 40: continue
        res.append((tr["rs"], name, spec, r, tr))
    res.sort(key=lambda z: -z[0])
    _, name, spec, r, tr = res[0]
    te = summ(r, CUT, D); T = spec["trades"]()
    x2 = run(T, cost=2); nx = run(T, nxt=True)
    btr, bte = base(spec["syms"], spec["offs"], 0), base(spec["syms"], spec["offs"], 1)
    br = run(build(strangle(), spec["syms"], spec["offs"]), cost=2)
    nbeat = sum(z[4]["per_gap"] > base(z[2]["syms"], z[2]["offs"], 0)["per_gap"] for z in res)
    nbeatRs = sum(z[4]["rs"] > base(z[2]["syms"], z[2]["offs"], 0)["rs"] for z in res)
    out = dict(id=id_, n_variants=len(res), pick=name, train=tr, test=te, base_train=btr, base_test=bte,
               x2_train=summ(x2, 0, CUT), x2_test=summ(x2, CUT, D), nextopen_test=summ(nx, CUT, D), nextopen_train=summ(nx, 0, CUT), liquid_test=summ(run(T, minc=100), CUT, D), nobenefit_test=summ(run(T, stressmargin=True), CUT, D), modfrac=r["modfrac"], thin=r["thin"], beat_base_Rs_train=nbeatRs, beat_base_R_train=nbeat, note=note)
    Path(H / f"res_{id_}{tag}.json").write_text(json.dumps(out, default=float))
    a_ = CUT
    pd.DataFrame({"date": days.date, "pnl_rs": (r["pnl"] * (tr["L"]) * C).round()}).query("pnl_rs != 0").to_csv(H / f"daily_{id_}.csv", index=False)
    print(f"== {id_}{tag} n={len(res)} beat strangle(train) Rs {nbeatRs} R {nbeat} | pick {name} | modelled {r['modfrac']:.3f} thin {r['thin']:.2f}")
    print(" tr  ", fmt(tr)); print(" base", fmt(btr)); print(" TE  ", fmt(te)); print(" bTE ", fmt(bte))
    print(f"  x2 test {out['x2_test']['rs']/1e3 if out['x2_test'] else 0:.0f}k  nextopen test {out['nextopen_test']['rs']/1e3 if out['nextopen_test'] else 0:.0f}k (train {out['nextopen_train']['rs']/1e3:.0f}k)", flush=True)
    collect()
    return res
def collect():
    import glob, csv
    nif = pd.Series(spot["NIFTY"], index=days).pct_change(); rows = []
    for f in sorted(glob.glob(str(H / "res_*.json"))):
        j = json.loads(Path(f).read_text()); i = j["id"]; te, tr, bt, btr = j.get("test"), j.get("train"), j.get("base_test"), j.get("base_train")
        if not tr: continue
        te_ = te or {}; x2 = (j.get("x2_test") or {}).get("rs"); R = te_.get("per_gap", 0); R0 = (bt or {}).get("per_gap", 0)
        dp = H / f"daily_{i}.csv"; corr = ""
        if dp.exists():
            d = pd.read_csv(dp, parse_dates=["date"]).set_index("date").pnl_rs; corr = round(float(d.reindex(days).fillna(0).corr(nif.fillna(0))), 2)
        verdict = j.get("verdict") or ("fail" if te_.get("rs", 0) <= 0 or (x2 or 0) <= 0 else "pass" if R > R0 and tr["per_gap"] > btr["per_gap"] and te_.get("t", 0) > 2 else "shelf")
        rows.append(dict(id=i, n_variants=j.get("n_variants"), t_train=round(tr.get("t", 0), 2), t_test=round(te_.get("t", 0), 2), net_bps=round(te_.get("bps", 0), 2),
            Rs_per_yr_on_21L_pre_tax=round(te_.get("rs", 0)), Rs_after_tax=round(te_.get("flat", 0)), Rs_after_tax_no_other_income=round(te_.get("slab", 0)), x2cost_Rs=round(x2 or 0),
            train_Rs=round(tr.get("rs", 0)), maxDD=round(te_.get("dd", 0), 3), gap_loss=round(te_.get("gapu", 0) * tr.get("L", te_.get("L", 0)), 3), R_per_gap_test=round(R, 3), R_strangle_test=round(R0, 3),
            R_per_gap_train=round(tr.get("per_gap", 0), 3), R_strangle_train=round((btr or {}).get("per_gap", 0), 3), corr_with_NIFTY=corr, verdict=verdict, note=(j.get("note") or j.get("pick", "")).replace(",", ";")))
    pd.DataFrame(rows).to_csv(H / "results.csv", index=False)
def V(name, legs, syms, offs, exit="exp", when=None):
    return name, dict(trades=lambda: build(legs, syms, offs, exit, when), syms=syms, offs=offs)
ALL = ["NIFTY", "BANKNIFTY", "SENSEX"]
