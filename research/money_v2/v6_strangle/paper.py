"""Paper record for the frozen strangle rule, at official closing prices, from data published after the rule was fixed.
    PYTHONPATH=. python3 research/money_v2/v6_strangle/paper.py [START=2026-12-23] [medium|small|large]
Run it any day: it downloads missing days from NSE/BSE, then replays from START, so nothing is lost if a day is skipped.
It places no orders and needs no account. It cannot measure real fills: that needs live quotes from a broker API."""
import sys, datetime as dt, pandas as pd
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fetch import day as nse_day
from research.money_v2.v6_strangle.bse import day as bse_day
from research.money_v2.v6_strangle.sim import legs
from research.money_v2.costs import CAPITAL
C = Path("data/paper"); PLANS = dict(small=(2,), medium=(3, 2), large=(3, 2, 1)); NLOT = 65
def cached(kind, d):
    f = C / f"{kind}_{d:%Y%m%d}.parquet"
    if f.exists(): return pd.read_parquet(f)
    _, x = bse_day(d) if kind == "bse" else nse_day((kind, d))
    if isinstance(x, str): raise SystemExit(f"download failed: {kind} {d} {x}; run again later")
    if x is None or not len(x): return None
    if kind == "bse":
        x.columns = ["date", "expiry", "strike", "type", "open", "close", "settle", "under", "contracts", "lot"]
        for c in ("date", "expiry"): x[c] = pd.to_datetime(x[c])
    elif kind == "fo": x = x[(x.inst == "OPTIDX") & (x.symbol == "NIFTY")]
    else: x = x[x["index"].str.lower() == "nifty 50"]
    C.mkdir(parents=True, exist_ok=True); x.to_parquet(f); return x
def main(start, plan):
    ds = [x.date() for x in pd.bdate_range(pd.Timestamp(start), dt.date.today())]; g = lambda k: [x for x in (cached(k, d) for d in ds) if x is not None]
    fo, ix, bs = g("fo"), g("idx"), g("bse")
    if not fo or not bs or not ix: print("no published trading days yet since", start); return
    o, S, b = pd.concat(fo), pd.concat(ix).set_index("date").close, pd.concat(bs); near = lambda q: q[(q.expiry - q.date).dt.days <= 7]
    rows = []
    for nm, q, s in (("NIFTY", near(o), S), ("SENSEX", near(b), b.groupby("date").under.last())):
        for e, off, res, cost in legs(q, s):
            if off in PLANS[plan] and res["naked"]:
                p = res["naked"]; lot = NLOT if nm == "NIFTY" else int(b[b.expiry == e].lot.max()); lv = s[p[0][0]]
                rows.append((nm, p[0][0].date(), pd.Timestamp(e).date(), lot, round(sum(v for _, v in p) * lv * lot), round(cost * lot)))
    t = pd.DataFrame(rows, columns=["index", "sold", "expiry", "lot", "net_pnl_rs", "cost_rs"]).sort_values("expiry")
    print(t.to_string(index=False)); print(f"{plan}: {len(t)} completed trades, net Rs {t.net_pnl_rs.sum():,} = {t.net_pnl_rs.sum()/CAPITAL:.2%} of capital; expected about Rs 4,000 per expiry-week pair on medium, with very wide swings"); t.to_csv(C / f"ledger_{plan}.csv", index=False)
if __name__ == "__main__": main(sys.argv[1] if len(sys.argv) > 1 else "2026-12-23", sys.argv[2] if len(sys.argv) > 2 else "medium")
