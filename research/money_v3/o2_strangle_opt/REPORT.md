# O2: optimisers on the v6 strangle, nested walk-forward 2021-2026
**Verdict: optimisation does not make more money. Keep the v6 rule.** At the same 15% gap limit v6 earns Rs 98k/yr stitched; the best
optimised return book earns Rs 73k. Optimising for Sharpe does lift unseen Sharpe (1.4 to 2.3-4.6), but by selling very far options that
pay only Rs 34-47k/yr at the gap limit. Rs 30L/yr is about 30 times out of reach.

## Stitched 2021-26 (each year traded with the pick from earlier years; size = 15% gap / 60% margin as measured on TRAINING)
| book | Rs/yr pre-tax | after 31.2% | Sharpe | t | max DD | worst day | gap seen | margin | x2 cost | x4 cost |
|---|---|---|---|---|---|---|---|---|---|---|
| **v6 medium (E-3,E-2)** | 97.7k | 67.2k | 1.42 | 4.2 | -3.9% | -3.9% | 15.2% | 20% | 90.7k | 76.6k |
| v6 large | 89.0k | 61.3k | 1.46 | 4.1 | -4.3% | -4.3% | 15.1% | 20% | 81.9k | 67.5k |
| v6 medium, NIFTY only | 86.3k | 59.4k | 1.19 | 3.2 | -3.9% | -3.9% | 15.7% | 20% | 79.3k | 65.3k |
| NSGA-II, return | 72.9k | 47.5k | 0.63 | 1.7 | -9.2% | -4.5% | 15.8% | 33% | 56.4k | 23.2k |
| DE, return | 56.2k | 33.2k | 0.40 | 1.0 | -11.7% | -7.5% | 16.7% | 39% | 41.6k | 12.5k |
| TPE, return | 49.8k | 34.2k | 0.54 | 1.5 | -7.7% | -4.3% | 21.2% | 33% | 30.7k | -7.5k |
| NSGA-II, Sharpe | 46.9k | 32.3k | 2.26 | 5.9 | -2.0% | -2.0% | 17.0% | 32% | 39.4k | 24.5k |
| DE, Sharpe | 34.4k | 23.7k | 4.60 | 12.3 | -0.4% | -0.4% | 18.4% | 27% | 29.3k | 19.1k |
| TPE, Sharpe | 13.2k | 9.1k | 0.97 | 2.3 | -1.1% | -0.7% | 23.7% | 42% | 6.1k | -7.9k |
Random parameters (300 draws): median Rs 8k, Sharpe 0.26, 95th pct Rs 45k / 1.24; 67% make money. Tax with no other income (slab): nil.
- Return books beat random but not v6. Sharpe books (DE, NSGA) beat both on Sharpe, not on rupees.
- Optimisers (177k evaluations): in training DE >> NSGA-II > TPE; unseen, on return NSGA-II > DE > TPE. Training 9-20%/yr became 2-3%.
- DE Sharpe meets t, x2, margin and year-spread, but must shrink to 15% gap (about Rs 28k). Median premium sold Rs 4.6: no bid/ask data.

## Parameter stability across 7 folds
- **Stable:** never enter at E-4; return picks favour E-3, Sharpe picks E-2; VIX cap and "rich" minimum mostly off in DE/NSGA return.
  Return picks: put 0.7-1.2 x straddle, call usually farther, call wing mostly none. Sharpe picks: both sides 2.4-3.0 (box edge), no
  wings, no BANKNIFTY, DE mostly smaller size at high VIX percentile.
- **Bouncing:** index weights (NIFTY <-> BANKNIFTY), take-profit, stop, strike-threat exit, hedge, richness coefficient, nearly all of TPE.
- **Delta hedging:** DE/NSGA mostly pick none. SENSEX is rarely picked: too little history to be in training before 2025.
- v6 per index 2021-26 (bps/expiry, t): NIFTY 5.1/3.4, BANKNIFTY 9.2/3.8, SENSEX 5.2/2.5, FINNIFTY 7.9/4.3, MIDCP 10.3/3.7; 5 of 5 pass FDR.

## Deployable plan, whole lots, Rs 21L: NIFTY E-3 (65) + SENSEX E-2 (25), one lot each, never two open overnight
1.5 x straddle, hold to expiry. Gap 10.7%, margin 13%. Historic calendar (102 clashing entries skipped 2021-26):
**Rs 65k/yr pre-tax, 45k after flat tax** (slab: 65k); Sharpe 1.1, t 3.4, DD -3.3%, worst day -2.3%, worst month -Rs 40k; x2 61k, x4 51k.
Years 2021-26: 77k, 94k, 36k, 7k, 93k, 82k. March 2020 (**training years only, NIFTY only**): -Rs 99k; 20 Feb-10 Apr -Rs 166k; worst day -122k.
With today's Tue/Thu expiries the two legs do not clash, so up to about Rs 0.9-1.2L is plausible; **honest ceiling at 15% gap about Rs 1L/yr**
(v6 medium scaled to 15%: 98k, 67k after tax). A second concurrent lot breaks the limit. A SEBI expiry-day change would break the spacing.

## Caveats
- Nothing here is unseen data for the family: v6 came from looking at NIFTY history. The plan's two entry days were chosen for calendar
  spacing after seeing single-leg results. Choosing the best of 6 optimised books afterwards would also be selection.
- Strikes and fills at the same close (v6 convention). Next-day open: v6 103k, NSGA return 58k, DE return 22k, Sharpe books 30-45k.
- Gap = intrinsic value after a common move, credit ignored, on 8 moves in -10%..+7% (not every strike kink). Margin 13% assumed.
- Fixed rules' size is halved in 2024 when SENSEX first appears. F&O, naked shorts and leverage remain banned by GOAL.md sec 3.
Run: `build.py`, `opt.py`, `run.py`, `final.py` (PYTHONPATH=.); `daily.csv` = the whole-lot plan, 2021-26.
