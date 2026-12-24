# H2 pooled machine learning on all NSE stocks: FAIL, 20 of 20
Final test 2023-07 to 2026-12, opened once per idea after choosing on earlier data. About 676,000 portfolio variants. Written by the orchestrator from `results.csv`.
- **Pipeline works:** planted IC 0.025 is recovered (ridge t 12.9, LightGBM t 9.0); shuffled targets give nothing (t -1.2, -0.9).
- **Long-only books made money, but so did everything.** Best: ensemble of 10 F&O stocks, Rs 3.55L/yr after tax, drawdown -16%. Pre-tax 4.46L against 3.30L for equal-weighting the same universe at the same exposure and 2.44L for NIFTY 500.
- **No idea beats the equal-weight universe reliably:** excess t between -0.86 and 1.28 (3 needed).
- Long-short through stock futures: Rs 3.7L/yr after tax but drawdown -51%, t 1.28.
- Market-hedged best-of-all: Rs 1.96L/yr after tax, t 1.99, drawdown -10%, excess t 0.53. Shelf.
