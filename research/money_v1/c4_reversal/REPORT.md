# C4 — short-horizon cross-sectional reversal (+ anti-lottery) on USDT perps
**VERDICT: FAIL, both. Reversal has the wrong sign in crypto perps: negative GROSS (zero-cost) return in all 15 lb x H cells in TRAIN, and in TEST. Break-even cost is negative. Anti-lottery is noise (null p=0.12).**
Repro: `python3 research/money_v1/c4_reversal/run.py` (~3 min). Data to 2026-11-30. Nothing deployed.
## Design
Score = -(trailing lb-day return); long top 20% (losers), short bottom 20% (winners), equal weight, +0.5/-0.5, 10% name cap, gross 1.0.
Hold H days = mean of last H daily target books (overlapping tranches, drift-aware turnover from harness). Funding, `d.cost`, `d.tradeable`, PIT universe used.
Residual = return minus 90d-rolling BTC beta x BTC (trailing only). Low-volume = keep names with lb-day mean volume/30d median below cross-sectional median.
TRAIN 2020-06-01..2023-12-31, TEST 2024-01-01..2026-11-30. **TRAIN configs: 26 (<=40)**: 15 grid (lb {1,2,3,5,7} x H {1,3,5}, U50, raw, all-volume);
5 variants at plateau-smoothed pick (U30, U100, resid, low-vol, resid+low-vol); 6 lottery. See `train_configs.csv`. **TEST runs: 2** (one frozen config per candidate).
## TRAIN: reversal loses gross everywhere
Gross -7% to -50%/yr, Sharpe -1.2 to -2.4 in every config. Longer lookback loses MORE gross (lb1 -7%, lb3 -24%, lb7 -36..-50%): 3-7d winners keep winning
(continuation). Longer holds only cut cost. Residual, low-volume, universe size did not fix the sign. No plateau exists; frozen = least bad: **lb7, H5, U100, raw, all-volume**.
## Frozen reversal
| | TRAIN | TEST |
|---|---|---|
| CAGR / after-tax | -26.9% / -26.9% | -31.7% / -31.7% |
| Sharpe / MaxDD / worst month | -1.23 / -68.5% / -16.7% | -1.35 / -76.9% / -14.1% |
| Gross arith. ann. (0 cost, incl. funding) | -17.1% | -23.6% |
| Break-even cost per side | -16 bp | -23 bp |
| Cost / funding per yr | -11.5% / -2.9% | -11.2% / -1.3% |
| Turnover per yr; 2x-cost CAGR | 105x; -34.8% | 103x; -38.9% |
| Net exp. / beta BTC / EW50 | 0.004/0.04/0.04 | 0.000/0.06/0.07 |
| Per year | 20 -46%, 21 -31%, 22 -6%, 23 -6% | 24 -24%, 25 -45%, 26(11m) -21% |
Null (200 scrambles, TEST Sharpe): real -1.35 vs null mean -1.57, p95 -0.63, **p=0.39**. BTC buy-and-hold TEST CAGR +12.5%.
No name concentration (top-3 |P&L| each ~0.1 of summed contributions, mixed sign). Capacity fine: median volume of held names >= $30M/day.
**Worst day TEST 2024-03-04, -5.6%**: short memecoins mid-pump (1000SHIB +59%, 1000BONK +39%, 1000RATS +42%). **TRAIN 2022-06-07, -8.9%**: short UNFI +450%, BEL +71%, RSR +37% (thin-name squeeze).  Loss is a steady bleed, not a tail event.
## Anti-lottery (second candidate, frozen on TRAIN, tested once)
Score = -(30d max daily return); long lowest, short highest. 6 configs {U50,U100} x H {5,10,21}; frozen **U50, H21** (only config with Sharpe>0, +0.07; slower monotonically better).
| | TRAIN | TEST |
|---|---|---|
| CAGR / after-tax | -2.1% / -5.2% | -7.1% / -7.9% |
| Sharpe / MaxDD / worst month | +0.07 / -39.6% / -22.7% | -0.03 / -49.2% / -26.8% |
| Gross arith. ann. / break-even bp per side | +5.1% / 17 | +2.4% / 8 |
| Cost / funding per yr | -3.3% / -3.1% | -3.4% / -17.8% |
| Turnover; 2x-cost CAGR | 31x; -5.3% | 31x; -10.2% |
| Beta BTC / EW50 | -0.08 / -0.11 | -0.17 / -0.24 |
| Per year | 20 +11%, 21 -33%, 22 +36%, 23 -7% | 24 +2%, 25 +7%, 26 -26% |
Null p=0.12 (not significant). Funding drag of -17.8%/yr in TEST is large (cause not investigated).
**Worst day TEST 2026-04-04, -16.9%**: short SIRENUSDT +269% in a day (also the largest P&L contributor to the loss, then MYX, FARTCOIN). **TRAIN 2021-01-28, -20.8%**: short DOGE +390% (retail squeeze).
Single-name short squeezes define this book. Not tradeable: break-even 8 bp is below the 11 bp cost.
## Caveats
- Attribution (top-3, worst-day movers) uses lagged target weights x returns, ignoring intra-hold drift.
- Tranche average rebuilt daily may slightly overstate turnover vs a true drift-held book.
- Only 20% quantiles tested. The lottery's frozen pick had ~no in-sample edge, so its TEST failure says little about better specs.
## Shelf
- **Continuation (sign-flipped reversal)**: TRAIN gross suggests mirror book (long 3-7d winners) earns +17..50%/yr gross, but at ~105x turnover costs ~11%/yr and it adds crash risk. Untested on TEST; flipping after seeing TRAIN is a new hypothesis needing its own TRAIN/TEST pass (lb>=7, H>=5). Regime: trending/meme cycles (2020-21, 2024-25).
- **Anti-lottery**: only slow holds worked at all; try capped shorts (2-3% each) and exclude names with a >+100% day. Regime: low-retail-mania.
