# nse_equity — verdict: NO PROVEN EDGE. Do not deploy a stock-picking book on this evidence.

Frozen TRAIN pick: **lowvol (126d) | annual rebalance, +20 rank buffer | N=10**, equal weight, long-only.
TEST 2019-01-01 → 2026-12-11 (8.03y), run once; 16.16 bp/side, 20% yearly tax proxy (no loss offset), 244 periods.

| TEST | CAGR | After-tax CAGR | Sharpe | MaxDD | Worst yr |
|---|---|---|---|---|---|
| **Pick lowvol/annual/N10** | 14.3% | 11.5% | 1.03 | -26.7% | +0.2% (2026) |
| NIFTYBEES B&H (bars fixed, see below) | 12.6% | 10.1% | 0.86 | -36.3% | +0.2% |
| ^NSEI price index B&H (no dividends) | 11.4% | 9.2% | 0.72 | -38.4% | -0.8% |
| Equal-weight all 47 survivors (daily rebal, 0 cost) | 21.0% | 16.9% | 1.23 | -37.2% | +5.1% |
| Runner-up rev20/annual/N20 (other family) | 22.4% | 18.0% | 1.28 | -36.3% | +1.8% |
| Prior baseline dist200/annual/N20 | 19.6% | 15.8% | 1.10 | -37.1% | -0.7% (2022) |

**Null test (200 per-date score scrambles, TEST, frozen pick):** Sharpe 1.03 vs null mean 1.09, p95 1.27, **p = 0.687**.
CAGR 14.3% vs null mean 19.6%, p95 23.4%, p = 0.970. The pick is no better than random 10-name books from the same
universe; random books average ~20% CAGR, which is the survivorship tailwind, not skill.

## Why this is not an edge
- **Survivorship:** universe = today's NIFTY-50 members (47 usable). Equal-weighting them beats NIFTYBEES by ~8.5 pp/yr
  (21.0% vs 12.6%) purely because they are known winners. Any stock book here is mostly this effect.
  PIT membership could NOT be rebuilt (`data/nse_membership/` missing; builder inputs `tem/datagap/` absent; no network
  route to the source repo) -> see IMPOSSIBLE.md. Haircut TEST CAGRs by 1.6-7.2 pp/yr; on a 7 pp haircut the
  pick (14.3% -> ~7-12%) does not clearly beat NIFTYBEES (12.6%).
- **Selection does not transfer:** TRAIN Sharpe rank vs TEST Sharpe rank across the 30 configs: Spearman +0.02.
  Pick TRAIN (2009-18): 24.1% CAGR, Sh 1.68, DD -18.7% -> TEST 14.3%, Sh 1.03.
- Reversal (rev20) was best on TEST (family avg CAGR 25.8%, Sh 1.33, worst yr +1.8%) but was not the TRAIN pick, and was
  never null-tested; its TEST result is a post-hoc look and must not be quoted as a result (shelved).
- Costs are irrelevant: 16.16 bp/side, turnover ~0.3-0.5x/yr for annual books, cost drag ~5 bp/yr.
- Worst years (all configs, TEST): dist200 -10%, combo -7%, mom -7%, lowvol -2%, rev20 +2%. TRAIN pick worst yr -4.4% (2011).
  2026 is a partial year (to Dec 11).

## Data notes
- load_universe: 47 usable symbols (adanient, jiofin, tmpv excluded by loader). eternal/maxhealth/hdfclife/sbilife/indigo
  have short histories, so enter late (no lookahead: need 200-252 bars).
- **techm** (2009 +301% Satyam-merger year; no corruption found): run with/without. Pick never holds it -> identical results.
  Whole grid also run ex-techm on TRAIN (60 TRAIN configs total).
- **NIFTYBEES proxy has two corrupt bars** (2019-12-19/20 at 1/10 price, vs ^NSEI): raw file shows fake -90% DD. Multiplied
  those two closes by 10 in run.py. Not a repo-wide fix; other agents using niftybees_1d.csv should do the same.
- No dividends in equity or benchmark closes (understates both ~1.3%/yr).

## Config accounting
TRAIN (2009-01 → 2018-12): 5 scores (dist200, mom12_1, rev20, lowvol, 4-way rank combo) x 3 clocks (monthly, quarterly,
annual+20 buffer) x 2 N (10, 20) = 30 configs x 2 universes (with/without techm) = **60 TRAIN configs**, pick by TRAIN Sharpe
(universe with techm). TEST pick was run once; also reported (not selected): runner-up, ex-techm pick, benchmarks, prior
baseline. The full 30-config TEST grid is dumped in results.json as FYI only (7/30 beat EW47 Sharpe; 30/30 beat NIFTYBEES
CAGR, i.e. survivorship). Annual buffer is 20 ranks on a 47-name universe, so it keeps most incumbents.

## Capacity
Large-cap NIFTY names, Rs 21L / 10 stocks = Rs 2.1L per name: no capacity issue.

## Bottom line for the owner
Active selection on NIFTY-47 survivors adds nothing demonstrable over random books; the only robust fact is that
(survivor) equal-weight large caps beat the index, which is not tradable ex-ante. Without a PIT membership file, NSE
single-stock books cannot be validated. Default NSE sleeve: NIFTYBEES (after-tax ~10%/yr), unless PIT data is rebuilt
and rev20 is nulled on it.

Reproduce (repo root, ~75 s): `python3 research/money_v1/nse_equity/run.py` -> results.json
