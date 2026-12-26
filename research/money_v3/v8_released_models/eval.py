"""Skill first, then trading. Reads cached forecasts only. Writes results.csv, forecast_summary.csv, daily_*.csv."""
import glob, numpy as np, pandas as pd
from common import *
from research.money_v2.costs import equity, future, fo_tax, CAPITAL as C
OUT = Path(__file__).parent; CLEAN = {"kmini": "2025-08-18", "ksmall": "2025-08-18", "chronos": "2025-10-30", "exaone": "2026-09-03"}
PRE = {"kmini": "k_mini_{}_256_5_", "ksmall": "k_small_{}_256_5_", "chronos": "chronos_{}_", "exaone": "exaone_{}_"}
PRE_T = {("kmini", "nifty"): "k_mini_nifty_400_10_", ("kmini", "niftyd"): "k_mini_niftyd_400_10_", ("kmini", "crypto"): "k_mini_crypto_256_3_"}
ROWS, SUM = [], []
def row(**k):
    ROWS.append(k); pd.DataFrame(ROWS).to_csv(OUT / "results.csv", index=False)
def cache(model, task):
    pre = PRE_T.get((model, task), PRE[model].format(task)); out = {}
    for f in sorted(glob.glob(str(FC / (pre + "20??????.npz")))):
        z = np.load(f); d = pd.Timestamp(f[-12:-4]); names = [str(s) for s in z["names"]]; last = z["last"]
        if "p" in z:
            p = z["p"]; path = p[..., 3].mean(1); full = np.concatenate([np.repeat(last[:, None, None], p.shape[1], 1), p[..., 3]], 2)
            lr2 = np.diff(np.log(np.clip(full, 1e-9, None)), axis=2) ** 2
            vol = lambda h, lr2=lr2: np.sqrt(lr2[:, :, :h].mean(2)).mean(1)
        else:
            q = z["q"]; path = q[:, 1]
            vol = lambda h, q=q, last=last: np.abs(q[:, 2, h - 1] - q[:, 0, h - 1]) / 2.563 / last / np.sqrt(h)
        out[d] = (names, path / last[:, None] - 1, vol)
    return out
def rc(a, b):
    x = pd.DataFrame({"a": a, "b": b}).replace([np.inf, -np.inf], np.nan).dropna()
    return x.a.rank().corr(x.b.rank()) if len(x) > 10 and x.a.nunique() > 1 else np.nan
def stat(v):
    v = pd.Series(v).dropna(); return (v.mean(), v.mean() / v.std() * len(v) ** .5 if len(v) > 2 and v.std() > 0 else np.nan, len(v))
def add(step, model, task, h, metric, vals, note=""):
    s = pd.Series(vals, dtype=float)
    cut = pd.Timestamp(CLEAN.get(model, "2025-08-18"))
    for win, x in (("clean", s[s.index >= cut]), ("possibly_seen", s[s.index < cut])):
        if len(x.dropna()) < 3: continue
        m, t, n = stat(x); row(step=step, model=model, task=task, horizon=h, window=win, metric=metric, value=round(m, 5), t=round(t, 2), n=n, note=note)
