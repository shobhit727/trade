"""Hourly crypto-perp study, six families, <=40 configs frozen on TRAIN, one per family run on TEST.

Run from repo root: PYTHONPATH=. python3 research/money_v2/v3_crypto_hourly/run.py
Conventions: a signal from bar t trades at open t+1; position [e, x) earns open e -> open x and pays
funding stamped in (e, x]. Dead bars (qv==0) are masked; marks then use the last traded close.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from research.money_v1.crypto_data import EXCLUDE, load

HERE = Path(__file__).resolve().parent
CACHE = HERE / "data"
SRC = HERE.parents[2] / "data" / "crypto_1h"
CAP = 2_100_000
TAX = 0.312
T0, TEND = pd.Timestamp("2020-01-01"), pd.Timestamp("2026-12-01")
WIN = {"TRAIN": (pd.Timestamp("2020-06-01"), pd.Timestamp("2024-01-01")),
       "TEST": (pd.Timestamp("2024-01-01"), TEND)}
TIMES = pd.date_range(T0, TEND, freq="h", inclusive="left")
DAYS = pd.date_range(T0, TEND, freq="D", inclusive="left")
T = len(TIMES)
RENAMES = {"POLUSDT", "SUSDT", "RENDERUSDT", "SKYUSDT", "AUSDT", "LUNA2USDT", "1000LUNCUSDT", "KAIAUSDT",
           "GUSDT", "BEAMXUSDT", "DODOXUSDT", "GRAMUSDT"}


def build() -> list[str]:
    syms = sorted(p.stem for p in SRC.glob("*.parquet") if p.stem not in EXCLUDE)
    if (CACHE / "F.npy").exists():
        return syms
    CACHE.mkdir(exist_ok=True)
    mats = {k: np.full((T, len(syms)), np.nan, np.float32) for k in ("O", "H", "C", "qv", "tb")}
    for j, s in enumerate(syms):
        d = pd.read_parquet(SRC / f"{s}.parquet")
        d = d[(d.qv > 0) & (d.ts >= T0) & (d.ts < TEND)]
        i = ((d.ts - T0) // pd.Timedelta("1h")).to_numpy()
        for k, c in zip(mats, ("open", "high", "close", "qv", "taker_buy_qv")):
            mats[k][i, j] = d[c].to_numpy()
    for k, v in mats.items():
        np.save(CACHE / f"{k}.npy", v)
    f = pd.read_parquet(SRC.parent / "crypto" / "funding.parquet")
    f["i"] = ((f.ts_utc.dt.round("h") - T0) // pd.Timedelta("1h")).astype(int)
    f["j"] = f.symbol.map({s: j for j, s in enumerate(syms)})
    f = f.dropna(subset=["j"])
    f = f[(f.i >= 0) & (f.i < T)].groupby(["i", "j"]).rate.sum()
    F = np.zeros((T, len(syms)), np.float32)
    F[f.index.get_level_values(0), f.index.get_level_values(1).astype(int)] = f.to_numpy()
    np.save(CACHE / "F.npy", F)
    return syms


class M:
    """Panels plus a synthetic BASKET column (hourly-rebalanced EW point-in-time top 50)."""

    def __init__(self):
        self.syms = build()
        O, H, C, qv, tb, F = (np.load(CACHE / f"{k}.npy") for k in ("O", "H", "C", "qv", "tb", "F"))
        n = len(self.syms)
        self.traded = np.isfinite(O)
        last_c = pd.DataFrame(C).ffill().shift(1).to_numpy(np.float32)
        P = np.where(self.traded, O, last_c)
        dqv = pd.DataFrame(np.nan_to_num(qv).reshape(len(DAYS), 24, n).sum(1)).replace(0, np.nan)
        liq = dqv.rolling(30, min_periods=30).median().where(dqv.notna()).shift(1)
        self.rank = liq.rank(axis=1, ascending=False, method="first").to_numpy()   # day x sym, known at day start
        r = np.zeros(T)
        fb = np.zeros(T)
        for d in range(len(DAYS)):
            m = np.flatnonzero(self.rank[d] <= 50)
            if len(m):
                s = slice(24 * d, min(24 * d + 24, T - 1))
                with np.errstate(invalid="ignore"):
                    x = P[s.start + 1:s.stop + 1, m] / P[s.start:s.stop, m] - 1
                r[s] = np.nan_to_num(np.nanmean(x, axis=1))
                fb[24 * d:24 * d + 24] = F[24 * d:24 * d + 24, m].mean(1)
        basket = np.concatenate([[1.0], np.cumprod(1 + r[:-1])]).astype(np.float32)
        self.O, self.C, self.qv, self.tb = O, C, qv, tb
        self.H = H
        self.P = np.column_stack([P, basket])
        self.F = np.column_stack([F, fb.astype(np.float32)])
        self.ok = np.column_stack([self.traded, np.ones(T, bool)])
        self.j = {s: j for j, s in enumerate(self.syms)}
        self.btc, self.eth, self.BASKET = self.j["BTCUSDT"], self.j["ETHUSDT"], n
        first = np.where(self.traded.any(0), self.traded.argmax(0), T)
        self.first = first
        self.tradfi = self._tradfi()

    def _tradfi(self) -> np.ndarray:
        """Stock/ETF/commodity perps: late-2025+ listings whose weekend volume collapses (category, not a signal)."""
        dqv = np.nan_to_num(self.qv).reshape(len(DAYS), 24, -1).sum(1)
        we = DAYS.dayofweek >= 5
        out = np.zeros(len(self.syms), bool)
        force = {"ZMUSDT", "OPENAIUSDT", "ANTHROPICUSDT", "USDBRLUSDT", "IBITUSDT"}
        for j, s in enumerate(self.syms):
            if self.first[j] >= T or TIMES[self.first[j]] < pd.Timestamp("2025-12-01"):
                continue
            v = dqv[:, j]
            a, b = v[(v > 0) & we], v[(v > 0) & ~we]
            out[j] = s in force or (len(a) > 0 and len(b) > 0 and np.median(a) / np.median(b) < 0.5 and s != "COMMONUSDT")
        return out


def hours(ts: pd.Timestamp) -> int:
    return int((ts - T0) // pd.Timedelta("1h"))


def trades(e, j, side, hold, w, group=None):
    df = pd.DataFrame({"e": e, "j": j, "side": side, "x": np.asarray(e) + hold, "w": w})
    df["g"] = np.arange(len(df)) if group is None else group
    return df


def clip(m: M, t: pd.DataFrame, win: str) -> pd.DataFrame:
    a, b = (hours(x) for x in WIN[win])
    t = t[(t.e >= a) & (t.e < b - 1)]
    t = t[m.ok[t.e.to_numpy(), t.j.to_numpy()]].copy()
    t["x"] = np.minimum(t.x, min(b, T - 1))
    return t[t.x > t.e]


def cap(t: pd.DataFrame, slots: int, seed: int = 0) -> pd.DataFrame:
    """Greedy first-come slot limit; a hedged pair (same g) takes one slot. Ties shuffled, not alphabetical."""
    g = t.groupby("g").agg(e=("e", "first"), x=("x", "max"))
    g = g.sample(frac=1, random_state=seed).sort_values("e", kind="stable")
    live: list[int] = []
    keep = []
    for gid, e, x in zip(g.index, g.e, g.x):
        live = [v for v in live if v > e]
        if len(live) < slots:
            live.append(x)
            keep.append(gid)
    return t[t.g.isin(keep)]


def stops(m: M, t: pd.DataFrame, stop: float | None) -> pd.DataFrame:
    """Short-only intrabar stop on hourly highs; gap through fills at the open. Hedge legs (same g) exit too."""
    t = t.copy()
    t["px"] = m.P[t.x.to_numpy(), t.j.to_numpy()].astype(float)
    t["stopped"] = False
    if stop is None:
        return t
    cut = {}
    for k, (e, x, j, side, g) in zip(t.index, t[["e", "x", "j", "side", "g"]].to_numpy().astype(int)):
        if side != -1:
            continue
        level = m.P[e, j] * (1 + stop)
        hit = np.flatnonzero(m.H[e:x, j] >= level)
        if len(hit):
            h = e + hit[0]
            t.loc[k, ["x", "stopped"]] = [h, True]
            t.loc[k, "px"] = max(float(m.O[h, j]), float(level))
            cut[g] = h
    legs = (t.side == 1) & t.g.isin(cut)
    if legs.any():
        t.loc[legs, "x"] = t.loc[legs, "g"].map(cut)
        t.loc[legs, "px"] = m.P[t.loc[legs, "x"].to_numpy(), t.loc[legs, "j"].to_numpy()].astype(float)
    return t


def side_cost(m: M, t: pd.DataFrame, mode: str) -> np.ndarray:
    if mode == "maker":
        return np.full(len(t), 2 * 1.18e-4)
    day = t.e.to_numpy() // 24
    j = t.j.to_numpy()
    rank = np.where(j < len(m.syms), m.rank[day, np.minimum(j, len(m.syms) - 1)], 99)
    slip = np.where(np.isin(j, [m.btc, m.eth]), 1.0, np.where(rank <= 20, 3.0, 8.0))
    slip = np.where(j == m.BASKET, 5.0, slip)
    c = (5 * 1.18 + slip) * 1e-4
    return c * (2 if mode == "x2" else 1)


def pnl(m: M, t: pd.DataFrame):
    """Fixed-quantity mark to market. Returns per-trade gross, cost and the expanded hourly rows."""
    e, x, j = (t[c].to_numpy().astype(np.int64) for c in ("e", "x", "j"))
    s = t.side.to_numpy(float)
    p0 = m.P[e, j].astype(float)
    # rows h = e..x : price move h->h+1 for h<x, funding for h>e
    ln = x - e + 1
    idx = np.repeat(np.arange(len(t)), ln)
    h = e[idx] + np.arange(ln.sum()) - np.repeat(np.cumsum(ln) - ln, ln)
    jj = j[idx]
    nxt = np.where(h + 1 == x[idx], t.px.to_numpy(float)[idx], m.P[np.minimum(h + 1, T - 1), jj])
    move = np.where(h < x[idx], nxt - m.P[h, jj], 0.0)
    fund = np.where(h > e[idx], m.F[h, jj] * m.P[h, jj], 0.0)
    row = s[idx] * (np.nan_to_num(move) - np.nan_to_num(fund)) / p0[idx]
    gross = np.bincount(idx, row, len(t))
    return gross, p0, idx, h, row


def evaluate(m: M, t: pd.DataFrame, win: str, mode: str = "taker", slip_stop: float = 30e-4):
    gross, p0, idx, h, row = pnl(m, t)
    c = side_cost(m, t, mode)
    w = t.w.to_numpy()
    exit_ratio = t.px.to_numpy() / p0
    extra = np.where(t.stopped, slip_stop, 0.0)
    cin, cout = w * c, w * (c + extra) * exit_ratio
    a, b = (hours(x) for x in WIN[win])
    hp = np.zeros(T)
    np.add.at(hp, h, row * w[idx])
    np.add.at(hp, t.e.to_numpy(), -cin)
    np.add.at(hp, t.x.to_numpy(), -cout)
    d = hp.reshape(-1, 24).sum(1)
    daily = pd.Series(d[a // 24:b // 24], DAYS[a // 24:b // 24])
    net = gross * w - cin - cout
    return daily, net, gross


def stats(m: M, t: pd.DataFrame, win: str, mode: str = "taker") -> dict:
    daily, net, gross = evaluate(m, t, win, mode)
    yrs = len(daily) / 365.25
    eq = (1 + daily).cumprod()
    fy = daily.groupby((daily.index - pd.DateOffset(months=3)).year).sum()
    n = t.g.nunique()
    # per event: P&L over the primary-side notional; a hedged pair has two legs, a basket many on one side
    primary = t.w.where(t.side == t.groupby("g").side.transform("first"), 0.0).groupby(t.g).sum()
    per = pd.Series(gross * t.w.to_numpy()).groupby(t.g.to_numpy()).sum() / primary
    legs = (t.w.groupby(t.g).sum() / primary).mean() if n else 1
    g_bps = per.mean() * 1e4 if n else 0.0
    return {
        "rs_yr": daily.sum() * CAP / yrs, "cagr": max(eq.iloc[-1], 0) ** (1 / yrs) - 1,
        "mdd": (eq / np.maximum(eq.cummax(), 1) - 1).min(), "worst_day": daily.min(), "trades_yr": n / yrs,
        "t": daily.mean() / daily.std() * np.sqrt(len(daily)) if daily.std() else 0.0,
        "gross_bps": g_bps, "breakeven_bps": g_bps / (2 * legs),
        "tax_net": (daily.sum() - TAX * fy.clip(lower=0).sum()) * CAP / yrs,
        "tax_nooff": (daily.sum() - TAX * net.clip(min=0).sum()) * CAP / yrs,
        "n": n,
    }


# ---------------------------------------------------------------- signals
def fam_a(m: M, k: int, hold: int, stop: float | None, hedge: str):
    first = m.first
    keep = [j for j, s in enumerate(m.syms)
            if 31 * 24 <= first[j] < T and s not in RENAMES and not m.tradfi[j]]
    e = (first[keep] // 24 + k) * 24
    keep, e = np.array(keep)[e < T - 1], e[e < T - 1]
    h = m.btc if hedge == "BTC" else m.BASKET
    g = np.arange(len(e))
    t = pd.concat([trades(e, keep, -1, hold * 24, 0.025, g), trades(e, np.full(len(e), h), 1, hold * 24, 0.025, g)])
    return t.reset_index(drop=True), 20, stop


def fam_b(m: M, start: int, hold: int, dow: int | None, assets: str):
    s = np.arange(start, T - hold - 1, 24)
    if dow is not None:
        s = s[TIMES[s].dayofweek == dow]
    out = []
    for g, e in enumerate(s):
        js = [m.btc, m.eth] if assets == "majors" else np.flatnonzero(m.rank[e // 24] <= 20)
        if len(js):
            out.append(trades(np.full(len(js), e), js, 1, hold, 1 / len(js), np.arange(len(js)) + g * 100))
    t = pd.concat(out, ignore_index=True)
    return t, 10_000, None


def _roll(a: np.ndarray, n: int) -> np.ndarray:
    return pd.DataFrame(a).rolling(n, min_periods=max(1, n // 2)).sum().to_numpy(np.float32)


def fam_c_xs(m: M, look: int, hold: int, direction: int):
    q, b = _roll(m.qv, look), _roll(m.tb, look)
    with np.errstate(invalid="ignore", divide="ignore"):
        imb = 2 * b / q - 1
    out = []
    for e in range(24 * 40, T - hold - 1, hold):
        u = np.flatnonzero((m.rank[e // 24] <= 50) & m.traded[e - 1] & np.isfinite(imb[e - 1]))
        if len(u) < 20:
            continue
        o = u[np.argsort(imb[e - 1, u])]
        js = np.concatenate([o[-5:], o[:5]])
        sd = direction * np.repeat([1, -1], 5)
        out.append(trades(np.full(10, e), js, sd, hold, 0.1, np.arange(10) + e * 10))
    return pd.concat(out, ignore_index=True), 10_000, None


def fam_c_ts(m: M, hold: int):
    out = []
    for j in (m.btc, m.eth):
        q = pd.Series(m.qv[:, j])
        imb = pd.Series(2 * m.tb[:, j] / m.qv[:, j] - 1)
        z = (imb - imb.rolling(720, min_periods=360).mean().shift(1)) / imb.rolling(720, min_periods=360).std().shift(1)
        shock = q / q.rolling(720, min_periods=360).mean().shift(1)
        sig = np.flatnonzero((shock > 3) & (z.abs() > 2))
        sig = sig[sig < T - hold - 2]
        out.append(trades(sig + 1, np.full(len(sig), j), np.sign(z.to_numpy()[sig]).astype(int), hold, 0.25))
    t = pd.concat(out, ignore_index=True)
    t["g"] = np.arange(len(t))
    return t, 4, None


def fam_d(m: M, win: int, drop: float, hold: int, hedge: bool = False):
    C = pd.DataFrame(m.C)
    ret = (C / C.shift(win) - 1).to_numpy(np.float32)
    q = _roll(m.qv, win)
    base = pd.DataFrame(m.qv).rolling(720, min_periods=360).mean().shift(win).to_numpy(np.float32)
    with np.errstate(invalid="ignore"):
        sig = (ret <= -drop) & (q > 3 * win * base) & m.traded
    t_i, j = np.nonzero(sig[:-hold - 2])
    ok = m.rank[t_i // 24, j] <= 100
    e, j = t_i[ok] + 1, j[ok]
    g = np.arange(len(e))
    t = trades(e, j, 1, hold, 0.1, g)
    if hedge:
        t = pd.concat([t, trades(e, np.full(len(e), m.btc), -1, hold, 0.1, g)], ignore_index=True)
    # one open position per coin
    lastx: dict[int, int] = {}
    keep = []
    for gid, ee, jj in zip(g, e, j):
        if ee >= lastx.get(jj, 0):
            lastx[jj] = ee + hold
            keep.append(gid)
    return t[t.g.isin(keep)].reset_index(drop=True), 5 if hedge else 10, None


def fam_e(m: M, when: str, sign: int, side: int, hold: int):
    """sign: +1 extreme positive funding, -1 extreme negative (>=0.1% per interval)."""
    stamps = np.flatnonzero(TIMES.hour.isin([0, 8, 16]))
    stamps = stamps[(stamps > 24) & (stamps < T - hold - 2)]
    F = m.F[:, :-1]
    out = []
    for s in stamps:
        known = F[s] if when == "post" else F[s - 8]   # pre: only the previous settled rate
        u = np.flatnonzero((sign * known >= 0.001) & (m.rank[s // 24] <= 100))
        if len(u):
            e = s + 1 if when == "post" else s - 1
            out.append(trades(np.full(len(u), e), u, side, hold, 0.1))
    t = pd.concat(out, ignore_index=True)
    t["g"] = np.arange(len(t))
    return t, 10, None


def fam_f(m: M, thr: float, hold: int, lag: int | None):
    C = m.C
    with np.errstate(invalid="ignore"):
        ret = np.vstack([np.full((1, C.shape[1]), np.nan), C[1:] / C[:-1] - 1])
    b = ret[:, m.btc]
    out = []
    for s in np.flatnonzero(np.abs(b) >= thr):
        if s + 1 >= T - hold - 1:
            continue
        u = np.flatnonzero((m.rank[s // 24] <= 20) & np.isfinite(ret[s]))
        u = u[(u != m.btc) & (u != m.eth)]
        if len(u) < 10:
            continue
        sd = int(np.sign(b[s]))
        if lag:
            u = u[np.argsort(sd * ret[s, u])][:lag]
        out.append(trades(np.full(len(u), s + 1), u, sd, hold, 1 / len(u), np.full(len(u), s)))
    return pd.concat(out, ignore_index=True), 1, None


CONFIGS = {
    "A new listings": [(fam_a, a) for a in [(2, 30, .5, "BTC"), (2, 60, .5, "BTC"), (7, 30, .5, "BTC"), (7, 60, .5, "BTC"),
                                            (2, 30, 1.0, "BTC"), (7, 60, 1.0, "BTC"), (7, 30, 1.0, "BASKET"),
                                            (2, 14, .5, "BTC")]],
    "B calendar": [(fam_b, a) for a in [(21, 2, None, "majors"), (0, 4, None, "majors"), (0, 24, 0, "majors"),
                                        (21, 50, 4, "majors"), (21, 2, None, "top20"), (20, 12, 6, "majors")]],
    "C order flow": [(fam_c_xs, a) for a in [(1, 4, 1), (1, 4, -1), (1, 24, 1), (1, 24, -1), (24, 24, 1), (24, 24, -1)]]
                    + [(fam_c_ts, (4,)), (fam_c_ts, (24,))],
    "D crash rebound": [(fam_d, a) for a in [(1, .08, 4), (1, .08, 24), (4, .12, 24), (4, .12, 48), (4, .08, 24),
                                             (1, .15, 24), (4, .12, 24, True)]],
    "E funding time": [(fam_e, a) for a in [("post", -1, 1, 8), ("post", 1, -1, 8), ("post", 1, 1, 8),
                                            ("post", -1, -1, 8), ("pre", 1, -1, 1), ("pre", -1, 1, 1)]],
    "F BTC lead-lag": [(fam_f, a) for a in [(.01, 1, None), (.02, 1, None), (.02, 4, None), (.02, 1, 5), (.02, 4, 5)]],
}


def prepare(m, raw, slots, stop, win):
    t = cap(clip(m, raw, win), slots)
    return stops(m, t, stop).reset_index(drop=True)


def null_p(m: M, fam: str, t: pd.DataFrame, stop, draws: int = 200) -> float:
    """Luck test on net P&L. A/C/E: random coins at the same times. B/D/F: random times, same coin and hold."""
    rng = np.random.default_rng(1)
    a, b = (hours(x) for x in WIN["TEST"])
    real = evaluate(m, t, "TEST")[1].sum()
    main = (t.side == -1) if fam[0] == "A" else np.ones(len(t), bool)
    hits = 0
    coin = fam[0] in "ACE"
    if coin:
        elig = {}
        for h in np.unique(t.e[main]):
            d = h // 24
            if fam[0] == "A":
                u = np.flatnonzero(m.traded[h] & (m.first < h - 90 * 24) & ~m.tradfi)
            else:
                u = np.flatnonzero(m.traded[h] & (m.rank[d] <= (50 if fam[0] == "C" else 100)))
            elig[h] = u
        pools = [elig[h] for h in t.e[main]]
    else:
        pools = {j: np.flatnonzero(m.ok[a:b - 1, j]) + a for j in t.j.unique()}
    base = t.drop(columns=["px", "stopped"]).copy()
    base["x0"] = t.x
    for _ in range(draws):
        s = base.copy()
        if coin:
            s.loc[main, "j"] = np.array([u[rng.integers(len(u))] for u in pools])
        else:
            hold = (s.x - s.e).to_numpy()
            # one shift per group keeps baskets and hedge pairs together
            gid, inv = np.unique(s.g.to_numpy(), return_inverse=True)
            anchor = s.groupby("g").j.first().to_numpy()
            ne = np.array([pools[j][rng.integers(len(pools[j]))] for j in anchor])[inv]
            s["e"] = ne
            s["x"] = np.minimum(ne + hold, b)
            s["x"] = np.minimum(s.x, T - 1)
            s = s[m.ok[s.e.to_numpy(), s.j.to_numpy()] & (s.x > s.e)]
        s = stops(m, s.drop(columns="x0"), stop)
        hits += evaluate(m, s, "TEST")[1].sum() >= real
    return (hits + 1) / (draws + 1)


def main():
    m = M()
    ncfg = sum(len(v) for v in CONFIGS.values())
    assert ncfg <= 40, ncfg
    d = load()  # cross-check the hourly panel against the shared daily loader
    assert abs(np.nanmedian(d.close["BTCUSDT"].loc["2023"]) / np.nanmedian(m.C[hours(pd.Timestamp("2023-01-01")):
               hours(pd.Timestamp("2024-01-01")), m.btc]) - 1) < 0.02
    print("configs", ncfg, "symbols", len(m.syms), "tradfi excluded", int(m.tradfi.sum()))
    rows, frozen = [], {}
    for fam, cfgs in CONFIGS.items():
        best = None
        for fn, args in cfgs:
            raw, slots, stop = fn(m, *args)
            t = prepare(m, raw, slots, stop, "TRAIN")
            s = stats(m, t, "TRAIN")
            rows.append({"fam": fam, "cfg": f"{fn.__name__}{args}", **s})
            print(f"{fam:16s} {fn.__name__}{args} gross={s['gross_bps']:.1f}bp t={s['t']:.2f} rs/yr={s['rs_yr']:,.0f} "
                  f"mdd={s['mdd']:.0%} n/yr={s['trades_yr']:.0f}", flush=True)
            if best is None or s["t"] > best[0]:
                best = (s["t"], fn, args, raw, slots, stop, s)
        frozen[fam] = best
    pd.DataFrame(rows).to_csv(CACHE / "train.csv", index=False)
    print("\n=== FROZEN -> TEST ===")
    out = []
    for fam, (_, fn, args, raw, slots, stop, tr) in frozen.items():
        t = prepare(m, raw, slots, stop, "TEST")
        s = stats(m, t, "TEST")
        x2, mk = stats(m, t, "TEST", "x2"), stats(m, t, "TEST", "maker")
        p = null_p(m, fam, t, stop)
        r = {"fam": fam, "cfg": f"{fn.__name__}{args}", **{f"tr_{k}": v for k, v in tr.items()}, **s,
             "x2_rs_yr": x2["rs_yr"], "maker_rs_yr": mk["rs_yr"], "p": p}
        out.append(r)
        print(fam, r["cfg"], {k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()
                              if k not in ("fam", "cfg")}, flush=True)
        daily = evaluate(m, t, "TEST")[0] * CAP
        passed = tr["rs_yr"] > 0 and s["tax_nooff"] > 0.12 * CAP and x2["rs_yr"] > 0 and p < 0.05 / len(frozen)
        if passed:
            daily.rename("pnl").rename_axis("date").to_csv(HERE / f"daily_{fam[0]}.csv")
        daily.to_csv(CACHE / f"daily_{fam[0]}.csv")
        if fam[0] == "A":
            report_a(m, t)
            robustness_a(m, raw, slots, stop, args)
        if fam[0] == "E":
            gr, p0, idx, h, _ = pnl(m, t)
            jj = t.j.to_numpy()[idx]
            fnd = np.where(h > t.e.to_numpy()[idx], m.F[h, jj] * m.P[h, jj], 0.0) * t.side.to_numpy()[idx] / p0[idx]
            print(f"E split per trade: total {gr.mean() * 1e4:.1f} bp, of which funding {-fnd.sum() / len(t) * 1e4:.1f} bp")
    pd.DataFrame(out).to_csv(CACHE / "test.csv", index=False)
    print("\n--- family A, all frozen-config listings by year (both windows) ---")
    _, fn, args, raw, slots, stop, _ = frozen["A new listings"]
    for win in WIN:
        report_a(m, prepare(m, raw, slots, stop, win))


def report_a(m: M, t: pd.DataFrame):
    gross = pnl(m, t)[0]
    c = side_cost(m, t, "taker")
    ratio = t.px / m.P[t.e.to_numpy(), t.j.to_numpy()]
    net = gross * t.w - t.w * c * (1 + ratio)
    pair = pd.DataFrame({"g": t.g, "net": net * CAP}).groupby("g").net.sum()
    sh = t[t.side == -1].set_index("g")
    year = pd.Series(TIMES[m.first[sh.j.to_numpy()]].year, sh.index)
    tab = pd.DataFrame({"pnl": pair, "stopped": sh.stopped, "year": year}).groupby("year").agg(
        n=("pnl", "size"), pnl=("pnl", "sum"), stopped=("stopped", "mean"), worst=("pnl", "min"))
    print(tab.round(2).to_string())
    adverse = np.array([np.nanmax(m.H[e:x + 1, j]) / m.P[e, j] - 1 for e, x, j in zip(sh.e, sh.x, sh.j)])
    k = int(np.argmax(adverse))
    print(f"worst squeeze while held: {m.syms[sh.j.iloc[k]]} +{adverse[k]:.0%} entry {TIMES[sh.e.iloc[k]]}; "
          f"worst pair loss Rs {pair.min():,.0f} ({m.syms[sh.j.loc[pair.idxmin()]]}); stopped {sh.stopped.mean():.0%}; "
          f"mean funding paid by shorts {-funding_bps(m, sh):.0f} bp/trade")


def robustness_a(m: M, raw, slots, stop, args):
    """Post-freeze sensitivities on the TEST run of family A (information only, nothing is re-selected)."""
    a, b = (hours(x) for x in WIN["TEST"])
    t = prepare(m, raw, slots, stop, "TEST")
    elig = clip(m, raw, "TEST").g.nunique()
    print(f"A: listings taken {t.g.nunique()} of {elig} eligible (20-slot gross cap)")
    for side, name in ((-1, "short alt legs"), (1, "long hedge legs")):
        d = evaluate(m, t[t.side == side], "TEST")[0]
        print(f"A: {name} Rs/yr {d.sum() * CAP / len(d) * 365.25:,.0f}")
    rs = [stats(m, stops(m, cap(clip(m, raw, "TEST"), slots, seed), stop).reset_index(drop=True), "TEST")["rs_yr"]
          for seed in range(1, 8)]
    print(f"A: slot-order seeds Rs/yr {min(rs):,.0f} .. {max(rs):,.0f}")
    bad = t.copy()
    m_ = bad.stopped & (bad.side == -1)
    bad.loc[m_, "px"] = m.H[bad.loc[m_, "x"].to_numpy(), bad.loc[m_, "j"].to_numpy()].astype(float)
    s = stats(m, bad, "TEST")
    print(f"A: stops filled at the bar HIGH Rs/yr {s['rs_yr']:,.0f} mdd {s['mdd']:.0%}")
    flags = m.tradfi.copy()
    m.tradfi = np.zeros_like(flags)
    r2, sl2, st2 = fam_a(m, *args)
    s = stats(m, prepare(m, r2, sl2, st2, "TEST"), "TEST")
    m.tradfi = flags
    print(f"A: without TradFi exclusion Rs/yr {s['rs_yr']:,.0f} t {s['t']:.2f}")
    s = stats(m, prepare(m, raw, slots, None, "TEST"), "TEST")
    print(f"A: no stop Rs/yr {s['rs_yr']:,.0f} mdd {s['mdd']:.0%} worst day {s['worst_day']:.1%}")


def funding_bps(m: M, sh: pd.DataFrame) -> float:
    """Funding P&L of a short in bp of notional (positive = received)."""
    v = [float(np.sum(m.F[e + 1:x + 1, j] * np.nan_to_num(m.P[e + 1:x + 1, j]) / m.P[e, j]))
         for e, x, j in zip(sh.e, sh.x, sh.j)]
    return float(np.mean(v)) * 1e4


if __name__ == "__main__":
    sys.exit(main())
