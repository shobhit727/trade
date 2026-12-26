# v1 intraday NIFTY index futures: FAIL (no edge covers the ~7.9 bps round trip)
**Do not deploy.** The one config frozen on TRAIN lost money on TEST. 31 NIFTY configs chosen on TRAIN (2022-01..2024-06);
TEST 2024-07..2026-12-21 run once, on the frozen config only. 9 BANKNIFTY configs run after the freeze, TRAIN only (total 40).

## TRAIN, NIFTY, 1x, Rs/yr net of today's costs (gross = bps per trade before costs; break-even = 7.9, at x2 costs 15.8)
| family | gross bps (range) | best config: net Rs/yr, t |
|---|---|---|
| Opening-range breakout 15/30/60 | 4.0 to 4.7 | orb60 -154,865, -1.56 |
| Intraday momentum (4) | 1.2 to 2.7 | to1430 -266,917, -4.33 |
| Gap fade / follow (4) | -2.5 to 2.5 | follow .5% -78,626, -0.89 |
| Fade large 30/60-min moves (4) | -5.3 to 4.4 | 30m 1.5x -39,313, -0.60 |
| Overnight long / short, intraday long / short | -5.5 to 5.5 | overnight long -119,932, -1.01 |
| Volatility-band trend (4) | 1.2 to 4.4 | 1.2x -83,913, -1.35 |
| Expiry day (4) | -9.4 to 9.4 | **short expiry day +16,446, +0.24** |
| VIX-filtered extras (4; prior VIX above its 60-day median) | 2.2 to 8.6 | overnight long +14,940, +0.17 |
Overnight long's 5.5 bps also ignores futures carry (about 1.8 bps/night at 4.5%/yr), so it is really about 3.7.
BANKNIFTY (9 configs): gross -3.2 to 5.0 bps, all net negative.

## Selection rule (fixed before TEST) and the frozen config
Blend each family's best-Sharpe config if it has t >= 1.5 and >= 100 trades; none did, so freeze the single best Sharpe:
**exp_short** (short 09:20, cover 15:15 on expiry day; Thursday to Aug 2025, Tuesday after). Expected to fail.

## Frozen config on Rs 21L (Rs/yr; 4x = largest grid leverage with TRAIN MaxDD < 20%, margin 48%)
| | TRAIN 1x | TEST 1x | TEST 4x |
|---|---|---|---|
| Pre-tax | 16,446 | -44,647 | -171,250 |
| After tax, flat 31.2% | -1,963 | -44,647 | -171,250 |
| After tax, slab, no other income | 16,446 | -44,647 | -171,250 |
| Costs x2, pre-tax | -69,170 | -130,413 | -506,972 |
| MaxDD | 5.7% | 11.4% | 43.4% |
| Worst day / worst month | -37,123 / -43,684 | -45,675 / -59,520 | -182,557 / -237,513 |
TEST: 130 trades, gross 3.8 bps vs cost 7.9; t = -0.72; luck p = 0.33 (random entry days, 2000 draws).
TRAIN luck p = 0.04 is meaningless after 31 tries (t = 0.24 after costs).
**Stress:** flat overnight, so the -10% / +7% overnight gaps cost 0. A 7% intraday move against the open short (no stop)
would cost Rs 1.47L at 1x and Rs 5.88L (28% of capital) at 4x.
**Benchmarks:** liquid fund 6.5% = Rs 136,500/yr. NIFTY price return over TEST +6.5% total (about 2.6%/yr, no dividends).
Separate line, not edge: 6% on collateral on half the capital = Rs 63,000/yr.
**Pass criteria:** >12% after tax FAIL; luck p<0.05 FAIL; x2 costs FAIL.

## Limits
- Index levels, not futures prices; stops assumed filled at the stop level (optimistic). About 2.5 years per split.
- Sessions under 300 bars skipped; expiry dates inferred by weekday rule (holiday: previous session).
- Band strategy has no VWAP (index has no volume): 15/30-min checks, stop at the band.
- A gross edge of 1 to 5 bps cannot pay a round trip that is mostly STT (5 bps on the sell side).
## GOAL.md conflicts if ever traded
Sec 3 bans F&O, intraday, naked short and leverage; sec 4 / 11 ban intraday (written for lack of 1-minute history).

Files: run.py (`train`, then `test`), bn_info.py, train_table.csv, frozen.json, test_out.json, daily.csv.
