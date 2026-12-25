"""Is the C18 crypto grid real? Same rule, same coins, same dates, only the price path differs: hourly bars (as reported) vs the true 1-minute path.
Levels come from an EMA of past HOURLY closes in both. Taker 13.9 bps, maker 2.4 bps, no funding in either."""
from pathlib import Path
import numpy as np, pandas as pd
from numba import njit
R = Path(__file__).resolve().parents[3]; C = 2_100_000
@njit
def grid(o, h, l, c, step, g, K, span, unit, thr, fm, ft, tp_first, acc):
    """step = bars per hour (1 or 60). EMA moves once an hour. tp_first: may a bar both take profit and re-enter (as C18 allows)?"""
    ema = 0.0; on = False; pos = 0; ent = np.zeros(K + 1); last = 0.0; sg = 0; cool = 0; al = 2 / (span + 1); nt = 0; pc = np.nan
    for i in range(1, len(o)):
        if i % step == 0:
            pc = c[i-1]
            if np.isfinite(pc): ema = pc if not on else ema + al * (pc - ema); on = True
        if not on: continue
        if not np.isfinite(o[i]):
            if pos: acc[i] -= unit * pos * .02; pos = 0
            on = False; continue
        px = o[i]
        if pos: acc[i] += sg * unit * pos * (px - last) / last
        if pos and i % step == 0 and sg * (px - ema) / ema < -(K + 1) * g: acc[i] -= unit * pos * ft; pos = 0; cool = i + span // 4 * step
        took = False
        while pos:
            tp = ent[pos-1] * (1 + sg * g)
            if (sg == 1 and h[i] > tp * (1 + thr)) or (sg == -1 and l[i] < tp * (1 - thr)):
                f = max(tp, px) if sg == 1 else min(tp, px); acc[i] += sg * unit * (f - px) / px - unit * fm; pos -= 1; took = True; nt += 1
            else: break
        if pos: acc[i] += sg * unit * pos * (c[i] - px) / px
        if i >= cool and (tp_first or not took):
            for sd in (1, -1):
                if pos and sd != sg: continue
                while pos < K:
                    lv = ema * (1 - sd * g * (pos + 1))
                    if (sd == 1 and l[i] < lv * (1 - thr)) or (sd == -1 and h[i] > lv * (1 + thr)):
                        f = min(lv, px) if sd == 1 else max(lv, px); sg = sd; ent[pos] = f; pos += 1; acc[i] += sd * unit * (c[i] - f) / f - unit * fm
                    else: break
                if pos: break
        last = c[i]
    return nt
idx = pd.date_range("2022-01-01", "2026-11-30 23:59", freq="min"); D = {}
for f in sorted((R / "data/crypto_extra/m1").glob("*.parquet")):
    d = pd.read_parquet(f).drop_duplicates("ts").set_index("ts").reindex(idx); a = [d[k].to_numpy(np.float64) for k in "ohlc"]; b = [x.reshape(-1, 60) for x in a]
    D[f.stem] = (a, [b[0][:, 0].copy(), np.nanmax(b[1], 1), np.nanmin(b[2], 1), b[3][:, -1].copy()])
print("coins", len(D), list(D)); days = idx[::1440]; te = days >= "2025-01-01"
def run(minute, g=.01, K=6, span=168, thr=1e-4, both=True, cost=1.):
    s = 0; n = 0
    for m, hr in D.values():
        a = m if minute else hr; acc = np.zeros(len(a[0])); n += grid(*a, 60 if minute else 1, g, K, span, 1 / len(D) / K * 1.25, thr, 2.4e-4 * cost, 13.9e-4 * cost, both, acc); s = s + acc.reshape(len(days), -1).sum(1)
    f = lambda x: f"{x.mean()*365*C/1e5:7.2f}L t {x.mean()/x.std()*len(x)**.5:6.2f}"
    return f"2022-24 {f(s[~te])} | 2025-26 {f(s[te])} | round trips/yr {n/4.92:.0f}"
for g, K, sp in ((.01, 6, 168), (.01, 6, 24), (.02, 6, 168), (.04, 6, 168)):
    print(f"\ngrid {g:.0%} K{K} span{sp}h (gross exposure up to 1.25x, pre-tax Rs/yr on 21L)")
    print("  hourly bars, as reported      ", run(False, g, K, sp)); print("  hourly, no same-bar re-entry  ", run(False, g, K, sp, both=False))
    print("  TRUE 1-minute path            ", run(True, g, K, sp)); print("  1-minute, trade through 5 bps ", run(True, g, K, sp, 5e-4)); print("  1-minute, no costs at all     ", run(True, g, K, sp, cost=0.))
