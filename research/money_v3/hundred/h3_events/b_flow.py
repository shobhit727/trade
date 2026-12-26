"""Non-price ideas: E01 delivery, E02/E03 participant OI, E04 ban, E05 announcements, E06 results, E07 index, E09 bonus/split/buyback,
E10 ex-div, E15 calendar, E16 pinning, E20 ETF. Pooled across stocks; chosen on first 75%, last 25% read once."""
import itertools, sys, re, io, zipfile, subprocess, warnings, numpy as np, pandas as pd
from concurrent.futures import ThreadPoolExecutor
from lib import *
import lib
warnings.filterwarnings("ignore")
W = sys.argv[1:]
day_i = {d.strftime("%Y%m%d"): i for i, d in enumerate(dates)}

def symmap():
    c = EV / "symmap.pkl"
    if not c.exists():
        x = pd.concat([pd.read_parquet(f, columns=["date", "symbol", "isin"]) for f in sorted(NF.glob("cm_*.parquet"))]).dropna()
        x = x.sort_values("date"); x["symbol"] = x.symbol.str.strip(); last = x.drop_duplicates("isin", keep="last").set_index("isin").symbol
        pd.to_pickle(x.groupby("symbol").isin.last().map(last).to_dict(), c)
    return pd.read_pickle(c)
SM = symmap()
def J(s): return si.get(s, si.get(SM.get(s)))

def delivery():
    c = EV / "deliv.npz"
    if not c.exists():
        pct = np.full((T, N), np.nan, "float32"); dq = pct.copy()
        for f in (EV / "mto").glob("*.dat"):
            i = day_i.get(f.stem)
            if i is None: continue
            for l in f.read_text(errors="ignore").split("\n"):
                p = l.strip().split(",")
                if p[0] != "20" or len(p) < 6 or (len(p) >= 7 and p[3] not in ("EQ", "BE", "BZ")): continue
                j = J(p[2])
                if j is None: continue
                try: pct[i, j] = float(p[-1]); dq[i, j] = float(p[-2])
                except ValueError: pass
        np.savez_compressed(c, pct=pct, dq=dq)
    z = np.load(c); return z["pct"].astype(float), z["dq"].astype(float)

def E01():
    pct, dq = delivery(); df = pd.DataFrame(pct)
    zz = ((df - df.rolling(60, min_periods=30).mean().shift(1)) / df.rolling(60, min_periods=30).std().shift(1)).to_numpy()
    q = (pd.DataFrame(dq) / pd.DataFrame(dq).rolling(20, min_periods=10).median().shift(1)).to_numpy()
    q5 = pd.DataFrame(pct).rolling(5, min_periods=4).mean().to_numpy() - df.rolling(120, min_periods=60).mean().to_numpy()
    print("E01 days with delivery data", int((~np.isnan(pct)).any(1).sum()))
    sig = {"z2": (zz > 2, zz), "z3": (zz > 3, zz), "q3": (q > 3, q), "q8": (q > 8, q), "pct80q2": ((pct > 80) & (q > 2), q), "lowpct": (zz < -1.5, -zz),
           "q3z1": ((q > 3) & (zz > 1), q), "acc5": (q5 > 15, q5)}
    dr = {"up": R1 > .02, "down": R1 < -.02, "flat": np.abs(R1) < .01, "any": np.ones_like(R1, bool)}
    V = {}
    for (sn, (m_, sc)), (dn_, d), side, h, liq in itertools.product(sig.items(), dr.items(), (1, -1), (1, 3, 5, 10, 20, 60), (2e7, 2e8)):
        V[f"{sn} {dn_} side{side} h{h} adv{liq:.0e}"] = (mask_events(m_ & d & (ADV >= liq), side, np.nan_to_num(sc)), h, "o")
    evaluate("E01", V, "2008-01-01")

# ---------------- index-level strategies on NIFTY futures
def idx_pnl(pos, slip=1.0):
    """pos[t] in [-1,1] decided after close t, held from open t+1. returns pnl Rs, pnl at 2x cost, gross"""
    o, c = NIF.open.to_numpy(), NIF.close.to_numpy()
    held = np.zeros(T); held[1:] = pos[:-1]; prev = np.zeros(T); prev[1:] = held[:-1]
    cp = np.concatenate([[c[0]], c[:-1]])
    r = prev * (o / cp - 1) + held * (c / o - 1)
    cost = np.abs(held - prev) * 0.00042                        # STT 5bp on sells + fees + 1bp slip, per side average
    return C * (r - cost), C * (r - 2 * cost), C * np.abs(held)

