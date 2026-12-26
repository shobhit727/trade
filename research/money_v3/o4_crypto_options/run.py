"""Short-dated crypto strangles (Deribit), rule carried unchanged from money_v2/v6_strangle. Run from repo root after fetch*.py.
P&L per leg = premium(coin)*S_entry*(1 -/+ slip) - fee - payoff - settlement fee, i.e. premium converted to USD at entry (linear equivalent)."""
import json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, ".")
from research.money_v2.costs import CAPITAL, fo_tax
D = "data/crypto_options"; OUT = "research/money_v3/o4_crypto_options"; DAY = 86400000
MS = np.arange(.5, 3.01, .25); KS = (4, 3, 2, 1); DEF = dict(side=-1, M=1.5, ks=(3, 2, 1), r=0.0)
FEE, CAP, SFEE, SLIP, HALFTICK = .0003, .125, .00015, .05, .00005

def load(c, fri=True):
    """-> {expiry_ms: {(type, strike): {bar_start_ms: close_in_coin}}} from hourly trade candles (bars with volume only)."""
    ins = pd.read_parquet(f"{D}/{c}_inst.parquet"); out = {}
    for r in ins.itertuples():
        f = f"{D}/chart/{r.name}.json"
        if (pd.Timestamp(r.exp, unit="ms").dayofweek == 4) != fri or not os.path.exists(f): continue
        x = json.load(open(f))
        if x: out.setdefault(r.exp, {})[(r.type, r.strike)] = {b[0]: b[4] for b in x}
    return out

def market(c):
    p = pd.read_parquet(f"{D}/{c}_perp.parquet").set_index("t").close
    rv = np.log(p).diff().rolling(24 * 14).std() * (24 * 365) ** .5
    d = pd.read_parquet(f"{D}/{c}_delivery.parquet"); dl = {pd.Timestamp(a): b for a, b in zip(d.date, d.delivery_price)}
    return p.to_dict(), rv.to_dict(), dl

def build(c, book, mkt, slip=SLIP, fee=FEE, cap=CAP, sfee=SFEE, costx=1.0):
    """One row per (expiry, k days before, M): strikes, net pnl (fraction of notional) short and long, daily path."""
    px, rv, dl = mkt; rows = []
    for e in sorted(book):
        ed = pd.Timestamp(e, unit="ms").normalize(); ST = dl.get(ed)
        if ST is None: continue
        g = book[e]; calls = sorted(k for t, k in g if t == "call"); puts = sorted(k for t, k in g if t == "put")
        for k in KS:
            bar = e - k * DAY - 3600000; S = px.get(bar)
            if S is None: continue
            C = {K: g["call", K][bar] for K in calls if bar in g["call", K]}; P = {K: g["put", K][bar] for K in puts if bar in g["put", K]}
            b = [K for K in C if K in P and abs(K - S) < .02 * S]
            if not b: continue
            a = min(b, key=lambda K: abs(C[K] - P[K])); st = (C[a] + P[a]) * S; F = a + (C[a] - P[a]) * S
            ratio = st / S / (.8 * rv.get(bar, np.nan) * (k / 365) ** .5)
            for M in MS:
                c_ = [K for K in C if K >= F + M * st]; p_ = [K for K in P if K <= F - M * st]
                if not c_ or not p_: continue
                legs = (("call", min(c_), C[min(c_)]), ("put", max(p_), P[max(p_)])); res = {-1: [], 1: []}; path = {-1: {}, 1: {}}
                for t, K, q in legs:
                    prem = q * S; pay = max(ST - K, 0) if t == "call" else max(K - ST, 0)
                    cost = (min(fee * S, cap * prem) + max(slip * prem, HALFTICK * S)) * costx
                    exit_ = min(sfee * ST, cap * pay) * costx
                    marks = [prem]; last = prem
                    for j in range(k - 1, 0, -1):
                        v = g[t, K].get(e - j * DAY - 3600000); sj = px.get(e - j * DAY - 3600000, S)
                        last = v * sj if v is not None else max(last, sj - K if t == "call" else K - sj); marks.append(last)
                    marks.append(pay)
                    for side in (-1, 1):
                        res[side].append((side * (pay - prem) - cost - exit_) / S)
                        d = ed - pd.Timedelta(days=k); path[side][d] = path[side].get(d, 0) - cost / S
                        for i in range(1, len(marks)):
                            d = ed - pd.Timedelta(days=k - i); path[side][d] = path[side].get(d, 0) + (side * (marks[i] - marks[i - 1]) - (exit_ if i == len(marks) - 1 else 0)) / S
                rows.append(dict(c=c, e=ed, k=k, M=float(M), ratio=ratio, S=S, st=st / S, Kc=min(c_), Kp=max(p_), prem=(legs[0][2] + legs[1][2]), pnl_s=sum(res[-1]), pnl_l=sum(res[1]),
                                 legs_s=res[-1], legs_l=res[1], path_s=path[-1], path_l=path[1]))
    return pd.DataFrame(rows)

