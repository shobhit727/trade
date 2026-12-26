# The opening auction as the trade itself: SHELF. It worked for 15 years and stopped in 2026
Idea: every edge we have sits in the opening price. An auction clears at one price, so a limit order there pays no spread.
- **Two-sided auction trade (`twosided.py`, `realistic.py`)**: sell F&O stocks opening above the morning's median gap, buy those below, out at the close. First version looked superb (t 6.8 on 2022-26) but chose stocks by the final price.
  With limits fixed beforehand and a hash choice: 37 bps gross; pre-tax L/yr 2016-21 / 2022-24 / 2025 / 2026 = 6.0 / 2.8 / 5.5 / **-2.5**. Gross by year fell from 142 bps (2011) to 31 (2022), 39 (2025), **7 (2026)**.
- **It exists only at the auction price (`minute.py`)**: about 10 bps are gone within the first minute and nothing is left at 09:16. That sample is tilted to event days.
- **Depth (`depth.py`) is not settled.** Exchange quantity minus the sum of minutes is Rs 7L at the median for our small stocks, but it is unclear whether the first minute already contains the auction. Orders of Rs 4L could be large in it.
- **Filter for the pooled shorts (`filter.py`)**: take them only if the stock opens at or above yesterday's close. Found on 2022-26, confirmed on 2010-21 (Sharpe 2.0 to 3.0, drawdown -21% to -10%; daily opening prints flatter this).
  1-minute, 10 bps: 3.9L against 3.4L, 2025 5.4L, but **2026 -2.4L**. Not adopted; the paper tool now records the opening gap.

**What this says about `v14_kelly_book`:** its 2026 profit (3.0L pre-tax at 5 bps) came entirely from trades that opened BELOW yesterday's close, a group that lost or made nothing in 2010-25. The part with a 15-year record lost 0.7L in 2026.
So the 2026 profit there looks like luck, and the effect may have ended. The cause is unknown.
