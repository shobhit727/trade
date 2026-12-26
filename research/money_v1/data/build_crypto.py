#!/usr/bin/env python3
"""Build the crypto research dataset from the public Binance Vision dumps.

Source: data.binance.vision (S3 listing via s3-ap-northeast-1 for discovery,
https://data.binance.vision for file downloads). api.binance.com is not used.

Outputs (under <repo>/data/crypto/):
  perp_1d.parquet   date, symbol, open, high, low, close, volume, quote_volume
  spot_1d.parquet   same schema, spot USDT pairs that share a symbol with a perp
  funding.parquet   ts_utc, symbol, rate
  symbols.csv       per-perp universe summary (first/last date, active flag)
  failures.csv      files that failed after retries (404s are not failures)
  stats.json        row / symbol / file counts used by README.md

Usage (repo root):  python3 research/money_v1/data/build_crypto.py [--workers 16]
"""
from __future__ import annotations

import argparse
import datetime as dt
import io
import json
import os
import random
import re
import time
import zipfile
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from requests.adapters import HTTPAdapter

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "data" / "crypto"
S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
HTTP = "https://data.binance.vision"
NS = {"s3": "http://s3.amazonaws.com/doc/2006-03-01/"}
START_MONTH = (2020, 1)
START_DATE = pd.Timestamp("2020-01-01")
CA_BUNDLE = os.environ.get("REQUESTS_CA_BUNDLE") or os.environ.get("SSL_CERT_FILE")
if not CA_BUNDLE and os.path.exists("/root/.ccr/ca-bundle.crt"):
    CA_BUNDLE = "/root/.ccr/ca-bundle.crt"

SESSION = requests.Session()
SESSION.mount("https://", HTTPAdapter(pool_maxsize=64, max_retries=0))
SESSION.headers["User-Agent"] = "research-data-fetch/1.0"
if CA_BUNDLE:
    SESSION.verify = CA_BUNDLE


class PermanentError(RuntimeError):
    pass


def http_get(url: str, params: dict | None = None, tries: int = 6) -> bytes | None:
    """GET with retries. Returns None on 404, raises PermanentError on other 4xx."""
    last = "unknown"
    for attempt in range(tries):
        try:
            r = SESSION.get(url, params=params, timeout=120)
            if r.status_code == 404:
                return None
            if r.status_code == 200:
                return r.content
            if r.status_code == 429 or r.status_code >= 500:
                last = f"HTTP {r.status_code}"
            else:
                raise PermanentError(f"HTTP {r.status_code} for {url}")
        except requests.RequestException as e:  # connection reset, timeout, proxy hiccup
            last = repr(e)[:200]
        time.sleep(min(60.0, 1.5 ** attempt * 2) + random.random())
    raise PermanentError(f"gave up after {tries} tries: {last} ({url})")


def s3_list(prefix: str, delimiter: str | None = None) -> tuple[list[str], list[str]]:
    """Paginated S3 ListObjects (v1, marker-based). Returns (keys, common_prefixes)."""
    keys: list[str] = []
    cps: list[str] = []
    marker = ""
    while True:
        params = {"prefix": prefix, "marker": marker}
        if delimiter:
            params["delimiter"] = delimiter
        body = http_get(S3, params)
        root = ET.fromstring(body)
        page_keys = [e.text for e in root.findall("s3:Contents/s3:Key", NS)]
        page_cps = [e.text for e in root.findall("s3:CommonPrefixes/s3:Prefix", NS)]
        keys += page_keys
        cps += page_cps
        if root.findtext("s3:IsTruncated", "false", NS) != "true":
            break
        nxt = root.findtext("s3:NextMarker", None, NS)
        marker = nxt or max(page_keys + page_cps)
    return keys, cps


def universe(prefix: str) -> list[str]:
    _, cps = s3_list(prefix, delimiter="/")
    names = {p[len(prefix):].strip("/") for p in cps}
    return sorted(n for n in names if n.endswith("USDT") and "_" not in n)


