"""h08/h09: sell at the day's option open, buy back at close (settlement on expiry day). Actual daily prints, no model."""
from research.money_v3.hundred.h4_options.common import *
NEXT = {}
def legs_day(s, d, k, w, dte_rule):
    es = [e for e in ALLE[s] if e >= d][:2]
    if not es: return None
    e = es[0]; dte = e - d
    if dte_rule == "exp" and dte != 0: return None
    if dte_rule == "non" and dte == 0: return None
    if dte_rule == "1" and dte != 1: return None
    if dte_rule == "2+" and dte < 2: return None
    f = fwd(s, e, d - 1)
    if f is None or not spot[s][d - 1] > 0: return None
    F, st, iv = f; end = days[e] if e < D else days[-1]
    O = opn[s][d]; sig = iv * sqrt(max((end - days[d]).days, 0) / 365 + 1 / 365) * .8 * O    # straddle expected from the open
    out = []
    for cp, sg in (("CE", 1), ("PE", -1)):
        for dist, q in ((k, -1), (w, 1)) if w else ((k, -1),):
            K = strike(s, e, d - 1, cp, O + sg * dist * sig)
            if K is None: return None
            z = quote(s, e, d, cp, K)
            if z is None or not z[1] > 0: return None
            out.append((e, cp, K, q, z))
    return out
def day_run(syms, k, w, rule, stop, hair=0.0, cost=1.0, filt=None):
    pnl = np.zeros(D); stress = np.zeros((D, len(MOVES))); mar = np.zeros(D); tp = []
    for s in syms:
        for d in range(260, D):
            if s == "NIFTY" and days[d] < pd.Timestamp("2019-02-11"): continue
            if filt and not filt(s, d): continue
            L = legs_day(s, d, k, w, rule)
            if L is None: continue
            O = opn[s][d]; n = LOTVAL / O; tot = 0.0
            for e, cp, K, q, z in L:
                o, h, c = z[1], z[2], z[4]; o_ = o * (1 + np.sign(q) * hair)
                if e == d: x = max(spot[s][d] - K, 0) if cp == "CE" else max(K - spot[s][d], 0)
                else: x = c * (1 - np.sign(q) * hair)
                stopped = stop and q < 0 and h == h and h >= stop * o
                if stopped: x = min(h, stop * o * 1.1) * (1 + hair)
                r = q * (x - o_)
                r -= option(o, n, "B" if q > 0 else "S", cost) / n + (cost - 1) * option(o, n, "B" if q > 0 else "S", 0) / n
                if e != d or stopped: r -= option(x, n, "S" if q > 0 else "B", cost) / n + (cost - 1) * option(x, n, "S" if q > 0 else "B", 0) / n
                elif q > 0: r -= .0015 * x * cost
                tot += r / O
                Sg = O * (1 + MOVES); stress[d] += q * (np.maximum(Sg - K, 0) if cp == "CE" else np.maximum(K - Sg, 0)) / O
            pnl[d] += tot; mar[d] += .13 if not w else min(.13, (L[0][2] and abs(L[1][2] - L[0][2]) / O) + .02); tp.append((d, tot, s))
    return dict(pnl=pnl, gap=np.maximum(-stress.min(1), 0), mar=mar, tp=tp, modfrac=0, thin=0)
def go(id_, grid):
    res = []
    for v in grid:
        r = day_run(*v); tr = summ(r, 0, CUT)
        if tr and tr["n"] >= 100: res.append((tr["rs"], v, r, tr))
    res.sort(key=lambda z: -z[0]); _, v, r, tr = res[0]
    te = summ(r, CUT, D)
    out = dict(id=id_, n_variants=len(res), pick=str(v), train=tr, test=te, base_train=base(ALL, (3, 2), 0), base_test=base(ALL, (3, 2), 1),
               x2_train=summ(day_run(*v, cost=2), 0, CUT), x2_test=summ(day_run(*v, cost=2), CUT, D), hair5=summ(day_run(*v, hair=.05), CUT, D), hair5tr=summ(day_run(*v, hair=.05), 0, CUT), hair10=summ(day_run(*v, hair=.10), CUT, D),
               frac_train_pos=np.mean([z[0] > 0 for z in res]))
    m = r["mar"].max(); L = .6 / m
    out["mgn_only"] = dict(rs_train=r["pnl"][:CUT].sum() / (len([1 for t in r['tp']]) and (CUT - min(t[0] for t in r['tp'])) / 248) * L * C, rs_test=r["pnl"][CUT:].sum() / ((D - CUT) / 248) * L * C, loss_in_stress=r["gap"].max() * L, worst_day=r["pnl"].min() * L)
    Path(H / f"res_{id_}.json").write_text(json.dumps(out, default=float))
    pd.DataFrame({"date": days.date, "pnl_rs": (r["pnl"] * tr["L"] * C).round()}).query("pnl_rs != 0").to_csv(H / f"daily_{id_}.csv", index=False)
    print(f"== {id_} n={len(res)} frac>0 train {out['frac_train_pos']:.2f} pick {v}\n tr  {fmt(tr)}\n TE  {fmt(te)}")
    for k in ("x2_test", "hair5tr", "hair5", "hair10"): print("  ", k, fmt(out[k]))
    print("   margin-only sizing", {k: round(float(v_), 3) for k, v_ in out["mgn_only"].items()}, flush=True)
SS = [["NIFTY"], ["BANKNIFTY"], ["SENSEX"], ALL, ["NIFTY", "BANKNIFTY"]]
def cheapvix(lo, hi): return lambda s, d: lo <= vpct[d - 1] < hi
K_ = (0, .5, 1, 1.5, 2, 2.5); W = (None, 2, 3); ST = (None, 1.5, 2, 3)
g8 = [(s, k, w, rule, st, 0.0, 1.0, f) for s in SS if s != ["SENSEX"] for k in K_ for w in W for rule in ("non", "1", "2+") for st in ST for f in (None,) if not (w and w <= k)]
g9 = [(s, k, w, "exp", st) for s in SS if s != ["SENSEX"] for k in K_ for w in W for st in ST if not (w and w <= k)]
g9 += [(s, k, None, "exp", None, 0.0, 1.0, cheapvix(lo, hi)) for s in SS if s != ["SENSEX"] for k in K_ for lo, hi in ((0, .5), (.5, 1.01), (0, .8))]
if __name__ == "__main__": go("h09", g9); go("h08", g8)
