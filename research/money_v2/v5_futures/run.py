"""Futures-side families A-F. `python run.py` -> TRAIN table for every config, freeze one per family, TEST it once.
TRAIN 2010-2018, TEST 2019-2026 (task split). Signals at close t trade at close t+1 unless the rule needs no price."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[3]; sys.path.insert(0, str(ROOT))
from research.money_v2 import costs as K
from research.money_v2.stocks import load
D, HERE, CAP = ROOT / "data/nse_full", Path(__file__).parent, K.CAPITAL
TR, TE = slice("2010-01-01", "2018-12-31"), slice("2019-01-01", "2026-12-31")
rng = np.random.default_rng(7); NNULL = 200

# ---------- data ----------
def fut_cache():
    c = D / "v5_fut.parquet"
    if c.exists(): return pd.read_parquet(c)
    cm = pd.concat([pd.read_parquet(f, columns=["date", "symbol", "isin"]) for f in sorted(D.glob("cm_*.parquet"))]).dropna()
    cm["symbol"] = cm.symbol.astype(str).str.strip(); cm = cm.sort_values("date")
    last = cm.drop_duplicates("isin", keep="last").set_index("isin").symbol
    ren = cm.groupby("symbol").isin.last().map(last)
    cols = ["date", "inst", "symbol", "expiry", "open", "close", "settle", "contracts", "oi", "lot"]
    x = pd.concat([y[y.inst.isin(["FUTSTK", "FUTIDX"])] for y in (pd.read_parquet(f, columns=cols) for f in sorted(D.glob("fo_*.parquet")))])
    x["symbol"] = x.symbol.astype(str).str.strip()
    x["symbol"] = np.where(x.inst == "FUTSTK", x.symbol.map(ren).fillna(x.symbol), x.symbol)
    x = x.drop_duplicates(["date", "symbol", "expiry"]); x.to_parquet(c); return x

P = load(); X = fut_cache()
X["settle"] = X.settle.where(X.settle > 0, X.close)
X = X.sort_values(["symbol", "date", "expiry"]).reset_index(drop=True)
X["rank"] = X.groupby(["symbol", "date"]).cumcount()          # 0 = front
g = X.groupby(["symbol", "expiry"])
X["r"] = X.settle / g.settle.shift(1) - 1
dates = pd.DatetimeIndex(np.sort(X.date.unique())); dates = dates[dates >= "2009-01-01"]
ev = P["events"]; evm = pd.DataFrame(False, P["close"].index, P["close"].columns)
for d, s in zip(ev.date, ev.symbol): evm.at[d, s] = True
syms = sorted(set(X.symbol[X.inst == "FUTSTK"]) & set(P["close"].columns))
def al(df, cols=syms): return df.reindex(index=dates, columns=cols)
EV = al(evm).fillna(False).astype(bool).to_numpy()
C, O, RAW, VAL = (al(P[k]).astype(float) for k in ("close", "open", "raw", "value"))
def piv(df, v, cols=syms): return df.pivot(index="date", columns="symbol", values=v).reindex(index=dates, columns=cols)
S = X[(X.inst == "FUTSTK")]
# return on day t of the contract that was front at t-1 (nearest expiry after t-1)
def heldret(df, cols):
    prev = df.date.map(pd.Series(dates[:-1], index=dates[1:]))
    y = df[(df.expiry > prev) & df.r.notna()].drop_duplicates(["symbol", "date"])   # sorted by expiry
    return piv(y, "r", cols)
R = heldret(S, syms)
R = R.mask((R.abs() > .5) | EV, 0.0)
F0 = S[S["rank"] == 0]
FV = piv(F0, "contracts"); 
# liquid: top-N by trailing 60d cash value, future traded; known at t
tv = VAL.rolling(60, min_periods=40).median()
def liquid(n): return (tv.rank(axis=1, ascending=False) <= n) & (FV.rolling(20, min_periods=15).min() > 0)
LIQ = liquid(100)
NI = heldret(X[(X.inst == "FUTIDX") & X.symbol.isin(["NIFTY", "BANKNIFTY"])], ["NIFTY", "BANKNIFTY"])

def fc(n, bps): return (K.future(n, 1, "B", bps) + K.future(n, 1, "S", bps)) / 2 / n     # one-way fraction
def ec(n, side): return K.equity(n, 1, side, False, 5) / n
CF, CI = fc(7e5, 3), fc(1.6e6, 1)

# ---------- reporting ----------
def stats(pnl, cost, sl):
    p, c = pnl.loc[sl], cost.loc[sl]; net = p - c
    yr = net.groupby(net.index.year).sum(); n = len(net) / 250
    cum = net.cumsum(); m = net.resample("ME").sum(); w = net.resample("W").sum()
    t = w.mean() / w.std() * np.sqrt(len(w)) if w.std() > 0 else 0
    return dict(rs=net.sum() / n, at31=(yr - K.fo_tax(yr)).sum() / n, atslab=(yr - K.fo_tax(yr, 0)).sum() / n,
                dd=(cum - cum.cummax().clip(lower=0)).min() / CAP, wd=net.min() / CAP, wm=m.min() / CAP, t=t, x2=(net - c).sum() / n)

# ---------- B / C / D engine: weights (fraction of CAP) -> daily pnl ----------
def run_w(W, ret, rate, roll=True, lag=2):
    """W decided at close t; traded at close t+1; earns returns from t+2. Monthly roll = 2 extra orders."""
    H = W.shift(lag).fillna(0.0)
    pnl = (H * ret.fillna(0)).sum(axis=1) * CAP
    trade = H.diff().abs().fillna(H.abs())
    cost = trade.shift(-1).fillna(0).sum(axis=1) * CAP * rate
    if roll:
        m = pd.Series(dates.month, dates); cost = cost + (m != m.shift(1)) * H.abs().sum(axis=1) * CAP * rate * 2
    return pnl, cost

def topbot(score, uni, n, gross, freq):
    s = score.where(uni)
    hi = (s.rank(axis=1, ascending=False, method="first") <= n); lo = (s.rank(axis=1, method="first") <= n)
    W = (hi.astype(float) - lo.astype(float)) * gross / 2 / n
    W[s.count(axis=1) < 2 * n + 10] = 0.0
    if freq == "M": key = dates.to_period("M")
    else: key = dates.to_period("W")
    reb = pd.Series(key, index=dates); reb = reb != reb.shift(-1)          # last day of period (calendar known)
    return W.where(reb, axis=0).ffill().fillna(0.0)

LR = np.log1p(R.fillna(0)); have = R.notna().rolling(250, min_periods=1).sum()
def mom(L, skip=21): return (LR.rolling(L).sum() - LR.rolling(skip).sum()).where(have >= L * .8)
# carry: annualised discount of front future to cash (dte>=5); high = future cheap
b = S[(S.contracts > 0)].copy(); b["dte"] = (b.expiry - b.date).dt.days
b = b[b.dte >= 7].drop_duplicates(["symbol", "date"])
FC, DTE = piv(b, "close"), piv(b, "dte")
BASIS = (FC / RAW - 1) * 365 / DTE
BASIS = BASIS.where(BASIS.abs() < 1.0)
OI = S.groupby(["date", "symbol"]).oi.sum().unstack().reindex(index=dates, columns=syms)
dOI = (OI / OI.shift(5) - 1).where(~pd.DataFrame(EV, dates, syms).rolling(6, min_periods=1).max().astype(bool))
W5 = LR.rolling(5).sum()

cfg = {}   # name -> (family, pnl, cost, extra)
def add(fam, name, pc, extra=None): cfg[name] = (fam, pc[0], pc[1], extra)

B_SIG = {"B_mom12_1_M": (mom(250), "M"), "B_mom6_1_M": (mom(125), "M"), "B_rev1w_W": (-W5, "W"), "B_carry_W": (-BASIS.rolling(5, min_periods=3).mean(), "W"),
         "B_carry_M": (-BASIS.rolling(20, min_periods=10).mean(), "M"), "B_oi_W": (dOI * np.sign(W5), "W"), "B_oi_contra_W": (-dOI, "W")}
for k, (sc, fq) in B_SIG.items(): add("B", k, run_w(topbot(sc, LIQ, 3, 2.0, fq), R, CF), (sc, fq))

# C: trend, month end
me = pd.Series(dates.to_period("M"), index=dates); me = me != me.shift(-1)
def monthly(W): return W.where(me, axis=0).ffill().fillna(0.0)
NL = np.log1p(NI.fillna(0)); NPX = NL.cumsum()
for name, sig, idx, lev in [("C_nifty_12m_LS", np.sign(NL.rolling(250).sum()), ["NIFTY"], 1.5), ("C_nifty_12m_LF", (NL.rolling(250).sum() > 0) * 1., ["NIFTY"], 1.5),
                           ("C_nifty_6m_LF", (NL.rolling(125).sum() > 0) * 1., ["NIFTY"], 1.5), ("C_nifty_200d_LF", (NPX > NPX.rolling(200).mean()) * 1., ["NIFTY"], 1.5),
                           ("C_nif_bnf_12m_LS", np.sign(NL.rolling(250).sum()), ["NIFTY", "BANKNIFTY"], 1.5)]:
    W = monthly(sig[idx].fillna(0) * lev / len(idx)); add("C", name, run_w(W, NI[idx], CI), (W, idx))
s12 = mom(250, 0); big = (tv.where(LIQ).rank(axis=1, ascending=False) <= 6)
W = monthly((np.sign(s12) * big).fillna(0) * 2.0 / 6); add("C", "C_stk6_12m_LS", run_w(W, R, CF), (W, None))

# D: overnight. decided before the close of t (uses opens up to t), buy close t, sell open t+1
FO = piv(F0, "open"); FCL = piv(F0, "close"); FEXP = piv(F0, "expiry")
def overnight_ret(Fo, Fc, Exp):
    same = Exp.shift(-1) == Exp
    r = Fo.shift(-1) / Fc - 1
    return r.where(same & (Fo.shift(-1) > 0) & (Fc > 0))     # indexed at entry day; expiry nights skipped
ON_F = overnight_ret(FO, FCL, FEXP).mask(pd.DataFrame(EV, dates, syms).shift(-1, fill_value=False)).mask(lambda z: z.abs() > .4)
ON_C = (O.shift(-1) / C - 1).mask(pd.DataFrame(EV, dates, syms).shift(-1, fill_value=False)).mask(lambda z: z.abs() > .4)
PAST_ON = (O / C.shift(1) - 1).mask(EV).mask(lambda z: z.abs() > .4)
def over_w(score, uni, n, gross):
    s = score.where(uni); w = (s.rank(axis=1, ascending=False, method="first") <= n) & (s > 0)
    return w.astype(float) * gross / n
def run_on(W, ret, buy, sell):
    W = W.where(ret.notna(), 0.0)
    pnl = (W * ret.fillna(0)).sum(axis=1) * CAP; cost = W.sum(axis=1) * CAP * (buy + sell)
    return pnl.shift(1).fillna(0), cost.shift(1).fillna(0)
fb, fs = K.future(7e5, 1, "B", 5) / 7e5, K.future(7e5, 1, "S", 5) / 7e5
ULIQ = LIQ.shift(1).fillna(False).astype(bool)
for L in (20, 60, 250):
    sc = PAST_ON.rolling(L, min_periods=int(L * .8)).mean()
    add("D", f"D_fut_on{L}", run_on(over_w(sc, ULIQ, 3, 1.0), ON_F, fb, fs), (sc, ON_F, fb + fs))
sc60 = PAST_ON.rolling(60, min_periods=48).mean()
add("D", "D_cash_on60", run_on(over_w(sc60, ULIQ, 3, 1.0), ON_C, ec(7e5, "B"), ec(7e5, "S")), (sc60, ON_C, ec(7e5, "B") + ec(7e5, "S")))
I0 = X[(X.inst == "FUTIDX") & (X.symbol == "NIFTY") & (X["rank"] == 0)].set_index("date").reindex(dates)
NON = overnight_ret(I0.open, I0.close, I0.expiry)
ib, isl = K.future(1.6e6, 1, "B", 1) / 1.6e6, K.future(1.6e6, 1, "S", 1) / 1.6e6
add("D", "D_nifty_overnight", run_on(NON.notna().to_frame("n") * 1.5, NON.to_frame("n"), ib, isl), None)

# E: calendar windows on NIFTY future (positions known in advance, no price needed)
M = pd.Series(dates.to_period("M"), index=dates)
fromstart = M.groupby(M).cumcount(); fromend = M.groupby(M).cumcount(ascending=False)
exp_days = pd.DatetimeIndex(sorted(set(I0.expiry.dropna())))
pos_of = np.searchsorted(dates, exp_days)
def window_exp(lo, hi):
    h = np.zeros(len(dates))
    for p in pos_of:
        if p < len(dates): h[max(0, p + lo):p + hi + 1] = 1
    return pd.Series(h, dates)
def run_h(h):    # h[t]=1: hold over the return of day t
    pnl = h * NI.NIFTY.fillna(0) * CAP * 1.5
    ch = h.diff().abs().fillna(0)
    return pnl, ch.shift(-1).fillna(0) * CAP * 1.5 * CI
for name, h in [("E_turn_last2_first3", ((fromend < 2) | (fromstart < 3)) * 1.), ("E_turn_last1_first3", ((fromend < 1) | (fromstart < 3)) * 1.),
               ("E_turn_last4_first3", ((fromend < 4) | (fromstart < 3)) * 1.), ("E_expiryweek_long", window_exp(-4, 0)), ("E_after_expiry_long", window_exp(1, 5))]:
    add("E", name, run_h(h), h)

# F: gap > 4% with value > 3x 60d median; enter close t+1
gap = (O / C.shift(1) - 1).mask(EV)
surge = VAL > 3 * tv.shift(1)
base = (tv.shift(1) > 2.5e8) & surge
cols_all = P["close"].columns
Ca, Oa, Va = (P[k].reindex(dates).astype(float) for k in ("close", "open", "value"))
EVa = evm.reindex(dates).fillna(False).astype(bool)
tva = Va.rolling(60, min_periods=40).median().shift(1)
gapa = (Oa / Ca.shift(1) - 1).mask(EVa)
liqa = (tva > 2.5e8) & (Va > 3 * tva) & ~P["be"].reindex(dates).fillna(True).astype(bool)
UP = (gapa > .04) & liqa
DN = (gap < -.04) & base & (FV > 0)
RC = (Ca / Ca.shift(1) - 1).mask(EVa).mask(lambda z: z.abs() > .6)
RCa = RC.fillna(0).to_numpy(); RFa = R.fillna(0).to_numpy()
def slots(sig, rank, hold, nslot):
    """boolean signal at t -> holding matrix (return days t+2..t+1+hold), at most nslot open, biggest surge first."""
    s = sig.to_numpy(); rk = rank.to_numpy(); H = np.zeros(s.shape, np.float32); busy = {}; trades = []
    for t in range(len(dates) - 2):
        for k in [k for k, e in busy.items() if e <= t + 1]: del busy[k]
        free = nslot - len(busy)
        if free <= 0: continue
        c = [j for j in np.flatnonzero(s[t]) if j not in busy]
        for j in sorted(c, key=lambda j: -np.nan_to_num(rk[t, j]))[:free]:
            busy[j] = t + 1 + hold; H[t + 2:t + 2 + hold, j] = 1; trades.append((t, j))
    return H, trades
rkL = Va / tva; rkS = VAL / tv.shift(1)
def run_F(hold, side):
    pnl = np.zeros(len(dates)); cost = np.zeros(len(dates)); info = {}
    for leg, sig, rk, ret, n, size, ob, cl in [("L", UP, rkL, RCa, 5, 3e5, ec(3e5, "B"), ec(3e5, "S")), ("S", DN, rkS, RFa, 2, 7e5, K.future(7e5, 1, "S", 5) / 7e5, K.future(7e5, 1, "B", 5) / 7e5)]:
        if leg not in side: continue
        H, tr = slots(sig, rk, hold, n)
        pnl += (H * ret).sum(1) * size * (1 if leg == "L" else -1)
        for t, j in tr:
            cost[t + 1] += size * ob; e = min(t + 1 + hold, len(dates) - 1); cost[e] += size * cl
        if leg == "S":
            m = dates.month.to_numpy(); cost[1:] += (m[1:] != m[:-1]) * H[1:].sum(1) * size * CF * 2
        info[leg] = (H, tr, ret, size)
    return (pd.Series(pnl, dates), pd.Series(cost, dates)), info
for hold in (5, 10, 20, 40): 
    pc, info = run_F(hold, "LS"); add("F", f"F_gap_both_{hold}d", pc, info)
for side, nm in (("L", "F_gap_long_20d"), ("S", "F_gap_short_20d")):
    pc, info = run_F(20, side); add("F", nm, pc, info)

# ---------- A: cash-futures arbitrage and calendar spreads ----------
last = X.groupby(["symbol", "expiry"]).date.max()
Sx = S[S.symbol.isin(syms)].copy()
di = pd.Series(np.arange(len(dates)), dates); Sx = Sx[Sx.date.isin(dates)]
Sx["i"] = di.reindex(Sx.date).to_numpy(); Sx["j"] = pd.Index(syms).get_indexer(Sx.symbol)
Sx["end"] = last.reindex(pd.MultiIndex.from_frame(Sx[["symbol", "expiry"]])).to_numpy()
Sx = Sx[(Sx.expiry <= dates[-1])]; Sx["ie"] = di.reindex(Sx.end).to_numpy()
Sx = Sx.dropna(subset=["ie"]); Sx["ie"] = Sx.ie.astype(int)
Sx = Sx.sort_values(["i", "j", "expiry"])
nxt = Sx.groupby(["symbol", "expiry"])[["close", "settle", "contracts"]].shift(-1)
for c_ in ("close", "contracts"): Sx["n" + c_] = nxt[c_]
RW, liqn, CUM = RAW.to_numpy(), LIQ.to_numpy(), pd.DataFrame(EV).cumsum().to_numpy()
ebuy, esell = ec(8.75e5, "B"), ec(8.75e5, "S"); fsell, fbuy = K.future(8.75e5, 1, "S", 3) / 8.75e5, K.future(8.75e5, 1, "B", 3) / 8.75e5
COSTA = ebuy + esell + fsell + fbuy
i, j, ie = Sx.i.to_numpy(), Sx.j.to_numpy(), Sx.ie.to_numpy()
i1 = np.minimum(i + 1, len(dates) - 1)
Sx["S0"] = RW[i, j]; Sx["dte"] = (Sx.expiry - Sx.date).dt.days
# entry at t+1 close
key = Sx.set_index(["symbol", "expiry", "i"])[["close", "contracts"]]
q = key.reindex(pd.MultiIndex.from_arrays([Sx.symbol, Sx.expiry, i + 1]))
Sx["F1"], Sx["V1"], Sx["S1"] = q.close.to_numpy(), q.contracts.to_numpy(), RW[i1, j]
Sx = Sx[liqn[i, j] & (Sx.contracts > 0) & (Sx.V1 > 0) & (Sx.ie > Sx.i + 2) & (Sx.S0 > 0) & (Sx.S1 > 0)].copy()
i, j, ie = Sx.i.to_numpy(), Sx.j.to_numpy(), Sx.ie.to_numpy()
Sx = Sx[(CUM[ie, j] - CUM[i, j]) == 0].copy()                       # no corporate action in the holding window
Sx["yld"] = (Sx.close / Sx.S0 - 1 - COSTA) * 365 / Sx.dte
Sx = Sx[(Sx.close / Sx.S0 - 1).abs() < .12]
FS = {k: (v.settle.to_numpy(), v.i.to_numpy()) for k, v in S.assign(i=di.reindex(S.date).to_numpy()).dropna(subset=["i"]).astype({"i": int}).groupby(["symbol", "expiry"])}
def path(sym, exp, a, z):
    v, ii = FS[(sym, exp)]; s = pd.Series(v, ii).reindex(range(a, z + 1)).ffill().bfill(); return np.array(s, dtype=float)
RWf = pd.DataFrame(RW).ffill().to_numpy()

def pick(c, nslot, order):
    """c sorted by signal day; take best `order` first while a slot is free."""
    busy = []; out = []
    for t, grp in c.sort_values(["i", order], ascending=[True, False]).groupby("i", sort=True):
        busy = [b_ for b_ in busy if b_[0] > t + 1]; held = {b_[1] for b_ in busy}
        for row in grp.itertuples():
            if len(busy) >= nslot: break
            if row.j in held: continue
            busy.append((row.ie, row.j)); held.add(row.j); out.append(row)
    return out
def run_arb(thr, mindte=7, nslot=2):
    size = CAP / 1.2 / nslot
    pnl = np.zeros(len(dates)); cost = np.zeros(len(dates)); tr = pick(Sx[(Sx.yld > thr) & (Sx.dte >= mindte)], nslot, "yld")
    for r in tr:
        a, z = r.i + 1, r.ie
        s = RWf[a:z + 1, r.j].copy(); f = path(r.symbol, r.expiry, a, z); f[0] = r.F1; s[0] = r.S1; f[-1] = s[-1]
        pnl[a + 1:z + 1] += size * (np.diff(s) - np.diff(f)) / r.S1
        cost[a] += size * (ebuy + fsell); cost[z] += size * (esell + fbuy)
    return (pd.Series(pnl, dates), pd.Series(cost, dates)), tr
for thr in (.065, .10, .15):
    pc, tr = run_arb(thr); add("A", f"A_arb_net>{thr:.1%}", pc, tr)
# calendar: spread = next/near - 1, annualised over the month gap; exit at near expiry
Cal = Sx[(Sx.ncontracts > 0)].copy()
nx = S.set_index(["symbol", "date"]); nx = S[S["rank"] == 1].set_index(["symbol", "date"]).expiry
Cal = Cal.merge(S[S["rank"] == 0][["symbol", "date", "expiry"]], on=["symbol", "date", "expiry"])   # near leg = front month
Cal["nexp"] = nx.reindex(pd.MultiIndex.from_frame(Cal[["symbol", "date"]])).to_numpy()
Cal = Cal.dropna(subset=["nexp", "nclose"])
Cal["sp"] = (Cal.nclose / Cal.close - 1) * 365 / (Cal.nexp - Cal.expiry).dt.days
q = key.reindex(pd.MultiIndex.from_arrays([Cal.symbol, Cal.nexp, Cal.i + 1]))
Cal["N1"], Cal["NV1"] = q.close.to_numpy(), q.contracts.to_numpy()
Cal = Cal[(Cal.NV1 > 0) & (Cal.sp.abs() < 1)]
cs_, cb_ = K.future(7e5, 1, "S", 5) / 7e5, K.future(7e5, 1, "B", 5) / 7e5
def run_cal(mask, sign, nslot=4, size=7e5):
    """sign +1: long near / short next (spread rich). -1: reverse (short near / long next)."""
    c = Cal[mask(Cal.sp)].assign(rank_=lambda z: sign * z.sp)
    pnl = np.zeros(len(dates)); cost = np.zeros(len(dates)); tr = pick(c, nslot, "rank_")
    for r in tr:
        a, z = r.i + 1, r.ie
        n = path(r.symbol, r.expiry, a, z); m = path(r.symbol, r.nexp, a, z); n[0] = r.F1; m[0] = r.N1
        pnl[a + 1:z + 1] += sign * size * (np.diff(n) - np.diff(m)) / r.F1
        cost[a] += 2 * size * (cs_ + cb_) / 2; cost[z] += 2 * size * (cs_ + cb_) / 2
    return (pd.Series(pnl, dates), pd.Series(cost, dates)), (tr, c, sign)
for nm, mask, sign in [("A_cal_rich>12%", lambda s: s > .12, 1), ("A_cal_rich>20%", lambda s: s > .20, 1), ("A_cal_reverse<0%", lambda s: s < 0, -1), ("A_cal_reverse<-10%", lambda s: s < -.10, -1)]:
    pc, info = run_cal(mask, sign); add("A", nm, pc, info)

# ---------- TRAIN: all configs, freeze one per family ----------
assert len(cfg) <= 40
train = {n: stats(c[1], c[2], TR) for n, c in cfg.items()}
tab = pd.DataFrame(train).T
print(f"configs={len(cfg)}\nTRAIN 2010-2018 (Rs/yr)\n", tab[["rs", "at31", "x2", "dd", "t"]].round(2).to_string())
froz = {f: max((n for n in cfg if cfg[n][0] == f), key=lambda n: train[n]["t"]) for f in "ABCDEF"}
print("FROZEN", froz)

# ---------- null (TEST, frozen only): p = share of random draws whose TEST net >= actual ----------
def net(pc): return (pc[0] - pc[1]).loc[TE].sum()
def null_p(n):
    fam, pnl, cost, x = cfg[n]; real = net((pnl, cost)); nte = []
    for _ in range(NNULL):
        if fam == "B":
            sc, fq = x; z = pd.DataFrame(rng.random(sc.shape), dates, syms).where(sc.notna())
            v = net(run_w(topbot(z, LIQ, 3, 2.0, fq), R, CF))
        elif fam == "C":
            W, idx = x; k = int(rng.integers(250, len(dates) - 250))
            Wn = pd.DataFrame(np.roll(W.to_numpy(), k, axis=0), dates, W.columns)
            v = net(run_w(Wn, R if idx is None else NI[idx], CF if idx is None else CI))
        elif fam == "D":
            if x is None: v = net((pnl * 0, cost * 0))
            else:
                sc, ret, rt = x; z = pd.DataFrame(rng.random(sc.shape), dates, syms).where(sc.notna())
                W = over_w(z, ULIQ, 3, 1.0).where(ret.notna(), 0.0)
                v = net((((W * ret.fillna(0)).sum(axis=1) * CAP).shift(1).fillna(0), (W.sum(axis=1) * CAP * rt).shift(1).fillna(0)))
        elif fam == "E":
            h = pd.Series(np.roll(x.to_numpy(), int(rng.integers(5, len(dates) - 5))), dates); v = net(run_h(h))
        elif fam == "F":
            tot = -cost.loc[TE].sum()
            for leg, (H, tr, ret, size) in x.items():          # same stock, random entry day, same holding time
                hold = int(n.split("_")[-1][:-1]); t = np.array([a for a, _ in tr]); jj = np.array([b_ for _, b_ in tr])
                sel = dates[t] >= pd.Timestamp("2019-01-01"); jj = jj[sel]
                valid = (Ca if leg == "L" else C).notna().to_numpy()
                i0 = int(np.searchsorted(dates, pd.Timestamp("2019-01-01")))
                for c_ in np.unique(jj):
                    days = np.flatnonzero(valid[i0:len(dates) - hold - 2, c_]) + i0
                    for d0 in rng.choice(days, (jj == c_).sum()):
                        tot += (1 if leg == "L" else -1) * size * ret[d0 + 2:d0 + 2 + hold, c_].sum()
            v = tot
        elif fam == "A":
            if n.startswith("A_cal"):
                tr, c, sign = x; pool = Cal.assign(rank_=rng.random(len(Cal))); pool = pool[rng.random(len(pool)) < len(c) / len(Cal)]
                te = pool[pool.date >= "2019-01-01"]; k_ = sum(r.date >= pd.Timestamp("2019-01-01") for r in tr)
                s_ = te.sample(min(k_, len(te)), random_state=int(rng.integers(1e9)))
                xe = key.reindex(pd.MultiIndex.from_arrays([s_.symbol, s_.nexp, s_.ie])).close.to_numpy()
                ne = key.reindex(pd.MultiIndex.from_arrays([s_.symbol, s_.expiry, s_.ie])).close.to_numpy()
                v = np.nansum(sign * 7e5 * ((ne - s_.F1.to_numpy()) - (xe - s_.N1.to_numpy())) / s_.F1.to_numpy()) - len(s_) * 7e5 * 2 * (cs_ + cb_)
            else:       # random liquid contract instead of the highest basis, same trade count
                k_ = sum(r.date >= pd.Timestamp("2019-01-01") for r in x)
                s_ = Sx[(Sx.date >= "2019-01-01") & (Sx.dte >= 7)].sample(k_, random_state=int(rng.integers(1e9)))
                v = (CAP / 2.4) * (s_.F1 / s_.S1 - 1 - COSTA).sum()
        nte.append(v)
    return (1 + sum(v >= real for v in nte)) / (1 + NNULL), float(np.median(nte))

bees = pd.concat([pd.read_parquet(f, columns=["date", "symbol", "close"], filters=[("symbol", "==", "NIFTYBEES")]) for f in sorted(D.glob("cm_*.parquet"))]).drop_duplicates("date").set_index("date").close.sort_index()
br = bees.pct_change(); br = br.where(br > -.5, (1 + br) * 10 - 1).loc[TE]
bc = br.add(1).cumprod(); print(f"\nBENCH TEST: NIFTYBEES CAGR {bc.iloc[-1] ** (250 / len(br)) - 1:.1%} maxDD {(bc / bc.cummax() - 1).min():.1%}; liquid 6.5% = Rs {CAP * .065:,.0f} pre-tax, {CAP * .065 * (1 - .312):,.0f} @31.2%")
res = {}
print("\nTEST 2019-2026, frozen only")
for f, n in froz.items():
    s = stats(cfg[n][1], cfg[n][2], TE); p, med = null_p(n)
    yr = (cfg[n][1] - cfg[n][2]).loc[TE]; yr = yr.groupby(yr.index.year).sum()
    res[n] = s
    print(f"{f} {n}: " + " ".join(f"{k}={v:,.2f}" for k, v in s.items()) + f" p={p:.3f} nullmedRs/yr={med / 8:,.0f}\n   years " + " ".join(f"{y}:{v / 1e3:.0f}k" for y, v in yr.items()))
    if s["at31"] > .12 * CAP and p < .05 and s["x2"] > 0:
        (cfg[n][1] - cfg[n][2]).rename("pnl").rename_axis("date").to_csv(HERE / "daily.csv"); print("   PASS -> daily.csv")

# ---------- extras: trade facts and lot reality ----------
for n in froz.values():
    if n.startswith("A_arb"):
        tr = [r for r in cfg[n][3] if r.date >= pd.Timestamp("2019-01-01")]; y = np.array([r.F1 / r.S1 - 1 - COSTA for r in tr]); d = np.array([(r.expiry - r.date).days for r in tr])
        print(f"arb TEST trades={len(tr)} mean net/trade={y.mean():.3%} annualised-while-invested={y.sum() / d.sum() * 365:.1%} days={d.mean():.0f} utilisation={d.sum() / (2 * 365 * 8):.0%}")
print(f"round-trip cost arb={COSTA:.3%} fut one-way stk={CF:.4%} fut overnight rt={fb + fs:.3%} cash overnight rt={ec(7e5,'B') + ec(7e5,'S'):.3%}")
lk = X[(X.inst == "FUTSTK") & (X.date == X.date[X.lot > 0].max()) & (X["rank"] == 0) & (X.lot > 0)]
v = lk.lot * lk.close; print(f"lot notional today ({lk.date.iloc[0].date() if len(lk) else None}): p10={v.quantile(.1):,.0f} med={v.median():,.0f} p90={v.quantile(.9):,.0f} n={len(v)}")
for n in ("D_fut_on20", "D_fut_on60", "D_fut_on250"):
    pn, c_ = cfg[n][1].loc[TE], cfg[n][2].loc[TE]; print(n, f"TEST gross Rs/yr={pn.sum() / 8:,.0f} cost Rs/yr={c_.sum() / 8:,.0f}")
