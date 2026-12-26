# nse_etf — verdict: NO ETF STRATEGY BEATS BUY-AND-HOLD ON A RISK-ADJUSTED, NULL-TESTED BASIS. Best honest pick = 50/50 NIFTY+GOLD static mix; rotation is not significant.

Setup: TRAIN 2010-01-01→2018-12-31 (select), TEST 2019-01-01→2026-12-11 (touched once, frozen picks). periods=244,
tax proxy 20%/yr on positive yearly P&L (no loss offset), ETF cost 8.2 bp/side, harness.py engine only. Closes only (no dividends: all
ETF numbers understated ~1.3%/yr). TEST 2026 is a partial year (*). 12 rotation + 4 trend-lookback + 3 leverage configs tried on TRAIN.

## TEST results (frozen)
| Strategy | CAGR | After-tax CAGR | Sharpe | MaxDD | Worst yr |
|---|---|---|---|---|---|
| NIFTYBEES buy&hold | 12.6% | 10.2% | 0.86 | -36.3% | +0.2% (2026*) |
| **NIFTY/GOLD 50/50, annual rebal** | 15.8% | 12.7% | 1.31 | -22.1% | -1.4% (2026*) |
| Rotation "core" (nifty,gold,bank,junior,mon100) lb6 top-2 | 18.9% | 15.1% | 1.22 | -19.1% | -5.9% (2022) |
| Rotation "full" (all 9 ETFs) lb6 top-1 | 23.8% | 19.2% | 0.84 | -50.0% | -11.4% (2026*) |
| Trend 200dma 1x (else LIQUIDBEES) | 8.6% | 6.7% | 0.85 | -18.2% | -7.3% (2022) |
| Trend 200dma 1.5x | 11.3% | 8.8% | 0.77 | -27.9% | -12.3% (2022) |
| Trend 200dma 2x | 13.7% | 10.6% | 0.72 | -36.7% | -17.3% (2022) |
| Always-in 1.5x / 2x (no timing) | 16.6% / 19.8% | 13.3% / 16.0% | 0.79 / 0.75 | -50.0% / -61.2% | -0.5% / -1.6% |

TRAIN for reference (CAGR/Sharpe/MaxDD): BH 9.0%/0.58/-27%; 50/50 8.0%/0.79/-12.5%; rot core lb6 k2 14.1%/0.97/-20%; rot full lb6 k1 18.3%/0.86/-29%;
trend200 1x 3.6%/0.31/-24%; trend200 2x 2.7%/0.24/-46%. TRAIN picks: best Sharpe per universe = lb6 in both (lb12 worst: 3.6%).

## Null test (200 per-date scrambles of momentum score, TEST Sharpe, same costs/filter)
- core lb6 k2: real 1.22 vs null mean 0.97, p95 1.30, **p=0.139** (not significant)
- full lb6 k1: real 0.84 vs null mean 0.70, p95 1.14, **p=0.328** (not significant)
Rotation's TEST edge over BH is mostly the universe (gold, bank, midcap beat NIFTY in 2019-26), not the momentum ranking.

## Findings
- **Trend timing hurts**: 200dma on NIFTY lost to buy-and-hold in both TRAIN (3.6% vs 9.0%) and TEST (8.6% vs 12.6%) — whipsaw ~10 round trips/yr
  (cost drag 1.1-1.7%/yr plus missed rebounds). It cuts MaxDD only at 1x (-18% vs -36%). Leverage via futures scales both sides; 2x trend DD -37%
  = same as BH unlevered, with lower return. Not worth it.
- **Always-on 2x** has the highest TEST CAGR among index books (19.8%, 16.0% after-tax) but MaxDD -61% and TRAIN worst year -44.6% (2011); cannot satisfy a drawdown limit. Futures roll/margin and
  carry beyond LIQUIDBEES financing not modelled; CGT on futures is business income (slab), NOT the 20% proxy -> after-tax understated for futures rows.
- The static NIFTY+GOLD mix is the cleanest result: Sharpe 1.31, DD -22.1% TEST, tiny turnover (1.2/yr), LTCG-eligible. Static mixes were not tuned (no null needed), but gold's 2019-26 run (~+15%/yr) is regime luck; TRAIN 50/50 CAGR was *below* BH (8.0% vs 9.0%) though with half the DD.
- Tax: yearly 20% proxy is conservative for low-turnover books; terminal LTCG 12.5% BH TEST CAGR is in results.json (`cagr_ltcg125_terminal`).
- Survivorship/selection: ETFs were picked as ones that exist today (CPSEETF, ITBEES, SILVERBEES, MON100 launched 2011-2022); late-listing ETFs enter only when 6/12m history exists (no lookahead).

## Data notes
- Corrupt prints found and auto-repaired in code (files untouched, `repair()` in run.py): NIFTYBEES, BANKBEES, PSUBNKBEES ×10 on 2019-12-19/20; **GOLDBEES ×100** on 2019-12-19/20 (same event, 1/100); MON100 ×10 on 2021-06-17/18. After repair: zero >30% one-day moves in all 10 series.
- Fetched via yfinance into nse_etf/data/ (gitignored): bankbees, juniorbees, mon100, silverbees, itbees, cpseetf, psubnkbees (+ mafang, unused). Data window: 2009-01-02→2026-12-11; short: silverbees 2022, itbees 2020, cpseetf 2014, mon100 2011.
- Futures cost modelled 4 bp + 2.5 bp avg STT (0.05% on sells) = 6.5 bp/side (no slippage; previous partial run.py had 11.5 -> corrected to spec). Financing on borrowed part = LIQUIDBEES return.
- Trend signal uses ^NSEI vs its 200d SMA, traded via NIFTYBEES/futures; weights set at close t, earn from t+1.

## Reproduce (≈2 min)
`python3 research/money_v1/nse_etf/run.py`  → prints tables, writes `results.json` (all rows, yearly returns, nulls, repairs).
