"""h19/h20 audit: gap measured every night held (as for the index book), daily marks, years, worse fills, neighbours, whole lots."""
from research.money_v3.hundred.h4_options.b4 import *
T, lr = stock_setup(); P_ = load(); cal = P_["close"].index; raw = P_["raw"]; NM_ = len(MOVES); H0 = 16
cache, legs, G3 = {}, {}, {}
def held_gap(k, x, m, w):
    """per trade: (held nights, moves) intrinsic loss/entry spot; positive = loss"""
    if (k, x, m, w) in G3: return G3[k, x, m, w]
    t = legs[k, x, m, w, 1.0][0]; di = cal.get_indexer(t.date); ei = cal.searchsorted(t.expiry, "right") - 1
    col = raw.columns.get_indexer(t.symbol); A = raw.values[np.minimum(di[:, None] + np.arange(H0), len(cal) - 1), col[:, None]].astype(float)
    A = pd.DataFrame(A).ffill(axis=1).to_numpy(copy=True); S0 = t.S.values.astype(float); A[:, 0] = S0
    held = np.arange(H0)[None, :] < (ei - x - di)[:, None]; Sg = A[:, :, None] * (1 + MOVES[None, None, :]); out = 0.0
    for cp, mm, q in [("CE", m, 1), ("PE", m, 1)] + ([("CE", m + w, -1), ("PE", m + w, -1)] if w else []):
        K = np.nan_to_num(t[f"K{cp}{mm}"].values.astype(float))[:, None, None]
        out = out + q * np.maximum(Sg - K if cp == "CE" else K - Sg, 0)
    G3[k, x, m, w] = (np.nan_to_num(out / S0[:, None, None]) * held[:, :, None]).astype("float32")
    return G3[k, x, m, w]
def go(v, cost=1.0, hair=0.0):
    k, x, m, N, ivth, rth, cc, order, w = v
    b = book(T, lr, cache, *v, cost=cost, legs=legs)
    if b is None: return None
    ser, _, cnt, t, idx, inv, div = b
    if hair:
        e = sum(np.nan_to_num(t[f"e{cp}{mm}"].values.astype(float)) for cp in ("CE", "PE") for mm in ([m, m + w] if w else [m])) / t.S.values
        ser = ser - np.bincount(inv, e[idx] * hair) / div
    starts = np.r_[0, np.flatnonzero(np.diff(inv)) + 1]
    Gd = np.add.reduceat(held_gap(k, x, m, w)[idx], starts, axis=0) / div[:, None, None]
    gap = float(Gd.max()); tr, te = split(ser, gap, .22)
    return dict(tr=tr, te=te, ser=ser, gap=gap, Gd=Gd, t=t, idx=idx, inv=inv, div=div)
grid = [(k, x, m, N, 0, 0, 1, "liquid", 0) for k, x, m, N in P((3, 4, 5, 6, 8, 10), (1, 2, 4), (2, 3, 4, 5), (3, 5, 7, 10, 15, 30, 999)) if x < k]
grid += [(k, 1, m, N, iv, rt, cc, o, w) for k, m, N, iv, rt, cc, o, w in P((4, 5, 6), (3, 4), (5, 7, 10, 20), (0, .3, .6), (0, 1.1), (1, .5, .35), ("liquid", "rich", "lowrv"), (0, 3)) if not (iv == 0 and rt == 0 and cc == 1 and o == "liquid" and not w)]
res = []
for v in grid:
    z = go(v)
    if z: res.append((v, z["tr"]["rs"], z["te"]["rs"], z["tr"]["per_gap"], z["te"]["per_gap"], z["gap"]))
R = pd.DataFrame(res, columns=["v", "tr", "te", "Rtr", "Rte", "gap"]); R.to_csv(H / "h19_grid.csv", index=False)
PICK = (10, 1, 2, 7, 0, 0, 1, "liquid", 0)
def rank(v):
    r = R[R.v == v].iloc[0]; return f"train rank {int((R.tr > r.tr).sum())+1} test rank {int((R.te > r.te).sum())+1} of {len(R)}; train {r.tr:,.0f} test {r.te:,.0f} gap/notional {r.gap:.3f}"
