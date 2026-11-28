# 45 — Wave 1 negative results (branch archive)

**Date:** 2026-11-28 · **Source:** the 20 `wave1/agentN` branches that had commits not on `main`
(the other 20 were identical to `e86e6c0` and carried nothing). Each branch added exactly one file,
`research/sweep/factors_aNN.py`. None were merged: no factor showed positive evidence, and merging would
add ~132 dead factors to every future sweep (the harness auto-imports `factors_*.py`), inflating the
FDR burden for nothing.

**Caveat on validity.** All branches except agents 14, 16 and 17 were cut from `e86e6c0`, *before* the
`a46a996` harness fixes (scramble cache keyed on `id()`, idio_vol broadcast, raw-CSV panel without the
C10 TRENT repair). Their edge-vs-null numbers are unreliable; treat the verdicts below as "nothing
promising", not as clean falsifications.

## Per-branch verdicts

| agent | family / factors | recorded result | commit |
|---|---|---|---|
| 0 | price acceleration (accel_m21/m63, voladj, lvl_m63 control) | sign flips TRAIN→TEST; TEST 7/36 vs bench, TRAIN 0/36 | 7452e6d |
| 12 | trend consistency (upfrac, avg_run, efficiency ratio) | none recorded | 4727f82 |
| 13 | time since 52w low, recovery shape, cycle phase | none recorded | 498a78a |
| 14 | intraday-range skew (ohlc_wide) | none recorded | 198fc61 |
| 15 | return-autocorrelation regimes | none recorded | d168415 |
| 16 | Amihud illiquidity (rank-transformed) | none; surfaced the tie-break trap below | 805795e |
| 17 | open-to-close drift (ohlc_wide) | none recorded | bcb2ba1 |
| 18 | strength vs correlation-cluster peers (Ward, K=16) | none; clustering usable as a sector proxy | 63fcbc9 |
| 19 | downside capture | "defensive hypothesis falsified", no numbers | 050e219 |
| 20 | rank persistence | rank_streak_q_neg passed TEST screen but corr 0.745 with rev_63 | 3cb7af8 |
| 21 | rank momentum 1/3/6m | best TEST cell +3.59pp vs bench; TRAIN 0/36 everywhere | beef339 |
| 22 | crowding (breadth of highs × attribute) | measured scramble-cache drift ≤3.34pp, 7/72 cells flipped | 70c8437 |
| 23 | dispersion-regime reversal | none recorded | 9c38ae5 |
| 24 | breadth regime + persistence | TRAIN 0/36 | 5bd31de |
| 25 | MAX / lottery | TEST 4/180 vs bench, TRAIN 0/48 | 1bb3222 |
| 26 | bottom-quartile volume/OHLC | invalid (raw splitter, ffilled volume); both signs picked the same book | fa94934 |
| 29 | breadth differential (interaction / NaN mask) | none recorded | 9ea150f |
| 36 | iterated diff/trend | none; duplicates agent 0 | 3340b5a |
| 37 | rank acceleration | none; duplicates agent 21 | 3b0361c |
| 39 | rank churn as a gate | none; depends on `FACTORS["composite_prod"]` | 31054fe |

## Lessons worth keeping

1. **Open bug: fixed-epsilon tie-break swamps tiny-scale scores.** `research/sweep/harness.py` adds
   `_TIEBREAK = 1e-9 × hash` to the raw score. A factor whose raw values are ~1e-12 (e.g. raw Amihud) is
   then ordered entirely by the hash — it reads as a clean negative while measuring nothing (agent 26
   saw both signs select the identical book). Fix: rank/z-transform scores before adding the tie-break,
   or scale epsilon to the score's cross-sectional spread; add a regression test beside the `a46a996` ones.
2. **Annual clock gives too few TEST rebalances.** `clock=A` yields ~3 rebalances in TEST, so those cells
   are not independent evidence (agent 21).
3. **A shifted 9-month momentum window is mechanically a lagged-reversal proxy** — check correlation with
   existing reversal factors before counting it as new (agents 20, 21).

## Recovering the code

The SHAs above stay reachable on GitHub for a while after the branches are deleted. To keep any of them
permanently, tag it first: `git tag archive/wave1-agentNN <sha> && git push origin archive/wave1-agentNN`.
