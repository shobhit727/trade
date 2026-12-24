# Intraday short of stocks that usually rise overnight: FAIL (looked like Rs 7L/yr after tax)
Lead from h3 E17. Rebuilt separately in `attack.py`: short at the open the 5 stocks (Rs 20cr+ daily value) with the highest 60-day mean overnight return, cover at the close.
| version, no leverage on Rs 21L, pre-tax Rs L/yr | 2008-15 | 2016-20 | 2021-26 |
|---|---|---|---|
| every short covered at the close | 15.0 | 13.8 | 11.6 (t 4.5) |
| stocks locked at the upper band covered next open +2%; no trade-to-trade names | 13.8 | 9.9 | **-3.5** (t -1.3) |
| same, 10 bps slippage per side instead of 5 | 8.5 | 4.6 | -8.2 |
| F&O stocks only (no price bands), 5 names | 15.1 | 10.1 | 2.6 (t 1.2, drawdown -44%) |
| random 5 names | -0.6 | -2.0 | -0.7 |

580 of 6,655 shorts in 2021-26 (9%) ended locked. The effect was real in earlier years and has faded. The +2% auction cost is an assumption.
Shelf: F&O-only version, if fills at the opening auction and closing session cost under about 3 bps a side.
