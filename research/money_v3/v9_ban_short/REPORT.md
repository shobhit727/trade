# Short a stock within the day on its first F&O-ban day: REAL FOR 14 YEARS, FADED SINCE 2025. Shelf + paper trade
From h3 E04. Rebuilt separately in `attack.py` from raw NSE ban lists and 1-minute prices. The list is published the evening before (header dates checked; 2 mismatches dropped, 645 files carry no header date).

| period | events | gross fall open to close, bps | t |
|---|---|---|---|
| 2011-15 | 280 | 114 | 4.0 |
| 2016-21 | 893 | 80 | 4.6 |
| 2022-24 | 538 | 81 | 5.7 |
| **2025-26** | 133 | **19** | **0.9** |

Rs 21L, no leverage, at most half per stock, 1-minute prices 2022-26, short 09:16, cover 15:15:
| fills | pre-tax L/yr | after tax L/yr | t |
|---|---|---|---|
| 5 bps slippage a side | 4.8 | 3.3 | 3.4 |
| 10 bps | 3.5 | 2.4 | 2.5 |
| 20 bps | 0.8 | 0.4 | 0.6 |
| worst price in the entry and exit minutes | 0.0 | -0.2 | 0.0 |

By year, pre-tax: 2022 3.2, 2023 6.5, 2024 12.8, **2025 0.4, 2026 0.8**. Without the 10 best names it makes 1.0L (t 0.9). Worst single event -19%.
**Why not a pass:** the last two years barely cover costs, and the profit needs a fast fill just after the open. Cause of the fade not established.
**Why keep it:** no overnight risk, so it adds nothing to the crash loss, and it trades only about 140 times a year.

## Added to an account (`combine.py`, 10 bps slippage a side, Rs 21L, no leverage)
| account | after tax L/yr 2022-26 | 2025-26 | max drawdown 2022-26 |
|---|---|---|---|
| 15% NIFTY / 15% gold / 70% liquid + index strangle | 1.9 | 2.2 | -4.5% |
| same + ban short | 4.1 | **1.8** | **-24%** |
| 50% NIFTY / 50% gold | 2.8 | 3.2 | -19% |
| same + ban short | 5.0 | 2.7 | -23% |

It lifts the average only through 2022-24. From 2019 the drawdown with it is 60% or more. **Not added to the plan.**
