"""Agreement of kernels with the ORIGINAL classes (loaded from source, events module stubbed) on one stock, default and
2 random parameter sets; plus a causality (no-lookahead) test on every kernel. python parity.py [SYMBOL]"""
import sys, types, importlib.util, dataclasses, enum
from decimal import Decimal
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).parent; ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(ROOT)]
import specs
from research.money_v2.stocks import load

# stub the kestrel packages so strategy files import without the app's dependencies
def mod(name, **kw):
    m = types.ModuleType(name); m.__dict__.update(kw); sys.modules[name] = m; return m
class Side(enum.Enum): BUY = 1; SELL = 2
class OType(enum.Enum): MARKET = 1; LIMIT = 2
class Order:
    def __init__(self, **kw): self.__dict__.update(payload={}, **kw)
for n in ("kestrel", "kestrel.core", "kestrel.strategies", "kestrel.strategies.catalog"):
    mod(n).__path__ = []
mod("kestrel.core.events", OrderEvent=Order, OrderSide=Side, OrderType=OType, OrderStatus=Side, PositionSide=Side, Event=object)
SRC = ROOT / "src/kestrel/strategies"
def imp(name, path):
    s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s); sys.modules[name] = m; s.loader.exec_module(m); return m
imp("kestrel.strategies.indicators", SRC / "indicators.py"); imp("kestrel.strategies.signal_base", SRC / "signal_base.py")

def original(name, params, o, h, l, c, v):
    ps = specs.CAT[name][1]
    top = name in ("trend_following", "mean_reversion")
    m = imp("x_" + name, SRC / f"{name}.py" if top else SRC / "catalog" / f"{name}.py")
    classes = {k: x for k, x in vars(m).items() if isinstance(x, type) and x.__module__ == m.__name__}
    S = next(x for k, x in classes.items() if k.endswith("Strategy"))
    C = next(x for k, x in classes.items() if k.endswith("Config"))
    fields = {f.name for f in dataclasses.fields(C)}
    kw = {p[0]: (int(x) if p[4] == "i" or (p[4] == "x") else float(x)) for p, x in zip(ps, params) if p[0] in fields}
    assert len(kw) == len(ps), (name, kw, fields)
    s = S(C(**kw)); out = np.zeros(len(c), np.int8); pos = 0
    for t in range(len(c)):
        if name == "trend_following":
            e = s.feed("S", h[t], l[t], c[t])
            if e is not None: pos = 1 if e.side is Side.BUY else 0
        elif name == "mean_reversion":
            s.feed("S", c[t]); q = s._positions.get("S"); pos = 0 if q is None else (1 if q.side == "long" else -1)
        else:
            a = dict(high=h[t], low=l[t], volume=v[t])
            if name == "gap_strategy": a["open"] = o[t]
            s.feed("S", c[t], **a); pos = s._pos.get("S", 0)
        out[t] = pos
    return out

if __name__ == "__main__":
    P = load(); sym = sys.argv[1] if len(sys.argv) > 1 else "TATASTEEL"
    d = pd.DataFrame({k: P[k][sym] for k in ("open", "high", "low", "close", "value")}).dropna().astype("float64")
    d = d.iloc[-1500:]
    o, h, l, c = (d[k].values.copy() for k in ("open", "high", "low", "close")); v = d.value.values / c
    mk = pd.Series(c).rolling(5, min_periods=1).mean().values
    skip = {"cointegration_strategy", "correlation_gate", "stat_arb", "ml_strategy"}   # partner/benchmark wiring or own ML: no like-for-like
    rows = []
    for name, (k, ps, status, note) in specs.CAT.items():
        if k is None: continue
        S = specs.samples(name)
        causal = True
        for p in S[:3]:
            full = k(o, h, l, c, v, mk, p)
            causal &= bool((k(o[:1100], h[:1100], l[:1100], c[:1100], v[:1100], mk[:1100], p) == full[:1100]).all())
        ag, ex = [], []
        if name not in skip:
            for p in S[:3]:
                a = original(name, p, o, h, l, c, v); b = k(o, h, l, c, v, mk, p)
                ag.append((a == b).mean()); ex.append(np.abs(a).mean())
        rows.append((name, status, min(ag) if ag else np.nan, np.mean(ex) if ex else np.nan, causal))
    r = pd.DataFrame(rows, columns=["strategy", "status", "worst_agreement_3_paramsets", "time_in_market", "causal"])
    r.to_csv(HERE / "parity.csv", index=False)
    print(r.sort_values("worst_agreement_3_paramsets").head(25).to_string())
    print("checked", r.worst_agreement_3_paramsets.notna().sum(), "exact(>0.999):", (r.worst_agreement_3_paramsets > .999).sum(), "non-causal:", list(r[~r.causal].strategy), "sym", sym)
