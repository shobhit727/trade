"""Sizing by optimisation under account rules, walk-forward 2021-2026. PYTHONPATH=. python3 research/money_v3/combine/alloc.py
Funded assets (ETFs, stocks, spot, crypto cash) + liquid fund = 100% of capital. NSE F&O margin is met by pledging NSE ETFs/liquid: margin <= 60% of the
pledgeable part and at least half of it covered by liquid fund. Crash loss (index -10%, BTC -20%, all at once) <= limit. Means use each stream's WHOLE history before year Y, halved."""
import contextlib, io, os, numpy as np, pandas as pd
from scipy.optimize import minimize
with contextlib.redirect_stdout(io.StringIO()):
    import importlib.util as u; sp = u.spec_from_file_location("cr", "research/money_v3/combine/run.py"); src = open(sp.origin).read().rsplit("main()", 1)[0]; ns = {"__file__": sp.origin}; exec(compile(src, sp.origin, "exec"), ns)
from research.money_v2.costs import CAPITAL, fo_tax
S, I = ns["streams"](); FO = [n for n in S if n.startswith(("strangle", "winged", "stock_", "month", "intraday"))]; CR = [n for n in S if n.startswith(("carry", "crypto", "ma_"))]
S["liquid"] = pd.Series(.06 / 252, pd.bdate_range("2016-01-01", "2026-11-30")); I["liquid"] = (0., 1.); N = list(S); cal = pd.bdate_range("2016-01-01", "2026-11-30")
def onto(s): z = s.fillna(0)["2016-01-01":"2026-11-30"].cumsum(); return z.reindex(z.index.union(cal)).ffill().fillna(0).reindex(cal).diff().fillna(0)
R = pd.DataFrame({n: onto(S[n]) for n in N}); first = {n: max(S[n][S[n] != 0].index[0], cal[0]) for n in N}
gap, cap = (np.array([I[n][k] for n in N]) for k in (0, 1)); fo = np.array([n in FO for n in N], float); cr = np.array([n in CR for n in N], float); liq = np.array([n == "liquid" for n in N], float); fund = 1 - fo
def cons(limit):
    pledge = fund * (1 - cr)
    return [dict(type="eq", fun=lambda w: (w * fund * cap).sum() - 1), dict(type="ineq", fun=lambda w: limit - w @ gap), dict(type="ineq", fun=lambda w: .6 * (w @ (pledge * cap)) - w @ (fo * cap)), dict(type="ineq", fun=lambda w: w @ liq - .5 * w @ (fo * cap))]
def solve(mu, V, limit, lam, ub): 
    b = None
    for x0 in (liq, np.where(liq > 0, .7, .3 * fund / max(1, fund.sum() - 1))):
        r = minimize(lambda w: -(w @ mu) + lam / 2 * w @ V @ w, x0, jac=lambda w: -mu + lam * V @ w, bounds=[(0, u_) for u_ in ub], constraints=cons(limit), method="SLSQP", options=dict(maxiter=300))
        if r.success and (b is None or r.fun < b.fun): b = r
    return b.x if b is not None else liq
def feasible(w, limit):
    f = min(1, limit / max(w @ gap, 1e-9)); lo, hi = 0, 1
    return w
def report(k, parts):
    r = pd.concat(parts); y = len(r) / 252; fo_p = r["fo"] * CAPITAL; ot = r["oth"] * CAPITAL; t = r.fo + r.oth; eq = t.cumsum(); g = lambda z: z.groupby(z.index.year).sum()
    base = g(fo_p); o = g(ot); flat = sum(fo_tax(base)) + (o.clip(lower=0) * .15).sum(); noinc = sum(fo_tax(base, 0)) + (o.clip(lower=0) * .13).sum()      # blended 13-15% on ETF/liquid gains: approximation
    return dict(book=k, Rs_L_yr=t.sum() * 21 / y, of_which_FO=fo_p.sum() / y / 1e5, net312_L=(t.sum() * CAPITAL - flat) / y / 1e5, net_noinc_L=(t.sum() * CAPITAL - noinc) / y / 1e5, sharpe=(t - .06 / 252).mean() / t.std() * 252 ** .5, DD=(eq - eq.cummax().clip(lower=0)).min() * 100, worst_m=t.resample("ME").sum().min() * 100, worst_yr=g(t).min() * 100)
