"""h15 covered calls, h17 parity, h18 carry, h19 stock books, h20 stock + index hedge."""
import sys, itertools
from research.money_v3.hundred.h4_options.common import *
from research.money_v2.costs import future, equity, SEBI
P = itertools.product; R_ = Path("data/nse_full")
def stat(x, gapu, marg, L=None, idx_t=None):
    """x: dated P&L per unit notional (entry-window slice); size at 15% gap / 60% margin"""
    L = L or min(.15 / max(gapu, 1e-9), .60 / max(marg, 1e-9))
    s = x * L * C; y = (s.index[-1] - s.index[0]).days / 365.25; yr = s.groupby(s.index.year).sum(); eq = s.cumsum(); v = x[x != 0]
    return dict(n=len(v), bps=v.mean() * 1e4, t=v.mean() / (v.std() + 1e-15) * len(v) ** .5, gapu=gapu, marg=marg, L=L, rs=s.sum() / y, per_gap=x.sum() / y / max(gapu, 1e-9),
                flat=(s.sum() - sum(fo_tax(yr))) / y, slab=(s.sum() - sum(fo_tax(yr, 0))) / y, dd=(eq - eq.cummax().clip(lower=0)).min() / C)
def split(x, g, m): 
    a, b = x[x.index < "2024-01-01"], x[x.index >= "2024-01-01"]
    tr = stat(a, g, m); return tr, stat(b, g, m, tr["L"])
def save(id_, n, pick, tr, te, x2tr, x2te, x, note="", **kw):
    out = dict(id=id_, n_variants=n, pick=pick, note=note or pick, train=tr, test=te, x2_train=x2tr, x2_test=x2te, base_train=base(ALL, (3, 2), 0), base_test=base(ALL, (3, 2), 1), **kw)
    (H / f"res_{id_}.json").write_text(json.dumps(out, default=float))
    if x is not None: pd.DataFrame({"date": x.index.date, "pnl_rs": (x * tr["L"] * C).round().values}).query("pnl_rs != 0").to_csv(H / f"daily_{id_}.csv", index=False)
    print(f"== {id_} n={n} pick {pick}\n tr {fmt(tr) if 'n' in tr else tr}\n TE {fmt(te) if 'n' in te else te}\n x2 test {x2te and round(x2te['rs'])} {kw}", flush=True); collect()
# ---------------- stock books
def stock_setup():
    T = pd.read_pickle("research/money_v3/o3_stock_options/data/rows.pkl")
    T = T[~T.idx].sort_values(["symbol", "k", "date"]).reset_index(drop=True)
    g = T.groupby(["symbol", "k"]).iv
    T["ivr"] = g.transform(lambda s: s.rolling(13, min_periods=7).apply(lambda w: (w[:-1] < w[-1]).mean(), raw=True))
    T["ex"] = T.expiry
    close = load()["close"]; lr = np.log(close).diff()
    return T, lr
from research.money_v2.stocks import load
def leg_ret(t, m, x, w, cost):
    """net return per notional of short strangle at DIST index m (+ wings m+w), exit E-x; gap vector"""
    S = t.S.values.astype(float); lot = t.lot.values.astype(float); tier = np.where(t["rank"].values <= 30, .02, .04)
    r = np.zeros(len(t)); gap = np.zeros((len(t), len(MOVES)))
    for cp, mm, sign in [("CE", m, 1), ("PE", m, 1)] + ([("CE", m + w, -1), ("PE", m + w, -1)] if w else []):
        e = t[f"e{cp}{mm}"].values.astype(float); v = t[f"x{x}{cp}{mm}"].values.astype(float); K = t[f"K{cp}{mm}"].values.astype(float)
        u = np.nan_to_num(t[f"u{x}{cp}{mm}"].values.astype(float)) if f"u{x}{cp}{mm}" in t else 0; n = np.nan_to_num(t[f"n{cp}{mm}"].values.astype(float))
        def c(p, sell, extra): return (23.6 / lot + p * 1.18 * (.0003553 + SEBI) + p * (.0015 if sell else .00003) + np.maximum(.10, tier * p) * (1 + extra)) * cost
        pnl = sign * (e - v) - c(e, sign > 0, 0) - c(v, sign < 0, u)
        pnl[~(n >= (100 if sign > 0 else 10))] = np.nan
        r += pnl / S
        Sg = S[:, None] * (1 + MOVES); gap += sign * np.nan_to_num(np.maximum(Sg - K[:, None], 0) if cp == "CE" else np.maximum(K[:, None] - Sg, 0)) / S[:, None]
    return r, gap
