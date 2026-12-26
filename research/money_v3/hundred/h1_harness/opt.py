"""H16: random 60 / 2000 vs TPE vs CMA-ES vs differential evolution; same train windows, same OOS."""
import math, zlib, time, warnings
import numpy as np, pandas as pd, optuna
import h, rec, run, specs
optuna.logging.set_verbosity(optuna.logging.ERROR); warnings.filterwarnings("ignore")
STR = ["mean_reversion", "trend_following", "macd_strategy", "bollinger_bands", "supertrend_strategy", "rsi_strategy"]
inst, cal, wins = run.build("nse")
pool = [I for I in inst if len(I.c) >= 3500 and I.liq.mean() > .8 and not I.dead]; pool = pool[:: max(1, len(pool) // 24)][:24]
W = list(range(1, len(wins), 3))
def make(ps):
    names = [p[0] for p in ps]
    def f(u):
        out = np.zeros(len(ps))
        for j, (n, d, lo, hi, k) in enumerate(ps):
            out[j] = d if k == "x" else round(math.exp(math.log(lo) + u[j] * math.log(hi / lo))) if k == "i" else math.exp(math.log(lo) + u[j] * math.log(hi / lo)) if k == "l" else lo + u[j] * (hi - lo)
        for a, b in (("fast", "slow"), ("fastperiod", "slow"), ("fast", "mid"), ("mid", "slow")):
            if a in names and b in names and out[names.index(a)] >= out[names.index(b)]: out[names.index(b)] = out[names.index(a)] * 2 + 1
        return out
    return f
res = {}; t0 = time.time(); evals = {}
def add(m, tr, te):
    res.setdefault(m, []).append((tr, te))
for q, name in enumerate(STR):
    kern, ps = specs.CAT[name][0], specs.CAT[name][1]; dec = make(ps); D = len(ps)
    free = [j for j, p in enumerate(ps) if p[4] != "x"]
    for ii, I in enumerate(pool):
        B = run.bounds(I, wins); n = len(I.c); cache = {}; z = np.zeros(n)
        def full(u):
            p = dec(u); key = tuple(np.round(p, 6))
            if key not in cache: cache[key] = np.maximum(kern(I.o, I.h, I.l, I.c, I.v, I.m, p), 0).astype(np.int8)
            return cache[key]
        def netr(P): return h.acct(I.o, I.h, I.l, I.c, P, I.bc, I.sc, 0.0, 1.0, z, False, 0, False)
        rng = np.random.default_rng(zlib.crc32(f"{I.sym}{name}".encode()))
        U = rng.random((2000, D)); P = np.stack([full(u) for u in U]); R = netr(P)
        for w in W:
            i0, a, b, ok = B[w]
            if not ok: continue
            def score(Rm, Pm):
                T = Rm[:, i0:a].astype(np.float64); sd = T.std(1); sh = np.where(sd > 1e-7, T.mean(1) / np.maximum(sd, 1e-9) * math.sqrt(248), 0)
                e = ((Pm[:, i0 + 1:a] > Pm[:, i0:a - 1])).sum(1); return np.where(e >= 5, sh, -10.0)
            def out(m, u_or_pos, tr):
                pos = u_or_pos; q_ = np.zeros((1, n), np.int8); q_[0, a - 1:b - 1] = pos[a - 1:b - 1]; y = netr(q_)[0, a:b]; add(m, tr, y.mean() * 248 * 100)
            sc = score(R, P)
            for m, k in (("random60", 60), ("random200", 200), ("random2000", 2000)):
                j = int(sc[:k].argmax()); out(m, P[j], sc[j])
            d2 = ((U[:, None, :] - U[None, :60, :]) ** 2).sum(-1) if False else None
            nb = np.argsort(((U[:60, None, :] - U[None, :60, :]) ** 2).sum(-1), axis=1)[:, :7]; sm = np.median(sc[:60][nb], axis=1); j = int(sm.argmax()); out("random60_neighbourhood", P[j], sc[j])
            r0 = netr(full(np.full(D, .5))[None, :]); 
            def one(u): 
                p_ = full(u)[None, :]; return float(score(netr(p_), p_)[0])
            for m, sampler in (("tpe200", optuna.samplers.TPESampler(seed=1, n_startup_trials=40)), ("cmaes200", optuna.samplers.CmaEsSampler(seed=1))):
                if not (ii % 2 == 0): continue
                st = optuna.create_study(direction="maximize", sampler=sampler)
                st.optimize(lambda t: one(np.array([t.suggest_float(f"u{j}", 0, 1) for j in range(D)])), n_trials=200)
                ub = np.array([st.best_params[f"u{j}"] for j in range(D)]); out(m, full(ub), st.best_value)
                out(m + "_random60_same_cells", P[int(sc[:60].argmax())], sc[:60].max())
            if ii % 2 == 0:           # differential evolution: pop 40 x 50 generations = 2000
                pop = rng.random((40, D)); fit = np.array([one(u) for u in pop])
                for g in range(49):
                    a1, b1, c1_ = (pop[rng.integers(40, size=40)] for _ in range(3))
                    tr_ = np.clip(a1 + .7 * (b1 - c1_), 0, 1); tr_ = np.where(rng.random((40, D)) < .9, tr_, pop)
                    Pm = np.stack([full(u) for u in tr_]); f2 = score(netr(Pm), Pm); better = f2 > fit; pop[better] = tr_[better]; fit[better] = f2[better]
                j = int(fit.argmax()); out("diffevo2000", full(pop[j]), fit[j]); out("diffevo2000_random60_same_cells", P[int(sc[:60].argmax())], sc[:60].max())
        if ii % 4 == 3 or ii == len(pool) - 1:
            rows = []
            for m, v in res.items():
                v = np.array(v); rows.append(dict(id="H16", variant=m, n_variants=len(v), t_train=round(v[:, 0].mean(), 2), t_test=round(v[:, 1].mean() / v[:, 1].std() * len(v) ** .5, 2),
                             Rs_per_yr_on_21L_pre_tax=round(v[:, 1].mean() / 100 * 21e5), verdict="info", note=f"mean TRAIN Sharpe {v[:,0].mean():.3f}; mean OOS {v[:,1].mean():.2f}%/yr over {len(v)} cells (t_train column = train Sharpe; t_test naive, cells correlated)"))
            rec.rec(rows)
            print(name, ii, f"{time.time() - t0:.0f}s", {r["variant"]: (r["t_train"], r["Rs_per_yr_on_21L_pre_tax"]) for r in rows}, flush=True)
