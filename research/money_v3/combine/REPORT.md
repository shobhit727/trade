# Combining every stream: diversification helps, optimising the weights does not
Reproduce: `PYTHONPATH=. python3 research/money_v3/combine/{run,alloc}.py`. 28 daily streams from money_v1/v2/v3, passes and failures alike.

**1. All subsets (`run.py`), walk-forward 2022 to Nov 2026.** Each year scores every subset of the 24 streams with the best training Sharpe (2^24 = 16.8M per fold).
- Best subset by training score: Sharpe 1.40. Average of the top 5000: 1.97. All 28-stream pool at equal risk: 1.83. Random subsets: median 1.60.
- So picking the single best combination is worse than a random one. Training rank vs next-year rank: correlation 0.12, 0.41, 0.64, 0.09, -0.08.

**2. Account sizing (`alloc.py`), 2021 to Nov 2026, crash limit 15%, Rs lakh/yr including ETF and liquid-fund returns.**
| book | pre-tax | after 31.2% F&O tax | after tax, no other income | max DD |
|---|---|---|---|---|
| optimiser, return-seeking | 4.42 | 3.15 | 3.32 | -111% (account wiped out) |
| optimiser, balanced | 3.16 | 2.43 | 2.56 | -38% |
| optimiser, no crypto | 0.45 | 0.23 | 0.34 | -26% |
| fixed: index + stock strangle on 15% NIFTY / 15% gold / 70% liquid | 2.84 | 2.23 | 2.61 | -4.5% |
| same holdings, no options | 1.75 | 1.48 | 1.52 | -5.0% |

**Correction 2026-12-24 (gap):** stock crash loss in section 3 was measured on the entry day only. Checked nightly, only about 4 one-lot names fit under 15%, not 6.

**Correction 2026-12-24:** `o5_rebuild` marks the stock legs daily and finds a 27% of capital drawdown over 2016-26, so every DD figure here that includes stock strangles is understated.

**Limits, all of which flatter the fixed books**
- Not out-of-sample: the strangle legs and the 15/15/70 mix were chosen after seeing this period. Stock strangles lost money in 2016-19, outside this window.
- Fractional lots. The 15% book needs about Rs 5L notional per index leg; see lot sizes in the final report. Whole lots are lumpier.
- The stock strangle is booked at monthly exit, so its drawdown inside the month is invisible.
- Pledged-collateral haircuts, and 13-15% blended tax on ETF/liquid gains, are approximations. Liquid fund assumed at 6%.

**3. Whole lots (`wholelots.py`), 15% NIFTY / 15% gold / 70% liquid underneath, 2021 to Nov 2026.** Net Rs lakh/yr: 31.2% F&O tax / no other income.
| options sold | net | crash loss incl. ETFs | margin |
|---|---|---|---|
| none | 1.53 / 1.56 | 2% | 0% |
| index plan only (1 NIFTY + 1 SENSEX lot) | 1.97 / 2.21 | 12.7% | 13% |
| index plan + 1 stock | 2.13 / 2.43 | 14.6% | 20% |
| 6 stocks, no index | 2.44 / 2.88 | 13.9% | 40% |
| index plan + 7 stocks (breaks the 15% rule) | 3.03 / 3.75 | 26.6% | 60% |
Under the crash limit, stock strangles earn more per unit of crash risk than the index strangle. Stock legs alone made about Rs 0.34L/yr in 2016-20.
Crash loss for stocks uses the worst historical book, all names falling 10% together; a single name can gap far more (SBI +33%, 2017).