def idx_eval(i, V, lo, note=""):
    split = lo + int(.75 * (T - lo)); best = None; nv = 0
    for name, pos in V.items():
        pos = np.nan_to_num(pos); pos[:lo] = 0; nv += 1
        if (np.diff(pos[:split]) != 0).sum() < 30: continue
        p1, p2, g = idx_pnl(pos); tt, yr, sh = stats(p1, lo, split)
        if best is None or sh > best[0]: best = (sh, name, p1, p2, g, tt, yr)
    sh, name, p1, p2, g, tt, yr = best
    finish(i, name, p1, p2, g, lo, split, T, .312, nv, tt, sh, yr, note=note)

def poi():
    rows = []
    for f in sorted((EV / "poi").glob("*.csv")):
        i = day_i.get(f.stem)
        if i is None: continue
        L_ = f.read_text(errors="ignore").replace('"', "").split("\n")
        for l in L_[2:8]:
            p = [x.strip() for x in l.split(",")]
            if p[0].upper() in ("CLIENT", "DII", "FII", "PRO"):
                try: rows.append([i, p[0].upper()] + [float(x) for x in p[1:13]])
                except ValueError: pass
    x = pd.DataFrame(rows, columns="i who fil fis fsl fss ocl opl ocs ops socl sopl socs sops".split()).drop_duplicates(["i", "who"]).set_index(["i", "who"])
    out = {}
    for w in ("CLIENT", "DII", "FII", "PRO"):
        y = x.xs(w, level=1).reindex(range(T))
        out[f"{w} idxfut"] = (y.fil - y.fis) / (y.fil + y.fis)
        out[f"{w} stkfut"] = (y.fsl - y.fss) / (y.fsl + y.fss)
        bull = y.ocl + y.ops; bear = y.ocs + y.opl
        out[f"{w} opt"] = (bull - bear) / (bull + bear)
        out[f"{w} net_contracts"] = y.fil - y.fis
    return out

def features(base):
    for n, s in base.items():
        s = s.ffill(limit=3)
        yield f"{n} pct250", s.rolling(250, min_periods=120).rank(pct=True) - .5
        yield f"{n} pct60", s.rolling(60, min_periods=40).rank(pct=True) - .5
        for d in (1, 5, 20):
            c = s.diff(d); yield f"{n} chg{d}", c.rolling(250, min_periods=120).rank(pct=True) - .5
        if "net_" not in n: yield f"{n} level", s - s.expanding(120).median()

def poi_variants(base):
    V = {}
    for n, f in features(base):
        f = f.to_numpy()
        for th, sg, h, lon in itertools.product((0, .25, .4, .45), (1, -1), (1, 3, 5, 10, 20), ("ls", "long", "short")):
            if n.endswith("level") and th > .25: continue
            raw = sg * np.where(np.abs(f) > th, np.sign(f), 0); raw = np.nan_to_num(raw)
            if h > 1:                                 # hold h days from last trigger
                raw = pd.Series(np.where(raw == 0, np.nan, raw)).ffill(limit=h - 1).fillna(0).to_numpy()
            if lon == "long": raw = np.maximum(raw, 0)
            if lon == "short": raw = np.minimum(raw, 0)
            V[f"{n} th{th} sg{sg} h{h} {lon}"] = raw
    return V

def E02():
    P_ = poi(); idx_eval("E02", poi_variants({k: P_[k] for k in ("FII idxfut", "FII net_contracts")}), int(dates.searchsorted("2012-01-02")), note="NIFTY futures, 1x notional")

def E03():
    P_ = poi(); base = {k: v for k, v in P_.items() if not k.startswith("FII idxfut") and k != "FII net_contracts"}
    for k in ("idxfut", "stkfut", "opt"): base[f"CLIENT-PRO {k}"] = P_[f"CLIENT {k}"] - P_[f"PRO {k}"]; base[f"FII-CLIENT {k}"] = P_[f"FII {k}"] - P_[f"CLIENT {k}"]
    idx_eval("E03", poi_variants(base), int(dates.searchsorted("2012-01-02")), note="NIFTY futures, 1x notional")

