# One pooled book of same-day shorts: RULES FROZEN 2026-12-25, before any pooled 2022-26 result was seen
**Maths:** weak edges with low correlation add; risk grows more slowly than profit. Correlations 2010-21: results/gap 0.18, results/ban 0.09, gap/ban 0.09.
**Sources, all covered the same afternoon:** fall over 2% on results, not F&O (v11); faded gap-up (v12); first F&O-ban day (v9). `events.py` builds them on daily bars, `design.py` sizes them on 2010-21 only.
**2010-21 result (daily bars, entry 25 bps below the opening print, 5 bps a side):** pooled Rs 7.7L/yr pre-tax, Sharpe 2.0, against 1.3-1.6 alone.
Inverse-variance, Kelly and a NIFTY futures hedge add almost nothing over equal bets. NIFTYBEES opening prints are stray trades and are not used.

**Frozen:** each source offers its own top 5 a day.
- PRIMARY: 5 names, 20% of capital each, no hedge; order ban, results, gap. 1-minute fills 09:16-09:20 average, 5 bps a side.
- SECONDARY: 10 names, 20% each, total at most 2x capital (intraday margin); sources take turns.
**Pass:** t > 3 on 2022-26 and profit at 10 bps a side.
**Not fully unseen:** each source alone was already looked at on 2022-26, and the gap rule was picked on 2010-21, so the 2010-21 figure is flattering.

# Result (2026-12-26): PASSED the frozen test. Paper trade; not cleared for real money
**Warning added later the same day (`v15_auction`):** all of the 2026 profit came from trades that never worked before 2026; the part with a long record lost money in 2026. The effect may have ended.
94% of picks had 1-minute data. Rs L/yr pre-tax on Rs 21L (after tax in brackets):
| | 2022-26 | 2022-24 | 2025 | 2026 | max DD |
|---|---|---|---|---|---|
| **PRIMARY, 5 bps a side** | **5.8 (4.0), t 3.8** | 6.7, t 3.4 | 5.7, t 1.8 | 3.0, t 0.9 | -16% |
| PRIMARY, 10 bps | 3.4 (2.3), t 2.3 | 4.4 | 3.2 | 0.5 | -18% |
| PRIMARY, 15 bps | 1.0 (0.6), t 0.7 | 2.1 | 0.7 | -2.1 | -30% |
| SECONDARY (10 names, 2x), 5 / 10 bps | 5.5 / 2.5, t 3.0 / 1.3 | | | 2.9 / -0.5 | -18 / -24% |
| results alone / gap alone / ban alone, 5 bps | 3.0 / 1.1 / 1.7, t 3.1 / 1.0 / 2.8 | | | | |
Correlations 0.12-0.20. More names and leverage make it worse. The gap trade alone fails; results + ban without it: 4.6, t 4.0 (seen afterwards, so not adopted).

**Account, after tax, 30/30/40 + index strangle, crash loss still 14.6%:** 2.45L without shorts; 4.55L with the results short; **6.33L with the pool at 5 bps, 4.66L at 10, 2.87L at 15.**
2026 alone: 2.27L / 0.37L / -2.18L. Drawdown -17.5% to -23.7%, **beyond the -15% halt in `GOAL.md`**; run it smaller to stay inside.

**When you sell decides it (`timing.py`, run after the test, so a lead and not a result).** Gross bps by entry: auction 66, 09:15 minute 59, 09:16 46, 09:18-09:20 38, 09:20-09:30 32.
At 10 bps a side: 8.2L / 5.9L (t 4.3) / 2.4L / 1.6L / 1.5L pre-tax. Selling at the low of the first minute loses 6.2L, so real first-minute fills decide the outcome. "Minute average" is (high+low+close)/3, not a true traded average.

**Paper record:** `PYTHONPATH=. python3 research/money_v3/v14_kelly_book/paper.py`, every evening from 28 Dec 2026 after about 19:30 IST; it scores three entry times. It replaces the results-only tool in `v11_results_short`.
Replay 2 Nov to 18 Dec 2026: all 104 backtest picks reproduced. Known weaknesses: today's broker list applied to the past, each source seen before on 2022-26, picked from thousands of variants.
