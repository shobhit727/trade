import sys, json; from multiprocessing import Pool
from lib import *
base = []
for g in (False, True):
    base += [cfg(s, gate=g) for s in ("m121", "m61", "nse", "hi52", "resid")]
    base += [cfg(u=u, gate=g) for u in ("top200", "mid", "small", "all2")]
    base += [cfg(q=3, gate=g), cfg("lowvol", gate=g), cfg("strev", gate=g), cfg("blend", gate=g)]
base += [cfg(n=15, gate=True), cfg(n=30, gate=True)]
def one(c_):
    out = dict(c_)
    for k, per in (("tr", TRAIN), ("va", VALID)):
        s = stats(run(c_, *per)); b = rstats(ew_bench(c_["u"], *per))
        out |= {f"{k}_cagr": s["cagr"], f"{k}_sh": s["sharpe"], f"{k}_dd": s["dd"], f"{k}_xc": s["cagr"] - b["cagr"], f"{k}_xs": s["sharpe"] - b["sharpe"]}
    return out
if __name__ == "__main__":
    todo = base if len(sys.argv) < 2 else [cfg(**x) for x in json.loads(sys.argv[1])]
    with Pool(2) as p: res = pd.DataFrame(p.map(one, todo))
    f = Path(__file__).parent / "trainvalid.csv"
    if len(sys.argv) > 1: res = pd.concat([pd.read_csv(f), res])
    res.to_csv(f, index=False)
    res["score"] = res[["tr_xs", "va_xs"]].min(axis=1)
    pd.set_option("display.width", 250)
    print(res.round(3).to_string(index=False)); print(len(res), "configs")