def E04():
    ban = np.zeros((T, N), bool)
    for f in (EV / "ban").glob("*.csv"):
        i = day_i.get(f.stem)
        if i is None: continue
        for l in f.read_text(errors="ignore").split("\n")[1:]:
            p = l.strip().split(",")
            if len(p) > 1 and J(p[1].strip()) is not None: ban[i, J(p[1].strip())] = True
    ent = np.zeros_like(ban); ext = np.zeros_like(ban)          # indexed by the evening the list is published (d-1)
    ent[:-1] = ban[1:] & ~ban[:-1]; ext[:-1] = ~ban[1:] & ban[:-1]
    V = {}
    for (nm, mk), side, off, h, pr, ent_ in itertools.product((("enter", ent), ("leave", ext), ("inban", np.vstack([ban[1:], ban[-1:]]))), (1, -1), (0, 1, 3), (1, 2, 5, 10, 20), ("any", "up", "down"), "oc"):
        x = np.zeros_like(mk); x[off:] = mk[:T - off]
        if pr != "any": x = x & ((R1 > .02) if pr == "up" else (R1 < -.02))
        V[f"{nm} side{side} off{off} h{h} {pr} {ent_}"] = (mask_events(x, side), h, ent_)
    evaluate("E04", V, "2011-01-01")

def E07():
    c = EV / "index_changes.csv"
    if not c.exists():
        def one(f):
            m_ = re.match(r"ind_prs(\d{8})", f.name)
            txt = subprocess.run(["pdftotext", "-layout", str(f), "-"], capture_output=True, text=True).stdout
            rows = []; idx = None; mode = None
            eff = re.search(r"(?:effective\s+from|w\.?e\.?f\.?)\s+([A-Z][a-z]+\s+\d{1,2}\s*,\s*\d{4})", txt)
            for l in txt.split("\n"):
                s = l.strip()
                h = re.match(r"^(?:\(?\w{1,3}[\).]\s*)?((?:NIFTY|Nifty|CNX|S&P CNX)[A-Za-z0-9 &:\-]{0,40}?)(?:\s+Index)?\s*:?$", s)
                if h: idx = h.group(1).upper().replace("CNX", "NIFTY").replace("S&P ", "").strip(); mode = None; continue
                if re.search(r"\b(excluded|exclusion)\b", s, re.I): mode = -1
                elif re.search(r"\b(included|inclusion)\b", s, re.I): mode = 1
                r = re.match(r"^\d{1,3}\.?\s+.*?\s{2,}([A-Z][A-Z0-9&\-]{1,19})\*?$", s)
                if r and mode and idx: rows.append((m_.group(1), eff.group(1) if eff else "", idx, r.group(1), mode))
            return rows
        with ThreadPoolExecutor(2) as ex: R = [r for x in ex.map(one, sorted((EV / "prs").glob("*.pdf"))) for r in x]
        pd.DataFrame(R, columns=["ann", "eff", "index", "symbol", "side"]).to_csv(c, index=False)
    x = pd.read_csv(c, dtype={"ann": str})
    x["a"] = pd.to_datetime(x.ann, format="%d%m%Y", errors="coerce"); x["e"] = pd.to_datetime(x.eff.str.replace(r"\s+", " ", regex=True), errors="coerce")
    x["s"] = x.symbol.map(J); x = x.dropna(subset=["a", "s"]); x["s"] = x.s.astype(int)
    x["ai"] = dates.searchsorted(x.a.values, side="right") - 1; x["ei"] = np.where(x.e.notna(), dates.searchsorted(x.e.values) - 1, -1)   # ei = last close before effective
    print("E07 changes parsed", len(x), "with effective", int((x.ei > 0).sum()), x["index"].value_counts().head(5).to_dict())
    G = {"n50": x["index"].eq("NIFTY 50"), "next50": x["index"].str.contains("NEXT"), "500": x["index"].str.fullmatch(r"NIFTY ?500"), "mid_small": x["index"].str.contains("MIDCAP|SMALLCAP"), "all": x["index"].str.len() > 0}
    V = {}
    for (gn, g), inc, side, anchor, off, h in itertools.product(G.items(), (1, -1), (1, -1), ("ann", "eff"), (-20, -10, -5, -1, 0, 1, 5), (1, 3, 5, 10, 20, 40)):
        if anchor == "ann" and off < 0: continue
        y = x[g & (x.side == inc) & ((x.ei > x.ai) if anchor == "eff" else True)]
        t = (y.ai if anchor == "ann" else y.ei).to_numpy() + off
        k = (t >= 0) & (t < T - 1) & (t >= y.ai.to_numpy()); t = t[k]; s = y.s.to_numpy()[k]
        u = np.unique(t * 10000 + s); t, s = u // 10000, u % 10000
        V[f"{gn} {'add' if inc > 0 else 'del'} side{side} {anchor}{off:+d} h{h}"] = ((t, s, np.full(len(t), side), ADV[t, s]), h, "o")
    evaluate("E07", V, "2008-01-01", min_tr=40, note="announcement date from press-release file name")

