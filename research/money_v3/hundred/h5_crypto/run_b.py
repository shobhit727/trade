"""Event ideas on the 1h panel: C12 new-listing shorts, C13 delisting announcements; C04 cash-and-carry, C05 quarterly basis, C19 INR/cross-exchange."""
import sys, re, warnings; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from lib import *

do = sys.argv[1:] or "C12 C13 C04 C05 C19".split()
days = pd.date_range(T0, TEND, freq="D", inclusive="left")
N = len(TIMES)

from run_b_eval import evaluate

if any(x in do for x in ("C12", "C13")):
    O, H, C, F, qv = (raw(k) for k in ("O", "H", "C", "F", "qv"))
    tf = tradfi_mask()
    Cf = pd.DataFrame(C).ffill().to_numpy(np.float32)
    jb, je = SYMS.index("BTCUSDT"), SYMS.index("ETHUSDT")
    def trade(j, e, hold, stop, side, hedge, size, stress=False):
        """enter at open of hour e. side=-1 short. returns (hours, pnl array, cost)."""
        end = min(e + hold, N - 1)
        liv = np.flatnonzero(np.isfinite(O[e:end + 1, j]))
        if not len(liv) or liv[0] != 0: return None
        cs = 13.9e-4 * (2 if stress else 1)
        entry = O[e, j]
        dead = None
        if not np.isfinite(O[e:end + 1, j]).all():   # halted/delisted while held: leave at last close, 2% adverse
            dead = e + int(np.argmin(np.isfinite(O[e:end + 1, j])))
            end = dead
        px = np.where(np.isfinite(O[e:end + 1, j]), O[e:end + 1, j], Cf[e:end + 1, j]).astype(float)
        xi = len(px) - 1
        if dead is not None: px[xi] *= 1 - 0.02 * side
        if stop is not None:
            adverse = H[e:e + xi, j] if side < 0 else None
            if side < 0:
                hit = np.flatnonzero(adverse >= entry * (1 + stop))
                if len(hit):
                    k = hit[0]; xi = k + 1
                    px = px[:xi + 1].copy()
                    px[xi] = H[e + k, j] if stress else max(entry * (1 + stop), O[e + k, j]) * 1.01
        px = px[:xi + 1]
        pnl = np.zeros(xi + 1)
        pnl[1:] = side * size * np.diff(px) / entry
        pnl[:-1] += -side * size * F[e:e + xi, j] * px[:-1] / entry
        pnl[0] -= size * cs; pnl[-1] -= size * cs * px[-1] / entry
        cost = size * cs * (1 + px[-1] / entry)
        if hedge is not None:
            h = jb if hedge == "BTC" else je
            hp = pd.Series(Cf[e - 1:e + xi + 1, h]).to_numpy(); ho = O[e:e + xi + 1, h]; ho = np.where(np.isfinite(ho), ho, hp[1:])
            pnl[1:] += -side * size * np.diff(ho) / ho[0]
            pnl[:-1] -= -side * size * F[e:e + xi, h]
            c2 = size * 6.9e-4 * (2 if stress else 1); pnl[0] -= c2; pnl[-1] -= c2; cost += 2 * c2
        return e + np.arange(xi + 1), pnl, cost
    def run(events, hold, stop, side, hedge, size, slots, stress=False):
        acc = np.zeros(N); out = []; ends = []
        for j, e in events:
            ends = [x for x in ends if x > e]
            if len(ends) >= slots: continue
            r = trade(j, e, hold, stop, side, hedge, size, stress)
            if r is None: continue
            h, pnl, cost = r; acc[h] += pnl; ends.append(h[-1])
            out.append((TIMES[h[-1]].normalize(), pnl.sum(), cost, size))
        d = acc[: len(days) * 24].reshape(-1, 24).sum(1)
        return d, pd.DataFrame(out, columns=["day", "pnl", "cost", "notional"])

