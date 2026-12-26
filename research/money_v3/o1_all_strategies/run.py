"""Nested walk-forward per (strategy, instrument). python run.py {nse|crypto} [--limit N] ; resumable, 2 processes.
Signals are causal in the full history, so each of the 60 parameter sets is backtested once per instrument and all
windows slice that. Writes data/<market>/chunk_*.pkl (stats only); report.py builds the books."""
import os, sys, time, pickle, zlib, argparse
os.environ.update(OMP_NUM_THREADS="1", NUMBA_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
from multiprocessing import Pool
from pathlib import Path
import numpy as np, pandas as pd
from numba import njit
HERE = Path(__file__).parent; ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(ROOT)]
import specs
from research.money_v2 import costs

NAMES = [n for n, s in specs.CAT.items() if s[0] is not None]
BOOKS = ("opt", "def", "rnd")
POS_VALUE = costs.CAPITAL / 20

@njit(cache=True)
def acct_nse(o, h, l, c, pos, bc, sc, dead):
    """Long/flat delivery: target decided at close t-1 fills at open t. Locked bar (h==l) = no fill."""
    n = len(c); r = np.zeros(n); held = False
    for t in range(1, n):
        want = pos[t - 1] > 0
        if want != held and h[t] == l[t]: want = held
        was = held or want
        if held and want: r[t] = c[t] / c[t - 1] - 1
        elif want: r[t] = c[t] / o[t] - 1 - bc[t - 1]
        elif held: r[t] = o[t] / c[t - 1] - 1 - sc[t - 1]
        held = want
        if dead and t == n - 1 and was: r[t] = (1 + r[t]) * 0.5 - 1      # stopped trading: lose 50% of last price
    return r

@njit(cache=True)
def acct_perp(x, pos, cost, mult):
    """x = close-to-close return minus funding (what a long earns)."""
    n = len(x); r = np.zeros(n); prev = 0
    for t in range(1, n):
        p = pos[t - 1]
        r[t] = max(p * x[t] - abs(p - prev) * cost * mult, -1.0); prev = p
    return r

class Inst:
    pass

def side_cost(slip):
    return (costs.equity(POS_VALUE, 1, "B", False, slip) / POS_VALUE, costs.equity(POS_VALUE, 1, "S", False, slip) / POS_VALUE)

def net(I, pos, mult=1.0):
    if I.mkt == "nse": return acct_nse(I.o, I.h, I.l, I.c, pos, I.bc * mult, I.sc * mult, I.dead)
    return acct_perp(I.x, pos, I.cost, mult)

def build(market):
    """-> (list of Inst, calendar, windows[(train_start, test_start, test_end)])"""
    out = []
    if market == "nse":
        from research.money_v2.stocks import load
        P = load(); cal = P["close"].index
        med = P["value"].astype("float64").rolling(60, min_periods=30).median()
        liq = med > 2e7
        cr = P["close"].astype("float64"); ret = cr.ffill().pct_change(fill_method=None).where(cr.notna())
        ew = ret.where(liq.shift(1, fill_value=False)).clip(-0.5, 0.5).mean(axis=1).fillna(0)
        mkt = (1 + ew).cumprod()
        wins = [(pd.Timestamp(y - 4, 1, 1), pd.Timestamp(y, 1, 1), pd.Timestamp(y + 1, 1, 1)) for y in range(2010, 2027)]
        tiers = [side_cost(s) for s in (10, 25, 50)]
        for sym in liq.columns[liq.any()]:
            d = pd.DataFrame({k: P[k][sym] for k in ("open", "high", "low", "close", "value")}).dropna(subset=["close"]).astype("float64")
            I = Inst(); I.mkt = "nse"; I.sym = sym; I.dates = d.index.values
            I.c = d.close.values.copy()
            I.o = np.where(d.open.values > 0, d.open.values, I.c); I.h = np.where(d.high.values > 0, d.high.values, I.c); I.l = np.where(d.low.values > 0, d.low.values, I.c)
            I.v = np.nan_to_num(d.value.values / I.c)
            I.m = mkt.reindex(d.index).values.copy()
            md = med[sym].reindex(d.index).values
            tier = np.where(md >= 5e8, 0, np.where(md >= 1e8, 1, 2))
            I.bc = np.array([t[0] for t in tiers])[tier]; I.sc = np.array([t[1] for t in tiers])[tier]
            I.liq = md > 2e7; I.dead = bool(d.index[-1] < cal[-1] - pd.Timedelta(days=30)); I.min_train = 500; I.ann = 248
            out.append(I)
    else:
        from research.money_v1.crypto_data import load, EXCLUDE, END
        D = load(); cal = D.close.index
        x = pd.read_parquet(ROOT / "data/crypto/perp_1d.parquet"); x["date"] = pd.to_datetime(x["date"])
        x = x[(x.quote_volume > 0) & ~x.symbol.isin(EXCLUDE) & (x.date <= END)]
        med = D.qv.rolling(30, min_periods=30).median()
        starts = pd.date_range("2021-07-01", "2026-07-01", freq="6MS")
        wins = [(s - pd.DateOffset(months=18), s, s + pd.DateOffset(months=6)) for s in starts]
        for sym, d in x.groupby("symbol"):
            d = d.set_index("date").sort_index()
            if len(d) < 330: continue
            I = Inst(); I.mkt = "crypto"; I.sym = sym; I.dates = d.index.values
            I.o, I.h, I.l, I.c, I.v = (d[k].values.astype("float64").copy() for k in ("open", "high", "low", "close", "volume"))
            ref = D.close["ETHUSDT" if sym == "BTCUSDT" else "BTCUSDT"].reindex(d.index).ffill().bfill()
            I.m = ref.values.astype("float64").copy()
            r = np.r_[0.0, I.c[1:] / I.c[:-1] - 1]
            gap = np.r_[False, np.diff(d.index.values) > np.timedelta64(3, 'D')]; r[gap] = 0      # relisted ticker: no return across the hole
            G.setdefault('gaps', []).extend([sym] * int(gap.sum()))
            I.x = r - D.funding[sym].reindex(d.index).fillna(0).values
            I.cost = float(D.cost[sym]) / 1e4; I.bc = I.sc = np.full(len(d), I.cost)
            I.liq = med[sym].reindex(d.index).values > 1e6; I.dead = False; I.min_train = 300; I.ann = 365
            out.append(I)
    return out, cal, wins

