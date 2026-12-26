"""h20 pick (NIFTY 6% put, 0.5x stock notional) under nightly gap at cost x1/x2; then write nightly-gap numbers for h19/h20 into res_*.json."""
import json
exec(open("research/money_v3/hundred/h4_options/b5.py").read().split("grid = [")[0])
from research.money_v3.hundred.h4_options.common import collect, H
PICK = (10, 1, 2, 7, 0, 0, 1, "liquid", 0); DIST, HR = .06, .5
def h20(cost):
    z = go(PICK, cost=cost); t = z["t"]; exp = t.iloc[z["idx"]].groupby("date").expiry.first()
    hr = np.zeros(len(exp)); hg = np.zeros((len(exp), H0, NM_))
    for n_, (dt, e) in enumerate(exp.items()):
        d0 = days.get_indexer([dt])[0]; ei = int(days.searchsorted(e, "right") - 1); f = fwd("NIFTY", ei, d0); K = f and strike("NIFTY", ei, d0, "PE", f[0] * (1 - DIST))
        if not K: continue
        S0 = spot["NIFTY"][d0]; p0 = quote("NIFTY", ei, d0, "PE", K)[4]; p1 = value("NIFTY", ei, ei - 1, "PE", K)[0]; n = LOTVAL / S0
        hr[n_] = (p1 - p0 - (option(p0, n, "B", cost) + option(p1, n, "S", cost) + (cost - 1) * (option(p0, n, "B", 0) + option(p1, n, "S", 0))) / n) / S0
        for j in range(min(ei - 1 - d0, H0)):
            hg[n_, j] = -(np.maximum(K - spot["NIFTY"][d0 + j] * (1 + MOVES), 0) - value("NIFTY", ei, d0 + j, "PE", K)[0]) / S0
    return z["ser"] + HR * hr, float((z["Gd"] + HR * hg).max())
z1, z2 = go(PICK), go(PICK, cost=2.0)
def put(id_, tr, te, x2tr, x2te, note):
    j = json.loads((H / f"res_{id_}.json").read_text()); j.update(train=tr, test=te, x2_train=x2tr, x2_test=x2te, note=note, verdict="shelf"); (H / f"res_{id_}.json").write_text(json.dumps(j, default=float))
put("h19", z1["tr"], z1["te"], z2["tr"], z2["te"], "SEEN data. E-10 to E-1; 1x straddle; 7 liquid names; gap checked nightly; 7 one-lot names do not fit")
(s1, g1), (s2, _) = h20(1.0), h20(2.0); tr, te = split(s1, g1, .22); x = split(s2, g1, .22)
put("h20", tr, te, x[0], x[1], "SEEN data. h19 book + NIFTY 6% OTM monthly put 0.5x notional; nightly gap")
for i, v in (("h09", "fail"), ("h15", "fail"), ("h18", "fail"), ("h08", "fail")):
    p = H / f"res_{i}.json"; j = json.loads(p.read_text()); j["verdict"] = v; p.write_text(json.dumps(j, default=float))
collect()
print("h20 train", round(tr["rs"]), "test", round(te["rs"]), round(te["flat"]), "x2", round(x[1]["rs"]), "gap", round(g1, 3), "notional", round(tr["L"] * 21, 1), "t", round(tr["t"], 1), round(te["t"], 1), "dd", round(tr["dd"], 3), round(te["dd"], 3))
