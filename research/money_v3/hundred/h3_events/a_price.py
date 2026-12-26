"""Price/derivative-only ideas: E08 E11 E12 E13 E14 E16 E17 E18 E19."""
import itertools, sys, numpy as np, pandas as pd
from lib import *
import warnings; warnings.filterwarnings("ignore")
W = set(sys.argv[1:])
def shift(a, k):
    out = np.zeros_like(a); 
    if k >= 0: out[k:] = a[:T - k]
    else: out[:k] = a[-k:]
    return out
def run(i): return not W or i in W

if run("E08"):
    f = fo_members(); add = f & ~shift(f, 1); rem = ~f & shift(f, 1); add[:600] = rem[:600] = False
    V = {}
    for (nm, mk), side, off, h in itertools.product((("add", add), ("rem", rem)), (1, -1), (0, 1, 5, 20), (1, 5, 10, 20, 40, 60)):
        V[f"{nm} side{side} off{off} h{h}"] = (mask_events(shift(mk, off), side), h, "o")
    evaluate("E08", V, "2008-03-01", min_tr=40, note="F&O entry seen from first bhavcopy day, so no pre-effective leg")
if run("E11"):
    have = ~np.isnan(CL); first = np.where(have.any(0), have.argmax(0), -1)
    V = {}
    for off, h, side, c in itertools.product((0, 1, 4, 18, 25, 29, 33, 55, 62, 85, 90, 120, 170, 250), (1, 5, 10, 20, 60, 250), (1, -1), ("all", "up", "down")):
        t, s = first + off, np.arange(N)
        k = (first > 60) & (t < T - 1)
        t, s = t[k], s[k]; f = first[s]
        perf = CF[t, s] / CF[f, s] - 1 if off > 0 else CL[f, s] / O[f, s] - 1
        if c != "all": k = perf > 0 if c == "up" else perf < 0; t, s = t[k], s[k]
        # young names lack 10d of value history: use available value for liquidity
        V[f"off{off} h{h} side{side} {c}"] = ((t, s, np.full(len(t), side), VAL[t, s]), h, "o")
    v10 = pd.DataFrame(VAL).rolling(20, min_periods=1).median().to_numpy()
    import lib; old = (lib.ADV.copy(), lib.LIQ.copy())
    young = np.arange(T)[:, None] < first[None, :] + 12
    lib.ADV[young] = v10[young]; lib.LIQ[young] = ((v10 >= 2e7) & (RAW >= 20))[young]
    evaluate("E11", V, "2006-06-01", note="listing = first day in panel; intraday shorts only unless F&O")
    lib.ADV[:], lib.LIQ[:] = old
up = (R1 > .048) & (np.abs(CL - H) < 1e-3 * CL); dn = (R1 < -.048) & (np.abs(CL - L) < 1e-3 * CL)
if run("E12"):
    V = {}
    for (nm, mk), side, h, ent, band, fresh, vf in itertools.product((("uc", up), ("lc", dn)), (1, -1), (1, 3, 5, 10, 20), "oc", (.048, .098, .195), (0, 1), (0, 1)):
        x = mk & (np.abs(R1) > band)
        if fresh: x = x & ~shift(mk, 1)
        if vf: x = x & (VAL > 3 * ADV)
        V[f"{nm} side{side} h{h} {ent} band{band} fresh{fresh} vol{vf}"] = (mask_events(x, side), h, ent)
    evaluate("E12", V, note="close=high/low proxy for circuit; open entry skips locked names only partially")
if run("E13"):
    hi252 = pd.DataFrame(CF).rolling(250, min_periods=200).max().to_numpy()
    newhi = (CL >= hi252) & ~np.isnan(CL); nh_f = newhi & (pd.DataFrame(newhi).rolling(60, min_periods=1).sum().to_numpy() == 1)
    V = {}
    for fresh, vm, h, liq, scr in itertools.product((0, 1), (0, 2, 4, 8), (5, 20, 60, 120), (2e7, 2e8), ("vol", "mom", "adv")):
        x = (nh_f if fresh else newhi) & (ADV >= liq)
        if vm: x &= VAL > vm * ADV
        sc = VAL / ADV if scr == "vol" else (R1 if scr == "mom" else ADV)
        V[f"fresh{fresh} vol{vm} h{h} liq{liq:.0e} rank-{scr}"] = (mask_events(x, 1, sc), h, "o")
    evaluate("E13", V)