P = panel(); CL = P["close"]; OP = P["open"]; IDX = CL.index
def nse_skill():
    R = {m: cache(m, "nse") for m in CLEAN}; lr2 = np.log(CL / CL.shift(1)) ** 2
    trail = np.sqrt(lr2.rolling(20, min_periods=15).mean()); rev = -(CL / CL.ffill().shift(5) - 1); mom = CL.shift(21) / CL.shift(252) - 1; sgn = np.sign(CL / CL.shift(1) - 1)
    weekly = nse_dates(); monthly = set(weekly[::4])
    for m, F in R.items():
        if not F: continue
        for h in (1, 5, 20):
            ic, inc, rv_, partial, hit, vf, vt, vp = {}, {}, {}, {}, {}, {}, {}, {}
            base = {k: {} for k in ("rev5", "mom12_1", "lastsign")}
            for d, (names, r, vol) in F.items():
                if h == 20 and d not in monthly: continue
                k = IDX.get_loc(d)
                if k + h >= len(IDX) or r.shape[1] < h: continue
                act = (CL.iloc[k + h][names] / CL.iloc[k][names] - 1).to_numpy(float); f = r[:, h - 1]
                B = {"rev5": rev.iloc[k][names].to_numpy(float), "mom12_1": mom.iloc[k][names].to_numpy(float), "lastsign": sgn.iloc[k][names].to_numpy(float)}
                ic[d] = rc(f, act); rv_[d] = rc(f, B["rev5"]); hit[d] = np.nanmean((np.sign(f) == np.sign(act))[~np.isnan(act)])
                for b in base: base[b][d] = rc(B[b], act); 
                x = pd.DataFrame({"f": f, "a": act, "r": B["rev5"]}).dropna().rank(); res = x.f - np.polyval(np.polyfit(x.r, x.f, 1), x.r); partial[d] = res.corr(x.a)
                if h > 1:
                    real = np.sqrt(lr2.iloc[k + 1:k + h + 1][names].mean()).to_numpy(float); fv = vol(h); tv = trail.iloc[k][names].to_numpy(float)
                    vf[d] = rc(fv, real); vt[d] = rc(tv, real)
                    y = pd.DataFrame({"f": fv, "a": real, "t": tv}).dropna().rank(); vp[d] = (y.f - np.polyval(np.polyfit(y.t, y.f, 1), y.t)).corr(y.a)
            add("skill", m, "nse", h, "rank_ic", ic); add("skill", m, "nse", h, "ic_beyond_rev5", partial); add("skill", m, "nse", h, "corr_with_rev5", rv_); add("skill", m, "nse", h, "sign_hit", hit)
            for b in base: add("baseline_on_" + m + "_dates", m, "nse", h, "rank_ic_" + b, base[b])
            if h > 1: add("vol", m, "nse", h, "vol_rankcorr_model", vf); add("vol", m, "nse", h, "vol_rankcorr_trailing20", vt); add("vol", m, "nse", h, "vol_ic_beyond_trailing", vp)
def crypto_skill():
    D = crypto_data(); O = pd.DataFrame({s: x.open for s, x in D.items()}).sort_index(); c = pd.DataFrame({s: x.close for s, x in D.items()}).sort_index()
    for m in CLEAN:
        F = cache(m, "crypto")
        for h in (4, 24, 72) if F else ():
            ic, hit, partial, vf, vt = {}, {}, {}, {}, {}; base = {k: {} for k in ("rev72h", "mom30_1", "lastsign")}
            for d, (names, r, vol) in F.items():
                j = c.index.searchsorted(d) - 1; W = c.iloc[j - 720:j + 1][names]
                if j + h >= len(c) or r.shape[1] < h: continue
                act = (c.iloc[j + h][names] / c.iloc[j][names] - 1).to_numpy(float); f = r[:, h - 1]
                B = {"rev72h": -(W.iloc[-1] / W.iloc[-73] - 1).to_numpy(float), "mom30_1": (W.iloc[-25] / W.iloc[0] - 1).to_numpy(float), "lastsign": np.sign(W.iloc[-1] / W.iloc[-2] - 1).to_numpy(float)}
                ic[d] = rc(f, act); hit[d] = np.nanmean((np.sign(f) == np.sign(act))[~np.isnan(act)])
                for b in base: base[b][d] = rc(B[b], act)
                x = pd.DataFrame({"f": f, "a": act, "r": B["rev72h"]}).dropna().rank(); partial[d] = (x.f - np.polyval(np.polyfit(x.r, x.f, 1), x.r)).corr(x.a)
                lr2 = np.log(c.iloc[j - 168:j + h + 1][names]).diff() ** 2
                vf[d] = rc(vol(h), np.sqrt(lr2.iloc[-h:].mean()).to_numpy(float)); vt[d] = rc(np.sqrt(lr2.iloc[1:-h].mean()).to_numpy(float), np.sqrt(lr2.iloc[-h:].mean()).to_numpy(float))
            add("skill", m, "crypto", h, "rank_ic", ic); add("skill", m, "crypto", h, "ic_beyond_rev72", partial); add("skill", m, "crypto", h, "sign_hit", hit)
            for b in base: add("baseline_on_" + m + "_dates", m, "crypto", h, "rank_ic_" + b, base[b])
            add("vol", m, "crypto", h, "vol_rankcorr_model", vf); add("vol", m, "crypto", h, "vol_rankcorr_trailing168h", vt)
