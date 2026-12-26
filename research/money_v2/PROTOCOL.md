# money_v2 protocol
Goal: strategies that make money after today's costs and tax with Rs 21 lakh, and could be deployed. The owner allows
intraday, F&O and leverage in research (GOAL.md sec 3 bans them for live use: list each conflict in your report).
1. **Costs**: `costs.py`, today's rates on all history. Always also report slip/cost x2.
2. **Whole lots.** Use today's lot (NIFTY 65, BANKNIFTY 30). Size on Rs 21L; never let margin exceed 60% of capital.
   Margin per lot: short straddle/strangle 13% of notional, futures 12%, defined-risk spread = max loss + 2% notional.
   For old low index levels, scale by notional (lots = capital fraction / (index*65)), fractional allowed in history.
3. **Splits**: options/futures/stocks daily TRAIN to 2021-12-31, TEST 2022-01-01 on. Index 1-min TRAIN 2022-01..2024-06,
   TEST 2024-07 on. Choose on TRAIN; declare every config tried (<= 40); freeze ONE; run TEST once. Do not tune after.
4. **No lookahead.** A signal that uses a close trades at the NEXT available price. Daily bhavcopy `close` is a
   last-half-hour average, so "decide and trade at the same close" is not allowed unless the rule needs no price
   (e.g. a fixed calendar entry). Option prices only from contracts that actually traded that day.
5. **Tail risk first**: worst day, worst month, MaxDD on Rs 21L, and a stress row: index gap of -10% and +7% overnight
   (NIFTY 2020-03-23 was -13%). A strategy that dies there is a fail whatever its average.
6. **Luck test**: a null suited to the strategy (shuffled signal, random entry day with same holding time), >= 200 draws,
   plus a t-stat on trade/day P&L. Report how many configs were tried overall.
7. **Benchmark**: NIFTYBEES buy-and-hold, and 6.5% in liquid funds. Margin collateral may earn 6%/yr on half the capital:
   show it as a separate line, never inside the strategy's edge.
8. **Tax**: use `fo_tax` for both cases (flat 31.2%; no other income).
9. Pass = TEST after-tax return > 12%/yr on Rs 21L, luck p < 0.05, survives x2 costs with profit, survives the stress.
Outputs in your own folder: `run.py`, `REPORT.md` (<= 50 lines, verdict first), `daily.csv` (date, pnl in Rs on 21L).
No commits; do not touch other folders. Any check script should finish in about a minute: load only needed columns,
cache intermediates under data/, run independent parts in parallel (max 2 processes, others share this 4-core box).
Final message <= 200 words.
