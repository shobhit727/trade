# BACKLOG — Kestrel

> **Single source of open work.** Last consolidated **2026-11-28** from every planning document in
> the repo (list at the bottom) and checked against the code on `main` @ `2f4670d`.
>
> **Status (GOAL.md §0):** Band D — research only, **no capital**. The NSE book makes ~+16.9%/yr
> net but has no edge over the scrambled null (p=0.386), and its −33.8% MaxDD breaks the −15% halt.
>
> **What is *not* in here:** `GOAL.md` is the constitution (limits, gates, anti-fraud rules) and
> wins over this file. Bugs go to **GitHub Issues**. Release history goes to `CHANGELOG.md`.

**How to use this file:** an item leaves the list only when its *Done when* is met — then move it
to the log at the bottom with the commit SHA. New work enters with a source pointer.

---

## 0. Owner decisions (nothing below them moves until these are made)

| ID | Decision | Options / context | Source |
|---|---|---|---|
| **D-1** | **Which track leads?** The NSE book (§1) or the v2 research platform (§2). | `CONSOLIDATION_v1` concludes more searching on the same ~47 names "is guaranteed to produce nothing"; the v2 platform is a larger search engine. It only adds information with *new* data (fundamentals, crypto, tick data). | `reports/CONSOLIDATION_v1.md`; v2 `GOAL.md` on the platform branch |
| **D-2** | **The drawdown limit.** −15% halt / −25% absolute vs a book MaxDD of −33.8%. | **A** widen to −35%/−50% (recommended in the report) · **B** keep limits and cut exposure (has no solution: even 25% exposure breaches in 2008) · **C** switch to a Nifty ETF (5× cheaper, does *not* fix the limit). | `reports/PHASE8_MANDATE_BLOCKER.md` "The decision" |
| **D-3** | **Data provider / licence** for the v2 platform. | No provider terms approved; platform has only run on fixtures. Unblocks P-2 and likely P-5. | `reports/PLATFORM_BUILDOUT_v1.md` §17–18 (F-004) |
| **D-4** | **The 35-wave sweep: run it or shelve it?** | Harness is built (`research/sweep/`); no backlog tracked it and no results are committed. Wave 1: 0 of 107 families survived FDR. | `PROJECT_MEMORY/45_Wave1_Negative_Results.md`, commit `e1d6f87` |

## 1. NSE book — path to paper trading (after D-2)

| ID | Item | Done when | Source |
|---|---|---|---|
| N-1 | Recalibrate `src/nsealgo/risk/limits.py:38-39` (and `verify_limits`, GOAL §3.3, the `ci.yml` limits grep) to the D-2 decision. | Limits, GOAL §3.3 and CI agree; import-time check passes. | PHASE8 step 1 |
| N-2 | Wire the measured book into the live engine. `EngineConfig` (`src/nsealgo/live/engine.py:52`) is still monthly / 22 names / per-stock regime overlay, which Phase 1 showed destroys returns. | Annual rebalance, N=20, +20 rank buffer, no regime cut; live and backtest produce the same book. | PHASE8 step 2 |
| N-3 | Gate live selection on lagged point-in-time membership (`tools/pit_membership.py`); nothing in `src/nsealgo` does this yet. | Live path cannot select a name that wasn't in the index at the time; test proves it. | PHASE8 step 3 |
| N-4 | Paper-trade to measure real fills and slippage across 20 names. | Measured fill costs vs the 32.32 bp / 5 bp-per-side assumption, written up. | PHASE8 step 4 |
| N-5 | Re-baseline or mark stale the 9.52% `VALIDATION_v1` result under 32.32 bp + C10 + PIT. | One current, SHA-stamped headline result. | GOAL §0.3 vs AGENTS.md #7 |

## 2. v2 research platform (on `feature/hybrid-evolution-research`)

