"""1-minute prices for the faded gap-up short (chosen on 2010-21 daily bars): signals 2022+, not trade-to-trade, on the broker intraday list, five largest moves a day. 1 request/s, waits when asked."""
import time, requests; src = open("research/money_v3/v12_intraday_drift/attack.py").read().split('print("pre-tax L/yr')[0]; exec(src)
from pathlib import Path
nm = P["close"].columns; mis = set(pd.read_csv("data/events/mis.csv").s.astype(str)); on = np.array([a in mis for a in nm]); fo = np.load("data/events/fomem.npy"); fo = fo if fo.shape == c.shape else np.zeros_like(be)
m = (gap > .03) & (c < o) & (loc < .2) & ok & ~be & on & (np.arange(T)[:, None] >= cal.searchsorted("2022") - 1); i, j = np.nonzero(m)
q = pd.DataFrame(dict(d=cal[i + 1], s=nm[j], adv=adv[i, j], x=np.abs(z[i, j]), fo=fo[i, j].astype(bool), daily=short[i, j], pc=c[i, j])).sort_values(["d", "x"], ascending=[True, False]).groupby("d").head(5)
cm = pd.concat([pd.read_parquet(f, columns=["date", "symbol", "isin"]) for f in sorted(Path("data/nse_full").glob("cm_202[2-6]*.parquet"))]).dropna(); cm["symbol"] = [SM.get(a, a) for a in cm.symbol.str.strip()]; isin = cm.drop_duplicates(["date", "symbol"]).set_index(["date", "symbol"])["isin"]
q["code"] = [isin.get((d, s)) for d, s in zip(q.d, q.s)]; q["f"] = [f"data/events/min1/{a}_{d.to_period('M')}.pkl" for a, d in zip(q.code, q.d)]; q.to_pickle("data/events/gap_x.pkl"); w = q[q.code.notna()].drop_duplicates("f").sort_values("d", ascending=False); w = w[[not Path(f).exists() for f in w.f]]; print("trades", len(q), "months to fetch", len(w), flush=True); S_ = requests.Session(); waits = 0
for k, (a, d, f) in enumerate(zip(w.code, w.d, w.f)):
    t0 = time.time(); M = d.to_period("M"); r = S_.get(f"https://api.upstox.com/v3/historical-candle/NSE_EQ%7C{a}/minutes/1/{M.end_time.date()}/{M.start_time.date()}", timeout=60)
    if r.status_code == 429:
        waits += 1; print("asked to slow down at", k, flush=True)
        if waits > 6: break
        time.sleep(max(120, int(r.headers.get("Retry-After", 0) or 0))); continue
    if r.status_code in (401, 403): print("refused", r.status_code); break
    e = r.json().get("data", {}).get("candles", []) if r.status_code == 200 else []; y = pd.DataFrame([v_[:6] for v_ in e], columns="ts o h l c v".split()); y["ts"] = pd.to_datetime(y.ts).dt.tz_localize(None); y.sort_values("ts").to_pickle(f)
    if k % 300 == 0: print(k, flush=True)
    time.sleep(max(0, 1 - time.time() + t0))
print("DONE", flush=True)