def bounds(I, wins):
    """Per window (train_lo, test_lo, test_hi, eligible) in the instrument's own bar index; eligibility uses data before the test only."""
    d = I.dates; B = []
    for tr, a, b in wins:
        i, j, k = (int(np.searchsorted(d, np.datetime64(t))) for t in (tr, a, b))
        ok = j - i >= I.min_train and k - j >= 20 and j > 0 and bool(I.liq[j - 1]) and (np.datetime64(a) - d[j - 1]) <= np.timedelta64(10, "D")
        B.append((i, j, k, ok))
    return B

def stitch(I, B, P, choice):
    pos = np.zeros(len(I.c), np.int8)
    for w, (_, a, b, ok) in enumerate(B):
        if ok and choice[w] >= 0: pos[a - 1:b - 1] = P[choice[w], a - 1:b - 1]
    return pos

def exit_costs(I, B, pos, r):
    """charge the sale when an eligible run ends while still holding."""
    for w, (_, a, b, ok) in enumerate(B):
        if ok and (w + 1 == len(B) or not B[w + 1][3]) and b - 2 >= 0 and pos[b - 2] != 0:
            r[b - 1] -= abs(pos[b - 2]) * I.sc[b - 1]
    return r

def test_mask(I, B):
    m = np.zeros(len(I.c), bool)
    for _, a, b, ok in B:
        if ok: m[a:b] = True
    return m

