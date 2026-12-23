"""Delta India re-pricing of the strikes the frozen rule picked on Deribit, at Delta's own clock (expiry 12:00 UTC): sold at the last traded
price of the 11:00-12:00 bar on E-3,E-2,E-1. Public API, <=5 req/s, cached. Run after run.py (needs trades_w.pkl)."""
import json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, "."); sys.path.insert(0, os.path.dirname(__file__))
from fetch import get, D
import run
API = "https://api.india.delta.exchange/v2/history/candles?resolution=1h"; DAY = 86400
def candle(sym, t):
    """(close, volume) of the hourly bar starting t, else None. Cached per symbol-bar."""
    f = f"{D}/delta/{sym.replace(':', '_')}_{t}.json"
    if os.path.exists(f): x = json.load(open(f))
    else:
        x = get(f"{API}&symbol={sym}&start={t}&end={t + 3599}").get("result", [])
        json.dump(x, open(f, "w"))
    x = [b for b in x if b["time"] == t]
    return (float(x[0]["close"]), float(x[0].get("volume") or 0)) if x else None
os.makedirs(f"{D}/delta", exist_ok=True)
T = pd.read_pickle(f"{D}/trades_w.pkl"); out = {}
for c in ("BTC", "ETH"):
    px, _, _ = run.market(c); q = run.pick(T[c], run.DEF); q = q[q.e >= "2024-03-01"]; rows = []
    for r in q.itertuples():
        exp = int(r.e.timestamp()) + 12 * 3600; t = exp - r.k * DAY - 3600; S = px.get(t * 1000); ST = px.get((exp - 3600) * 1000)
        ok = []
        for typ, K, dq in (("C", r.Kc, 0), ("P", r.Kp, 1)):
            sym = f"{typ}-{c}-{int(K)}-{r.e:%d%m%y}"; tr = candle(sym, t)
            if not tr or tr[1] <= 0 or tr[0] <= 0: break
            mk = candle("MARK:" + sym, t); prem = tr[0]; pay = max(ST - K, 0) if typ == "C" else max(K - ST, 0)
            fee = min(.0001 * S, .035 * prem) * 1.18; sfee = min(.0001 * ST, .035 * pay) * 1.18
            ok.append((prem, mk[0] if mk else np.nan, pay, fee, sfee, max(.05 * prem, .00005 * S)))
        if len(ok) < 2: rows.append(dict(e=r.e, k=r.k, ok=False)); continue
        net = sum(p - pay - fee - sf - sl for p, _, pay, fee, sf, sl in ok) / S
        rows.append(dict(e=r.e, k=r.k, ok=True, net=net, vs_mark=np.nanmedian([p / m - 1 for p, m, *_ in ok]), prem=sum(o[0] for o in ok) / S,
                         prem_deribit=r.prem, deribit=r.pnl_s))
    x = pd.DataFrame(rows); y = x[x.ok]; out[c] = y
    print(c, "tranches", len(x), "both legs traded on Delta", len(y), "| Delta", run.stats(y.groupby("e").net.mean()), "| Deribit same tranches", run.stats(y.groupby("e").deribit.mean()))
    print("   premium Delta/Deribit median", round(float((y.prem / y.prem_deribit).median()), 3), "Delta last trade vs Delta mark, median", round(float(y.vs_mark.median()), 3))
pd.concat(out).to_pickle(f"{D}/delta_tranches.pkl")
