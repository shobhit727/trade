"""Index option premium at today's costs on Rs 21L. Run extract.py once first. All 35 configs are chosen on TRAIN
(entry <= 2021-12-31); only the two frozen picks are ever evaluated on TEST."""
import sys, collections
import numpy as np, pandas as pd
sys.path.insert(0, "/home/user/trade/research/money_v2")
import costs

ROOT = "/home/user/trade/data/nse_full"
C, SPLIT = costs.CAPITAL, pd.Timestamp("2021-12-31")
LOT = {"NIFTY": 65, "BANKNIFTY": 30}
RNG = np.random.default_rng(7)

def canon(g):
    """Map relabelled expiries (holiday / weekday changes) onto the final label."""
    s = g.groupby("expiry").date.agg(["min", "max"]); dates = np.sort(g.date.unique()); m = {}
    for e, r in s.iterrows():
        if r["max"] >= min(e - pd.Timedelta(days=0), dates[-1]): continue
        i = np.searchsorted(dates, r["max"].to_datetime64(), "right")
        c = s[(s["min"] == dates[i]) & (abs((s.index - e).days) <= 7) & (s.index != e)]
        if len(c): m[e] = c.index[0]
    for k in m:
        while m[k] in m: m[k] = m[m[k]]
    return g.expiry.map(lambda x: m.get(x, x))

class Market:
    def __init__(s, sym, d, idx):
        d = d[d.symbol == sym].copy()
        d["date"] = d.date.astype("datetime64[ns]"); d["expiry"] = d.expiry.astype("datetime64[ns]")
        for inst in ("OPTIDX", "FUTIDX"):
            m = d.inst == inst; d.loc[m, "expiry"] = canon(d[m])
        s.sym, s.lot = sym, LOT[sym]
        fut = d[d.inst == "FUTIDX"].sort_values(["date", "expiry"])
        s.days = pd.DatetimeIndex(sorted(fut.date.unique()))
        near = fut[fut.expiry >= fut.date].groupby("date").close.first()
        S = near.reindex(s.days)
        S.update(idx.reindex(s.days).dropna())
        s.S = S.ffill().to_numpy()
        s.pos = {t: i for i, t in enumerate(s.days)}
        o = d[d.inst == "OPTIDX"]
        s.ch = collections.defaultdict(dict)
        for t, e, k, cp, op, cl in zip(o.date, o.expiry, o.strike, o.type, o.open, o.close):
            s.ch[(s.pos.get(t, -1), e)][(k, cp)] = (op, cl)
        s.exp = sorted(e for e in o.expiry.unique() if e in s.pos)          # expired, traded expiries
        s.monthly = [e for e in sorted(fut.expiry.unique()) if e in set(s.exp)]
        s.weekly = [e for e in s.exp if e >= pd.Timestamp("2019-02-11")]

def intrinsic(S, k, cp): return max(S - k, 0.0) if cp == "CE" else max(k - S, 0.0)

def pick_legs(M, t0, E, cfg):
    q = M.ch.get((t0, E))
    if not q: return None
    S = M.S[t0 - 1]
    ks = {cp: np.array(sorted(k for k, c in q if c == cp)) for cp in ("CE", "PE")}
    if not len(ks["CE"]) or not len(ks["PE"]): return None
    x, w, side = cfg["x"], cfg.get("w"), cfg["side"]
    short = {}
    if x == 0 and cfg["kind"] in ("straddle", "fly"):
        both = np.intersect1d(ks["CE"], ks["PE"])
        if not len(both): return None
        k = both[np.argmin(abs(both - S))]; short = {"CE": k, "PE": k}
    else:
        for cp, sg in (("CE", 1), ("PE", -1)):
            if cp in cfg.get("cps", ("CE", "PE")):
                short[cp] = ks[cp][np.argmin(abs(ks[cp] - S * (1 + sg * x)))]
    if any(abs(k - S * (1 + (x if cp == "CE" else -x))) > .012 * S for cp, k in short.items()): return None
    legs = [(k, cp, side) for cp, k in short.items()]
    if w:
        for cp, sg in (("CE", 1), ("PE", -1)):
            k0 = short[cp]; far = ks[cp][(ks[cp] - k0) * sg > 0]
            if not len(far): return None
            k = far[np.argmin(abs(far - (k0 + sg * w * S)))]
            if abs(k - (k0 + sg * w * S)) > .012 * S: return None
            legs.append((k, cp, -side))
    return legs

