# o5 rebuild of the stock short strangle (E-5 close -> E-1 close, 7 names)
**Verdict: o3's numbers reproduce (all within 10%), but this is a thin, fat-tailed edge that lost in 2016-19. Not proven tradable.**
917 trades, 2016-01..2026-11: net **18.8 bps**/trade (gross 26.8, cost 8.0), monthly **t 2.73**, **Rs 1.085L/yr** pre-tax at 48L. Doubled cost: 10.8 bps, t 1.55, Rs 62k.
| year | 16 | 17 | 18 | 19 | 20 | 21 | 22 | 23 | 24 | 25 | 26 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| bps | 23 | -46 | -5 | -2 | 67 | 48 | 28 | 32 | 27 | 27 | 8 |
| Rs k | 135 | -265 | -30 | -14 | 387 | 275 | 159 | 185 | 155 | 156 | 43 |

| one lot each, k names | 1 | 2 | 4 | 6 | 7 |
|---|---|---|---|---|---|
| Rs k/yr (t) | 21 (2.4) | 48 (4.0) | 86 (3.4) | 106 (2.8) | 121 (2.8) |
| avg notional Rs L | 8.6 | 16.6 | 31.9 | 47.5 | 55.6 |

| stress | t | Rs k/yr |
|---|---|---|
| entry E-6 / E-4 | 6.48 / 4.65 | 164 / 93 |
| entry 5% / 10% worse | 2.29 / 1.84 | 90 / 72 |
| rank by previous day's notional (lookahead check) | 3.95 | 116 |
| min 250 / 500 contracts per leg | 2.69 / 2.84 | 100 / 90 |
| excl. best 3 months | 2.33 | 87 |
| keep the 2 corporate-action trades | 0.71 | 43 |
| fills halfway to day low (sell) and high (buy) | -0.74 | -31 |
- Choices: expiry = last trading day of the expiry month; "listed" strikes = traded at least once up to entry (the files hold traded rows only); ATM = nearest such strike, both legs must trade; no substitute if a wing fails; rank = same-expiry all-strike notional; empty slot idle (never happened); lot = median of that day; untraded exit = max(intrinsic, last close); event drop applies before ranking.
- Untraded exit: 0.2% of legs (0.3% of trades). Win rate 86%. Premium 64 bps, wings 6.4% away.
- Stale closes: settle equals close on every chosen leg, so that check says nothing (settle pricing: t 2.73). No bid/ask data. The day-range row is a pessimistic bound, not a fill model.
- Event drop uses later data, but drops only 2 top-7 trades, both real bonuses (RELIANCE 2024-10, BSE 2025-05; lot changed): no false gain.
- **Daily mark:** max drawdown Rs 5.68L (11.8% of 48L) against 4.17L booked at exits; worst open month loss Rs 3.51L (2019-09-23). Worst month booked -2.70L. 84% of months positive.
- **Largest overnight futures gap** (splits and hand-listed demergers removed): YESBANK +45.1% 2020-03-09 (lot notional only 0.85L); down, RCOM -28.6% 2019-02-04. On a Rs 6.86L slot (6.4% wing, 0.64% premium) these would lose about Rs 2.6L and 1.5L.
- Ten worst (bps; causes are from memory, not checked in data): SBIN 2017-10 -2838 (+32%, bank recapitalisation); BAJFINANCE -1005 and HDFCBANK -928, 2019-09 (tax cut); RELIANCE 2017-02 -966 (+13%, Jio pricing); ICICIBANK 2017-10 -895 (recap); MINDTREE 2018-04 -696 (+15%); POLYCAB 2026-01 -476 (-10%); DIVISLAB 2017-09 -456 (-14%); HINDALCO 2018-04 -445 (-12%); MCX 2025-06 -431 (+11%). Seven of ten are rallies through the call.
- Why it may be false: E-5 is the weakest of E-4/5/6 and the spread is large, so t depends on a few events; skew flatters t; 2016-19 is -44k/yr (t -0.46), 2020-26 +196k/yr (t 7.2); margin and intraday margin calls are not modelled.
## Against o3 (read after the numbers above were final)
| | o3 | o5 | gap |
|---|---|---|---|
| t | 2.68 | 2.73 | 2% |
| Rs/yr at 48L | 1.06L | 1.085L | 2% |
| 2016-19 /yr | -48k | -43.6k | 9% |
| 2020-26 /yr | +1.95L | +1.96L | 1% |
Also close: 5%/10% worse t 2.24/1.78 (o5 2.29/1.84), double cost 1.50 (1.55), max DD 4.3L (4.17L at exits). Small gaps likely come from exit fallback (o3 Black-Scholes, o5 last close), lot estimates and drop filter; not traced trade by trade. o3 does not report the daily-mark drawdown.
Run: `PYTHONPATH=. python3 research/money_v3/o5_rebuild/run.py > research/money_v3/o5_rebuild/out.txt` (about 9 min).
