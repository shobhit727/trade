"""Nested walk-forward optimisation. For Y in 2021..2026 train on expiries before Jan 1 Y. Saves picks to data/o2/picks_Y.json"""
import sys, json, time, numpy as np, optuna
from multiprocessing import Pool
from research.money_v3.o2_strangle_opt import engine as E
optuna.logging.set_verbosity(optuna.logging.ERROR)
def run_fold(Y):
    t0 = time.time(); b = E.di(f"{Y}-01-01") if Y < 2027 else E.D; av = E.available(b); cache = {}; log = []
    def mask(x):
        p = E.decode(x)
        for s, ok in zip(E.IDX, av):
            if not ok: p["w_" + s] = 0.0
        return p
    def f(x):
        k = np.asarray(x).round(4).tobytes()
        if k not in cache: cache[k] = (E.stats(mask(x), b)[:2], np.array(x, float))
        return cache[k][0]
    def sugg(t): return np.array([t.suggest_float(n, 0, 1) for n in E.NAMES])
    found = {}
    for obj in (0, 1):                                          # 0 = return at gap limit, 1 = Sharpe
        st = optuna.create_study(direction="maximize", sampler=optuna.samplers.TPESampler(seed=Y + obj, multivariate=True, n_startup_trials=150))
        st.optimize(lambda t: f(sugg(t))[obj], n_trials=900); found[("TPE", obj)] = [np.array([t.params[n] for n in E.NAMES]) for t in st.trials]
        rng = np.random.default_rng(100 * Y + obj); P = rng.random((60, E.ND)); v = np.array([f(x)[obj] for x in P]); hist = list(P)
        for gen in range(99):                                    # differential evolution, current-to-pbest
            for i in range(60):
                pb = P[np.argsort(v)[-6:]][rng.integers(6)]; r1, r2 = P[rng.choice(60, 2, replace=False)]; F = rng.uniform(.4, .9)
                m = P[i] + F * (pb - P[i]) + F * (r1 - r2); m = np.where(m < 0, -m, m); m = np.where(m > 1, 2 - m, m).clip(0, 1)
                c = rng.random(E.ND) < .7; c[rng.integers(E.ND)] = True; u = np.where(c, m, P[i]); s = f(u)[obj]; hist.append(u)
                if s >= v[i]: P[i], v[i] = u, s
        found[("DE", obj)] = hist
    st = optuna.create_study(directions=["maximize", "maximize"], sampler=optuna.samplers.NSGAIISampler(seed=Y, population_size=80))
    st.optimize(lambda t: f(sugg(t)), n_trials=6000)
    nsga = [np.array([t.params[n] for n in E.NAMES]) for t in st.trials]; found[("NSGA", 0)] = found[("NSGA", 1)] = nsga
    out = {}; nev = len(cache)
    for (alg, obj), xs in found.items():
        top, seen = [], set()
        for x in sorted(xs, key=lambda x: -f(x)[obj]):
            key = json.dumps(mask(x), default=float)[:]
            if key not in seen: seen.add(key); top.append(x)
            if len(top) == 40: break
        rng = np.random.default_rng(7); best = (-9e9, None)
        for x in top:                                           # score = median of 24 neighbours
            med = np.median([E.stats(mask(np.clip(x + rng.normal(0, .05, E.ND), 0, 1)), b)[obj] for _ in range(24)])
            if med > best[0]: best = (med, x)
        x = best[1]; a_, s_, L = E.stats(mask(x), b)
        out[f"{alg}_{'ret' if obj == 0 else 'sharpe'}"] = dict(x=x.tolist(), p=mask(x), train=[a_, s_], med=float(best[0]), peak=f(top[0])[obj], L=L)
    out["_meta"] = dict(evals=nev + 6 * 40 * 24, secs=time.time() - t0)
    json.dump(out, open(f"data/o2/picks_{Y}.json", "w"), default=float)
    print(Y, out["_meta"], {k: (round(v["train"][0] * 100, 1), round(v["train"][1], 2), round(v["med"], 3)) for k, v in out.items() if k[0] != "_"}, flush=True)
if __name__ == "__main__":
    with Pool(2) as P: P.map(run_fold, [int(y) for y in sys.argv[1:]] or list(range(2021, 2028)), chunksize=1)