def pick_names(t, score, N, cc, lr, corr_cache):
    out = []
    for date, g in t.groupby("date", sort=True):
        order = g.index[np.argsort(-score[g.index], kind="stable")]
        if cc >= 1: out.extend(order[:N]); continue
        if date not in corr_cache:
            i = lr.index.searchsorted(date); corr_cache[date] = lr.iloc[max(i - 250, 0):i]
        cand = order[:4 * N]; syms = t.symbol[cand].values; M = corr_cache[date].reindex(columns=syms).corr().values; sel = []
        for a in range(len(cand)):
            if all(not M[a, b] > cc for b in sel): sel.append(a)
            if len(sel) == N: break
        out.extend(cand[sel])
    return np.array(out)
def book(T, lr, cache, k, x, m, N, ivth, rth, cc, order, w, cost=1.0, legs=None):
    key = (k, x, m, w, cost)
    if key not in legs:
        t = T[(T.k == k)].reset_index(drop=True); r, gap = leg_ret(t, m, x, w, cost); legs[key] = (t, r, gap)
    t, r, gap = legs[key]
    ok = np.isfinite(r)
    if ivth: ok &= (t.ivr.values > ivth)
    if rth: ok &= (t.iv.values / t.rv20.values > rth)
    sub = t[ok]
    score = {"liquid": t.vol_.values, "rich": (t.iv / t.rv20).values, "lowrv": -t.rv60.values, "highiv": t.iv.values}[order]
    idx = pick_names(sub, np.nan_to_num(score.astype(float), nan=-9e18), N, cc, lr, cache)
    if len(idx) < 100: return None
    month = t.date.values[idx]; u, inv = np.unique(month, return_inverse=True); cnt = np.bincount(inv)
    # equal notional; a date with fewer than N names leaves the rest of the capital idle
    div = np.full(len(u), N if N < 999 else 0); div = np.where(div == 0, cnt, div)
    ser = pd.Series(np.bincount(inv, r[idx]) / div, index=pd.DatetimeIndex(u))
    G = np.stack([np.bincount(inv, gap[idx, j]) / div for j in range(len(MOVES))], 1)
    one = (gap[idx][:, [0, -1]].max(1) / div[inv]).max()
    return ser, G, pd.Series(cnt, index=ser.index), t, idx, inv, div
