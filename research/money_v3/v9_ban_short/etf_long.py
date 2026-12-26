"""How good is plain NIFTY + gold really? NIFTYBEES and GOLDBEES closes 2007-2026 from NSE bhavcopies, yearly rebalanced, liquid at 6%."""
import glob, numpy as np, pandas as pd
x = pd.concat([pd.read_parquet(f, columns=["date", "symbol", "close"]) for f in sorted(glob.glob("data/nse_full/cm_*.parquet"))]); x["symbol"] = x.symbol.str.strip()
p = x[x.symbol.isin(["NIFTYBEES", "GOLDBEES"])].drop_duplicates(["date", "symbol"]).pivot(index="date", columns="symbol", values="close").sort_index().dropna(); r = p.pct_change()
for c in r:                                                  # unit splits: any day beyond +-25% is a face-value change, not a return
    b = r[c].abs() > .25; print(c, "split days removed", {str(d.date()): round(float(v), 3) for d, v in r[c][b].items()}); r.loc[b, c] = 0
r = r.fillna(0); r["LIQ"] = .06 / 248; print("data", r.index[0].date(), r.index[-1].date()); C = 21
def sim(w, a, z, exp=None):
    q = r.loc[a:z]; v = 1.; eq = []; tax = 0
    for y, g in q.groupby(q.index.year):
        parts = v * np.array(w) * (1 + g[["NIFTYBEES", "GOLDBEES", "LIQ"]]).cumprod().to_numpy(); s = parts.sum(1); gain = parts[-1] - v * np.array(w)
        t = .125 * max(0, gain[:2].sum()) + .312 * gain[2]; s[-1] -= t; eq += list(s); v = s[-1]      # taxes every gain yearly: harsher than holding
    e = pd.Series(eq, q.index); n = len(q) / 248; return (v ** (1 / n) - 1) * 100, (e / e.cummax() - 1).min() * 100
rows = []
for w in ((1, 0, 0), (0, 1, 0), (.5, .5, 0), (.7, .3, 0), (.3, .3, .4), (.15, .15, .7), (0, 0, 1)):
    d = dict(nifty=w[0], gold=w[1], liquid=w[2])
    for a, z in (("2007", "2026"), ("2007", "2012"), ("2013", "2018"), ("2019", "2026")): c, dd = sim(w, a, z); d |= {f"{a[2:]}-{z[2:]} L/yr": round(c * C / 100, 2), f"{a[2:]}-{z[2:]} DD": round(dd)}
    rows.append(d)
print(pd.DataFrame(rows).to_string(index=False))
T = pd.read_csv("research/money_v3/v9_ban_short/combine.csv"); print("\nwith strangle, no ban short"); print(T[(T.strangle == 1) & (T.ban == 0)].drop(columns=["ban", "strangle"]).dropna(axis=1).round(2).to_string(index=False))