def nifty_intraday():
    x = nifty15(); rng = np.random.default_rng(0)
    for m in CLEAN:
        F = cache(m, "nifty")
        if not F: continue
        recs = []
        for d, (names, r, _) in F.items():
            day = x[x.index.normalize() == d]
            if len(day) < 24: continue
            entry, ex = day.open.iloc[4], day.close.iloc[-1]
            recs.append((d, np.sign(r[0, -1]), ex / entry - 1, ex / day.close.iloc[3] - 1, r[0, -1], np.sign(day.close.iloc[3] / day.open.iloc[0] - 1), entry, ex))
        q = pd.DataFrame(recs, columns=["d", "s", "ret", "act", "f", "morn", "en", "ex"]).set_index("d")
        add("skill", m, "nifty15m", "rest_of_day", "sign_hit", (q.s == np.sign(q.act)).astype(float)); add("skill", m, "nifty15m", "rest_of_day", "ts_corr", ((q.f - q.f.mean()) / q.f.std()) * ((q.act - q.act.mean()) / q.act.std()))
        def pnl(sig, mult=1):
            return pd.Series([s * (b - a) * 65 - mult * (future(a, 65, "B" if s > 0 else "S", 1) + future(b, 65, "S" if s > 0 else "B", 1)) if s else 0 for s, a, b in zip(sig, q.en, q.ex)], q.index)
        base = pnl(q.s); cut = pd.Timestamp(CLEAN[m])
        rnd = np.array([pnl(rng.choice([-1, 1], len(q)))[q.index >= cut].sum() for _ in range(200)])
        for nm, s in (("model", q.s), ("always_long", pd.Series(1, q.index)), ("morning_momentum", q.morn), ("morning_reversal", -q.morn)):
            for mult in (1, 2) if nm == "model" else (1,):
                p = pnl(s, mult)[q.index >= cut]; book(m, "nifty_intraday_" + nm + ("_x2" if mult == 2 else ""), p, "fo", 250, pct=(rnd < p.sum()).mean() if nm == "model" and mult == 1 else None)
        base[base.index >= cut].rename("pnl_rs").to_csv(OUT / f"daily_nifty_{m}.csv", index_label="date")
def book(model, name, p, taxk, ppy, pct=None, note="", excess=None):
    if len(p) < 3: return
    y = len(p) / ppy; pre = p.sum() / y; yr = p.groupby(p.index.year).sum()
    after = (p.sum() - (sum(fo_tax(yr)) if taxk == "fo" else 0.208 * max(p.sum(), 0) if taxk == "eq" else taxk)) / y
    eq = p.cumsum(); dd = (eq - eq.cummax().clip(lower=0)).min()
    row(step="trade", model=model, task=name, window="clean", metric="Rs_per_yr_pre_tax", value=round(pre), t=round(stat(p)[1], 2), n=len(p), after_tax=round(after), maxDD_pct=round(dd / C * 100, 1),
        worst_period_pct=round(p.min() / C * 100, 1), pctile_vs_random=None if pct is None else round(float(pct), 3), excess_vs_ew_Rs_yr=None if excess is None else round(excess), note=note)
