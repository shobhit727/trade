"""Polite resumable downloader for data.binance.vision. Usage: python3 fetch.py {premium|metrics|quarterly|m1}"""
import io, sys, zipfile, urllib.request, urllib.error, time, datetime as dt, re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[4]
X = ROOT / "data" / "crypto_extra"
B = "https://data.binance.vision/data/"

def get(url):
    for k in range(4):
        try:
            return urllib.request.urlopen(url, timeout=30).read()
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(2 ** k)
        except Exception:
            time.sleep(2 ** k)
    return None

def csv(url):
    b = get(url)
    if b is None: return None
    z = zipfile.ZipFile(io.BytesIO(b)); raw = z.read(z.namelist()[0])
    head = None if raw[:1].isdigit() else 0
    return pd.read_csv(io.BytesIO(raw), header=head)

def months(a="2020-01", b="2026-11"):
    return [str(p) for p in pd.period_range(a, b, freq="M")]

def universe(top):
    d = pd.read_parquet(ROOT / "data/crypto/perp_1d.parquet")
    q = d.pivot_table(index="date", columns="symbol", values="quote_volume")
    q.index = pd.to_datetime(q.index)
    r = q.rolling(30, min_periods=15).median().shift(1).rank(axis=1, ascending=False)
    m = (r <= top).groupby(r.index.to_period("M")).max()
    return {s: [str(p) for p in m.index[m[s].astype(bool)]] for s in m.columns if m[s].any()}

def klines(kind, sym, iv, mons, out, cols):
    f = X / out / f"{sym}.parquet"
    if f.exists(): return
    parts = []
    for m in mons:
        d = csv(f"{B}{kind}/{sym}/{iv}/{sym}-{iv}-{m}.zip")
        if d is None: continue
        d = d.iloc[:, [0, 1, 2, 3, 4, 7]]; d.columns = ["ts", "o", "h", "l", "c", "qv"]; parts.append(d[cols])
    if parts:
        d = pd.concat(parts)
        ts = d.ts.astype("int64"); d["ts"] = pd.to_datetime(np.where(ts > 10**14, ts // 1000, ts), unit="ms")
        d.astype({c: "float32" for c in cols[1:]}).to_parquet(f, index=False)

def metrics(args):
    sym, mons = args
    f = X / "metrics" / f"{sym}.parquet"
    if f.exists(): return
    parts = []
    days = [x for m in mons if m >= "2020-09" for x in pd.date_range(m + "-01", periods=pd.Period(m).days_in_month)]
    with ThreadPoolExecutor(24) as ex:
        res = ex.map(lambda x: csv(f"{B}futures/um/daily/metrics/{sym}/{sym}-metrics-{x:%Y-%m-%d}.zip"), days)
        for d in res:
            if d is None or not len(d): continue
            d["ts"] = pd.to_datetime(d.create_time).dt.floor("h")
            parts.append(d.groupby("ts").last().drop(columns=["create_time", "symbol"]).apply(pd.to_numeric, errors="coerce").astype("float32"))
    if parts: pd.concat(parts).reset_index().to_parquet(f, index=False)

if __name__ == "__main__":
    what = sys.argv[1]
    (X / what).mkdir(parents=True, exist_ok=True)
    if what == "metrics":
        u = universe(50)
        print(len(u), sum(map(len, u.values())), flush=True)
        for i, a in enumerate(sorted(u.items(), key=lambda a: -len(a[1]))):
            metrics(a)
            if i % 20 == 0: print(i, a[0], flush=True)
    elif what == "premium":
        u = universe(60)
        with ThreadPoolExecutor(12) as ex:
            list(ex.map(lambda a: klines("futures/um/monthly/premiumIndexKlines", a[0], "1h", a[1], "premium", ["ts", "c"]), u.items()))
    elif what == "quarterly":
        for base in ("BTCUSDT", "ETHUSDT"):
            for e in pd.date_range("2021-03-01", "2027-03-31", freq="QE"):
                last = e - pd.Timedelta(days=(e.weekday() - 4) % 7)
                s = f"{base}_{last:%y%m%d}"
                klines("futures/um/monthly/klines", s, "1h", months((last - pd.Timedelta(days=200)).strftime("%Y-%m"), min(last.strftime("%Y-%m"), "2026-11")), "quarterly", ["ts", "o", "c", "qv"])
    elif what == "m1":
        syms = "BTC ETH SOL XRP DOGE BNB ADA AVAX LINK LTC DOT NEAR APT SUI 1000PEPE FIL".split()
        with ThreadPoolExecutor(6) as ex:
            list(ex.map(lambda s: klines("futures/um/monthly/klines", s + "USDT", "1m", months("2022-01"), "m1", ["ts", "o", "h", "l", "c", "qv"]), syms))
    print("done", what)