MONTH_RE = re.compile(r"-(\d{4})-(\d{2})\.zip$")
DAY_RE = re.compile(r"-(\d{4})-(\d{2})-(\d{2})\.zip$")


def zips_only(keys: list[str]) -> list[str]:
    return [k for k in keys if k.endswith(".zip")]  # drops .CHECKSUM


def _numeric(cell: str) -> bool:
    return bool(re.fullmatch(r"-?\d+(\.\d+)?([eE][-+]?\d+)?", str(cell).strip()))


def _to_ms(t: pd.Series) -> np.ndarray:
    """Normalise epoch s / ms / us (Binance switched spot to us in 2025) to ms."""
    v = t.to_numpy(dtype=np.int64)
    return np.where(v > 10**14, v // 1000, np.where(v < 10**11, v * 1000, v))


def _read_csv_members(content: bytes):
    with zipfile.ZipFile(io.BytesIO(content)) as z:
        for name in z.namelist():
            if not name.endswith(".csv"):
                continue
            df = pd.read_csv(io.BytesIO(z.read(name)), header=None, dtype=str)
            if df.empty:
                continue
            header = None
            if not _numeric(df.iat[0, 0]):
                header = [str(h).strip().lower() for h in df.iloc[0].tolist()]
                df = df.iloc[1:].reset_index(drop=True)
            yield df, header


KLINE_OHLC = {"open": 1, "high": 2, "low": 3, "close": 4, "volume": 5, "quote_volume": 7}


def parse_klines(symbol: str, content: bytes) -> pd.DataFrame:
    frames = []
    for df, header in _read_csv_members(content):
        idx = {k: v for k, v in KLINE_OHLC.items()}
        if header:  # header variant: map by name where possible
            pos = {h: i for i, h in enumerate(header)}
            if "open_time" in pos:
                idx["open_time"] = pos["open_time"]
            for k in list(idx):
                if k in pos:
                    idx[k] = pos[k]
        ts_i = idx.get("open_time", 0)
        out = pd.DataFrame({
            "ms": _to_ms(df.iloc[:, ts_i]),
            "open": df.iloc[:, idx["open"]].astype(float),
            "high": df.iloc[:, idx["high"]].astype(float),
            "low": df.iloc[:, idx["low"]].astype(float),
            "close": df.iloc[:, idx["close"]].astype(float),
            "volume": df.iloc[:, idx["volume"]].astype(float),
            "quote_volume": df.iloc[:, idx["quote_volume"]].astype(float),
        })
        frames.append(out)
    if not frames:
        return pd.DataFrame()
    d = pd.concat(frames, ignore_index=True)
    d["date"] = pd.to_datetime(d["ms"], unit="ms", utc=True).dt.tz_localize(None).dt.normalize()
    d.insert(1, "symbol", symbol)
    return d.drop(columns=["ms"])


def parse_funding(symbol: str, content: bytes) -> pd.DataFrame:
    frames = []
    for df, header in _read_csv_members(content):
        ts_i, rate_i = 0, 2
        if header:
            pos = {h: i for i, h in enumerate(header)}
            ts_i = pos.get("calc_time", pos.get("fundingtime", 0))
            rate_i = next((i for h, i in pos.items() if "rate" in h), 2)
        frames.append(pd.DataFrame({
            "ms": _to_ms(df.iloc[:, ts_i]),
            "rate": df.iloc[:, rate_i].astype(float),
        }))
    if not frames:
        return pd.DataFrame()
    d = pd.concat(frames, ignore_index=True)
    d["ts_utc"] = pd.to_datetime(d["ms"], unit="ms", utc=True).dt.tz_localize(None)
    d.insert(1, "symbol", symbol)
    return d[["ts_utc", "symbol", "rate"]]


def month_ok(m: re.Match) -> bool:
    return (int(m.group(1)), int(m.group(2))) >= START_MONTH


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=16)
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    log = lambda *a: print(f"[{time.time()-t0:7.1f}s]", *a, flush=True)  # noqa: E731

    # 1. Universe ------------------------------------------------------------
    perp_syms = universe("data/futures/um/monthly/klines/")
    spot_syms = universe("data/spot/monthly/klines/")
    spot_overlap = sorted(set(perp_syms) & set(spot_syms))
    log(f"perp USDT symbols (monthly listing, incl. delisted): {len(perp_syms)}")
    log(f"spot USDT symbols: {len(spot_syms)}; spot pairs sharing a perp symbol: {len(spot_overlap)}")

    # Latest full monthly month, from the most-listed symbol (BTCUSDT).
    btc_keys, _ = s3_list("data/futures/um/monthly/klines/BTCUSDT/1d/")
    latest = max((int(m.group(1)), int(m.group(2)))
                 for m in (MONTH_RE.search(k) for k in zips_only(btc_keys)) if m)
    now = dt.date.today()
    partial_months = []
    y, mth = latest
    while True:
        mth += 1
        if mth == 13:
            y, mth = y + 1, 1
        if (y, mth) > (now.year, now.month):
            break
        partial_months.append(f"{y:04d}-{mth:02d}")
    log(f"latest monthly dump: {latest[0]}-{latest[1]:02d}; daily partial months: {partial_months}")

    # 2. Listing per symbol --------------------------------------------------
    tasks: list[tuple[str, str, str]] = []  # (kind, symbol, key-url-path)

    def list_symbol(job):
        kind, sym = job
        out = []
        if kind == "perp_kline":
            keys, _ = s3_list(f"data/futures/um/monthly/klines/{sym}/1d/")
            out = [("perp_kline", sym, k) for k in zips_only(keys) if (m := MONTH_RE.search(k)) and month_ok(m)]
        elif kind == "perp_daily":
            for ym in partial_months:
                keys, _ = s3_list(f"data/futures/um/daily/klines/{sym}/1d/{sym}-1d-{ym}-")
                out += [("perp_kline", sym, k) for k in zips_only(keys)]
        elif kind == "funding":
            keys, _ = s3_list(f"data/futures/um/monthly/fundingRate/{sym}/")
            out = [("funding", sym, k) for k in zips_only(keys) if (m := MONTH_RE.search(k)) and month_ok(m)]
        elif kind == "spot_kline":
            keys, _ = s3_list(f"data/spot/monthly/klines/{sym}/1d/")
            out = [("spot_kline", sym, k) for k in zips_only(keys) if (m := MONTH_RE.search(k)) and month_ok(m)]
        elif kind == "spot_daily":
            for ym in partial_months:
                keys, _ = s3_list(f"data/spot/daily/klines/{sym}/1d/{sym}-1d-{ym}-")
                out += [("spot_kline", sym, k) for k in zips_only(keys)]
        return out

    jobs = ([("perp_kline", s) for s in perp_syms] + [("perp_daily", s) for s in perp_syms]
            + [("funding", s) for s in perp_syms] + [("spot_kline", s) for s in spot_overlap]
            + [("spot_daily", s) for s in spot_overlap])
    with ThreadPoolExecutor(args.workers) as ex:
        for res in ex.map(list_symbol, jobs):
            tasks.extend(res)
    kinds = pd.Series([t[0] for t in tasks]).value_counts().to_dict()
    log(f"files to fetch: {kinds}")

    # 3. Download + parse ----------------------------------------------------
    frames: dict[str, list[pd.DataFrame]] = {"perp_kline": [], "spot_kline": [], "funding": []}
    failures: list[dict] = []
    fetched = {"perp_kline": 0, "spot_kline": 0, "funding": 0}

    def work(task):
        kind, sym, key = task
        try:
            content = http_get(f"{HTTP}/{key}")
            if content is None:
                return kind, None, None
            if kind == "funding":
                return kind, parse_funding(sym, content), None
            return kind, parse_klines(sym, content), None
        except (PermanentError, zipfile.BadZipFile, pd.errors.ParserError, ValueError) as e:
            return kind, None, (sym, key, f"{type(e).__name__}: {e}"[:300])

    with ThreadPoolExecutor(args.workers) as ex:
        for i, (kind, df, err) in enumerate(ex.map(work, tasks), 1):
            if err:
                failures.append(dict(symbol=err[0], file=err[1], error=err[2]))
            elif df is not None and len(df):
                frames[kind].append(df)
                fetched[kind] += 1
            if i % 2000 == 0:
                log(f"  processed {i}/{len(tasks)} files, failures={len(failures)}")

    # 4. Concatenate, dedupe, write -----------------------------------------
    def finish_klines(parts: list[pd.DataFrame]) -> pd.DataFrame:
        d = pd.concat(parts, ignore_index=True)
        d = d[d["date"] >= START_DATE]
        d = d.sort_values(["symbol", "date"]).drop_duplicates(["symbol", "date"], keep="last")
        d["date"] = d["date"].dt.date
        cols = ["date", "symbol", "open", "high", "low", "close", "volume", "quote_volume"]
        return d[cols].reset_index(drop=True)

    perp = finish_klines(frames["perp_kline"])
    spot = finish_klines(frames["spot_kline"]) if frames["spot_kline"] else pd.DataFrame(
        columns=["date", "symbol", "open", "high", "low", "close", "volume", "quote_volume"])
    fund = pd.concat(frames["funding"], ignore_index=True)
    fund = fund[fund["ts_utc"] >= START_DATE]
    fund = fund.sort_values(["symbol", "ts_utc"]).drop_duplicates(["symbol", "ts_utc"], keep="last")
    fund = fund.reset_index(drop=True)

    perp.to_parquet(OUT / "perp_1d.parquet", engine="pyarrow", compression="zstd", index=False)
    spot.to_parquet(OUT / "spot_1d.parquet", engine="pyarrow", compression="zstd", index=False)
    fund.to_parquet(OUT / "funding.parquet", engine="pyarrow", compression="zstd", index=False)

    # 5. Universe summary ----------------------------------------------------
    last_month_start = dt.date(latest[0], latest[1], 1) if latest else dt.date(2000, 1, 1)
    summ = perp.groupby("symbol")["date"].agg(first_date="min", last_date="max", n_days="count").reset_index()
    summ["active"] = summ["last_date"] >= last_month_start
    listed = pd.DataFrame({"symbol": perp_syms})
    summ = listed.merge(summ, on="symbol", how="left")
    summ["has_daily_data"] = summ["n_days"].notna()
    summ["in_spot_universe"] = summ["symbol"].isin(spot_overlap)
    summ.to_csv(OUT / "symbols.csv", index=False)
    pd.DataFrame(failures, columns=["symbol", "file", "error"]).to_csv(OUT / "failures.csv", index=False)

    n_active = int(summ["active"].fillna(False).sum())
    stats = {
        "built_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "runtime_s": round(time.time() - t0, 1),
        "latest_monthly": f"{latest[0]}-{latest[1]:02d}",
        "partial_daily_months": partial_months,
        "perp_symbols_total": len(perp_syms),
        "perp_symbols_with_data": int(summ["has_daily_data"].sum()),
        "perp_symbols_active": n_active,
        "perp_symbols_delisted": len(perp_syms) - n_active,
        "spot_usdt_symbols": len(spot_syms),
        "spot_symbols_fetched": len(spot_overlap),
        "perp_rows": len(perp), "spot_rows": len(spot), "funding_rows": len(fund),
        "perp_files_parsed": fetched["perp_kline"], "spot_files_parsed": fetched["spot_kline"],
        "funding_files_parsed": fetched["funding"],
        "failures": len(failures),
        "perp_date_range": [str(perp["date"].min()), str(perp["date"].max())],
        "spot_date_range": [str(spot["date"].min()), str(spot["date"].max())] if len(spot) else None,
        "funding_ts_range": [str(fund["ts_utc"].min()), str(fund["ts_utc"].max())],
    }
    (OUT / "stats.json").write_text(json.dumps(stats, indent=2))
    log(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
