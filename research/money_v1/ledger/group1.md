# Ledger — group1 (22 markdown files, listed in group1.txt)

Read in full: COMMANDS.md, NSEALGO.md, PROJECT_MEMORY/{01,20,29,30,32,40}, RUN.md, doc/{api_reference,monitoring,strategies}.md, plan.md, research/agent_{cross_sectional,dispersion,dual_momentum,ema_cross,ensemble,ma_cross,multifactor,trendvol,triple_ma}/ (REPORT/BUG/ENGINE_BUG/DECLARED_BUDGET files).

**Credibility legend.** HIGH = OOS + corrected costs + post-fix. **No row reaches HIGH**: every NSE figure charges 21.92 bps round trip, which the task context says is understated 1.469x (true 32.32 bp), and every NSE figure carries uncorrected survivorship bias. MED = OOS (TEST touched once or walk-forward) on a post-fix or plausibly post-fix engine, with costs/bias uncorrected. LOW = in-sample, pre-fix or unverifiable engine, superseded, or internally contradicted.

**Cost keys.** "21.92 bps" = NSE delivery all-in round trip charged by `run_backtest` (11.92 statutory + 2 x 5 bps slippage). Crypto "5 bps fee + 3 bps slip/side" is the header of PROJECT_MEMORY/29 and /30.

## 1. Results and strategy claims