if "C12" in do:
    REN = {"POLUSDT", "SUSDT", "RENDERUSDT", "SKYUSDT", "AUSDT", "LUNA2USDT", "1000LUNCUSDT", "KAIAUSDT", "GUSDT", "BEAMXUSDT", "DODOXUSDT", "GRAMUSDT"}
    lst = []
    for j, s in enumerate(SYMS):
        i = np.flatnonzero(np.isfinite(O[:, j]))
        if len(i) and i[0] > 24 * 35 and not tf[j] and s not in REN: lst.append((i[0], j))
    lst.sort()
    V = {}
    for dl in (1, 2, 4, 7, 14):
        ev = [(j, i + 24 * dl) for i, j in lst if i + 24 * dl < N - 24]
        for hd in (7, 14, 30, 60, 90):
            for st in (0.3, 0.5, 1.0, None):
                for hg in ("BTC", "ETH", None):
                    V[f"d{dl}h{hd}s{st}{hg}"] = run(ev, 24 * hd, st, -1, hg, 0.025, 20)
    evaluate("C12", V, "d2h60s0.5BTC", note="v3 saw 2024-26; no unused listings exist on this venue")
    q = pd.read_csv(HERE / "variants/C12.csv"); v = q.loc[q.t_tr.idxmax()].v
    m = re.match(r"d(\d+)h(\d+)s([\d.]+|None)(\w+)", v); dl, hd, st, hg = m.groups()
    st = None if st == "None" else float(st); hg = None if hg == "None" else hg
    for nm, lagh, stress in (("lag1d", 24, False), ("stopAtHigh_x2cost", 0, True)):
        d, t = run([(j, i + 24 * int(dl) + lagh) for i, j in lst if i + 24 * int(dl) + lagh < N - 24], 24 * int(hd), st, -1, hg, 0.025, 20, stress)
        s = pd.Series(d, index=days); s = s[s.index >= TEST[0]]
        print("C12 stress", nm, round(s.sum() / (len(s) / 365.25) * CAP), round(tstat(s.to_numpy()), 2), "worst trade", round(t[t.day >= TEST[0]].pnl.min(), 4))