Living status: `reports/PLATFORM_BUILDOUT_v1.md` · full item list: `docs/ASD_STE100_IMPLEMENTATION_COMPLETION_AUDIT.md`.
**30 of F-001..F-040 closed.**

| ID | Item | Status | Source |
|---|---|---|---|
| P-1 | GPU portfolio simulation with CPU/GPU parity (F-028) + target-GPU benchmark (F-029). | Blocked: needs the GPU PC. CPU-side scaffold done. | BUILDOUT §9, §18–19 |
| P-2 | Onboard the first licence-cleared dataset; populate the production `DataAvailabilityCatalog` (fixture-only today). | Blocked on D-3. | BUILDOUT §17 |
| P-3 | Production runners consume `resumed_state` checkpoints (crashed jobs currently restart from scratch). | Partial — protocol, storage and tests done. | BUILDOUT §17 (F-026) |
| P-4 | Independent statistical review of CR-004/005/006 (beyond fixtures). | Open. | BUILDOUT §17, audit §10.4 |
| P-5 | Execution calibration against order-book / tick data (F-015). | Blocked: no such data. | BUILDOUT §18 |
| P-6 | Secure remote dashboard access (F-034) — only if actually needed. | Designed, not started; API is loopback-only. | BUILDOUT §18 |
| P-7 | Confirm status of F-041..F-045 (feature-schema hash, regular-sampling check, trade-level metrics, score semantics, composition sizing). | Listed P1 in the audit doc but not counted in the buildout tally. | audit doc §F-041+ |
| P-8 | P3 extras F-035..F-040: wider benchmarks, more execution models, richer reports, data-quality dashboards, performance budgets, reproducible images. | Not started. | BUILDOUT §18 |
| P-9 | Merge `main` into the branch periodically to pick up the Kestrel rename (3 doc conflicts + 12 renames when last tried). | Branch carries no old-name references. | `merge/hybrid-evolution-into-main` (`5b254bd`) |

## 3. Correctness and evidence hygiene

