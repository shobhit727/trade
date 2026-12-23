"""Strategy -> (kernel, [(param, default, lo, hi, kind)], status, note). kind: i int log-uniform, f float uniform,
l float log-uniform, x fixed. Rows with kernel None are not testable."""
import numpy as np
import kernels as K

P = lambda d=20, lo=3, hi=200: ("period", d, lo, hi, "i")
TH = lambda d, lo, hi, n="threshold": (n, d, lo, hi, "l")
F = lambda n, d, lo, hi: (n, d, lo, hi, "f")
I = lambda n, d, lo, hi: (n, d, lo, hi, "i")
EX, SI = "exact", "simplified"

def S(k, params, status=EX, note=""): return (getattr(K, "k_" + k), params, status, note)
NO = lambda why: (None, [], "not testable", why)

CAT = {
 "absolute_momentum": S("roc_th", [P(30), F("threshold", 0.0, 0.0, 0.15)]),
 "adaptive_allocation": S("roc_th", [P(20), TH(.005, .001, .15)]),
 "adx_trend": S("adx", [P(14, 3, 60), F("threshold", 25, 10, 40)], SI, "Wilder recursion over full history, not 300-bar window"),
 "anchored_vwap": S("vwap_dev", [P(50), TH(.02, .003, .3)], EX, "as coded: VWAP of whole 300-bar window; period only sets warmup"),
 "atr_breakout_strategy": S("atr_breakout", [P(14), F("multiplier", 1.5, .25, 4)]),
 "atr_trailing_stop": S("atr_trailing", [P(14, 3, 100), F("multiplier", 2, .5, 6)]),
 "basket": S("roc_th", [P(20), TH(.015, .001, .15)], EX, "single-name momentum despite the name"),
 "bollinger_band_squeeze": S("squeeze", [P(20), TH(.05, .01, .25)]),
 "bollinger_bands": S("bollinger", [P(20), F("n_std", 2, 1, 3), F("entry", 1, .3, 1.5)]),
 "breakout_momentum_strategy": S("breakout_mom", [P(20), I("mom_period", 10, 2, 100)]),
 "cci_strategy": S("cci", [P(20), F("entry", 100, 50, 250)]),
 "cmf_strategy": S("cmf", [P(20), F("upper", .1, 0, .3), F("lower", -.1, -.3, 0)]),
 "cointegration_strategy": S("coint", [P(30, 10, 120), F("entry", 1, .5, 3)], SI, "partner leg = market proxy (NSE EW index / BTC); only this leg traded"),
 "correlation_gate": S("corr_gate", [P(20, 5, 120), TH(.01, .001, .15), F("min_correlation", .3, 0, .8)], SI, "benchmark = market proxy"),
 "cross_sectional_strategy": S("roc_th", [P(20), TH(.015, .001, .15)], EX, "single-name momentum despite the name"),
 "cumulative_delta_strategy": S("cum_delta", [I("window", 30, 3, 200)]),
 "dema_strategy": S("dema", [P(20, 3, 100)], SI, "EMA over full history, not 300-bar window"),
 "dispersion_strategy": S("dispersion", [P(30), F("entry", 1, .25, 2.5)], EX, "as coded: z-score uses whole 300-bar window"),
 "distance_moving_average": S("dist_fade", [P(20), TH(.03, .003, .3)]),
 "donchian_channel": S("donchian", [P(20)]),
 "dual_momentum_strategy": S("ema_cross", [I("fast", 10, 2, 60), I("slow", 30, 10, 200)]),
 "dual_moving_average": S("ema_cross", [I("fast", 20, 2, 60), I("slow", 50, 10, 200)]),
 "ema_cross_strategy": S("ema_cross", [I("fast", 12, 2, 60), I("slow", 26, 10, 200)]),
 "ensemble_signals_strategy": S("ensemble", [P(20), I("rsip", 14, 3, 50), I("min_votes", 2, 1, 3)]),
 "fisher_transform": S("fisher", [P(10, 3, 100), F("entry", .5, .2, 3)]),
 "flag_pattern": S("flag", [P(5, 3, 40)]),
 "funding_basis_strategy": S("dist_follow", [P(20), F("threshold", 0.0, 0.0, .1)], EX, "as coded: price vs SMA, no funding data used"),
 "funding_trend_strategy": S("trend_roc", [P(30), TH(.005, .001, .15)], EX, "as coded: price only"),
 "gap_strategy": S("gap", [P(2, 1, 20), TH(.005, .001, .08)], EX, "with opens fed"),
 "garch_classic_strategy": S("garch", [P(14, 3, 60), F("multiplier", 1.2, 1.02, 1.6)]),
 "gaussian_strategy": S("gaussian", [P(30), F("entry", .8, .25, 3)]),
 "hull_moving_average": S("hull", [P(20, 4, 100)]),
 "implied_realized_volatility": S("impl_real", [P(14, 3, 60), TH(.005, .003, .08)], EX, "as coded: ATR/price only, no implied vol"),
 "inside_bar_pattern": S("inside_bar", [], EX, "no effective parameter: default = optimised = random"),
 "kama_strategy": S("kama", [P(20, 4, 100)], SI, "recursion over full history, not 300-bar window"),
 "keltner_channel": S("keltner_fade", [P(20), F("multiplier", 2, .5, 4)]),
 "keltner_momentum_strategy": S("keltner_mom", [P(20), F("multiplier", 2, .5, 4)]),
 "linear_regression_channel": S("linreg", [P(20, 5, 200), F("multiplier", 2, 0, 2.5)]),
 "liquidation_hunt_strategy": S("liq_hunt", [P(14, 3, 60)], EX, "period only sets warmup; effectively 1-day sign"),
 "macd_momentum_strategy": S("macd", [I("fast", 12, 3, 40), I("slow", 26, 15, 150), I("signal", 9, 2, 30)]),
 "macd_strategy": S("macd", [I("fast", 12, 3, 40), I("slow", 26, 15, 150), I("signal", 9, 2, 30)], EX, "identical code to macd_momentum"),
 "meta_strategy": S("meta", [P(20)], EX, "as coded: close vs SMA (no meta logic in the file)"),
 "mfi_strategy": S("mfi", [P(14, 3, 60), F("upper", 80, 60, 95), F("lower", 20, 5, 40)]),
 "momentum_factor_strategy": S("roc_th", [P(20), TH(.005, .001, .15)]),
 "momentum_volatility": S("mom_vol", [P(14, 3, 60), I("momperiod", 20, 3, 200), TH(.01, .001, .15)]),
 "moving_average_cross": S("sma_cross", [I("fast", 10, 2, 60), I("slow", 30, 10, 200)]),
 "multi_factor_strategy": S("multi_factor", [P(20), I("rsip", 14, 3, 50)]),
 "nr4_pattern": S("nr4", [P(4, 2, 30)]),
 "nse_intraday_trading (NseOrb)": NO("intraday opening-range: needs sub-day bars; returns 0 on daily bars"),
 "nse_intraday_trading (VwapRevert)": NO("intraday session VWAP; resets daily, never fires on daily bars"),
 "on_balance_volume": S("obv", [P(20)], EX, "as coded: sign of last signed volume; period only sets warmup"),
 "open_range_breakout": S("open_range", [P(15, 3, 100)], EX, "as coded: range of the oldest bars of the 300-bar window"),
 "price_channel_strategy": S("price_channel", [P(20)]),
 "rate_of_change": S("roc_th", [P(10), TH(.01, .001, .15)]),
 "rectangle_pattern": S("price_channel", [P(20)], EX, "identical code to price_channel"),
 "regime_switch_strategy": S("regime", [P(20), I("adx_p", 14, 3, 40)]),
 "regression_strategy": S("regression", [P(20, 5, 200)]),
 "relative_strength_strategy": S("roc_th", [P(20), TH(.005, .001, .15)], EX, "single-name momentum despite the name"),
 "resistance_strategy": S("resistance", [P(20)], EX, "long-only"),
 "rolling_cross": S("roll_cross", [I("fast", 10, 2, 60), I("slow", 30, 10, 200)]),
 "rsi_momentum_strategy": S("rsi_mom", [P(14, 2, 60), F("upper", 55, 50, 70), F("lower", 45, 30, 50)]),
 "rsi_strategy": S("rsi", [P(14, 2, 60), F("lower", 30, 10, 45), F("upper", 70, 55, 90)]),
 "spot_futures_arbitrage": S("zfade", [P(30), F("entry", 1, .25, 3)], EX, "as coded: price z-score, no futures data used"),
 "squeeze_strategy": S("squeeze", [P(20), ("squeeze_vol", .05, .01, .25, "l")], EX, "identical code to bollinger_band_squeeze"),
 "stablecoin_peg_strategy": S("dist_fade", [P(60), TH(.005, .002, .2, "entry")]),
 "stochastic_strategy": S("stoch", [P(14, 3, 100), F("lower", 20, 5, 40), F("upper", 80, 60, 95)]),
 "supertrend_strategy": S("supertrend", [P(10, 3, 60), F("multiplier", 3, 1, 6)], SI, "bands recursed over full history, not 300-bar window"),
 "support_strategy": S("support", [P(20)], EX, "short-only: never trades in NSE long/flat"),
 "tema_strategy": S("tema", [P(20, 3, 100)], SI, "EMA over full history, not 300-bar window"),
 "time_series_strategy": S("time_series", [P(40), F("threshold", 0.0, -.05, .1)]),
 "trend_mean_reversion": S("trend_cont", [I("slow", 40, 10, 200), I("period", 20, 3, 100), F("entry", 1.5, .25, 3)]),
 "trend_momentum_strategy": S("trend_mom", [I("fastperiod", 10, 2, 60), I("slow", 40, 10, 200), I("momperiod", 15, 3, 120), TH(.01, .001, .15)]),
 "trend_volume_strategy": S("trend_volume", [P(20), F("vol_ratio", 1.2, .8, 3)]),
 "triangle_pattern": S("dist_follow", [P(20), TH(.02, .003, .3, "width_pct")]),
 "triple_moving_average": S("triple_ma", [I("fast", 5, 2, 30), I("mid", 15, 8, 80), I("slow", 30, 20, 200)]),
 "volatility_expansion": S("vol_expansion", [("period", 1, 1, 1, "x"), F("multiplier", 1.8, 1.0, 3.5)]),
 "volatility_scaling": S("vol_scaling", [P(14, 3, 60), TH(.001, .001, .08, "min_vol")]),
 "volatility_target": S("vol_target", [P(14, 3, 60), TH(.01, .004, .05, "target")]),
 "volume_momentum_strategy": S("volume_momentum", [P(20), TH(.01, .001, .15)]),
 "volume_profile_strategy": S("dist_follow", [P(20), TH(.005, .001, .15)]),
 "volume_spike_strategy": S("volume_spike", [P(20), F("mult", 2, 1.1, 5)], EX, "long-only"),
 "volume_weighted_momentum": S("vw_momentum", [P(20, 3, 140), TH(.01, .001, .15)]),
 "vwap_strategy": S("vwap_dev", [P(20), TH(.01, .003, .3)], EX, "as coded: VWAP of whole 300-bar window"),
 "williams_r_strategy": S("williams", [P(14, 3, 100), F("lower", -80, -95, -60), F("upper", -20, -40, -5)]),
 "zscore_strategy": S("zscore", [P(20), F("entry", .8, .25, 2.5)], EX, "as coded: z over whole 300-bar window"),
 # top-level modules
 "trend_following": S("trend_following", [I("fast", 12, 3, 60), I("slow", 26, 15, 200), I("adx_period", 14, 5, 40), F("adx_threshold", 20, 5, 35), I("atr_period", 14, 5, 40), F("atr_multiplier", 2, 1, 5)]),
 "mean_reversion": S("mean_reversion", [I("lookback", 20, 5, 100), F("z_entry", 2, .8, 3), F("z_exit", .5, 0, 1), I("rsi_period", 14, 2, 30), F("rsi_oversold", 30, 15, 45), F("rsi_overbought", 70, 55, 85),
                     I("bb_period", 20, 5, 100), F("bb_std", 2, 1, 2.5), ("trend_period", 0, 0, 0, "x"), TH(.02, .01, .2, "take_profit"), TH(.02, .01, .2, "stop_loss"), I("max_hold_bars", 48, 3, 100)]),
 "stat_arb": S("stat_arb", [I("lookback", 60, 10, 200), F("z_entry", 2, 1, 3), F("z_exit", .4, 0, 1), F("min_correlation", .3, 0, .8)], SI, "leg B = market proxy; only leg A traded"),
 "ml_strategy": S("ml", [I("lookback", 100, 60, 500), I("horizon", 5, 1, 20), F("threshold", .55, .5, .65)], SI, "own 5-feature logistic regression in numba; repo's feature set/classifier not reproduced"),
}
# handled in funding.py / not testable
OTHER = {
 "funding_arb": ("funding.py", "min_funding_rate 1e-5..1e-3 (log), basis_entry_bps -5..30, basis_exit_bps -10..10", SI, "crypto only; daily bars, daily funding/3 as the 8h rate, spot+perp legs"),
 "market_making": (None, "", "not testable", "Avellaneda-Stoikov quoting needs an order book / tick data"),
}
N = 60