def h19():
    T, lr = stock_setup(); cache, legs, res = {}, {}, []
    def go(v, cost=1.0):
        b = book(T, lr, cache, *v, cost=cost, legs=legs)
        if b is None: return None
        ser, G = b[0], b[1]; tr, te = split(ser, max(-G.min(), G.max(), 0), .22); return tr, te, ser, G
    grid = [(k, x, m, N, 0, 0, 1, "liquid", 0) for k, x, m, N in P((3, 4, 5, 6, 8, 10), (1, 2, 4), (2, 3, 4, 5), (3, 5, 7, 10, 15, 30, 999)) if x < k]
    grid += [(k, 1, m, N, iv, rt, cc, o, w) for k, m, N, iv, rt, cc, o, w in P((4, 5, 6), (3, 4), (5, 7, 10, 20), (0, .3, .6), (0, 1.1), (1, .5, .35), ("liquid", "rich", "lowrv"), (0, 3)) if not (iv == 0 and rt == 0 and cc == 1 and o == "liquid" and not w)]
    for v in grid:
        z = go(v)
        if z: res.append((z[0]["rs"], v, z))
    res.sort(key=lambda a: -a[0]); _, v, (tr, te, ser, G) = res[0]
    x2 = go(v, 2.0); base7 = go((5, 1, 3, 7, 0, 0, 1, "liquid", 0))
    import pickle; pickle.dump(dict(v=v, ser=ser, G=G, res=[(a[1], a[2][2], a[2][3], go(a[1], 2.0)[2]) for a in res[:5]]), open("data/h4/stock.pkl", "wb"))
    # one-name +-30% single gap, per unit of book notional
    b = book(T, lr, cache, *v, legs=legs); single = 0.30 / max(v[3] if v[3] < 999 else b[2].median(), 1)
    frac = {key: float(np.mean([a[2][1]["rs"] > 0 for a in res if a[1][3] == key])) for key in (3, 7, 30)}
    save("h19", len(res), "k%d x%d dist%d N%d ivr>%s iv/rv>%s corrcap %s %s wing%d" % v, tr, te, x2[0], x2[1], ser, note="SEEN data (o3). pick: " + str(v),
         plain7_train=base7[0]["rs"], plain7_test=base7[1]["rs"], plain7_R_train=base7[0]["per_gap"], plain7_R_test=base7[1]["per_gap"], single_name30_loss=single * tr["L"],
         names_median=float(b[2].median()), frac_test_pos_byN=frac, top5_test=[(str(a[1]), round(a[2][1]["rs"]), round(a[2][1]["per_gap"], 2)) for a in res[:5]])
def h20():
    import pickle
    S = pickle.load(open("data/h4/stock.pkl", "rb")); v = S["v"]; k = v[0]; x_ = v[1]
    T, lr = stock_setup(); t = T[T.k == k]; exp = t.groupby("date").expiry.first()
    res = []
    # index monthly put hedge, per unit notional, same dates as the stock book
    def hedge(dist, cost=1.0):
        r, G = {}, {}
        for d, e in exp.items():
            d0 = days.get_indexer([d])[0]; ei = int(days.searchsorted(e, "right") - 1); d1 = ei - x_
            if d0 < 0: continue
            f = fwd("NIFTY", ei, d0)
            if not f: continue
            K = strike("NIFTY", ei, d0, "PE", f[0] * (1 - dist))
            if K is None: continue
            S0 = spot["NIFTY"][d0]; p0 = quote("NIFTY", ei, d0, "PE", K)[4]; p1 = value("NIFTY", ei, d1, "PE", K)[0]; n = LOTVAL / S0
            r[d] = (p1 - p0 - (option(p0, n, "B", cost) + option(p1, n, "S", cost)) / n) / S0
            G[d] = -(np.maximum(K - S0 * (1 + MOVES), 0) - p0) / S0          # loss (negative = gain) if the gap happens at entry
        return r, G
    H_ = {(dist, c): hedge(dist, c) for dist in (.02, .04, .06, .08) for c in (1.0, 2.0)}
    pb = base(["NIFTY", "SENSEX"], (3, 2), 2)     # index plan, daily per unit
    idxser = pd.Series(pb["pnl"], index=days); gidx = pb["gap"].max()
    for si, (sv, ser, G, ser2) in enumerate(S["res"]):
        for dist, h, wi in P((.02, .04, .06, .08), (0, .25, .5, 1, 1.5), (0, .25, .5, 1, 2)):
            def combo(cost, ser=ser, ser2=ser2, G=G, dist=dist, h=h, wi=wi):
                ss = ser if cost == 1 else ser2
                r, Gh = H_[dist, cost]
                hr = pd.Series(r).reindex(ss.index).fillna(0); gh = np.stack([Gh.get(d, np.zeros(len(MOVES))) for d in ss.index])
                gs = G + h * gh
                gstock = max(gs.max(), 0); 
                st = ss + h * hr
                if wi:
                    a = base(["NIFTY", "SENSEX"], (3, 2), 2) if cost == 1 else B2
                    d_ = pd.Series(a["pnl"], index=days); d_ = d_[d_.index >= ss.index[0]]
                    st = st.reindex(d_.index.union(st.index)).fillna(0) + wi * d_.reindex(d_.index.union(st.index)).fillna(0)
                return st, gstock + wi * gidx, .22 + wi * pb["mar"].max()
            st, g, m = combo(1.0); tr, te = split(st, g, m)
            res.append((tr["rs"], (si, str(sv), dist, h, wi), tr, te, st, combo))
    global B2
    B2 = run(build(strangle(), ["NIFTY", "SENSEX"], (3, 2)), cost=2)
    res = [z for z in res]; res.sort(key=lambda a: -a[0]); _, pick, tr, te, st, combo = res[0]
    st2, g2, m2 = combo(2.0); x2tr, x2te = split(st2, g2, m2)
    bestby = {}
    for z in res:
        kind = ("hedge" if z[1][3] else "nohedge") + ("+index" if z[1][4] else "")
        if kind not in bestby: bestby[kind] = (str(z[1]), round(z[2]["rs"]), round(z[3]["rs"]), round(z[2]["per_gap"], 2), round(z[3]["per_gap"], 2))
    save("h20", len(res), "stock%s put %s h%s index x%s" % pick[1:], tr, te, x2tr, x2te, st, note="SEEN data. " + str(pick[1:]), best_by_kind=bestby)
