# H1 audit of the harness: weak test confirmed; corrected rerun still finds no edge after costs
Finished by the orchestrator from saved results. **Not done:** charge-by-charge check against published rates, optimiser comparison.

## 1. The original per-instrument test was underpowered (planted edges, 60 stocks, real costs)
| drift bps/day | per-instrument t | knows-the-rule t |
|---|---|---|
| 0 | 0.98 | 2.1 |
| 2 | 1.18 | 5.0 |
| 5 | 2.51 | 9.5 |
| 10 | 6.94 | 16.6 |
It picks the planted rule 35-44% of the time. No false discoveries at zero drift.

## 2. Pooled selection did NOT restore power for these rules
One parameter set per strategy, scored against a same-exposure benchmark: at 5 bps/day still missed (t 0.2 to 0.7), at 10 bps/day found (t 4.7 to 9.4). A regression on pooled
features does detect a 5 bps-sized edge (h2: IC 0.025, t 12.9). So daily-turnover rules lose small edges to costs, not only to selection.

## 3. All 87 strategies rerun pooled, out of sample (excess over same-exposure benchmark)
| market | cost | strategies passing FDR 5% | top-5 book, excess %/yr (t) |
|---|---|---|---|
| NSE | none | 5 | +6.6 (3.6) |
| NSE | half | 0 | -1.8 (-1.4) |
| NSE | full | 0 | -2.5 (-2.7) |
| crypto | none | 9 | +6.9 (1.3) |
| crypto | half / full | 0 / 0 | +4.8 (0.9) / -0.3 (-0.1) |

**A real but small signal exists before costs; trading it costs more than it earns.** Halving costs is not enough on NSE.

## 4. Other handicaps checked
- Idle cash at 6% adds about Rs 0.7L/yr to NSE books: they still trail holding. Treating dead stocks as 0%, 50% or 100% loss barely matters.
- Erased real falls in split detection: upper bound +0.6%/yr bias in our favour.
- Momentum-30 replica, net of costs and tax: 12.9%/yr over 2007-26 vs 12.1% for NIFTY 500, with a -76% drawdown. 23.2% since Sep 2020, but the real index made 15.3%
  and other rebalance months give 9-21% (2022-26), so most of that excess is luck.
