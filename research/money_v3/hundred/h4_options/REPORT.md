# h4 options, 20 ideas (~12,700 variants): VERDICT - nothing beats the plain strangle by a margin the data can support. Honest ceiling stays about Rs 1L/yr.
Chosen on entries to 2023-12, then 2024-26. Size = 15% gap loss (-10%..+7%, every night held) or 60% margin, on Rs 21L. Fractional lots unless said. F&O is banned for live use (GOAL.md sec 3): paper only.
Baseline (1.5x-straddle strangle, NIFTY+BANKNIFTY+SENSEX, E-3/E-2): Rs 78k/yr to 2023, Rs 90k 2024-26 (62k after 31.2%, 90k no other income); profit per rupee of gap loss 0.25 / 0.28.

| idea | 2024-26 Rs/yr pre | after 31.2% / no other inc. | x2 cost | per gap rupee (strangle) | t | result |
|---|---|---|---|---|---|---|
| h20 stock book + NIFTY put | 99k | 68k / 99k | 64k | 0.32 (0.28) | 1.5 | shelf, SEEN |
| h19 capped stock book | 90k | 62k / 90k | 65k | 0.29 (0.28) | 1.9 | shelf, SEEN |
| h07 weekly strangle + monthly wings (BANKNIFTY) | 90k | 62k / 90k | 85k | 0.28 (0.15 BN) | 1.1 | shelf |
| h12 risk reversal + synthetic future (BN, E-1) | 68k | 47k / 68k | 50k | 0.22 (0.07 BN) | 0.7 | shelf, 2023- DD -23% |
| h11 term-structure filter (BN) | 46k | 31k / 46k | 42k | 0.14 (0.15 BN) | 1.4 | no gain |
Fail or no gain (2024-26 Rs/yr): h01 calendar -8k; h02 diagonal -6k; h03 monthly wing 3k; h04 ratios -73k; h05 broken-wing fly -161k; h06 condors 18k; h08 same-day -54k; h09 expiry-day 32k (negative with 5% worse fills); h10 index relative value 17k; h13 event weeks 12k; h14 long straddles -107k; h15 covered calls +23k over liquid (DD -25%; no gold option data); h16 cash-secured puts -47k.
Arbitrage: h17 parity/box is NOT real: 4,080 apparent cases/yr at the close, median -62 bps at next open. h18 cash-and-carry earns about the liquid-fund rate (excess ~0; x2 negative); dividend mispricing untested per stock (no dividend data).
Stale-price check: index option settle = close in bhavcopy, so that check says nothing; legs traded same day, modelled marks <2% (index picks). Next-day-open entry is close to close-entry for h07/h11/h12/h16, worse for h10/h13/h14; not reviewed for h01-h06. h19: 1% of daily marks missing. No bid/ask history.

## h19 / h20 audit (b5.py, b6.py)
Pick: sell 1x-straddle strangle E-10, close E-1, 7 most liquid F&O names. h20 adds a 6% OTM monthly NIFTY put, 0.5x notional (train Rs 239k, DD monthly-booked -6.4%).
- **Correction:** the first run measured gap only at entry (6.9%) and reported Rs 160k. Measured every night it is 12.2%: that size (45.7L) loses 26.4% in a gap. At 15%: notional 25.9L, margin 27%. This re-sizing was done after 2024-26 was open.
- h19 2016-26: Rs 163k/yr (112k / 163k after tax). Years Rs k 2016..2026: 189, 88, 95, 164, 433, 379, 102, 85, 107, 117, 30.
- DAILY-marked max drawdown -5.9% of 21L, worst day -5.6% (both 2020-03-23). Plain o3 rule (E-5, 1.5x, 7 names) at its own 15% size 20.1L: -11.5%, i.e. about 27% at 48L; Rs 44k/yr, 2017-19 negative.
- Entry fills 5% / 10% worse: all years 139k / 115k; 2024-26 69k / 47k; drawdown -6.2% / -6.8%. x2 cost: 2024-26 65k.
- **Whole lots: does not fit.** Slot is Rs 3.7L a name; one lot is Rs 4.3-11L. Seven one-lot names = 47-55L notional, margin 49-57%, gap 27-32%. Only about 4 one-lot names fit (5 names fractional: 70k; 3 names: 5k in 2024-26).
- **Neighbours (train/test Rs k):** entry k=8 126/11, 9 83/66, **10 194/90**, 11 50/8, 12 47/1. Names 3 133/5, 5 193/70, **7 194/90**, 10 163/43, 30 150/54. Exit x=2 147/63, x=4 119/57. Distance 1.5x 153/86, 2x 90/76.
- Rank among 3,016: 1st on train, 179th on test. Grid test median 18k, 64% positive; top-30-by-train test median 59k. E-10 is a lone spike: expect about 60k, not 90k.

## Limits
Calendar/diagonal margin (5% of notional per hedged side) is assumed; stock margin 22% assumed. Stock history drops trades spanning corporate actions. h19/h20 names and structure were studied by o2/o3 before. Lots before July 2024 estimated.
Run: `run_all.sh`, `run_rest.sh`, then `b5.py`, `b6.py` (PYTHONPATH=.). results.csv, daily_h*.csv (h19 is the daily-marked series).