best = R.sort_values("tr", ascending=False).iloc[0].v
print("PICK", rank(PICK)); print("BEST-TRAIN under nightly gap", best, rank(best))
top = R.sort_values("tr", ascending=False).head(30)
print(f"grid test: median {R.te.median():,.0f} frac>0 {(R.te>0).mean():.2f} q90 {R.te.quantile(.9):,.0f} | top30-by-train test median {top.te.median():,.0f} min {top.te.min():,.0f} max {top.te.max():,.0f} | corr(train,test) {R.tr.corr(R.te, 'spearman'):.2f}")
print("NEIGHBOURS k x dist N: train/test Rs k (nightly gap)")
for name, vals, pos in (("k", (6, 8, 9, 10, 11, 12, 15), 0), ("x", (1, 2, 4), 1), ("m", (1, 2, 3, 4, 5), 2), ("N", (3, 5, 7, 10, 15, 30), 3)):
    out = []
    for a in vals:
        v = list(PICK); v[pos] = a
        try: z = go(tuple(v))
        except Exception: z = None
        if z: out.append(f"{a}:{z['tr']['rs']/1e3:.0f}/{z['te']['rs']/1e3:.0f}(t{z['tr']['t']:.1f}/{z['te']['t']:.1f})")
    print(" ", name, " ".join(out))
# ---------------- daily marks
Rn = Path("data/nse_full")
cm = pd.concat(pd.read_parquet(f, columns=["date", "symbol", "isin"]) for f in sorted(Rn.glob("cm_*.parquet"))); cm["symbol"] = cm.symbol.astype(str).str.strip()
c2 = cm.dropna(subset=["isin"]).sort_values("date"); ren = c2.groupby("symbol").isin.last().map(c2.drop_duplicates("isin", keep="last").set_index("isin").symbol)
need = set()
Z = {v: go(v) for v in {PICK, best, (5, 1, 3, 7, 0, 0, 1, "liquid", 0)}}
for z in Z.values(): need |= set(z["t"].symbol.values[z["idx"]])
old = {a for a, b in ren.items() if b in need} | need
so = pd.concat(pd.read_parquet(Rn / f"so_{y}.parquet", columns=["date", "symbol", "expiry", "strike", "type", "close", "settle", "contracts"], filters=[("symbol", "in", list(old))]) for y in range(2016, 2027))
so["symbol"] = so.symbol.astype(str).map(lambda s: ren.get(s, s)); so["type"] = so.type.astype(str)
so["v"] = np.where(so.contracts > 0, so.close, so.settle); Q = so.set_index(["symbol", "expiry", "type", "strike"]).v.sort_index()
def daily(z, v, L, hair=0.0):
    k, x, m = v[0], v[1], v[2]; t = z["t"]; out = np.zeros(len(cal)); stale = n = 0
    for i, mo in zip(z["idx"], z["inv"]):
        r = t.iloc[i]; a = cal.get_loc(r.date); b_ = cal.searchsorted(r.expiry, "right") - 1 - x; S = float(r.S); d_ = z["div"][mo]
        tier = .02 if r["rank"] <= 30 else .04
        for cp in ("CE", "PE"):
            e = float(r[f"e{cp}{m}"]); xv = float(r[f"x{x}{cp}{m}"]); K = float(r[f"K{cp}{m}"]); u = np.nan_to_num(r.get(f"u{x}{cp}{m}", 0))
            def c(p, sell, ex): return 23.6 / r.lot + p * 1.18 * (.0003553 + SEBI) + p * (.0015 if sell else .00003) + max(.10, tier * p) * (1 + ex)
            try: q = Q.loc[(r.symbol, r.expiry, cp, K)]; q = q[~q.index.duplicated()] if q.index.nlevels == 1 else q
            except KeyError: q = None
            vals = np.full(b_ - a + 1, np.nan); vals[0] = e; vals[-1] = xv
            if q is not None:
                m_ = so_dates.get((r.symbol, r.expiry, cp, K), {})
                for j in range(1, b_ - a): vals[j] = m_.get(cal[a + j], np.nan)
            stale += np.isnan(vals).sum(); n += len(vals); vals = pd.Series(vals).ffill().values
            out[a] -= (c(e, True, 0) + hair * e) / S / d_; out[a + 1:b_ + 1] -= np.diff(vals) / S / d_; out[b_] -= c(xv, False, u) / S / d_
    return pd.Series(out * L * C, index=cal)["2016-01-01":], stale / max(n, 1)
keys = set()
for v, z in Z.items():
    t = z["t"]
    for i in z["idx"]:
        r = t.iloc[i]
        for cp in ("CE", "PE"): keys.add((r.symbol, r.expiry, cp, float(r[f"K{cp}{v[2]}"])))
