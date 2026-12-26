"""Every option trade 07:00-08:00 UTC, each day since Deribit's tick history starts (~2024-11): spreads and daily expiries."""
import json, os, sys
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from fetch import get, ms, D
H = "https://history.deribit.com/api/v2/public/get_last_trades_by_currency_and_time?kind=option&include_old=true&sorting=asc&count=1000"
def one(j):
    c, d = j; f = f"{D}/trades/{c}_{d:%Y%m%d}.json"
    if os.path.exists(f): return
    a, e = ms(f"{d:%Y-%m-%d} 07:00"), ms(f"{d:%Y-%m-%d} 08:00"); seen = {}
    while True:
        r = get(f"{H}&currency={c}&start_timestamp={a}&end_timestamp={e}")["result"]
        n0 = len(seen)
        for t in r["trades"]: seen[t["trade_id"]] = (t["timestamp"], t["instrument_name"], t["price"], t.get("mark_price"), t["index_price"], t["direction"], t["amount"], bool(t.get("block_trade_id")))
        if not r["has_more"] or len(seen) == n0: break
        a = r["trades"][-1]["timestamp"]
    with open(f + ".tmp", "w") as h: json.dump(list(seen.values()), h)
    os.replace(f + ".tmp", f)
os.makedirs(f"{D}/trades", exist_ok=True)
with ThreadPoolExecutor(5) as p: list(p.map(one, [(c, d) for c in ("BTC", "ETH") for d in pd.date_range("2024-11-10", "2026-12-22")]))
print("trades done")
