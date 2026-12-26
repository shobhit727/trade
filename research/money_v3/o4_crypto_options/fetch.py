"""Public Deribit data, no keys, <=5 req/s, resumable cache in data/crypto_options/. `python fetch.py base|chart w|chart d`"""
import json, os, sys, time, threading, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
D = "data/crypto_options"; API = "https://www.deribit.com/api/v2/public/"
lock = threading.Lock(); nxt = [0.0]
def get(url, tries=6):
    for i in range(tries):
        with lock:
            t = max(time.time(), nxt[0]); nxt[0] = t + 0.21
        time.sleep(max(0, t - time.time()))
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "research-client"}), timeout=60) as r: return json.load(r)
        except Exception as e:
            if i == tries - 1: raise
            time.sleep(2 ** i)
def ms(s): return int(pd.Timestamp(s, tz="UTC").timestamp() * 1000)
def base():
    os.makedirs(D, exist_ok=True)
    for c in ("BTC", "ETH"):
        rows, off = [], 0
        while True:
            x = get(f"{API}get_delivery_prices?index_name={c.lower()}_usd&count=1000&offset={off}")["result"]; rows += x["data"]; off += len(x["data"])
            if off >= x["records_total"] or not x["data"]: break
        pd.DataFrame(rows).to_parquet(f"{D}/{c}_delivery.parquet")
        rows, a, end = [], ms("2019-06-01"), ms("2026-12-23")
        while a < end:
            r = get(f"{API}get_tradingview_chart_data?instrument_name={c}-PERPETUAL&start_timestamp={a}&end_timestamp={min(end, a + 4900 * 3600000)}&resolution=60")["result"]
            rows += list(zip(r["ticks"], r["close"], r["high"], r["low"])); a += 4900 * 3600000
        pd.DataFrame(rows, columns=["t", "close", "high", "low"]).drop_duplicates("t").to_parquet(f"{D}/{c}_perp.parquet")
        rows, end = [], ms("2026-12-23")
        while True:
            x = get(f"{API}get_volatility_index_data?currency={c}&start_timestamp={ms('2021-01-01')}&end_timestamp={end}&resolution=43200")["result"]
            rows += x["data"]; end = x.get("continuation")
            if not end: break
        pd.DataFrame(rows, columns=["t", "o", "h", "l", "c"]).drop_duplicates("t").sort_values("t").to_parquet(f"{D}/{c}_dvol.parquet")
        a = get(f"https://history.deribit.com/api/v2/public/get_instruments?currency={c}&kind=option&expired=true")["result"]
        pd.DataFrame([(i["instrument_name"], i["expiration_timestamp"], i["creation_timestamp"], i["strike"], i["option_type"]) for i in a], columns=["name", "exp", "born", "strike", "type"]).to_parquet(f"{D}/{c}_inst.parquet")
        print(c, "base done", len(a), flush=True)
def wanted(kind):
    """kind 'w' = Friday expiries, 'd' = others. Strikes: OTM side + near money, out to ~3.5x the 4-day straddle (vol from trailing hourly data only)."""
    out = []
    for c in ("BTC", "ETH"):
        ins = pd.read_parquet(f"{D}/{c}_inst.parquet"); ins = ins[(ins.exp >= ms("2020-01-03")) & (ins.exp <= ms("2026-12-22 08:00"))]
        px = pd.read_parquet(f"{D}/{c}_perp.parquet").set_index("t").close
        rv = np.log(px).diff().rolling(24 * 14).std() * (24 * 365) ** .5
        for e, g in ins.groupby("exp"):
            fri = pd.Timestamp(e, unit="ms").dayofweek == 4
            if fri != (kind == "w"): continue
            days = [e - k * 86400000 for k in (4, 3, 2, 1)]                      # 08:00 stamps; the 07:00 bar closes then
            s = px.reindex([d - 3600000 for d in days]).dropna()
            if not len(s): continue
            v = rv.reindex([days[0] - 3600000]).iloc[0]
            w = min(3.3 * 0.8 * max(v if v == v else .8, .45) * (4 / 365) ** .5, .5)
            lo, hi = s.min(), s.max()
            m = ((g.type == "call") & (g.strike >= .975 * lo) & (g.strike <= hi * (1 + w))) | ((g.type == "put") & (g.strike <= 1.025 * hi) & (g.strike >= lo * (1 - w)))
            for r in g[m & (g.born < e - 86400000)].itertuples():
                out.append((r.name, max(int(r.born), e - 4 * 86400000 - 3600000), e))
    return out
def one(j):
    name, a, e = j; f = f"{D}/chart/{name}.json"
    if os.path.exists(f): return 0
    try: r = get(f"{API}get_tradingview_chart_data?instrument_name={name}&start_timestamp={a}&end_timestamp={e}&resolution=60").get("result")
    except Exception as ex: print("fail", name, ex, flush=True); return 1
    if r is None: return 1
    x = [[t, o, h, l, c, v] for t, o, h, l, c, v in zip(r["ticks"], r["open"], r["high"], r["low"], r["close"], r["volume"]) if v > 0]
    with open(f + ".tmp", "w") as h: json.dump(x, h)
    os.replace(f + ".tmp", f); return 0
if __name__ == "__main__":
    if sys.argv[1] == "base": base()
    else:
        os.makedirs(f"{D}/chart", exist_ok=True); J = wanted(sys.argv[2]); print(len(J), "instruments", flush=True)
        fail = 0
        with ThreadPoolExecutor(5) as p:
            for i, x in enumerate(p.map(one, J)):
                fail += x
                if i % 2000 == 0: print(i, "fail", fail, flush=True)
        print("done fail", fail)