def E16():
    x = pd.concat([pd.read_parquet(f, columns=["date", "symbol", "expiry", "strike", "oi", "type"]) for f in sorted(NF.glob("so_*.parquet"))])
    exps = x.groupby(x.expiry.dt.to_period("M")).expiry.max()
    V = {}; rows = []
    for k in (1, 2, 3, 5):
        out = []
        for e in exps:
            ie = dates.searchsorted(e, side="right") - 1
            if ie < 10 or e > dates[-1]: continue
            t = ie - k
            y = x[(x.date == dates[t]) & (x.expiry == e)]
            if y.empty: continue
            g = y.groupby(["symbol", "strike", "type"]).oi.sum()
            for kind in ("tot", "call", "put"):
                gg = g.groupby(["symbol", "strike"]).sum() if kind == "tot" else g.xs("CE" if kind == "call" else "PE", level=2)
                for (sym, K_) in gg.groupby("symbol").idxmax().values:
                    j = J(sym)
                    if j is not None and RAW[t, j] > 0: out.append((t, j, K_ / RAW[t, j] - 1, kind, k))
        rows += out
    y = pd.DataFrame(rows, columns=["t", "s", "d", "kind", "k"])
    for kind, k, lo_, hi_, mode, h in itertools.product(("tot", "call", "put"), (1, 2, 3, 5), (.005, .01, .02, .04), (.03, .06, .12), (1, -1), ("intraday", "toexp")):
        if hi_ <= lo_: continue
        z = y[(y.kind == kind) & (y.k == k) & (y.d.abs() > lo_) & (y.d.abs() < hi_)]
        hh = 1 if h == "intraday" else k
        t = z.t.to_numpy() + (k - 1 if h == "intraday" else 0)          # intraday: trade on expiry day itself
        V[f"{kind} k{k} dist{lo_}-{hi_} sg{mode} {h}"] = ((t, z.s.to_numpy(), (np.sign(z.d) * mode).astype(int).to_numpy(), z.d.abs().to_numpy()), hh, "o")
    evaluate("E16", V, "2016-01-01", note="max-OI strike k days before monthly expiry; sg1 = toward strike")

def E15():
    d = dates; nxt = d[1:].append(d[-1:] + pd.Timedelta(days=1)); gap = np.array((nxt - d).days)
    pre = (gap > 1) & ~((d.dayofweek == 4) & (gap == 3))
    B = "2012-03-16 2013-02-28 2014-02-17 2014-07-10 2015-02-28 2016-02-29 2017-02-01 2018-02-01 2019-02-01 2019-07-05 2020-02-01 2021-02-01 2022-02-01 2023-02-01 2024-02-01 2024-07-23 2025-02-01 2026-02-01".split()
    R = ("2016-10-04 2016-12-07 2017-02-08 2017-04-06 2017-06-07 2017-08-02 2017-10-04 2017-12-06 2018-02-07 2018-04-05 2018-06-06 2018-08-01 2018-10-05 2018-12-05 2019-02-07 2019-04-04 2019-06-06 2019-08-07 2019-10-04 2019-12-05 "
         "2020-02-06 2020-03-27 2020-05-22 2020-08-06 2020-10-09 2020-12-04 2021-02-05 2021-04-07 2021-06-04 2021-08-06 2021-10-08 2021-12-08 2022-02-10 2022-04-08 2022-05-04 2022-06-08 2022-08-05 2022-09-30 2022-12-07 2023-02-08 2023-04-06 2023-06-08 2023-08-10 2023-10-06 2023-12-08 "
         "2024-02-08 2024-04-05 2024-06-07 2024-08-08 2024-10-09 2024-12-06 2025-02-07 2025-04-09 2025-06-06 2025-08-06 2025-10-01 2025-12-05").split()
    def at(L_): i = d.searchsorted(pd.to_datetime(L_)); return i[i < T - 6]
    E = {"preholiday": np.nonzero(pre)[0], "budget": at(B), "rbi": at(R)}; E["allthree"] = np.unique(np.concatenate(list(E.values())))
    V = {}
    for (n, ix), off, ln, sg in itertools.product(E.items(), range(-5, 4), (1, 2, 3, 5), (1, -1)):
        pos = np.zeros(T)
        for k in range(ln):
            j = ix + off + k - 1; j = j[(j >= 0) & (j < T)]; pos[j] = sg
        V[f"{n} off{off} len{ln} sg{sg}"] = pos
    idx_eval("E15", V, int(d.searchsorted("2008-01-01")), note="NIFTY futures; RBI dates typed from memory (2016-2025)")

