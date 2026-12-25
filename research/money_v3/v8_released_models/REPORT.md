# Released trading models used as they are: FAIL for trading
Written by the orchestrator from `results.csv`. Only dates after each model's release or cutoff count ("clean"). No training or fine-tuning.
| model | weeks of clean NSE data | licence for own trading |
|---|---|---|
| Kronos-mini (4M parameters; -small only 11 dates, -base not run) | 69 | MIT, yes |
| EXAONE-Forecast-for-Finance 1.0 | 15 | **weights are non-commercial: research only** |
| Chronos-2 | 59 | not checked |

**Direction: almost no usable skill.** NSE rank IC, 1 / 5 / 20 days: Kronos 0.040 (t 3.6) / -0.001 / -0.055; EXAONE 0.038 (t 1.5) / 0.015 / 0.044; Chronos -0.017 / 0.009 / 0.016.
The one significant result, Kronos 1-day, did not hold at longer horizons or in the small model, and plain 12-month momentum scored higher on the same dates (0.049).

| trade, clean period, Rs L/yr pre-tax | Kronos-mini | EXAONE (15 weeks) | Chronos-2 |
|---|---|---|---|
| NSE weekly top 10, long | -0.5 (equal weight +1.4) | +5.1 (t 0.5) | -3.3 |
| NSE weekly long-short, futures | -5.2 | +12.6 (t 1.5) | -9.4 |
| NIFTY intraday direction | -2.9 | -4.7 | -5.0 |
| crypto 10x10, 24 h | +0.1 | +2.9 (t 0.8) | -6.2 |

EXAONE's plus figures are 15 weeks, far from significant, and its licence forbids trading use.

**Volatility: real skill, no money yet.** All three predict which stocks will move most, beyond trailing volatility (IC 0.10-0.28, t 5-23). Using that to skip NIFTY strangles did not help:
Kronos filter 1.57L vs 1.92L unfiltered; Chronos 0.97L vs 1.92L. Shelf: use the volatility forecast to choose which STOCK strangles to sell.
**Not tested:** Kronos-base, Kronos 1-day signal traded daily.
