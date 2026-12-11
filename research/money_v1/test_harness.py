"""Property tests for harness.py. Run: python3 -m pytest research/money_v1/test_harness.py -q"""
import numpy as np
import pandas as pd
import pytest

from research.money_v1.harness import after_tax_equity, backtest, scramble

IDX = pd.date_range("2021-01-01", periods=400, freq="D")


def _rets(seed=0, k=3):
    rng = np.random.default_rng(seed)
    return pd.DataFrame(rng.normal(0.001, 0.03, (len(IDX), k)), index=IDX,
                        columns=[f"S{i}" for i in range(k)])


def test_buy_and_hold_matches_asset():
    R = _rets()
    W = pd.DataFrame(0.0, index=IDX, columns=R.columns); W["S0"] = 1.0
    res = backtest(W, R, cost_bps=0)
    expected = (1 + R["S0"].iloc[1:]).prod()
    assert res.equity.iloc[-1] == pytest.approx(expected, rel=1e-9)


def test_no_lookahead_weight_today_earns_tomorrow():
    R = _rets()
    W = pd.DataFrame(0.0, index=IDX, columns=R.columns)
    W.iloc[10, 0] = 1.0                          # decided at close of day 10 only
    res = backtest(W, R, cost_bps=0)
    assert res.daily.iloc[10] == 0.0
    assert res.daily.iloc[11] == pytest.approx(R.iloc[11, 0])


def test_full_rotation_costs_one_round_trip():
    R = _rets() * 0
    W = pd.DataFrame(0.0, index=IDX, columns=R.columns)
    W.iloc[:5, 0] = 1.0
    W.iloc[5:, 1] = 1.0
    res = backtest(W, R, cost_bps=10)
    assert res.turnover.iloc[5] == pytest.approx(2.0)
    assert res.costs.iloc[5] == pytest.approx(2 * 10 / 1e4)


def test_holding_still_is_free_after_entry():
    R = _rets()
    W = pd.DataFrame(0.0, index=IDX, columns=R.columns); W["S0"] = 1.0
    res = backtest(W, R, cost_bps=10)
    assert res.turnover.iloc[1:].sum() == pytest.approx(0.0, abs=1e-12)


def test_funding_long_pays_short_receives():
    R = _rets() * 0
    F = pd.DataFrame(0.0003, index=IDX, columns=R.columns)
    W = pd.DataFrame(0.0, index=IDX, columns=R.columns)
    W["S0"] = 1.0; W["S1"] = -1.0
    res = backtest(W, R, funding=F, cost_bps=0)
    assert res.funding.iloc[1:].sum() == pytest.approx(0.0, abs=1e-12)
    W2 = W.copy(); W2["S0"] = 0.0
    assert backtest(W2, R, funding=F, cost_bps=0).funding.iloc[5] == pytest.approx(0.0003)


def test_tax_no_loss_offset():
    d = pd.Series(0.0, index=pd.date_range("2021-01-01", "2022-12-31"))
    d.iloc[0] = 0.10                      # +10% in 2021
    d.iloc[-1] = -0.10                    # -10% in 2022
    eq = after_tax_equity(d, 0.3)
    assert eq.iloc[0] == pytest.approx(1.07)
    assert eq.iloc[-1] == pytest.approx(1.07 * 0.9)


def test_scramble_preserves_row_values():
    s = _rets()
    s.iloc[3, 1] = np.nan
    x = scramble(s, 1)
    for i in [0, 3, 50]:
        assert sorted(x.iloc[i].dropna()) == pytest.approx(sorted(s.iloc[i].dropna()))
    assert np.isnan(x.iloc[3, 1])
