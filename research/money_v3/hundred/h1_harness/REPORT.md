# H1: audit of the harness (in progress)
Early verdict: the grid is able to find an edge only when it is large. No evidence yet that a bug hides a profitable book.

## Planted edge (H01-H03), 60 liquid stocks, shuffled bars + drift following close>SMA37 (rule is in the grid), real costs
| drift bps/day | IC | gross bps/trade | pipeline t | pipeline Rs/yr | knows-the-rule t |
|---|---|---|---|---|---|
| 0 (shuffled control) | 0.000 | 0 | 0.98 | 0.29L | 2.1 |
| 2 | 0.007 | 27 | 1.18 | 0.34L | 5.0 |
| 5 | 0.018 | 73 | 2.51 | 0.75L | 9.5 |
| 10 | 0.038 | 162 | 6.94 | 2.05L | 16.6 |
| 20 | 0.077 | 420 | 15.1 | 4.64L | 31.3 |
Smallest detectable (t>3): between IC 0.02 and 0.04 (about 75-160 bps gross per trade). Controls: no FDR discoveries at 0 drift (null-BH 0).
Power is lost in selection: picks track the planted rule only 35-44% of the time; knowing the rule would detect IC 0.007.
