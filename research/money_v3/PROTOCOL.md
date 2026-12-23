# money_v3 protocol: optimise everything, believe only unseen data
Target: Rs 30 lakh/yr after tax on Rs 21 lakh. Baseline to beat: v6 strangle medium plan (Rs 2.0L/yr pre-tax, -27% on a -10% gap).
Read `research/money_v2/PROTOCOL.md` (costs, lots, tax, no lookahead still apply) and `research/money_v2/RESULT.md`.

## Optimiser rules
1. **Nested walk-forward.** The optimiser (Optuna TPE / CMA-ES / differential evolution, seeded) sees only the training window. Its pick is
   then traded, untouched, on the NEXT window. Stitch those next windows together: only the stitched record is a result. In-sample
   optimised numbers are never reported as performance.
2. **Always run three books side by side on the same stitched windows**: optimised parameters; fixed default parameters; parameters drawn at
   random from the same space. If optimised does not beat both, optimisation adds nothing: say so and keep the default.
3. **Objective** = training Sharpe (or mean/downside) after costs, minus a penalty for instability: score a parameter set by the MEDIAN
   score of its neighbours, not its own peak. Minimum trade count. Report how many evaluations were made.
4. **Multiple testing**: over many instruments, report how many beat their own null at FDR q < 0.05 against how many chance would give.
   The honest portfolio is "trade every instrument the TRAINING window selected", never "the ones that did well afterwards".
5. Data already seen in v1/v2 (NIFTY/SENSEX/BANKNIFTY options, all daily NSE stocks and crypto to Dec 2026) is contaminated for ideas that
   came from looking at it. Say which data was unseen for your hypothesis.
6. **Pass** (each edge): stitched t > 3, profit at x2 costs, -10%/+7% gap loss <= 15% of Rs 21L at the proposed size, margin <= 60%, no year
   carrying more than half the profit. A near miss is "shelf", not a pass.
7. Never place orders, never use credentials, never work around a site that refuses access.
Outputs in your folder: `run.py`, `REPORT.md` (<= 50 lines, verdict first, includes failures), `daily.csv` (date, pnl_rs, stitched) for a pass or
near miss. Raw data and caches go under `data/` (gitignored). No commits, no edits elsewhere. At most 1 heavy process unless told otherwise (4 cores,
shared). Each script about a minute where possible. Final message <= 250 words.
