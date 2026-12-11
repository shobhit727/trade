# group4 ledger: results, ideas, bugs, regime notes

Source files: the 22 paths in research/money_v1/ledger/group4.txt (all read in full).

Credibility legend (operational, applied per row):
- HIGH: none qualifies. No NSE result uses corrected costs (see bug B2).
- MED: OOS window, engine 29764f562cd5 (post tie-break fix, per CONTROL_DIAGNOSTIC_v2.md), costs flagged as understated.
- LOW: in-sample only, or engine SHA not recorded / not 29764f562cd5 (stale per AGENTS.md rule 7), or superseded, or artefact.

Costs column: NSE rows use run_backtest all-in 21.92 bp round trip (11.92 statutory + 2x5 bp slip), which INSTRUMENT_COSTS.md §3/§6 says is understated (true delivery all-in 32.34 bp; file states the factor as 1.475x, the brief says 1.469x; file value used).

## 1. Results / strategy claims

| # | market | strategy | tf | window | return (CAGR/total) | Sharpe | MaxDD | costs | source | cred | why |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | NSE | production trend composite (nsealgo) | 1d | OOS 2014-11-26→2026-10-01 (2928 obs, 6 folds) | 9.71% net; gross 11.82% | 0.34 | -14.92% | 21.92bp | reports/CONTROL_DIAGNOSTIC.md header, §H1 | LOW | engine d93815344bd3 (pre tie-break fix); superseded by row 2 |
| 2 | NSE | production trend composite | 1d | OOS 2014-11-26→2026-10-01 | 9.52% net; gross 11.43% | 0.32 | -14.92% | 21.92bp | reports/CONTROL_DIAGNOSTIC_v2.md §0, §2.1, §4 | MED | engine 29764f562cd5; gross sits at 29th pct of random null (median-ish); selection term -0.40pp; no edge vs null |
| 3 | NSE | reversal control composite | 1d | OOS 2014-11-26→2026-10-01 | 10.05% net | 0.37 | -25.05% | 21.92bp | CONTROL_DIAGNOSTIC_v2.md §5, §8 | MED | negative control; H4 bootstrap dCAGR CI [-4.23pp,+3.20pp], paired p=0.78: indistinguishable from production |
| 4 | NSE | random-weight null (100 books, i.i.d. U(0,1) scores) | 1d | OOS 2014-11-26→2026-10-01 | mean 8.59% (min 7.03%, max 10.23%) | mean 0.24 | mean -19.34% | 21.92bp | CONTROL_DIAGNOSTIC_v2.md §1, §4 | MED | 100/100 profitable; re-ran bit-identical under tie-break fix; beta floor |
| 5 | NSE | production scrambled null (scramble_c, 60 books) | 1d | OOS same | mean 9.36% (sd 0.82pp) | mean 0.30 | n/a | 21.92bp | CONTROL_DIAGNOSTIC_v2.md §9 | MED | production at 57th pct CAGR / 58th pct Sharpe; turnover of null 11.8% lower (cuts against production) |
| 6 | NSE | production, fixed cells (cell_A n22/lb126/thr0.35; cell_B n15/lb126/thr0.0) | 1d | OOS same, cells chosen after viewing | cell_A 10.99%; cell_B 9.23% | 0.44 / 0.30 | n/a | 21.92bp | CONTROL_DIAGNOSTIC_v2.md §8 | LOW | cells picked post hoc on OOS window; report calls them not deployable |
| 7 | NSE | absolute_momentum (V4 p252 TRAIN-selected) | 1d | TEST 2024-01-01→2026-10-01 (685 bars) | 8.37% (B&H 8.16%) | 0.20 | -16.18% | 21.9bp (report: 11.9 stat + 10 slip) | research/agent_absolute_momentum/REPORT.md §2, §3, §7 | LOW | no engine SHA; run 2026-10-07, before 2026-10-12 fix banner so likely pre-fix; gate contributes -0.44pp/yr; fails GOAL gates 1 and 2. TRAIN V4 20.16%/0.88/-34.57% |
| 8 | NSE | anchored_vwap V1 (p50, 2% band, 6m-momentum score) | 1d | TEST 2024-01-01→2026-10-01 (662 bars) | 7.75% (gross 8.72%; B&H 7.44%) | 0.17 | -10.75% | 21.92bp | research/agent_anchored_vwap/REPORT.md §Step 3, §9 | LOW | no SHA; arithmetic excess +0.06%/yr; cash-matched t=+0.60; loses to composite 8.12%; random 92.5th pct; TRAIN -8.04%/yr t=-3.64; all 5 variants printed on TEST |
| 9 | NSE | correlation_gate V2 (period 10, thr 0.01; actually SMA+ROC crossover) | 1d | TEST 2024-01-01→2026-10-01 | 3.53% (B&H net 9.76%, 22-name) | -0.20 | -13.72% | 21.92bp | research/agent_correlation_gate/REPORT.md §5.2, §5.3 | LOW | no SHA; TRAIN 16.12%/0.83/-13.93% collapsed; loses to random mask 10/10; avg 28.84 names; TEST read twice |
| 10 | NSE | cumulative_delta V3 (window 60, delta rank; frozen) | 1d | TEST 2024-01-01→2026-10-01 (685) | 0.34% (B&H 8.16%) | -0.40 | -19.25% | 21.92bp | research/agent_cumulative_delta/REPORT.md §8–§10 | LOW | no SHA; validate harness reproduces 10.97% (earlier engine state per AGENTS.md chain); TRAIN 18.94%/0.81/-34.33%; TRAIN-best ranked last on TEST; inherited TEST observation (1/20 Sharpe) |
| 11 | NSE | macd_strategy V3 (fast5/slow20/sig9, TRAIN Calmar) | 1d | TEST 2024-01-01→2026-10-01 | 4.07% (B&H 8.18%); post-hoc V1 12/26/9 6.18% | -0.21 (V1 0.00) | -11.38% (V1 -11.88%) | 21.92bp | research/agent_macd/REPORT.md §4, §5, §9 | LOW | engine 3ceaee89028c72ed ≠ 29764f562cd5; mid-run engine rewrite flipped TRAIN selection V2→V3; header says "NO", §9 says "Yes — but barely" |
| 12 | NSE | regression_strategy (price vs SMA, V4 p50 momrank, TRAIN-selected) | 1d | TEST 2024-01-01→2026-10-01 (684 bars) | 0.35% (B&H 8.18%) | -0.43 | -22.27% | 21.92bp (zero-cost 1.11%) | research/agent_regression/REPORT.md §5.7–§5.9 | LOW | engine d93815344bd3 (pre-fix); TRAIN 13.48%/0.60/-18.36% beat random 10/10, TEST lost to random 10/10 |
| 13 | NSE | trend_momentum V3 (SMA 50/200 + ROC60 gate, 126d rank) | 1d | TEST 2024-01-01→2026-10-01 | -0.27% (B&H 8.18%; zero-cost +0.41%) | -0.44 | -22.58% | 21.92bp | research/agent_trendmom/REPORT.md §4, §5 | LOW | engine fingerprint 6dbee619… (not nsealgo SHA format), file rewritten twice 2026-10-09 mid-run; random 0/20 |
| 14 | NSE | cross_sectional (ROC20 per-symbol gate), signal diagnostic | 21d fwd | TRAIN 2016–2023; TEST 2024–2026 | long-minus-short spread -2.26pp/yr (TRAIN), -6.82pp/yr (TEST); long ann. TEST +7.57% vs short +14.38% | n/a | n/a | n/a | research/agent_cross_sectional/BUGS.md B4 | LOW | diagnostic only; rank IC -0.0331 (t -8.16) TRAIN, -0.0193 (t -2.17) TEST; REPORT.md §8 not in group |
| 15 | NSE | inverted signals (trade opposite side): williams_r, rsi, bollinger, ma_cross, 10 names | 1d | TEST 2024-01-01→2026-10-01 | williams_r normal +3.22% vs inverted -3.73%; rsi -1.19% vs -3.03%; bollinger +0.16% vs -1.39%; ma_cross -3.88% vs -3.72% | n/a | n/a | "same cost stack" (rate not stated) | reports/PERSTOCK_INVERSION_TEST.md | LOW | 10 stocks, default configs, no SHA; corrects earlier TRAIN-based "shorting" claim |
| 16 | NSE | per-stock day-selection gross edge (cited) | intraday | n/a | 24 bp/yr gross median | n/a | n/a | n/a | reports/INSTRUMENT_COSTS.md §2 (cites PERSTOCK_EDGE_VS_COST.md, not in group) | LOW | cited figure only; source not read |
| 17 | NSE | cost-model conclusion: round trips/yr affordable on 24bp edge (ETF 3.12, delivery 0.74, futures 0.51) | n/a | n/a | delivery 32.34bp RT; ETF 6.42bp; futures 7.88bp | n/a | n/a | rate card per INSTRUMENT_COSTS §1 | reports/INSTRUMENT_COSTS.md §0, §2, §6 | MED | arithmetic reproduces published itemisation within 1%; ETF stamp duty and ETP txn charge UNVERIFIED; 1.5 bp/RT swing if ETF stamp nil |
| 18 | NSE | intraday H1 power-hour (long-only, enter 14:00, exit last 15m bar) | 15m | ~60 sessions, 49 stocks (Yahoo 15m) | +8.0 bp/trade net (best of 4 variants; +4.5 to +8.0); 149 trades; win 54.4%; top stock 6% | n/a | n/a | MIS 2+1 bp/side = 6 bp RT assumed | PROJECT_MEMORY/43_NSE_Intraday_Research.md Results, Round 2 verdict | LOW | variants chosen in-sample on same 60 days; intraday banned by AGENTS.md/GOAL.md; non-audited cost stack; months 1/3–2/3 positive; 30-session paper test not done |
| 19 | NSE | intraday H2 xsec_mom top5 long | 15m | ~60 sessions | mean +1.08 bp, median -2.86 bp; 205 trades | n/a | n/a | 6 bp | PROJECT_MEMORY/43 Results | LOW | not positive on median; top10 variant -3.30 bp |
| 20 | NSE | intraday H5 morning continuation 09:30→12:00 / 14:00 | 15m | ~60 sessions | -9.28 bp/trade; 950 trades | n/a | n/a | 6 bp | PROJECT_MEMORY/43 Round 2 | LOW | killed in-file; "day1up" variants show 0 trades |
| 21 | NSE | 89-algo catalog sweep, per-stock 15m (aggregate) | 15m | ~7 weeks (2026-08-18→2026-10-06 per AGENTS.md data note) | "profitable" counts 5–45 per stock; listed rows 0–26% | varies | varies | 5 bp fee + 3 bp slip per side, $10k (crypto-style, not Indian stack) | PROJECT_MEMORY/30_HFT_Matrix_Sweep_nse50_15m.md (all sections) | LOW | file header says BTC/ETH but content is NSE; rows with 0 trades show returns; "profitable" definition unclear |
| 22 | NSE | TCS ma_cross (15m, top row) | 15m | as row 21 | 25.5%; Sharpe 0.65; MaxDD 4.6%; 24 trades | 0.65 | -4.6% | crypto-style 16 bp RT | 30_HFT_Matrix_Sweep_nse50_15m.md TCS | LOW | in-sample, 24 trades, cost stack wrong for NSE |
| 23 | NSE | TATACONSUM gaussian (15m) | 15m | as row 21 | 19.4%; Sharpe 0.69; MaxDD 2.9%; 53 trades | 0.69 | -2.9% | crypto-style | same file TATACONSUM | LOW | in-sample; same caveats |
| 24 | NSE | JIOFIN funding_basis (15m) | 15m | as row 21 | 21.6%; Sharpe 0.49; MaxDD 5.1%; 90 trades | 0.49 | -5.1% | crypto-style | same file JIOFIN | LOW | in-sample; same caveats; identical to linear_reg_channel/meta/regression rows (duplicates) |
| 25 | BTC | dual_momentum (1d) | 1d | full history, window not stated | +366.2% total | 0.59 | -75.3% | 5 bp fee + 3 bp slip/side | PROJECT_MEMORY/30_HFT_Matrix_Sweep.md BTCUSDT 1d | LOW | no WF; no bankruptcy guard (#55); CODEBASE #20/#32/#39 open (Sharpe/DD unreliable); 59 trades |
| 26 | ETH | absolute_momentum (1d) | 1d | window not stated | +1689.1% total | 0.81 | -67.5% | same | 30_HFT_Matrix_Sweep.md ETHUSDT 1d | LOW | same caveats; 137 trades |
| 27 | ETH | open_range (4h) — morning report "sweet spot" | 4h | window not stated | +288.2% total | 0.24 | -54.8% | same | 30_HFT_Matrix_Sweep.md ETHUSDT 4h; 33_Morning_Report §2–§3 | LOW | 78 trades; WF validation recommended but not done |
| 28 | BTC | volume_spike (4h) | 4h | window not stated | +183.7% total with 0 trades | 0.18 | -53.5% | same | 30_HFT_Matrix_Sweep.md BTCUSDT 4h | LOW | ARTEFACT: positive return with zero trades |
| 29 | crypto | "taker-fee intraday annihilated" claim | 1m–1h | matrix 2026-08-24 | 1m/5m/15m/1h profitable 1–4 of 89 per symbol; runs to -14,360% | n/a | n/a | 5 bp fee + 3 bp slip/side | 33_Morning_Report_2026-08-23.md §2–§3 | LOW | direction plausible but magnitudes invalid without bankruptcy floor; matrix header claims per-bar MTM while CODEBASE #32 lists "no per-bar MTM" as open |

## 2. Ideas never tested or left unfinished

- regression: OLS slope of log(close) on time as the intended "linear regression" signal; never implemented (code is an SMA filter). Source: research/agent_regression/REPORT.md §1, §7.
- regression: retire slot vs re-specify. Source: same §7.
- absolute_momentum: index-level absolute momentum gate via nsealgo.factors.regime.exposure_series, needs own budget and TRAIN/TEST. Source: research/agent_absolute_momentum/REPORT.md §8.
- anchored_vwap: fix apply_turnover_budget stale residuals (owner decision), then re-run whole catalog. Source: research/agent_anchored_vwap/REPORT.md §9, Step 0.
- correlation_gate: hold flagged names equal-weight capped at n_positions (no ROC rank); if still below random mask, retire entry. Source: research/agent_correlation_gate/REPORT.md §7.
- cumulative_delta: divergence form CMF(5) − CMF(60) (traded-value normalised). Source: research/agent_cumulative_delta/REPORT.md §12.
- macd: MACD(12,26,9) as market-level regime overlay on the composite book (drawdown control claimed). Source: research/agent_macd/REPORT.md §9.
- trend_momentum: breadth-based exposure sizing, inverse direction (breadth was anti-predictive on TRAIN); needs fresh split. Source: research/agent_trendmom/REPORT.md §5(d), §6.
- control: matched control scramble (reversal weights then scrambled) not run; production-vs-control question covered only by H2/H4. Source: CONTROL_DIAGNOSTIC_v2.md §9 note.
- control: use a signal-scrambled null as the success bar for any future candidate (recommended, not built). Source: CONTROL_DIAGNOSTIC_v2.md §11.
- cross_sectional: REPORT.md §8 referenced but not in group; BUGS B1 suggested fix (all-NaN score row liquidating book) not applied. Source: research/agent_cross_sectional/BUGS.md B1.
- cmf: sign-flipped and window variants declared (V1–V5), TRAIN IC -0.0151 (10d, t -3.65) and -0.0202 (20d, t -5.04); no results in this file. Source: research/agent_cmf/BUDGET.md.
- bollinger_bands: V1–V5 budget incl. Bollinger+6m momentum hybrid; no results in file. Source: research/agent_bollinger_bands/DECLARED_BUDGET.md.
- distance_ma: V1–V5 budget and controls; pre-registered prior "all underperform B&H OOS"; no results in file. Source: research/agent_distance_ma/DECLARED_BUDGET.md.
- PERSTOCK inversion: full inverted sweep (~35 min) judged not worth running before cost gap is addressed; not run. Source: reports/PERSTOCK_INVERSION_TEST.md Scope.
- Intraday H1: 30+ sessions live paper validation and a second 14:00 basket process; not built. Source: PROJECT_MEMORY/43 Proposed next step.
- Crypto 4h survivors (open_range, macd, funding_trend): walk-forward via tools/wf_validate.py not done. Source: 33_Morning_Report §5.2.
- Crypto maker-fill simulation (resting-limit fills, queue position, adverse selection) and 5m/15m re-run under maker costs: not built. Source: 33_Morning_Report §3, §5.3.
- Bankruptcy guard (#55): not implemented; blocks honest retests. Source: 33_Morning_Report §4, §5.1.
- Catalog de-duplication/fix (#54, 17 algos incl. dema/hull/kama/tema EMA stubs): open. Source: 33_Morning_Report §4.
- ETF path: re-measure signal at quarterly horizon (3.12 RT/yr break-even); futures long/short experiment at +1.5 bp RT; ETF stamp duty and ETP transaction charge UNVERIFIED (1.5 bp/RT swing). Source: reports/INSTRUMENT_COSTS.md §4, §5, §7.
- Survivorship-bias correction (today's NIFTY-50 backfilled); disclosed in every report, never corrected in these results. Source: all NSE reports; AGENTS.md mentions a PIT membership dataset (not in group files).
- RENAME_MAPPING.md is a plan; no evidence in group files that renames were executed; reports use both old and new names. Source: RENAME_MAPPING.md.

## 3. Known bugs / traps (deduplicated)

- B1 Alphabetical tie-break: np.argsort(-score, kind="stable") broke ties by column order; replaced by blake2b key + np.lexsort at 29764f562cd5. All results before d93815344bd3 (and anything on a tied/binary panel) must be re-run. Sources: CONTROL_DIAGNOSTIC.md banner; CONTROL_DIAGNOSTIC_v2.md §0–§1; AGENTS.md rule 8; regression F2 (0/1-mask "random" books became alphabetical books; fixed with second uniform).
- B2 Cost understated: config.STATUTORY_BPS = 11.92 is bps-of-turnover consumed as bps-of-notional (research/optimize/config.py:41); true delivery all-in 32.34 bp (statutory 22.34 + 10 slip), file factor 1.475x (brief says 1.469x). Every NSE result in group4 uses 21.92 bp. Correcting it worsens every sweep. Sources: reports/INSTRUMENT_COSTS.md §0, §3, §6; CONTROL_DIAGNOSTIC_v2.md §0 still 21.92 bp.
- B2b STT on delivery is two-sided since Oct 2024; a one-sided model understates delivery ~2x. Source: INSTRUMENT_COSTS.md §1.1.
- B2c PERSTOCK_EDGE_VS_COST line "12 switches/yr ⇒ 131 bp/yr" is inconsistent with 21.92 bp/RT (12×21.92 = 263). Source: INSTRUMENT_COSTS.md §6.
- B3 Stale residual weights in apply_turnover_budget: ineligible names decay geometrically instead of exiting; anchored_vwap measured 44.8% (TRAIN) / 47.2% (TEST) of deployed weight stale; mean deployed 0.670 vs 0.90 target. Affects every minority-flag signal. Fix status not stated in group files. Source: agent_anchored_vwap/REPORT.md Step 3 bug box, §10.
- B4 Under-filled books: trend_momentum flagged <22 names on ~half of rebalances; correlation_gate saturated at max_names=30 on 2619/2660 bars. Source: agent_trendmom §5(e); agent_correlation_gate §4.3.
- B5 Engine rewritten mid-run by concurrent edits: MACD V1 TEST CAGR 7.40% vs 6.06% across reruns; TRAIN selection flipped V2→V3. trendmom: file rewritten twice on 2026-10-09 (14:05, 14:11). Source: agent_macd §10; agent_trendmom header. Also cointegration_strategy.py IndentationError mid-write (agent_macd §10).
- B6 Negative equity / bankruptcy: crypto matrix returns of -14,360% to -35,632% (no floor, #55). Source: 30_HFT_Matrix_Sweep.md; 33_Morning §3.
- B7 Zero-trade rows with positive returns (accounting artefact): NSE 15m volume_spike BAJAJ-AUTO +22.2%, TITAN +18.2%, ETERNAL +26.4%, INFY +9.3%, TECHM +9.6%, ICICI n/a; mfi AXISBANK +10.2%, HDFCBANK +8.4%, DRREDDY +13.8%, MAXHEALTH +13.9%, TRENT +11.0%, TMPV +9.3%; crypto BTC 4h volume_spike +183.7%, ETH 4h volume_spike +33.6%; BTC 1h mfi -16.8% with 0 trades. Source: 30_HFT_Matrix_Sweep*.md. Check equity accounting before any of these are read.
- B8 Duplicate / alias rows inflate "profitable" counts: dema=hull=kama=tema on every crypto TF and NSE; bb_squeeze2=squeeze; linear_reg_channel=meta=regression=funding_basis; macd=macd_momentum; roll_cross=ma_cross; cointegration=spot_futures. Source: 30_HFT_Matrix_Sweep*.md; 33_Morning §4 (#54).
- B9 Misnamed catalog strategies: correlation_gate has no correlation (SMA+ROC crossover); regression_strategy is SMA filter not regression (F1); cross_sectional is per-symbol time-series gate; macd "signal" is SMA not EMA; warmup() off by one (correlation_gate, cross_sectional, macd short by 9 bars). Sources: agent_correlation_gate §6.1, §6.3; agent_regression §1; agent_macd §1, §11; agent_cross_sectional B4.
- B10 "Random" controls that are not random: 0/1 masks with stable argsort pick alphabetically-first names (regression F2). Source: agent_regression §5.3.
- B11 Controls script hardcodes TRAIN for TEST stage (controls.py), giving byte-identical numbers; grep other agent dirs. Source: agent_regression F5.
- B12 Buy-and-hold double-charged (full 21.92 bp for one-way deploy) and turnover 2x too high; fixed; benchmark 8.16→8.21%. Source: agent_cross_sectional B2.
- B13 Tie-break rule documented backwards (MaxDD "lower"). Doc only. Source: agent_cross_sectional B3.
- B14 Harness traps found in agent scratch work: slice-then-shift (TEST rank mismatches 165 false); turnover differenced after window slice (drops one rebalance); pandas Series.ne NaN≠NaN (false mismatches); np.allclose without equal_nan; audit that checked the wrong function. Sources: agent_correlation_gate §6.2; agent_anchored_vwap Step 0, §10.
- B15 Protocol contamination: TEST observed more than once or across family: cumulative_delta inherited TEST coin-flip result (1/20 Sharpe) from 04_sanity.py:92; correlation_gate re-ran TEST and had prior test_output.txt; anchored_vwap printed all 5 variants on TEST; regression pooled 2008–2026 diagnostic included TEST bars; macd post-hoc variant table. Sources: each REPORT, respective section.
- B16 Warm-up: MACD TEST first 21 sessions held zero names (inverse-vol min_periods=20). Source: agent_macd §6.
- B17 Report self-contradiction: agent_macd header "NO — not a pass" vs §9 "Yes — but barely"; read §9 numbers, not the verdict line.
- B18 Cost-driver inconsistency: regression engine cost_drag_annual 2.78%/y linear vs 0.85pp CAGR; compare CAGR differences only. Source: agent_regression §5.4, F3.
- B19 Crypto kestrel open issues in CODEBASE.md §12 and Known Issues: #20/#32/#39 backtest Sharpe/DD unreliable (wall-clock stamps, no per-bar MTM, Sortino formula); #25 catalog strategies effectively long-only (flip closes, never reverse); #21/#27 ML label leakage; #40 Sortino/DD formula; #41 NaN passes risk limits; #42 dead Rust backtest modules; #22 Docker prod image cannot start; #49 correlation limit dead; #52 env vars unread. Any crypto backtest before these fixes is LOW.
- B20 Doc drift: CODEBASE says Python 3.14+ and 84 strategies; AGENTS says Python ≥3.13 and ~90; 02_Module_Index says crates/ has only kestrel-core Cargo.toml while CODEBASE says 7 real crates. Sources: CODEBASE.md §Overview, §12; 02_Module_Index.md.
- B21 NSE intraday data/cost: Yahoo 15m (~60 sessions) not the audited data path; MIS 6 bp assumed; intraday banned by AGENTS/GOAL. Source: 43_NSE_Intraday_Research.md Caveats.
- B22 Survivorship bias (today's NIFTY-50 backfilled) in all NSE results; per task context inflation 1.6–7.2 pp/yr (not in group files); trendmom cites ~7.3%/yr from GOAL.md §11.1.
- B23 Not found in group4 files (per task context only, unverified here): 6x accidental leverage in an earlier crypto backtest; carry accounting re-derived 2026-08-09; TRENT bonus issue creating a phantom crash; pre-fix NSE bugs "portfolio-limit breaches" and "residual-weight dilution" (only the dilution analogue is documented, B3). 02_Module_Index mentions carry.py added 2026-08-09 only.
- B24 Gate status "day 2/60, zero fills" for paper gate bots: not a result. Source: 33_Morning §4.

## 4. Strategies that failed but might work in a different regime or market

- absolute_momentum: market-level (index) absolute-momentum gate, which the report says preserves the crypto thesis where the name-level gate failed. Source: agent_absolute_momentum §8.
- MACD (12,26,9): as a regime/drawdown overlay on the composite book; MACD-gated momentum 4.07%/-11.38% vs momentum-only 1.58%/-18.82% on TEST (one window). Source: agent_macd §9, §11.
- reversal_20d single leg: 11.47% / Sharpe 0.49 / MaxDD -24.50% (v2), above max of 100 random books (10.23%), but not separated from scrambled null; never tested as standalone candidate. Source: CONTROL_DIAGNOSTIC_v2.md §5.
- Cross-sectional 20d ROC: negative momentum IC on NIFTY 1-month horizon (reversal, not momentum); long-only book is structurally on the losing side. Possible use as reversal-construction in a different universe; not tested. Source: agent_cross_sectional B4.
- Price-vs-SMA filters: F4 says price>SMA(n) is significantly negative (t -5 to -19) on NIFTY 2016–2026, so the sign may be inverted on other universes; untested. Source: agent_regression §5.5, §5.10, F4.
- CMF: TRAIN IC negative at 10d and 20d (sign-flip motivated); tested only as declared budget. Source: agent_cmf/BUDGET.md.
- Inverted williams_r/rsi/bollinger: failed on NSE daily 2024–26, not tested on other markets. Source: PERSTOCK_INVERSION_TEST.md.
- Crypto 1d momentum (dual_momentum, absolute_momentum, time_series) shows positive returns on BTC/ETH 1d but is LOW credibility; only candidate for crypto walk-forward, not NSE. Source: 30_HFT_Matrix_Sweep.md 1d tables.
- Crypto intraday at maker pricing: morning report estimates 43–73 algos per short TF flip positive, flagged unreliable until bankruptcy guard and maker-fill sim exist. Source: 33_Morning §3.
- Intraday NSE H1 power-hour: positive in-sample, unvalidated; not a failure but a candidate needing live paper (30+ sessions). Source: 43_NSE_Intraday_Research.md.
- Quarterly-horizon ETF: 3.12 round trips/yr is the break-even on 24 bp edge; signal not re-measured at that horizon. Source: INSTRUMENT_COSTS.md §5.
