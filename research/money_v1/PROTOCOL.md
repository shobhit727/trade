# money_v1 — research protocol (binding for every agent)

Goal: find the strategy with the highest **net, after-tax, out-of-sample** return for an
Indian-resident account (Rs 21,00,000), in crypto and/or Indian markets. No capital is
deployed by any agent. This is research + paper only.

## Data
- Crypto: `data/crypto/` (gitignored), built from `https://data.binance.vision` public dumps
  (USDT-M perps + spot, daily klines, funding rates). Layout is documented in
  `data/crypto/README.md` by the data agent.
- Survivorship: include **delisted** symbols where the dump has them. Report how many.

## Split (fixed, do not change)
- TRAIN / selection: 2020-01-01 → 2023-12-31
- TEST (touch once, after parameters are frozen): 2024-01-01 → latest available
- Parameters chosen on TRAIN only. Report how many configs you tried on TRAIN.
- TEST is run **once** per frozen config. Report every config you ran on TEST.

## No lookahead
- Signal at bar t uses data up to and including the close of t; position earns from t+1.
- Universe membership at t uses only symbols listed (with >= 30 days history) by t.
- Funding paid/received at the actual settlement timestamps.

## Costs (minimum; never lower them)
- Perp taker 5 bp per side, spot taker 10 bp per side, plus 5 bp slippage per side on
  anything outside the top-20 by volume.
- Funding: real historical rates.
- Indian tax overlay (report both pre- and post-tax): crypto gains taxed 30% (+4% cess
  = 31.2%) on each calendar year's positive P&L, **losses do not offset** — apply per
  year at the strategy level as a proxy (understates spot tax; see RESULT.md). 1% TDS on sells is a cash-flow
  drag only; note it, don't model it.

## Required evidence for any claim
1. TRAIN and TEST CAGR, Sharpe (daily, sqrt(365) for crypto), MaxDD, trades/yr, exposure.
2. Null test: same strategy on a signal-scrambled universe (per-date permutation of the
   score across symbols), >= 200 permutations, report p-value on TEST.
3. Benchmark: BTC buy-and-hold over identical windows.
4. Capacity note at Rs 21L (~USD 25k): does the book trade names with < USD 5M/day volume?
5. One command that reproduces it, run from repo root with `python3`.

## Output
- Code + `REPORT.md` under `research/money_v1/<track>/`. Keep it short: verdict first.
- Failures go in `research/money_v1/IMPOSSIBLE.md` (append, one paragraph each).
- Never edit `src/`, `GOAL.md`, or anything outside your track folder (data agent: `data/crypto/` + its folder).

## Owner rules (2026-12-11)
- Sole goal: make the most money, fastest, India and/or crypto. Decisions delegated.
- When torn between two choices, run BOTH; adopt the better one, but record the loser in
  `research/money_v1/SHELF.md` with the regime/market where it might work. Never delete it.
- Prior repo results are a baseline to beat, not truth: many are stale or buggy
  (see `ledger/LEDGER.md`).
- Engine: use `research/money_v1/harness.py` only (`backtest`, `null_test`, `after_tax_equity`).
  Never write your own P&L loop. Run its tests first: `python3 -m pytest research/money_v1/test_harness.py -q`.
- Token/speed discipline: write scripts, batch commands, no repeated manual steps.
