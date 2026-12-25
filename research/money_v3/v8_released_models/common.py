"""Shared data windows for released-model forecasts. Every window ends at the decision bar; nothing later is read."""
import glob, numpy as np, pandas as pd
from pathlib import Path
from research.money_v2.stocks import load
ROOT = Path(__file__).resolve().parents[3]; M = ROOT / "data/models"; FC = M / "fc"
START = pd.Timestamp("2025-08-18")
_c = {}
def panel():
    if "p" not in _c: _c["p"] = load()
    return _c["p"]
def fno():
    if "f" not in _c:
        x = pd.concat(pd.read_parquet(ROOT / f"data/nse_full/fo_{y}.parquet", filters=[("inst", "==", "FUTSTK")], columns=["date", "symbol"]) for y in (2025, 2026))
        _c["f"] = {d: sorted(set(g.symbol.astype(str))) for d, g in x.drop_duplicates().groupby("date")}
    return _c["f"]
def nse_dates():
    i = panel()["close"].index; s = pd.Series(i, index=i)
    w = s.groupby([i.isocalendar().year.values, i.isocalendar().week.values]).max()
    return [d for d in sorted(w) if d >= START and d < i[-1]]
def nse_windows(t, L):
    """-> names, x (n,L,6: o h l c volume amount), x stamps (datetimes, n x L), future stamps (n x 20)"""
    p = panel(); idx = p["close"].index; k = idx.get_loc(t); names = [s for s in fno()[max(d for d in fno() if d <= t)] if s in p["close"].columns]
    lo = max(0, k - L - 60); A = {c: p[c][names].iloc[lo:k + 1].to_numpy("float64") for c in ("open", "high", "low", "close", "value")}
    fut = list(idx[k + 1:k + 21]); fut += list(pd.bdate_range((fut[-1] if fut else t) + pd.Timedelta(days=1), periods=20 - len(fut)))   # trading calendar is public in advance
    out, X, ST = [], [], []
    for j, s in enumerate(names):
        c = A["close"][:, j]; v = np.flatnonzero(~np.isnan(c) & ~np.isnan(A["open"][:, j]))[-L:]
        if len(v) < L or v[-1] != len(c) - 1: continue
        amt = np.nan_to_num(A["value"][v, j])
        X.append(np.c_[A["open"][v, j], A["high"][v, j], A["low"][v, j], c[v], amt / c[v], amt]); ST.append(idx[lo + v]); out.append(s)
    return out, np.array(X), ST, [pd.DatetimeIndex(fut)] * len(out)
def crypto_data():
    if "c" not in _c:
        ok = pd.read_csv(ROOT / "data/crypto/symbols.csv"); ok = set(ok[ok.in_spot_universe].symbol) - {"USDCUSDT", "FDUSDUSDT", "TUSDUSDT", "USDPUSDT", "EURUSDT", "BUSDUSDT"}
        _c["c"] = {s: pd.read_parquet(ROOT / f"data/crypto_1h/{s}.parquet").set_index("ts").assign(vol=lambda z: z.qv / z.close)[["open", "high", "low", "close", "vol", "qv"]] for s in ok if (ROOT / f"data/crypto_1h/{s}.parquet").exists()}
    return _c["c"]
def crypto_dates():
    end = max(d.index[-1] for d in crypto_data().values())
    return list(pd.date_range(START, end - pd.Timedelta(hours=73), freq="7D"))     # Monday 00:00 bar open = first unseen bar
def crypto_windows(t, L, n=50):
    """bars with open time < t; top n by trailing 30d quote volume"""
    d = crypto_data(); q = {}
    for s, x in d.items():
        i = x.index.searchsorted(t)
        if i >= max(L, 720) and x.index[i - 1] == t - pd.Timedelta(hours=1) and (t - x.index[i - L]) <= pd.Timedelta(hours=L + 6): q[s] = x.qv.iloc[i - 720:i].sum()
    names = sorted(q, key=q.get, reverse=True)[:n]; X, ST = [], []
    for s in names:
        i = d[s].index.searchsorted(t); w = d[s].iloc[i - L:i]; X.append(w.to_numpy("float64")); ST.append(w.index)
    return names, np.array(X), ST, [pd.date_range(t, periods=72, freq="h")] * len(names)
def nifty15():
    if "n" not in _c:
        x = pd.read_parquet(ROOT / "data/intraday/NIFTY_1m.parquet").set_index("ts").sort_index()
        x = x.between_time("09:15", "15:29")
        _c["n"] = x.resample("15min").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    return _c["n"]
def nifty_days():
    x = nifty15(); n = x.groupby(x.index.date).size(); return [pd.Timestamp(d) for d in n.index if pd.Timestamp(d) >= START and n[d] >= 24]
def nifty_window(d, L, k):
    """context = all 15m bars up to and including the k-th bar of day d; horizon = remaining bars of a normal 25-bar day"""
    x = nifty15(); i = x.index.searchsorted(d) + k; w = x.iloc[i - L:i]
    X = np.c_[w.to_numpy("float64"), np.zeros((L, 2))]
    return X, w.index, pd.date_range(d + pd.Timedelta(hours=9, minutes=15 + 15 * k), periods=25 - k, freq="15min")
def idx_daily(name):
    if "i" not in _c:
        _c["i"] = pd.concat(pd.read_parquet(ROOT / f"data/nse_full/idx_{y}.parquet") for y in range(2019, 2027))
    i = _c["i"]; return i[i["index"].str.lower() == name.lower()].drop_duplicates("date").set_index("date").sort_index()
def niftyd_dates():
    return [d for d in idx_daily("Nifty 50").index if d >= START]
def niftyd_window(t, L):
    x = idx_daily("Nifty 50"); w = x.loc[:t].iloc[-L:]
    X = np.c_[w[["open", "high", "low", "close"]].to_numpy("float64"), np.zeros((len(w), 2))]
    fut = list(x.index[x.index.get_loc(t) + 1:][:20]); fut += list(pd.bdate_range((fut[-1] if fut else t) + pd.Timedelta(days=1), periods=20 - len(fut)))
    return X, w.index, pd.DatetimeIndex(fut)
