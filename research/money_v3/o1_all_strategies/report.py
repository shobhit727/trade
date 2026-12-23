"""Pooled tables, persistence, FDR and the deployable books from data/<market>/chunk_*.pkl. python report.py"""
import sys, pickle, math
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).parent; ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(ROOT)]
import run, specs
CAP = 2_100_000.0
TAXR = {"nse": 0.208, "crypto": 0.312}
ANN = {"nse": 248, "crypto": 365}
BK = ("optimised", "default", "random")

def taxed(y, rate):
    cf, out = 0.0, []
    for p in y:
        n = p + cf; cf = min(n, 0); out.append(p - max(n, 0) * rate)
    return np.array(out)

def stats(x, mkt):
    a = ANN[mkt]; yr = x.groupby(x.index.year)
    yrs = len(x) / a; comp = yr.apply(lambda s: np.prod(1 + s) - 1); e = np.cumprod(1 + x.values)
    cagr = np.prod(1 + taxed(comp.values, TAXR[mkt])) ** (1 / yrs) - 1
    s = yr.sum() * CAP; tot = s.sum()
    return dict(rs_pre=x.mean() * a * CAP, rs_post=taxed(s.values, TAXR[mkt]).sum() / yrs, cagr_post=cagr, sharpe=x.mean() / x.std() * math.sqrt(a) if x.std() > 0 else 0,
                t=x.mean() / x.std() * math.sqrt(len(x)) if x.std() > 0 else 0, dd=(e / np.maximum.accumulate(np.maximum(e, 1)) - 1).min(), worst=x.min(),
                top_year=s.max() / tot if tot > 0 else float("nan"))

def line(x, mkt):
    s = stats(x, mkt)
    return (f"pre-tax Rs {s['rs_pre']/1e5:6.2f}L/yr | after-tax Rs {s['rs_post']/1e5:6.2f}L/yr | CAGR after tax {s['cagr_post']*100:6.1f}% | Sharpe {s['sharpe']:5.2f} t {s['t']:5.2f} "
            f"| maxDD {s['dd']*100:6.1f}% worst day {s['worst']*100:6.1f}% | best year/total {s['top_year']:.2f}")

def bh_count(p, q=0.05):
    p = np.sort(p); m = len(p)
    ok = np.flatnonzero(p <= q * np.arange(1, m + 1) / m)
    return 0 if len(ok) == 0 else int(ok[-1]) + 1

def pval(z): return np.array([0.5 * math.erfc(v / math.sqrt(2)) for v in z])