def one(I, wins, cal_idx, stratsum, stratn):
    B = bounds(I, wins); W = len(wins); S = len(NAMES); n = len(I.c)
    el = np.array([b[3] for b in B])
    if not el.any(): return None
    mask = test_mask(I, B); idx = np.flatnonzero(mask); N = len(idx)
    prevmask = idx - 1
    gross = np.r_[0.0, I.c[1:] / I.c[:-1] - 1] if I.mkt == "nse" else I.x.copy()
    if I.dead: gross[-1] = (1 + gross[-1]) * 0.5 - 1
    Fg = np.fft.rfft(gross[idx])
    bh_pos = stitch(I, B, np.ones((1, n), np.int8), np.zeros(W, int))
    bh = exit_costs(I, B, bh_pos, net(I, bh_pos))[idx]
    wid = np.full(n, -1)
    for w, (_, a, b, ok) in enumerate(B):
        if ok: wid[a:b] = w
    wid = wid[idx]; wn = np.bincount(wid, minlength=W)
    z = lambda *sh: np.zeros(sh, np.float32)
    R = dict(sym=I.sym, el=el, n=N, wn=wn, bh=np.array([bh.sum(), (bh ** 2).sum()]), bh_w=np.bincount(wid, bh, W).astype(np.float32),
             bh_w2=np.bincount(wid, bh ** 2, W).astype(np.float32),
             sum=z(S, 3), sq=z(S, 3), tim=z(S, 3), trades=z(S, 3), nullz=np.full((S, 3), np.nan, np.float32), bht=np.full((S, 3), np.nan, np.float32),
             score=np.full((S, 3, W), np.nan, np.float32), wsum=z(S, 3, W), wsq=z(S, 3, W), choice=np.full((S, 3, W), -1, np.int8))
    pos = np.zeros((specs.N, n), np.int8); nets = np.zeros((specs.N, n))
    for s, name in enumerate(NAMES):
        k = specs.CAT[name][0]; PS, NB = SAMPLES[name], NEIGH[name]
        nun = 1 if not specs.CAT[name][1] else specs.N
        for i in range(nun):
            p = k(I.o, I.h, I.l, I.c, I.v, I.m, PS[i])
            if I.mkt == "nse": p = np.maximum(p, 0)
            pos[i] = p; nets[i] = net(I, pos[i])
        if nun == 1: pos[1:] = pos[0]; nets[1:] = nets[0]
        c1 = np.zeros((specs.N, n + 1)); c2 = c1.copy(); ce = c1.copy()
        np.cumsum(nets, axis=1, out=c1[:, 1:]); np.cumsum(nets ** 2, axis=1, out=c2[:, 1:])
        ent = np.zeros((specs.N, n)); ent[:, 1:] = (np.diff(pos, axis=1) != 0) & (pos[:, 1:] != 0)
        np.cumsum(ent, axis=1, out=ce[:, 1:])
        rng = np.random.default_rng(zlib.crc32(f"{I.sym}|{name}".encode()))
        ch = R["choice"][s]
        for w, (i0, a, b, ok) in enumerate(B):
            if not ok: continue
            m = (c1[:, a] - c1[:, i0]) / (a - i0); var = (c2[:, a] - c2[:, i0]) / (a - i0) - m * m
            sh = np.where(var > 1e-14, m / np.sqrt(np.maximum(var, 1e-14)) * np.sqrt(I.ann), 0.0)
            tr = ce[:, a] - ce[:, i0]
            smooth = np.median(sh[NB], axis=1)
            smooth = np.where(tr >= 5, smooth, -np.inf)       # minimum trade count
            best = int(np.argmax(smooth)); rnd = int(rng.integers(1, specs.N))
            ch[0, w] = best if np.isfinite(smooth[best]) else -1
            ch[1, w] = 0; ch[2, w] = rnd
            if ch[0, w] >= 0: R["score"][s, 0, w] = smooth[best]
            if tr[0] >= 5: R["score"][s, 1, w] = sh[0]
            if tr[rnd] >= 5: R["score"][s, 2, w] = sh[rnd]
        for bk in range(3):
            st = stitch(I, B, pos, ch[bk])
            r = exit_costs(I, B, st, net(I, st))[idx]
            pl = st[prevmask].astype(float)
            R["sum"][s, bk] = r.sum(); R["sq"][s, bk] = (r ** 2).sum(); R["tim"][s, bk] = np.abs(pl).mean()
            R["trades"][s, bk] = ((pl[1:] != pl[:-1]) & (pl[1:] != 0)).sum() + (pl[0] != 0)
            R["wsum"][s, bk] = np.bincount(wid, r, W); R["wsq"][s, bk] = np.bincount(wid, r ** 2, W)
            d = r - bh; sd = d.std()
            if sd > 0: R["bht"][s, bk] = d.mean() / sd * np.sqrt(N)
            if R["trades"][s, bk] >= 5 and N >= 100:
                cc = np.fft.irfft(np.conj(np.fft.rfft(pl)) * Fg, N)        # all circular shifts of the position series at once
                q = cc[1:].std()
                if q > 1e-12: R["nullz"][s, bk] = (cc[0] - cc[1:].mean()) / q
            if bk == 0:
                stratsum[s, cal_idx[idx]] += r; stratn[s, cal_idx[idx]] += 1
    return R

SAMPLES = {n: specs.samples(n) for n in NAMES}
NEIGH = {n: specs.neighbours(n) for n in NAMES}
G = {}

def chunk(job):
    ci, lo, hi = job
    f = G["dir"] / f"chunk_{ci:03d}.pkl"
    if f.exists(): return ci, 0
    cal = G["cal"]; ss = np.zeros((len(NAMES), len(cal))); sn = np.zeros_like(ss); res = []
    for I in G["inst"][lo:hi]:
        r = one(I, G["wins"], cal.get_indexer(I.dates), ss, sn)
        if r is not None: res.append(r)
    tmp = f.with_suffix(".tmp")
    pickle.dump(dict(res=res, ss=ss.astype(np.float32), sn=sn.astype(np.int32), names=NAMES), open(tmp, "wb"), protocol=4)
    tmp.rename(f)
    return ci, len(res)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("market", choices=["nse", "crypto"]); ap.add_argument("--limit", type=int, default=0); ap.add_argument("--size", type=int, default=80)
    a = ap.parse_args(); t0 = time.time()
    inst, cal, wins = build(a.market)
    if a.limit: inst = inst[:: max(1, len(inst) // a.limit)][:a.limit]
    G.update(inst=inst, cal=cal, wins=wins, dir=HERE / "data" / (a.market + ("_test" if a.limit else "")))
    G["dir"].mkdir(parents=True, exist_ok=True)
    print(f"{a.market}: {len(inst)} instruments, {len(NAMES)} strategies, {len(wins)} windows, load {time.time() - t0:.0f}s", flush=True)
    jobs = [(i, lo, min(lo + a.size, len(inst))) for i, lo in enumerate(range(0, len(inst), a.size))]
    for name in NAMES:      # compile every kernel once before forking
        I = inst[0]; specs.CAT[name][0](I.o[:400], I.h[:400], I.l[:400], I.c[:400], I.v[:400], I.m[:400], SAMPLES[name][0])
    with Pool(2) as pool:
        for k, (ci, m) in enumerate(pool.imap_unordered(chunk, jobs), 1):
            print(f"[{k}/{len(jobs)}] chunk {ci} ({m} instruments) {time.time() - t0:.0f}s", flush=True)
