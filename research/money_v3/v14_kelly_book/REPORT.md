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