def w_pair(k, k2, cp): return k2 > k if cp == "CE" else k2 < k

def trade(M, cfg, t0, E, t1, settle):
    """Enter at close (or open) of day t0, exit at close of t1 or settle at intrinsic. Returns None if not tradable."""
    if t0 < 2 or t1 >= len(M.days): return None
    legs = pick_legs(M, t0, E, cfg)
    if legs is None: return None
    at_open = cfg.get("open", False)
    q0 = M.ch[(t0, E)]
    px = [q0[(k, cp)][0 if at_open else 1] for k, cp, _ in legs]
    if min(px) <= 0: return None
    S = M.S[t0 - 1]; credit = -sum(sg * p for p, (_, _, sg) in zip(px, legs))
    today = M.days[t0] > SPLIT
    if cfg["size"] == "defined":
        width = max(abs(a[0] - b[0]) for a in legs for b in legs if a[1] == b[1])
        ml = width - credit
        if ml < .25 * width: return None          # credit >75% of width = stale, non-synchronous closes
        n = min(.10 * C / (ml * M.lot), .60 * C / ((ml + .02 * S) * M.lot))
    elif cfg["size"] == "naked": n = 2 * C / (S * M.lot)
    elif cfg["size"] == "long": n = .02 * C / (-credit * M.lot)
    else: n = C / (S * M.lot)
    if today: n = np.floor(n)
    if n <= 0: return None
    qty = n * M.lot; sm = 2.0 if at_open else 1.0
    cost = collections.defaultdict(float); gross = collections.defaultdict(float)
    first = t0 if at_open else t0 + 1
    prev = list(px)
    for t in range(first, t1 + 1):
        marks = []
        for i, (k, cp, sg) in enumerate(legs):
            row = M.ch.get((t, E), {}).get((k, cp)); intr = intrinsic(M.S[t], k, cp)
            if t == t1 and settle: m = intr
            elif row: m = max(row[1], intr)
            else: m = max(prev[i], intr) if sg < 0 else intr       # untraded: adverse mark
            marks.append(m)
        for i, (k, cp, sg) in enumerate(legs):                    # no-arbitrage: 0 <= short - wing <= width
            for j, (k2, cp2, sg2) in enumerate(legs):
                if cp == cp2 and sg < 0 < sg2 and w_pair(k, k2, cp):
                    marks[j] = min(max(marks[j], marks[i] - abs(k2 - k)), marks[i])
        for i, (k, cp, sg) in enumerate(legs):
            gross[t] += sg * (marks[i] - prev[i]) * qty
        prev = marks
    for (k, cp, sg), p, m in zip(legs, px, prev):
        cost[t0] += costs.option(p, qty, "S" if sg < 0 else "B", sm)
        if settle:
            if sg > 0: cost[t1] += .0015 * m * qty                     # STT on exercised long
        else:
            cost[t1] += costs.option(max(m, .05), qty, "B" if sg < 0 else "S", sm)
    entry_S = M.S[t0 - 1] if at_open else M.S[t0]
    gap = {g: sum(sg * (intrinsic(entry_S * (1 + g), k, cp) - p) for (k, cp, sg), p in zip(legs, px)) * qty
           for g in (-.10, .07)}
    days = sorted(set(cost) | set(gross))
    daily = {t: (gross[t], cost[t]) for t in days}
    return dict(t0=t0, t1=t1, entry=M.days[t0], daily=daily, lots=n, gap=gap, credit=credit / S,
                gross=sum(gross.values()), cost=sum(cost.values()))

