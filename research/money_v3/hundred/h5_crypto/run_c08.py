"""C08 alone. Same selection as lib.select, but all nine gates are scored from one pass per side (same numbers, ~9x faster)."""
import sys, numpy as np, pandas as pd
import lib
src = open("lib.py").read()
a = src.index("            for gn in (G if overlay"); b = src.index("    r = pd.DataFrame(rows, columns=[\"v\", \"side\", \"gate\"")
new = '''            W0 = np.nan_to_num(Ws).astype(np.float32); Wp = np.vstack([np.zeros((1, W0.shape[1]), np.float32), W0[:-1]])
            g0 = np.einsum("ij,ij->i", W0, p.R - p.F)
            both = np.einsum("ij,ij->i", np.abs(W0 - Wp), p.cost); on = np.einsum("ij,ij->i", np.abs(W0), p.cost); off = np.einsum("ij,ij->i", np.abs(Wp), p.cost)
            for gn in (G if overlay else ["all"]):
                m = G[gn]; mp = np.r_[False, m[:-1]]
                d = daily(p, g0 * m - np.where(m & mp, both, np.where(m, on, np.where(mp, off, 0))))
                tr = d[(d.index >= TRAIN[0]) & (d.index < TRAIN[1])]
                te = d[(d.index >= TEST[0])]
                act = (tr != 0).mean()
                rows.append((name, sd, gn, tstat(tr.to_numpy()) if act > 0.05 else -9, tr.sum(), tstat(te.to_numpy()), te.sum()))
'''
exec(compile(src[:a] + new + src[b:], "lib.py", "exec"), lib.__dict__)
s = open("run_d.py").read()
exec(compile(s, "run_d.py", "exec"), {"__name__": "__main__", "__file__": "run_d.py"})
