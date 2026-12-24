"""h07, h10-h14, h16 (engine structures)."""
import sys
from research.money_v3.hundred.h4_options.common import *
SY = {"all": ALL, "nf": ["NIFTY"], "bn": ["BANKNIFTY"]}; OF = [(3, 2), (4, 3), (1,), (5,)]; P = itertools.product
def iv_(s, e, d):
    f = fwd(s, e, d); return f[2] if f else None
def term(s, d0, e):
    e2 = nxt_exp(s, e)
    if e2 is None: return None
    a, b = iv_(s, e, d0 - 1), iv_(s, e2, d0 - 1)
    return a / b if a and b else None
RV = {s: {w: pd.Series(np.log(spot[s])).diff().rolling(w).std().values * 250 ** .5 for w in (10, 20)} for s in SYMS}
def rich(s, d0, e, w=20):
    a = iv_(s, e, d0 - 1); r = RV[s][w][d0 - 1]
    return a / r if a and r > 0 else None
def monthly_puts(syms, dist, q, minus=True):
    """one long put (and optionally call) in each monthly expiry, bought the day after the previous one expires"""
    T = []
    for s in syms:
        M = MONTHLY[s]
        for p, e in zip(M[:-1], M[1:]):
            d0 = p + 1
            if d0 >= D or (s == "NIFTY" and days[d0] < pd.Timestamp("2019-02-11")): continue
            f = fwd(s, e, d0)
            if not f: continue
            legs = []
            for cp, sg in (("PE", -1), ("CE", 1)) if not minus else (("PE", -1),):
                K = strike(s, e, d0, cp, f[0] * (1 + sg * dist))
                if K: legs.append((e, cp, K, q))
            if legs: T.append((s, d0, e, legs))
    return T
S_ = strangle
def h07():
    v = []
    for k, dist, q, o, s, both in P((1, 1.5, 2), (.03, .05, .07), (1, 2, 3), OF[:3], SY, (True, False)):
        v.append((f"weekly k{k} {o} {s} + monthly {'put' if both else 'both'} {dist} q{q}", dict(syms=SY[s], offs=o, trades=lambda k=k, o=o, s=s, dist=dist, q=q, both=both: build(S_(k), SY[s], o) + monthly_puts(SY[s], dist, q, both))))
    idea("h07", v)
def h10():
    v = []
    for k, o, win, mode, w in P((1, 1.5, 2), (3, 2, 1), (10, 20), ("rich", "cheap", "pair"), (None, 3.5)):
        def trades(k=k, o=o, win=win, mode=mode, w=w):
            legs = strangle(k) + ([(0, "CE", w, 1), (0, "PE", w, 1)] if w else [])
            T = build(legs, ALL, (o,)); week = {}
            for t in T:
                s, d0, d1, _ = t; r = rich(s, d0, d1, win)
                if r: week.setdefault(days[d1].isocalendar()[:2], []).append((r, t))
            out = []
            for z in week.values():
                if len(z) < 2: continue
                z.sort(key=lambda a: a[0])
                if mode == "rich": out.append(z[-1][1])
                elif mode == "cheap": out.append(z[0][1])
                else:
                    a, b = z[-1][1], z[0][1]
                    out += [a, (b[0], b[1], b[2], [(e, cp, K, -q) for e, cp, K, q in b[3]])]
            return out
        v.append((f"{mode} k{k} E-{o} rv{win} w{w}", dict(trades=trades, syms=ALL, offs=(o,))))
    idea("h10", v)
def h11():
    v = []
    for k, th, o, s, st, side in P((1, 1.5, 2), (.9, 1.0, 1.1, 1.2), OF[:3], SY, ("strangle", "calendar", "calwide"), (1, -1)):
        legs = strangle(k) + ([(1, "CE", k, 1), (1, "PE", k, 1)] if st == "calendar" else [(1, "CE", k + 1, 1), (1, "PE", k + 1, 1)] if st == "calwide" else [])
        when = lambda sym, d0, e, th=th, side=side: (lambda r: r is not None and (r > th if side == 1 else r < th))(term(sym, d0, e))
        v.append(V(f"{st} k{k} term{'>' if side == 1 else '<'}{th} {o} {s}", legs, SY[s], o, "exp", when))
    idea("h11", v)