def E20():
    x = pd.concat([pd.read_parquet(f, columns=["date", "symbol", "isin", "open", "close", "value"]) for f in sorted(NF.glob("cm_*.parquet"))])
    x["symbol"] = x.symbol.str.strip(); x = x[x["isin"].fillna("").str.startswith("INF") | x.symbol.str.contains(r"BEES$|ETF|GOLD|LIQUID")]
    x = x[~x.symbol.str.contains("LIQUID")].drop_duplicates(["date", "symbol"])
    o, c, v = (x.pivot(index="date", columns="symbol", values=k).reindex(dates) for k in ("open", "close", "value"))
    adv = v.rolling(20, min_periods=10).median()
    groups = {"gold": r"GOLD", "silver": r"SILVER|SILV", "nifty": r"NIFTYBEES|SETFNIF50|NIFTYETF|NIFTYIETF|HDFCNIFTY|UTINIFT|KOTAKNIFTY|ICICINIFTY|NIF50", "bank": r"BANK"}
    lo = int(dates.searchsorted("2010-01-01")); split = lo + int(.75 * (T - lo))
    O_, C_, A = o.to_numpy(), c.ffill().to_numpy(), adv.to_numpy()
    devs = {}
    for g, p in groups.items():
        cols = [i for i, s in enumerate(c.columns) if re.search(p, s) and not (g == "nifty" and "BANK" in s) and not (g == "bank" and "PSU" in s)]
        lp = np.log(c.iloc[:, cols]); r = lp.diff(); r = r.where(r.abs() < .2)
        for w in (20, 60):
            rel = lp.sub(lp.median(axis=1), axis=0); dev = rel - rel.rolling(w, min_periods=w // 2).median(); devs[(g, w)] = (cols, dev.where(dev.abs() < .2).to_numpy())
    print("E20 ETFs", {g: len(devs[(g, 20)][0]) for g in groups})
    prevc = np.vstack([C_[:1], C_[:-1]])
    best = None; nv = 0
    for (g, w), th, h, K_, mode, liq in itertools.product(devs, (.005, .01, .02, .04), (1, 2, 5, 10), (2, 5), ("long", "ls"), (1e6, 1e7)):
        nv += 1; cols, dev = devs[(g, w)]
        if len(cols) < 3: continue
        pnl = np.zeros(T); p2 = np.zeros(T); gross = np.zeros(T)
        D = np.nan_to_num(dev); ok = np.nan_to_num(A[:, cols]) >= liq
        sig = np.where(ok & (D < -th), 1.0, 0) - (np.where(ok & (D > th), 1.0, 0) if mode == "ls" else 0)
        sc = np.abs(D) * (sig != 0); rank = np.argsort(np.argsort(-sc, axis=1), axis=1); sig = sig * (rank < K_)
        size = sig * np.minimum(C / K_ / h, .01 * np.nan_to_num(A[:, cols]))         # h overlapping tranches
        oc, cc, pc = O_[:, cols], C_[:, cols], prevc[:, cols]
        with np.errstate(invalid="ignore", divide="ignore"):
            first = np.clip(np.nan_to_num(cc / oc - 1), -.1, .1); later = np.clip(np.nan_to_num(cc / pc - 1), -.1, .1)
        for k in range(h):
            s_ = np.zeros_like(size); s_[k + 1:] = size[:T - k - 1]
            pnl += (s_ * (first if k == 0 else later)).sum(1)
        e = np.zeros_like(size); e[1:] = np.abs(size[:-1]); cost = e.sum(1) * .0016; p2 = pnl - 2 * cost; pnl = pnl - cost
        for k in range(h): gross[k + 1:] += np.abs(size[:T - k - 1]).sum(1)
        tt, yr, sh = stats(pnl, lo, split)
        if best is None or sh > best[0]: best = (sh, f"{g} w{w} th{th} h{h} K{K_} {mode} adv{liq:.0e}", pnl, p2, gross, tt, yr)
    sh, nm, p, p2, g_, tt, yr = best
    finish("E20", nm, p, p2, g_, lo, split, T, .312, nv, tt, sh, yr, note="ETF vs peer-ETF median (no NAV/MCX data); entry at daily open print, 8bp/side")

for n in (W if __name__ == "__main__" else []):
    try: globals()[n]()
    except Exception as e:
        import traceback; traceback.print_exc()
