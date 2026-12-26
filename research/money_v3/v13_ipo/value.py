"""What one retail application (one lot, about Rs 14,500) per mainboard IPO is worth. Real IPOs = whole-rupee issue price and over Rs 20cr traded on day one (board moves rarely pass both).
Subscription data is not in the files, so allotment odds are ASSUMED to fall as the listing gain rises (hot issues are oversubscribed). Sold at the opening print; 20% short-term tax."""
import pandas as pd, numpy as np
f = pd.read_pickle("data/events/ipo.pkl"); f = f[f.series.isin(["EQ", "BE"]) & (f.prevclose % 1 == 0) & (f.value > 2e8)]; f = f[f.date >= "2019"]; y = f.date.dt.year
print(f.groupby(y).agg(n=("g", "size"), mean=("g", "mean"), median=("g", "median"), win=("g", lambda v: (v > 0).mean())).round(3).T.to_string())
odds = {"hopeful (60/40/20/8%)": (.6, .4, .2, .08), "middle (60/25/8/3%)": (.6, .25, .08, .03), "harsh (90/20/4/1.5%)": (.9, .2, .04, .015)}
print("odds of a lot when the gain is <0 / 0-10% / 10-40% / >40%  ->  Rs a year per PAN after tax, applying to everything")
for k, p in odds.items():
    q = np.select([f.g < 0, f.g < .1, f.g < .4], p[:3], p[3]); r = (q * f.g * 14500).groupby(y).sum() * .8; print(f"{k:24s} mean {r.mean():7,.0f} | only issues that open higher (perfect filter) {((q*f.g*14500)[f.g>0].groupby(y).sum()*.8).mean():7,.0f} |", r.round(-2).astype(int).to_dict())
