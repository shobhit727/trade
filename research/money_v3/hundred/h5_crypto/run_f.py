"""C19 stress: INR/USDT premium reversion on CoinDCX with honest fills, TDS lock-up and per-trade VDA tax."""
import numpy as np, pandas as pd
from numba import njit
from lib import *
d = pd.read_parquet(X / "coindcx_I-USDT_INR_1h.parquet"); d.index = pd.to_datetime(d.time, unit="ms")
d = d[~d.index.duplicated()].sort_index()
idx = pd.date_range("2021-12-16", "2026-11-30 23:00", freq="h"); U = d.reindex(idx)
fx = pd.read_csv(ROOT / "data/nse_proxies/usdinr=x_1d.csv"); t = fx.iloc[:, 0]
t = pd.to_datetime(t, unit="ms") if np.issubdtype(t.dtype, np.number) else pd.to_datetime(t)
fxs = pd.Series(fx["close"].to_numpy(), index=t.dt.tz_localize(None).dt.normalize()); fxs = fxs[~fxs.index.duplicated()].shift(1).reindex(idx.normalize(), method="ffill").to_numpy()
pr = pd.Series(U.close.to_numpy() / fxs - 1, index=idx).ffill(limit=6)
o, h, l, c, v = (U[k].to_numpy(np.float64) for k in ("open", "high", "low", "close", "volume"))
print("median hourly volume USDT", round(np.nanmedian(v)), "= Rs", round(np.nanmedian(v * c)), " hours with a print", round(float(np.isfinite(c).mean()), 3))

@njit
def run(o, h, l, c, v, z, ze, zx, fee, thr, lag, part):
    """limit orders at the signal hour's close, valid for one hour, filled only if price trades `thr` through.
    fill size capped at `part` of that hour's volume. returns trades (exit_i, return_net_of_fees, fraction_filled, entry_i)."""
    n = len(c); tr = np.zeros((20000, 4)); k = 0; pos = False; ep = 0.0; frac = 0.0; ei = 0
    for i in range(1, n - 1 - lag):
        e = i + 1 + lag
        if not (np.isfinite(z[i]) and np.isfinite(c[i]) and np.isfinite(l[e])): continue
        lim = c[i]
        if not pos and z[i] < -ze and l[e] < lim * (1 - thr):
            frac = min(1.0, part * v[e] * lim / 2100000.0); pos = True; ep = lim; ei = e
        elif pos and z[i] > zx and h[e] > lim * (1 + thr) and e > ei:
            tr[k, 0] = e; tr[k, 1] = lim / ep - 1 - 2 * fee; tr[k, 2] = frac; tr[k, 3] = ei; k += 1; pos = False
    if pos: tr[k, 0] = n - 1; tr[k, 1] = o[ei] / ep - 1 - 2 * fee; tr[k, 2] = frac; tr[k, 3] = ei; k += 1
    return tr[:k]

def summ(tr, a, b):
    ex = idx[tr[:, 0].astype(int)]; m = (ex >= a) & (ex < b); r = tr[m, 1] * tr[m, 2]; ex = ex[m]
    days = pd.date_range(a, min(b, idx[-1]), freq="D"); s = pd.Series(r, index=ex.normalize()).groupby(level=0).sum().reindex(days, fill_value=0)
    y = len(days) / 365.25
    pre = r.sum() / y * CAP; no = pre - r[r > 0].sum() * TAX / y * CAP
    tds = (tr[m, 2] * 0.01).sum() / y      # fraction of capital withheld per year by s.194S
    return tstat(s.to_numpy()), pre, no, tds, len(r) / y, s

A, B = pd.Timestamp("2022-01-01"), pd.Timestamp("2025-01-01")
rows = []
Z = {L: ((pr - pr.rolling(L).mean()) / pr.rolling(L).std()).to_numpy() for L in (24, 72, 168, 720)}
for fee in (0.0005, 0.002):
    for thr in (0.0005, 0.001, 0.003):
        for L in Z:
            for ze in (0.5, 1.0, 2.0, 3.0):
                for zx in (-0.5, 0.0, 1.0):
                    tr = run(o, h, l, c, v, Z[L], ze, zx, fee, thr, 0, 0.1)
                    a = summ(tr, A, B); b = summ(tr, B, TEND)
                    rows.append((fee, thr, L, ze, zx, a[0], a[1], b[0], b[1], b[2], b[3], b[4]))
r = pd.DataFrame(rows, columns="fee thr L ze zx t_tr pre_tr t_te pre_te nooff_te tds_te n_te".split())
r.to_csv(HERE / "variants/C19_stress.csv", index=False, float_format="%.5g")
for fee in (0.0005, 0.002):
    for thr in (0.0005, 0.001, 0.003):
        s = r[(r.fee == fee) & (r.thr == thr)]; q = s.loc[s.t_tr.idxmax()]
        print(f"fee {fee} through {thr}: L{int(q.L)} z{q.ze} x{q.zx} t {q.t_tr:.2f}/{q.t_te:.2f} test pre {q.pre_te/1e5:.2f}L no-offset {q.nooff_te/1e5:.2f}L TDS {q.tds_te:.1f}x capital/yr trades/yr {q.n_te:.0f}")
# headline row: 20bp fee, 10bp through (frozen choice on train), plus one extra hour of delay
s = r[(r.fee == 0.002) & (r.thr == 0.001)]; q = s.loc[s.t_tr.idxmax()]
for lag in (0, 1):
    tr = run(o, h, l, c, v, Z[int(q.L)], q.ze, q.zx, 0.002, 0.001, lag, 0.1); b = summ(tr, B, TEND); a = summ(tr, A, B)
    print("headline lag", lag, "t", round(a[0], 2), round(b[0], 2), "pre", round(b[1]), "nooff", round(b[2]), "avg filled", round(float(tr[:, 2].mean()), 2))
    if lag == 0:
        res = pd.read_csv(HERE / "results.csv"); eq = b[5].cumsum()
        row = dict(id="C19", pick=f"usdt L{int(q.L)} z{q.ze} x{q.zx} limit, fee20bp through10bp", n_variants=211 + len(r), t_train=round(a[0], 2), t_test=round(b[0], 2),
                   Rs_per_yr_on_21L_pre_tax=round(b[1]), Rs_after_tax=round(b[2]), Rs_no_offset=round(b[2]), maxDD=round(float((eq - eq.cummax()).min()), 3),
                   verdict="shelf" if b[0] > 1.3 and b[2] > 0 else "fail", note=f"VDA: no-offset tax is the law; 1% TDS withholds {b[3]:.1f}x capital/yr; thin candles, no order book; XRP gap pick (taker) was a stale-print artefact t_test -12.6")
        pd.concat([res[res.id != "C19"], pd.DataFrame([row])]).to_csv(HERE / "results.csv", index=False)
        b[5].mul(CAP).rename("pnl_rs").to_csv(HERE / "daily/daily_C19.csv", float_format="%.0f")
