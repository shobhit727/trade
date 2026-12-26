"""IPO listing gains from NSE bhavcopies: a symbol+ISIN never seen before; prevclose on the first day should be the issue price (checked below). Sell at the first day's open, high-low average or close."""
import glob, numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
fs = sorted(glob.glob("data/nse_full/cm_20*.parquet")); a = pd.read_parquet(fs[-1]); print("columns", list(a.columns), "| files", len(fs))
C = [c for c in ["date", "symbol", "isin", "series", "open", "high", "low", "close", "prevclose", "value"] if c in a.columns]
d = pd.concat([pd.read_parquet(f, columns=C) for f in fs]); d["symbol"] = d.symbol.str.strip(); d["series"] = d.series.str.strip(); d["date"] = pd.to_datetime(d.date); d = d.sort_values("date")
d = d[d.series.isin(["EQ", "BE", "SM", "ST"])]; first = d.drop_duplicates("symbol"); seen = d.dropna(subset=["isin"]).drop_duplicates("isin").set_index("isin").date
first = first[(first.date > "2012-01-01") & first["isin"].astype(str).str.startswith("INE") & (first["isin"].map(seen) == first.date)]; first["co"] = first["isin"].str[:7]
co = d.dropna(subset=["isin"]).assign(co=lambda x: x["isin"].astype(str).str[:7]).drop_duplicates("co").set_index("co").date; first = first[first.co.map(co) == first.date]
first["g"] = first.open / first.prevclose - 1; first["gc"] = first.close / first.prevclose - 1; bad = ~first.g.between(-.6, 4) | (first.prevclose <= 0); print("first days", len(first), "| dropped (no usable issue price)", int(bad.sum())); f = first[~bad]
for n, s in (("MAINBOARD", ["EQ", "BE"]), ("SME", ["SM", "ST"])):
    x = f[f.series.isin(s)]; print(n); print(x.groupby(x.date.dt.year).agg(n=("g", "size"), open_mean=("g", "mean"), open_med=("g", "median"), win=("g", lambda v: (v > 0).mean()), close_mean=("gc", "mean"), exactly0=("g", lambda v: (v == 0).mean())).round(3).to_string())
f.to_pickle("data/events/ipo.pkl"); L = f[f.symbol.isin(["ZOMATO", "ETERNAL", "LICI", "PAYTM", "NYKAA", "TATATECH", "HYUNDAI", "SWIGGY", "IREDA", "BAJAJHFL", "JIOFIN"])]; print(L[["date", "symbol", "series", "prevclose", "open", "close"]].to_string(index=False))
