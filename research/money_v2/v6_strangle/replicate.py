"""Replication: short OTM weekly strangle held to expiry on 4 indices. Distance = mult x ATM straddle premium (vol-scaled).
Lead found on NIFTY full sample (contaminated); BANKNIFTY/FINNIFTY/MIDCPNIFTY had not been looked at. Units: bps of index notional, NET of costs.py."""
import sys, numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
from research.money_v2.costs import option
LOT = dict(NIFTY=65, BANKNIFTY=30, FINNIFTY=60, MIDCPNIFTY=120)
IDX = dict(NIFTY=["nifty 50"], BANKNIFTY=["nifty bank"], FINNIFTY=["nifty financial services", "nifty fin service"], MIDCPNIFTY=["nifty midcap select", "nifty mid select"])
def trades(sym):
    o = pd.concat(pd.read_parquet(f"data/nse_full/fo_{y}.parquet", filters=[("inst", "==", "OPTIDX"), ("symbol", "==", sym)], columns=["date", "expiry", "strike", "type", "close", "contracts"]) for y in range(2016, 2027))
    o = o[(o.expiry - o.date).dt.days <= 7]
    i = pd.concat(pd.read_parquet(f"data/nse_full/idx_{y}.parquet") for y in range(2016, 2027))
    S = i[i["index"].str.lower().str.strip().isin(IDX[sym])].drop_duplicates("date").set_index("date").close.sort_index(); days = S.index; out = []
    for e, g in o.groupby("expiry"):
        if e not in days: continue
        k = days.get_loc(e); X = S.iloc[k]
        for off in (3, 2, 1):
            d = days[k - off]; q = g[g.date == d]
            if q.empty: continue
            C = q[q.type == "CE"].set_index("strike").close; P = q[q.type == "PE"].set_index("strike").close; s = S[d]
            both = C.index.intersection(P.index); both = both[abs(both - s) < .02 * s]
            if not len(both): continue
            a = (C[both] - P[both]).abs().idxmin(); st = C[a] + P[a]; F = a + C[a] - P[a]
            for m in (1.0, 1.5, 2.0):
                kc = C.index[C.index >= F + m * st]; kp = P.index[P.index <= F - m * st]
                if not len(kc) or not len(kp): out.append((sym, e, off, m, np.nan, np.nan, np.nan, 0)); continue
                kc, kp = kc.min(), kp.max(); L = LOT[sym]; n = 5 * L
                pay = max(X - kc, 0) + max(kp - X, 0); cost = (option(C[kc], n, "S") + option(P[kp], n, "S")) / n
                wc = C.index[C.index >= F * 1.05]; wp = P.index[P.index <= F * .95]       # crash wings about 5% away
                w = np.nan
                if len(wc) and len(wp):
                    a1, b1 = wc.min(), wp.max()
                    if a1 > kc and b1 < kp: w = max(X - a1, 0) + max(b1 - X, 0) - C[a1] - P[b1] - (option(C[a1], n, "B") + option(P[b1], n, "B")) / n
                out.append((sym, e, off, m, (C[kc] + P[kp] - pay - cost) / s * 1e4, w / s * 1e4, cost / s * 1e4, (C[kc] + P[kp]) / s * 1e4))
    return pd.DataFrame(out, columns=["sym", "e", "off", "m", "net", "wing", "cost", "prem"])
if __name__ == "__main__":
    with ProcessPoolExecutor(2) as ex: r = pd.concat(ex.map(trades, LOT))
    r.to_pickle("data/nse_full/v6_trades.pkl"); r["winged"] = r.net + r.wing
    r["p"] = pd.cut(r.e, pd.to_datetime(["2016-01-01", "2021-12-31", "2027-01-01"]), labels=["to21", "22on"])
    f = lambda x: pd.Series(dict(n=len(x), miss=x.net.isna().sum(), net=x.net.mean(), t=x.net.mean() / x.net.std() * x.net.count() ** .5, win=(x.net > 0).mean(), worst=x.net.min(), prem=x.prem.mean(), cost=x.cost.mean(),
        wn=x.winged.count(), winged=x.winged.mean(), wt=x.winged.mean() / x.winged.std() * x.winged.count() ** .5, wworst=x.winged.min()))
    print(r.groupby(["sym", "p", "off", "m"], observed=True).apply(f, include_groups=False).round(2).to_string())