if "C13" in do:
    a = pd.read_csv(X / "delist_announcements.csv")
    base = {re.sub(r"^(1000000|1000|1M)", "", s[:-4]): j for j, s in enumerate(SYMS) if s.endswith("USDT") and not tf[j]}
    ev = {"spot": [], "fut": []}
    for ms, t in zip(a.ms, a.title):
        kind = None
        if re.match(r"Binance Will Delist ", t): kind = "spot"; body = t[len("Binance Will Delist "):].split(" on ")[0]
        elif re.match(r"Binance Futures Will Delist ", t) and "Multiple" not in t and "TradFi" not in t: kind = "fut"; body = t
        if kind is None: continue
        e = int((pd.Timestamp(ms, unit="ms") - T0) // pd.Timedelta("1h")) + 2   # next full hour +1h
        for tok in re.findall(r"[A-Z0-9]{2,}", body):
            tok = re.sub(r"USDT$|USDC$|BUSD$", "", tok); tok = re.sub(r"^(1000000|1000|1M)", "", tok)
            if tok in base and 0 < e < N - 2 and np.isfinite(O[e, base[tok]]): ev[kind].append((base[tok], e))
    print("C13 events", {k: (len(v), sum(TIMES[e] >= TEST[0] for _, e in v)) for k, v in ev.items()})
    ev["all"] = ev["spot"] + ev["fut"]
    for k in ev: ev[k].sort(key=lambda x: x[1])
    V = {}
    for k, l in ev.items():
        for lagh in (0, 4, 24):
            for hd in (1, 4, 12, 24, 72, 168):
                for st in (0.3, None):
                    for side in (-1, 1):
                        for hg in ("BTC", None):
                            V[f"{k}_l{lagh}h{hd}s{st}{'short' if side < 0 else 'long'}{hg}"] = run([(j, e + lagh) for j, e in l if e + lagh < N - 2], hd, st, side, hg, 0.05, 10)
    evaluate("C13", V, "all_l0h24s0.3shortBTC", note="entry >=1h after announcement; titles parsed, 'Multiple' futures notices have no names")

if "C04" in do:
    sp = pd.read_parquet(ROOT / "data/crypto/spot_1d.parquet"); pf = pd.read_parquet(ROOT / "data/crypto/perp_1d.parquet")
    f = pd.read_parquet(ROOT / "data/crypto/funding.parquet"); f["date"] = f.ts_utc.dt.floor("D")
    FD = f.groupby(["date", "symbol"]).rate.sum().unstack()
    def piv(d, c): x = d.pivot_table(index="date", columns="symbol", values=c); x.index = pd.to_datetime(x.index); return x.reindex(days)
    PO, PQ = piv(pf, "open"), piv(pf, "quote_volume"); SO, SQ = piv(sp, "open"), piv(sp, "quote_volume")
    cols = [c for c in PO.columns if c in SO.columns and c not in EXCL]
    # 1000x perps trade against unit spot (returns identical)
    for c in PO.columns:
        b = re.sub(r"^(1000000|1000)", "", c)
        if b != c and b in SO.columns: SO[c] = SO[b]; SQ[c] = SQ[b]; cols.append(c)
    PO, SO, FD = PO[cols], SO[cols], FD.reindex(index=days, columns=cols).fillna(0)
    liq = np.minimum(PQ[cols], SQ[cols]).rolling(30, min_periods=15).median().shift(1)
    ratio = (PO / SO)
    good = (np.abs(ratio / ratio.rolling(30, min_periods=1).median() - 1) < 0.25) | (ratio.isna())   # mapping sanity
    rs = (SO.shift(-1) / SO - 1); rp = (PO.shift(-1) / PO - 1)
    rs, rp = rs.where(good), rp.where(good)
    rs = rs.fillna(0).to_numpy(); rp = rp.fillna(0).to_numpy()
    have = (PO.notna() & SO.notna() & good).to_numpy(); FDn = FD.to_numpy()
    rk = liq.rank(axis=1, ascending=False).to_numpy()
    def carry(look, ent, exr, K, top, lagd=0, cm=1.0):
        sig = FD.rolling(look).mean().shift(1 + lagd).to_numpy() * 365
        n, m = sig.shape; W = np.zeros((n, m)); held = np.zeros(m, bool)
        for i in range(n):
            held &= (sig[i] > ent * exr) & have[i]
            free = K - held.sum()
            if free > 0:
                c = np.flatnonzero((sig[i] > ent) & (rk[i] <= top) & have[i] & ~held)
                held[c[np.argsort(-sig[i, c])][:free]] = True
            W[i, held] = 0.75 / K          # capital = spot + 1/3 margin
        dW = np.abs(np.diff(W, axis=0, prepend=0))
        cost = dW * (15e-4 + 8.9e-4) * cm
        leg_s = W * rs; leg_p = -W * rp + W * FDn
        pnl = leg_s + leg_p - cost
        return W, pnl, leg_s - dW * 15e-4 * cm, leg_p - dW * 8.9e-4 * cm, cost
    V = {}; keep = {}
    for look in (1, 3, 7, 14, 30):
        for ent in (0.05, 0.1, 0.2, 0.3, 0.5, 1.0):
            for exr in (0.0, 0.5):
                for K in (5, 10, 20):
                    for top in (30, 100, 400):
                        v = f"L{look}e{ent}x{exr}K{K}top{top}"; keep[v] = (look, ent, exr, K, top)
                        W, pnl, ls, lp, cost = carry(look, ent, exr, K, top)
                        V[v] = (pnl.sum(1), pd.DataFrame({"day": days, "pnl": pnl.sum(1), "cost": cost.sum(1), "notional": np.abs(np.diff(W, axis=0, prepend=0)).sum(1)}))
    evaluate("C04", V, "L7e0.2x0.5K10top100", note="no-offset column here is per-DAY; per-leg tax printed in log")
    q = pd.read_csv(HERE / "variants/C04.csv"); v = q.loc[q.t_tr.idxmax()].v
    for lagd, cm in ((0, 1), (1, 1), (0, 3)):
        W, pnl, ls, lp, cost = carry(*keep[v], lagd=lagd, cm=cm)
        m = days >= TEST[0]; yrs = m.sum() / 365.25
        # leg level tax: a position = one holding episode per coin per leg
        ch = np.vstack([np.ones((1, W.shape[1]), bool), (W[1:] > 0) != (W[:-1] > 0)]); ep = np.cumsum(ch[m].T.ravel())
        legs = [np.bincount(ep, weights=x[m].T.ravel()) for x in (ls, lp)]
        tax = sum(l[l > 0].sum() for l in legs) * TAX / yrs * CAP
        pre = pnl[m].sum() / yrs * CAP
        print("C04 stress lag", lagd, "cost x", cm, "pre", round(pre), "leg-wise no-offset after tax", round(pre - tax), "worst coin-day", round(float(pnl[m].min()), 4), "avg gross", round(float(W[m].sum(1).mean()), 2))

if "C05" in do:
    sp = pd.read_parquet(ROOT / "data/crypto/spot_1d.parquet"); pf = pd.read_parquet(ROOT / "data/crypto/funding.parquet")
    con = {}
    for f_ in sorted((X / "quarterly").glob("*.parquet")):
        base, e = f_.stem.split("_"); d = pd.read_parquet(f_)
        d = d[d.qv > 0].set_index("ts").resample("D").first()
        con.setdefault(base, []).append((pd.Timestamp("20" + e), d.o))
    V = {}
    for thr in (0.0, 0.03, 0.06, 0.1, 0.15, 0.2):
        for ex in (-9.0, 0.0, 0.03):
            for mind, maxd in ((7, 100), (7, 200), (30, 200), (60, 200)):
                for which in ("BTC", "ETH", "both"):
                    for both_sides in (False, True):
                        tot = np.zeros(len(days)); cost = np.zeros(len(days)); noto = np.zeros(len(days))
                        bases = ["BTCUSDT", "ETHUSDT"] if which == "both" else [which + "USDT"]
                        for b in bases:
                            S = sp[sp.symbol == b].set_index("date").open; S.index = pd.to_datetime(S.index); S = S.reindex(days).to_numpy()
                            Q = {e: s.reindex(days).to_numpy() for e, s in con[b]}
                            cur, pos = None, 0
                            w = 0.75 / len(bases)
                            for i in range(1, len(days) - 1):
                                # decide at open i on basis observed at open i-1
                                def basis(e): 
                                    left = (e - days[i]).days
                                    return (Q[e][i - 1] / S[i - 1] - 1) * 365 / max(left, 1) if np.isfinite(Q[e][i - 1]) else np.nan
                                if cur is not None:
                                    bs = basis(cur) * pos
                                    if (cur - days[i]).days <= 1 or not bs > ex or not np.isfinite(Q[cur][i]):
                                        cost[i] += w * 23.9e-4; noto[i] += w; cur, pos = None, 0
                                if cur is None:
                                    c = [(abs(basis(e)), e) for e in Q if mind <= (e - days[i]).days <= maxd and np.isfinite(Q[e][i]) and np.isfinite(basis(e))]
                                    if c:
                                        m_, e = max(c); sgn = np.sign(basis(e))
                                        if m_ > thr and (sgn > 0 or both_sides):
                                            cur, pos = e, sgn; cost[i] += w * 23.9e-4; noto[i] += w
                                if cur is not None and np.isfinite(Q[cur][i + 1]):
                                    tot[i] += pos * w * ((S[i + 1] / S[i] - 1) - (Q[cur][i + 1] / Q[cur][i] - 1))
                        pnl = tot - cost
                        V[f"t{thr}x{ex}d{mind}-{maxd}{which}{'2s' if both_sides else ''}"] = (pnl, pd.DataFrame({"day": days, "pnl": pnl, "cost": cost, "notional": noto}))
    evaluate("C05", V, "t0.06x0.0d7-200both", note="long spot short quarterly; spot leg gains are VDA (no offset); reverse side needs spot borrow (cost not modelled)")

if "C19" in do:
    def cd(p, iv):
        d = pd.read_parquet(X / f"coindcx_{p}_{iv}.parquet"); d.index = pd.to_datetime(d.time, unit="ms"); return d[~d.index.duplicated()].sort_index()
    idx = pd.date_range("2021-12-16", "2026-11-30 23:00", freq="h")
    U = cd("I-USDT_INR", "1h").reindex(idx)
    fx = pd.read_csv(ROOT / "data/nse_proxies/usdinr=x_1d.csv")
    tc = fx.columns[0]; t = fx[tc]; t = pd.to_datetime(t, unit="ms") if np.issubdtype(t.dtype, np.number) else pd.to_datetime(t)
    fxs = pd.Series(fx[[c for c in fx.columns if c.lower() == "close"][0]].to_numpy(), index=t.dt.tz_localize(None).dt.normalize())
    fxs = fxs[~fxs.index.duplicated()].shift(1).reindex(idx.normalize(), method="ffill").to_numpy()
    prem = U.close.to_numpy() / fxs - 1
    py = pd.Series(prem, index=idx).groupby(idx.year).median().round(4).to_dict(); print("C19 USDT premium median by year", py)
    V = {}; hours = TIMES.get_indexer(idx)
    def add(v, pos, ret, fee):
        pos = np.nan_to_num(pos); d = np.abs(np.diff(pos, prepend=0)); pnl = pos * np.nan_to_num(ret) - d * fee
        s = pd.Series(pnl, index=idx).resample("D").sum().reindex(days).fillna(0)
        c = pd.Series(d * fee, index=idx).resample("D").sum().reindex(days).fillna(0)
        nt = pd.Series(d, index=idx).resample("D").sum().reindex(days).fillna(0)
        V[v] = (s.to_numpy(), pd.DataFrame({"day": days, "pnl": s.to_numpy(), "cost": c.to_numpy(), "notional": nt.to_numpy()}))
    # (a) buy USDT with INR when local premium is low vs its own history, sell when high (spot, legal, unleveraged)
    pr = pd.Series(prem, index=idx).ffill(limit=6)
    uo = U.open.ffill(limit=6); uret = (uo.shift(-2) / uo.shift(-1) - 1).clip(-0.1, 0.1).to_numpy()   # act one hour after signal
    for L in (24, 72, 168, 720, 2160):
        z = ((pr - pr.rolling(L).mean()) / pr.rolling(L).std()).to_numpy()
        for ze in (0.5, 1, 1.5, 2, 3):
            for zx in (-0.5, 0, 1):
                st = np.where(z < -ze, 1.0, np.where(z > zx, 0.0, np.nan)); st = pd.Series(st).ffill().to_numpy()
                for fee, fn in ((0.002, "f20"), (0.0005, "f5")):
                    add(f"usdt_L{L}z{ze}x{zx}{fn}", st, uret, fee)
    # (b) same for coins: CoinDCX coin/INR vs Binance coin x USDTINR -> long local when cheap
    for c in ("BTC", "ETH", "SOL", "XRP", "DOGE"):
        I = cd(f"I-{c}_INR", "1h").reindex(idx)
        g = pd.read_parquet(ROOT / f"data/crypto_1h/{c}USDT.parquet").set_index("ts").close.reindex(idx)
        gap = pd.Series(I.close.to_numpy() / (g.to_numpy() * U.close.to_numpy()) - 1, index=idx)
        io_ = I.open.ffill(limit=3); go = pd.Series(g.to_numpy(), index=idx) * uo
        rel = ((io_.shift(-2) / io_.shift(-1)) - (go.shift(-2) / go.shift(-1))).clip(-0.05, 0.05).to_numpy()
        for L in (24, 168, 720):
            z = ((gap - gap.rolling(L).mean()) / gap.rolling(L).std()).to_numpy()
            for ze in (1, 2, 3):
                st = pd.Series(np.where(z < -ze, 1.0, np.where(z > 0, 0.0, np.nan))).ffill().to_numpy()
                add(f"{c}_gapL{L}z{ze}", st, rel, 0.003)
    # (c) OKX vs Binance hourly gap, hedged pair
    for f_ in sorted(X.glob("okx_*_1h.parquet")):
        c = f_.stem.split("_")[1]; o = pd.read_parquet(f_); o.index = pd.to_datetime(o.ts, unit="ms"); o = o[~o.index.duplicated()].sort_index().reindex(idx)
        g = pd.read_parquet(ROOT / f"data/crypto_1h/{c}USDT.parquet").set_index("ts").reindex(idx)
        gap = (o.c.to_numpy() / g.close.to_numpy() - 1)
        rel = (o.o.shift(-2) / o.o.shift(-1)).to_numpy() - (g.open.shift(-2) / g.open.shift(-1)).to_numpy()
        for th in (0.0005, 0.001, 0.002, 0.005):
            pos = np.where(gap > th, -1.0, np.where(gap < -th, 1.0, 0.0))
            add(f"okx_{c}_{th}", pos * 0.5, rel, 0.0014)
    evaluate("C19", V, "usdt_L168z1x0f20", note="CoinDCX prints may be untradable at size; 1% TDS (s.194S) locks capital, not modelled; FEMA bars sending INR abroad for crypto arb")
