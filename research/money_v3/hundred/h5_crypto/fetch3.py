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