def h12():
    v = []
    for a, b, h, o, s, w in P((.5, 1, 1.5, 2), (.5, 1, 1.5, 2), (0, .25, .4, .6), OF[:3], SY, (1, 2)):
        legs = [(0, "PE", a, -1), (0, "CE", b, 1 / w)]
        if h: legs += [(0, "CE", 0, -h), (0, "PE", 0, h)]           # synthetic short future
        v.append(V(f"put {a} call {b}/{w} hedge {h} {o} {s}", legs, SY[s], o))
    idea("h12", v)
EV = ["2016-02-29", "2016-11-09", "2017-02-01", "2017-03-11", "2018-02-01", "2018-12-11", "2019-02-01", "2019-05-23", "2019-07-05", "2020-02-01", "2020-11-04", "2021-02-01",
      "2022-02-01", "2022-03-10", "2023-02-01", "2023-12-03", "2024-02-01", "2024-06-04", "2024-07-23", "2024-11-06", "2024-11-23", "2025-02-01", "2025-02-08", "2025-11-14", "2026-02-01"]
BIG = sorted({min(di(x), D - 1) for x in EV})
RBI = sorted({di(f"{y}-{m:02d}-06") for y in range(2016, 2027) for m in (2, 4, 6, 8, 10, 12) if pd.Timestamp(f"{y}-{m:02d}-06") <= days[-1]})   # proxy: first week of even months
def h13():
    v = []
    for k, ev_, o, s, st, want in P((.5, 1, 1.5, 2), ("big", "big+rbi"), OF + [(8,)], SY, ("cal", "calwide", "strangle", "condor"), (True, False)):
        E_ = BIG if ev_ == "big" else sorted(BIG + RBI)
        legs = strangle(k) + {"cal": [(1, "CE", k, 1), (1, "PE", k, 1)], "calwide": [(1, "CE", k + 1, 1), (1, "PE", k + 1, 1)], "condor": [(0, "CE", k + 2, 1), (0, "PE", k + 2, 1)], "strangle": []}[st]
        when = lambda sym, d0, e, E_=E_, want=want: any(d0 < x <= e for x in E_) == want
        v.append(V(f"{st} k{k} {ev_} {'in' if want else 'out'} {o} {s}", legs, SY[s], o, "exp", when))
    idea("h13", v)
def h14():
    v = []
    for k, kind, th, hold, s, k0 in P((0, .5, 1, 2), ("vp", "rich", "term"), (0, 1, 2), (1, 2, 3, 5), SY, (3, 5, 8, 10)):
        if hold > k0: continue
        x = {"vp": (.15, .3, .5), "rich": (.8, 1.0, 1.2), "term": (.85, .95, 1.05)}[kind][th]
        def when(sym, d0, e, kind=kind, x=x):
            r = vpct[d0 - 1] if kind == "vp" else rich(sym, d0, e) if kind == "rich" else term(sym, d0, e)
            return r is not None and r < x
        ex = "exp" if hold == k0 else k0 - hold
        legs = [(0, "CE", k, 1), (0, "PE", k, 1)]
        v.append((f"long k{k} {kind}<{x} E-{k0} hold{hold} {s}", dict(syms=SY[s], offs=(3, 2), trades=lambda legs=legs, s=s, k0=k0, ex=ex, when=when: build(legs, SY[s], (k0,), ex, when))))
    idea("h14", v)
def h16():
    v = []
    for k, o, s, th, w, ten in P((0, .5, 1, 1.5, 2, 3), OF + [(10,)], SY, (0, .3, .6), (None, 2, 4), (0, 2)):
        legs = [(ten, "PE", k, -1)] + ([(ten, "PE", k + w, 1)] if w else [])
        if ten == 2 and o not in OF[:2]: continue
        v.append(V(f"put k{k} w{w} ten{ten} vp>{th} {o} {s}", legs, SY[s], o, "exp", (lambda sym, d0, e, th=th: vpct[d0 - 1] >= th) if th else None))
    idea("h16", v)
for a in sys.argv[1:]: globals()[a]()
