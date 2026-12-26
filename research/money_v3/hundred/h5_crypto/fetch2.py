"""Public CoinDCX candles, OKX history candles, Binance announcement list (public CMS, no key)."""
import json, time, urllib.request
from pathlib import Path
import pandas as pd
X = Path(__file__).resolve().parents[4] / "data" / "crypto_extra"
def js(u):
    for k in range(3):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "research-client", "Accept": "application/json"}), timeout=30))
        except Exception as e:
            err = e; time.sleep(1 + 2 * k)
    print("fail", u, err); return None

# announcements: catalog 161 = delisting
rows = []
for p in range(1, 0 if (X / "delist_announcements.csv").exists() else 60):
    j = js(f"https://www.binance.com/bapi/composite/v1/public/cms/article/list/query?type=1&catalogId=161&pageNo={p}&pageSize=20")
    a = ((j or {}).get("data", {}).get("catalogs") or [{}])[0].get("articles", [])
    if not a: break
    rows += [(x["releaseDate"], x["title"]) for x in a]; time.sleep(0.3)
if rows: pd.DataFrame(rows, columns=["ms", "title"]).to_csv(X / "delist_announcements.csv", index=False)
print("ann", len(rows), flush=True)

for pair in ["I-USDT_INR", "I-BTC_INR", "I-ETH_INR", "I-SOL_INR", "I-XRP_INR", "I-DOGE_INR"]:
    for iv, step in [("1d", 86400000), ("1h", 3600000)]:
        out, end, empty = [], 1798000000000, 0
        while end > 1577836800000 and empty < 4:
            j = js(f"https://public.coindcx.com/market_data/candles?pair={pair}&interval={iv}&limit=1000&startTime={end - 1000 * step}&endTime={end}")
            empty = 0 if j else empty + 1
            out += j or []; end -= 1000 * step; time.sleep(0.25)
        if out:
            pd.DataFrame(out).drop_duplicates("time").sort_values("time").to_parquet(X / f"coindcx_{pair}_{iv}.parquet")
        print(pair, iv, len(out), flush=True)

for s in ["BTC", "ETH", "SOL", "XRP", "DOGE", "ADA", "AVAX", "LINK"]:
    out, after = [], ""
    while True:
        j = js(f"https://www.okx.com/api/v5/market/history-candles?instId={s}-USDT&bar=1H&limit=100" + after)
        d = (j or {}).get("data", [])
        if not d: break
        out += d; after = f"&after={d[-1][0]}"; time.sleep(0.11)
        if int(d[-1][0]) < 1640995200000: break
    pd.DataFrame([r[:5] for r in out], columns=["ts", "o", "h", "l", "c"]).astype("float64").to_parquet(X / f"okx_{s}_1h.parquet")
    print("okx", s, len(out), flush=True)