def pick(T, p):
    q = T[(T.M == p["M"]) & T.k.isin(p["ks"])]
    return q[~(q.ratio < p["r"])] if p["r"] > 0 else q
def weekly(q, side, ks):
    """pnl per unit notional per expiry: equal tranches, each 1/len(ks)."""
    return q.groupby("e")["pnl_s" if side < 0 else "pnl_l"].sum() / len(ks)
def daily(q, side, ks):
    r = {}
    for p in q["path_s" if side < 0 else "path_l"]:
        for d, v in p.items(): r[d] = r.get(d, 0) + v / len(ks)
    return pd.Series(r, dtype=float).sort_index()
def stats(w):
    x = w.values * 1e4
    if len(x) < 3: return dict(n=len(x))
    return dict(n=len(x), bps=round(x.mean(), 1), t=round(x.mean() / x.std(ddof=1) * len(x) ** .5, 2), win=round((x > 0).mean(), 2), worst=round(x.min()), best=round(x.max()))
def stress(q, ks):
    """worst-night loss per 1x notional-per-expiry for a -20% and +15% gap, intrinsic from strikes actually held, credit ignored."""
    nights = {}
    for r in q.itertuples():
        for j in range(r.k):
            n = r.e - pd.Timedelta(days=r.k - j); nights.setdefault(n, []).append(r)
    dn, up = [], []
    for n, rr in nights.items():
        dn.append(sum(max(x.Kp / x.S - .80, 0) for x in rr) / len(ks)); up.append(sum(max(1.15 - x.Kc / x.S, 0) for x in rr) / len(ks))
    return max(dn), max(up)
def tax(q, side, ks, L):
    """rupee pnl, after 31.2% netted (calendar years, carry forward) and 31.2% on every winning leg with no offset."""
    col = "legs_s" if side < 0 else "legs_l"; scale = L * CAPITAL / len(ks)
    yr = (weekly(q, side, ks) * L * CAPITAL).groupby(lambda d: d.year).sum()
    pre = yr.sum(); net = pre - sum(fo_tax(yr)); gross = pre - .312 * scale * sum(v for l in q[col] for v in l if v > 0)
    y = (q.e.max() - q.e.min()).days / 365.25
    return dict(pre=round(pre / y), after_netted=round(net / y), after_no_offset=round(gross / y)), yr

def evaluate(T, p, label):
    q = pick(T, p); w = weekly(q, p["side"], p["ks"]); dn, up = stress(q, p["ks"]); L = .15 / max(dn, up)
    d = daily(q, p["side"], p["ks"]) * L; eq = d.cumsum(); money, yr = tax(q, p["side"], p["ks"], L)
    return dict(book=label, **stats(w), size_x=round(L, 2), stress=(round(dn, 3), round(up, 3)), **money, maxDD=round((eq - eq.cummax().clip(lower=0)).min() * 100, 1),
                wday=round(d.min() * 100, 1), wweek=round(w.min() * L * 100, 1), years={int(k): int(v) for k, v in yr.items()})

