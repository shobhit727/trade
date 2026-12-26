"""Auction trade as it could be sent: limit orders fixed BEFORE the match on N F&O stocks picked by a hash the evening before; whoever is filled is filled; the market-open guess carries an error; out at the close.
Sell limit = prev close x (1 + market guess + k sigma), buy limit the mirror. A fill needs the auction price to beat the limit by 5 bps. No choice by the final price anywhere."""
import sys, hashlib, numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore"); sys.path.insert(0, "."); from research.money_v2.costs import fo_tax
P = pd.read_pickle("data/nse_full/panel.pkl"); o, h, l, c, v = (P[k].to_numpy(np.float64) for k in ("open", "high", "low", "close", "value")); cal = P["close"].index; nm = P["close"].columns; fo = np.load("data/events/fomem.npy").astype(bool); C = 21e5
pc = np.vstack([np.full((1, c.shape[1]), np.nan), c[:-1]]); raw = o / pc - 1; gap = np.where(fo & (np.abs(raw) < .15), raw, np.nan); med = np.nanmedian(gap, axis=1); oc = c / o - 1; sig = pd.DataFrame(np.where(fo, oc, np.nan)).rolling(60, min_periods=30).std().shift(1).to_numpy(); adv = pd.DataFrame(v).rolling(60, min_periods=20).median().shift(1).to_numpy()
i0, i1 = int(cal.searchsorted("2016")), int(cal.searchsorted("2022")); rng = np.random.default_rng(1); err = rng.normal(size=len(cal))
rank = {t: np.array([int(hashlib.blake2b(f"{cal[t].date()}|{s}".encode(), digest_size=5).hexdigest(), 16) if fo[t, j] else 0 for j, s in enumerate(nm)]) for t in range(i0, len(cal))}
def run(k=.5, N=40, noise=.001, slip=5, per=2e5, a=i0, b=len(cal), side=0, big=0, cap=2.):
    out = np.zeros(len(cal)); g = []; net = []
    for t in range(a, b):
        ok = np.nonzero(np.isfinite(sig[t]) & np.isfinite(oc[t]) & np.isfinite(gap[t]) & (adv[t] > big))[0]; ok = ok[np.argsort(rank[t][ok])][:N]; guess = med[t] + noise * err[t]; sl = guess + k * sig[t, ok]; bl = guess - k * sig[t, ok]
        s = ok[(gap[t, ok] > sl + .0005)] if side <= 0 else ok[:0]; q = ok[(gap[t, ok] < bl - .0005)] if side >= 0 else ok[:0]; e = np.r_[-oc[t, s], oc[t, q]]
        if len(e): w = min(per, cap * C / len(e)); out[t] = (w * (e - .00035 - slip / 1e4) - 47).sum(); g += list(e); net.append((len(q) - len(s)) * w / C)
    p = pd.Series(out, cal)[cal[a]:cal[b - 1]]; return p, np.mean(g) * 1e4, len(g) / len(p), np.std(net)
def show(n, **kw):
    p, g, m, net = run(**kw); f = lambda s: f"{s.sum()/len(s)*248/1e5:6.2f} t{s.mean()/s.std()*len(s)**.5:5.1f}"; q = p["2022":]; Y = q.groupby(q.index.year).sum(); e = q.cumsum(); print(f"{n:44s} {g:4.0f}bps {m:4.1f}/day net {net:.2f} | " + " | ".join(f(s) for s in (p[:"2021"], p["2022":"2024"], p["2025"], p["2026"])) + f" | 22-26 taxed {(q.sum()-sum(fo_tax(Y)))/len(q)*248/1e5:5.2f} DD {(e-e.cummax()).min()/C*100:4.0f}% worst {q.min()/C*100:4.1f}%"); return p
print("pre-tax L/yr, t: 2016-21 | 2022-24 | 2025 | 2026")
b = show("BASE k .5, 40 stocks, 10 bps guess error"); show("perfect guess", noise=0.); show("guess error 30 bps", noise=.003); show("total slippage 10 bps", slip=10); show("total slippage 15 bps", slip=15); show("k 0.25", k=.25); show("k 1.0", k=1.); show("k 1.5", k=1.5); show("80 stocks", N=80); show("all F&O stocks", N=999); show("only big: Rs 200cr+ a day", big=2e9); show("  smaller F&O: 80 stocks, k 1, 10 bps", N=80, k=1., slip=10); show("sell side only", side=-1); show("buy side only", side=1)
b.to_csv("research/money_v3/v15_auction/daily.csv"); print("2026 by month Rs k:", (b["2026"].resample("ME").sum() / 1e3).round(0).astype(int).tolist()); m = med; print("gross bps by year (all stocks beyond .5 sigma):", {y: round(float(np.nanmean(np.where(np.abs(gap - med[:, None]) > .5 * sig, -np.sign(gap - med[:, None]) * oc, np.nan)[(cal.year == y)]) * 1e4), 1) for y in range(2011, 2027)})