def futs():
    x = pd.concat(pd.read_parquet(ROOT / f"data/nse_full/fo_{y}.parquet", filters=[("inst", "==", "FUTSTK")], columns=["date", "symbol", "expiry", "open", "lot"]) for y in (2025, 2026))
    x["symbol"] = x.symbol.astype(str); return {k: g.sort_values("expiry") for k, g in x.groupby(["date", "symbol"])}
def nse_trade():
    FU = futs(); rng = np.random.default_rng(0); op = OP.ffill()
    for m in CLEAN:
        F = cache(m, "nse"); 
        if not F: continue
        for h, step in ((5, 1), (20, 4)):
            ds = [d for d in (nse_dates() if step == 1 else nse_dates()[::4]) if d in F and F[d][1].shape[1] >= h and d >= pd.Timestamp(CLEAN[m])]
            ent = [IDX.get_loc(d) + 1 for d in ds]
            if len(ds) < 4: continue
            ex = ent[1:] + [min(ent[-1] + h, len(IDX) - 1)]
            per = []
            for d, a, b in zip(ds, ent, ex):
                names, r, _ = F[d]; info = {}
                for s in names:
                    g = FU.get((IDX[a], s)); g2 = None
                    if g is not None:
                        g = g[g.expiry >= IDX[b]]
                        if len(g):
                            e = g.expiry.iloc[0]; g2 = FU.get((IDX[b], s))
                            g2 = None if g2 is None else g2[g2.expiry == e]
                    o1, o2 = op.iat[a, CL.columns.get_loc(s)], op.iat[b, CL.columns.get_loc(s)]
                    fut = None if g2 is None or not len(g2) or g.open.iloc[0] <= 0 or g2.open.iloc[0] <= 0 else (float(g.open.iloc[0]), float(g2.open.iloc[0]), int(g.lot.iloc[0]), e)
                    j = CL.columns.get_loc(s); lock = P["high"].iat[b, j] == P["low"].iat[b, j] and P["raw"].iat[b, j] > 1.045 * P["raw"].iat[b - 1, j]
                    info[s] = (o2 / o1 - 1, o1, fut, lock)
                per.append((IDX[b], names, r[:, h - 1], info))
            def sim(scores, mode, mult=1.0):
                held = {}; out = []; locks = 0
                for i, (d, names, f, info) in enumerate(per):
                    sc = scores(i, f); order = [names[j] for j in np.argsort(-np.nan_to_num(sc, nan=-1e9), kind="stable")]
                    order = [s for s in order if np.isfinite(info[s][0])]
                    new = {}; pnl = 0.0
                    if mode == "long":
                        for s in order[:10]:
                            new[s] = (C / 10, info[s][1]); pnl += C / 10 * info[s][0]
                        for s in set(new) - set(held): pnl -= mult * equity(1000, C / 10 / 1000, "B", False)
                        for s in set(held) - set(new): pnl -= mult * equity(1000, C / 10 / 1000, "S", False)
                    else:
                        for side, seq in ((1, order), (-1, order[::-1])):
                            tot = 0
                            for s in seq:
                                ft = info[s][2]
                                if ft is None: continue
                                p1, p2, lot, e = ft; n = p1 * lot
                                if n > 1.0e6: continue
                                if tot + n > 1.5 * C: break
                                tot += n; new[(s, side)] = (lot, p2, e); pnl += side * lot * (p2 - p1); locks += side < 0 and bool(info[s][3])
                                old = held.get((s, side))
                                if old is None or old[2] != e: pnl -= mult * future(p1, lot, "B" if side > 0 else "S", 3)
                                if old is not None and old[2] != e: pnl -= mult * future(old[1], old[0], "S" if side > 0 else "B", 3)
                        for k, v in held.items():
                            if k not in new: pnl -= mult * future(v[1], v[0], "S" if k[1] > 0 else "B", 3)
                    held = new; out.append((d, pnl))
                return pd.Series(dict(out)), locks
            ew = pd.Series({d: C * np.nanmean([v[0] for v in info.values()]) for d, _, _, info in per})
            ppy = 52 / step
            for mode in ("long", "ls"):
                rnd = np.array([sim(lambda i, f: rng.random(len(f)), mode)[0].sum() for _ in range(200)])
                for mult in (1, 2):
                    p, locks = sim(lambda i, f: f, mode, mult); name = f"nse_{'top10_long_equity' if mode == 'long' else 'long_short_futures'}_h{h}" + ("_x2" if mult == 2 else "")
                    note = f"random mean Rs/yr {rnd.mean() / len(p) * ppy:.0f}" + (f"; short covers on circuit-locked days {locks}" if mode == "ls" else f"; EW same exposure Rs/yr {ew.sum() / len(p) * ppy:.0f} (no cost)")
                    book(m, name, p, "eq" if mode == "long" else "fo", ppy, pct=(rnd < p.sum()).mean() if mult == 1 else None, note=note, excess=(p - ew).sum() / len(p) * ppy if mode == "long" else None)
                    if mult == 1: p.rename("pnl_rs").to_csv(OUT / f"daily_nse_{mode}_h{h}_{m}.csv", index_label="date")
