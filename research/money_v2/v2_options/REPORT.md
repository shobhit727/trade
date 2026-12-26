# v2 options: VERDICT = FAIL. Index premium selling does not pay enough at today's costs on Rs 21L
Neither frozen book passes (12%/yr after tax, p<0.05). 35 configs, chosen on TRAIN (2008-2021; weekly from Feb 2019).
% are per year on Rs 21L, fixed size (no compounding). "x2" = pre-tax with all costs doubled. DD on daily closes.

| book | period | gross | cost | pre-tax | after tax | x2 | MaxDD | worst day/month | p boot / null |
|---|---|---|---|---|---|---|---|---|---|
| any-family: weekly 2% short strangle, enter E-4, exit E-1 | TRAIN | 15.6 | 1.3 | 14.3 | 9.8 | 12.9 | 22 | -8 / -4 | .076 / .23 |
| | TEST 2022+ | 3.7 | 0.7 | 3.1 | **2.0** | 2.4 | 7 | -4 / -5 | .12 / .38 |
| family 2: weekly iron fly, 2% wings, hold to expiry | TRAIN | 41.4 | 8.6 | 32.8 | 22.6 | 24.2 | 77 | -16 / -25 | .18 / .03 |
| | TEST 2022+ | -47.6 | 7.3 | -55.0 | **-55.0** | -62.3 | 323 | -17 / -38 | .99 / .80 |

TEST t-stats: +1.2 and -2.2. Since Nov 2024: strangle +0.1 pre / -0.3 after; fly -21.6.

**Stress (entry to -10% / +7% gap, worst entry ever):** strangle -19% / -14% (Rs -3.89L / -2.98L) at 3.7 / 6 lots;
iron fly -10% / -10% (by construction). Both survive one gap; the fly dies from ordinary weeks instead.
**March 2020:** strangle +Rs 2.08L (worst day -1.66L); fly -Rs 2.24L. **4 Jun 2024:** strangle +Rs 9,269; fly had no trade.
**Sizing:** strangle TEST is 2 whole lots (2x notional rounded down). The 60% margin cap allows about 5: roughly x2.5,
so about +5% after tax, DD about 18%, gap loss about -26%. Still short of 12%.

**What the families say (TRAIN, at today's costs)**
- Weekly naked straddle/strangle: gross +12..18, cost 1-3, but t <= 1.4 and DD 22-42. STT is not what kills it; edge is small and noisy.
- Monthly straddle/strangle: -2..+0.5 after tax, DD 65-93. Monthly winged books: all negative (BankNifty condor t=-2.7).
- Weekly wings: positive in TRAIN only through 2021 (+Rs 25.7L that year); w3 fly +7.5, condor about 0. DD 58-83.
- Expiry-day open-to-settle: straddle 0, iron fly -10, condor +0.7.
- Decomposition (daily roll, nearest expiry): overnight gross +8.3, intraday +4.3; daily round trips cost 28 / 34 -> deeply negative.
- VIX > realised-vol filter: no improvement. Buying premium: -6..+0.3 (not underpriced).
- NIFTYBEES overlays: cash-secured put +1.3 after tax (DD 32-38); covered call -2..-3 (call leg loses).

**Benchmarks:** NIFTYBEES CAGR 8.0 TRAIN (DD 60), 9.3 TEST (DD 16); liquid 6.5 (about 4.5 after 31.2% tax).
Collateral yield, NOT in any figure above: 6% on half capital = +3.0 pre-tax (about +2.1 after tax).

**Disclosures**
- TEST was looked at twice for family 2. First run froze the 3%-wing fly (TEST -46.7). It exposed stale-close artefacts
  (spread marks beyond no-arbitrage bounds, up to 250 lots on near-zero max loss). Fixed: marks clamped to bounds, and a
  trade is skipped if credit >75% of width. The re-run froze the 2% fly. Both fail; the strangle pick did not change.
- Strike comes from the previous close, fill is the entry day's close (about 0.7% off ATM on average). No bid/ask history:
  slippage is the costs.py assumption. Expiry-day "open" is the first trade, possibly not simultaneous across legs.
- Untraded legs are marked adversely before the no-arbitrage clamp. Pre-2022 lots are fractional.
- The random-entry null tests timing only; the bootstrap/t-stat is the test of premium edge.
- **GOAL.md sec 3 conflicts (research only, not deployable live):** F&O, naked short options, margin/leverage
  (up to about 11x notional in the fly), expiry-day intraday; DD and daily/weekly loss limits (15% / 2% / 4%) breached.

Files: extract.py, run.py, daily.csv (family-2 book), daily_any.csv (strangle). Run time about 30 s.