def schedule(M, cfg):
    """(t0, E, t1, settle) for every calendar entry of the config."""
    h, mode = cfg["h"], cfg["exit"]
    for E in {"W": M.weekly, "M": M.monthly, "A": M.exp}[cfg["cal"]]:
        e = M.pos[E]
        if mode == "exp": yield e - h, E, e, True
        elif mode == "e1": yield e - h, E, e - 1, False

def decomp_schedule(M, cfg):
    exps = np.array([M.pos[E] for E in M.exp])
    for t in range(3, len(M.days)):
        i = np.searchsorted(exps, t, "right")
        if i == len(exps): break
        yield (t - 1 if cfg["exit"] == "on" else t), M.exp[i], t, False

def run_trades(M, cfg, lo, hi, filt):
    out = []
    it = decomp_schedule(M, cfg) if cfg["exit"] in ("on", "id") else schedule(M, cfg)
    for t0, E, t1, settle in it:
        if t0 < 25 or not (lo <= M.days[t0] <= hi): continue
        if cfg.get("filt") is not None:
            v = filt[t0 - 1]
            if np.isnan(v) or (v > 0) != cfg["filt"]: continue
        if cfg["exit"] == "on": r = overnight(M, cfg, t0, E, t1)
        else: r = trade(M, cfg, t0, E, t1, settle)
        if r: out.append(r)
    return out

def overnight(M, cfg, t0, E, t1):
    """Sell straddle at close t0, buy back at next open."""
    legs = pick_legs(M, t0, E, cfg)
    if legs is None: return None
    q0, q1 = M.ch[(t0, E)], M.ch.get((t1, E), {})
    if any((k, cp) not in q1 for k, cp, _ in legs): return None
    n = 2 * C / (M.S[t0 - 1] * M.lot); n = np.floor(n) if M.days[t0] > SPLIT else n; qty = n * M.lot
    g = sum(sg * (q1[(k, cp)][0] - q0[(k, cp)][1]) for k, cp, sg in legs) * qty
    c = sum(costs.option(q0[(k, cp)][1], qty, "S") + costs.option(q1[(k, cp)][0], qty, "B", 2) for k, cp, _ in legs)
    return dict(t0=t0, t1=t1, entry=M.days[t0], daily={t1: (g, c)}, lots=n, gap={-.10: 0, .07: 0}, credit=0,
                gross=g, cost=c)

def series(M, trades, lo, hi, mult=1):
    s = np.zeros(len(M.days))
    for r in trades:
        for t, (g, c) in r["daily"].items(): s[t] += g - mult * c
    s = pd.Series(s, M.days)
    return s[lo:hi]

def stats(M, trades, lo, hi):
    if not trades: return None
    lo = max(lo, trades[0]["entry"])
    hi = max(hi, M.days[max(r["t1"] for r in trades)])
    s = series(M, trades, lo, hi); yrs = len(s) / 248
    fy = s.groupby(s.index.year - (s.index.month < 4)).sum()
    after = sum(p - t for p, t in zip(fy, costs.fo_tax(list(fy))))
    eq = C + np.r_[0, s.cumsum()]; dd = (np.maximum.accumulate(eq) - eq).max() / C
    p = np.array([r["gross"] - r["cost"] for r in trades])
    mon = s.resample("ME").sum()
    return dict(n=len(p), pre=s.sum() / yrs / C, after=after / yrs / C, x2=series(M, trades, lo, hi, 2).sum() / yrs / C,
                gross=sum(r["gross"] for r in trades) / yrs / C, cost=sum(r["cost"] for r in trades) / yrs / C,
                dd=dd, wday=s.min() / C, wmon=mon.min() / C, wtr=p.min() / C, win=(p > 0).mean(),
                t=p.mean() / p.std(ddof=1) * len(p) ** .5 if len(p) > 1 else 0,
                gdn=min(r["gap"][-.10] for r in trades) / C, gup=min(r["gap"][.07] for r in trades) / C,
                lots=np.median([r["lots"] for r in trades]))

