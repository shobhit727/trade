"""Bet sizing for the pooled same-day short book. DESIGNED ON 2010-2021 ONLY; the 2022+ rows are not read here.
Maths: a trade with mean mu and variance s^2 deserves size ~ (mu - cost)/s^2 (Kelly). Edge is modelled as k_src * sigma (one number per source, estimated only from earlier years, shrunk to the pooled value). Optional NIFTY futures hedge removes the shared market move."""
import sys, numpy as np, pandas as pd; sys.path.insert(0, "."); C = 21e5
def load(): x = pd.read_pickle("data/events/short_x.pkl"); return x.assign(g=x.g - .0025, y=x.d.dt.year)       # 25 bps: opening print -> 09:16-09:20 average
COST = .00035 + .0010; HC = .0003 + .0002      # futures round trip: STT on the sell side, charges, 1 bp a side
def edges(x, y, shrink=300):                                           # k = mean(g)/mean(sigma) per source from years before y, with n/(n+shrink) weight on own data
    p = x[x.y < y]; pool = p.g.sum() / p.sig.sum(); return {s: (lambda n, a: (n * a + shrink * pool) / (n + shrink))(len(q), q.g.sum() / q.sig.sum()) for s, q in p.groupby("src")}
def size(x, how, lam=1., gross=2., name=.2, K=99):
    x = x.copy()
    if how in ("equal", "invvol", "invvar"): w = {"equal": 1 + 0 * x.sig, "invvol": .025 / x.sig, "invvar": (.025 / x.sig) ** 2}[how] * .2
    else:
        k = pd.Series(np.nan, x.index); x = x.reset_index(drop=True); k = np.zeros(len(x))
        for y in sorted(x.y.unique()):
            e = edges(x, y) if (x.y < y).sum() > 200 else {}; m = (x.y == y).to_numpy(); k[m] = x[m].src.map(e).fillna(0).astype(float)
        x["mu"] = k * x.sig - COST; w = lam * np.maximum(x.mu, 0) / x.sig ** 2 * .05
    x["w"] = np.minimum(w, name); x = x.sort_values(["d", "w"], ascending=[True, False]); x = x.groupby(["d", "j"], as_index=False).first() if x.duplicated(["d", "j"]).any() else x      # same stock from two sources: one position
    x = x.sort_values(["d", "w"], ascending=[True, False]).groupby("d").head(K); t = x.groupby("d").w.transform("sum"); x["w"] *= np.minimum(1, gross / t.clip(lower=1e-9)); x["z"] = np.minimum(x.w * C, .01 * x.adv); return x[x.z > 5e4]
def pnl(x, hedge=0., cost=COST):
    p = (x.z * (x.g - cost) - 47).groupby(x.d).sum()
    if hedge: m = x.groupby("d").mkt.first().fillna(0); z = x.groupby("d").z.sum() * hedge; p = p + z * (m - HC)
    return p
def stats(p, cal): p = p.reindex(cal).fillna(0); e = p.cumsum(); return p.sum() / len(p) * 248 / 1e5, p.mean() / p.std() * len(p) ** .5, p.mean() / p.std() * 248 ** .5, (e - e.cummax()).min() / C * 100, p.min() / C * 100
def book5(x, rank, K=5, gross=1., name=.2):
    """Equal bets: each source first offers its own top 5 (results: biggest fall; gap: biggest move in its own volatility; ban: all), then K names a day by `rank`."""
    import hashlib
    x = x.assign(h=[hashlib.blake2b(f"{a}|{b}".encode(), digest_size=6).hexdigest() for a, b in zip(x.d.dt.date, x.s)]).sort_values(["d", "src", "st", "h"], ascending=[True, True, False, True]); x["r"] = x.groupby(["d", "src"]).cumcount(); x = x[x.r < 5]
    pr = {"ban": 0, "results": 1, "gap": 2}; x["p"] = x.src.map(pr); by = {"hash": ["d", "h"], "source": ["d", "p", "r", "h"], "turns": ["d", "r", "p", "h"], "volatile": ["d", "v", "h"], "calm": ["d", "sig", "h"]}[rank]; x["v"] = -x.sig
    x = x.sort_values(["d", "p"]).drop_duplicates(["d", "s"]).sort_values(by).groupby("d").head(K); x["w"] = np.minimum(name, gross / x.groupby("d").s.transform("size")); return x.assign(z=np.minimum(x.w * C, .01 * x.adv))
if __name__ == "__main__":
    cal = pd.read_pickle("data/nse_full/panel.pkl")["close"].index; X = load(); X = X[X.d < "2022"]; cal = cal[(cal >= "2010") & (cal < "2022")]; print("2010-21 only.  L/yr pre-tax, t, Sharpe, DD%, worst day% | scaled to 10% DD")
    for K, gr, nm in ((5, 1., .2), (10, 2., .2), (5, 1., .34)):
        for rk in ("hash", "source", "turns", "volatile", "calm"):
            for hd in (0., .5): s = stats(pnl(book5(X, rk, K, gr, nm), hd), cal); print(f"names {K:2d} gross {gr} per name {nm:.2f} rank {rk:9s} hedge {hd} {s[0]:6.2f} {s[1]:5.1f} {s[2]:5.2f} {s[3]:6.1f} {s[4]:6.1f} | {s[0]*10/-s[3]:5.2f}")