GRID = [dict(side=s, M=float(M), ks=ks, r=r) for s in (-1, 1) for M in MS for ks in [tuple(k for i, k in enumerate(KS) if m >> i & 1) for m in range(1, 16)] for r in (0, .8, 1.0, 1.2)]
def matrix(T):
    """weeks x configs pnl matrix (NaN = no trade that expiry)."""
    weeks = sorted(T.e.unique()); X = np.full((len(weeks), len(GRID)), np.nan); idx = pd.Index(weeks)
    by = {M: g for M, g in T.groupby("M")}
    for r in (0, .8, 1.0, 1.2):
        for M, g in by.items():
            g = g if r == 0 else g[~(g.ratio < r)]
            for col, side in (("pnl_s", -1), ("pnl_l", 1)):
                piv = g.pivot(index="e", columns="k", values=col).reindex(index=idx, columns=list(KS))
                for j, p in enumerate(GRID):
                    if p["side"] == side and p["M"] == M and p["r"] == r:
                        v = piv[list(p["ks"])]; X[:, j] = np.where(v.notna().any(axis=1), v.sum(axis=1) / len(p["ks"]), np.nan)
    return pd.DatetimeIndex(weeks), X
def neighbours():
    key = {(p["side"], p["M"], p["ks"], p["r"]): j for j, p in enumerate(GRID)}; R = (0, .8, 1.0, 1.2); N = []
    for p in GRID:
        n = [key[p["side"], p["M"], p["ks"], p["r"]]]
        for dm in (-.25, .25):
            n.append(key.get((p["side"], p["M"] + dm, p["ks"], p["r"])))
        for k in KS:
            n.append(key.get((p["side"], p["M"], tuple(x for x in KS if (x in p["ks"]) != (x == k)), p["r"])))
        i = R.index(p["r"])
        n += [key[p["side"], p["M"], p["ks"], R[x]] for x in (i - 1, i + 1) if 0 <= x < 4]
        N.append([x for x in n if x is not None])
    return N
def walk(T, rng):
    """expanding train, 6-month test. returns optimised stitched weekly series, default, random draws (200), picks."""
    weeks, X = matrix(T); N = neighbours(); cuts = pd.date_range("2021-07-01", "2027-01-01", freq="6MS")
    jd = next(j for j, p in enumerate(GRID) if p == DEF); opt, dft, rnd, picks = [], [], [[] for _ in range(200)], []
    for a, b in zip(cuts[:-1], cuts[1:]):
        tr = X[weeks < a - pd.Timedelta(days=7)]; te = (weeks >= a) & (weeks < b)
        if not te.any(): continue
        n = np.sum(~np.isnan(tr), axis=0); z = np.nan_to_num(tr); m = z.mean(0); s = z.std(0, ddof=1)
        score = np.where((n >= 26) & (s > 0), m / np.where(s > 0, s, 1) * 52 ** .5, -9.0)
        robust = np.array([np.median(score[v]) for v in N]); robust[score <= -9] = -9
        j = int(np.argmax(robust)); picks.append((str(a.date()), GRID[j], round(float(robust[j]), 2)))
        opt.append(pd.Series(np.nan_to_num(X[te, j]), weeks[te])); dft.append(pd.Series(np.nan_to_num(X[te, jd]), weeks[te]))
        for i in range(200): rnd[i].append(pd.Series(np.nan_to_num(X[te, rng.integers(len(GRID))]), weeks[te]))
    return pd.concat(opt), pd.concat(dft), [pd.concat(r) for r in rnd], picks