# ---------------- covered calls
def h15():
    bees_tr = pd.Series(spot["NIFTY"], index=days).pct_change().fillna(0) + .0115 / 248
    res = []
    for k, o, cost in P((0, .5, 1, 1.5, 2, 2.5, 3), (3, 5, 10, 18, 0), (1,)):
        def mk(cost, k=k, o=o):
            T = []
            M = MONTHLY["NIFTY"]
            for p, e in zip(M[:-1], M[1:]):
                d0 = p + 1 if o == 0 else e - o
                if d0 >= D or days[d0] < pd.Timestamp("2019-02-11"): continue
                f = fwd("NIFTY", e, d0)
                K = f and strike("NIFTY", e, d0, "CE", f[0] + k * f[1])
                if K: T.append(("NIFTY", d0, e, [(e, "CE", K, -1)]))
            r = run(T, cost=cost); x = pd.Series(r["pnl"], index=days); x = x[x.index >= "2019-03-01"]
            return x
        c = mk(1.0); b = bees_tr[c.index]; x = b + c - .065 / 248          # excess over liquid fund; units = 1 x capital
        tr, te = split(x, .10, .60 if False else .60); 
        def one(z, a): 
            z = z[z.index < "2024-01-01"] if a == 0 else z[z.index >= "2024-01-01"]; return stat(z, .10, 0, L=1.0)
        res.append((one(x, 0)["rs"], (k, o), one(x, 0), one(x, 1), x, one(b - .065 / 248, 0), one(b - .065 / 248, 1), one(mk(2.0) + b - .065 / 248, 0), one(mk(2.0) + b - .065 / 248, 1)))
    res.sort(key=lambda a: -a[0]); z = res[0]
    save("h15", len(res), "call k%s E-%s (0=month start)" % z[1], z[2], z[3], z[7], z[8], z[4], note=f"EXCESS over 6.5% liquid; 1x NIFTY TR; capital-gains tax differs; BEES alone excess tr {z[5]['rs']:.0f} te {z[6]['rs']:.0f}; no gold options data")
# ---------------- parity / box / carry
def fo_year(y, inst):
    d = pd.read_parquet(R_ / f"{'so' if inst == 'OPTSTK' else 'fo'}_{y}.parquet", filters=[("inst", "==", inst)], columns=["date", "symbol", "expiry", "strike", "type", "open", "close", "contracts", "lot"])
    d["symbol"] = d.symbol.astype(str); d["type"] = d.type.astype(str); return d