if run("E14"):
    b = BE & ~np.isnan(CL); enter = b & ~shift(b, 1) & ~shift(shift(b, 1), 1); leave = ~b & shift(b, 1) & ~np.isnan(CL)
    V = {}
    for (nm, mk), side, off, h in itertools.product((("to_BE", enter), ("to_EQ", leave)), (1, -1), (0, 1, 5, 10, 20), (1, 5, 10, 20, 60)):
        V[f"{nm} side{side} off{off} h{h}"] = (mask_events(shift(mk, off), side), h, "o")
    evaluate("E14", V, note="surveillance proxy = move to/from trade-to-trade (BE) series; ASM history not served")
if run("E17"):
    # per-stock overnight (close->next open) history; buy close t, sell open t+1 (and intraday reverse)
    with np.errstate(invalid="ignore"): ID = CL / O - 1
    on = np.clip(np.nan_to_num(GAP), -.2, .2); ID = np.clip(np.nan_to_num(ID), -.2, .2)
    nxt = np.zeros_like(on); nxt[:-1] = on[1:]
    lo = 250; split = lo + int(.75 * (T - lo)); res = []; store = {}
    Z = {}
    for w in (20, 60, 120, 250):
        a = pd.DataFrame(on).rolling(w).mean().to_numpy(); bb = pd.DataFrame(ID).rolling(w).mean().to_numpy(); sd = pd.DataFrame(on).rolling(w).std().to_numpy()
        Z[f"on{w}"] = a; Z[f"onSharpe{w}"] = a / sd; Z[f"tug{w}"] = a - bb
    Z["day_ret"] = R1; Z["day_rev"] = -R1; Z["vol_spike"] = VAL / ADV; Z["closehi"] = (CL - L) / (H - L + 1e-9); Z["closelo"] = -Z["closehi"]
    liqs = {"2e8": ADV >= 2e8, "1e9": ADV >= 1e9, "fo": fo_members()}
    def series(z, lq, n, mode):
        sc = np.where(LIQ & liqs[lq], np.nan_to_num(z, nan=-np.inf), -np.inf)
        idx = np.argpartition(-sc, n, axis=1)[:, :n]; good = np.take_along_axis(sc, idx, 1) > -np.inf
        cols = idx
        if mode == "overnight":       # buy close t sell open t+1: pnl booked t+1
            r = np.take_along_axis(nxt, cols, 1); cost = (.00119 + .00104 + .0001 + .001); tax = .208
        elif mode == "intraday_short":  # pick after close t, short open t+1 cover close t+1
            r = np.zeros((T, n)); r[:-1] = -np.take_along_axis(ID[1:], cols[:-1], 1); cost = .00036 + .001; tax = .312
        else:
            r = np.zeros((T, n)); r[:-1] = np.take_along_axis(ID[1:], cols[:-1], 1); cost = .00036 + .001; tax = .312
        size = np.where(good, np.minimum(C / n, .01 * np.nan_to_num(np.take_along_axis(ADV, cols, 1))), 0)
        p = (size * (r - cost)).sum(1); p2 = (size * (r - 2 * cost)).sum(1); p = np.concatenate([[0], p[:-1]]); p2 = np.concatenate([[0], p2[:-1]])
        return p, p2, size.sum(1), tax
    best = None; nv = 0
    for (zn, z), lq, n, mode in itertools.product(Z.items(), liqs, (5, 10, 25), ("overnight", "intraday_short", "intraday_long")):
        nv += 1; p, p2, g, tax = series(z, lq, n, mode); tt, yr, sh = stats(p, lo, split)
        if best is None or sh > best[0]: best = (sh, f"{zn} {lq} n{n} {mode}", p, p2, g, tax, tt, yr)
    sh, nm, p, p2, g, tax, tt, yr = best
    finish("E17", nm, p, p2, g, lo, split, T, tax, nv, tt, sh, yr, note="close/open prints are auction-ish prices; 5bps slip/side")
    g0 = np.nanmean(np.where(liqs["1e9"] & LIQ, nxt, np.nan)[split:]) * 1e4
    print("E17 raw overnight mean bps (ADV>1e9, test):", round(g0, 1))