| ID | Item | Done when | Source |
|---|---|---|---|
| C-1 | **Fixed-epsilon tie-break swamps tiny-scale scores.** `research/sweep/harness.py:815` adds `1e-9 × hash`; a factor valued ~1e-12 is ranked by the hash alone. | Scores rank/z-transformed before the tie-break (or epsilon scaled to spread) + regression test. | `PROJECT_MEMORY/45` lesson 1 |
| C-2 | **One cost convention.** `nsealgo` backtest charges 21.92 bp per unit of turnover (`backtest/engine.py:623`); `research/optimize/config.py:75` charges 32.32 bp of notional. Check nsealgo doesn't double-count slippage. | A documented equivalence plus a test asserting it; `AGENT_BRIEF.md` and `NSEALGO.md` updated. | GOAL §0.3; TODO audit |
| C-3 | **`EventBus.publish_batch` awaits subscribers while holding the lock** (`src/kestrel/core/bus.py:129`), unlike `_dispatch`. A subscriber that publishes will deadlock. | Dispatch outside the lock, as `_dispatch` does, + test. Reopen as a GitHub issue (old #51). | Bug tracker #51 |
| C-4 | Dividends are absent from returns (~1.15%/yr understatement). | Dividend-adjusted series or a disclosed adjustment in every report. | TODO.md §7, GOAL §11.1 |
| C-5 | Grafana `trading-performance.json` queries `kestrel_position_pnl_realized_total_usd`; code exports `kestrel_position_pnl_realized_usd` (`monitoring/metrics.py:180`). | Panel shows data. | rename PR #76 |

## 4. Docs that mislead agents (fix first — agents read these before GOAL.md)

| ID | Item | Source |
|---|---|---|
| A-1 | `AGENTS.md`: line 6 still says 3%/month (now 12–17%/yr); lines 154/169 quote 21.92/11.92 bp; line 179 calls `VALIDATION_v1` authoritative (it's `CONSOLIDATION_v1`); line 25 lists bugs #24/#40/#41/#42 as known (all fixed); `walkforward.py` lives in `backtest/`. | TODO audit |
| A-2 | `GOAL.md` §11 body contradicts §0: "≈21.9 bps", v4 9.52% as current, §5 note dated 2026-10-10, §11.5 says catalog needs re-validation (`CATALOG_TRIALS.md:36` says it's complete). | TODO audit |
| A-3 | `research/AGENT_BRIEF.md:71` and `NSEALGO.md:130,340` teach "report results net of 21.92 bps". | TODO audit |
| A-4 | `CHANGELOG.md` stops at 0.3.0 (2026-08-31). Add 0.4.0: cost correction chain, blake2b tie-break, loader C10, target replacement, Kestrel rename. | TODO audit |
| A-5 | Archive superseded planning docs to `docs/archive/` with a "superseded by BACKLOG.md" header (list below). | this file |

## 5. Platform and tooling

| ID | Item | Done when | Source |
|---|---|---|---|
| T-1 | **CI is red on lint**: 652 ruff errors (647 auto-fixable) and 8 in the nsealgo/research slice. Because lint fails, CI skips the unit-test and Docker jobs. | `ruff check src tests` clean; every CI job runs on PRs. | PR #76 checks |
| T-2 | 16 tests fail on `main` (`test_backtest_runner`, nsealgo optimizer/sweep/perstock, `test_utils_logging` order-dependence, `test_web_backtest`). | Fixed or explicitly marked with a reason. | local run 2026-11-28 |
| T-3 | Running the suite from the repo root rewrites tracked files in `state/`. | Tests write to a temp dir. | rename PR #76 |
| T-4 | Residual tech debt: state/portfolio duplication, global `RiskManager`, no pre-commit hooks. | — | PM/14, PM/22 |
| T-5 | Delete spent branches (`pr4-qemu`, `pr1-fix`, `fix/realistic-venue-bugs`, `chore/rename-to-kestrel`, 2 Dependabot, 40 `wave1/*`) — all content is on `main` or the platform branch. | Only `main` + active branches remain. | branch review 2026-11-28 |
| T-6 | Remaining stray root files: `winner.csv`, `rename_strategies.py`, `update_test_imports.py`, `RENAME_MAPPING.md`. | Removed or moved under `tools/` / `docs/`. | cleanup 2026-11-28 |

---

## Done / dropped (log)

| What | Outcome |
|---|---|
| Per-stock strategy sweep — `TODO.md` items 1–22 | Done; item 23 decided against. |
| Audit bugs #20–#55 | All closed on GitHub 2026-08-22 → 09-03 (except C-3 above). |
| 3%/month target | Retired 2026-10-19 (GOAL §0). |
| Crypto seed-phase plan, HFT matrix, 8-stock walk-forward shortlist | Superseded by the 2026-08-23 NSE pivot. |
| Wave 1 (20 factor branches) | No positive evidence; verdicts in `PROJECT_MEMORY/45`. Factor files kept on the platform branch. |
| Dependabot backlog (13 updates) | Merged 2026-11-28 (`d5ad317`). |
| Project rename to Kestrel | Merged 2026-11-28 (#76, `2f4670d`). |

## Superseded sources

Consolidated into this file; archive per A-5. **Still authoritative and not superseded:** `GOAL.md`,
`reports/PHASE8_MANDATE_BLOCKER.md`, `reports/CONSOLIDATION_v1.md`, `reports/PLATFORM_BUILDOUT_v1.md`.

- `TODO.md` — per-stock sweep (complete)
- `plan.md` — crypto-era plan, 2026-08-25
- `PROJECT_MEMORY/12_Feature_Status.md`, `13_Bug_Tracker.md`, `14_Technical_Debt.md`,
  `19_Open_Questions.md`, `22_Improvement_Ideas.md`, `28_Seed_Phase_Plan.md`
