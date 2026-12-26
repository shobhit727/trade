# Stock options 2016-2026: NO PASS. The pre-registered index rule is SHELF (near miss). Nothing found by optimisation is usable.
Data unseen before this run. Charged: protocol costs, slippage 2% of premium (top-30 names by traded notional that day) else 4%, min Rs 0.10.
Run: `python -m research.money_v3.o3_stock_options.{build,run,checks,daily}`. `daily.csv` = the rule, 7 names, Rs 48L notional.

## Step 1: sell 1.5x-straddle strangle E-5, close E-1, both legs >=100 contracts (no optimisation)
All years, Rs 57L notional (60% margin at 22%). 313 names, 10,391 trades; premium 60 bps, buy-back 38, net 9.1 bps per trade.
| book | costs | t (monthly) | Rs/yr pre-tax | worst month |
|---|---|---|---|---|
| all names (~79/month) | headline | 3.00 | 88k | -1.40L |
| 7 most liquid | index-style 0.5% | 2.80 | 130k | -3.03L |
| 7 most liquid | headline | 2.68 | 126k | -3.08L |
| 7 most liquid | ALL costs x2 | 1.50 | 71k | -3.19L |
| all names | ALL costs x2 | -0.41 | -12k | -1.52L |
- Yearly, 7 names at 57L (Rs k): 16:160 17:-312 18:-39 19:-37 20:444 21:339 22:180 23:214 24:187 25:187 26:51. All the profit is 2020 on; 2016-19 lost.
- **Gap rule:** -10% gap at 57L = 12.8% of 21L (median month), 17.7% worst: fails 15%. Cut to 48L (margin 50%); +7% then <=13%.
- **At 48L, 7 names:** all years Rs 1.06L/yr pre-tax, 73k after flat 31.2% tax, 1.06L with no other income; t 2.68, max DD -4.3L.
  2020-26 only: 1.95L / 1.34L / 1.95L, t 7.3, DD -0.4L. 2016-19: -48k/yr. Do not quote 2020-26 alone.
- Capital: median lot notional 2025-26 is Rs 6.4L, so 48L = about 7 one-lot names. The 190-name average is not holdable.
- Fill risk: entry premium 5% worse -> t 2.24 (7 names), 10% worse -> 1.78. No bid/ask history.
- Entry day E-3..E-10 x distance 0.5-2.0 (7 names): t 1.8-6.3, mostly positive; E-12/E-15 weaker with worst months to -14L.
- Events: March 2020 +1.6L, June 2024 +22k (57L). Worst months 2017-10 -3.1L (SBI +33% recap gap), 2019-09 -2.5L (tax-cut rally).
- Worst single slots (Rs 8.1L each): RCOM 2017-12 -2.9L, POLICYBZR 2026-09 -2.6L, SBIN 2017-10 -2.2L, YESBANK 2018-09 -1.7L.
- Yes Bank 2020-03 (+46k) and Adani 2023-01 (+5k) were missed by CALENDAR LUCK; IndusInd 2025-03 not eligible at E-5; at E-15 it lost -1.9L/slot.
- Monthly correlation with v6 index strangle: -0.18 (7 names), -0.30 (all). In v6's worst 5 months this made 4 of 5.
- Per name (>=36 months): 33 of 107 pass FDR q<.05 vs 5 by chance. Inflated: short-option skew flatters t; do not pick names from this.

## Step 2: nested walk-forward, stitched 2020-26, 57L, headline costs, 7-name book (Rs k/yr pre-tax, t)
Exhaustive grid with neighbour-median pick (in place of TPE): 4,728 sets, 33k evaluations. rnd = one seeded random set per year.
| family | optimised | default | rnd | verdict |
|---|---|---|---|---|
| a strangle day/distance/exit/wings | 44 (0.2) | 232 (7.3) | 163 (2.4) | optimiser chose E-12/13, 2.5x; -12L month. Keep default |
| b IV-RV long-short | -354 (-1.4) | -296 (-2.2) | -471 (-2.3) | fail; roughly zero even at index costs (opt, all names) |
| c earnings proxy (IV jump, season) | 172 (1.0) | 48 (0.9) | -303 (-1.9) | fail; -9.9L month |
| d dispersion NIFTY/BANKNIFTY | 53 (0.7) | -544 (-4.6) | -100 (-2.7) | fail |
| e skew | -27 (-0.2) | 162 (2.9) | 16 (0.1) | optimiser -10.6L month; default risk reversal near miss |
| f covered calls (futures + call) | -284 (-1.2) | -362 (-0.9) | -201 (-0.7) | fail; call leg alone +222 (2.7), futures -584 |
| g buy cheap options | -266 (-1.9) | -570 (-4.1) | -340 (-3.6) | fail |
Optimised beat both default and random only in c, d, g, none with t above 1.0 (g still loses). **It adds nothing here.** Skew default at x2 costs: t 1.3; all names negative.

## Limits
- Lots before July 2024 estimated. Trades spanning inferred corporate actions or >15% lot changes dropped (10 of 10,401 in step 1).
- Exit strike untraded (0.3-0.7% of legs): Black-Scholes at that day's ATM vol plus one extra slippage.
- NIFTY dispersion members = top-N F&O names by trailing cash value (proxy); BANKNIFTY = fixed bank list, not point-in-time.
- Margin 22% is an assumption; broker stock-option margins rise in volatile weeks. Gap stress uses entry date, IV x1.5.
- Live use of F&O conflicts with GOAL.md sec 3; paper only.
