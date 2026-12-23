# money_v2 result (data to 2026-12-22; all history charged Dec-2026 costs)
**One edge found: selling out-of-the-money weekly NIFTY + SENSEX strangles and holding to expiry. Real but modest, with crash risk.
Status: PAPER TRADE. Not cleared for real money.**

## Rule (frozen before SENSEX was seen)
At the close of E-3, E-2 (and E-1 in "large"): sell the CE >= F + 1.5 x ATM straddle and PE <= F - 1.5 x straddle, one lot each, hold to
expiry. Code: `v6_strangle/{replicate,sim,robust,plans,paper}.py`.

## Evidence (bps of notional per expiry, net of costs)
| index | expiries | mean | t | win | worst |
|---|---|---|---|---|---|
| NIFTY 2019-26 | 410 | 5.0 | 2.6 | 84% | -562 |
| SENSEX 2024-26 (unseen when frozen) | 155 | 5.6 | 2.75 | 80% | -198 |
Independent rebuild: 4.9 / 5.5. All 63 index x distance x entry-day cells positive net. Every calendar year positive. Survives 3x slippage and
next-day-open entry. Little market beta.
**Weak points:** lead was found on full NIFTY history, so NIFTY t is flattered; filling at the day's low = zero edge; last 12 months t < 1;
one -10% week every ~3 years = zero edge; buying 5% crash wings halves the profit and t (1.3-1.7); no bid/ask history.

## Whole-lot plans, Rs 21L (options only, before tax)
| plan | Rs/yr 2019-23 (NIFTY only) | Rs/yr 2024-26 (both) | worst day | -10% overnight gap |
|---|---|---|---|---|
| small: E-2 | 62k | 90k | -64k | -13% |
| medium: E-3, E-2 | 108k | 203k | -186k | -27% |
| large: E-3, E-2, E-1 | 139k | 250k | -279k | -34% |
Options alone miss the protocol's 12% after-tax bar. Collateral (1/4 NIFTYBEES, 1/4 GOLDBEES, 1/2 liquid) earns its own return on top
(about 10% after tax in 2019-26; plan on 7-8%). E-3/E-2 "medium" was chosen for lot size after seeing results.

## Failed (TEST)
| track | result |
|---|---|
| V1 intraday NIFTY futures | signals mostly 1-5 bps gross vs 7.9 bps cost; frozen pick -45k/yr |
| V2 option variants: exit a day early, iron fly, monthly, buying premium | +2%, -55%, negative, negative |
| V3 hourly crypto, 6 families | best: short new listings 313k/yr pre-tax, t 1.6, 2026 lost, -149k with no loss offset |
| V4 survivor-free stock momentum/low-vol | 7.6% after tax vs NIFTY 500 8.2% |
| V5 futures: arbitrage, carry, trend, overnight, month-turn, gap drift | best: month turn 97k/yr, negative 2024-26 |

## Unconfirmed, must be settled before real money
Margins (13% of notional assumed); F&O tax treatment (CA); real fills; SEBI consultations on expiry days/settlement (May, Sep 2026);
SENSEX lot rises 20 -> 25 in Jan 2027. **GOAL.md sec 3 bans F&O, naked shorts and leverage and halts at -15%: the owner must amend it or not deploy.**
