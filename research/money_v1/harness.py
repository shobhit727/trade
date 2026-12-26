"""money_v1 shared backtest harness — the ONLY engine research agents may use.

Conventions (tested in test_harness.py):
- `weights` (date x symbol): target weights decided at the CLOSE of `date`.
  They earn returns from the next bar on. Positive = long, negative = short.
  Sum of |w| is gross leverage.
- `returns` (date x symbol): close-to-close simple returns, row t = close[t]/close[t-1]-1.
- `funding` (date x symbol, optional): sum of perp funding rates settled in (t-1, t].
  Longs PAY a positive rate, shorts RECEIVE it.
- Costs: `cost_bps` per side, per unit of notional traded (scalar or per-symbol Series).
  A full rotation (sell 100%, buy 100%) trades 2.0 notional = one round trip.
  Trades are measured against DRIFTED weights, so holding still costs nothing.
- Tax: India crypto 115BBH proxy — 31.2% of each calendar year's positive P&L,
  losses not offset across years (NOT conservative for spot: see RESULT.md). Equity tax variant available via `tax_rate`.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

PERIODS = {"crypto": 365, "nse": 244}


@dataclass
class Result:
    daily: pd.Series          # net daily portfolio return (pre-tax)
    equity: pd.Series         # pre-tax equity, starts at 1.0
    turnover: pd.Series       # notional traded per day (sum |dw|)
    gross: pd.Series          # gross leverage held over the day
    costs: pd.Series          # cost drag per day (fraction of equity)
    funding: pd.Series        # funding P&L per day (fraction of equity, + = received)

    def metrics(self, periods: int = 365, tax_rate: float = 0.312,
                start: str | None = None, end: str | None = None) -> dict:
        d = self.daily.loc[start:end]
        if len(d) < 2:
            return {}
        eq = (1 + d).cumprod()
        yrs = len(d) / periods
        cagr = eq.iloc[-1] ** (1 / yrs) - 1 if eq.iloc[-1] > 0 else -1.0
        sd = d.std()
        sharpe = d.mean() / sd * np.sqrt(periods) if sd > 0 else 0.0
        dd = (eq / eq.cummax() - 1).min()
        neg = d[d < 0].std()
        sortino = d.mean() / neg * np.sqrt(periods) if neg and neg > 0 else 0.0
        post = after_tax_equity(d, tax_rate)
        cagr_tax = post.iloc[-1] ** (1 / yrs) - 1 if post.iloc[-1] > 0 else -1.0
        t = self.turnover.loc[start:end]
        return {
            "start": str(d.index[0].date()), "end": str(d.index[-1].date()),
            "years": round(yrs, 2),
            "cagr": round(float(cagr), 4), "cagr_after_tax": round(float(cagr_tax), 4),
            "sharpe": round(float(sharpe), 3), "sortino": round(float(sortino), 3),
            "max_dd": round(float(dd), 4),
            "calmar": round(float(cagr / abs(dd)), 3) if dd < 0 else None,
            "turnover_per_yr": round(float(t.sum() / yrs), 2),
            "avg_gross": round(float(self.gross.loc[start:end].mean()), 3),
            "cost_drag_per_yr": round(float(self.costs.loc[start:end].sum() / yrs), 4),
            "funding_per_yr": round(float(self.funding.loc[start:end].sum() / yrs), 4),
            "total_return": round(float(eq.iloc[-1] - 1), 4),
        }


def after_tax_equity(daily: pd.Series, tax_rate: float = 0.312) -> pd.Series:
    """Compound yearly; tax each calendar year's positive return, no loss offset."""
    out, level = [], 1.0
    for _, d in daily.groupby(daily.index.year):
        r = (1 + d).prod() - 1
        if r > 0:
            r *= 1 - tax_rate
        level *= 1 + r
        out.append((d.index[-1], level))
    return pd.Series(dict(out))


def backtest(weights: pd.DataFrame, returns: pd.DataFrame,
             funding: pd.DataFrame | None = None,
             cost_bps: float | pd.Series = 10.0) -> Result:
    """Vectorised daily backtest with drift-aware turnover. No lookahead:
    weights[t] earn returns[t+1]."""
    cols = weights.columns.union(returns.columns)
    idx = returns.index
    W = weights.reindex(index=idx, columns=cols).ffill().fillna(0.0)
    R = returns.reindex(index=idx, columns=cols).fillna(0.0)
    F = (funding.reindex(index=idx, columns=cols).fillna(0.0)
         if funding is not None else pd.DataFrame(0.0, index=idx, columns=cols))
    c = (cost_bps.reindex(cols).fillna(cost_bps.max()).values / 1e4
         if isinstance(cost_bps, pd.Series) else np.full(len(cols), cost_bps / 1e4))

    w = W.values
    r = R.values
    f = F.values
    n = len(idx)
    held = np.zeros(len(cols))          # weights held going into day i
    daily = np.zeros(n); turn = np.zeros(n); gross = np.zeros(n)
    costs = np.zeros(n); fund = np.zeros(n)
    for i in range(n):
        # 1) earn day i on weights held from close i-1
        pr = float(held @ r[i])
        fp = -float(held @ f[i])                      # longs pay positive funding
        port = pr + fp
        gross[i] = np.abs(held).sum()
        # 2) drift held weights to the close of day i
        denom = 1 + port
        drifted = held * (1 + r[i]) / denom if denom > 0 else held * 0
        # 3) rebalance at close i to target w[i]
        dw = np.abs(w[i] - drifted)
        cost = float(dw @ c)
        turn[i] = dw.sum()
        costs[i] = cost
        fund[i] = fp
        daily[i] = (1 + port) * (1 - cost) - 1 if denom > 0 else -1.0
        held = w[i].copy()
        if daily[i] <= -1:
            daily[i] = -1.0
            held[:] = 0
    s = lambda a: pd.Series(a, index=idx)  # noqa: E731
    d = s(daily)
    return Result(d, (1 + d).cumprod(), s(turn), s(gross), s(costs), s(fund))


def scramble(score: pd.DataFrame, seed: int) -> pd.DataFrame:
    """Per-date permutation of the score across the symbols that have a value."""
    rng = np.random.default_rng(seed)
    v = score.to_numpy(dtype=float, copy=True)
    for i in range(len(v)):
        m = ~np.isnan(v[i])
        if m.sum() > 1:
            v[i, m] = rng.permutation(v[i, m])
    return pd.DataFrame(v, index=score.index, columns=score.columns)


def null_test(score: pd.DataFrame, to_weights, returns: pd.DataFrame,
              funding: pd.DataFrame | None, cost_bps, start: str, end: str | None = None,
              n: int = 200, periods: int = 365, metric: str = "sharpe") -> dict:
    """p-value of the real strategy's `metric` on [start, end] vs scrambled-score nulls."""
    real = backtest(to_weights(score), returns, funding, cost_bps).metrics(periods, start=start, end=end)
    nulls = []
    for k in range(n):
        m = backtest(to_weights(scramble(score, k)), returns, funding, cost_bps).metrics(
            periods, start=start, end=end)
        nulls.append(m.get(metric, np.nan))
    nulls = np.array(nulls, dtype=float)
    p = (1 + np.sum(nulls >= real[metric])) / (1 + np.sum(~np.isnan(nulls)))
    return {"real": real[metric], "null_mean": float(np.nanmean(nulls)),
            "null_p95": float(np.nanpercentile(nulls, 95)), "p": float(p), "n": n}
