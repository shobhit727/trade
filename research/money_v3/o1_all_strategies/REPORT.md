# O1: every price/volume strategy, optimised per instrument (nested walk-forward)

## Verdict: FAIL. No deployable edge. Nothing approaches Rs 30L/yr; the NSE and crypto books earn less than Rs 1L/yr and fail t>3 and x2 cost.

Scope: 87 kernels; NSE 1,487 eligible stocks (of 2,393 ever liquid), test 2010..2026-12-21; crypto 465 eligible perps (of 929),
test 2021-07..2026-11. 57,678,420 optimiser evaluations (NSE 47,246,220; crypto 10,325,160; funding 107,040). Full grid completed.

## 1. Optimised vs default vs random, pooled over all pairs (net ann. return / mean pair Sharpe)
| | optimised | default | random | buy&hold |
|---|---|---|---|---|
| NSE | -3.3% / -0.36 | -7.7% / -0.53 | -7.2% / -0.52 | +9.4% / 0.04 |
| crypto | -5.5% / -0.07 | -1.5% / -0.04 | -4.8% / -0.07 | -12.4% / -0.26 |
NSE: optimised beats default in 78/87 strategies, but stays negative. Crypto: optimised beats default in only 25/87.
Per strategy: per_strategy_nse.csv, per_strategy_crypto.csv. Run: run.py crypto|nse, report.py, funding.py, parity.py.
## 2. Persistence (training score vs next-window Sharpe)
Within-window rank corr: NSE 0.17 optimised (0.25 default, 0.27 random); crypto 0.04. NSE's is bad-stays-bad: next Sharpe by
train decile 1/5/10 = -1.06 / -0.25 / -0.24 (top decile trained at +1.34). Crypto -0.31 / -0.08 / -0.07.

## 3. Multiple testing (optimised; BH q<0.05)
| | pairs tested | chance at p<.05 | beat B&H raw / BH | beat shifted-signal null raw / BH | both raw / BH |
|---|---|---|---|---|---|
| NSE | 97,810 | 4,890 | 2,812 / 32 | 7,400 / 936 | 671 / **0** |
| crypto | 26,836 | 1,341 | 770 / 0 | 913 / 10 | 207 / **0** |
Some NSE timing beats a shifted copy of itself, but none of it also beats holding the stock.

## 4. Books: Rs 21L, top 20 pairs by training score, max 1 per instrument, whole costs
| book (Rs L/yr pre-tax / after tax; t; maxDD) | NSE | crypto |
|---|---|---|
| optimised | 0.29 / 0.19; 0.62; -36% | 0.50 / 0.35; 0.21; -45% |
| default | 0.48 / 0.36; 0.99; -35% | -2.29 / -2.90; -1.08; -72% |
| random | 0.03 / -0.03; 0.06; -38% | -1.80 / -1.80; -0.90; -52% |
| optimised, x2 cost | -0.81; -1.75; -58% | -1.48; -0.63; -66% |
| top-5 strategies x 4 instruments | 0.91 / 0.72; 1.62; -42% | -2.99; -1.06; -70% |
| top-5 strategies, all instruments (untradeable) | 0.66 / 0.50; 1.42; -36% | -3.48; -1.67; -69% |
Benchmarks: NSE equal-weight universe 2.06 pre-tax, t 2.05, DD -64%; NIFTY 500 (price, from 2012) 2.66, t 3.08, DD -38%, against
0.65 for the optimised book over the same span. Crypto BTC perp hold 3.37 (DD -78%); equal weight -1.37.
## funding_arb (two legs, crypto): the only t>3, shelved
Optimised top-20: Rs 0.28L/yr pre-tax (0.9% CAGR after tax), t 8.7, DD -0.7%. At x2 cost it is **-0.07L/yr, t -1.9: fail**.
Best year 56% of profit (fail). Random params also t 6.8, default t -0.5. daily.csv holds this book (date, pnl_rs, pre-tax).

## Data and method checks
- Kernels vs original classes (TATASTEEL, 3 param sets): 82 of 83 checked agree >=99.9%, kama 99.5%. Not checked: cointegration,
  correlation_gate, stat_arb, ml_strategy (simplified). All 87 pass a truncation (no-lookahead) test. See coverage.csv.
- Found and fixed: relisted crypto tickers gave returns across holes (63 gaps, 61 symbols); crypto rerun.
- Crypto book is a lottery: best 10 of 220 slot-windows = 5x total P&L; BRUSDT one window +1043%, QUSDT -100%. Not audited tick by tick.
- NSE worst slot day -51% (DALMIABHA, 2018 window) may be a corporate-action artefact; not verified. It hurts the book.
- All data is already seen (protocol item 5). Dividends excluded on both sides.
- Simplifications: 60 seeded random sets per strategy (no TPE), neighbourhood median of 7, >=5 entries; NSE locked bar = no fill,
  -50% on dead stocks; crypto fills at close; funding zeroes daily basis moves >20% (could hide real losses); tax 20.8% NSE, 31.2% crypto.
- Not testable: NseOrb, VwapRevert (intraday), market_making (order book).
