"""Survivor-free NSE stock panel 2006-2026 (every listed EQ/BE/BZ stock, dead ones included).
    from research.money_v2.stocks import load; p = load()   # dict of date x symbol frames: open high low close (split/bonus adjusted), raw, value, be
Adjustment is inferred: an overnight open/prevclose ratio within 4% of a simple split/bonus ratio and <= 0.82 (or >= 1.8).
Dividends are NOT included (understates returns ~1%/yr). `events` lists every inferred adjustment. Symbol renames are joined by ISIN when known."""
from pathlib import Path
import numpy as np, pandas as pd
D = Path(__file__).resolve().parents[2] / "data/nse_full"; C = D / "panel.pkl"
F = sorted({a / b for a, b in [(1,2),(1,3),(1,4),(1,5),(1,10),(2,3),(3,4),(4,5),(3,5),(2,5),(1,6),(1,20),(1,100),(1,8),(1,15),(2,15),(3,10),(3,7),(4,7),(5,7),(5,8),(1,25),(1,50)]})
def load():
    if C.exists(): return pd.read_pickle(C)
    x = pd.concat([pd.read_parquet(f) for f in sorted(D.glob("cm_*.parquet"))], ignore_index=True)
    x["symbol"] = x.symbol.astype(str).str.strip()
    x = x[x.close > 0].sort_values(["date", "symbol", "value"]).drop_duplicates(["date", "symbol"], keep="last")
    last = x.dropna(subset=["isin"]).drop_duplicates("isin", keep="last").set_index("isin").symbol       # latest ticker of an ISIN
    m = x.dropna(subset=["isin"]).groupby("symbol").isin.last().map(last); new = x.symbol.map(m).fillna(x.symbol)
    clash = pd.DataFrame({"d": x.date, "n": new}).duplicated(keep=False); x["symbol"] = np.where(clash, x.symbol, new)
    x = x.drop_duplicates(["date", "symbol"], keep="last")
    P = {c: x.pivot(index="date", columns="symbol", values=c) for c in ("open", "high", "low", "close", "value")}
    be = x.assign(b=x.series != "EQ").pivot(index="date", columns="symbol", values="b") == True
    prev = P["close"].ffill().shift(1); r = P["open"] / prev; adj = pd.DataFrame(1.0, r.index, r.columns); ev = []
    rv = r.stack(); rv = rv[(rv <= .82) | (rv >= 1.8)]
    for (d, s), v in rv.items():
        f = min(F + [1 / k for k in F], key=lambda k: abs(np.log(v / k)))
        if abs(np.log(v / f)) < .04: adj.at[d, s] = f; ev.append((d, s, v, f))
    fac = adj[::-1].cumprod()[::-1].shift(-1).fillna(1.0)
    out = {c: (P[c] * fac).astype("float32") for c in ("open", "high", "low", "close")}
    out |= {"raw": P["close"].astype("float32"), "value": P["value"].astype("float32"), "be": be, "events": pd.DataFrame(ev, columns=["date", "symbol", "ratio", "factor"])}
    pd.to_pickle(out, C); return out
