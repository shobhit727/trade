"""Trade-level Indian VDA tax on the MA rule, and the blend with per-sleeve tax.
Reproduce: PYTHONPATH=. python3 research/money_v1/final/tax_mix.py"""
import contextlib, io
import numpy as np, pandas as pd
with contextlib.redirect_stdout(io.StringIO()):
    from research.money_v1.final.run import c, SPECS, sig, P
T = .312; COST = .0015
RN = P.pct_change(fill_method=None)

def trades(k):
    """Each coin is its own half-account, all in or all out. Returns (entry, exit, net return)."""
    p, s = c[k], sig(c[k], *SPECS[k]); out, e = [], None
    for i, t in enumerate(p.index):
        if s.iloc[i] and e is None: e = t
        elif not s.iloc[i] and e is not None: out.append((e, t, p[t] / p[e] * (1 - COST) ** 2 - 1)); e = None
    if e is not None: out.append((e, p.index[-1], p.iloc[-1] / p[e] * (1 - COST) ** 2 - 1))
    return out
TR = {k: trades(k) for k in SPECS}

def sleeve_year(y0, y1, mode):
    """After-tax return of the 50/50 rule over [y0,y1], reset to 50/50 at the start; positions marked at the edges."""
    tot = 0
    for k, tr in TR.items():
        eq, wins, net = .5, 0., 0.
        for e, x, _ in tr:
            a, b = max(e, y0), min(x, y1)
            if a >= b: continue
            r = c[k][b] / c[k][a] * (1 - COST) ** ((e >= y0) + (x <= y1)) - 1
            pnl = eq * r; eq += pnl; net += pnl; wins += max(pnl, 0)
        tot += eq - T * {"none": 0, "netted": max(net, 0), "vda": wins}[mode]
    return tot - 1

def cagr(rs, yrs): return round(float(np.prod([1 + r for r in rs]) ** (1 / yrs) - 1), 3)
def years(a, b):
    a, b = pd.Timestamp(a), pd.Timestamp(b); e = [a] + [d for d in pd.date_range(a, b, freq="YE") if a < d < b] + [b]
    return list(zip(e[:-1], e[1:]))
for a, b in (("2017-11-15", "2024-07-31"), ("2022-01-01", "2024-07-31"), ("2024-08-01", "2026-11-30"), ("2019-01-01", "2026-11-30")):
    ys = years(a, b); n = (pd.Timestamp(b) - pd.Timestamp(a)).days / 365.25
    print(a, b, {m: cagr([sleeve_year(*y, m) for y in ys], n) for m in ("none", "netted", "vda")})
for k, tr in TR.items():
    r = np.array([x[2] for x in tr]); print(k, "trades", len(r), "win%", round((r > 0).mean() * 100), "median", round(np.median(r), 3), "best", r.max().round(2), "worst", r.min().round(2))
print("per year vda-taxed:", {y: round(sleeve_year(pd.Timestamp(f"{y-1}-12-31"), min(pd.Timestamp(f"{y}-12-31"), c.index[-1]), "vda"), 3) for y in range(2018, 2027)})

print("blend: x% crypto rule, rest 50/50 NIFTY-gold; 20% tax on ETF gains, trade-level VDA tax on crypto")
def etf(a, b, n): return P[n].loc[:b].iloc[-1] / P[n].loc[:a].iloc[-1] - 1
for a, b in (("2018-12-31", "2024-07-31"), ("2018-12-31", "2026-11-30")):
    ys = years(a, b); n = (pd.Timestamp(b) - pd.Timestamp(a)).days / 365.25
    for x in (0, .1, .2, .3):
        rs = [x * sleeve_year(*y, "vda") + sum((1 - x) / 2 * (g if g < 0 else .8 * g) for g in (etf(*y, "niftybees"), etf(*y, "goldbees"))) for y in ys]
        print(" ", a, b, f"crypto {x:.0%}", "after-tax CAGR", cagr(rs, n), "worst year", round(min(rs), 3))
