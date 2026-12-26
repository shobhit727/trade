# Brief for crypto tracks C1-C4
Read PROTOCOL.md, `harness.py` and `crypto_data.py` docstrings. Always load via `crypto_data.load()`;
always run weights through `d.tradeable()`; pass `d.cost` as cost_bps; pass `d.funding` for perps.
- TRAIN 2020-06-01..2023-12-31: choose everything here. <= 40 configs, declared in code, and count them.
- TEST 2024-01-01..2026-11-30: run the ONE frozen config once. No tuning after seeing it.
  Freeze by TRAIN Sharpe, but prefer the centre of a stable plateau over an isolated peak.
- Compute indicators on full history, slice only when measuring. A NaN weight is forward-filled by the
  harness: set explicit 0. Constant weights are rebalanced daily, so hold non-daily books by letting
  weights drift (w*(1+r), renormalised) between rebalances, or cost is overstated.
- Universe: `d.universe(n)` only (point in time). Cap any single name at 10% of gross unless trading <10 names.
- Gross leverage <= 1.0 in this phase (long + |short| <= 1), except where the track says otherwise.
- Market context: an equal-weight top-50 long book lost ~40%/yr in TEST. A net-short book therefore
  profits from beta. Report average net exposure and beta to BTC and to EW top-50.
- Null: 200 score scrambles on TEST with identical construction (`null_test`), Sharpe p-value.
  (Time-series tracks: also randomise by circularly shifting each signal by a random 60-600 days.)
- Report for TRAIN and TEST: CAGR, after-tax CAGR (0.312), Sharpe, MaxDD, worst month, turnover,
  funding/yr, cost/yr, results at 2x costs, P&L share of the top 3 names, per-year returns.
- Save the frozen config's full-history daily net returns to `<track>/daily.csv` (date,ret).
- Outputs in `research/money_v1/<track>/`: one `run.py`, `REPORT.md` (<=50 lines, verdict first),
  `daily.csv`. Do not touch other folders or shared files, and do not commit: other tracks run in
  parallel. Put losers and the regime they might suit in your REPORT under "Shelf".
- Budget 45 min. Final message <= 200 words: verdict, TEST numbers, null p, biggest doubt.
