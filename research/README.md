# Research index: money search (December 2026)
| round | start here | one-line result |
|---|---|---|
| `money_v1/` | `RESULT.md` | no proven edge; fallback is a NIFTY/gold mix |
| `money_v2/` | `RESULT.md` | one candidate: weekly NIFTY + SENSEX strangles, paper trade only |
| `money_v3/` | `RESULT.md` | optimisation adds nothing; stock-option selling is a near miss; 100 experiments running |

Each round has a `PROTOCOL.md` (rules). Rejected ideas are in `SHELF.md` (might work elsewhere) and `IMPOSSIBLE.md` (failed or blocked).

**Rebuild the data (gitignored):** `python3 research/money_v2/fetch.py {cm|fo|so|idx|upidx|c1h} START END [workers]`, `research/money_v2/v6_strangle/bse.py`, `research/money_v1/data/build_crypto.py`.
**Paper record:** `PYTHONPATH=. python3 research/money_v2/v6_strangle/paper.py`
The older `agent_*`, `sweep/` and `optimize/` folders are earlier work; see `AGENT_BRIEF.md`.