| # | market | strategy | tf | window | return (CAGR / total) | Sharpe | MaxDD | costs assumed | source | cred | why |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | NSE | nsealgo composite v4 (mom12-1 40%, mom6m 20%, trend200d 25%, lowvol 15%; TSMOM gate; 22 names, monthly) | 1d | OOS walk-forward 2008-01-01 to 2026-10-01 (19.0y) | 9.52% CAGR; monthly +0.761% | 0.32 (Sortino 0.38, Calmar 0.64) | -14.92% | 21.92 bps RT (understated 1.469x per context) | NSEALGO.md "Current status" + "Known limitations" #1 | MED | Post-fix (engine 29764f562cd5), OOS. Bias-corrected ~3.4%/yr; Band D; 4 of 6 gates fail; OOS gross sits 29th pct of 100-book random null. 10/13 positive years. Benchmark same windows 17.12%. |
| 2 | NSE | same composite, v1 (superseded) | 1d | OOS to 2026-08-25 | 13.40% | 0.66 | -15.41% (recorded) | engine charged ~half cost | NSEALGO.md "Read this before quoting" table | LOW | Superseded: half-cost bug. |
| 3 | NSE | composite, v2 (superseded) | 1d | OOS | 10.97% | 0.44 | not stated | half cost | NSEALGO.md table | LOW | Superseded: half-cost + 25.66% single-name breach. |
| 4 | NSE | composite, v2b (superseded) | 1d | OOS | 9.89% | 0.35 | not stated | full 21.92 (first full-cost run) | NSEALGO.md table | LOW | Superseded: residual-weight dilution and alphabetical tie-break still live. |
| 5 | NSE | composite, v3 (superseded) | 1d | OOS | 9.71% | 0.34 | not stated | 21.92 | NSEALGO.md table | LOW | Superseded: alphabetical tie-break still live. |
| 6 | NSE | composite without TSMOM regime overlay | 1d | not stated | not stated | not stated | -40.7% | 21.92 | NSEALGO.md "Risk overlay" | LOW | Single ablation number; engine version and window unstated. Overlay is what brings DD inside Band C. |
| 7 | NSE | equal-weight benchmark (same windows as #1) | 1d | OOS 2008-2026 | 17.12% | 0.68 | not stated | n/s | NSEALGO.md header table | MED | Survivorship-biased like all NSE series; bias-corrected ~9.7%. Composite trails it by -7.60 pp/yr (headline). |
| 8 | NSE (external) | NIFTY-50 TRI; active Indian funds | - | 20y; since 1999 | TRI 12.44% (20y), 14.2% (since 1999); active funds ~0 net alpha across 425 funds | - | - | - | NSEALGO.md "3%/month not achievable" (cites reports/FACTOR_EVIDENCE.md, not in group) | MED | External figures cited, not re-derived. Used to argue the 3%/month target is unreachable. |
| 9 | NSE | cross_sectional (catalog; sign of 20d ROC with +/-1.5% deadband; V1 selected on TRAIN Sharpe 0.573) | 1d | TEST 2024-01-01 to 2026-10-01 (685 bars) | -0.18% (BH +8.21%; random mean +5.75%) | -0.52 | -20.08% | 21.92 bps | agent_cross_sectional/REPORT.md s7.1 | LOW | No engine_sha recorded; "blends toward each new target" matches the pre-fix residual-dilution behaviour; composite TEST 1.99% disagrees with 6.55% in other reports; TEST was first read by an interrupted prior run (identical rerun). Negative direction (-5.92 pp vs random) is more robust than the number. |
| 10 | NSE | dispersion_strategy V5 (p250, entry 1.00; long-only +1 branch; ranked by 126d momentum; monthly) | 1d | TEST 2024-01-01 to 2026-10-01 (685 sessions) | 3.85% (BH 8.18%; composite 6.55%) | -0.13 | -15.67% | 21.92 bps (drag 0.75%/yr) | agent_dispersion/REPORT.md s5, s6 (D1), s7 | LOW | TEST read more than once (all 5 variants run post-hoc on TEST, disclosed). No engine_sha. Expanding z-score makes the gate vacuous (gate removal changes TRAIN Sharpe by -0.02). Bootstrap CI on gap vs BH spans zero. |
| 11 | NSE | ema_cross_strategy V2 5/20 (selected TRAIN max Calmar 0.55) | 1d | TEST 2024-01-01 to 2026-10-01 (685 bars); TRAIN 2016-2023 CAGR 15.59%, Sharpe 0.69, MaxDD -28.25% | 1.46% (literal BH 8.16%; composite 6.55%) | -0.32 | -18.66% | 21.92 bps (drag 1.00%/yr) | agent_ema_cross/REPORT.md s6, s7b, s7c | MED | No engine_sha. Composite TEST 6.55% matches ensemble and dispersion, suggesting one shared engine revision. Lost 20/20 to random (median 5.18%). Worse than BH on every metric. Harness drops first rebalance (~21 flat bars; conservative). |
| 12 | NSE | ensemble_signals V2 (SMA10+EMA10+RSI14, min_votes 2; selected TRAIN max Calmar 1.55) | 1d | TEST 2024-01-01 to 2026-10-01; TRAIN Sharpe 0.91, MaxDD -11.49% | 2.18% (BH 2.60%; composite 6.55%) | -0.28 | -15.48% | 21.92 bps (drag 1.02%/yr) | agent_ensemble/REPORT.md s5, s9 | MED | Panel repaired by ffill to handle loader union-index NaN (BUG 1, HIGH; loader not fixed). No engine_sha. Lost 20/20 to random (median 5.58%). SMA and EMA legs agree 93.4%. TRAIN Calmar edge = one 33-day COVID episode. |
| 13 | NSE | trend_volume_strategy tv_p20_r10 (close>SMA20 AND vol>1.0x SMA20-vol; gate then 126d momentum rank) | 1d | TEST 2024-01-01 to 2026-10-01 (684 bars) | -0.91% (zero-slippage -0.14%; BH 8.09%; composite 0.71%) | -0.85 | -14.32% | 21.92 bps (drag 1.79%/yr) | agent_trendvol/REPORT.md s7, s7.2 | LOW | Provenance engine d93815344bd3 is pre tie-break fix; AGENTS.md s8 requires re-run. Beat only 2/20 random on CAGR. |
| 14 | NSE | triple_moving_average V1 5/15/30 (selected TRAIN max Calmar 0.40) | 1d | TEST 2024-01-01 to 2026-10-01 | -0.36% (zero-cost +0.46%; BH engine 4.47%, EW 8.21%; composite 6.04%) | -0.68 | -17.56% | 21.92 bps (drag 1.95%/yr) | agent_triple_ma/REPORT.md s3b, s3d, s4 | LOW | engine_sha 970713f3eecf is not current 29764f562cd5 (stale per AGENTS.md s7). Lost to 19/20 random seeds. Half-cash book (~44% idle) is the main mechanism. |
| 15 | NSE | multi_factor_strategy V5 (turnover budget 0.35) | 1d | TEST 2024-2026 | 1.79% (budget 1.0: 1.31%) | -0.38 (budget 1.0: -0.33) | not stated | 21.92 bps | agent_multifactor/ENGINE_BUG.md s5 | LOW | Measured on engine md5 24da076e8225..., not mapped to engine_sha. Book invested only 0.628 (open under-investment defect). TRAIN V5 9.56% vs composite 20.29%. Full REPORT.md not in group. |
| 16 | NSE | 38 catalog strategies, one per agent (walk-forward) | 1d | TRAIN 2016-2023, TEST 2024-2026 | all 38 negative; per-strategy table in reports/CATALOG_TRIALS.md (not in group) | - | - | 21.92 bps | NSEALGO.md "Catalog benchmark (a)" | LOW | Run on pre-v4 engine; NSEALGO itself says tied/binary-panel agents need re-validation. Summary claim only. |
| 17 | NSE | catalog full-window sweep, best of 80 (cumulative_delta) vs nsealgo composite vs 6m momentum vs random 50/50 | 1d | full 2008-2026, in-sample | cumulative_delta 15.92%; composite 17.57%; 6m momentum 16.73%; random 15.22% | 0.76; 0.88; 0.80; 0.77 | -17.43%; -18.51%; -20.17%; -17.70% | not stated | NSEALGO.md "Catalog benchmark (b)" (research/benchmark_catalog.py) | LOW | In-sample, not walk-forward; mostly measures momentum (top rows correlation 1.000); pre-v4 engine. |
| 18 | crypto (ETH) | time_series, tuned (period 60, threshold 0.05) on leading 65% of bars, scored on final 35% | 1d | OOS final 35% of ~2y sample (2024-08 to 2026-08; exact dates n/s) | OOS +67.3% (train Sharpe 1.62) | OOS +1.36 | n/s | 5 bps fee + 3 bps slip/side | PROJECT_MEMORY/29 s"time_series walk-forward" | MED | Single split, single asset, one bull regime. Plateau 30-60 robust (Sharpe 1.05-1.28). Row 19 same protocol fails on BTC, so asset-specific. Engine sha not stated. |
| 19 | crypto (BTC) | time_series, same protocol | 1d | same OOS 35% | -6.0% | -0.15 (train 0.96) | n/s | same | PROJECT_MEMORY/29 s"time_series walk-forward" | MED | Negative OOS. Per-asset assignment in row 21 rests on it. |
| 20 | crypto | time_series and dual_ma, full-window in-sample (BTC/ETH) | 1d | 2024-08 to 2026-08 full, in-sample | time_series BTC 83.0% / ETH 367.8%; dual_ma BTC 75.8% / ETH 131.2% | time_series BTC 0.69 / ETH 1.19; dual_ma BTC 0.69 / ETH 0.78 | time_series BTC 32.1% / ETH 25.8%; dual_ma BTC 41.7% / ETH 39.5% | 5 bps fee + 3 bps slip/side; $10k per-bar MTM | PROJECT_MEMORY/29 s"Profitable on BOTH assets" | LOW | In-sample selection across 89 algos. Single bull regime. Not OOS. |
| 21 | crypto | Portfolio B: BTC dual_ma(5,50) + ETH time_series(60,0.05) | 1d | full window, in-sample | +335% | 1.63 | 23.4% | as row 20 | PROJECT_MEMORY/29 s"Updated portfolio recommendation" | LOW | Per-asset assignment chosen from the same full-window table. Caveat in source: single regime, one asset each. |
| 22 | crypto | Portfolio A: BTC dual_ma(5,50) + ETH dual_ma(15,80) | 1d | full window, in-sample | +198% | 1.26 | 22.6% | as row 20 | PROJECT_MEMORY/29 s"Updated portfolio recommendation" | LOW | In-sample. |
| 23 | crypto (BTC) | open_range (single-asset) | 1d | full window, in-sample | 52.3% (6 trades) | 0.54 | 28.1% | as row 20 | PROJECT_MEMORY/29 s"Per-asset profitable" | LOW | Six trades; in-sample. |
| 24 | crypto | catalog long-only flip, 84 strategies | 1d | real data as of 2026-08-09 | 0 of 84 profitable | - | - | n/s | plan.md header and s12 "Prior phase" | LOW | Audit #25: long-only flip semantics invalidate the 0/84 conclusion. Superseded, re-run pending. |
| 25 | NSE | trend_following(5,12) long-only, all 50 Nifty50 names, Rs 10,000 start | 1d | full history, in-sample (window n/s) | CAGR +11.3% (final Rs 175,804) | n/s | -64.8% | "delivery costs" + participation cap 2%/bar, impact to 60 bps at cap (rate n/s) | PROJECT_MEMORY/40_Fun_100Cr.md table | LOW | In-sample, no OOS. Universe includes names the NSEALGO loader excludes. Cost rate unspecified. |
| 26 | NSE | same, Rs 100,000 start | 1d | full history, in-sample | CAGR +7.9% (final Rs 758,235) | n/s | -69.2% | same | PROJECT_MEMORY/40_Fun_100Cr.md table | LOW | As row 25. |
| 27 | NSE | same, Rs 10,000,000 start | 1d | full history, in-sample | CAGR +7.4% (final Rs 66,584,933) | n/s | -72.4% | same | PROJECT_MEMORY/40_Fun_100Cr.md table | LOW | As row 25. Total fees Rs 8.22 cr. |
| 28 | NSE | same, capital written "Rs 100,000,000,000" (= Rs 10,000 crore; file heading says "Rs 100 crore") | 1d | full history, in-sample | CAGR +0.1% (final Rs 102,099,815,066) | n/s | -1.9% | same | PROJECT_MEMORY/40_Fun_100Cr.md table | LOW | Label/heading mismatch. The plan.md claim "Rs 100cr degrades to 3.3%" is not in this table. |
| 29 | NSE | trend_following "walk-forward honest pass" | 1d | WF, windows and params n/s | "trend_following won 46/50 raw; honest WF pass 8/50" | n/s | n/s | n/s | plan.md s12 "Validated edge" | LOW | Pass rule and windows not given. Names listed (TATACONSUM, BEL, TITAN, APOLLOHOSP, TATASTEEL, ULTRACEMCO, CIPLA, ADANIENT) conflict with PASS flags in PROJECT_MEMORY/32 (22/50 and 26/50). |
| 30 | NSE | trend_following per-stock WF, block A (file 32 lines 8-57) | 1d | n/s (header-less file) | per-row return column, e.g. ADANIENT {3,7} 1610.9%; BEL {8,13} 380.0%; SBIN {3,7} 334.7% | cols 5-6 unlabelled | n/s | n/s | PROJECT_MEMORY/32_WF_Validation_Log.md lines 8-57 | LOW | Header-less; PASS rule undocumented; 22/50 flagged PASS. ADANIENT is in loader-excluded set (adanient <1,000 bars), so 1610.9% is suspect. Many fast>=slow pairs ({8,7}). |
| 31 | NSE | trend_following per-stock WF, block B (file 32 lines 58-107) | 1d | n/s (header-less) | e.g. ADANIENT {8,19} 1412.8%; TITAN {3,13} 369.0% | cols 5-6 unlabelled | n/s | n/s | PROJECT_MEMORY/32 lines 58-107 | LOW | As row 30. 26/50 flagged PASS. Block A and B disagree on ADANIENT params and return. |
| 32 | crypto (ETH) | time_series (period 66, thr 0.08) | 1d | n/s (header-less) | 35.6% PASS | 2.64 (col 6) | n/s | n/s | PROJECT_MEMORY/32 line 6 | LOW | Same asset and strategy as row 18 but different params and return (67.3% vs 35.6%). Logs do not reproduce each other. |
| 33 | crypto (ETH) | open_range {period 24} | 4h | n/s (header-less) | 146.4% PASS | 0.51 (col 6) | n/s | n/s | PROJECT_MEMORY/32 line 1 | LOW | Header-less. PASS flag is not return-based: dual_ma BTC 4h {12,80} shows FAIL with +40.3%. |
| 34 | NSE | 89-algo 1h matrix; best listed: bb_squeeze2 / squeeze on ETERNAL | 1h | 1h history from 2024-11-18 (AGENTS.md data reality), ~1.5y; file generated 2026-08-25 | 263.1% (576 trades) | 0.88 | 16.6% | 5 bps fee + 3 bps slip/side (crypto basis) | PROJECT_MEMORY/30_HFT_Matrix_Sweep_nse50_1h_mis.md "ETERNAL 1h" | LOW | Title says BTC/ETH 6 timeframes, body is 50 NSE names at 1h. Intraday is BANNED (GOAL.md, AGENTS.md). Profitable counts 6/90 (NTPC) to 50/90 (JIOFIN, MAXHEALTH). Not OOS. |
| 35 | NSE + crypto | intraday: 240-variant sweep and ~30k backtests (taker and maker both dead) | intraday | n/s | 0 of 240 variants cleared, even vs a perfect-maker cost floor | - | - | n/s | NSEALGO.md Known limitations #9; plan.md "Current phase" | LOW | Count-only claim; no table or window in group. 1m coverage claims conflict (see traps). |
| 36 | crypto/NSE | capacity claim: "Rs 21L sits in sweet spot (~8% CAGR)"; "Rs 100cr degrades to 3.3%" | - | - | ~8% (claimed); 3.3% (claimed) | - | - | - | plan.md s12 "Validated edge" | LOW | Not supported by PROJECT_MEMORY/40: no Rs 21L row, Rs 1 crore gives 7.4%, and the 1e11 row gives +0.1%. |

**Count of rows: 36.**

## 2. Ideas never tested or left unfinished

- dual_momentum (agent): five variants (fast/slow 10/30, 20/60, 50/200, 10/100, 30/120) declared, selection rule set (TRAIN Calmar), no backtest and no REPORT. research/agent_dual_momentum/00_DECLARED_BUDGET.md.
- multi_factor (agent): REPORT.md is referenced but not in group; the hash-pinned authoritative run (final_run.py) has no output here. research/agent_multifactor/ENGINE_BUG.md s7-8.
- ma_cross (agent): only a bug file. controls.py section B (cost decomposition) was never completed; blocked by the float slippage bug. research/agent_ma_cross/BUG_costs_float_slippage.md.
- cross_sectional: inverted signal (buy worst 126d ROC with deep negative deadband) proposed but not run (would be a 6th variant). research/agent_cross_sectional/REPORT.md s10.
- dispersion: rolling 252-day z-score instead of expanding-window z-score; needs its own declared budget. research/agent_dispersion/REPORT.md Verdict.
- ema_cross: EMA trend breadth as continuous exposure overlay via blend_with_cash (corr with forward return -0.128 at 50/200); hypothesis only. research/agent_ema_cross/REPORT.md s8.4, s9.
- ema_cross: REPORT.md ends with empty placeholder sections "## 8 ... _(appended)_" and "## 9 Verdict _(appended)_" duplicating earlier content; file left unfinished. research/agent_ema_cross/REPORT.md tail.
- ensemble: vote breadth as exposure scaler (not name filter); needs a fresh window since TEST is spent. research/agent_ensemble/REPORT.md s10.
- trend_volume: flip the trend leg (close below SMA with abnormal volume) as a mean-reversion variant; needs fresh TRAIN/TEST. research/agent_trendvol/REPORT.md s9.3.
- triple_ma: exclude only the bearish state (mixed state holdable); TRAIN 13.95% vs 7.52%, but never run as a declared variant. research/agent_triple_ma/REPORT.md s4 Q7-Q9, s7.
- multi_factor / triple_ma harness: add diag["invested_fraction"] and budget_binding_frac to run_backtest; fix _project_constraints so the target sums to 1 - cash_buffer. Recommended, not applied (src is read-only for agents). research/agent_multifactor/ENGINE_BUG.md s6; research/agent_triple_ma/REPORT.md s8(a).
- Crypto catalog: re-run catalog and carry validation after the #25 flip fix. plan.md s12 "Next".
- NSE survivorship: needs point-in-time constituent history, which the repo does not have. NSEALGO.md Known limitations #1.
- NSE dividends (TRI) and income tax (LTCG 12.5%, STCG 20%, ~2-4%/yr drag) not modelled. NSEALGO.md limitations #1-2; plan.md s12 "Equity tax engine before real orders".
- NSE data: Kite historical backfill path required before live; recovery script is one-off. NSEALGO.md limitation #8.
- NSE: re-run 8-stock WF shortlist on adjusted data. plan.md s12 "Next" item 2.
- HFT pivot phases 2-5 never completed: fee-survival per TF, maker-fee scenario, WF validation of shortlist, multi-algo portfolio runner, maker-only execution sim. plan.md s0 table ("next/after/then").
- Gate 4 stress suite fails two checks, including the negative control (reports/STRESS_v3.md, not in group). NSEALGO.md s"Costs".
- Per-stock optimizer sweep (84 strategies x 48 stocks, 4,032 pairs; "Target is 4032 lines"): completion and FDR results (analyze.md) not in group, status unknown. RUN.md s2-5.
- 1s klines: storage and lookback evaluation not started. plan.md s0 "Data available".
- Crypto paper gate: compose service kestrel-eth to be added at gate start. PROJECT_MEMORY/29 caveats.
- Intraday market_making and statistical_arbitrage show 0 trades in every file 30 block; never signalled (unwired). PROJECT_MEMORY/30.
- funding_arbitrage (1h) errors out in matrix sweep ("not enough values to unpack"). PROJECT_MEMORY/30 Errors.
- Live Kite trading awaits owner API key. plan.md s12 "Next" item 1.

## 3. Known bugs / traps (deduplicated)

Engine and harness (NSE):
- Half-cost charging (cost applied per one-way turnover; ratio 0.500000). CRITICAL. FIXED in engine 29764f562cd5. NSEALGO.md "Four engine bugs" #1.
- Residual-weight dilution in apply_turnover_budget (59% of sparse book stale). HIGH. FIXED (exit-first). NSEALGO.md #2; triple_ma REPORT header.
- Sector-cap redistribution without re-cap (25.66% single name vs 12% cap; worst 10.80% after fix). HIGH. FIXED. NSEALGO.md #3.
- Dead residual weights (48 names vs max_positions 30). HIGH. Claimed FIXED (NSEALGO #4), but agent reports still show avg 26-29 names and call it designed (cross s6, ema s7, ensemble s6). Status UNCLEAR.
- Alphabetical tie-break (argsort kind="stable" on alphabetical columns); binary 0/1 masks give a frozen book with 0.0% turnover. CRITICAL. FIXED (blake2b) in 29764f562cd5. NSEALGO #5; AGENTS.md s8. Results from d93815344bd3 or earlier must be re-run (trend_volume uses d93815344bd3; triple_ma uses 970713f3eecf, not current).
- Under-investment: target averages 0.8345 not 0.90 (_project_constraints leaves unplaceable mass as cash; 0.216 on 2026-10-01); _thin zeroes excess weight rather than redistributing; realised invested 0.5954 vs 0.90 configured. OPEN. multi_factor ENGINE_BUG s3, s6; survives the concurrent rewrite.
- Turnover budget 0.35 is inconsistent with 22-name monthly rotation (~0.90 demanded); binds on 85% of rebalances. OPEN (config). ENGINE_BUG s3a.
- run_backtest reports no invested fraction; avg_names reads like a position count; a 44%-idle book looks normal. OPEN. triple_ma s8(a); ENGINE_BUG s4.
- run_backtest drops the first rebalance date (rb = rb[1:]), leaving ~21 TEST bars flat. Silent; conservative for CAGR. OPEN. ema_cross s7.2 / 5.1.
- Warmup convention on sliced panels moves diagnostics by 0.6-2.3 pp; diagnostics must reproduce headline numbers. triple_ma s8(b).
- CostModel.all_in_round_trip_bps raises TypeError for float slippage_bps (costs.py:230); int 0 workaround. OPEN. ma_cross BUG file.
- load_universe pivots onto union index (loader.py:250-252): spurious 2010-02-06 (Saturday) hole in 39/48 symbols plus isolated holes; poisons rolling/ewm built on the panel. HIGH. OPEN in loader; ensemble repaired locally with ffill (45 interior NaNs). ensemble BUG 1.
- Dead NaN guard at ensemble_signals_strategy.py:31-32; warmup leg votes -1 not 0. LOW. ensemble BUG 2.
- Catalog dispersion z-score uses a.std() over the whole array, so it is expanding and the gate is vacuous. OPEN (catalog). dispersion s1, Verdict.
- trend_volume volume average includes today's volume (self-referential threshold). Catalog quirk. trend_vol s4.
- indicators.hull() had its two WMA terms swapped. FIXED. NSEALGO.md s"(c)".
- Crypto catalog long-only flip semantics (#25) invalidate the 0/84 result. OPEN. plan.md header.

Data (NSE):
- Survivorship: universe is today's NIFTY-50 backfilled. NSEALGO limitation #1 measures ~7.29 pp/yr (v1 window); task context gives 1.6-7.2 pp/yr. Cannot be corrected locally. OPEN.
- Dividends absent (price return; ~1.15%/yr). OPEN. NSEALGO #1.
- Cost stack understated 1.469x (true RT 32.32 bp vs 21.92 charged). OPEN. Task context; NOT in group files. NSEALGO's own cost section also says earlier cost drag was "understated by ~2x" and reports 3.11 -> 3.03 -> 6.17%/yr, so the cost history is internally inconsistent.
- open column corrupt (wrong on 90.81% of days; outside true range on 20.12%). open_range_breakout, gap filters, overnight fills invalid. Donchian on high/low is not impaired (-0.08%). OPEN. NSEALGO #6.
- 15m is a bit-exact resample of 5m (100.00% OHLC match); "5m corroborates 15m" is circular. NSEALGO #10.
- Intraday: 1m coverage conflicts: NSEALGO "1m data is 6 days"; AGENTS.md "~1,800 bars, ~30 days"; plan.md crypto "1m (120d)". UNRESOLVED.
- Start date conflicts: AGENTS.md validated substrate "2002, 5,997 bars" vs NSEALGO 2008-01-01, 4,625 bars after cleaning (C1 drops pre-2008 vendor artifacts).
- Universe mismatch: loader excludes adanient and jiofin (and tmpv per AGENTS.md); plan.md basket says "all 50 Nifty50"; file 32 includes ADANIENT, JIOFIN, TMPV. ADANIENT PASS at 1610.9% and 1412.8% comes from an excluded symbol. Suspicious.
- Demerger artifacts at the TRAIN/TEST boundary (HDFCBANK to HDFCLIFE and SBILIFE, 2023-24); coalindia has 701 missing mid-series bars. ema s4.
- TRENT bonus issue created a phantom crash (task context; NOT in group files; AGENTS.md C10 rescaling is the in-repo fix).
- Crypto: earlier backtest used 6x accidental leverage (task context; NOT in group files). Carry accounting re-derived 2026-08-09 (task context; no numbers in group).

Cross-report comparability:
- Composite TEST CAGR differs across reports for the same window: 1.99% (cross_sectional), 0.71% (trend_volume), 6.04% (triple_ma), 6.55% (ema_cross, ensemble, dispersion). Buy-and-hold TEST: 8.09%, 8.16%, 8.18%, 8.21%. Composite TRAIN and BH TRAIN also differ (BH TRAIN 18.38, 21.24, 21.46, 22.19). Engines differ; cross-report numbers are not comparable without engine_sha.
- Engine_sha missing: ema_cross, ensemble, dispersion, cross_sectional, multi_factor (md5 only). AGENTS.md s7 says quote only with sha.
- TEST not pristine: dispersion ran all 5 variants on TEST post-hoc (D1); cross_sectional's TEST was first run by an interrupted prior run; NSEALGO headline moved four times across OOS re-reads (27 extra days moved Sharpe 0.66 to 0.44).
- ema_cross s7c "two independent harnesses converging" is not independent: ema_cross and dual_moving_average are the same function at the selected spans (identical numbers).
- Small TEST sample: 685 bars (2.75y). Dispersion bootstrap CI on gap spans zero.
- Name collision: kestrel trend_following is EMA+ADX+ATR (doc/strategies.md); NSE "trend_following(5,12)" in plan.md and file 32 uses fast/slow params on a different definition. Check which implementation a number used.
- file 32 is header-less; PASS rule undocumented; PASS counts 22/50 and 26/50 vs plan.md "honest pass 8/50". PASS is not return-based (dual_ma BTC 4h FAIL at +40.3%).
- file 32 contains many fast>=slow pairs (e.g. {8,7}, {6,7}) as selected rows. Likely grid or semantics error; not checked.
- file 30 title (BTC/ETH, 6 timeframes) does not match its body (50 NSE names, 1h). Crypto cost basis applied to NSE.
- file 40: row labelled Rs 100,000,000,000 is Rs 10,000 crore while the heading says Rs 100 crore. Cost rate unspecified. plan.md figures (Rs 21L ~8%, Rs 100cr 3.3%) do not appear in file 40.
- Doc staleness: 01_System_Architecture.md header says Rust workspace is a 1-member core stub, body says 7 crates. 20_Assumptions.md AV-7 says cargo build fails; plan.md says resolved 2026-08-04.
- NSEALGO.md internal: "Four engine bugs" heading vs five in the table; cleaning rules "C1-C8" in one place vs C1-C10 in AGENTS.md; "until 2026-10-09" vs "before 2026-10-12" as the cutoff.

## 4. Strategies that failed but might work in a different regime or market

- cross_sectional (NSE): 1-month reversal is real on NSE. Short leg earned +23.93%/yr (TRAIN) and +14.38% (TEST) vs long leg +21.67% and +7.57%. Usable only with shorting (F&O or futures); delivery account forbids it (GOAL.md s3.1). reports/REPORT s9.1.
- ensemble and ema_cross (NSE): trend breadth as an exposure overlay, not a name filter. TRAIN quintiles of forward market return Q1 +1.28% to Q5 +2.20%; corr(breadth, forward return) -0.128 at 50/200. Only tested as a selector, which fails. ensemble s9.4; ema s8.4.
- time_series (crypto): fails on BTC (OOS -0.15, -6.0%), passes on ETH (OOS +1.36, +67.3%). Asset-specific; a different asset set or regime could flip it. PROJECT_MEMORY/29.
- Crypto catalog (84 strategies): 0/84 result is invalidated by the long-only flip defect (#25). May look different once flip semantics are fixed. plan.md.
- Momentum family (NSE, TEST 2024-2026): the whole family lost to buy-and-hold on TEST (BH +8.09 to +8.21%), and trend_volume reads the TEST tape as bad for momentum. TRAIN 2016-2023 composite 21.30% vs BH 18.38%. Regime-dependent per the reports, but no regime test was run.
- dispersion (NSE): gate is vacuous because of the expanding z-score. A rolling 252-day z-score could be a distinct signal. Not tested. dispersion Verdict.
- trend_volume (NSE): volume leg is decorative, trend leg is anti-momentum at 1 month. Mean-reversion flip on abnormal volume is untested. trend_vol s9.3.
- triple_ma (NSE): bearish-only exclusion recovers TRAIN CAGR to 13.95% but still below buy-and-hold (21.24%) and pure momentum (17.56%). Not a deployable fix on its own. triple_ma s7.
- multi_factor (NSE): the under-investment defect costs 4.16 pp TRAIN CAGR at V5 (9.56% to 13.72%), but fixing it does not help TEST (1.79% at 0.35; 1.31% at 1.0). Defect is real, OOS verdict is not rescued.
- Intraday (NSE and crypto): all TFs reported dead (adverse selection, taker and maker). Maker-only execution sim not yet built, so the maker case is unverified. plan.md s0 constraints.
