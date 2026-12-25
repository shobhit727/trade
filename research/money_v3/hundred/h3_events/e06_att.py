"""Second attack on E06, cached 1-min data only: same-stock control days, locked covers, liquidity, capacity, costs, 09:16 portfolio size."""
import pandas as pd, numpy as np, warnings; warnings.filterwarnings("ignore")
exec(open("e06_min.py").read().split("S = requests.Session()")[0])
r = []; ctl = []
evd = {}
for a, b in zip(t, s): evd.setdefault(b, set()).update(range(a - 2, a + 4))
with np.errstate(invalid="ignore"):
    band5 = pd.DataFrame(np.abs(R1)).rolling(120, min_periods=60).max().to_numpy() <= .052
for n in pick:
    day = dates[t[n] + 1]; code = isin.get((day, s[n])); f = D / f"{code}_{day.to_period('M')}.pkl"
    if code is None or not f.exists(): continue
    y = pd.read_pickle(f)
    for od, g in y.groupby(y.ts.dt.normalize()):
        i = dates.get_indexer([od])[0]
        if i < 0 or len(g) < 100: continue
        tt = (g.ts.dt.hour * 60 + g.ts.dt.minute).to_numpy(); o = g.o.to_numpy(); v = o * g.v.to_numpy()
        at = lambda hm: o[min(np.searchsorted(tt, hm), len(o) - 1)]
        x = {"t": i - 1, "s": s[n], "0916": -(at(915) / at(556) - 1), "0920": -(at(915) / at(560) - 1)}
        if i == t[n] + 1:
            lk = abs(xp[n] - CF[i, s[n]]) > 1e-9
            if lk: x["0916"], x["0920"] = -(xp[n] / at(556) - 1), -(xp[n] / at(560) - 1)
            x |= {"locked": lk, "adv": ADV[t[n], s[n]], "v5": v[(tt >= 556) & (tt < 561)].sum(), "fo": bool(fo_members()[t[n], s[n]]), "band5": bool(band5[t[n], s[n]]), "y": day.year}
            r.append(x)
        elif i not in evd[s[n]]: ctl.append(x)
r = pd.DataFrame(r); c = pd.DataFrame(ctl).drop_duplicates(["t", "s"])
def tc(v, d): u = v - v.mean(); g = u.groupby(d).sum(); return v.mean() / np.sqrt((g ** 2).sum()) * len(v)
for lbl, q, cq in (("all", r, c), ("non-F&O", r[~r.fo], c[c.s.isin(r[~r.fo].s)])):
    for col in ("0916", "0920"):
        print(f"{lbl} {col}: event {q[col].mean()*1e4:.1f} control {cq[col].mean()*1e4:.1f} diff {(q[col].mean()-cq[col].mean())*1e4:.1f} t(event-ctlmean)={tc(q[col]-cq[col].mean(), q.t):.1f} median {q[col].median()*1e4:.1f} win {(q[col]>0).mean():.2f}")
nf = r[~r.fo]
for lbl, q in (("adv>=10cr", nf[nf.adv >= 1e8]), ("adv<10cr", nf[nf.adv < 1e8]), ("5%-band proxy", nf[nf.band5]), ("not 5% band", nf[~nf.band5])):
    print(lbl, len(q), "0916", round(q["0916"].mean() * 1e4, 1), "t", round(tc(q["0916"], q.t), 1))
print("locked covers", int(r.locked.sum()), "worst %", round(r["0916"].min() * 100, 1), "| 09:16-09:21 traded Rs lakh median/p10", round(r.v5.median() / 1e5, 1), round(r.v5.quantile(.1) / 1e5, 1))
# 09:16 portfolio: 5 slots of 4.2L (cap 1% ADV), events taken per year from the full list
pos = pd.DataFrame({"t": t, "a": np.abs(react_[t, s]) if False else 0, "s": s, "size": np.minimum(2_100_000 / 5, .01 * ADV[t, s]), "fo": fo_members()[t, s]})
pos = pos[~pos.fo].groupby("t").head(5); yrs = (dates[-1] - dates[dates.searchsorted("2022-01-01")]).days / 365.25
turn = pos["size"].sum() / yrs
for col in ("0916", "0920"):
    for y_ in ((2022, 2023, 2024), (2025, 2026)):
        g = nf[nf.y.isin(y_)][col].mean() * 1e4
        print(f"non-F&O {col} {y_[0]}-{y_[-1]}: gross {g:.1f}bps -> pre-tax Rs/yr at slip 10/20/30 bps per side:", [round(turn * (g - 6 - 2 * k) / 1e4) for k in (10, 20, 30)])
print("non-F&O trades/yr", round(len(pos) / yrs), "mean size", round(pos["size"].mean()))
