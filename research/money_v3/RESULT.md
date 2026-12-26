# money_v3 result (running log, updated 2026-12-25)
**Goal:** Rs 30 lakh/yr after tax on Rs 21 lakh. **Best so far within the 15% overnight-crash limit: about Rs 2.5 lakh/yr**
(30% NIFTY ETF, 30% gold ETF, 40% liquid, plus the index strangle; 2022-26, max drawdown -9.5%, crash loss 14.6%). Without options the same ETFs made 1.85L/yr over 2007-26. Hindsight in the selection; not cleared for real money.
**With the pooled same-day shorts (`v14_kelly_book`): Rs 4.7-6.3 lakh/yr after tax at 10-5 bps slippage** (same crash loss, drawdown -17 to -20%, 2026 only 0.4-2.3 lakh). **The effect may have ended in 2026 (`v15_auction`).** Paper trading decides.
**Yardstick:** simply holding NIFTY 500 made 12.1%/yr after tax over 2007-26 (about Rs 2.5 lakh in an average year on Rs 21 lakh), with far deeper falls.
Rules: `PROTOCOL.md`. Ranges are 31.2% F&O tax / no other income. Nothing here places orders.

## Simple holdings beat most of the research (`v9_ban_short/etf_long.py`, taxed every year)
| holding | L/yr after tax 2007-26 | 2013-18 (weak gold) | 2019-26 | max drawdown |
|---|---|---|---|---|
| 100% NIFTY ETF | 1.91 | 2.10 | 2.29 | -61% |
| 50% NIFTY / 50% gold | **2.43** | 1.03 | 2.86 | -29% |
| 30% NIFTY / 30% gold / 40% liquid | 1.85 | 0.99 | 2.10 | -16% |
| 15% / 15% / 70% | 1.39 | 0.94 | 1.50 | -6% |

The index strangle adds about Rs 0.35-0.4L/yr on top. Gold's 2019-26 run flatters every gold mix.

## Earlier plan (`combine/`, whole lots, 2021 to Nov 2026)
15% NIFTY ETF, 15% gold ETF, 70% liquid fund, plus options sold on top:
| options sold | net Rs lakh/yr | -10% overnight gap | margin |
|---|---|---|---|
| none | 1.53 / 1.56 | 2% | 0% |
| 1 NIFTY + 1 SENSEX lot, never both overnight | 1.97 / 2.21 | 12.7% | 13% |
| 4 stock strangles, one lot each | 2.17 / 2.50 | about 15% | 27% |
| 6 stock strangles, one lot each | 2.44 / 2.88 | **over the limit** (13.9% at entry only) | 40% |
| index plan + 7 stocks | 3.03 / 3.75 | 26.6%, breaks the limit | 60% |

Caveats: parts were picked after seeing this period; stock legs made only about Rs 0.34L/yr in 2016-20; a single stock can gap far more than
10%; stock P&L is booked at monthly exit, so drawdowns are understated. 
**Gap correction 2026-12-24 (h4):** stock crash loss had been checked only on the entry day. Checked every night held, seven one-lot names lose 27-32%
and only about 4 names fit under 15%. Four names on the 2016-26 record: about Rs 69k/yr pre-tax on Rs 25.6L notional (scaled from o5).

**Independent rebuild (`o5_rebuild`)**: reproduced within 10% (t 2.73, Rs 1.085L/yr pre-tax at Rs 48L notional). It also found:
- Marked daily, the 7-name book fell Rs 5.68L, which is **27% of Rs 21L** (11.8% of notional). At 6 lots (Rs 38L) that scales to about 21%.
- All the profit came after 2019: -44k/yr in 2016-19, +1.96L/yr in 2020-26.
- Fills halfway to the day's low/high turn it into a loss (t -0.74). x2 cost: t 1.55.
- Single-name shocks: SBI +32% in Oct 2017 cost 28% of that slot's notional; a Yes Bank-sized gap (+45%) would cost about Rs 2.6L on one lot.

