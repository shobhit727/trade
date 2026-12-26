# money_v1 — plan (2026-12-11)

**Goal:** most after-tax money, fastest, on Rs 21L, Indian markets and/or crypto.
**Hurdle:** arbitrage fund ~6–7%. **Baseline to beat:** NSE 200-dma book +16.9%/yr (no edge, MaxDD −34%);
crypto daily trend BTC/ETH (~+118%/+296% over 2y, unvalidated). See `ledger/LEDGER.md`.
**Rules:** `PROTOCOL.md`. One tested engine (`harness.py`). Select on TRAIN, TEST once, scrambled-null p,
after-tax numbers. Losers go to `SHELF.md`, never deleted.

## Phase 0 — groundwork (done / running)
- [x] Protocol, harness + 7 property tests, tax/access research, 7/8 ledger groups, NSE data restored.
- [ ] Crypto dataset (Binance public dumps: all USDT perps + spot daily, funding) — running.
- [ ] Ledger group 2 — running.

## Phase 1 — parallel research tracks (cheap agents, ~90 min each, all at once)
| # | track | market | why it could make money | status |
|---|---|---|---|---|
| N1 | equity book: momentum / 200dma / reversal / low-vol, PIT | NSE cash | beat the +16.9% baseline with a real edge | running |
| N2 | ETF rotation + index trend timing (+1.5–2x futures) | NSE ETFs/futures | cheap (6 bp), tax-friendly, trend timing lets leverage survive | running |
| C1 | cross-sectional momentum, all perps, long-short | crypto | never tested here; documented premium | needs data |
| C2 | funding carry across all perps (short highest-funding, hedge spot/beta) | crypto | structural yield; prior only BTC/ETH | needs data |
| C3 | daily time-series trend on top-N coins, long/short, vol-targeted | crypto | best prior lead, needs long history + many coins | needs data |
| C4 | short-horizon reversal, market-neutral | crypto | NSE reversal IC was real but couldn't be shorted; perps can | needs data |

Model: Sonnet for research, Haiku for data/reading. Each track tries both sides of every doubt.

## Phase 2 — combine (me, ~1 h)
- Collect each track's frozen TEST daily return series.
- Build a risk-parity / inverse-vol blend of the survivors (low-correlated streams compound faster
  than any single one). Choose blend weights on TRAIN only; report TEST.
- Leverage sweep 1x–3x on the blend, capped where TEST MaxDD < 35% and worst month > −15%.
- Independent verifier agent re-runs the winner from its command alone.

## Phase 3 — paper (needs you)
- Paper-trade the winner for ≥ 30 days on live public data (crypto: Binance/OKX public feeds;
  NSE: daily close).
- **Real capital is your decision**, not mine: requires a broker/exchange account, API keys, a CA's
  view on perp taxation, and the exchange's legal status (ED searches on Delta/CoinDCX, Nov 2026).

## Decision rules
- A track survives if: TEST after-tax CAGR > 7% AND beats its benchmark AND null p < 0.10.
- If nothing survives: the answer is the best benchmark (likely NIFTY ETF / trend-timed ETF) — said plainly.
- Every number quoted with window end date and commit.

## Budget
- Phase 1: ~6 agents × 90 min in parallel. Phase 2: ~1 h. Total ≈ 3–4 h wall clock to a ranked answer.
