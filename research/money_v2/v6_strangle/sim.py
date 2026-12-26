"""Account simulation, Rs 21L. RULE FROZEN BEFORE SENSEX WAS SEEN: sell 1.5 x ATM-straddle OTM strangles in equal tranches at the
close of E-3, E-2, E-1; hold to expiry; optional wings 5% from forward. Daily mark at option closes. NIFTY (NSE) and SENSEX (BSE)."""
import numpy as np, pandas as pd
from research.money_v2.costs import option, fo_tax, CAPITAL
M, OFFS, WING = 1.5, (3, 2, 1), .05
def nifty():
    o = pd.concat(pd.read_parquet(f"data/nse_full/fo_{y}.parquet", filters=[("inst", "==", "OPTIDX"), ("symbol", "==", "NIFTY")], columns=["date", "expiry", "strike", "type", "close"]) for y in range(2019, 2027))
    i = pd.concat(pd.read_parquet(f"data/nse_full/idx_{y}.parquet") for y in range(2019, 2027))
    return o[(o.expiry - o.date).dt.days <= 7], i[i["index"].str.lower() == "nifty 50"].drop_duplicates("date").set_index("date").close.sort_index()
def sensex():
    o = pd.read_parquet("data/nse_full/bse_opt.parquet"); return o[(o.expiry - o.date).dt.days <= 7], o.groupby("date").under.last().sort_index()
def legs(o, S):
    """per tranche: list of (date, pnl per unit of index notional) net of costs, for naked and winged"""
    days = S.index; tr = []; px = {k: g.set_index("strike").close for k, g in o.groupby(["expiry", "date", "type"])}
    for e in sorted(o.expiry.unique()):
        if e not in days: continue
        k = days.get_loc(e)
        for off in OFFS:
            if k < off: continue
            d = days[k - off]; C, P = px.get((e, d, "CE")), px.get((e, d, "PE")); s = S[d]
            if C is None or P is None: continue
            b = C.index.intersection(P.index); b = b[abs(b - s) < .02 * s]
            if not len(b): continue
            a = (C[b] - P[b]).abs().idxmin(); st = C[a] + P[a]; F = a + C[a] - P[a]
            c, p = C.index[C.index >= F + M * st], P.index[P.index <= F - M * st]
            if not len(c) or not len(p): continue
            L = [(c.min(), "CE", -1), (p.max(), "PE", -1)]; wc, wp = C.index[C.index >= F * (1 + WING)], P.index[P.index <= F * (1 - WING)]
            W = [(wc.min(), "CE", 1), (wp.max(), "PE", 1)] if len(wc) and len(wp) and wc.min() > c.min() and wp.max() < p.max() else None
            n = 2 * CAPITAL / 3 / s; res = {}                                    # typical order size for the fixed brokerage
            for nm, ll in (("naked", L), ("winged", L + W if W else None)):
                if ll is None: res[nm] = None; continue
                ent = [(C if t == "CE" else P)[K] for K, t, _ in ll]; cost = sum(option(x, n, "S" if q < 0 else "B") for x, (_, _, q) in zip(ent, ll)) / n
                prev = ent; path = [(d, -cost / s)]
                for j in range(k - off + 1, k + 1):
                    dd = days[j]; now = []
                    for (K, t, q), old in zip(ll, prev):
                        if j == k: v = max(S[e] - K, 0) if t == "CE" else max(K - S[e], 0)
                        else:
                            z = px.get((e, dd, t)); v = z.get(K, np.nan) if z is not None else np.nan
                            if v != v: v = max(old, S[dd] - K if t == "CE" else K - S[dd])
                        now.append(v)
                    path.append((dd, sum(q * (v - o_) for (_, _, q), v, o_ in zip(ll, now, prev)) / s)); prev = now
                res[nm] = path
            tr.append((e, off, res, cost))
    return tr
def daily(tr, kind):
    r = {}
    for e, off, res, _ in tr:
        for d, v in res[kind] or []: r[d] = r.get(d, 0) + v / len(OFFS)
    return pd.Series(r).sort_index()                                             # return per 1x notional
def trade_stats(tr, kind):
    w = {}
    for e, off, res, _ in tr:
        if res[kind]: w.setdefault(e, []).append(sum(v for _, v in res[kind]))
    x = pd.Series({e: np.sum(v) / len(OFFS) for e, v in w.items()}) * 1e4
    return dict(weeks=len(x), bps=round(x.mean(), 2), t=round(x.mean() / x.std() * len(x) ** .5, 2), win=round((x > 0).mean(), 2), worst=round(x.min()))
def acct(r, lev, a, b):
    p = r.loc[a:b] * lev * CAPITAL; eq = p.cumsum(); dd = (eq - eq.cummax().clip(lower=0)).min(); y = (pd.Timestamp(b) - pd.Timestamp(a)).days / 365.25
    yr = p.groupby(p.index.year).sum(); return dict(Rs_yr=round(p.sum() / y), pct=round(p.sum() / y / CAPITAL * 100, 1), at312=round((p.sum() - sum(fo_tax(yr))) / y / CAPITAL * 100, 1), DD=round(dd / CAPITAL * 100, 1),
        wday=round(p.min() / CAPITAL * 100, 1), wmonth=round(p.resample("ME").sum().min() / CAPITAL * 100, 1), sharpe=round(p.reindex(pd.bdate_range(a, b)).fillna(0).mean() / p.reindex(pd.bdate_range(a, b)).fillna(0).std() * 250 ** .5, 2))
if __name__ == "__main__":
    T = {"NIFTY": legs(*nifty()), "SENSEX": legs(*sensex())}; pd.to_pickle(T, "data/nse_full/v6_paths.pkl")
    for s, tr in T.items():
        for k in ("naked", "winged"):
            print(s, k, trade_stats(tr, k), "| since 2024-11-21", trade_stats([x for x in tr if x[0] >= pd.Timestamp("2024-11-21")], k))
    for off in OFFS: print("SENSEX off", off, {k: trade_stats([x for x in T["SENSEX"] if x[1] == off], k) for k in ("naked", "winged")})
    for k in ("naked", "winged"):
        n, s = daily(T["NIFTY"], k), daily(T["SENSEX"], k); both = n.add(s, fill_value=0) / 2
        print("corr N/S daily", round(n.corr(s), 2))
        for nm, r, a in (("NIFTY", n, "2019-02-15"), ("NIFTY", n, "2022-01-01"), ("NIFTY", n, "2024-01-01"), ("SENSEX", s, "2024-01-01"), ("50/50", both, "2024-01-01")):
            print(f"{k:7s}{nm:7s}{a} 4x notional", acct(r, 4, a, "2026-12-22"))
        print(k, "NIFTY yearly % at 4x", (n.groupby(n.index.year).sum() * 400).round(1).to_dict(), "SENSEX", (s.groupby(s.index.year).sum() * 400).round(1).to_dict())
        print(k, "worst days", (n.nsmallest(5) * 400).round(1).to_dict(), (s.nsmallest(3) * 400).round(1).to_dict())
