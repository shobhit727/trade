"""All subsets (<=18 streams) / greedy of daily pnl streams, chosen on TRAIN."""
import numpy as np
from lib import *
def subsets(D):
    """D: DataFrame days x streams (fractions). returns list of column names with best train t."""
    tr = D[(D.index >= TRAIN[0]) & (D.index < TRAIN[1])]
    k = D.shape[1]; mu = tr.mean().to_numpy(); C = np.cov(tr.to_numpy().T).reshape(k, k)
    if k <= 18:
        M = ((np.arange(1, 2**k)[:, None] >> np.arange(k)) & 1).astype(np.float32)
        num = M @ mu; den = np.sqrt(np.maximum(np.einsum("ij,ij->i", M @ C, M), 1e-20))
        b = M[np.argmax(num / den)].astype(bool)
    else:
        b = np.zeros(k, bool); best = -9
        while True:
            cand = [(mu[b | (np.arange(k) == i)].sum() / np.sqrt(C[np.ix_(b | (np.arange(k) == i), b | (np.arange(k) == i))].sum()), i) for i in range(k) if not b[i]]
            if not cand or max(cand)[0] <= best: break
            best, i = max(cand); b[i] = True
    return list(D.columns[b]), (2**k - 1 if k <= 18 else k * k)
