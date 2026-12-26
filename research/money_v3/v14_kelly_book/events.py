"""One table of all same-day short signals 2010-26 on daily bars: results fall (v11, not F&O), faded gap-up (v12), first F&O-ban day (v9). Everything except g, lock, mkt is known the evening before."""
import glob, re, sys, numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
sys.path.insert(0, "."); P = pd.read_pickle("data/nse_full/panel.pkl"); cal = P["close"].index; nm = P["close"].columns; T = len(cal)
o, h, l, c, v = (P[k].to_numpy(np.float32) for k in ("open", "high", "low", "close", "value"))
def lag(a, k=1): b = np.full_like(a, np.nan); b[k:] = a[:-k]; return b
adv = pd.DataFrame(v).rolling(60, min_periods=20).median().to_numpy(np.float32); oc = c / o - 1; r1 = c / lag(c) - 1; sig = np.sqrt(pd.DataFrame(oc * oc).rolling(60, min_periods=30).mean().to_numpy(np.float32)); gap = o / lag(c) - 1
fo = np.load("data/events/fomem.npy").astype(bool); SM = pd.read_pickle("data/events/symmap.pkl"); col = {k: i for i, k in enumerate(nm)}
s = pd.concat([pd.read_parquet(f, columns=["date", "symbol", "series", "open", "close"]) for f in sorted(glob.glob("data/nse_full/cm_20*.parquet"))]); s["symbol"] = s.symbol.str.strip(); s["series"] = s.series.str.strip()
u = pd.concat([(lambda q: q[(q.inst.str.strip() == "FUTIDX") & (q.symbol.str.strip() == "NIFTY") & (q.contracts > 0)])(pd.read_parquet(f, columns=["date", "inst", "symbol", "expiry", "open", "close", "contracts"])) for f in sorted(glob.glob("data/nse_full/fo_20*.parquet"))])
u = u.sort_values(["date", "contracts"], ascending=[True, False]).drop_duplicates("date"); nb = pd.Series((u.close / u.open - 1).to_numpy(), pd.to_datetime(u.date)).reindex(cal)      # NIFTYBEES opening prints are stray trades (up to 3% off): not used
print("NIFTY futures days", int(nb.notna().sum()), "open->close bps by 4 years", (nb["2010":].groupby(nb["2010":].index.year // 4 * 4).mean() * 1e4).round(1).to_dict())
b = s[s.series.isin(["BE", "BZ"])]; bi = cal.get_indexer(pd.to_datetime(b.date)); bj = np.array([col.get(a, col.get(SM.get(a, ""), -1)) for a in b.symbol]); k = (bi >= 0) & (bj >= 0); be = np.zeros((T, len(nm)), bool); be[bi[k], bj[k]] = True
E = []                                                                   # (entry day, stock, source, rank strength)
q = pd.read_pickle("data/events/pr.pkl")[0]; q = q[q.purpose.str.contains("result", case=False)].copy(); q["md"] = pd.to_datetime(q.mdate, format="%d-%b-%Y", errors="coerce"); q["j"] = [col.get(x, col.get(SM.get(x, ""), -1)) for x in q.symbol.str.strip()]
q = q[q.j >= 0].dropna(subset=["md"]); q["r"] = cal.searchsorted(q.md); q = q[(q.r > q.i) & (q.r < T - 2) & (q.r > 60)].drop_duplicates(["j", "r"]); r, j = q.r.to_numpy(), q.j.to_numpy()
re_ = c[r + 1, j] / c[r - 1, j] - 1; vs = np.maximum(v[r, j], v[r + 1, j]) / adv[r - 1, j]; k = (re_ < -.02) & (vs > 2) & ~fo[r + 1, j]; E.append(pd.DataFrame(dict(i=r[k] + 2, j=j[k], src="results", st=-re_[k])))
gi, gj = np.nonzero((gap > .03) & (c < o) & ((c - l) / np.maximum(h - l, 1e-6) < .2)); E.append(pd.DataFrame(dict(i=gi + 1, j=gj, src="gap", st=np.abs(r1 / lag(pd.DataFrame(r1).rolling(60, min_periods=30).std().to_numpy(np.float32)))[gi, gj])))
ban = {}
for f in sorted(glob.glob("data/events/ban/*.csv")):
    t = open(f, errors="ignore").read(); d = pd.Timestamp(re.search(r"([^/]+)\.csv", f)[1]); m = re.search(r"(\d{1,2}-[A-Za-z]{3}-\d{4})", t[:200])
    if m and pd.Timestamp(m[1]) != d: continue
    ban[d] = {p[1].strip() for p in (x.split(",") for x in t.split("\n")[1:]) if len(p) > 1 and p[1].strip()}
E.append(pd.DataFrame([(i, col.get(a, col.get(SM.get(a, ""), -1)), "ban", 0.) for i in range(1, T) if cal[i] in ban and cal[i - 1] in ban for a in ban[cal[i]] - ban[cal[i - 1]]], columns=["i", "j", "src", "st"]))
X = pd.concat(E); X = X[(X.j >= 0) & (X.i < T) & (X.i > 60)]; i, j = X.i.to_numpy(), X.j.to_numpy(); X = X.assign(d=cal[i], s=nm[j], adv=adv[i - 1, j], sig=sig[i - 1, j], pc=c[i - 1, j], fo=fo[i - 1, j], be=be[i, j], op=o[i, j], g=-oc[i, j])
lk = (c[i, j] >= h[i, j] * .9999) & (r1[i, j] > .045); nx = o[np.minimum(i + 1, T - 1), j] * 1.02; X["g"] = np.where(lk & np.isfinite(nx), 1 - nx / o[i, j], X.g); X["nofill"] = (o[i, j] <= l[i, j] * 1.0001) & (gap[i, j] < -.045); X["mkt"] = nb.to_numpy()[i]
X = X[~X.be & ~X.nofill & (X.adv > 2e7) & (X.pc > 20) & (X.d >= "2010")].dropna(subset=["g", "sig"]).drop(columns=["be", "nofill"]); X.to_pickle("data/events/short_x.pkl"); print(X.groupby(["src", X.d.dt.year // 4 * 4]).agg(n=("g", "size"), bps=("g", lambda a: a.mean() * 1e4), sig=("sig", "mean")).round(3).to_string())
