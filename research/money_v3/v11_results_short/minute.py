"""Every trade the results-day short would have made since 2022, on 1-minute prices. Stage 1 downloads (public Upstox history, no login, 1 request/s, waits when asked to slow down, stops if refused); stage 2 = `minute.py eval`."""
import contextlib, io, sys, time, re, numpy as np, pandas as pd, requests, warnings; warnings.filterwarnings("ignore")
from pathlib import Path
sys.path.insert(0, "research/money_v3/v11_results_short"); EV = Path("data/events"); D1 = EV / "min1"
if "eval" not in sys.argv or not (EV / "e06_x.pkl").exists():
    with contextlib.redirect_stdout(io.StringIO()): import daily_check as Q
    x = Q.N[Q.N.d >= "2022"]; pd.to_pickle(x, EV / "e06_x.pkl")
x = pd.read_pickle(EV / "e06_x.pkl"); top = lambda q: q.sort_values(["d", "react"]).groupby("d").head(5)
mis = set(pd.read_csv(EV / "mis.csv").s.astype(str)); nf = x[x.s.isin(mis) & ~x.fo.astype(bool)]                                   # rank after the filter, as book.py does
need = pd.concat([top(nf), top(x), top(x[x.adv > 1e8]), top(x[x.adv > 2e8])]).drop_duplicates(["d", "s"])
cm = pd.concat([pd.read_parquet(f, columns=["date", "symbol", "isin"]) for f in sorted(Path("data/nse_full").glob("cm_202[2-6]*.parquet"))]).dropna(); cm["symbol"] = cm.symbol.str.strip()
SM = pd.read_pickle(EV / "symmap.pkl"); cm["symbol"] = [SM.get(a, a) for a in cm.symbol]; isin = cm.drop_duplicates(["date", "symbol"]).set_index(["date", "symbol"])["isin"]
need["code"] = [isin.get((d, s)) for d, s in zip(need.d, need.s)]; need["f"] = [D1 / f"{c}_{d.to_period('M')}.pkl" for c, d in zip(need.code, need.d)]
if "eval" not in sys.argv:
    todo = need[need.code.notna()].drop_duplicates("f"); todo = todo.sort_values('d', ascending=False); todo = todo[[not f.exists() for f in todo.f]]; print("trades", len(need), "no isin", need.code.isna().sum(), "months to fetch", len(todo), flush=True); S = requests.Session(); waits = 0
    for k, (c, d, f) in enumerate(zip(todo.code, todo.d, todo.f)):
        t0 = time.time(); m = d.to_period("M")
        q = S.get(f"https://api.upstox.com/v3/historical-candle/NSE_EQ%7C{c}/minutes/1/{m.end_time.date()}/{m.start_time.date()}", timeout=60)
        if q.status_code == 429:                                # asked to slow down: wait as told, at most 6 times in all
            waits += 1; w = max(120, int(q.headers.get("Retry-After", 0) or 0)); print("asked to slow down at", k, "waiting", w, "s", flush=True)
            if waits > 6: break
            time.sleep(w); continue
        if q.status_code in (401, 403): print("refused", q.status_code, "after", k, flush=True); break
        a = q.json().get("data", {}).get("candles", []) if q.status_code == 200 else []; y = pd.DataFrame([v[:6] for v in a], columns="ts o h l c v".split()); y["ts"] = pd.to_datetime(y.ts).dt.tz_localize(None); y.sort_values("ts").to_pickle(f)
        if k % 200 == 0: print(k, flush=True)
        time.sleep(max(0, 1. - time.time() + t0))
    print("DONE", flush=True)
