"""Best plan (30% NIFTY ETF, 30% gold ETF, 40% liquid, index strangle) with and without the results-day short. 2022 to Nov 2026, Rs 21L."""
import contextlib, io, sys, numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
sys.path.insert(0, "."); sys.path.insert(0, "research/money_v3/v11_results_short")
with contextlib.redirect_stdout(io.StringIO()):
    from research.money_v2.v6_strangle.robust import R as ETF
    import book as B
from research.money_v2.costs import fo_tax
C = 21e5; E = ETF[["niftybees", "goldbees", "liq"]].fillna(0).loc["2022":"2026-11-30"]; ix = pd.read_csv("research/money_v3/o2_strangle_opt/daily.csv", index_col=0, parse_dates=True).iloc[:, 0].reindex(E.index).fillna(0)
nf = lambda q: q.s.isin(B.mis) & ~q.fo.astype(bool); V = "VWAP 09:16-09:20"; Z = pd.Series(0., E.index)
S = {"none": Z} | {f"VWAP + {k} bps": B.book(V, k, filt=nf)[0].reindex(E.index).fillna(0) for k in (0, 5, 10)}
def split_tax(f, p):
    """Intraday shares are speculative income: their losses only offset later speculative profit (4 years); F&O losses may offset them."""
    g = lambda x: x.groupby(x.index.year).sum(); f, p = g(f), g(p); bank = []; tax = 0.
    for y in f.index:
        sp = p[y]; bank = [(a, b) for a, b in bank if y - a <= 4 and b > 0]
        if sp < 0: bank.append((y, -sp)); sp = 0
        for k, (a, b) in enumerate(bank):
            u = min(b, sp); sp -= u; bank[k] = (a, b - u)
        tax += .312 * max(0, sp + f[y])
    return tax
def line(w, s, p):
    e = E * np.array(w) * C; f = s * ix + p; t = e.sum(axis=1) + f; o = []
    for a, z in (("2022", "2026"), ("2025", "2026"), ("2026", "2026")):
        q = t[a:z]; y = len(q) / 248; tax = split_tax(s * ix[a:z], p[a:z]) + .125 * max(0, e[a:z].iloc[:, :2].sum().sum()) + .312 * e[a:z].iloc[:, 2].sum(); o.append((q.sum() - tax) / y / 1e5)
    eq = t.cumsum(); return [round(x, 2) for x in o] + [round((eq - eq.cummax().clip(lower=0)).min() / C * 100, 1), round((t.mean() * 248 - .06 * C) / (t.std() * 248 ** .5), 2)]
rows = [(f"{int(w[0]*100)}/{int(w[1]*100)}/{int(w[2]*100)}", "yes" if s else "no", n, round((.1 * w[0] + .03 * w[1] + s * .107) * 100, 1), *line(w, s, p)) for w, s in (((.3, .3, .4), 1), ((.3, .3, .4), 0), ((.5, .5, 0.), 0)) for n, p in S.items()]
print(pd.DataFrame(rows, columns=["NIFTY/gold/liquid", "strangle", "results short", "crash loss %", "net L/yr 22-26", "net 25-26", "net 2026", "max DD %", "Sharpe over 6%"]).to_string(index=False))
p = S["VWAP + 5 bps"]; print("corr with NIFTY", round(p.corr(E.niftybees), 2), "strangle", round(p.corr(ix), 2), "gold", round(p.corr(E.goldbees), 2), "| worst day % of capital", round(p.min() / C * 100, 1), p.idxmin().date(), "| worst month", round(p.resample("ME").sum().min() / C * 100, 1))
