"""Tick trades 07-08 UTC since 2024-11: (a) observed half-spread of short-dated OTM options, (b) the 1.5x rule on DAILY expiries (never fetched
as candles), and on Friday expiries as a second price source. Entry = last trade in the hour; same costs as run.py."""
import json, glob, sys
import numpy as np, pandas as pd
sys.path.insert(0, "."); sys.path.insert(0, "research/money_v3/o4_crypto_options")
import run
from run import D, DAY, stats
for c in ("BTC", "ETH"):
    px, rv, dl = run.market(c)
    x = pd.DataFrame([r for f in sorted(glob.glob(f"{D}/trades/{c}_*.json")) for r in json.load(open(f))], columns=["ts", "name", "price", "mark", "S", "dir", "amt", "block"])
    x = x[~x.block]; p = x.name.str.split("-", expand=True); x["K"] = p[2].str.replace("d", ".").astype(float); x["t"] = p[3]
    x["e"] = pd.to_datetime(p[1], format="%d%b%y"); x["d"] = pd.to_datetime(x.ts, unit="ms").dt.normalize(); x["k"] = (x.e - x.d).dt.days
    x = x[x.k.between(1, 4)].sort_values("ts")
    o = x[((x.t == "C") & (x.K > x.S * 1.02)) | ((x.t == "P") & (x.K < x.S * .98))]; o = o[o.mark > 0]
    half = np.where(o.dir == "buy", 1, -1) * (o.price / o.mark - 1)
    band = pd.cut(o.mark * o.S / o.S, [0, .0005, .001, .003, .01, 1], labels=["<5bp", "5-10bp", "10-30bp", "30-100bp", ">100bp"])
    print(c, "trades", len(x), "days", x.d.nunique(), "| OTM signed (trade-mark)/mark median by premium band", pd.Series(half, index=o.index).groupby(band, observed=True).median().round(3).to_dict())
    last = x.groupby(["e", "k", "t", "K"]).price.last()
    res = {}
    for (e, k), g in last.groupby(level=[0, 1]):
        ST = dl.get(e); S = px.get(int(e.value // 10**6) + 8 * 3600000 - k * DAY - 3600000)
        if ST is None or S is None: continue
        C = g.loc[(e, k, "C")] if "C" in g.index.get_level_values("t") else {}; P = g.loc[(e, k, "P")] if "P" in g.index.get_level_values("t") else {}
        if not len(C) or not len(P): continue
        C, P = C.to_dict(), P.to_dict(); b = [K for K in C if K in P and abs(K - S) < .02 * S]
        if not b: continue
        a = min(b, key=lambda K: abs(C[K] - P[K])); st = (C[a] + P[a]) * S; F = a + (C[a] - P[a]) * S
        for M in (.75, 1.0, 1.5, 2.0, 2.5):
            c_ = [K for K in C if K >= F + M * st]; p_ = [K for K in P if K <= F - M * st]
            if not c_ or not p_: continue
            pnl = 0
            for q, K, pay in ((C[min(c_)], min(c_), max(ST - min(c_), 0)), (P[max(p_)], max(p_), max(max(p_) - ST, 0))):
                prem = q * S; cost = min(.0003 * S, .125 * prem) + max(.05 * prem, .00005 * S) + min(.00015 * ST, .125 * pay)
                pnl += (prem - pay - cost) / S
            res[e, k, M] = pnl
    r = pd.Series(res); r.index.names = ["e", "k", "M"]; r = r.reset_index(name="pnl"); r["fri"] = r.e.dt.dayofweek == 4
    for fri, lab in ((False, "DAILY (non-Friday)"), (True, "FRIDAY")):
        for M in (.75, 1.0, 1.5, 2.0, 2.5):
            q = r[(r.fri == fri) & (r.M == M)]
            print(f"  {c} {lab} sell {M}x", {int(k): (stats(g.set_index('e').pnl).get('n'), stats(g.set_index('e').pnl).get('bps'), stats(g.set_index('e').pnl).get('t'), stats(g.set_index('e').pnl).get('worst')) for k, g in q.groupby("k")}, "(n,bps,t,worst)")