if __name__ == "__main__":
    mk = {c: market(c) for c in ("BTC", "ETH")}; bk = {c: load(c) for c in mk}
    T = {c: build(c, bk[c], mk[c]) for c in mk}; pd.to_pickle(T, f"{D}/trades_w.pkl")
    both = pd.concat(T.values(), ignore_index=True)
    print("== PRE-REGISTERED 1.5x, E-3/E-2/E-1, Friday expiries (frozen from NIFTY rule)")
    for c, t in T.items():
        for side in (-1, 1): print(c, "SELL" if side < 0 else "BUY", evaluate(t, dict(DEF, side=side), c))
        q = pick(t, DEF); w = weekly(q, -1, DEF["ks"]); print(c, "by year", {int(y): stats(g) for y, g in w.groupby(w.index.year)})
        print(c, "by k", {k: stats(weekly(q[q.k == k], -1, (k,))) for k in DEF["ks"]}, "coverage weeks", q.e.nunique(), "of", len(bk[c]))
        print(c, "worst 5 (bps)", {str(d.date()): round(v * 1e4) for d, v in w.nsmallest(5).items()})
    # BTC+ETH half each
    half = lambda w: w[0].add(w[1], fill_value=0) / 2
    w = half([weekly(pick(t, DEF), -1, DEF["ks"]) for t in T.values()]); print("50/50 SELL", stats(w))
    for nm, kw in (("x2 costs", dict(costx=2.0)), ("zero costs", dict(costx=0.0)), ("slip 10%", dict(slip=.10))):
        ws = [weekly(pick(build(c, bk[c], mk[c], **kw), DEF), -1, DEF["ks"]) for c in mk]
        print(nm, "BTC", stats(ws[0]), "ETH", stats(ws[1]), "50/50", stats(half(ws)))
    print("== M x k surface, sell, bps/t (in-sample description only)")
    for c, t in T.items():
        for M in MS: print(c, M, {k: (stats(weekly(pick(t, dict(side=-1, M=M, ks=(k,), r=0)), -1, (k,))).get("bps"), stats(weekly(pick(t, dict(side=-1, M=M, ks=(k,), r=0)), -1, (k,))).get("t")) for k in KS})
    print("== NESTED WALK-FORWARD (exhaustive grid + neighbour median), stitched 2021-07 on; configs", len(GRID))
    rng = np.random.default_rng(7); S = {}
    for c, t in T.items():
        o, d, r, picks = walk(t, rng); S[c] = (o, d, r)
        print(c, "optimised", stats(o), "\n", c, "default", stats(d))
        for x in picks: print("   ", x)
        tt = [stats(x)["t"] for x in r]; bb = [x.mean() * 1e4 for x in r]
        print(c, "random: median bps", round(float(np.median(bb)), 1), "median t", round(float(np.median(tt)), 2), "optimised beats", np.mean(np.array(bb) < o.mean() * 1e4), "of draws (bps)")
    o, d = half([S["BTC"][0], S["ETH"][0]]), half([S["BTC"][1], S["ETH"][1]])
    rb = [half([a, b]).mean() * 1e4 for a, b in zip(S["BTC"][2], S["ETH"][2])]
    print("50/50 optimised", stats(o), "default", stats(d), "random median", round(float(np.median(rb)), 1), "opt percentile", np.mean(np.array(rb) < o.mean() * 1e4))
    # portfolio money: default rule, both coins, one common stress size
    q = pick(both, DEF); q = q.assign(legs_s=[[v / 2 for v in l] for l in q.legs_s], legs_l=[[v / 2 for v in l] for l in q.legs_l], path_s=[{k: v / 2 for k, v in p.items()} for p in q.path_s])
    q["pnl_s"] = q.pnl_s / 2
    dn = up = 0
    for t in T.values():
        a, b = stress(pick(t, DEF), DEF["ks"]); dn += a / 2; up += b / 2
    L = .15 / max(dn, up); money, yr = tax(q, -1, DEF["ks"], L); d = daily(q, -1, DEF["ks"]) * L; eq = d.cumsum()
    print("PORTFOLIO default 50/50 size_x", round(L, 2), (round(dn, 3), round(up, 3)), money, "maxDD%", round((eq - eq.cummax().clip(lower=0)).min() * 100, 1), "wday%", round(d.min() * 100, 1), "wweek%", round(weekly(q, -1, DEF["ks"]).min() * L * 100, 1), {int(k): int(v) for k, v in yr.items()})
    (d * CAPITAL).rename("pnl_rs").rename_axis("date").to_csv(f"{D}/o4_daily_default.csv")