def crypto_trade():
    D = crypto_data(); O = pd.DataFrame({s: x.open for s, x in D.items()}).sort_index().ffill(limit=80); rng = np.random.default_rng(0)
    fu = pd.read_parquet(ROOT / "data/crypto/funding.parquet"); fu["ts_utc"] = pd.to_datetime(fu.ts_utc).dt.tz_localize(None); fu = fu[fu.ts_utc >= "2025-08-01"]; FG = {s: g.set_index("ts_utc").rate.sort_index() for s, g in fu.groupby("symbol")}
    for m in CLEAN:
        F = {d: v for d, v in cache(m, "crypto").items() if d >= pd.Timestamp(CLEAN[m])}
        if len(F) < 4: continue
        for h in (72, 24):
            per = []
            for d, (names, r, _) in F.items():
                t2 = d + pd.Timedelta(hours=h); ret = (O.loc[t2, names] / O.loc[d, names] - 1).to_numpy(float)
                fnd = np.array([FG[s].loc[d:t2 - pd.Timedelta(minutes=1)].iloc[:].sum() if s in FG else 0.0 for s in names])
                per.append((d, r[:, h - 1], ret, fnd))
            def sim(sc, mult=1.0):
                out, tax = [], 0.0
                for i, (d, f, ret, fnd) in enumerate(per):
                    ok = np.flatnonzero(np.isfinite(ret)); o = ok[np.argsort(sc(f)[ok], kind="stable")]; w = C / 20      # 10 x 10, gross 1x
                    g = np.r_[w * (ret[o[-10:]] - fnd[o[-10:]]), -w * (ret[o[:10]] - fnd[o[:10]])] - mult * w * 2 * (0.0005 * 1.18 + 0.0005)
                    out.append((d, g.sum())); tax += .312 * g[g > 0].sum()
                return pd.Series(dict(out)), tax
            rnd = np.array([sim(lambda f: rng.random(len(f)))[0].sum() for _ in range(200)])
            for mult in (1, 2):
                p, tax = sim(lambda f: f, mult); net_tax = .312 * max(p.sum(), 0)
                book(m, f"crypto_10x10_h{h}" + ("_x2" if mult == 2 else ""), p, tax, 52, pct=(rnd < p.sum()).mean() if mult == 1 else None,
                     note=f"after-tax uses VDA 31.2% per winning leg, no offset; with offset would be {round((p.sum() - net_tax) / len(p) * 52)}; random mean {rnd.mean() / len(p) * 52:.0f}")
                if mult == 1: p.rename("pnl_rs").to_csv(OUT / f"daily_crypto_h{h}_{m}.csv", index_label="date")
