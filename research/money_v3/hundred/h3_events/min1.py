"""1-minute candles (public Upstox history endpoint, no login) for the stock-months with an F&O-ban entry, 2022 on; then re-test E04 on them."""
import time, sys, numpy as np, pandas as pd, requests, warnings; warnings.filterwarnings("ignore")
from b_flow import *
D = EV / "min1"; D.mkdir(exist_ok=True)
ban = np.zeros((T, N), bool)
for f in (EV / "ban").glob("*.csv"):
    i = day_i.get(f.stem)
    if i is None: continue
    for l in f.read_text(errors="ignore").split("\n")[1:]:
        p = l.strip().split(",")
        if len(p) > 1 and J(p[1].strip()) is not None: ban[i, J(p[1].strip())] = True
new = np.zeros_like(ban); new[1:] = ban[1:] & ~ban[:-1]
d_, s_ = np.nonzero(new); k = d_ >= dates.searchsorted("2022-01-01"); d_, s_ = d_[k], s_[k]
x = pd.concat([pd.read_parquet(f, columns=["date", "symbol", "isin"]) for f in sorted(NF.glob("cm_202*.parquet"))]).dropna()
x["j"] = [J(a.strip()) for a in x.symbol]; isin = x.dropna().set_index(["date", "j"])["isin"]; isin = isin[~isin.index.duplicated()]
last = 0; bars = {}; S = requests.Session()
def month(code, m):
    global last
    f = D / f"{code}_{m}.pkl"
    if f.exists(): return pd.read_pickle(f)
    time.sleep(max(0, last + .5 - time.time())); last = time.time()
    r = S.get(f"https://api.upstox.com/v3/historical-candle/NSE_EQ%7C{code}/minutes/1/{m.end_time.date()}/{m.start_time.date()}", timeout=60)
    if r.status_code in (401, 403, 429): sys.exit(f"refused {r.status_code}: stopping")
    c = r.json().get("data", {}).get("candles", []) if r.status_code == 200 else []
    y = pd.DataFrame([v[:6] for v in c], columns="ts o h l c v".split()); y["ts"] = pd.to_datetime(y.ts).dt.tz_localize(None); y = y.sort_values("ts"); y.to_pickle(f); return y
rows = []; miss = 0
for d, s in zip(d_, s_):
    day = dates[d]; code = isin.get((day, s))
    if code is None: miss += 1; continue
    y = month(code, day.to_period("M")); g = y[y.ts.dt.normalize() == day]
    if len(g) < 100: miss += 1; continue
    t = g.ts.dt.hour * 60 + g.ts.dt.minute
    at = lambda hm: g.o.to_numpy()[min(np.searchsorted(t.to_numpy(), hm), len(g) - 1)]
    r = {"d": d, "s": s, "daily": -(CL[d, s] / O[d, s] - 1), "open_auction": g.o.iloc[0], "vol1": g.v.iloc[0] * g.o.iloc[0]}
    for en, hm in (("0915", 555), ("0916", 556), ("0920", 560), ("0930", 570), ("1000", 600)):
        for ex, hx in (("1100", 660), ("1300", 780), ("1515", 915)): r[f"{en}-{ex}"] = -(at(hx) / at(hm) - 1)
    # same stock, other days of the same month not in ban and not the 2 days after entry: control
    ok = g.ts.iloc[0].normalize()
    for od, og in y.groupby(y.ts.dt.normalize()):
        i = day_i.get(od.strftime("%Y%m%d"))
        if i is None or ban[i, s] or len(og) < 100: continue
        tt = (og.ts.dt.hour * 60 + og.ts.dt.minute).to_numpy(); v = og.o.to_numpy()
        rows.append({"d": i, "s": s, "ctl": 1, "0916-1515": -(v[min(np.searchsorted(tt, 915), len(v) - 1)] / v[min(np.searchsorted(tt, 556), len(v) - 1)] - 1)})
    rows.append(r | {"ctl": 0})
r = pd.DataFrame(rows); r.to_pickle(EV / "e04_min.pkl")
e = r[r.ctl == 0]; c = r[r.ctl == 1].drop_duplicates(["d", "s"])
def tc(v, d): u = v - v.mean(); g = u.groupby(d).sum(); return v.mean() / np.sqrt((g ** 2).sum()) * len(v)
print("events", len(e), "missing", miss, "| daily-bar short bps", round(e.daily.mean() * 1e4, 1), "| control 0916-1515 bps", round(c["0916-1515"].mean() * 1e4, 1), "n", len(c))
for col in [f"{a}-{b}" for a in ("0915", "0916", "0920", "0930", "1000") for b in ("1100", "1300", "1515")]:
    print(col, round(e[col].mean() * 1e4, 1), "t", round(tc(e[col], e.d), 1), end=" | ")
e = e.assign(y=dates[e.d.astype(int)].year)
print("\nby year 0916-1515 gross bps", e.groupby("y")["0916-1515"].mean().mul(1e4).round(1).to_dict(), "median first-minute value Rs lakh", round(e.vol1.median() / 1e5))