def h17():
    out = []
    for y in range(2016, 2027):
        o = fo_year(y, "OPTSTK"); o = o[(o.contracts >= 20) & (o.close > 0)]
        f = fo_year(y, "FUTSTK")[["date", "symbol", "expiry", "open", "close", "contracts"]]; f.columns = ["date", "symbol", "expiry", "Fo", "Fc", "Fn"]
        k = ["date", "symbol", "expiry", "strike"]
        w = o[o.type == "CE"].merge(o[o.type == "PE"], on=k, suffixes=("_c", "_p")).merge(f[f.Fn >= 50], on=["date", "symbol", "expiry"])
        tau = (w.expiry - w.date).dt.days / 365
        w["dev"] = w.Fc - (w.strike + (w.close_c - w.close_p) * (1 + .065 * tau))      # >0: sell fut, buy synthetic
        days_ = np.sort(w.date.unique()); nxt = dict(zip(days_[:-1], days_[1:]))
        n = w[["date", "symbol", "expiry", "strike", "open_c", "open_p", "Fo"]].copy()
        w["nd"] = w.date.map(nxt)
        n.columns = ["nd", "symbol", "expiry", "strike", "oc", "op", "fo"]
        w = w.merge(n, on=["nd", "symbol", "expiry", "strike"], how="left")
        S = w.Fc
        cost = S * (2 * .0005 + .0002) + .0030 * w.strike + (w.close_c + w.close_p) * (.02 + .002) + .4   # fut both ways, physical-delivery STT+charges on one side, option slip 2% each
        w["cost"] = cost / S; w["gross"] = w.dev.abs() / S
        w["net_close"] = w.gross - w.cost
        w["net_open"] = np.sign(w.dev) * (w.fo - (w.strike + w.oc - w.op)) / S - w.cost
        out.append(w.loc[w.net_close > 0, ["date", "symbol", "gross", "net_close", "net_open"]].assign(total=len(w)))
    a = pd.concat(out); m = a.dropna(subset=["net_open"])
    stats_ = dict(apparent_per_year=len(a) / 11, share_of_rows=float(len(a) / a.groupby(a.date.dt.year).total.first().sum()), mean_net_close_bps=a.net_close.mean() * 1e4,
                  next_open_mean_bps=m.net_open.mean() * 1e4, next_open_median_bps=m.net_open.median() * 1e4, next_open_positive=float((m.net_open > 0).mean()),
                  big_close_gt1pct_next_open_bps=m[m.net_close > .01].net_open.mean() * 1e4, n_big=int((m.net_close > .01).sum()))
    for lab, part in (("tr", m[m.date < "2024-01-01"]), ("te", m[m.date >= "2024-01-01"])):
        for th in (.0025, .005, .01, .02):
            z = part[part.net_close > th]; stats_[f"{lab}_th{th}"] = (len(z), round(z.net_open.mean() * 1e4, 1), round(z.net_open.median() * 1e4, 1))
    print("h17", stats_)
    none = dict(t=0, rs=0, flat=0, slab=0, per_gap=0, gapu=0, L=0, bps=stats_["next_open_median_bps"], dd=0)
    (H / "res_h17.json").write_text(json.dumps(dict(id="h17", n_variants=8, verdict="fail", note=f"non-synchronous closes: apparent {stats_['apparent_per_year']:.0f}/yr; at next open median {stats_['next_open_median_bps']:.0f}bps net; box = same implied-forward spread with 4 legs",
        train=none, test=none, x2_test=none, stats=stats_), default=float)); collect()
