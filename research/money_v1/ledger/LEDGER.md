# Baseline ledger (consolidated 2026-12-11 from all 8 groups)

Per-group detail: ledger/group{1,3,4,7,8}.md (groups 5,6 were returned as text and summarised here).
**No prior result is HIGH credibility.** Every NSE agent result used 21.92 bp (true 32.32), a survivor
universe, and often a pre-fix engine. Benchmarks for the same window disagree by up to 7 pp across reports.

## Baselines to beat (best credible per market)
| market | result | cred | note |
|---|---|---|---|
| NSE | top-20 dist>200dma, annual, +20 buffer, PIT: **+16.9%/yr**, Sharpe 1.04, MaxDD −33.8% | MED | 32.32 bp; no edge vs scrambled null (p=0.386); return = being invested |
| NSE | PHASE8 top-20 PIT book TEST 2024–26: +7.7%, Sharpe 0.56, MaxDD −21.0% (vs universe p=0.240) | MED | group2 |
| NSE | composite walk-forward 9.52%, Sharpe 0.32, MaxDD −14.92% | MED | stale costs; −7.6 pp vs EW B&H |
| NSE | 55 catalog variants post-fix: 0/55 beat B&H 8.26% (TEST 2024–26) | MED | technical single-name gates are dead |
| NSE | reversal control 10.05% beat production; 20d reversal alone 11.47% | MED | never null-tested; short side never tested |
| crypto | dual_ma daily BTC(5,50)/ETH(15,80): +118%/+296% over ~2y, 50/50 Sharpe 1.26, MDD 22.6% | MED | params picked on same 2y; MC p 0.42–0.60 |
| crypto | ETH time_series(60,.05) OOS +67%; BTC dual_ma OOS +30% | LOW–MED | single splits |
| crypto | funding carry (threshold): test 2024–26 +10.5% BTC / +10.4% ETH, 3 trips, MDD ~1–2% | MED | regime-bound; always-on fails |
| crypto | 2x/3x leveraged daily trend: returns up, Sharpe down, MDD 49–82% | MED | |
| crypto | 1h catalog: 82/84 negative at 16 bp; maker replay does not rescue intraday | MED | |
| hurdle | arbitrage fund ~6–7% gross, ~5.5–6.9% after tax | — | tax/REPORT.md |

## Never tested (highest value first)
1. Crypto **cross-sectional** across all perps (momentum / carry / reversal), long-short. Prior work = BTC/ETH only.
2. Short side / market-neutral anywhere.
3. Index-level regime gates & vol targeting (KAMA/Fisher/trend as market throttle) instead of name gates.
4. Crypto daily trend on long history + many coins; regime-gated shorts.
5. Fundamentals (no data); Kite fills (no account).

## Traps to avoid (binding for new work)
- Cost convention: per side per unit traded (harness). NSE delivery 16.16 bp/side.
- Ties: never stable argsort; harness scramble for nulls; binary masks need a random tie-break.
- Warm-up: compute indicators on full history, then slice; never slice then compute.
- Never count zero-trade rows; never report in-sample; quote window end + commit.
- NSE data: open column unreliable (90% wrong) → use close-only signals; techm suspect.
- Crypto: Indian tax 31.2% no offset (spot); perps maybe business income — report both.