def vec(**k): return np.array([k.get(n, 0.) for n in N])
ix = lambda a, s: {"strangle_NIFTY_E3": a, "strangle_NIFTY_E2": a, "strangle_SENSEX_E3": s, "strangle_SENSEX_E2": s}
out = []; W = {}
for limit in (.15, .25, .35):
    B = {}
    for Y in range(2021, 2027):
        act = np.array([(R.index[R.index < f"{Y}"] >= first[n]).sum() > 230 for n in N]); H = R.loc[:f"{Y-1}-12-31"]; mu = np.array([H.loc[first[n]:, n].mean() * 252 if a else -1 for n, a in zip(N, act)])
        mu = np.where(liq > 0, .06, np.where(mu > 0, mu * .5, mu)); F5 = H.loc["2019-02-15":].rolling(5).sum(); V = F5.cov().fillna(0).values * 50.4; V = V * .8 + np.diag(np.diag(V)) * .2 + np.eye(len(N)) * 1e-6
        ub = np.where(act, np.where(fo > 0, 2.5, 1.), 0.); te = R.loc[f"{Y}"]; s = float(Y >= 2024)
        P = {"optimiser, return-seeking": solve(mu, V, limit, 1, ub), "optimiser, balanced": solve(mu, V, limit, 5, ub), "optimiser, no crypto": solve(mu, V, limit, 1, ub * (1 - cr))}
        for nm, a, b_, st in (("index strangle", 1., 1., 0.), ("stock strangle", 0., 0., 1.), ("index + stock strangle", .5, .5, .5 * .17 / .066 / 2)):
            w0 = vec(nifty=.15, gold=.15, liquid=.7); x = vec(**ix(a / (1 + s), b_ * s / (1 + s)), stock_strangle=st); k = min((limit - w0 @ gap) / (x @ gap), .6 / (x @ cap)); P["fixed: " + nm] = w0 + k * x
        P["fixed: no options (15N/15G/70L)"] = vec(nifty=.15, gold=.15, liquid=.7)
        rng = np.random.default_rng(Y); q = [solve(np.where(act, rng.normal(.06, .06, len(N)), -1), V, limit, 1, ub) for _ in range(12)]
        for j, z in enumerate(q): P[f"rnd{j}"] = z
        for k, w in P.items():
            B.setdefault(k, []).append(pd.DataFrame({"fo": te.values @ (w * fo), "oth": te.values @ (w * fund)}, te.index))
            if not k.startswith("rnd"): W[(limit, k, Y)] = {n: round(float(v), 2) for n, v in zip(N, w) if v > .02}
    rr = pd.DataFrame([report(k, v) for k, v in B.items()]); q = rr[rr.book.str.startswith("rnd")]; rr = rr[~rr.book.str.startswith("rnd")]; rr.loc[len(rr) + 99] = ["random beliefs (median of 12)"] + list(q.drop(columns="book").median())
    print(f"\ncrash limit {limit:.0%} | target Rs 30L"); print(rr.round(2).to_string(index=False))
    if limit == .15: x = pd.concat(B["fixed: index + stock strangle"]); (x.sum(axis=1) * CAPITAL).rename("pnl_rs").to_csv("research/money_v3/combine/daily.csv", index_label="date"); print("yearly % index+stock:", (x.sum(axis=1).groupby(x.index.year).sum() * 100).round(1).to_dict())
for k in ("optimiser, return-seeking", "optimiser, no crypto", "fixed: index + stock strangle"): print(k, W[(.15, k, 2026)])
