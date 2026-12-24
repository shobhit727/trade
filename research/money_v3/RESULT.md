# money_v3 result (running log, updated 2026-12-24)
**Goal:** Rs 30 lakh/yr after tax on Rs 21 lakh. **Best so far within the 15% crash limit: Rs 2.4-2.9 lakh/yr** (hindsight, not cleared for real money).
Rules: `PROTOCOL.md`. Ranges are 31.2% F&O tax / no other income. Nothing here places orders.

## Best plan today (`combine/`, whole lots, 2021 to Nov 2026)
15% NIFTY ETF, 15% gold ETF, 70% liquid fund, plus options sold on top:
| options sold | net Rs lakh/yr | -10% overnight gap | margin |
|---|---|---|---|
| none | 1.53 / 1.56 | 2% | 0% |
| 1 NIFTY + 1 SENSEX lot, never both overnight | 1.97 / 2.21 | 12.7% | 13% |
| 6 stock strangles, one lot each | 2.44 / 2.88 | 13.9% | 40% |
| index plan + 7 stocks | 3.03 / 3.75 | 26.6%, breaks the limit | 60% |

Caveats: parts were picked after seeing this period; stock legs made only about Rs 0.34L/yr in 2016-20; a single stock can gap far more than
10%; stock P&L is booked at monthly exit, so drawdowns are understated. The stock-option rule has not been rebuilt independently.

## Tracks
| track | question | status | outcome |
|---|---|---|---|
| `o1_all_strategies` | 87 repo strategies tuned on 1,487 stocks and 465 perps | done | fail. 58M evaluations, 0 pairs pass FDR |
| `o2_strangle_opt` | can optimisers improve the index strangle? | done | no. Fixed rule 98k/yr pre-tax vs 50-73k tuned for return |
| `o3_stock_options` | sell premium on NSE stock options | done | near miss. t 2.7, 1.06L/yr pre-tax at Rs 48L notional; x2 cost t 1.5 |
| `combine` | every subset of 28 streams; optimised sizing | done | mixing helps, optimised weights hurt (one lost the whole account) |
| `o4_crypto_options` | Deribit / Delta India BTC and ETH options | paused (batch 3), data part-downloaded | |
| `o5_rebuild` | independent rebuild of o3, with daily drawdown | running | |
| `hundred/h1_harness` | is the harness or optimiser itself flawed? | running | |
| `hundred/h2_ml_stocks` | one model over all NSE stocks | paused (batch 2) | |
| `hundred/h3_events` | delivery, FII positions, bulk deals, results, index changes | paused (batch 2), 4 of 20 done, all fail | |
| `hundred/h4_options` | more profit per rupee of crash loss | running | |
| `hundred/h5_crypto` | pooled learning, funding, listings, fills | paused (batch 3) | |

## Open before real money
Real bid/ask fills, broker margins, tax treatment (CA), and `GOAL.md` section 3, which bans F&O, shorts and leverage: only the owner can amend it.