def nifty_vol_strangle():
    i = idx_daily("Nifty 50").close; vix = idx_daily("India VIX").close; lr2 = np.log(i).diff() ** 2; rng = np.random.default_rng(0)
    paths = pd.read_pickle(ROOT / "data/nse_full/v6_paths.pkl")["NIFTY"]
    for m in CLEAN:
        F = cache(m, "niftyd")
        if not F: continue
        fv = pd.Series({d: v[2](5)[0] for d, v in F.items()}) * 252 ** .5
        real = pd.Series({d: np.sqrt(lr2.iloc[i.index.get_loc(d) + 1:i.index.get_loc(d) + 6].mean() * 252) for d in fv.index if i.index.get_loc(d) + 5 < len(i)})
        z = pd.DataFrame({"model": fv, "trailing20": np.sqrt(lr2.rolling(20).mean() * 252), "vix": vix / 100, "real": real}).dropna()
        for k in ("model", "trailing20", "vix"):
            z5 = z.iloc[::5]
            row(step="vol", model=m, task="nifty_daily", horizon=5, window="clean" if z.index[0] >= pd.Timestamp(CLEAN[m]) else "mixed", metric="vol_corr_" + k, value=round(z[k].corr(z.real), 3), n=len(z),
                note=f"non-overlap corr {z5[k].corr(z5.real):.3f} (n={len(z5)}); MAE {100 * (z[k] - z.real).abs().mean():.2f} vol pts; mean level {100 * z[k].mean():.1f} vs realised {100 * z.real.mean():.1f}")
        recs = []
        for e, off, res, _ in paths:
            if not res["naked"]: continue
            d = res["naked"][0][0]; prev = i.index[i.index.get_loc(d) - 1]
            if prev not in F or d < pd.Timestamp(CLEAN[m]): continue
            recs.append((d, sum(v for _, v in res["naked"]) * 4 * C / 3, F[prev][2](off)[0] * 252 ** .5, z.trailing20.get(prev, np.nan), vix[prev] / 100))
        q = pd.DataFrame(recs, columns=["d", "pnl", "fv", "tv", "vix"]).set_index("d").sort_index()
        if len(q) < 5: continue
        yrs = (q.index[-1] - q.index[0]).days / 365.25; past = (fv / (vix.reindex(fv.index) / 100)).expanding(20).median().shift(1)
        med = pd.Series([F and ((r.fv / r.vix) <= past.asof(r.Index - pd.Timedelta(days=1)) if past.asof(r.Index - pd.Timedelta(days=1)) == past.asof(r.Index - pd.Timedelta(days=1)) else True) for r in q.itertuples()], q.index)
        for nm, mask in (("unfiltered", q.pnl == q.pnl), ("model_vol_lt_vix", q.fv < q.vix), ("trailing_vol_lt_vix", q.tv < q.vix), ("model_ratio_below_past_median", med.astype(bool))):
            p = q.pnl.where(mask, 0.0); k = int(mask.sum())
            rnd = np.array([q.pnl.iloc[rng.choice(len(q), k, replace=False)].sum() for _ in range(2000)])
            row(step="trade", model=m, task="strangle_4x_" + nm, window="clean", metric="Rs_per_yr_pre_tax", value=round(p.sum() / yrs), t=round(stat(p.groupby(p.index.to_period("W")).sum())[1], 2), n=k,
                after_tax=round(p.sum() * (.688 if p.sum() > 0 else 1) / yrs), worst_period_pct=round(p.min() / C * 100, 1), pctile_vs_random=round(float((rnd < p.sum()).mean()), 3), note=f"tranches traded {k}/{len(q)}; tranche t-stat by week")
for f in (nse_skill, crypto_skill, nifty_intraday, nifty_vol_strangle, nse_trade, crypto_trade):
    try: f(); print("ok", f.__name__, flush=True)
    except Exception as e:
        import traceback; traceback.print_exc()
