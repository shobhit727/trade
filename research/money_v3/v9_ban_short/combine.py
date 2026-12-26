"""Account-level mixes on Rs 21L: ETFs + index strangles (whole lots) + F&O-ban short within the day. Crash rule: a 10% overnight fall costs <= 15%."""
import contextlib, io, sys, itertools, numpy as np, pandas as pd
sys.path.insert(0, "research/money_v3/v9_ban_short")
with contextlib.redirect_stdout(io.StringIO()):
    from research.money_v2.v6_strangle.robust import R as ETF
    import attack as A
from research.money_v2.costs import fo_tax
C = 21e5; print("ETF history", ETF.index[0].date(), ETF.index[-1].date(), list(ETF.columns))
E = ETF[["niftybees", "goldbees", "liq"]].fillna(0).loc["2011":"2026-11-30"]
ix = pd.read_csv("research/money_v3/o2_strangle_opt/daily.csv", index_col=0, parse_dates=True).iloc[:, 0].reindex(E.index).fillna(0)
def ban(lev, slip=10):                                   # 2011-21 daily bars, 2022+ 1-minute; stocks held to 5% of first-5-min value (or 1% ADV before 2022)
    a = A.D[A.D.d < "2022"].copy(); n = a.groupby("d").d.transform("size"); z = np.minimum(C * lev * np.minimum(.5, 1 / n), .01 * a.adv.fillna(0)); p = (z * (a.r - .0006 - 2 * slip / 1e4)).groupby(a.d).sum()
    return pd.concat([p, A.book("mid", slip, .5, lev)[1]]).groupby(level=0).sum().reindex(E.index).fillna(0)
B = {k: ban(k) if k else pd.Series(0., E.index) for k in (0, 1, 2)}
def stat(w, s, b, a, z):
    e = (E.loc[a:z] @ np.array(w)) * C; f = (s * ix + B[b]).loc[a:z]; t = e + f; y = len(t) / 248; eq = t.cumsum(); yf = f.groupby(f.index.year).sum()
    tax = sum(fo_tax(yf)) + .125 * max(0, (E.loc[a:z].iloc[:, :2] @ np.array(w[:2])).sum() * C) + .312 * max(0, E.loc[a:z].iloc[:, 2].sum() * w[2] * C)     # gold/NIFTY LTCG 12.5%, liquid at slab
    return t.sum() / y / 1e5, (t.sum() - tax) / y / 1e5, (eq - eq.cummax().clip(lower=0)).min() / C * 100, t.groupby(t.index.year).sum().min() / 1e5
W = [(n, g, round(1 - n - g, 2)) for n in (.15, .3, .5, .7, .85, 1.) for g in (0, .15, .3, .5) if n + g <= 1.0001]; rows = []
for w, s, b in itertools.product(W, (0, 1), (0, 1, 2)):
    gap = .10 * w[0] + .03 * w[1] + s * .107
    if gap > .15 or (s and w[2] < .1): continue
    r = dict(nifty=w[0], gold=w[1], liquid=w[2], strangle=s, ban=b, crash=gap * 100)
    for nm, a, z in (("19_26", "2019", "2026"), ("22_26", "2022", "2026"), ("25_26", "2025", "2026")):
        if s and nm == "19_26": continue
        p, q, dd, wy = stat(w, s, b, a, z); r |= {f"net_{nm}": q, f"dd_{nm}": dd, f"worstyr_{nm}": wy}
    rows.append(r)
T = pd.DataFrame(rows); T.round(3).to_csv("research/money_v3/v9_ban_short/combine.csv", index=False); pd.set_option("display.width", 250)
print("\nall fixed, simple P&L on constant 21L, ban short at 10 bps/side slippage")
sel = [((.15, .15, .7), 0, 0), ((.15, .15, .7), 1, 0), ((.15, .15, .7), 1, 1), ((.15, .15, .7), 1, 2), ((.3, .15, .55), 1, 0), ((.3, .15, .55), 1, 1), ((.3, .3, .4), 0, 1), ((.5, .3, .2), 0, 0), ((.5, .3, .2), 0, 1), ((.5, .5, 0.), 0, 0), ((.5, .5, 0.), 0, 1), ((.7, .3, 0.), 0, 0), ((.7, .3, 0.), 0, 1), ((1., 0, 0.), 0, 0), ((1., 0, 0.), 0, 1)]
q = pd.concat([T[(T.nifty == w[0]) & (T.gold == w[1]) & (T.strangle == s) & (T.ban == b)] for w, s, b in sel]); print(q.round(1).to_string(index=False))
print("ban short alone, L/yr pre-tax at 10 bps:", {f"{a}-{z}": round(B[1].loc[a:z].sum() / (len(B[1].loc[a:z]) / 248) / 1e5, 2) for a, z in (("2011", "2015"), ("2016", "2021"), ("2022", "2024"), ("2025", "2026"))}, "corr NIFTY", round(B[1].corr(E.niftybees), 2), "corr strangle", round(B[1]["2021":].corr(ix["2021":]), 2))
