"""Compact arrays: one row per (index, expiry, entry day E-k), 58 candidate legs, 5 days. -> data/o2/arr.npz. Run from repo root."""
import numpy as np, pandas as pd
import math
ndtr = lambda x: .5 * (1 + math.erf(x / 2 ** .5))
from research.money_v2.costs import option
IDX = ["NIFTY", "BANKNIFTY", "SENSEX", "FINNIFTY", "MIDCPNIFTY"]
NAME = {"NIFTY": "Nifty 50", "BANKNIFTY": "Nifty Bank", "FINNIFTY": "Nifty Financial Services", "MIDCPNIFTY": "Nifty Midcap Select"}
MG = np.round(np.arange(.7, 3.01, .1), 2); WG = np.array([.03, .04, .05, .06, .08]); NM, NW, T = len(MG), len(WG), 5
NL = 2 * NM + 2 * NW; LOTVAL = 1.6e6
CALL = np.r_[np.ones(NM), np.zeros(NM), np.ones(NW), np.zeros(NW)].astype(bool); SHORT = np.r_[np.ones(2 * NM), np.zeros(2 * NW)].astype(bool)
def main():
    cols = ["date", "symbol", "expiry", "strike", "type", "open", "close", "contracts"]
    o = pd.concat(pd.read_parquet(f"data/nse_full/fo_{y}.parquet", filters=[("inst", "==", "OPTIDX")], columns=cols) for y in range(2016, 2027))
    b = pd.read_parquet("data/nse_full/bse_opt.parquet"); under = b.groupby("date").under.last(); b["symbol"] = "SENSEX"
    o = pd.concat([o, b[cols]]); o["date"] = o.date.astype("datetime64[ns]"); o["expiry"] = o.expiry.astype("datetime64[ns]")
    o = o[((o.expiry - o.date).dt.days <= 10) & o.symbol.isin(IDX) & (o.contracts > 0) & (o.close > 0)]
    i = pd.concat(pd.read_parquet(f"data/nse_full/idx_{y}.parquet") for y in range(2015, 2027)); i["date"] = i.date.astype("datetime64[ns]")
    i = i.drop_duplicates(["date", "index"]); low = i["index"].str.lower()
    nifty = i[low == "nifty 50"].set_index("date").sort_index(); days = nifty.index[nifty.index >= "2016-01-01"]; D = len(days)
    vix = i[low == "india vix"].set_index("date").close.sort_index()
    vpct = vix.rolling(252, min_periods=100).rank(pct=True)
    spot, opn = {}, {}
    for s in IDX:
        if s == "SENSEX":
            spot[s] = under.reindex(days); gap = nifty.open / nifty.close.shift(); opn[s] = (spot[s].shift() * gap.reindex(days)).fillna(spot[s])
        else:
            g = i[low == NAME[s].lower()].set_index("date").sort_index(); spot[s] = g.close.reindex(days); opn[s] = g.open.reindex(days).fillna(spot[s])
    rows = []
    for si, s in enumerate(IDX):
        g = o[o.symbol == s]; S = spot[s]; Sv = S.values; Ov = opn[s].values
        px = {k: (dict(zip(v.strike.values, zip(v.close.values, v.open.values))), np.sort(v.strike.unique())) for k, v in g.groupby(["expiry", "date", "type"])}
        rv = {w: np.log(S).diff().rolling(w).std() * 250 ** .5 for w in (5, 10, 20)}
        for e in sorted(g.expiry.unique()):
            e = pd.Timestamp(e)
            if e not in days: continue
            k = days.get_loc(e)
            fw = {}
            for j in range(max(k - 4, 0), k + 1):                          # forward and ATM straddle per day
                d = days[j]; C, P = px.get((e, d, "CE")), px.get((e, d, "PE")); s0 = Sv[j]
                if C is None or P is None or not s0 == s0: continue
                c = [(abs(C[0][K][0] - P[0][K][0]), K) for K in C[0] if K in P[0] and abs(K - s0) < .02 * s0]
                if c:
                    K = min(c)[1]; fw[j] = (K + C[0][K][0] - P[0][K][0], C[0][K][0] + P[0][K][0])
            for off in (4, 3, 2, 1):
                j0 = k - off
                if j0 < 21 or j0 not in fw or not np.all(np.isfinite(Sv[j0:k + 1])): continue
                F, st = fw[j0]; s0 = Sv[j0]; n = LOTVAL / s0; d0 = days[j0]
                Cs, Ps = px[(e, d0, "CE")][1], px[(e, d0, "PE")][1]
                K = np.full(NL, np.nan)
                for m, x in enumerate(MG):
                    c, p = Cs[Cs >= F + x * st], Ps[Ps <= F - x * st]
                    if len(c): K[m] = c[0]
                    if len(p): K[NM + m] = p[-1]
                for m, x in enumerate(WG):
                    c, p = Cs[Cs >= F * (1 + x)], Ps[Ps <= F * (1 - x)]
                    if len(c): K[2 * NM + m] = c[0]
                    if len(p): K[2 * NM + NW + m] = p[-1]
                V = np.zeros((NL, T)); O = np.zeros((NL, T)); DL = np.zeros((NL, T)); EN = np.zeros(NL); EX = np.zeros((NL, T)); ITM = np.zeros(NL)
                for l in range(NL):
                    if K[l] != K[l]: continue
                    typ = "CE" if CALL[l] else "PE"; sg = 1 if CALL[l] else -1; q = px[(e, d0, typ)][0][K[l]][0]
                    EN[l] = option(q, n, "S" if SHORT[l] else "B") / n / s0; prev = q / s0
                    for t in range(T):
                        jj = j0 + t
                        if t == 0: v = q; op = q; vn = v / s0; on = vn
                        elif jj < k:
                            z = px.get((e, days[jj], typ)); r = z[0].get(K[l]) if z is not None else None
                            if r is None: v = max(prev * s0, sg * (Sv[jj] - K[l])); op = max(prev * s0, sg * (Ov[jj] - K[l]))
                            else: v = r[0]; op = r[1] if r[1] > 0 else r[0]
                            vn, on = v / s0, op / s0
                        else:                                              # expiry settlement (and padding)
                            if jj == k:
                                z = px.get((e, e, typ)); r = z[0].get(K[l]) if z is not None else None
                                op = r[1] if r is not None and r[1] > 0 else max(sg * (Ov[k] - K[l]), prev * s0 if r is None else 0)
                                on = op / s0; vn = max(sg * (Sv[k] - K[l]), 0) / s0
                                if not SHORT[l]: ITM[l] = .0015 * vn
                            else: on = vn
                        V[l, t] = vn; O[l, t] = on; prev = vn
                        if jj < k:
                            Ft, stt = fw.get(jj, (Sv[jj], st)); tau = max((e - days[jj]).days, .5) / 365
                            sig = max(stt / (.8 * Ft * tau ** .5), .05); d1 = (np.log(Ft / K[l]) + .5 * sig * sig * tau) / (sig * tau ** .5)
                            DL[l, t] = ndtr(d1) - (0 if CALL[l] else 1)
                        EX[l, t] = option(on * s0, n, "B" if SHORT[l] else "S") / n / s0
                pj = j0 - 1; dte = max((e - d0).days, 1)                     # signals: previous close only
                prev_fw = None
                C, P = px.get((e, days[pj], "CE")), px.get((e, days[pj], "PE")); sp = Sv[pj]
                if C is not None and P is not None:
                    c = [(abs(C[0][x][0] - P[0][x][0]), x) for x in C[0] if x in P[0] and abs(x - sp) < .02 * sp]
                    if c:
                        x = min(c)[1]; prev_fw = (C[0][x][0] + P[0][x][0]) / (.8 * sp * ((e - days[pj]).days / 365) ** .5)
                vx = vix.asof(days[pj]); vp = vpct.asof(days[pj])
                iv = prev_fw if prev_fw else vx / 100
                jj = np.minimum(j0 + np.arange(T), D - 1)
                rows.append(dict(idx=si, off=off, exp=k, day=jj, live=(j0 + np.arange(T)) < k, held=(j0 + np.arange(T)) <= k, K=K / s0, S=np.where(np.arange(T) <= off, Sv[jj] / s0, Sv[k] / s0),
                                 Op=np.where(np.arange(T) <= off, Ov[jj] / s0, Sv[k] / s0), V=V, O=O, DL=DL, EN=EN, EX=EX, ITM=ITM, vix=vx, vpct=vp if vp == vp else .5,
                                 rich=np.array([iv / max(rv[w].iloc[pj], .03) if rv[w].iloc[pj] == rv[w].iloc[pj] else 1.2 for w in (5, 10, 20)])))
        print(s, sum(r["idx"] == si for r in rows), flush=True)
    A = {k: np.stack([np.asarray(r[k]) for r in rows]) for k in rows[0]}
    A["days"] = days.values.astype("datetime64[D]")
    for k in ("V", "O", "DL", "EX"): A[k] = A[k].transpose(1, 0, 2)          # leg, row, t
    for k in ("K", "EN", "ITM"): A[k] = A[k].T                               # leg, row
    np.savez("data/o2/arr.npz", **A); print(len(rows))
if __name__ == "__main__": main()
