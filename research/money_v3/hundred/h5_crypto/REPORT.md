# h5 crypto (20 ideas)
No idea passes. Shelf: C04, C05, C15, C19. C06, C07, C08, C14 (run last) all fail; C18 fails.
Chosen on 2020-24, tested once on 2025-01 to 2026-11. Rs on Rs 21L.

| id | test t | after tax Rs/yr | verdict | what |
|---|---|---|---|---|
| C01 | -0.70 | -0.20L | fail | residual momentum/reversal |
| C02 | 0.03 | -0.08L | fail | blend of weak signals |
| C03 | 0.68 | 0.12L | fail | funding carry + momentum |
| C04 | 8.44 | 0.58L | shelf | spot-perp carry; small |
| C05 | 3.41 | 0.50L | shelf | quarterly basis; small |
| C06 | -0.43 | -0.02L | fail | open-interest shocks |
| C07 | 1.83 | 4.59L | fail | long/short ratio fade; 2025 +3.5L, 2026 +9.4L, but 10 best names out t -0.79 |
| C08 | 0.81 | 1.14L | fail | cascade reversal; 2025 +0.2L, 2026 +4.1L, last 18m -0.2L |
| C09 | 1.27 | 0.66L | fail | premium-index reversion |
| C10 | -0.57 | -1.14L | fail | BTC/ETH leads alts, 1m |
| C11 | 0.56 | 0.08L | fail | cointegrated pairs |
| C12 | 0.92 | 2.06L | fail | short new listings |
| C13 | -0.55 | -0.39L | fail | delisting announcements |
| C14 | -1.62 | -6.46L | fail | hour/weekday seasonality; 2025 -11L, 2026 -1L |
| C15 | 1.89 | 0.69L | shelf | vol breakout, trailing stop |
| C16 | 1.10 | 0.32L | fail | vol-targeted trend |
| C17 | 3.27 | 15.50L | fail | maker-only reversal |
| C18 | 4.31 | 7.64L | fail | grid; loses on true 1-minute path (v10_grid/attack.py) |
| C19 | 2.22 | 0.39L | shelf | INR USDT premium; thin candles, no order book |
| C20 | 0.03 | -0.23L | fail | BTC trend spot |

C07 pick: x2 cost test t 0.95 (+3.5L pre-tax), lag-1 t 1.50; without loss offset (VDA treatment) -9.9L. Downgraded from shelf.
C06-C08 use trailing top-50 only: metrics exist for coins that reached top 50 in that month, so wider universes would look ahead.
Hourly or 4h bar fills in older limit-order ideas (C17) are not trustworthy; see C18.
