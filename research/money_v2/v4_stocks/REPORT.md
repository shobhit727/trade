# v4 stocks: long-only NSE delivery momentum, Rs 21L
**Verdict: FAIL.** Frozen primary makes 7.6%/yr after tax on TEST (bar 12%), below its own EW universe (13.4%). No deployable edge shown.
Primary: z(NSE 6+12m vol-adj momentum) + z(-1y vol), traded value > Rs 5cr, 25 names, monthly, keep while rank < 50,
cash (5%) when EW top-500 proxy < 200dma (checked monthly). Runner-up: same, no gate. 40 configs (trainvalid.csv).

| after tax | TRAIN 07-16 | VALID 17-21 | TEST 22-26 |
|---|---|---|---|
| primary CAGR / Sharpe / MaxDD | 15.2 / 0.92 / -41 | 20.3 / 1.50 / -19 | **7.6 / 0.58 / -30** |
| runner-up | 16.7 / 0.81 / -66 | 25.5 / 1.37 / -30 | 13.4 / 0.82 / -24 |
| EW universe (no cost, no tax) | 6.0 / 0.35 / -73 | 14.6 / 0.77 / -57 | 13.4 / 0.77 / -26 |

TEST detail (primary / runner-up): pre-tax net 9.1 / 15.4; cost x2 6.0 / 11.9; worst month -10.4 / -14.2; alpha vs EW 2.2% (t 0.47) / 4.7% (t 1.16);
TRAIN, VALID alpha t 3.5-4.0 (selected on these); 200-random null p(CAGR) 0.015 / 0.065 (null mean 2.0 / 8.5%);
top-10 trades = 117% / 83% of net gain; win rate 40 / 44%; final Rs 30.2L / 39.3L from 21L.

| year % pre-tax | primary | runner | EW | NIFTY500 | Mom30 | Mid150Mom50 |
|---|---|---|---|---|---|---|
| 2022 | -20.1 | -7.2 | 1.3 | 3.0 | -6.4 | - |
| 2023 | 40.7 | 45.0 | 48.8 | 25.8 | 40.7 | 51.5 |
| 2024 | 29.7 | 30.4 | 25.4 | 15.2 | 20.0 | 31.6 |
| 2025 | 0.8 | 3.1 | -4.0 | 6.7 | -5.1 | -3.9 |
| 2026 | 5.0 | 12.7 | 3.0 | 0.2 | -2.7 | 3.8 |

Index funds (price index, 0.4% fee, LTCG at exit), TEST: NIFTY500 8.2, Mom30 6.5, Midcap150 Mom50 14.4 (from Aug 2022 only).
A retail momentum fund did about as well or better than the primary (midcap one clearly better). Index data: NIFTY500 from 2012, momentum from mid-2016.
**Forward expectation:** TEST already shows the shrinkage (excess over EW went from +6..+9 pts to -6 / 0). Plan on 8-12% after tax,
no reliable premium over a momentum index fund; drawdowns of 30% (gated) to 60%+ (ungated, 2008) are realistic.
**Data check:** 15 largest winners (all years and TEST): max single day +19%, events are splits/bonuses; no unadjusted-split artefact.
Unsnapped inferred adjustments touch 5 trades (3.5% of all gain). Real >22% crash gaps are neutralised by stocks.py (upward bias risk).
**Stress:** a -10% overnight gap costs about Rs 2-3L on Rs 21L of stock (not simulated separately); +7% is a gain.
**Capacity:** 2% of daily value per name: about Rs 3cr (10th-percentile name) to Rs 17cr (median).
**GOAL.md:** drawdowns above exceed its risk limits; no leverage, F&O or intraday. Dividends excluded (~+1%/yr), surcharge ignored.
Files: lib.py, select_cfg.py, test.py, daily.csv (primary, pre-tax net, 2007-2026), trainvalid.csv.
