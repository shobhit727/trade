# money_v3: failed or blocked
**Failed**
- Per-instrument tuning of every repo strategy: NSE -3.3%/yr vs +9.4% buy-and-hold; crypto -5.5%/yr. Training rank barely predicts the next window (0.17 NSE, 0.04 crypto). Caveat: this test could only detect large edges (about 75-160 bps gross per trade), so it rules out big edges, not small ones.
- Optimisers (NSGA-II, DE, TPE) on the index strangle: below the untuned rule on unseen years.
- Picking the best of 16.8M strategy subsets: Sharpe 1.40 vs 1.60 for a random subset. Return-seeking sizing: drawdown -111%.
- Stock options: implied-minus-realised long-short, dispersion, covered calls, buying cheap options, earnings proxy (t 1.0).
- Option structures (h4): calendars, diagonals, ratios, broken wings, condors, same-day and expiry-day selling, relative value, long straddles, covered calls, cash-secured puts, box/parity arbitrage (gone at next open), cash-and-carry (liquid-fund return).
- Machine learning on all NSE stocks (h2): 0 of 20 beat equal weight. Released models (v8: Kronos, EXAONE, Chronos-2): no usable direction skill.
- Shorting overnight risers (v7): the profit was in stocks locked at the upper circuit, which cannot be covered.
- Crypto grid (v10): an hourly-bar artefact, a loss on 1-minute prices.
- Buying after a 20% five-day rise on low volume (v12): the profit was in trade-to-trade and locked stocks. Shorting any 6% fall on volume: a loss in 2010-21.

**Blocked**
- Dividend mispricing and gold covered calls: no dividend or gold option data.
- MCX commodity options: mcxindia.com refuses automated access, and we don't work around refusals. Needs a broker login that provides the data.
- Historical option bid/ask: not in any free source found. Only live paper trading with broker quotes can settle fills.