def market(mkt):
    files = sorted((HERE / "data" / mkt).glob("chunk_*.pkl"))
    res = []; ss = sn = 0
    for f in files:
        d = pickle.load(open(f, "rb")); res += d["res"]; ss = ss + d["ss"].astype(float); sn = sn + d["sn"].astype(float); names = d["names"]
    inst, cal, wins = run.build(mkt); I_of = {i.sym: i for i in inst}
    S, W, a = len(names), len(wins), ANN[mkt]
    el = np.array([r["el"] for r in res]); wn = np.array([r["wn"] for r in res], float); n = np.array([r["n"] for r in res], float)
    G = {k: np.stack([r[k] for r in res]) for k in ("sum", "sq", "tim", "trades", "nullz", "bht", "score", "wsum", "wsq")}
    syms = [r["sym"] for r in res]
    print(f"\n================ {mkt.upper()} ================")
    print(f"chunks {len(files)} instruments {len(res)} strategies {S} pairs {len(res)*S} pair-windows {int(el.sum())*S} "
          f"optimiser evaluations {int(el.sum())*S*specs.N:,} (distinct full-history backtests <= {len(res)*S*specs.N:,}); test {wins[0][1].date()}..{cal[-1].date()}")
    # (1) per strategy, pooled
    mean = G["sum"] / n[:, None, None]; var = np.maximum(G["sq"] / n[:, None, None] - mean ** 2, 0)
    sh = np.where(var > 1e-14, mean / np.sqrt(np.maximum(var, 1e-14)) * math.sqrt(a), 0)
    ret = G["sum"].sum(0) / n.sum() * a
    t = pd.DataFrame({"strategy": names})
    for b in range(3): t[f"ret_{BK[b][:3]}%"] = ret[:, b] * 100
    for b in range(3): t[f"sharpe_{BK[b][:3]}"] = sh[:, :, b].mean(0)
    t["opt>def"] = (sh[:, :, 0] > sh[:, :, 1]).mean(0); t["opt>rnd"] = (sh[:, :, 0] > sh[:, :, 2]).mean(0); t["time_in_mkt_opt"] = G["tim"][:, :, 0].mean(0)
    t.round(3).to_csv(HERE / f"per_strategy_{mkt}.csv", index=False)
    bh_ret = sum(r["bh"][0] for r in res) / n.sum() * a
    bh_sh = np.mean([(r["bh"][0] / r["n"]) / math.sqrt(max(r["bh"][1] / r["n"] - (r["bh"][0] / r["n"]) ** 2, 1e-14)) * math.sqrt(a) for r in res])
    print(f"(1) pooled over all pairs: ann. net return opt {ret[:,0].mean()*100:.2f}% def {ret[:,1].mean()*100:.2f}% rnd {ret[:,2].mean()*100:.2f}% | buy&hold {bh_ret*100:.2f}%")
    print(f"    mean pair Sharpe opt {sh[:,:,0].mean():.3f} def {sh[:,:,1].mean():.3f} rnd {sh[:,:,2].mean():.3f} | buy&hold {bh_sh:.3f}")
    print(f"    strategies where opt Sharpe > default: {int((t.sharpe_opt > t.sharpe_def).sum())}/{S}; > random: {int((t.sharpe_opt > t.sharpe_ran).sum())}/{S}; opt ann. return > default: {int((t['ret_opt%'] > t['ret_def%']).sum())}/{S}")
    print("    best 6 by pooled optimised Sharpe:\n" + t.sort_values("sharpe_opt", ascending=False).head(6).round(3).to_string(index=False))
    # (2) persistence
    for b in range(3):
        wm = G["wsum"][:, :, b, :] / np.maximum(wn[:, None, :], 1); wv = G["wsq"][:, :, b, :] / np.maximum(wn[:, None, :], 1) - wm ** 2
        test = np.where(wv > 1e-12, wm / np.sqrt(np.maximum(wv, 1e-12)) * math.sqrt(a), np.nan)
        tr = G["score"][:, :, b, :].astype(float)
        m = np.isfinite(tr) & np.isfinite(test) & (wn[:, None, :] > 0)
        x, y, w = tr[m], test[m], np.broadcast_to(np.arange(W), tr.shape)[m]
        df = pd.DataFrame(dict(x=x, y=y, w=w)); r = df.groupby("w")[["x", "y"]].rank(pct=True); r -= r.groupby(df.w).transform("mean")
        q = pd.qcut(df.x.rank(method="first"), 10, labels=False); dec = df.y.groupby(q).mean()
        print(f"(2) {BK[b]:9s} train score vs next-window Sharpe: n={len(x):,} pearson {np.corrcoef(x,y)[0,1]:.3f} within-window rank corr {np.corrcoef(r.x,r.y)[0,1]:.3f} "
              f"| next Sharpe by train decile 1/5/10: {dec.iloc[0]:.2f}/{dec.iloc[4]:.2f}/{dec.iloc[9]:.2f} (train {x[q==0].mean():.2f}/{x[q==4].mean():.2f}/{x[q==9].mean():.2f})")
    # (3) FDR
    for b in range(3):
        v = (G["trades"][:, :, b] >= 5) & (n[:, None] >= 250) & np.isfinite(G["nullz"][:, :, b]) & np.isfinite(G["bht"][:, :, b])
        p1, p2 = pval(G["bht"][:, :, b][v]), pval(G["nullz"][:, :, b][v]); m = len(p1); both = np.maximum(p1, p2)
        print(f"(3) {BK[b]:9s} tested pairs {m:,} (chance at p<.05: {int(.05*m):,}) | beat B&H raw {int((p1<.05).sum()):,}, BH q<.05 {bh_count(p1)} | "
              f"beat shifted-signal null raw {int((p2<.05).sum()):,}, BH {bh_count(p2)} | both raw {int((both<.05).sum()):,}, BH {bh_count(both)}")
    # (4) books
    cache = {}
    def positions(ii, s, k):
        key = (ii, s, k)
        if key not in cache:
            I = I_of[syms[ii]]; p = specs.CAT[names[s]][0](I.o, I.h, I.l, I.c, I.v, I.m, SAMP[names[s]][k])
            cache[key] = np.maximum(p, 0) if mkt == "nse" else p
        return cache[key]
    SAMP = {nm: specs.samples(nm) for nm in names}
    def slot(ii, s, k, w, mult=1.0):
        I = I_of[syms[ii]]; _, aa, b, _ok = run.bounds(I, wins)[w]
        P = positions(ii, s, k); pos = np.zeros(len(I.c), np.int8); pos[aa - 1:b - 1] = P[aa - 1:b - 1]
        r = run.net(I, pos, mult)[aa:b]
        if pos[b - 2] != 0: r[-1] -= I.sc[b - 1] * mult
        full = np.zeros(len(cal)); exp = np.zeros(len(cal)); ix = cal.get_indexer(I.dates[aa:b]); full[ix] = r; exp[ix] = pos[aa - 1:b - 1]
        return full, exp
    mask = np.zeros(len(cal), bool)
    for tr, aa, b in wins: mask |= (cal >= aa) & (cal < b)
    out = lambda v: pd.Series(v[mask], index=cal[mask])
    def book(picks, mult=1.0):
        tot = np.zeros(len(cal)); ex = np.zeros(len(cal)); rows = []
        for w, lst in enumerate(picks):
            for ii, s, k in lst:
                r, e = slot(ii, s, k, w, mult); tot += r / 20; ex += e / 20
                rows.append((w, syms[ii], names[s], np.prod(1 + r) - 1, r.max(), r.min()))
        return out(tot), out(ex), rows
    def top20(b):
        sc = G["score"][:, :, b, :]; picks = []
        for w in range(W):
            x = np.where(np.isfinite(sc[:, :, w]), sc[:, :, w], -np.inf); best = x.argmax(1); bv = x[np.arange(len(res)), best]
            order = np.argsort(-bv, kind="stable")[:20]
            picks.append([(int(i), int(best[i]), int(G["choice"][i, best[i], b, w])) for i in order if np.isfinite(bv[i])])
        return picks
    G["choice"] = np.stack([r["choice"] for r in res])
    print("(4) books, Rs 21L, 20 slots, whole costs; after tax at", TAXR[mkt])
    books = {}
    for b in range(3):
        picks = top20(b); x, ex, rows = book(picks); books[BK[b]] = x
        print(f"    top20 {BK[b]:9s}: {line(x, mkt)} | net exposure mean {ex.mean():.2f} range {ex.min():.2f}..{ex.max():.2f}")
        if b == 0:
            opt_picks, opt_rows, opt_ex = picks, rows, ex
    x2 = book(opt_picks, 2.0)[0]; print(f"    top20 optimised x2 cost: {line(x2, mkt)}")
    # top-5 strategies by mean training score
    sc = G["score"][:, :, 0, :].astype(float); five = []; all5 = np.zeros(len(cal))
    with np.errstate(invalid="ignore"):
        cnt = np.isfinite(sc).sum(0); avg = np.where(cnt >= min(50, len(res)), np.nansum(sc, 0) / np.maximum(cnt, 1), -np.inf)
    day = np.where(sn > 0, ss / np.maximum(sn, 1), 0)
    for w, (tr, aa, b) in enumerate(wins):
        top = np.argsort(-avg[:, w])[:5]; used = set(); lst = []
        for s in top:
            got = 0
            for i in np.argsort(-np.nan_to_num(sc[:, s, w], nan=-np.inf)):
                if got == 4 or not np.isfinite(sc[i, s, w]): break
                if int(i) not in used: used.add(int(i)); lst.append((int(i), int(s), int(G["choice"][i, s, 0, w]))); got += 1
        five.append(lst); m = (cal >= aa) & (cal < b); all5[m] = day[top][:, m].mean(0)
    x5 = book(five)[0]; print(f"    top5 strategies x their 4 best instruments: {line(x5, mkt)}")
    print(f"    top5 strategies averaged over ALL instruments (not tradeable at 21L): {line(out(all5), mkt)}")
    print("    strategies picked most:", pd.Series([names[s] for l in five for _, s, _ in l]).value_counts().head(6).to_dict())
    # benchmarks on the same days
    ew = np.zeros(len(cal)); c = np.zeros(len(cal))
    for r in res:
        I = I_of[r["sym"]]
        g = np.r_[0.0, I.c[1:] / I.c[:-1] - 1] if mkt == "nse" else I.x.copy()
        if I.dead: g[-1] = (1 + g[-1]) * 0.5 - 1
        for _, aa, b, ok in run.bounds(I, wins):
            if ok: ix = cal.get_indexer(I.dates[aa:b]); ew[ix] += g[aa:b]; c[ix] += 1
    ew = out(ew / np.maximum(c, 1)); print(f"    equal-weight universe (no costs): {line(ew, mkt)}")
    if mkt == "nse":
        ix = pd.concat([pd.read_parquet(f, columns=["date", "index", "close"]) for f in sorted((ROOT / "data/nse_full").glob("idx_*.parquet"))])
        k = ix["index"].astype(str).str.lower().str.replace("s&p ", "").str.replace("cnx", "nifty")
        s = ix[k == "nifty 500"].assign(date=lambda d: pd.to_datetime(d.date)).drop_duplicates("date").set_index("date").close.astype(float).sort_index()
        r500 = s.pct_change().dropna()
        print(f"    NIFTY 500 price from {r500.index[0].date()}: {line(r500, mkt)}")
        for nm, x in (("top20 opt", books["optimised"]), ("EW", ew), ("top5x4", x5)): print(f"    same span {nm}: {line(x[x.index >= r500.index[0]], mkt)}")
    else:
        btc = I_of["BTCUSDT"]; g = pd.Series(btc.x, index=btc.dates).reindex(cal).fillna(0); print(f"    BTC perp hold: {line(out(g.values), mkt)}")
    yr = lambda x: x.groupby(x.index.year).sum() * 100
    print("    yearly % (simple sum):\n" + pd.DataFrame({"opt": yr(books["optimised"]), "def": yr(books["default"]), "rnd": yr(books["random"]), "top5": yr(x5), "EW": yr(ew)}).round(1).to_string())
    # data sanity
    rows = pd.DataFrame(opt_rows, columns=["w", "sym", "strategy", "window_ret", "best_day", "worst_day"])
    print("    sanity: best slot-windows\n" + rows.nlargest(6, "window_ret").round(3).to_string(index=False))
    print("    sanity: worst slot-windows\n" + rows.nsmallest(3, "window_ret").round(3).to_string(index=False))
    print(f"    share of total slot P&L from best 10 of {len(rows)} slot-windows: {rows.window_ret.nlargest(10).sum()/rows.window_ret.sum():.2f}; max single-day slot return {rows.best_day.max():.2f}")
    books["optimised"].rename("pnl_rs").mul(CAP).rename_axis("date").to_csv(HERE / "data" / f"daily_{mkt}.csv")

def coverage():
    rows = []
    for nm, (k, ps, status, note) in specs.CAT.items():
        rng = "; ".join(f"{p[0]}={p[1]} [{p[2]}..{p[3]}]" if p[4] != "x" else f"{p[0]}={p[1]} fixed" for p in ps)
        rows.append((nm, "" if k is None else "kernels." + k.__name__, rng, status, note))
    rows += [(nm, k or "", p, st, note) for nm, (k, p, st, note) in specs.OTHER.items()]
    t = pd.DataFrame(rows, columns=["strategy", "kernel", "parameters (default [range])", "status", "note"])
    if (HERE / "parity.csv").exists():
        t = t.merge(pd.read_csv(HERE / "parity.csv")[["strategy", "worst_agreement_3_paramsets"]], on="strategy", how="left")
    t.to_csv(HERE / "coverage.csv", index=False); print(t.status.value_counts().to_dict(), len(t))

if __name__ == "__main__":
    coverage()
    for m in ("crypto", "nse"):
        if list((HERE / "data" / m).glob("chunk_*.pkl")): market(m)
