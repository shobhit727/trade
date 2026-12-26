# c3_trend — daily TS trend, vol-targeted perps. VERDICT: NO EDGE OUT OF SAMPLE. Do not deploy.
Frozen on TRAIN: ensemble of Donchian 20/55/100 (per-coin signal avg), top-10 universe, long/flat gated by BTC>200d MA.
TEST (2024-01..2026-11, run once): CAGR 8.5%, after-tax 5.9%, Sharpe 0.45, MaxDD -27.3%. BTC buy&hold: 5.0% / -0.9% after tax / 0.34 / -54.6%.
BTC scaled to same vol (x0.53): 5.3% / 1.6% / 0.33 / -32.3%. The strategy beats both benchmarks only marginally; null says that is noise.

## Null (200 each, TEST Sharpe 0.448)
- Circular-shift each coin's signal by random 60-600d: p=0.39 (null mean 0.36, p95 0.81).
- Per-date cross-sectional score scramble: p=0.55 (null mean 0.44, p95 0.68).
- Caveat: BTC-200d gate is not shifted in the nulls, so it stays in both real and null books.

## Numbers (TRAIN 2020-06..2023-12 | TEST)
| | TRAIN | TEST |
|---|---|---|
| CAGR / after-tax (31.2%) | 42.2% / 29.5% | 8.5% / 5.9% |
| Sharpe / Sortino | 1.64 / 2.20 | 0.45 / 0.56 |
| MaxDD / worst month | -18.1% / -8.0% | -27.3% / -10.5% |
| turnover/yr (x notional) | 6.9 | 8.0 |
| cost/yr, funding/yr | 0.7%, -3.3% | 0.8%, -2.0% |
| CAGR at 2x costs | 41.3% | 7.7% (Sharpe 0.42) |
| avg gross / MAX gross | 0.16 / 2.00 | 0.22 / 2.10 |
| avg net exposure, beta BTC, beta EW50 | 0.16, 0.14, 0.11 | 0.22, 0.23, 0.16 |
| top-3 names share of |P&L| | 45% | 52% (top 3 = 119% of net P&L: rest lost) |
| per-year | 20: 60%, 21: 32%, 22: 0%, 23: 67% | 24: 10%, 25: 13%, 26 (11m): 2% |
Gross mostly well under 1: 20% vol on a ~75%-vol coin book needs ~0.3 gross when long, so the 2.0 cap only binds right after
vol collapses (max 2.10 = drift past cap between weekly rebalances). Weekly rebalance (every 7th day) with weight drift.

## Reference lead (BTC MA 5/50 + ETH MA 15/80, long/flat, 50/50, no vol target, daily, same costs)
TEST 19.2% CAGR / 13.1% after tax / Sharpe 0.68 / MaxDD -37.3% (TRAIN 57%, Sharpe 1.14). It was tuned on 2024-08..2026-08, so
the TEST number is contaminated (selected inside TEST) and must not be read as evidence; it is nonetheless higher than my frozen config.
Not refuted or confirmed here: it has avg gross 0.53 (more beta) and its edge is not vol-adjusted.

## Search (25 TRAIN configs, 0 on TEST besides the frozen one + reference)
Stage 1 (13, top10 LF): MA(10/50,20/100,50/200), Donchian(20,55,100), ret-sign(30,90,180), 4 ensembles. Train Sharpe 0.27-1.24;
single speeds were non-monotone (ret90 0.27 vs ret180 1.24 = isolated peak), ens_don 1.21 was the stable plateau (don 1.18/0.95/1.18).
Stage 2 (12, ens_don): universe {2,10,20,50} x {LF, LS, LFG}. LFG best in every universe (1.39/1.64/1.47/1.66); LS worst (0.77-1.05).
Froze top-10 LFG (Sharpe within 0.01 of top-50 max, liquid). Train->test Sharpe drop 1.64->0.45 is the classic selection/regime decay.
Capacity: top-10 perps all >> USD 5M/day; fine at Rs 21L.

## Doubts
TRAIN is dominated by 2020-21 bull trends; TEST is a chop/bear-ish regime (EW top-50 -40%/yr) where the BTC gate mostly sat flat.
## Shelf
- Long/short variants (LS): worse on TRAIN; might suit a persistent bear (2022-like) but beta-short in TEST regime not tested.
- ret-sign 180d and Donchian-100 alone (Sharpe 1.18-1.24 TRAIN): slow trend, might suit multi-year bull cycles.
- Non-gated LF top-50 (TRAIN 1.22): needs a trending broad market.
Repro: `python3 research/money_v1/c3_trend/run.py train; ... train2 ens_don; ... test` (test ~3 min).
