# V3 hourly crypto perps: verdict FAIL (no family passes)
**Nothing is deployable.** The one live lead is shorting new listings hedged with BTC: TEST Rs 3.13L/yr pre-tax (CAGR 14.6%),
Rs 2.09L/yr (9.9%) after 31.2% netted tax, **-Rs 1.49L/yr with no loss offset**, t=1.58, p=0.010 (needs < 0.0083), 2026 losing.

929 contracts incl. dead. TRAIN 2020-06..2023-12, TEST 2024-01..2026-11. 40 configs; best TRAIN t per family run once
on TEST (6 TEST runs, Bonferroni p < 0.05/6). Taker 5bp x1.18 GST + slip 1/3/8bp (basket 5bp). Gross <=1x at entry. Rs on 21L.
Pass = TRAIN net > 0, TEST after tax (no offset) > 12%/yr, x2 cost > 0, p < 0.0083.
| family (configs) | frozen | TRAIN gross / break-even bp | TRAIN t |
|---|---|---|---|
| A listings (8) | short day 2, 60d, stop +50%, BTC hedge, 2.5%/name | 1398 / 350 per side | 2.66 |
| B calendar (6) | long BTC+ETH Fri 21:00 -> Sun 23:00 UTC | 64 / 32 | 1.76 |
| C order flow (8) | BTC/ETH: 3x volume + imbalance z>2, follow 24h | 102 / 51 | 2.17 |
| D crash (7) | -8% in 1h + 3x volume, buy next open, 24h | 262 / 131 | 2.31 |
| E funding (6) | prior funding <= -0.1%: long 1h into settlement | 39 / 20 | 2.59 |
| F BTC lead-lag (5) | BTC 2% hour: 5 laggards, 1h | 0.6 / 0.3 | -2.40 (all neg.) |
| TEST | A | B | C | D | E | F |
|---|---|---|---|---|---|---|
| Rs/yr | 3,13,134 | 55,633 | 50,183 | -4,63,824 | -7,147 | -2,24,419 |
| CAGR | 14.6% | 0.3% | 2.4% | -32.6% | -1.2% | -11.2% |
| MaxDD | -26% | -30% | -4% | -80% | -13% | -43% |
| worst day | -3.8% | -9.6% | -2.4% | -24.4% | -4.8% | -4.8% |
| trades/yr | 84 | 104 | 11 | 388 | 1512 | 77 events |
| t | 1.58 | 0.21 | 1.17 | -0.63 | -0.04 | -1.18 |
| null p (200) | 0.010 | 0.26 | 0.38 | 0.96 | 0.005* | 0.12 |
| gross / break-even bp | 772/193 | 19/9 | 104/52 | -31/-15 | 26/13 | 3.9/2.0 |
| x2 cost Rs/yr | 2,95,078 | -95,608 | 42,474 | -6,77,404 | -8,48,108 | -5,12,044 |
| maker Rs/yr (info only) | 3,27,060 | 1,55,145 | 55,254 | -2,88,455 | 6,83,879* | -12,987 |
| after tax, netted | 2,08,727 | 27,759 | 27,830 | -4,80,296 | -26,589 | -2,61,734 |
| after tax, no offset | -1,49,000 | -3,07,756 | 20,160 | -23,77,000 | -8,03,266 | -5,78,488 |

*E: 23 of 26 bp gross is the funding received, price ~3 bp; random coins get no funding, so p only says funding is real.
Maker assumes every order fills with no adverse selection, not credible for a 1h entry into a settlement.
**A detail** (null = random established coin, same times). Pair P&L Rs by listing year (stopped share):
2020 +9.10L (43%), 2021 +0.06L (46%), 2022 +0.25L (23%), 2023 +5.05L (30%), 2024 +4.84L (43%), 2025 +5.65L (36%), 2026 -1.13L (44%).
- Worst squeeze while held: PLAY +143% (Aug 2025; TRAIN: BAND +110%). Worst pair loss -Rs 42,826 (CFG). 40% of TEST shorts stopped.
- TEST split: short legs +1.93L/yr, **BTC hedge +1.20L/yr** (38% of P&L is long-BTC). Funding: shorts paid 61bp/trade (TRAIN earned 101bp).
- Capacity: only 244 of 419 listings fit 20 slots; slot-order seeds give Rs 2.31L..3.11L/yr.
- Stops filled at the hourly HIGH instead of level+30bp: Rs 1.54L/yr, MaxDD -35%. Stop fills are the main model risk.
- No stop (post-freeze, not selectable): Rs 5.92L/yr, MaxDD -31%, worst day -7.2%.
- TradFi (stock/ETF/commodity) perps excluded (242, by weekend-volume collapse); including them: Rs 3.61L/yr, t=1.64.
- Listing = first bar with volume; Jan 2020 and known renames excluded. A list of renames may be incomplete.
**D** flips from +262bp TRAIN to -31bp TEST: crash buying is a bull-market effect. **C** XS imbalance gross 0..24bp per leg,
far below the 28bp round trip (cross-sectional books: MaxDD -79% to -100%). **B/F**: no stable edge after cost.
Limits: fixed-size daily-compounded equity; gross can drift above 1x as shorts move against; no order-book depth, ADL,
margin/liquidation or exchange-failure modelling; TradFi filter and renames are judgement calls; tax yearly (Apr-Mar), no carry-forward.
GOAL.md conflicts: not NSE; shorting; perps/offshore venue (legal and s.194S TDS unchecked); B-F hold < 5 days, B-F intraday
entries and A's intraday stop (intraday banned); A/B/D/F MaxDD breaches the -15% halt.
Run: `PYTHONPATH=. python3 research/money_v2/v3_crypto_hourly/run.py` (~3 min). No passing family, so no daily.csv here;
TEST daily Rs for each frozen config is in `data/daily_<A-F>.csv`, all TRAIN configs in `data/train.csv`, log `data/run.log`.
