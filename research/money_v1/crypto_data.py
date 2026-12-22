"""Shared crypto loader for tracks C1-C4. Use this; do not read the parquet files directly.

    from research.money_v1.crypto_data import load
    d = load()        # d.close, d.qv, d.ret, d.funding, d.spot_ret, d.cost  (date x symbol)
    m = d.universe(50)            # bool, point-in-time top-50 by trailing 30d median volume
    w = d.tradeable(weights)      # zero any weight on a contract that is not trading

Fixes applied: zero-volume bars (dead contracts printing a frozen price) are NaN, so relisted
tickers do not create fake jumps; a funding stamp at 00:00 belongs to the day just ended;
stablecoin and index perps removed. Window ends 2026-11-30, the last day with funding.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

DIR = Path(__file__).resolve().parents[2] / "data" / "crypto"
END = "2026-11-30"
EXCLUDE = {"USDCUSDT", "BUSDUSDT", "TUSDUSDT", "FDUSDUSDT", "USD1USDT", "USDEUSDT",
           "BTCDOMUSDT", "DEFIUSDT", "BLUEBIRDUSDT", "FOOTBALLUSDT", "ALLUSDT"}


@dataclass
class Data:
    close: pd.DataFrame
    qv: pd.DataFrame
    ret: pd.DataFrame
    funding: pd.DataFrame
    spot_ret: pd.DataFrame
    cost: pd.Series        # bps per side incl. slippage and 18% GST on fees

    def universe(self, n: int, min_hist: int = 60) -> pd.DataFrame:
        liq = self.qv.rolling(30, min_periods=30).median()
        ok = self.close.notna() & (self.close.notna().rolling(min_hist).sum() >= min_hist)
        return liq.where(ok).rank(axis=1, ascending=False, method="first") <= n

    def tradeable(self, w: pd.DataFrame) -> pd.DataFrame:
        return w.reindex_like(self.close).where(self.close.notna(), 0.0).fillna(0.0)


def _panel(name: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    x = pd.read_parquet(DIR / name)
    x["date"] = pd.to_datetime(x["date"])
    x = x[(x.quote_volume > 0) & ~x.symbol.isin(EXCLUDE) & (x.date <= END)]
    idx = pd.date_range(x.date.min(), END)
    return tuple(x.pivot(index="date", columns="symbol", values=v).reindex(idx)
                 for v in ("close", "quote_volume"))


def load() -> Data:
    close, qv = _panel("perp_1d.parquet")
    sclose, _ = _panel("spot_1d.parquet")
    f = pd.read_parquet(DIR / "funding.parquet")
    f["date"] = (f.ts_utc.dt.round("min") - pd.Timedelta(seconds=1)).dt.floor("D")
    fund = f.pivot_table(index="date", columns="symbol", values="rate", aggfunc="sum")
    fund = fund.reindex(index=close.index, columns=close.columns).where(close.notna()).fillna(0.0)
    cost = pd.Series(11.0, index=close.columns)
    cost[["BTCUSDT", "ETHUSDT"]] = 6.0
    return Data(close, qv, close.pct_change(fill_method=None), fund,
                sclose.reindex(columns=close.columns).pct_change(fill_method=None), cost)
