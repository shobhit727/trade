"""One row per (underlying, monthly expiry, entry day E-k): strikes, premiums at entry, values at exits. Cache: data/rows.pkl."""
from pathlib import Path
import numpy as np, pandas as pd
from math import erf, log
from research.money_v2.stocks import load
R = Path("data/nse_full"); OUT = Path(__file__).parent / "data/rows.pkl"
KS, XS = range(2, 16), (1, 2, 4)
DIST = (0, .5, 1, 1.5, 2, 2.5, 3, 3.5, 4.5)
IDX = {"NIFTY": "nifty 50", "BANKNIFTY": "nifty bank"}

def bs(S, K, v, t, cp):
    s = max(v * np.sqrt(t), 1e-4); d = log(S / K) / s + s / 2
    ndtr = lambda z: .5 * (1 + erf(z / 2 ** .5))
    call = S * ndtr(d) - K * ndtr(d - s)
    return call if cp == "CE" else call - S + K

def main():
    p = load(); cal = p["close"].index
    cm = pd.concat(pd.read_parquet(f, columns=["date", "symbol", "isin"]) for f in sorted(R.glob("cm_*.parquet")))
    cm["symbol"] = cm.symbol.astype(str).str.strip(); c2 = cm.dropna(subset=["isin"]).sort_values("date")
    last = c2.drop_duplicates("isin", keep="last").set_index("isin").symbol
    ren = c2.groupby("symbol").isin.last().map(last)                       # old ticker -> latest ticker
    cols = ["date", "symbol", "expiry", "strike", "type", "close", "contracts", "lot"]
    so = pd.concat(pd.read_parquet(R / f"so_{y}.parquet", columns=cols) for y in range(2016, 2027))
    so["symbol"] = so.symbol.astype(str).map(lambda s: ren.get(s, s))
    ix = []
    for y in range(2016, 2027):
        f = pd.read_parquet(R / f"fo_{y}.parquet", columns=cols, filters=[("inst", "==", "OPTIDX"), ("symbol", "in", list(IDX))])
        ix.append(f[(f.expiry - f.date).dt.days <= 40])
    ix = pd.concat(ix); ix["symbol"] = ix.symbol.astype(str)
    mon = ix.expiry.dt.to_period("M"); ix = ix[ix.expiry == ix.groupby(["symbol", mon]).expiry.transform("max")]   # monthly only
    iv = pd.concat(pd.read_parquet(R / f"idx_{y}.parquet") for y in range(2016, 2027))
    spot = p["raw"].astype("float64"); adj = p["close"].astype("float64")
    for s, n in IDX.items():
        z = iv[iv["index"].str.lower() == n].drop_duplicates("date").set_index("date").close.reindex(cal)
        spot[s] = z; adj[s] = z
    d = pd.concat([so, ix], ignore_index=True); del so, ix
    d["ei"] = cal.searchsorted(d.expiry, "right") - 1; d["di"] = cal.get_indexer(d.date)
    d = d[(d.expiry <= cal[-1]) & (d.di >= 0) & (d.ei - d.di >= 1) & (d.ei - d.di <= 15)]
    key = ["symbol", "expiry", "date", "di", "ei", "strike"]
    w = d[d.type == "CE"].drop(columns="type").merge(d[d.type == "PE"].drop(columns="type"), on=key, how="outer", suffixes=("_c", "_p")).sort_values(["symbol", "expiry", "di", "strike"])
    del d
    lr = np.log(adj).diff(); RV = {n: (lr.rolling(n, min_periods=n * 8 // 10).std() * np.sqrt(250)) for n in (10, 20, 60)}
    col = {c: spot.columns.get_loc(c) for c in spot.columns}; SV = spot.values; AV = adj.values; RVV = {n: v.values for n, v in RV.items()}
    ev = {s: cal.get_indexer(g.date) for s, g in p["events"].groupby("symbol")}
    A = {c: w[c].to_numpy() for c in ("strike", "close_c", "close_p", "contracts_c", "contracts_p", "lot_c", "lot_p", "di", "ei")}
    sym = w.symbol.to_numpy(); ex = w.expiry.to_numpy()
    new = np.r_[True, (sym[1:] != sym[:-1]) | (ex[1:] != ex[:-1])]; starts = np.r_[np.flatnonzero(new), len(w)]
    rows = []
    for a, b in zip(starts[:-1], starts[1:]):
        s = sym[a]
        if s not in col: continue
        j = col[s]; ei = A["ei"][a]; di = A["di"][a:b]; days = {}
        u, first = np.unique(di, return_index=True); bounds = np.r_[first, len(di)] + a
        for q, v in enumerate(u): days[v] = slice(bounds[q], bounds[q + 1])
        lots = {v: np.nanmedian(np.r_[A["lot_c"][z], A["lot_p"][z]]) for v, z in days.items()}
        evs = ev.get(s, ())
        for k in KS:
            i = ei - k
            if i not in days: continue
            S = SV[i, j]
            if not S > 0: continue
            z = days[i]; K, C, P = A["strike"][z], A["close_c"][z], A["close_p"][z]; NC, NP = np.nan_to_num(A["contracts_c"][z]), np.nan_to_num(A["contracts_p"][z])
            both = (C > 0) & (P > 0) & (abs(K / S - 1) < .05)
            if not both.any(): continue
            a0 = np.flatnonzero(both)[np.argmin(abs(C[both] - P[both]))]; st = C[a0] + P[a0]; F = K[a0] + C[a0] - P[a0]
            tau = (cal[ei] - cal[i]).days / 365; vol = st / S / (.8 * np.sqrt(tau))
            if not (0 < st / S < .6 and abs(F / S - 1) < .06): continue
            lot = lots[i]
            r = dict(symbol=s, expiry=cal[ei], date=cal[i], k=k, S=S, F=F, st=st, iv=vol, lot=lot, tau=tau,
                     vol_=float(np.nansum((NC + NP)) * lot * S), atmn=min(NC[a0], NP[a0]), idx=s in IDX,
                     rv10=RVV[10][i, j], rv20=RVV[20][i, j], rv60=RVV[60][i, j])
            ci, pi = np.flatnonzero((C > 0)), np.flatnonzero((P > 0))
            legs = []
            for m, dist in enumerate(DIST):
                if dist == 0: ic = ip = a0
                else:
                    up = ci[K[ci] >= F + dist * st]; dn = pi[K[pi] <= F - dist * st]
                    ic = up[0] if len(up) else -1; ip = dn[-1] if len(dn) else -1
                for cp, q, V, N in (("CE", ic, C, NC), ("PE", ip, P, NP)):
                    t = f"{cp}{m}"
                    if q < 0: continue
                    r["K" + t] = K[q]; r["e" + t] = V[q]; r["n" + t] = N[q]; legs.append((t, cp, K[q], V[q]))
            for x in XS:
                if x >= k: continue
                o = i + k - x
                evd = any(i < e <= o for e in evs)
                S1 = SV[o, j]
                if o not in days or not S1 > 0: continue
                zz = days[o]; Kx = A["strike"][zz]
                if evd or abs(lots[o] / lot - 1) > .15: continue                  # corporate action inside the trade: dropped
                Cx, Px = A["close_c"][zz], A["close_p"][zz]; t1 = max((cal[ei] - cal[o]).days, 1) / 365
                bx = (Cx > 0) & (Px > 0) & (abs(Kx / S1 - 1) < .06)
                v1 = (Cx[bx] + Px[bx])[np.argmin(abs(Cx[bx] - Px[bx]))] / S1 / (.8 * np.sqrt(t1)) if bx.any() else 1.3 * vol
                r[f"S{x}"] = S1; miss = 0
                for t, cp, kk, _ in legs:
                    q = np.searchsorted(Kx, kk); V = Cx if cp == "CE" else Px
                    if q < len(Kx) and Kx[q] == kk and V[q] > 0: r[f"x{x}{t}"] = V[q]
                    else:
                        r[f"x{x}{t}"] = max(bs(S1, kk, v1, t1, cp), 0.05); r[f"u{x}{t}"] = 1
            r["event_after"] = 0
            rows.append(r)
    t = pd.DataFrame(rows)
    num = t.select_dtypes("float64").columns; t[num] = t[num].astype("float32")
    t["month"] = t.expiry.dt.to_period("M")
    t["rank"] = t[~t.idx].groupby("date")["vol_"].rank(ascending=False, method="first")
    t.to_pickle(OUT); print(t.shape, t.symbol.nunique(), t.month.nunique(), t.date.min(), t.date.max())
if __name__ == "__main__": main()
