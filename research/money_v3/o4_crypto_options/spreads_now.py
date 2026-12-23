"""Snapshot of live bid/ask for short-dated OTM (3-20% from spot, expiry <= 8 days): Deribit vs Delta India. One point in time only."""
import json, time, urllib.request
import numpy as np, pandas as pd
def get(u): return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "research-client"}), timeout=60))
now = pd.Timestamp.utcnow().tz_localize(None); R = []
for c in ("BTC", "ETH"):
    for r in get(f"https://www.deribit.com/api/v2/public/get_book_summary_by_currency?currency={c}&kind=option")["result"]:
        _, ex, K, t = r["instrument_name"].split("-"); days = (pd.to_datetime(ex, format="%d%b%y") + pd.Timedelta(hours=8) - now).total_seconds() / 86400
        R.append(("Deribit", c, days, float(K), t, r["underlying_price"], r["bid_price"], r["ask_price"], r["mark_price"]))
    time.sleep(.3)
    for r in get(f"https://api.india.delta.exchange/v2/tickers?contract_types=call_options,put_options&underlying_asset_symbols={c}")["result"]:
        t, _, K, ex = r["symbol"].split("-"); days = (pd.to_datetime(ex, format="%d%m%y") + pd.Timedelta(hours=12) - now).total_seconds() / 86400
        q = r.get("quotes") or {}; f = lambda v: float(v) if v else np.nan
        R.append(("Delta", c, days, float(K), t, f(r["spot_price"]), f(q.get("best_bid")), f(q.get("best_ask")), f(r["mark_price"])))
x = pd.DataFrame(R, columns=["venue", "c", "days", "K", "t", "S", "bid", "ask", "mark"])
x["otm"] = np.where(x.t == "C", x.K / x.S - 1, 1 - x.K / x.S); x = x[(x.days > .2) & (x.days <= 8) & (x.otm > .02) & (x.otm < .2)].copy()
x["half"] = (x.ask - x.bid) / (x.ask + x.bid); x["nobid"] = ~(x.bid > 0)
x["band"] = pd.cut(x.otm, [.02, .05, .1, .2])
print(now, "\n", x.groupby(["venue", "c", "band"], observed=True).agg(n=("half", "size"), nobid=("nobid", "mean"), median_half_spread=("half", "median"), days=("days", "median")).round(3).to_string())
