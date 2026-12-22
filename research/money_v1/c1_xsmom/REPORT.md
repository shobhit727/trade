# C1 cross-sectional momentum (USDT perps) - REPORT
**VERDICT: NO-GO. Frozen config loses money in TEST (-26.8%/yr, Sharpe -0.48, MaxDD -66%). Costs eat the signal.**
Reproduce: `python3 research/money_v1/c1_xsmom/run.py train` then `... test` (repo root; TEST runs the frozen config once).
## Setup
Score = trailing L-day return, in the point-in-time top-U universe. Long top 20% / short bottom 20%, gross 1.0
(0.5/0.5), cap 10%/name when book >=10 names. Weekly = Monday close, weights drift between rebalances.
Funding real, cost `d.cost` (11 bp/side alt, 6 BTC/ETH). TRAIN 2020-06-01..2023-12-31; TEST 2024-01-01..2026-11-30.
**TRAIN configs tried: 40** (declared in `CONFIGS`; results in `train_results.csv`). TEST configs run: **1**.
## Frozen: L=7d, skip 0, U=50, daily rebalance, equal weight, long-short dollar-neutral
Freeze rule: max of Sharpe smoothed over adjacent lookbacks, among dollar-neutral long-short configs
(long-only excluded: MaxDD -90%..-95%, it is a beta book).
**Rule flaw (own up):** the smoothing uses 2 points at the lookback edge, which favoured L=7 (0.80) over a
more central pick (L14 U30 weekly, 0.73). TEST was already run, so I did not re-pick. The pick is an edge, not a plateau.
| | TRAIN | TEST |
|---|---|---|
| CAGR / after-tax | 21.7% / 12.6% | -26.8% / -26.8% |
| Sharpe / MaxDD | 0.77 / -51.3% | -0.48 / -66.0% |
| Worst month | -13.0% | -27.2% |
| Turnover/yr (notional) | 236 | 238 |
| Cost drag/yr; funding/yr | 25.7%; +3.9% | 25.9%; +2.0% |
| CAGR at 2x costs | -5.9% | -43.5% |
| Top-3 names share of |P&L| | 9.6% | 10.0% |
| Avg net exposure | 0.00 | 0.00 |
| Beta to BTC / EW top-50 | -0.05 / -0.05 | -0.12 / -0.08 |
| Per year | 2020 +95%, 2021 +43%, 2022 -31%, 2023 +5% | 2024 -25%, 2025 -35%, 2026 -16% |
Benchmarks (same windows): BTC buy&hold CAGR 51.9% TRAIN, 12.5% TEST; EW top-50 47.0% TRAIN, -42.5% TEST.
Gross of cost, TEST is roughly flat (CAGR + 26% cost drag ~ -1%): there is no tradeable edge.
## Null (200 per-date score scrambles, TEST, same construction)
Real Sharpe -0.48 vs null mean -2.34, p95 -1.34, p = 0.005. Read with care: scrambled books churn at full
turnover and pay the cost drag with zero signal, so the null is far below zero. This says only that the signal
beats random picks, not that it earns money. It is NOT evidence of alpha.
## Findings from the 40 TRAIN configs (Sharpe)
- Lookback is unstable: 60d is negative in every family (-0.2); 14d/30d good; 90d positive but shaky. No broad plateau.
- Universe: U30/U50 beat U100 at 14d/30d (e.g. L30: .79/.82/.28). Small caps add noise.
- Weekly vs daily: daily only helps at 7d/14d (.77/.84 vs .55/.72) while turnover is 3-4x; cost is the killer.
- Skip last day: hurts at 7d/14d (.21 vs .55/.72), neutral at 30d (.82). Short-term reversal is not the issue.
- Inverse-vol vs equal: no gain (L30 .81 vs .82; lower DD at 14d, -24% vs -29%).
- Beta-neutral vs dollar-neutral: worse at every lookback (L30 .52 vs .82).
- Long-only top vs long-short: higher Sharpe (L90 1.20, L30 1.0) but MaxDD -91..-95%: pure beta exposure.
## Biggest doubts
- 2020-21 bull supplied TRAIN's gain; 2022-23 already flat/negative. Momentum decayed after 2021.
- Plausible survivor: weekly L30 U50 (TRAIN Sharpe .82, 48 turns/yr, -29% DD). NOT run on TEST (would be tuning).
- Capacity: universe is top 50 by volume, fine at USD 25k.
## Shelf
- Long-only top-quantile momentum, weekly L30-90: strong in bull regimes (TRAIN CAGR 63-100%), -90% DD; would need a
  trend/regime filter or cash switch. Suits broad crypto bull markets only.
- Daily 7-14d long-short: works in high-dispersion bull regimes (2020-21); needs lower cost (maker execution) to survive.