def luck(M, cfg, trades, lo, hi, filt):
    """p(bootstrap): P(mean<=0) from demeaned trade P&L. p(null): random entry day / shuffled filter."""
    p = np.array([r["gross"] - r["cost"] for r in trades]); n = len(p)
    boot = (RNG.choice(p - p.mean(), (5000, n)).mean(1) >= p.mean()).mean()
    if cfg.get("filt") is not None:
        pool = run_trades(M, {**cfg, "filt": None}, max(lo, trades[0]["entry"]), hi, filt)
    elif cfg["exit"] in ("on", "id"): return boot, np.nan
    else:
        h = int(np.median([r["t1"] - r["t0"] for r in trades]))
        cal = {"W": M.weekly, "M": M.monthly, "A": M.exp}[cfg["cal"]]
        ep = np.array([M.pos[E] for E in cal]); first = max(M.pos[trades[0]["entry"]], 25); pool = []
        for t0 in range(first, len(M.days)):
            if M.days[t0] > hi: break
            i = np.searchsorted(ep, t0 + h)
            if i == len(ep): break
            r = trade(M, cfg, t0, cal[i], t0 + h, t0 + h == ep[i])
            if r: pool.append(r)
    q = np.array([r["gross"] - r["cost"] for r in pool])
    null = np.array([RNG.choice(q, n, replace=cfg.get("filt") is None).mean() for _ in range(1000)])
    return boot, (null >= p.mean()).mean()

def configs():
    out = []
    def add(name, fam, cal, kind, x, h, ex, size, side=-1, sym="NIFTY", **kw):
        out.append(dict(name=name, fam=fam, cal=cal, kind=kind, x=x, h=h, exit=ex, size=size, side=side, sym=sym, **kw))
    for ex in ("exp", "e1"):
        add(f"W straddle 4d {ex}", 1, "W", "straddle", 0, 4, ex, "naked")
        add(f"W strangle2 4d {ex}", 1, "W", "strangle", .02, 4, ex, "naked")
        add(f"M straddle 20d {ex}", 1, "M", "straddle", 0, 20, ex, "naked")
        add(f"M strangle4 20d {ex}", 1, "M", "strangle", .04, 20, ex, "naked")
    add("W ironfly w2 4d exp", 2, "W", "fly", 0, 4, "exp", "defined", w=.02)
    add("W ironfly w3 4d exp", 2, "W", "fly", 0, 4, "exp", "defined", w=.03)
    add("W condor s2 w2 4d exp", 2, "W", "condor", .02, 4, "exp", "defined", w=.02)
    add("W condor s2 w2 4d e1", 2, "W", "condor", .02, 4, "e1", "defined", w=.02)
    add("M ironfly w3 20d exp", 2, "M", "fly", 0, 20, "exp", "defined", w=.03)
    add("M ironfly w5 20d exp", 2, "M", "fly", 0, 20, "exp", "defined", w=.05)
    add("M condor s4 w3 20d exp", 2, "M", "condor", .04, 20, "exp", "defined", w=.03)
    add("M condor s4 w3 20d e1", 2, "M", "condor", .04, 20, "e1", "defined", w=.03)
    add("BN M ironfly w5 20d exp", 2, "M", "fly", 0, 20, "exp", "defined", w=.05, sym="BANKNIFTY")
    add("BN M condor s4 w3 20d exp", 2, "M", "condor", .04, 20, "exp", "defined", w=.03, sym="BANKNIFTY")
    add("X-day straddle open", 3, "A", "straddle", 0, 0, "exp", "naked", open=True)
    add("X-day ironfly w2 open", 3, "A", "fly", 0, 0, "exp", "defined", w=.02, open=True)
    add("X-day condor s1 w2 open", 3, "A", "condor", .01, 0, "exp", "defined", w=.02, open=True)
    add("overnight-only straddle", 4, "A", "straddle", 0, 0, "on", "naked")
    add("intraday-only straddle", 4, "A", "straddle", 0, 0, "id", "naked", open=True)
    add("VRP W straddle 4d exp", 5, "W", "straddle", 0, 4, "exp", "naked", filt=True)
    add("VRP M strangle4 20d exp", 5, "M", "strangle", .04, 20, "exp", "naked", filt=True)
    add("VRP W ironfly w2 4d exp", 5, "W", "fly", 0, 4, "exp", "defined", w=.02, filt=True)
    add("VRP M condor s4 w3 exp", 5, "M", "condor", .04, 20, "exp", "defined", w=.03, filt=True)
    add("BUY W straddle 4d exp", 6, "W", "straddle", 0, 4, "exp", "long", side=1)
    add("BUY M straddle 20d exp", 6, "M", "straddle", 0, 20, "exp", "long", side=1)
    add("BUY X-day straddle open", 6, "A", "straddle", 0, 0, "exp", "long", side=1, open=True)
    add("BUY W straddle VIX<RV", 6, "W", "straddle", 0, 4, "exp", "long", side=1, filt=False)
    add("CSP M atm 20d", 7, "M", "naked1", 0, 20, "exp", "cash", cps=("PE",))
    add("CSP M 3%otm 20d", 7, "M", "naked1", .03, 20, "exp", "cash", cps=("PE",))
    add("CC M atm 20d", 7, "M", "naked1", 0, 20, "exp", "cash", cps=("CE",))
    add("CC M 3%otm 20d", 7, "M", "naked1", .03, 20, "exp", "cash", cps=("CE",))
    assert len(out) <= 40
    return out

