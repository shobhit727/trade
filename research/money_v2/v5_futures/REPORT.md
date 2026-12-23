# v5 futures: VERDICT = NOTHING PASSES. No family reaches 12%/yr after tax on Rs 21L. daily.csv not written.
36 configs, 6 families, one frozen per family on TRAIN 2010-18 (highest weekly t), TEST 2019-26 run once. Bonferroni p bar = 0.05/6 = 0.008.
(PROTOCOL.md splits at 2022; the task's 2019 split was used.) Signal at close t, trade at close t+1 (E is calendar-only). Today's costs on all history.

| Frozen (TEST) | pre-tax Rs/yr | after 31.2% flat | after tax, no other income | MaxDD | t (weekly) | null p | x2 cost Rs/yr | worst day / month |
|---|---|---|---|---|---|---|---|---|
| A arb, net basis >6.5% | 64k | 44k (2.1%) | 64k (3.0%) | -5% | 2.4 | .005 | 13k | -4% / -4% |
| B carry, monthly, 3L/3S, 2x | -11k | -12k | -11k | **-107%** | -0.0 | .27 | -122k | -14% / -27% |
| C NIFTY 200d long/flat, 1.5x | 48k | 16k | 48k | -34% | 0.4 | .71 | 27k | -10% / -11% |
| D cash overnight, 60d winners, 1x | -112k | -131k | -112k | -68% | -0.9 | .005 (loses) | -1,815k | -9% / -15% |
| E NIFTY last 2 + first 3 days, 1.5x | 165k | 97k (4.6%) | 165k (7.9%) | -34% | 1.6 | .035 | 135k | -10% / -9% |
| F gap >4% + 3x volume, 10d, L cash/S fut | -430k | -430k | -430k | -173% | -2.7 | 1.00 | -561k | -9% / -22% |
Benchmarks TEST: NIFTYBEES 12.7% CAGR, MaxDD -36%; liquid 6.5% = Rs 136.5k pre-tax, 94k after 31.2%. A is BELOW both. (Arbitrage funds are usually near liquid-fund yield; not measured here.)

## By family
- A: 102 TEST trades, 56 days, mean net 0.55% of notional (round trip 0.45%); 3.6%/yr while invested. Yearly 5k-136k, never negative. Excludes dividends on the stock leg (a bonus, so understated by maybe Rs 10-20k/yr, not measured). x2 costs leaves 13k. Raising the threshold to 10%/15% only lowered TRAIN profit.
- A calendar spreads: rich (>12%, >20%) and reverse (<0%, <-10%) all lose on TRAIN (t -4 to -10): four legs of cost, plus dividend-driven negative spreads.
- B: TRAIN 6.9L/yr (t 3.1) collapsed on TEST: -8.7L (2019), -10.3L (2020), +14.4L (2024). The signal is polluted by dividends (no dividend data to remove it). Momentum weak; 1-week reversal and OI signals lose badly on TRAIN.
- C: every trend variant TRAIN t < 0.5; TEST is worse than random timing (null median 89k).
- D: gross edge is large (futures TEST 6-7.6L/yr on 1x, 3 names) but costs are 8.0L/yr (0.163% per night); cash BTST costs 0.325% per night (about 17L/yr). Costs kill it.
- E: passes costs, fails the 12% bar and multiple testing (p .035 > .008). Decayed: 2024 -280k, 2025 -132k, 2026 -12k on Rs 21L. Expiry week long loses on TRAIN.
- F: gap moves REVERSED in TEST: gap-up longs averaged -0.6% over 10 days (688 trades), gap-down shorts +0.7% against us (231). Flipping the rule after seeing TEST would be fitting; not done.

## Tail / stress (index gap -10% / +7% overnight)
- A: hedged, about flat on P&L; +7% gap calls about Rs 1.2L MTM on the short futures while 21L is fully deployed, so keep a buffer (lowers return).
- C, E (31.5L long): -3.15L (-15%) / +2.2L. D (21L long overnight): -2.1L / +1.5L.
- B (21L long, 21L short): index part nets out; a 10% move against one side alone = -2.1L. F (15L long, 14L short): -1.5L on -10%, -1.0L on +7%.

## Lot reality (lots at 2026-12-21)
Median stock-future lot Rs 6.4L (p10 4.4L, p90 9.8L). Rs 21L allows: A = 2 pairs (cash + 20% margin = about 7.7L each); B = 3 long + 3 short (margin about 37%);
D = 3 lots; E = about 2 NIFTY lots. History uses fixed rupee notionals (fractional lots), results are not compounded. 6% collateral income is not counted.

## Limits of the evidence
- Closing prices are last-half-hour averages; fills at them are assumed, with slippage (stock futures 3 bps, D 5 bps). A/calendar exit assumes unwind at the expiry settlement, not physical delivery.
- Arb trades with a detected corporate action inside the holding window are dropped (mild lookahead; usually announced in advance). The inferred corporate actions can miss small demergers.
- Survivor-free cash panel; no dividends. Tax treats all profit as business income (the stock leg of A is really capital gains).

## GOAL.md conflicts (research only)
Sec 3 bans F&O and leverage for live use; A-E need futures, B/F short, D holds one night (below the 5-day minimum holding), and 2-3 name books exceed the sec 3.3 position limits.
