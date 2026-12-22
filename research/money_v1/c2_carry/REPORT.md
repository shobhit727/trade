# C2 funding carry — VERDICT: NO-GO for both variants. A (delta-neutral) is safe but earns ~1%/yr in TEST; B (cross-sectional) lost 20%/yr, MaxDD -80%.
Reproduce: `python3 research/money_v1/c2_carry/run.py` (stages `train` -> `frozen.json`, then `test`). Data end 2026-11-30.
TRAIN configs tried: 40 (A 24 grid + 4 threshold variants, B 12). TEST run once per frozen config (A, B) + 2x-cost and 200-scramble null of those same configs.
Frozen by plateau (neighbour-averaged TRAIN Sharpe): A = window 3d, universe 30, k=10, enter 20%/exit 5% annualised funding; B = window 30d, universe 100, k=10/side, weekly rebalance.
A: spot+perp equal notional (0.5/0.5 of equity, gross 1.0 cap, no leverage), weekly leg re-equalisation + entry/exit on threshold, cash if nothing qualifies, cost spot 15bp, perp d.cost, zero funding on spot.
Mismatch screen: |spot ret - perp ret|>20% flags the coin for 30d (PIT); 27 coin-days flagged, 718 coin-days excluded. Spot pair required (10 clean days).

| | A TRAIN | A TEST | B TRAIN | B TEST | BTC hold TRAIN/TEST |
|---|---|---|---|---|---|
| CAGR | 8.4% | 1.1% | 41.5% | -20.0% | 51.9% / 12.5% |
| after-tax CAGR (strategy-level 31.2%) | 5.9% | 0.6% | 27.6% | -23.7% | |
| after-tax A, legs taxed separately | -4.7% | -0.7% | | | |
| Sharpe | 7.65 | 1.30 | 1.51 | -0.12 | |
| MaxDD | -0.4% | -1.3% | -23.9% | -79.9% | |
| worst month | -0.1% | -0.8% | -10.4% | -40.1% | |
| turnover/yr | 10.7 | 4.4 | 34.1 | 37.5 | |
| funding/yr (cost/yr) | 9.4% (1.4%) | 2.2% (0.6%) | 20.6% (3.7%) | 59.7% (4.1%) | |
| CAGR at 2x costs | 6.9% | 0.5% | 36.3% | -23.3% | |
| avg gross / avg net exposure | 0.44 / -0.22* | 0.17 / -0.08* | 1.0 / 0.00 | 1.0 / 0.00 | |
| beta BTC / EW50 | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / -0.01 | -0.21 / -0.10 | |
| top-3 names P&L share | 21% | 34% | 36% | n/a (total P&L<0) | |
*A "net" = perp-only column sum; the spot legs offset it, true net is ~0.
Per year A: 2020 8.3, 2021 21.8, 2022 0.1, 2023 1.2, 2024 4.5, 2025 -1.3, 2026 0.0 (%). B: 2020 36.6, 2021 71.7, 2022 -14.9, 2023 73.9, 2024 -8.7, 2025 +70.3, 2026 -66.5.

## Null (200 per-date score scrambles, TEST Sharpe)
A: real 1.30 vs null mean 2.09 / p95 2.55, p = 0.91 (random eligible coins did BETTER; no selection skill, higher funding was not rewarded).
B: real -0.12 vs null mean -0.43 / p95 0.75, p = 0.34 (not distinguishable from random).

## Tail risk
A worst day TEST: 2025-03-18, -1.07% of equity, coin BNX. Cause is a perp DELISTING artifact: BNX perp stopped printing on 03-17 (funding 3.6%/day just before) while spot fell 10.7% on 03-18, so the harness holds the spot leg unhedged (perp ret NaN->0). Real hedge would settle at the delisting price, so this overstates one day, but it is the real operational risk of carrying names about to be delisted. A worst TRAIN day: 2021-05-19 -0.26% (UNI, legs cancel to -0.04%). No basis blow-up >0.3% on any other day.
B worst day TEST: 2026-05-06, -22.6% of equity, one short squeeze in LAB (-19.1%). Worst day TRAIN: 2021-01-19 -6.1% (ENJ). Short-highest-funding means shorting parabolic names with 5% per-name weight.

## Findings / doubts
- A's yield is real but thin: TRAIN is mostly 2021 (21.8%); in TEST 74% of days nothing clears 20% funding, so capital sits in cash (gross 0.17). It is a regime trade, not a 3%/month engine, and at gross 1.0 only half the equity earns funding.
- Tax kills A: spot gains and perp losses are taxed separately with no offset, so in rising years the spot leg is taxed at 31.2% while the perp-leg loss is wasted. TRAIN after-tax with separate legs is -4.7%/yr despite +8.4% pre-tax.
- B's TRAIN Sharpe 1.5 is mostly funding collected on shorts (20%/yr) and did not survive; TEST shows funding +60%/yr collected yet price squeezes wiped it (2026 -66%). 2025 +70% shows the tail goes both ways. Top TRAIN choice (30d,100) was within 0.01 plateau Sharpe of (3d,30): the surface is flat, i.e. no real edge to tune.
- Capacity: both pick small caps (B shorts names like MYX/RIVER/LAB); many below USD 5M/day volume, Rs 21L is fine in size but slippage on squeezes is not modelled beyond 11bp.
- Limitation: leg re-equalisation costed by the harness; margin/liquidation on the perp short in A (it is 0.5 notional unlevered, so low risk) not modelled; spot dataset covers only 475 of 794 spot symbols.

## Shelf
- A (delta-neutral carry): suits euphoric/high-funding regimes (2021-style). Revisit only with a regime switch that is on when BTC/ETH funding > ~20% annualised, plus BTC/ETH-only to avoid delist risk; any version must beat the 31.2% leg-tax drag (perp-loss wastage) - consider only if perp P&L can be offset.
- B (cross-sectional funding long/short): had Sharpe ~1.5 in TRAIN and a +70% 2025; might suit range-bound regimes with a squeeze guard (per-name stop, cap shorts to liquid top-30 only). As built it has MaxDD -80%.
Files: run.py, frozen.json, results.json, test_out.txt, daily.csv (= A, full history), daily_A.csv, daily_B.csv.