sub = so.set_index(["symbol", "expiry", "type", "strike"]); sub = sub[sub.index.isin(keys)].reset_index()
so_dates = {k: dict(zip(g.date, g.v)) for k, g in sub.groupby(["symbol", "expiry", "type", "strike"])}
del so, sub
def report(label, v, z, L):
    d, stale = daily(z, v, L); eq = d.cumsum(); dd = eq - eq.cummax().clip(lower=0); yr = d.groupby(d.index.year).sum(); y = len(d) / 248
    st = dd.idxmin()
    print(f"{label} {v}: notional {L*21:.1f}L margin {L*.22:.0%} nightly-gap loss {z['gap']*L:.1%} | Rs/yr all {d.sum()/y:,.0f} flat {(d.sum()-sum(fo_tax(yr)))/y:,.0f} slab {(d.sum()-sum(fo_tax(yr,0)))/y:,.0f} | DAILY maxDD {dd.min()/C:.1%} on {st.date()} | worst day {d.min()/C:.1%} {d.idxmin().date()} | marks missing {stale:.1%}")
    print("   years Rs k:", {int(a): round(b / 1e3) for a, b in yr.items()})
    for h in (.05, .10):
        dh, _ = daily(z, v, L, h); e2 = dh.cumsum(); zz = go(v, hair=h)
        print(f"   fills {h:.0%} worse: Rs/yr all {dh.sum()/y:,.0f}; train {zz['tr']['rs']*L/zz['tr']['L']:,.0f} test {zz['te']['rs']*L/zz['te']['L']:,.0f}; daily DD {(e2-e2.cummax().clip(lower=0)).min()/C:.1%}")
    return d
z = Z[PICK]; Ln = z["tr"]["L"]; Lo = .15 / .069
d = report("PICK, nightly-gap size", PICK, z, Ln); report("PICK, entry-only gap size (old)", PICK, z, Lo)
pd.DataFrame({"date": d.index.date, "pnl_rs": d.round().values}).to_csv(H / "daily_h19_marked.csv", index=False)
if best != PICK: report("BEST-TRAIN nightly gap", best, Z[best], Z[best]["tr"]["L"])
pl = (5, 1, 3, 7, 0, 0, 1, "liquid", 0); report("o3 plain 7-name", pl, Z[pl], Z[pl]["tr"]["L"])
x2 = go(PICK, cost=2.0); print("PICK x2 cost nightly size: train", round(x2["tr"]["rs"]), "test", round(x2["te"]["rs"]), "| train/test t", round(z["tr"]["t"], 1), round(z["te"]["t"], 1), "test flat/slab", round(z["te"]["flat"]), round(z["te"]["slab"]))
# whole lots
t = z["t"]; dates = sorted(t.date.iloc[z["idx"]].unique()); 
for dt in dates[-3:]:
    ii = [i for i in z["idx"] if t.date.iat[i] == dt]; slot = Ln * C / 7
    ln = [(t.symbol.iat[i], float(t.lot.iat[i] * t.S.iat[i])) for i in ii]
    print(f"LOTS {pd.Timestamp(dt).date()}: slot Rs {slot/1e5:.1f}L/name;", " ".join(f"{s}:{v/1e5:.1f}L" for s, v in ln), f"| one lot each = {sum(v for _, v in ln)/1e5:.1f}L notional, margin {sum(v for _, v in ln)*.22/C:.0%}, gap {sum(v for _, v in ln)*z['gap']/C:.1%}; names within slot {sum(v <= slot for _, v in ln)}/7")
# h20 under nightly gap: NIFTY put h x stock notional
exp = t.iloc[z["idx"]].groupby("date").expiry.first()
for dist, h in itertools.product((.02, .04, .06, .08), (.25, .5, 1)):
    hr = np.zeros(len(exp)); hg = np.zeros((len(exp), H0, NM_))
    for n_, (dt, e) in enumerate(exp.items()):
        d0 = days.get_indexer([dt])[0]; ei = int(days.searchsorted(e, "right") - 1); f = fwd("NIFTY", ei, d0) if d0 >= 0 else None
        K = f and strike("NIFTY", ei, d0, "PE", f[0] * (1 - dist))
        if not K: continue
        S0 = spot["NIFTY"][d0]; p0 = quote("NIFTY", ei, d0, "PE", K)[4]; p1 = value("NIFTY", ei, ei - 1, "PE", K)[0]
        hr[n_] = (p1 - p0 - (option(p0, LOTVAL / S0, "B") + option(p1, LOTVAL / S0, "S")) * S0 / LOTVAL) / S0
        for j in range(min(ei - 1 - d0, H0)):
            mk = value("NIFTY", ei, d0 + j, "PE", K)[0]; hg[n_, j] = -(np.maximum(K - spot["NIFTY"][d0 + j] * (1 + MOVES), 0) - mk) / S0
    ser = z["ser"] + h * hr; g = float((z["Gd"] + h * hg).max()); tr, te = split(ser, g, .22)
    print(f"H20 put {dist} h {h}: gap {g:.3f} train {tr['rs']:,.0f} test {te['rs']:,.0f} R {tr['per_gap']:.2f}/{te['per_gap']:.2f}")
