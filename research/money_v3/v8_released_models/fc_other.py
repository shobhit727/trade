"""Chronos-2 and EXAONE Forecast for Finance, zero-shot on raw close prices, context 512. Output: q10/q50/q90 paths. Usage: fc_other.py chronos|exaone"""
import sys, time, numpy as np, pandas as pd, torch
from common import *
torch.set_num_threads(2); torch.manual_seed(1); which = sys.argv[1]; L = 512
if which == "chronos":
    from chronos import Chronos2Pipeline
    pipe = Chronos2Pipeline.from_pretrained(str(M / "chronos-2"), device_map="cpu")
    def fc(series, h):
        q, _ = pipe.predict_quantiles([torch.tensor(s, dtype=torch.float32) for s in series], prediction_length=h, quantile_levels=[.1, .5, .9], context_length=L, batch_size=256)
        return np.stack([x[0].numpy().T for x in q])                      # (n,3,h)
else:
    sys.path.insert(0, str(M / "exaone_code/src"))
    from exaone_forecast.finance.forecaster import EXAONEFinanceForecaster
    f = EXAONEFinanceForecaster(ckpt_dir=str(M / "exaone_ck"), device="cpu"); qi = [f.quantiles.index(v) for v in (.1, .5, .9)]
    def fc(series, h): return f.predict(series, h, batch_size=128)[:, qi]
t0 = time.time()
def save(task, d, names, series, h):
    out = FC / f"{which}_{task}_{d:%Y%m%d}.npz"
    if not out.exists(): np.savez_compressed(out, names=np.array(names), q=fc(series, h).astype("float32"), last=np.array([s[-1] for s in series]))
p = panel()["close"]
for n, d in enumerate(nse_dates()):
    names, X, _, _ = nse_windows(d, 256)                                  # same universe as Kronos
    k = p.index.get_loc(d); h_ = [p[s].iloc[:k + 1].dropna().to_numpy("float32")[-L:] for s in names]
    save("nse", d, names, h_, 20)
    if n % 10 == 0: print("nse", n, int(time.time() - t0), flush=True)
for n, d in enumerate(crypto_dates()):
    names = crypto_windows(d, 256)[0]; D = crypto_data()
    save("crypto", d, names, [D[s].close.iloc[:D[s].index.searchsorted(d)].to_numpy("float32")[-L:] for s in names], 72)
    if n % 10 == 0: print("crypto", n, int(time.time() - t0), flush=True)
for d in nifty_days():
    X, _, ft = nifty_window(d, L, 4); save("nifty", d, ["NIFTY"], [X[:, 3].astype("float32")], 21)
for d in niftyd_dates():
    save("niftyd", d, ["NIFTY"], [niftyd_window(d, L)[0][:, 3].astype("float32")], 5)
print("done", which, int(time.time() - t0))
