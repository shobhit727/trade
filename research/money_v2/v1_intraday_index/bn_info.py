"""Informational only, run AFTER the NIFTY freeze: 9 BANKNIFTY configs on TRAIN (31 + 9 = 40). Changes nothing."""
import numpy as np, run as r
days0 = r.days
r.days, r.O, r.H, r.L, r.C = r.load("BANKNIFTY"); assert np.array_equal(days0, r.days)
r.prevC = np.r_[np.nan, r.C[:-1, -1]]
for n in ["orb30", "mom_to1430_1431", "gap_follow_.5", "gap_fade_.25", "mr30_1.5", "on_long", "intra_short", "vb_1.0_30", "vb_1.2_30"]:
    t = r.CONFIGS[n][1](); k = r.TRAIN[t.xd.values]; p = r.daily(t); s = r.stats(p, r.TRAIN)
    print(f"{n:16s} trades {k.sum():4d} gross_bps {1e4*(t.dir*(t.xp/t.ep-1))[k].mean():6.2f} net Rs/yr {s['rs_yr']:9.0f} t {s['t']:.2f}")
