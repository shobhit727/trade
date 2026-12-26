"""Top scan rules with fills that could really happen: no same-day trade in trade-to-trade (BE/BZ) names, no buying a stock that opens at its upper limit, no signal-day lock."""
import glob; src = open("research/money_v3/v12_intraday_drift/scan.py").read().split("def book(")[0]; exec(src)
s = pd.concat([pd.read_parquet(f, columns=["date", "symbol", "series"]) for f in sorted(glob.glob("data/nse_full/cm_20[12]*.parquet"))]); s = s[s.series.str.strip().isin(["BE", "BZ"])]; SM = pd.read_pickle("data/events/symmap.pkl"); col = {k: i for i, k in enumerate(P["close"].columns)}
sy = s.symbol.str.strip(); s["j"] = [col.get(a, col.get(SM.get(a, ""), -1)) for a in sy]; s["i"] = cal.get_indexer(pd.to_datetime(s.date)); s = s[(s.i > 0) & (s.j >= 0)]; be = np.zeros_like(c, bool); be[s.i.to_numpy() - 1, s.j.to_numpy()] = True
up = np.zeros_like(c, bool); up[:-1] = (o[1:] >= h[1:] * .9999) & (gap[1:] > .015); sl = (c >= h * .9999) & (r1 > .018)
def bk(m, sd, x=.0010, hc=.0025, Kn=5):
    i, j = np.nonzero(m & ok); q = pd.DataFrame(dict(i=i, a=adv[i, j], x=np.abs(z[i, j]), g=(short if sd < 0 else -short)[i, j])).sort_values(["i", "x"], ascending=[True, False]).groupby("i").head(Kn); p = (np.minimum(C / Kn, .01 * q.a) * (q.g - (hc if sd < 0 else 0) - .0006 - x) - 47).groupby(q.i).sum(); return pd.Series(p.reindex(range(T)).fillna(0).to_numpy(), cal), len(q)
def show(n, m, sd, **k):
    p, w = bk(m, sd, **k); f = [f"{p[a:b].sum()/len(p[a:b])*248/1e5:6.2f} t{p[a:b].mean()/max(p[a:b].std(),1e-9)*len(p[a:b])**.5:5.1f}" for a, b in (("2010", "2016"), ("2017", "2021"), ("2022", "2024"), ("2025", "2026"))]; print(f"{n:52s} n{w:6d} | " + " | ".join(f))
print("pre-tax L/yr, t:  2010-16 | 2017-21 | 2022-24 | 2025-26")
A = (r5 > .2) & (vs < 1); show("LONG 5d rise>20%, low volume: as scanned", A, 1); show("  no trade-to-trade", A & ~be, 1); show("  and not opening at the limit", A & ~be & ~up, 1); show("  and signal day not locked", A & ~be & ~up & ~sl, 1)
B = (gap > .03) & (c < o) & (loc < .2); show("SHORT faded gap-up closing low: as scanned", B, -1); show("  no trade-to-trade", B & ~be, -1); show("  Rs 20cr+", B & ~be & (adv > 2e8), -1); show("  10 names", B & ~be, -1, Kn=10); show("  at opening print", B & ~be, -1, hc=0.)
D_ = (r5 < -.15) & (loc < .2); show("LONG 5d fall>15% closing low, Rs 20cr+", D_ & ~be & (adv > 2e8), 1); show("LONG gap down held, low volume", (gap < -.03) & (c < o) & (vs < 1) & ~be & ~up, 1)
G = (r1 < -.06) & (vs > 2); show("SHORT 1d fall>6% on volume, any reason", G & ~be, -1)