## Tracks
| track | question | status | outcome |
|---|---|---|---|
| `o1_all_strategies` | 87 repo strategies tuned on 1,487 stocks and 465 perps | done | no edge found in 58M evaluations, **but the test only had power for large edges** (see h1) |
| `o2_strangle_opt` | can optimisers improve the index strangle? | done | no. Fixed rule 98k/yr pre-tax vs 50-73k tuned for return |
| `o3_stock_options` | sell premium on NSE stock options | done | near miss. t 2.7, 1.06L/yr pre-tax at Rs 48L notional; x2 cost t 1.5 |
| `combine` | every subset of 28 streams; optimised sizing | done | mixing helps, optimised weights hurt (one lost the whole account) |
| `o4_crypto_options` | Deribit / Delta India BTC and ETH options | paused (batch 3), data part-downloaded | |
| `o5_rebuild` | independent rebuild of o3, with daily drawdown | done | reproduces within 10%; true drawdown is larger than o3 showed |
| `hundred/h1_harness` | is the harness or optimiser itself flawed? | done, 2 checks skipped | old test was too weak. Corrected pooled rerun: 5 NSE strategies have a signal before costs, **0 after costs**; same for crypto (9, then 0) |
| `hundred/h2_ml_stocks` | one model over all NSE stocks | done | fail 20/20. Finds planted edges, but none beats equal-weighting the universe (excess t <= 1.3) |
| `hundred/h3_events` | delivery, FII positions, bans, results, dividends, index changes | done, 20 ideas | one candidate, E06, judged in `v11_results_short`; E04 in `v9_ban_short`; the rest fail or shelf |
| `v11_results_short` | short the day after a >2% fall on results, same day | done, paper trade | near miss: 1.9L/yr after tax on real 1-minute prices (t 3.0) after an independent review; 1.2L at 10 bps slippage |
| `v12_intraday_drift` | next-day falls beyond results days | done | fail alone: best rule false (locked stocks); faded gap-up short t 1.0 on 1-minute prices |
| `v14_kelly_book` | three same-day shorts pooled, equal bets | **passed its frozen test**, paper trade | 4.0L/yr after tax at 5 bps (t 3.8), 2.3L at 10 bps; 2026 weak; drawdown -16% |
| `v15_auction` | trade the opening auction itself, both sides | done | shelf: 37 bps gross for years, 7 bps in 2026 |
| `v13_ipo` | one retail lot per IPO | done | shelf: at most about Rs 20,000 a year per person |
| `v7_intraday_short` | short overnight risers within the day | done | fail. Rs 7L/yr after tax on paper, a loss once upper-circuit locks are included |
| `v8_released_models` | released models as they are: Kronos, EXAONE-Forecast-for-Finance, Chronos-2 | done | fail. No usable direction skill; real volatility skill, not yet worth money. EXAONE's licence forbids trading use |
| `v9_ban_short` | short on a stock's first F&O-ban day, same day | done | **shelf + paper trade.** 3.3L/yr after tax 2022-26 (t 3.4), 14 good years, but near zero in 2025-26 |
| `v10_grid` | crypto grid that won every quarter | done | fail. Hourly-bar artefact; loses 6.8L/yr on true 1-minute prices |
| `hundred/h4_options` | more profit per rupee of crash loss | done | none of 20 pass (12,700 variants). Best equal the plain strangle, about 90k/yr pre-tax. h19 ranked 1st of 3,016 in training, 179th on test |
| `hundred/h5_crypto` | carry, listings, fills, positioning, seasonality | done, 20 ideas | no pass; C04, C05, C15, C19 shelf; C18 failed in `v10_grid` |

## Open before real money
Real bid/ask fills, broker margins, tax treatment (CA), and `GOAL.md` section 3, which bans F&O, shorts and leverage: only the owner can amend it.
