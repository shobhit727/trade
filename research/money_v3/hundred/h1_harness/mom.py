"""H05: momentum30 replica net of delivery costs, dividends and tax on Rs 21L, vs NIFTY500 / Momentum30 TR (price + dy), and the bridge to money_v2 V4."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).parent; ROOT = HERE.parents[3]; sys.path[:0] = [str(HERE), str(ROOT)]
import rec
from research.money_v2.stocks import load
from research.money_v2 import costs
P = load(); c = P["close"].astype("float64"); cal = c.index; val = P["value"].astype("float64")
me = pd.Series(cal, index=cal).groupby(cal.to_period("M")).last().values
cm = c.ffill(limit=10).loc[me]; here = c.loc[me].notna()
vm = val.rolling(126, min_periods=80).median().loc[me]
dr = c.pct_change(fill_method=None); vol = dr.rolling(250, min_periods=150).std().loc[me]; vol1 = vol
m121 = cm.shift(1) / cm.shift(12) - 1; m6 = cm / cm.shift(6) - 1; m12 = cm / cm.shift(12) - 1
px = c.ffill().loc[me]
ew500 = (1 + dr.where((val.rolling(126, min_periods=80).median().rank(axis=1, ascending=False) <= 500).shift(1, fill_value=False)).clip(-.5, .5).mean(axis=1).fillna(0)).cumprod()
gate_on = (ew500 > ew500.rolling(200).mean()).loc[me]
z = lambda x: (x - x.mean()) / x.std()
def scores(i, cfg):
    u = (vm.iloc[i].rank(ascending=False) <= 200) if cfg["uni"] == "top200" else (vm.iloc[i] > 5e7)
    u &= here.iloc[i]
    if cfg["sig"] == "121": s = (m121.iloc[i] / vol.iloc[i])[u]
    else: s = z((m6.iloc[i] / vol.iloc[i])[u].dropna()) + z((m12.iloc[i] / vol.iloc[i])[u].dropna())
    s = s.replace([np.inf, -np.inf], np.nan).dropna()
    if cfg["lowvol"]: s = z(s) + z(-vol.iloc[i][s.index])
    return s.sort_values(ascending=False)
def sim(a, b, n=30, every=6, uni="top200", sig="121", lowvol=False, keep=0, gate=False, divy=.012, costm=1.0, tax=True):
    i0 = np.searchsorted(me, np.datetime64(a)); i1 = np.searchsorted(me, np.datetime64(b), side="right") - 1
    cash = 21e5; H = {}; fy = None; st = lt = 0.0; cf = 0.0; curve = []; dates = []; paid = 0.0; traded = 0.0
    def sell(s, q, price, t):
        nonlocal cash, st, lt, paid, traded
        fee = costs.equity(price, q, "S", False, 10) * costm; cash += price * q - fee; paid += fee; traded += price * q
        lots = H[s]; left = q; fu = fee / q
        while left > 1e-9 and lots:
            lq, lp, lt0 = lots[0]; u = min(lq, left); g = u * (price - lp - fu)
            if (t - lt0).days > 365: lt += g
            else: st += g
            left -= u
            if lq - u <= 1e-9: lots.pop(0)
            else: lots[0] = (lq - u, lp, lt0)
        if not lots: del H[s]
    def settle():
        nonlocal st, lt, cf, cash
        if not tax: st = lt = 0; return
        S_, L = st, lt
        if S_ < 0: L += S_; S_ = 0
        if L < 0: S_ = max(S_ + L, 0) if S_ else 0; loss = min(st + lt, 0); L = 0
        else: loss = 0
        use = min(cf, S_); S_ -= use; cf -= use; use = min(cf, L); L -= use; cf -= use; cf += -loss
        cash -= S_ * .208 + max(L - 1.25e5, 0) * .13; st = lt = 0
    for i in range(i0, i1 + 1):
        t = pd.Timestamp(me[i]); y = t.year + (t.month > 3)
        if fy is not None and y != fy: settle()
        fy = y
        if i > i0:
            d = sum(q * px.iloc[i - 1][s] for s, l in H.items() for q, _, _ in l) * divy / 12 * (1 - .312 if tax else 1)
            cash += d + max(cash, 0) * .06 / 12 * (1 - .312 if tax else 1)
        price = px.iloc[i]; value = cash + sum(q * price[s] for s, l in H.items() for q, _, _ in l)
        for s in list(H):                      # stopped trading: exit at half the last price
            if not here.iloc[max(i - 1, 0)][s] and not here.iloc[i][s]: sell(s, sum(l[0] for l in H[s]), price[s] * .5, t)
        off = gate and not gate_on.iloc[i]
        if off:
            for s in list(H): sell(s, sum(l[0] for l in H[s]), price[s], t)
        elif (i - i0) % every == 0 or (gate and not H):
            sc = scores(i, dict(uni=uni, sig=sig, lowvol=lowvol))
            old = [s for s in H if keep and s in sc.index[:keep]]
            pick = (old + [s for s in sc.index if s not in old])[:n]
            tgt = {s: value * .995 / len(pick) for s in pick}
            for s in list(H):
                q = sum(l[0] for l in H[s]); over = q - tgt.get(s, 0) / price[s]
                if over > 1e-9: sell(s, over, price[s], t)
            for s, v in tgt.items():
                have = sum(l[0] for l in H.get(s, [])) * price[s]; buy = min(v - have, cash)
                if buy > 500:
                    q = buy / price[s]; fee = costs.equity(price[s], q, "B", False, 10) * costm; cash -= buy + fee; paid += fee; traded += buy
                    H.setdefault(s, []).append((q, price[s] + fee / q, t))
        curve.append(cash + sum(q * price[s] for s, l in H.items() for q, _, _ in l)); dates.append(t)
    for s in list(H): sell(s, sum(l[0] for l in H[s]), px.iloc[i1][s], pd.Timestamp(me[i1]))
    settle(); x = pd.Series(curve, index=dates); yrs = (x.index[-1] - x.index[0]).days / 365.25
    r = x.pct_change().dropna(); e = x / x.cummax() - 1
    return dict(cagr=((cash / 21e5) ** (1 / yrs) - 1) * 100, t=r.mean() / r.std() * len(r) ** .5, dd=e.min() * 100, cost=paid / yrs, turn=traded / yrs / x.mean() / 2, yrs=yrs)
ix = pd.concat([pd.read_parquet(f, columns=["date", "index", "close", "dy"]) for f in sorted((ROOT / "data/nse_full").glob("idx_*.parquet"))])
ix["k"] = ix["index"].astype(str).str.lower().str.replace("s&p ", "").str.replace("cnx", "nifty").str.replace(" ", ""); ix["date"] = pd.to_datetime(ix.date)
def index(name, a, b):
    s = ix[ix.k == name].drop_duplicates("date").set_index("date").sort_index().loc[a:b]; y = (s.index[-1] - s.index[0]).days / 365.25
    pr = (float(s.close.iloc[-1]) / float(s.close.iloc[0])) ** (1 / y) - 1; dy = pd.to_numeric(s.dy, errors="coerce").mean() / 100
    tr = (1 + pr) * (1 + dy) - 1; end = 21e5 * (1 + tr - .004) ** y; end -= max(end - 21e5 - 1.25e5, 0) * .13
    return dict(price=pr * 100, tr=tr * 100, post=((end / 21e5) ** (1 / y) - 1) * 100, start=str(s.index[0].date()))
rows = []
def add(variant, r, note):
    rows.append(dict(id="H05", variant=variant, n_variants=1, t_test=round(r["t"], 2), Rs_after_tax=round(r["cagr"] / 100 * 21e5), maxDD=round(r["dd"], 1), verdict="info", note=note)); print(variant, note); rec.rec(rows)
for nm, a, b in (("full2007", "2007-01-01", "2026-12-31"), ("prelaunch", "2016-07-01", "2020-08-31"), ("postlaunch", "2020-09-01", "2026-12-31"), ("v4test", "2022-01-01", "2026-12-31")):
    r = sim(a, b); g = sim(a, b, costm=0, tax=False); n = index("nifty500", a, b)
    try: m = index("nifty200momentum30", a, b) if a >= "2016" else None
    except Exception: m = None
    add("replica_" + nm, r, f"{a[:7]}..{b[:7]} replica after cost+tax CAGR {r['cagr']:.1f}% (gross with div {g['cagr']:.1f}%, DD {r['dd']:.0f}%, turnover {r['turn']:.2f}x/yr, costs Rs {r['cost']:.0f}/yr); "
        f"NIFTY500 TR {n['tr']:.1f}% after tax {n['post']:.1f}%" + (f"; Mom30 TR {m['tr']:.1f}% after tax {m['post']:.1f}% (from {m['start']})" if m else "; Mom30 index data starts 2016-07"))
cfg = {}
for nm, kw in (("a_replica", {}), ("b_monthly", dict(every=1)), ("c_6+12m", dict(sig="612")), ("d_lowvol", dict(lowvol=True)), ("e_universe>5cr", dict(uni="5cr")), ("f_25names_keep50", dict(n=25, keep=50)), ("g_gate200dma_V4like", dict(gate=True)), ("h_V4like_no_dividends", dict(divy=0))):
    cfg.update(kw); r = sim("2022-01-01", "2026-12-31", **cfg); add("bridge_" + nm, r, f"2022-26 cumulative change -> after-tax CAGR {r['cagr']:.1f}% DD {r['dd']:.0f}% turnover {r['turn']:.2f}x cost Rs {r['cost']:.0f}/yr")
for nm, kw in (("semiannual_no_lowvol_top200_monthstart_shift3", {}),):
    out = []
    for off in range(6):
        out.append(sim(str(pd.Timestamp("2021-12-01") + pd.DateOffset(months=off))[:10], "2026-12-31")["cagr"])
    add("replica_2022_rebalance_phase", sim("2022-01-01", "2026-12-31"), f"6 start months: after-tax CAGR min {min(out):.1f} median {np.median(out):.1f} max {max(out):.1f}%")
