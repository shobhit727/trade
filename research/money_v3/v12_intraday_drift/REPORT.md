# Next-day intraday drift beyond results days: DONE, no pass alone
`scan.py`: 244 rules on daily bars, chosen on 2010-21, 2022-26 read once. Entry 25 bps below the opening print (measured gap to the 09:16-09:20 average).
- **Best rule by training (buy after a 20% five-day rise on low volume): FAIL.** `attack.py`: gone once trade-to-trade stocks and upper-limit locks are excluded.
- **Second best: short a stock that gapped up over 3%, faded and closed near its low.** Pre-tax L/yr 2010-16 / 2017-21 / 2022-24 / 2025-26: 3.5 / 5.2 / 2.6 / 1.9 (t 3.9 / 3.5 / 1.1 / 0.7); **at the opening print 6.3 / 9.1 / 8.4 / 7.4**. **1-minute test (`gap.py`), 2022-26, 5 bps: 1.2L pre-tax, t 1.0; -0.3L at 10 bps. FAIL alone;** used only inside the pool in `v14_kelly_book`.
- Stocks falling over 6% on volume for any reason: no stable edge (negative 2010-21), so the results-day effect is specific to results.
- An average NSE stock falls about 16 bps from open to close: opening prices run high.
