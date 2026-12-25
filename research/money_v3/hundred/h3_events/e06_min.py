"""Attack E06 pick (short intraday r+2 after a <-2% results reaction on >2x volume) on 1-minute prices, 2022+."""
import time, sys, numpy as np, pandas as pd, requests, warnings; warnings.filterwarnings("ignore")
import contextlib, io
from c_pr import *
D = EV / "min1"
x = rows(BM[BM.purpose.str.contains("result", case=False)]); x = x.assign(md=pd.to_datetime(x.mdate, format="%d-%b-%Y", errors="coerce")).dropna(subset=["md"]); x["r"] = dates.searchsorted(x.md)
x = x[(x.r < T - 2) & (x.r > x.i)].sort_values("i").drop_duplicates(["s", "r"]); r_, s_ = x.r.to_numpy(), x.s.to_numpy()
react = CF[r_ + 1, s_] / CF[r_ - 1, s_] - 1; vs = np.maximum(VAL[r_, s_], VAL[r_ + 1, s_]) / ADV[r_ - 1, s_]
k = (react * -1 > .02) & (ADV[r_, s_] >= 2e7) & (vs > 2); t = r_[k] + 1
ev = (t, s_[k], np.full(len(t), -1), np.abs(react[k]))
t, s, side, ep, xi, xp = prep(ev, 1, "o")
keep = (t + 1) >= dates.searchsorted("2022-01-01"); t, s, ep, xp = t[keep], s[keep], ep[keep], xp[keep]
fo = fo_members()[t, s]
n_all = len(t); pick = np.sort(np.random.default_rng(0).permutation(n_all)[:500])
cm = pd.concat([pd.read_parquet(f, columns=["date", "symbol", "isin"]) for f in sorted(NF.glob("cm_202*.parquet"))]).dropna()
cm["j"] = [J(a.strip()) for a in cm.symbol]; isin = cm.dropna().set_index(["date", "j"])["isin"]; isin = isin[~isin.index.duplicated()]
S = requests.Session(); last = 0; out = []; miss = 0; t0 = time.time()
def month(code, m):
    global last
    f = D / f"{code}_{m}.pkl"
    if f.exists(): return pd.read_pickle(f)
    time.sleep(max(0, last + .5 - time.time())); last = time.time()
    q = S.get(f"https://api.upstox.com/v3/historical-candle/NSE_EQ%7C{code}/minutes/1/{m.end_time.date()}/{m.start_time.date()}", timeout=60)
    if q.status_code in (401, 403, 429): raise PermissionError(q.status_code)
    c = q.json().get("data", {}).get("candles", []) if q.status_code == 200 else []
    y = pd.DataFrame([v[:6] for v in c], columns="ts o h l c v".split()); y["ts"] = pd.to_datetime(y.ts).dt.tz_localize(None); y = y.sort_values("ts"); y.to_pickle(f); return y
for n in pick:
    if time.time() - t0 > 450: break
    day = dates[t[n] + 1]; code = isin.get((day, s[n]))
    if code is None: miss += 1; continue
    try: y = month(code, day.to_period("M"))
    except PermissionError as e: print("refused", e, "- stopping downloads"); break
    g = y[y.ts.dt.normalize() == day]
    if len(g) < 100: miss += 1; continue
    tt = (g.ts.dt.hour * 60 + g.ts.dt.minute).to_numpy(); o = g.o.to_numpy()
    at = lambda hm: o[min(np.searchsorted(tt, hm), len(o) - 1)]
    out.append({"t": t[n], "y": day.year, "fo": bool(fo[n]), "daily": -(xp[n] / ep[n] - 1), "0915": -(at(915) / o[0] - 1),
                "0916": -(at(915) / at(556) - 1), "0920": -(at(915) / at(560) - 1), "0930": -(at(915) / at(570) - 1)})
r = pd.DataFrame(out); r.to_pickle(EV / "e06_min.pkl")
def tc(v, d): u = v - v.mean(); g = u.groupby(d).sum(); return v.mean() / np.sqrt((g ** 2).sum()) * len(v)
print("2022+ events", n_all, "tested", len(r), "missing", miss)
for lbl, q in (("all", r), ("F&O", r[r.fo]), ("non-F&O", r[~r.fo])):
    print(lbl, len(q), " ".join(f"{c}: {q[c].mean()*1e4:.1f}bps t={tc(q[c], q.t):.1f}" for c in ("daily", "0915", "0916", "0920", "0930")))
print("0916 gross bps by year", r.groupby("y")["0916"].mean().mul(1e4).round(1).to_dict())
# F&O-only portfolio on daily bars
m = fo_members()[ev[0], ev[1]]
p1, p2, g, nn, rate, _ = run_port(tuple(a[m] for a in ev), 1, "o", 5, False)
lo = int(dates.searchsorted("2010-01-01")); sp = lo + int(.75 * (T - lo))
print("F&O-only daily-bar test t", round(stats(p1, sp, T)[0], 2), "Rs/yr", round(stats(p1, sp, T)[1]), "x2", round(stats(p2, sp, T)[1]),
      "last18m", round(p1[dates >= dates[-1] - pd.DateOffset(months=18)].sum()), "test starts", dates[sp].date())
