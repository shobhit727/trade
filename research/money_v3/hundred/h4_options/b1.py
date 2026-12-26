import sys
from research.money_v3.hundred.h4_options.common import *
SY = {"all": ALL, "nf": ["NIFTY"], "bn": ["BANKNIFTY"]}; OF = [(3, 2), (4, 3), (1,), (5,)]
def grid(*a): return itertools.product(*a)
def sh(k): return strangle(k)
which = sys.argv[1]
print("baseline strangle 1.5 (3,2) all:", fmt(base(ALL, (3, 2), 0)), "|| test", fmt(base(ALL, (3, 2), 1)))
if which == "h01":
    idea("h01", [V(f"k{k} f{t} q{q} {o} {s} x{x}", sh(k) + [(t, "CE", k, q), (t, "PE", k, q)], SY[s], o, x) for k, t, q, o, s, x in grid((.5, 1, 1.5), (1, 2), (1, .5), OF, SY, ("exp", 1)) if not (x == 1 and 1 in o)])
if which == "h02":
    idea("h02", [V(f"k{k} w{w} f{t} q{q} {o} {s}", sh(k) + [(t, "CE", w, q), (t, "PE", w, q)], SY[s], o) for k, w, t, q, o, s in grid((.5, 1, 1.5), (2, 3, 4), (1, 2), (1, 2), OF, SY) if w > k])
if which == "h03":
    idea("h03", [V(f"k{k} w{w} m{t} q{q} {o} {s} {side}", sh(k) + [(t, cp, w, q) for cp in (["CE", "PE"] if side == "both" else ["PE"])], SY[s], o) for k, w, t, q, o, s, side in grid((1, 1.5, 2), (3, 5, 7), (2, 3), (1, 2), OF[:3], SY, ("both", "put"))])
if which in ("h04", "h05", "h06"):
    def ratio(typ, a, b, n):
        R_ = lambda cp: [(0, cp, a, +1), (0, cp, b, -n)]        # buy 1 near money, sell n further
        B_ = lambda cp: [(0, cp, a, -1), (0, cp, b, +n)]        # back ratio
        f = R_ if typ[0] == "r" else B_
        return f("PE") if typ[1:] == "p" else f("CE") if typ[1:] == "c" else f("PE") + f("CE")
    if which == "h04": idea("h04", [V(f"{t} {a}/{b}x{n} {o} {s}", ratio(t, a, b, n), SY[s], o) for t, (a, b), n, o, s in grid(("rp", "rc", "rb", "bp", "bc", "bb"), ((0, 1), (.5, 1.5), (1, 2), (1, 2.5), (.5, 2)), (2, 3), OF, SY)])
    def bwb(cp, a, b, c): return [(0, cp, a, 1), (0, cp, b, -2), (0, cp, c, 1)]
    if which == "h05": idea("h05", [V(f"{cp} {a}/{b}/{c} {o} {s} x{x}", (bwb("PE", a, b, c) + bwb("CE", a, b, c)) if cp == "B" else bwb(cp, a, b, c), SY[s], o, x) for cp, (a, b, c), o, s, x in grid(("PE", "CE", "B"), ((0, .75, 2), (0, 1, 3), (.5, 1.5, 3.5), (.5, 1.5, 4.5), (1, 2, 4), (0, 1, 2.5)), OF, SY, ("exp", 1)) if not (x == 1 and 1 in o)])
    cheap = lambda th: (lambda s, d0, e: vpct[d0 - 1] < th)
    if which == "h06": idea("h06", [V(f"k{k} w{w} {o} {s}", sh(k) + [(0, "CE", w, q), (0, "PE", w, q)], SY[s], o) for k, w, q, o, s in grid((.5, 1, 1.5), (2.5, 3.5, 5), (1,), OF + [(8,), (10,)], SY) if w > k] +
         [V(f"k{k} w{w} vp<{th} else naked {o} {s}", sh(k) + [(0, "CE", w, 1), (0, "PE", w, 1)], SY[s], o, "exp", cheap(th)) for k, w, th, o, s in grid((1, 1.5), (2.5, 3.5, 5), (.3, .6), OF, SY)])