def h18():
    A = []
    for y in range(2016, 2027):
        f = fo_year(y, "FUTSTK"); f = f[f.contracts >= 100]
        c = pd.read_parquet(R_ / f"cm_{y}.parquet", columns=["date", "symbol", "series", "open", "close"]); c = c[c.series.astype(str).str.strip() == "EQ"]; c["symbol"] = c.symbol.astype(str).str.strip()
        A.append(f[["date", "symbol", "expiry", "open", "close", "lot"]].merge(c[["date", "symbol", "open", "close"]], on=["date", "symbol"], suffixes=("_f", "_s")))
    a = pd.concat(A).sort_values(["symbol", "expiry", "date"]).reset_index(drop=True)
    g = a.groupby(["symbol", "expiry"])
    for col in ("date", "open_f", "open_s", "lot"): a["n_" + col] = g[col].shift(-1)
    last = g[["date", "close_f", "close_s", "lot"]].last(); a = a.join(last, on=["symbol", "expiry"], rsuffix="_x")
    a["dte"] = (a.expiry - a.date).dt.days; a["basis"] = (a.close_f / a.close_s - 1) * 365 / a.dte.clip(lower=1)
    a["gross"] = (a.close_s_x / a.n_open_s - 1) + (a.n_open_f - a.close_f_x) / a.n_open_s      # long cash, short fut, fill next open
    a = a[(a.date_x >= a.expiry - pd.Timedelta(days=4)) & ((a.lot_x == a.lot) | a.lot.isna()) & (a.gross.abs() < .15) & (a.n_date < a.date_x)]
    cost = sum((equity(1000, 1000, s, False, 5) + future(1000, 1000, s, 3)) / 1e6 for s in "BS")
    cost2 = sum((equity(1000, 1000, s, False, 10) + future(1000, 1000, s, 6)) / 1e6 for s in "BS") + .0025
    res = []
    for th, lo, hi, top in P((.08, .10, .12, .15, .20, .30), (10, 20), (30, 45), (3, 6, 12)):
        z = a[(a.basis > th) & a.dte.between(lo, hi)].drop_duplicates(["symbol", "expiry"]).sort_values(["date", "basis"], ascending=[True, False])
        # one monthly cohort per expiry: the first `top` signals
        z = z.groupby("expiry").head(top)
        ex = z.groupby("expiry")
        held = (ex.apply(lambda q: (q.date_x - q.date).dt.days.mean(), include_groups=False)) / 365
        def ser(c): return ((ex.gross.mean() - c - .065 * held) * ex.size() / top / 1.2).dropna()    # on capital = cash + 20% margin, excess over liquid
        x, x2 = ser(cost), ser(cost2)
        if (x.index < "2024-01-01").sum() < 30: continue
        one = lambda s, p: stat(s[s.index < "2024-01-01"] if p == 0 else s[s.index >= "2024-01-01"], 1e-9, 0, L=1.0)
        res.append((one(x, 0)["rs"], (th, lo, hi, top), one(x, 0), one(x, 1), x, one(x2, 0), one(x2, 1)))
    res.sort(key=lambda q: -q[0]); z = res[0]
    # index: NIFTY nearest futures basis vs realised dividend points
    n = pd.concat(fo_year(y, "FUTIDX") for y in range(2016, 2027)); n = n[n.symbol == "NIFTY"].sort_values(["date", "expiry"]).drop_duplicates("date")
    b = n.close.values / pd.Series(spot["NIFTY"], index=days).reindex(n.date).values - 1
    ab = pd.Series(b * 365 / np.maximum((n.expiry - n.date).dt.days.values, 7), index=n.date)
    save("h18", len(res), "basis>%s dte %s-%s top%s" % z[1], z[2], z[3], z[5], z[6], z[4],
         note=f"stocks cash+short fut; EXCESS over 6.5% liquid; dividends ignored (adds ~1%/yr); NIFTY ann.basis median {ab.median():.3f} 2024+ {ab['2024':].median():.3f}; tax mismatch CG vs business",
         frac_test_pos=float(np.mean([q[3]["rs"] > 0 for q in res])), top_test=[(str(q[1]), round(q[3]["rs"])) for q in res[:5]])
for a in sys.argv[1:]:
    try: globals()[a]()
    except Exception as ex:
        import traceback; traceback.print_exc()