def load():
    d = pd.read_parquet(f"{ROOT}/v2_idxopt.parquet")
    idx = pd.concat([pd.read_parquet(f"{ROOT}/idx_{y}.parquet", columns=["date", "index", "close"]) for y in range(2012, 2027)])
    idx["u"] = idx["index"].str.upper(); idx["date"] = idx.date.astype("datetime64[ns]")
    def ser(names): return idx[idx.u.isin(names)].drop_duplicates("date").set_index("date").close
    mk = {"NIFTY": Market("NIFTY", d, ser(["NIFTY 50", "CNX NIFTY", "S&P CNX NIFTY"])),
          "BANKNIFTY": Market("BANKNIFTY", d, ser(["NIFTY BANK", "CNX BANK", "BANK NIFTY"]))}
    M = mk["NIFTY"]
    vix = ser(["INDIA VIX"]).reindex(M.days)
    rv = pd.Series(np.log(M.S), M.days).diff().rolling(20).std() * np.sqrt(248) * 100
    filt = (vix - rv).to_numpy()
    nb = pd.concat([pd.read_parquet(f"{ROOT}/cm_{y}.parquet", columns=["date", "symbol", "series", "close"],
                    filters=[("symbol", "==", "NIFTYBEES")]) for y in range(2008, 2027)])
    nb = nb[nb.series == "EQ"].set_index("date").close
    r = nb.pct_change(); r[r < -.5] = (1 + r[r < -.5]) * 10 - 1
    r.index = r.index.astype("datetime64[ns]")
    return mk, filt, r.reindex(M.days).fillna(0)

FMT = ("{name:27s} n={n:4d} gross={gross:+.1%} cost={cost:.1%} pre={pre:+.1%} aft={after:+.1%} x2={x2:+.1%} "
       "DD={dd:.0%} wd={wday:.0%} wm={wmon:.0%} t={t:+.1f} gap={gdn:+.0%}/{gup:+.0%} lots={lots:.1f}")