if run("E18"):
    atr = pd.DataFrame(np.abs(np.nan_to_num(R1))).rolling(20).mean().to_numpy(); atr = shift(atr, 1)
    # gap known at open t; fill at open + 10bps extra slip (cannot use the open print that reveals the gap)
    lo = 250; split = lo + int(.75 * (T - lo)); best = None; nv = 0
    ID = np.clip(np.nan_to_num(CL / O - 1), -.2, .2); liqs = {"2e8": shift(ADV, 1) >= 2e8, "1e9": shift(ADV, 1) >= 1e9, "fo": shift(fo_members(), 1)}
    ma = shift(pd.DataFrame(CF).rolling(100).mean().to_numpy(), 1)
    for th, sgn, direc, lq, n, trend in itertools.product((.01, .02, .03, .05, .08, -1.5, -2.5, -4), (1, -1), ("fade", "follow"), liqs, (3, 10), ("any", "up", "down")):
        nv += 1
        g_ = np.nan_to_num(GAP); x = g_ * sgn > (th if th > 0 else -th * atr)
        x &= liqs[lq] & (RAW >= 20)
        d = -sgn if direc == "fade" else sgn
        x &= ~BE & ~(OPENU if d > 0 else OPEND)
        if trend != "any": x &= (shift(CF, 1) > ma) if trend == "up" else (shift(CF, 1) < ma)
        sc = np.where(x, np.abs(g_), -1); idx = np.argpartition(-sc, n, axis=1)[:, :n]
        good = np.take_along_axis(sc, idx, 1) > 0
        size = np.where(good, np.minimum(C / n, .01 * np.nan_to_num(np.take_along_axis(shift(ADV, 1), idx, 1))), 0)
        nxo = np.vstack([O[1:], O[-1:]]) * (.98 if d > 0 else 1.02)
        trap = (LOCKD if d > 0 else LOCKU) & ~np.isnan(nxo)
        with np.errstate(invalid="ignore"): rr = np.where(trap, np.clip(np.nan_to_num(nxo / O - 1), -.4, .4), ID)
        r = d * np.take_along_axis(rr, idx, 1); cost = .00036 + .002
        p = (size * (r - cost)).sum(1); tt, yr, sh = stats(p, lo, split)
        if best is None or sh > best[0]: best = (sh, f"gap{th} sign{sgn} {direc} {lq} n{n} {trend}", p, (size * (r - 2 * cost)).sum(1), size.sum(1), tt, yr)
    sh, nm, p, p2, g, tt, yr = best
    finish("E18", nm, p, p2, g, lo, split, T, .312, nv, tt, sh, yr, note="entry at daily open print +20bps RT slip: optimistic, needs 1-min check")
if run("E19"):
    PR = [p.split("/") for p in ("TATAMOTORS/TATAMTRDVR JISLJALEQS/JISLDVREQS GUJNRECOKE/GUJNREDVR FEL/FELDVR BAJAJHLDNG/BAJAJ-AUTO BAJAJHLDNG/BAJAJFINSV MAHSCOOTER/BAJAJHLDNG "
          "TATAINVEST/TCS GRASIM/ULTRACEMCO PILANIINVS/GRASIM KALYANIINVEST/BHARATFORG SUNDARMHLD/SUNDARMFIN JSWHL/JSWSTEEL HDFC/HDFCBANK IDFC/IDFCFIRSTB "
          "EQUITAS/EQUITASBNK UJJIVAN/UJJIVANSFB GODREJIND/GODREJCP GODREJIND/GODREJPROP EIHOTEL/EIHAHOTELS JSL/JSLHISAR MAXIND/MFSL CHOLAHLDNG/CHOLAFIN "
          "APLAPOLLO/APOLLOTUBE VEDL/HINDZINC ABCAPITAL/ADITYABIRL M&M/TECHM SBIN/SBILIFE ICICIBANK/ICICIGI RELIANCE/RIIL SRF/KAMAHOLD CIEINDIA/MAHSCOOTER NAVA/NAVINFLUOR").split()]
    PR = [(si[a], si[b]) for a, b in PR if a in si and b in si]
    print("pairs present", len(PR))
    V = {}; lr = {(a, b): pd.Series(np.log(CL[:, a] / CL[:, b]), index=range(T)) for a, b in PR}
    for w, z0, h, mode in itertools.product((20, 60, 120), (1.0, 2.0, 3.0), (1, 5, 10, 20, 40), ("both", "longleg")):
        ts, ss, sd, sc = [], [], [], []
        for (a, b), x in lr.items():
            z = ((x - x.rolling(w, min_periods=w // 2).mean()) / x.rolling(w, min_periods=w // 2).std()).to_numpy()
            for sg in (1, -1):
                hit = np.nonzero(sg * np.nan_to_num(z) > z0)[0]; last = -10 ** 6
                for d in hit:
                    if d - last < h: continue
                    last = d
                    cheap, rich = (b, a) if sg > 0 else (a, b)
                    for stk, sid in ((cheap, 1), (rich, -1)):
                        if mode == "longleg" and sid < 0: continue
                        ts.append(d); ss.append(stk); sd.append(sid); sc.append(abs(z[d]))
        V[f"w{w} z{z0} h{h} {mode}"] = ((np.array(ts), np.array(ss), np.array(sd), np.array(sc)), h, "o")
    evaluate("E19", V, note="share classes + holdco/subsidiary list; short leg only when in F&O", min_tr=40)
