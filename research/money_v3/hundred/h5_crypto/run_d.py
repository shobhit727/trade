"""C06 OI shocks, C07 long/short ratios, C08 liquidation cascades (metrics), then cross-family combinations."""
import sys, warnings, gc; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from lib import *
from combo import subsets
do = sys.argv[1:] or "C06 C07 C08".split()
COLS = {"oi": "sum_open_interest", "ttc": "count_toptrader_long_short_ratio", "ttp": "sum_toptrader_long_short_ratio",
        "lsr": "count_long_short_ratio", "tkr": "sum_taker_long_short_vol_ratio"}

def metrics_panel(p):
    M = {k: np.full((len(p.t), len(p.syms)), np.nan, np.float32) for k in COLS}
    for f in (X / "metrics").glob("*.parquet"):
        if f.stem not in p.j: continue
        d = pd.read_parquet(f).drop_duplicates("ts").set_index("ts")
        g = d.resample(f"{p.step}h").last().reindex(p.t)
        for k, c in COLS.items(): M[k][:, p.j[f.stem]] = g[c].to_numpy()
    for k in M:
        M[k] = p.lag(np.where(M[k] > 0, M[k], np.nan))
    print("metrics coverage (symbols with data):", int(np.isfinite(M["oi"]).any(0).sum()), flush=True)
    return M

p = Panel(4, top=50)
C1 = p.lag(p.C); r1 = C1 / p.lag(C1) - 1
vol = roll(r1, 180, "std", 60)
M = metrics_panel(p)
ok = lambda u: (p.rank <= u) & p.live
def ts_book(sigpm, u, h):
    W = np.where(ok(u), sigpm, 0).astype(np.float32); W = smooth(W, h)
    return W / np.maximum(np.abs(W).sum(1, keepdims=True), 10)

if "C06" in do:
    V = {}
    for k in (1, 6, 18, 42):
        doi = M["oi"] / p.lag(M["oi"], k) - 1; ret = C1 / p.lag(C1, k) - 1
        zoi = doi / roll(doi, 180, "std", 60)
        for h in (1, 6, 18, 42):
            for u in (30, 50):
                for sg, nm in ((1, "follow"), (-1, "fade")):
                    for z in (1.5, 3.0):
                        V[f"ts_{nm}k{k}z{z}h{h}u{u}"] = lambda zoi=zoi, ret=ret, z=z, u=u, h=h, sg=sg: ts_book(np.where(zoi > z, sg * np.sign(ret), 0), u, h)
                    V[f"xs_{nm}k{k}h{h}u{u}"] = lambda doi=doi, ret=ret, u=u, h=h, sg=sg: xs(sg * doi * np.sign(ret), ok(u), 0.2, h)
                V[f"xsoi_k{k}h{h}u{u}"] = lambda doi=doi, u=u, h=h: xs(-doi, ok(u), 0.2, h)
    select(p, "C06", V, "ts_fadek6z3.0h6u50")

if "C07" in do:
    V = {}
    for k in ("ttc", "ttp", "lsr", "tkr"):
        x = np.log(M[k])
        for sm in (1, 6, 42):
            s = roll(x, sm, "mean", 1)
            z = (s - roll(s, 180, "mean", 60)) / roll(s, 180, "std", 60)
            for u in (30, 50):
                for h in (6, 18, 42):
                    for sg, nm in ((-1, "fade"), (1, "follow")):
                        V[f"xs{k}_{nm}s{sm}u{u}h{h}"] = lambda s=s, u=u, h=h, sg=sg: xs(sg * s, ok(u), 0.2, h)
                        V[f"xz{k}_{nm}s{sm}u{u}h{h}"] = lambda z=z, u=u, h=h, sg=sg: xs(sg * z, ok(u), 0.2, h)
                        V[f"ts{k}_{nm}s{sm}u{u}h{h}"] = lambda z=z, u=u, h=h, sg=sg: ts_book(np.where(z > 2.5, sg, np.where(z < -2.5, -sg, 0)), u, h)
    select(p, "C07", V, "xslsr_fades6u50h18")

if "C08" in do:
    V = {}
    for k in (1, 3, 6):
        ret = C1 / p.lag(C1, k) - 1; doi = M["oi"] / p.lag(M["oi"], k) - 1; zr = ret / (vol * np.sqrt(k))
        for z in (2.0, 3.0, 5.0):
            for oi in (None, -0.03, -0.08, -0.15):
                for h in (1, 3, 6, 18, 42):
                    for nm in ("buydip", "sellrip", "both"):
                        def fn(zr=zr, doi=doi, z=z, oi=oi, h=h, nm=nm):
                            c = (np.abs(zr) > z) & (True if oi is None else (doi < oi))
                            sig = np.where(c & (zr < 0), 1.0, 0) if nm == "buydip" else np.where(c & (zr > 0), -1.0, 0) if nm == "sellrip" else np.where(c, -np.sign(zr), 0)
                            return ts_book(np.nan_to_num(sig).astype(np.float32), 50, h)
                        V[f"{nm}k{k}z{z}oi{oi}h{h}"] = fn
    select(p, "C08", V, "buydipk1z3.0oi-0.08h6", note="next 4h bar open entry; v3 saw the no-OI version")