def main():
    mk, filt, nbr = load()
    lo, start_test, end = pd.Timestamp("2008-01-01"), pd.Timestamp("2022-01-01"), mk["NIFTY"].days[-1]
    cfgs = configs(); tr = {}
    print(f"=== TRAIN (entry <= 2021), {len(cfgs)} configs; % are per year on Rs 21L ===")
    for c in cfgs:
        M = mk[c["sym"]]; t = run_trades(M, c, lo, SPLIT, filt); st = stats(M, t, lo, SPLIT)
        tr[c["name"]] = st
        if st: print(FMT.format(name=c["name"], **st), flush=True)
        else: print(c["name"], "no trades")
    def score(c):
        s = tr[c["name"]]
        if not s or s["n"] < 30 or s["x2"] <= 0 or s["after"] <= 0 or min(s["gdn"], s["gup"]) < -.5: return -9
        return s["after"] / max(s["dd"], .01)
    f2 = max((c for c in cfgs if c["fam"] == 2), key=score)
    anyc = max((c for c in cfgs if c is not f2 and c["fam"] != 4), key=score)
    print(f"\nFROZEN family-2: {f2['name']} (score {score(f2):.2f}); any-family: {anyc['name']} (score {score(anyc):.2f})")
    for i, c in enumerate((f2, anyc)):
        M = mk[c["sym"]]
        print(f"\n=== {c['name']} ===")
        for lab, a, b in (("TRAIN", lo, SPLIT), ("TEST", start_test, end)):
            t = run_trades(M, c, a, b, filt); st = stats(M, t, a, b)
            boot, null = luck(M, c, t, a, b, filt)
            print(lab, FMT.format(name="", **st), f"win={st['win']:.0%} worst_trade={st['wtr']:+.0%} p_boot={boot:.3f} p_null={null:.3f}")
        allt = run_trades(M, c, lo, end, filt); s = series(M, allt, lo, end)
        s = s[allt[0]["entry"]:]
        for g in (-.10, .07):
            w = min(allt, key=lambda r: r["gap"][g])
            print(f"stress gap {g:+.0%}: Rs {w['gap'][g]:,.0f} ({w['gap'][g]/C:+.0%}) entry {w['entry'].date()} lots {w['lots']:.1f}")
        print(f"Mar-2020 Rs {s.get('2020-03', pd.Series(dtype=float)).sum():,.0f} "
              f"(worst day {s.get('2020-03', pd.Series(dtype=float)).min():,.0f}); 4-Jun-2024 Rs {s.get(pd.Timestamp('2024-06-04'), 0):,.0f}")
        print("yearly pre-tax Rs k:", (s.groupby(s.index.year).sum() / 1e3).round(0).astype(int).to_dict())
        if c["cal"] in "WA":
            t = run_trades(M, c, pd.Timestamp("2024-11-20"), end, filt); st = stats(M, t, pd.Timestamp("2024-11-20"), end)
            print("since Nov-2024:", FMT.format(name="", **st))
        if c["fam"] == 7:
            r = nbr[s.index] * C * ("CC" in c["name"])
            tot = s + r; eq = C + tot.cumsum()
            print(f"package pre-tax/yr {tot.sum()/len(tot)*248/C:+.1%} DD {((eq.cummax()-eq)/C).max():.0%}")
        s.rename("pnl").round(0).rename_axis("date").to_csv("daily.csv" if i == 0 else "daily_any.csv")
    # weekly diagnostic (not used for selection): best-TRAIN weekly winged config, since the SEBI changes
    if f2["cal"] != "W" and anyc["cal"] != "W":
        c = max((c for c in cfgs if c["fam"] == 2 and c["cal"] == "W"), key=lambda c: tr[c["name"]]["after"])
        a = pd.Timestamp("2024-11-20"); t = run_trades(mk["NIFTY"], c, a, end, filt)
        print(f"\nDIAGNOSTIC since Nov-2024 {c['name']}:", FMT.format(name="", **stats(mk["NIFTY"], t, a, end)))
    for lab, a, b in (("TRAIN", lo, SPLIT), ("TEST", start_test, end)):
        r = nbr[a:b]; eq = (1 + r).cumprod()
        print(f"NIFTYBEES {lab}: CAGR {eq.iloc[-1]**(248/len(r))-1:+.1%} maxDD {(1-eq/eq.cummax()).max():.0%} worst day {r.min():.1%}")

if __name__ == "__main__":
    main()
