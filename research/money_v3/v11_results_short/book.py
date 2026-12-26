"""Account result of the results-day short on Rs 21L with real 1-minute fills. Up to 5 stocks a day, Rs 4.2L each, at most 1% of daily value and 5% of the entry-window value.
Costs: STT, exchange, SEBI, stamp, GST, brokerage (3.5 bps + Rs 47 brokerage), plus slippage on top of the average traded price."""
import contextlib, io, sys, numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
sys.path.insert(0, "."); sys.path.insert(0, "research/money_v3/v11_results_short")
from research.money_v2.costs import fo_tax
buf = io.StringIO()
with contextlib.redirect_stdout(buf): import fills as F
print("\n".join(buf.getvalue().splitlines()[:12])); C = 21e5; M = F.M; X = F.x
mis = F.mis or set(); cal = pd.read_pickle("data/nse_full/panel.pkl")["close"].index; cal = cal[cal >= "2022-01-01"]
W = {"open print": 1, "VWAP 09:16-09:20": 1, "VWAP 09:20-09:30": 2, "VWAP 09:30-10:00": 6}
def book(col, slip, K=5, filt=None, lev=1.):
    q = M if filt is None else M[filt(M)]; full = X if filt is None else X[filt(X)]                      # rank among ALL candidates, so missing data is not replaced by the next name
    pick = full.sort_values(["d", "react"]).groupby("d").head(K)[["d", "s"]]; q = q.merge(pick, on=["d", "s"]).dropna(subset=[col])
    z = np.minimum(np.minimum(C * lev / K, .01 * q.adv), .05 * W[col] * q.val5); p = (z * (q[col] - .00035 - 2 * slip / 1e4) - 47).groupby(q.d).sum().reindex(cal).fillna(0)
    return p, len(q) / max(1, len(pick)), z.mean() / 1e5, len(q)
def show(n, *a, **k):
    p, cov, z, m = book(*a, **k); f = []
    for a_, b_ in (("2022", "2026"), ("2022", "2024"), ("2025", "2025"), ("2026", "2026")):
        q = p[a_:b_]; y = len(q) / 248; Y = q.groupby(q.index.year).sum(); f.append(f"{q.sum()/y/1e5:5.1f} ({(q.sum()-sum(fo_tax(Y)))/y/1e5:4.1f}) t{q.mean()/q.std()*len(q)**.5:4.1f}")
    eq = p.cumsum(); print(f"{n:44s} cov {cov:.0%} n{m:5d} size {z:.1f}L", " | ".join(f), f"| DD {(eq-eq.cummax()).min()/C*100:4.0f}% worst day {p.min()/C*100:.1f}%"); return p
if __name__ == "__main__":
    print("\npre-tax L/yr (after tax) t:   2022-26 | 2022-24 | 2025 | 2026")
    on = lambda q: q.s.isin(mis); nf = lambda q: q.s.isin(mis) & ~q.fo.astype(bool)
    for col in W: show(col + ", slip 0", col, 0)
    V = "VWAP 09:16-09:20"
    for sl in (5, 10, 15): show(f"{V}, slip {sl}/side", V, sl)
    show("  on broker list, slip 5", V, 5, filt=on); b = show("  broker list, not F&O, slip 5", V, 5, filt=nf); show("  broker list, not F&O, slip 10", V, 10, filt=nf)
    show("  broker list, not F&O, open print, slip 10", "open print", 10, filt=nf); show("  same VWAP, 10 names, slip 5", V, 5, K=10, filt=nf); show("  same VWAP, 2x intraday margin, slip 5", V, 5, filt=nf, lev=2.); show("  same VWAP, entry 09:20-09:30, slip 5", "VWAP 09:20-09:30", 5, filt=nf)
    t = b[b != 0]; print("without 10 best days, L/yr", round((b.sum() - b.nlargest(10).sum()) / (len(b) / 248) / 1e5, 2), "| trading days a year", round(len(t) / len(b) * 248))
    b.rename("pnl_rs").to_csv("research/money_v3/v11_results_short/daily.csv", index_label="date")
