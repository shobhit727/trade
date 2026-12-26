"""Does the 'keeps falling next day' effect exist beyond results days? Signals known at the close of t; trade open->close of t+1. Chosen on 2010-2021 only, 2022-26 read once.
Entry haircut 25 bps (measured: opening print vs 09:16-09:20 average price), 6 bps charges, 5 bps slippage a side. Shorts locked at the upper band covered next open +2%."""
import sys, itertools, numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
sys.path.insert(0, "."); from research.money_v2.costs import fo_tax
P = pd.read_pickle("data/nse_full/panel.pkl"); K = ["open", "high", "low", "close", "value"]; o, h, l, c, v = (P[k].to_numpy(np.float32) for k in K); cal = P["close"].index; T, N = c.shape; C = 21e5
def lag(a, k=1): b = np.full_like(a, np.nan); b[k:] = a[:-k]; return b
adv = pd.DataFrame(v).rolling(60, min_periods=20).median().to_numpy(np.float32); r1 = c / lag(c) - 1; r5 = c / lag(c, 5) - 1; vs = v / lag(adv); loc = (c - l) / np.maximum(h - l, 1e-6); gap = o / lag(c) - 1; hi250 = c / pd.DataFrame(c).rolling(250, min_periods=120).max().to_numpy(np.float32) - 1
vol = pd.DataFrame(r1).rolling(60, min_periods=30).std().to_numpy(np.float32); z = r1 / lag(vol)
fwd = np.full_like(c, np.nan); fwd[:-1] = c[1:] / o[1:] - 1; lk = np.zeros_like(c, bool); lk[:-1] = (c[1:] >= h[1:] * .9999) & (r1[1:] > .045); n2 = np.full_like(c, np.nan); n2[:-2] = o[2:] * 1.02 / o[1:-1] - 1; short = -np.where(lk & np.isfinite(n2), n2, fwd)
locked_low = np.zeros_like(c, bool); locked_low[:-1] = o[1:] <= l[1:] * 1.0001; locked_low[:-1] &= (gap[1:] < -.045)          # opens on the lower band: cannot sell
short = np.where(locked_low, np.nan, short); ok = (adv > 2e7) & (c > 20) & np.isfinite(short); tr = np.array(cal < "2022"); ok[: int(cal.searchsorted("2010"))] = False
S = {"fall z<-2": z < -2, "fall z<-3": z < -3, "rise z>2": z > 2, "rise z>3": z > 3, "rise z>5": z > 5, "5d fall>15%": r5 < -.15, "5d rise>20%": r5 > .2, "5d rise>35%": r5 > .35, "gap up faded": (gap > .03) & (c < o), "gap down held": (gap < -.03) & (c < o), "52w high": hi250 > -.005, "1d rise>8%": r1 > .08, "1d fall>6%": r1 < -.06}
F = {"any": True, "vol>2x": vs > 2, "vol>5x": vs > 5, "vol<1x": vs < 1, "close low": loc < .2, "close high": loc > .8}; L = {"2cr+": adv > 2e7, "20cr+": adv > 2e8}; HC = .0025
def book(m, sd, Kn=5):
    i, j = np.nonzero(m & ok); q = pd.DataFrame(dict(i=i, j=j, a=adv[i, j], x=np.abs(z[i, j]), g=(short if sd < 0 else -short)[i, j])).sort_values(["i", "x"], ascending=[True, False]).groupby("i").head(Kn)
    hc = HC if sd < 0 else 0.; sz = np.minimum(C / Kn, .01 * q.a); p = (sz * (q.g - hc - .0006 - .001) - 47).groupby(q.i).sum(); return p.reindex(range(T)).fillna(0).to_numpy(), len(q)
yr = lambda m: m.sum() / 248; ts = lambda p: p.mean() / p.std() * len(p) ** .5 if p.std() > 0 else 0; a0 = int(cal.searchsorted("2010")); R = []; D = {}
for (sn, s), (fn, f), (ln, q) in itertools.product(S.items(), F.items(), L.items()):
    m = s & f & q
    for sd in (-1, 1):
        if (m & ok)[tr].sum() < 300: continue
        g = np.where(m & ok, short * (1 if sd < 0 else -1), np.nan); p, n = book(m, sd); k = f"{'short' if sd<0 else 'long'} | {sn} | {fn} | {ln}"; D[k] = p; a, b = p[a0:][tr[a0:]], p[a0:][~tr[a0:]]
        R.append((k, n, np.nanmean(g[tr]) * 1e4, ts(a), a.sum() / len(a) * 248 / 1e5, np.nanmean(g[~tr]) * 1e4, ts(b), b.sum() / len(b) * 248 / 1e5))
R = pd.DataFrame(R, columns="rule n gross_tr t_tr L_tr gross_te t_te L_te".split()).sort_values("t_tr", ascending=False); R.round(3).to_csv("research/money_v3/v12_intraday_drift/scan.csv", index=False)
pd.set_option("display.width", 220); pd.set_option("display.max_colwidth", 60); print("rules", len(R), "| universe open->close short, gross bps train/test", round(np.nanmean(np.where(ok, short, np.nan)[tr]) * 1e4, 1), round(np.nanmean(np.where(ok, short, np.nan)[~tr]) * 1e4, 1)); print(R.head(16).round(2).to_string(index=False)); print("rank corr train t vs test t", round(R.t_tr.corr(R.t_te, method="spearman"), 2), "| positive in test", round((R.L_te > 0).mean(), 2), "of top 16:", int((R.head(16).L_te > 0).sum()))
b = R.iloc[0].rule; p = pd.Series(D[b], cal)["2010":]; print("best by training:", b, (p.groupby(p.index.year).sum() / 1e5).round(1).to_dict())