def samples(name):
    """[N, k] parameter matrix; row 0 = default. Seeded by strategy name."""
    import zlib
    _, ps, _, _ = CAT[name]
    rng = np.random.default_rng(zlib.crc32(name.encode()))
    out = np.zeros((N, max(len(ps), 1)))
    for j, (n, d, lo, hi, kind) in enumerate(ps):
        u = rng.random(N)
        if kind == "i": x = np.round(np.exp(np.log(lo) + u * (np.log(hi) - np.log(lo))))
        elif kind == "l": x = np.exp(np.log(lo) + u * (np.log(hi) - np.log(lo)))
        elif kind == "f": x = lo + u * (hi - lo)
        else: x = np.full(N, d)
        x[0] = d; out[:, j] = x
    names = [p[0] for p in ps]
    for a, b in (("fast", "slow"), ("fastperiod", "slow"), ("fast", "mid"), ("mid", "slow")):   # keep fast<slow
        if a in names and b in names:
            i, j = names.index(a), names.index(b)
            bad = out[:, i] >= out[:, j]; out[bad, j] = out[bad, i] * 2 + 1
    return out

def neighbours(name, k=7):
    """[N, k] indices of nearest samples (incl. self) in unit space."""
    _, ps, _, _ = CAT[name]
    X = samples(name)
    Z = np.zeros_like(X)
    for j, (n, d, lo, hi, kind) in enumerate(ps):
        x = np.log(np.maximum(X[:, j], 1e-9)) if kind in "il" else X[:, j]
        r = x.max() - x.min(); Z[:, j] = (x - x.min()) / r if r > 0 else 0
    return np.argsort(((Z[:, None, :] - Z[None, :, :]) ** 2).sum(-1), axis=1, kind="stable")[:, :k]
