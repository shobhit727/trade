# Short the day after a bad results reaction, same day: NEAR MISS, best candidate so far. Paper trade
Rule (h3 E06): results day r; fall over 2% from close r-1 to close r+1 on over 2x normal value; short the next morning, cover that afternoon. Up to 5 stocks, Rs 4.2L each, no overnight position.
Rebuilt separately from daily prices (`daily_check.py`), then on every tradable 1-minute day since 2022 (`fills.py`, `book.py`).

**Daily prices, 2010-26:** positive in all four periods, also with circuit locks, no trade-to-trade stocks and 10 or 20 bps slippage a side. F&O stocks alone: no edge left in 2025-26.

**1-minute prices 2022-26, stocks on Zerodha's current intraday list and not in F&O (1,455 trades, 84% of the selected ones had data), Rs L/yr pre-tax (after tax):**
| fill | 2022-26 | 2022-24 | 2025 | 2026 |
|---|---|---|---|---|
| average price 09:16-09:20, + 5 bps a side | **2.6 (1.8), t 2.8** | 2.3 (1.6) | 4.5 (3.1) | 1.5 (1.0) |
| + 10 bps a side | 1.6 (1.1), t 1.7 | 1.6 (1.1) | 3.2 (2.2) | 0.0 |
| opening print + 10 bps | 4.0 (2.8), t 3.7 | 1.6 (1.1) | 8.1 (5.6) | 7.0 (4.9) |
Selling at the minute lows and covering at the highs removes the whole edge. Drawdown -10%, worst day -4.2% of capital (24 Jul 2024). Without the 10 best days: 1.3L pre-tax.

**In the account (`combine.py`), after tax, 30% NIFTY / 30% gold / 40% liquid + index strangle, 2022-26:**
| | L/yr | 2025-26 | 2026 | max drawdown | crash loss |
|---|---|---|---|---|---|
| without | 2.45 | 2.87 | 0.82 | -9.5% | 14.6% |
| with, 5 bps | **4.20** | 4.89 | 1.67 | -12.0% | 14.6% |
| with, 10 bps | 3.53 | 3.91 | 0.59 | -13.0% | 14.6% |

**Why not a pass:** t 2.8 (3 needed) at 5 bps, zero in 2026 at 10 bps, picked from 2,560 variants, and today's broker list is applied to the past. Real fills are unknown.
The "not F&O" filter was added after seeing results. `GOAL.md` bans shorts and intraday.

**Paper record:** `PYTHONPATH=. python3 research/money_v3/v11_results_short/paper.py`, any evening from 28 Dec 2026. Replay of November 2026: 47 of 49 picks match the backtest (2 differ);
44 scored trades **lost Rs 41,000** before tax. Drop the idea if it is negative after 8 weeks.

**Entry orders (`entry.py`), 15 limit-order variants, same size caps as above:** a limit sell 30-60 bps below the opening print until 10:00, else skip, makes 1.9-2.1L after tax (t 3.4-3.6) against 1.8L (t 2.8) for
the average-price entry. Small gain, chosen in-sample; 15 bps slippage still cuts it to 1.0L. Selling in the opening auction itself would be worth more, but auction depth in these stocks is unknown; the paper tool now records both prices.
**Tax:** losses on same-day shares are speculative and cannot offset option profits. `combine.py` now applies this; the account figures barely change (3.51L instead of 3.53L at 10 bps).

**Independent review (after the tables above).** No lookahead found. Fixed: covers locked at the upper limit now cost 2% extra (3 trades); brokerage was counted twice (6 bps, now 3.5 bps + Rs 47); the paper tool ignored the volume cap
and could take a split or bonus for a fall. Corrected 2022-26 result, 5 bps a side: 2.7L pre-tax, **1.9L after tax, t 3.0**; 10 bps: 1.2L, t 1.9; limit entry (open -30 bps): 2.0L, t 3.6. November 2026 replay: -Rs 3,166 instead of -41,414
(+Rs 43,028 if sold in the opening auction). 269 of 1,724 picks still lack 1-minute data because the download ranked before filtering; being fetched, so these figures are provisional. The account table above predates the fixes.
