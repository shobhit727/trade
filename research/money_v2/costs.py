"""Today's (Dec 2026) Indian trading costs and tax, applied to ALL history: the question is what pays now.
Rates: Zerodha charges page via research agent; STT per Budget 2026 (from 2026-04-01). All values in rupees."""
CAPITAL = 2_100_000.0
GST, SEBI = 0.18, 10 / 1e7

def option(premium, qty, side, slip_mult=1.0):
    """Cost of one option order. side 'S'/'B'. Slippage = half-spread: max(Rs 0.10, 0.5% of premium) per unit."""
    v = premium * qty; tx = v * 0.0003553
    c = 20 + tx + v * SEBI + GST * (20 + tx + v * SEBI)
    c += v * 0.0015 if side == "S" else v * 0.00003
    return c + slip_mult * max(0.10, 0.005 * premium) * qty

def future(price, qty, side, slip_bps=1.0):
    """Index futures order: use slip_bps 1 for NIFTY/BANKNIFTY, 3 for liquid stock futures, 5+ for others."""
    v = price * qty; b = min(20, 0.0003 * v); tx = v * 0.0000183
    c = b + tx + v * SEBI + GST * (b + tx + v * SEBI)
    c += v * 0.0005 if side == "S" else v * 0.00002
    return c + v * slip_bps / 1e4

def equity(price, qty, side, intraday, slip_bps=5.0):
    v = price * qty; b = min(20, 0.0003 * v) if intraday else 0.0; tx = v * 0.0000307
    c = b + tx + v * SEBI + GST * (b + tx + v * SEBI)
    if intraday: c += v * 0.00025 if side == "S" else v * 0.00003
    else: c += v * 0.001 + (v * 0.00015 if side == "B" else 15.93)
    return c + v * slip_bps / 1e4

SLABS = ((4e5, 0), (8e5, .05), (12e5, .10), (16e5, .15), (20e5, .20), (24e5, .25), (float("inf"), .30))
def slab_tax(income):
    """New regime FY2026-27 incl. 87A rebate with marginal relief and 4% cess (surcharge above 50L ignored)."""
    t = lo = 0.0
    for hi, r in SLABS:
        t += max(0, min(income, hi) - lo) * r; lo = hi
    if income <= 12e5: t = 0.0
    else: t = min(t, income - 12e5)
    return t * 1.04

def fo_tax(profits, other_income=None):
    """Yearly F&O/business profits in order -> yearly tax. Losses carry forward (8y). other_income=None: flat 31.2%."""
    cf, out = 0.0, []
    for p in profits:
        n = p + cf; cf = min(n, 0); n = max(n, 0)
        out.append(n * .312 if other_income is None else slab_tax(other_income + n) - slab_tax(other_income))
    return out
