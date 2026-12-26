# 100 experiments: shared brief
Read `../PROTOCOL.md` first; its rules hold (today's costs, no lookahead, nested walk-forward, unseen data decides, no orders, no credentials, never work around a refusal).
Already failed, do not repeat unchanged: single-instrument tuning of indicator strategies, plain momentum/low-vol, month-turn futures, intraday index futures, hourly crypto families, optimiser-weighted mixes. New twists on them are welcome.
- **20 experiments per track, IDs fixed in advance.** Before computing anything write `ideas.csv` (id, hypothesis, why someone pays you, data, rule, unseen period). Use the track's list; replace an untestable idea with another and say so.
- Then ONE vectorised script per batch, variations included (hundreds per idea are fine: count them). Last 20-30% of history is the final test: open it once per idea, after choosing on the earlier part.
- `results.csv`: id, n_variants, t_train, t_test, net_bps, Rs_per_yr_on_21L_pre_tax, Rs_after_tax, x2cost_Rs, maxDD, gap_loss, corr_with_NIFTY, verdict (pass/shelf/fail/untestable), note. Save it after EVERY idea so an interruption loses nothing. For pass/shelf also `daily_<id>.csv` (date,pnl_rs).
- Suspicious result (Sharpe > 3 or > 100%/yr)? Assume a bug; try to break it before reporting it.
- Resources are shared by 5+ agents on 4 cores / 15 GB: 1 process, <= 2.5 GB RAM, scripts about a minute where possible. Token budget is tight: few tool calls, short outputs.
- `REPORT.md` <= 40 lines, verdict first. No commits, no edits outside your folder. Final message <= 200 words: best 3 ideas with t_test and after-tax Rs/yr, what failed, what was untestable.
Data: see `research/money_v2/PROTOCOL.md` and `research/money_v2/fetch.py`; `from research.money_v2.stocks import load` = survivor-free NSE daily panel 2006-2026; data/nse_full/{fo,so,idx,cm}_YYYY.parquet; data/intraday/*_1m.parquet; data/crypto_1h/ (935 symbols), data/crypto/.
