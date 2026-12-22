# money_v1 result (NSE data to 2026-12-11, crypto to 2026-11-30)

**No strategy tested here has a proven edge that is still paying after Indian tax.**
Best defensible holding: 50/50 NIFTYBEES/GOLDBEES, rebalanced yearly. Optional speculative sleeve: at most 10% in the
BTC(5,50)/ETH(15,80) moving-average rule.

| track | TEST net CAGR | after tax | MaxDD | null p | verdict |
|---|---|---|---|---|---|
| N1 NSE stock book (low-vol, N=10) | 14.3% | 11.5% | -27% | 0.69 | fail; survivor universe |
| N2 ETF rotation top-2 of 5 | 18.9% | 15.1% | -19% | 0.14 | fail |
| N2 ETF rotation top-1 of 9 | 23.8% | 19.2% | -50% | 0.33 | fail |
| N2 NIFTY 200dma timing | 8.6% | 6.7% | -18% | - | fail |
| C1 crypto momentum L/S | -26.8% | -26.8% | -66% | 0.005* | fail; *null pays more cost, p not meaningful |
| C2A hedged carry | 1.1% | 0.6% | -1% | 0.91 | fail |
| C2B cross-sectional carry | -20.0% | -23.7% | -80% | 0.34 | fail |
| C3 crypto trend, top 10 | 8.5% | 5.9% | -27% | 0.39 | fail |
| C4 crypto reversal | -31.7% | -31.7% | -77% | 0.39 | fail |
| C4 anti-lottery | -7.1% | n/a | n/a | 0.12 | fail |

NSE TEST starts 2019-01, crypto TEST starts 2024-01.

## The MA rule (prior repo lead; spot, 15 bp/side)
- Clean window 2017-11..2024-07 (tuned on 2024-08..2026-08): 65%/yr, Sharpe 1.22, MaxDD -58%, shift-null p=0.008
  (independent rebuild 0.016). 29/30 neighbouring MA pairs beat holding on Sharpe.
- Clean 2022-01..2024-07: 4%/yr, p=0.38 (rebuild 0.43). Not distinguishable from chance.
- Tax per winning trade with no loss offset (s.115BBH): 33%/yr, -6%/yr, and 8%/yr in the tuned window.
  2022 to 2026-11 combined: about +0.5%/yr after tax.
- Dropping the 3 best trades: 65% -> 17%. On 10 other old coins it beat equal-exposure holding on 5 of 10
  before 2024-08. BTC/ETH is partly hindsight.

## Fallback mix, after tax (2019-01..2026-11, trade-level crypto tax)
| crypto rule share | CAGR | worst calendar year |
|---|---|---|
| 0% | 12.6% | -3.4% |
| 10% | 15.3% | -3.9% |
| 20% | 17.8% | -4.4% |
| 30% | 20.0% | -9.4% |

The uplift comes from 2020-21 and must not be extrapolated. 50/50 alone made 8.2% (6.5% after tax) in 2010-2018,
below NIFTY (9.0%). It was a benchmark, not a selected strategy, and gold had an unusually strong 2019-26.
MaxDD -21%, which breaches the -15% halt in GOAL.md 3.3.

## Corrections
- The yearly crypto tax proxy in PROTOCOL.md/harness.py is NOT conservative for spot: losses cannot offset gains within
  a year either. Use `final/tax_mix.py`.
- LIQUIDBEES price data returns only 3.1%/yr (interest mostly missing). N2 therefore understates timing's cash return
  and understates financing cost: the leveraged rows are flattered.
- After-tax NSE figures use a flat 20% proxy; NSE figures exclude dividends as reported by the tracks.

Reproduce: `PYTHONPATH=. python3 research/money_v1/final/run.py` and `.../final/tax_mix.py`. Null/verify details per track REPORT.md.
