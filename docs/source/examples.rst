========
Examples
========

Every table on this page was generated directly from live U.S. market, fundamental, and macroeconomic data fetched via ``YahooProvider``, ``FREDProvider``, and ``BLSProvider`` with zero API keys. The figures are drawn by ``docs/make_figures.py`` from the same real-data snapshots the test suite reads (``tests/fixtures/``), so they always match the tables.

Example 1: Why a 60/40 Portfolio Lost 22.83% in 2022
----------------------------------------------------

*Data through: 2022-12-30 (attribution window: 2022-01-03 to 2022-12-30; 63-day rolling betas known the day before; Carino multi-period linking).*

.. image:: _static/drawdown_attribution.png
   :alt: 10-year real yield in 2022 and a waterfall attributing a 60/40 portfolio's 2022 loss to macro factors
   :width: 100%

A classic balanced portfolio (60% ``SPY``, 40% ``TLT``) is attributed to two macro factors. Returns start 63 trading days before 2022 so the first rolling beta is ready on the first trading day of the year; each day's contribution uses only betas estimated from the 63 days before it.

.. code-block:: python

    from factorset import MacroFactorEngine, YahooProvider, attribute_macro_returns

    engine = MacroFactorEngine(cache_dir=".factorset_cache")
    yahoo = YahooProvider(cache_dir=".factorset_cache")

    raw_macro = engine.build_panel(
        start="2021-01-01",
        end="2022-12-31",
        factors=["real_rate_10y", "breakeven_inflation"],
        standardize=False,
    )
    rets = yahoo.get_returns(["SPY", "TLT"], start="2021-10-01", end="2022-12-31")
    attribution = attribute_macro_returns(
        {"SPY": 0.60, "TLT": 0.40}, rets, raw_macro, window=63, link_method="carino"
    )
    print(attribution.start.date(), attribution.end.date())
    print(attribution.summary)

.. list-table::
   :header-rows: 1

   * - Component
     - Cumulative Return Contribution (2022-01-03 to 2022-12-30)
   * - real_rate_10y (rose from -1.04% to +1.58%)
     - -14.79%
   * - breakeven_inflation
     - +2.83%
   * - residual
     - -10.87%
   * - **portfolio_return (exact sum)**
     - **-22.83%**

**Takeaway:** Stocks and long Treasuries fell together in 2022 because both were exposed to the same thing: about two-thirds of the portfolio's ``-22.83%`` loss (``-14.79`` points) is explained by the 2.62-point rise in 10-year real yields, something a look at the two tickers alone would not reveal.

Example 2: Hidden Interest-Rate Concentration Across Disjoint Portfolios
------------------------------------------------------------------------

*Data through: 2026-12-24 (63-day rolling raw macro betas).*

.. image:: _static/hidden_concentration.png
   :alt: Two portfolios with zero holdings in common and nearly identical macro exposure direction
   :width: 100%

Portfolio A holds U.S. Treasuries (50% ``TLT``, 50% ``IEF``); Portfolio B holds zero Treasuries—only investment-grade credit, REITs, and utilities (50% ``LQD``, 25% ``VNQ``, 25% ``XLU``).

.. code-block:: python

    from factorset import (
        MacroFactorEngine,
        YahooProvider,
        compute_macro_betas,
        detect_hidden_concentration,
    )

    engine = MacroFactorEngine(cache_dir=".factorset_cache")
    yahoo = YahooProvider(cache_dir=".factorset_cache")

    raw_macro = engine.build_panel(
        start="2021-01-01",
        end="2026-12-24",
        factors=["real_rate_10y", "breakeven_inflation", "hy_credit_spread"],
        standardize=False,
    )
    etfs = ["TLT", "IEF", "LQD", "VNQ", "XLU"]
    etf_rets = yahoo.get_returns(etfs, start="2021-01-01", end="2026-12-24")
    etf_betas = compute_macro_betas(etf_rets, raw_macro, window=63, use_factor_changes=True).dropna(how="all")
    loadings = etf_betas.iloc[-1].unstack(level="factor").reindex(etfs)

    hc = detect_hidden_concentration(
        {"TLT": 0.50, "IEF": 0.50},
        {"LQD": 0.50, "VNQ": 0.25, "XLU": 0.25},
        loadings,
    )
    print(hc.holdings_overlap, hc.factor_cosine, hc.is_hidden_concentration)
    print(hc.comparison)

.. list-table::
   :header-rows: 1

   * - Macro Factor
     - Portfolio A (TLT/IEF)
     - Portfolio B (LQD/VNQ/XLU)
     - Difference (A - B)
   * - real_rate_10y
     - -0.1075
     - -0.0417
     - -0.0658
   * - breakeven_inflation
     - -0.1472
     - -0.0847
     - -0.0625
   * - hy_credit_spread
     - 0.0096
     - -0.0078
     - 0.0173

Summary metrics: **Holdings overlap = 0.00%**, **Factor cosine similarity = 0.9761**, **Hidden concentration flagged = True**.

**Takeaway:** Despite having zero overlapping tickers, Portfolio A and Portfolio B point in nearly the exact same macro risk direction (cosine similarity ``0.9761``) because corporate bonds, REITs, and utilities embed substantial duration exposure to real yields and inflation expectations.

Example 3: U.S. Equity Style Exposure and Exact Return Attribution
------------------------------------------------------------------

*Data through: 2026-12-24 (attribution window: 2025-01-03 to 2026-12-24; Carino multi-period linking).*

.. image:: _static/style_attribution.png
   :alt: Style tilt of an equal-weight AAPL, MSFT, NVDA, AMZN portfolio and a waterfall of its return attribution
   :width: 100%

We evaluate an equal-weighted 4-stock mega-cap portfolio (25% each in ``AAPL``, ``MSFT``, ``NVDA``, ``AMZN``) inside a 16-stock diversified U.S. large-cap universe (``AAPL``, ``MSFT``, ``NVDA``, ``AMZN``, ``META``, ``GOOGL``, ``JPM``, ``BAC``, ``XOM``, ``CVX``, ``JNJ``, ``UNH``, ``PG``, ``KO``, ``CAT``, ``HD``). Because the illustrative cross-section has 16 stocks across 6 factors plus an intercept, daily factor-return estimates are noisier than in a broader index universe; in production, pass a wider cross-section (e.g. S&P 500 or Russell 1000).

.. code-block:: python

    from factorset import StyleFactorEngine, attribute_style_returns, compute_style_exposure

    universe = [
        "AAPL", "MSFT", "NVDA", "AMZN", "META", "GOOGL",
        "JPM", "BAC", "XOM", "CVX", "JNJ", "UNH", "PG", "KO", "CAT", "HD",
    ]
    style_engine = StyleFactorEngine(cache_dir=".factorset_cache")
    styles = style_engine.build_style_panels(universe, start="2025-01-01", end="2026-12-24")

    weights = {"AAPL": 0.25, "MSFT": 0.25, "NVDA": 0.25, "AMZN": 0.25}
    latest_exposure = compute_style_exposure(weights, styles, as_of="2026-12-24")

    stock_rets = yahoo.get_returns(universe, start="2025-01-01", end="2026-12-24")
    attribution = attribute_style_returns(weights, stock_rets, styles, link_method="carino")
    print(latest_exposure)
    print(attribution.summary)

.. list-table::
   :header-rows: 1

   * - Component
     - Latest Style Exposure (z-score, 2026-12-24)
     - Cumulative Return Contribution (2025-01-03 to 2026-12-24)
   * - size
     - 1.2944
     - -3.81%
   * - momentum
     - -0.2395
     - +8.76%
   * - volatility
     - 0.5802
     - +0.90%
   * - beta
     - 0.8094
     - -8.35%
   * - value
     - -0.6342
     - +0.50%
   * - quality
     - 0.9439
     - -7.80%
   * - residual (specific + intercept)
     - --
     - +38.19%
   * - **portfolio_return (exact sum)**
     - --
     - **+28.39%**

Exact additivity check: ``abs(sum(contributions) + residual - portfolio_return) = 5.55e-16``.

**Takeaway:** The four-stock portfolio carries strong positive tilts toward large size (``+1.29``), quality (``+0.94``), and market beta (``+0.81``) with an anti-value tilt (``-0.63``); over 2025–2026 its ``+28.39%`` compounded gain was driven by market/stock-specific return (``+38.19%``) and momentum (``+8.76%``), partially offset by beta, quality, and size factor headwinds.

Example 4: Macro Betas of SPY, TLT, and GLD
-------------------------------------------

*Data through: 2026-12-24 (63-day rolling OLS on daily raw factor changes, ``standardize=False``).*

.. image:: _static/macro_betas.png
   :alt: Macro betas of SPY, TLT and GLD to real yields, breakeven inflation and credit spreads
   :width: 100%

.. code-block:: python

    from factorset import compute_macro_betas

    rets = yahoo.get_returns(["SPY", "TLT", "GLD"], start="2021-01-01", end="2026-12-24")
    betas = compute_macro_betas(rets, raw_macro, window=63, use_factor_changes=True).dropna(how="all")
    print(betas.iloc[-1].unstack(level="factor").reindex(["SPY", "TLT", "GLD"]))

.. list-table::
   :header-rows: 1

   * - Asset
     - real_rate_10y
     - breakeven_inflation
     - hy_credit_spread
   * - SPY
     - 0.1198
     - 0.1285
     - -0.0026
   * - TLT
     - -0.1367
     - -0.1921
     - 0.0136
   * - GLD
     - 0.0004
     - -0.1317
     - 0.0055

**Takeaway:** A 1-percentage-point jump in 10-year real yields or breakeven inflation hurts long-duration Treasuries (``TLT`` betas of ``-0.1367`` and ``-0.1921``), whereas ``SPY`` trades positively with rising real yields and inflation expectations over the trailing quarter.

Example 5: Current Macroeconomic Regime
---------------------------------------

*Data through: 2026-12-25.*

.. image:: _static/regime_map.png
   :alt: Growth versus inflation map showing the U.S. economy in the Goldilocks quadrant on 2026-12-25
   :width: 100%

.. code-block:: python

    from factorset import MacroFactorEngine

    engine = MacroFactorEngine(cache_dir=".factorset_cache")
    regimes = engine.build_regime_report(start="2021-01-01", end="2026-12-25", zscore_window=252)
    print(regimes[["growth", "inflation", "liquidity", "risk_appetite", "macro_regime"]].tail(5))

.. list-table::
   :header-rows: 1

   * - Date
     - Growth
     - Inflation
     - Liquidity
     - Risk Appetite
     - Macro Regime
   * - 2026-12-21
     - 0.3897
     - -0.0337
     - -0.5098
     - -1.0046
     - Goldilocks
   * - 2026-12-22
     - 0.4311
     - 0.0028
     - -0.4274
     - -1.0480
     - Reflation
   * - 2026-12-23
     - 0.3932
     - -0.0090
     - -0.4304
     - -0.9424
     - Goldilocks
   * - 2026-12-24
     - 0.4444
     - -0.0040
     - -0.4887
     - -0.6928
     - Goldilocks
   * - 2026-12-25
     - 0.4407
     - -0.0054
     - -0.4829
     - -0.6819
     - Goldilocks

**Takeaway:** As of 2026-12-25, above-trend growth (``+0.44``) paired with slightly below-trend inflation (``-0.01``) places the U.S. economy on the Goldilocks side of the Goldilocks/Reflation boundary, while tight liquidity (``-0.48``) and negative risk appetite (``-0.68``) remain headwinds.

Example 6: Historical Asset Performance Across Four Macro Regimes
-----------------------------------------------------------------

*Data through: 2026-12-24 (sample: 2021-01-01 to 2026-12-24; strictly point-in-time with ``lag_regime_days=1``). Note that max drawdown is computed over the concatenated sequence of trading days spent in each regime across the 6-year sample.*

.. image:: _static/regime_performance.png
   :alt: Heatmap of annualized returns of SPY, TLT, GLD and HYG in each of the four macro regimes
   :width: 100%

.. code-block:: python

    from factorset import backtest_regime_performance

    etf_rets = yahoo.get_returns(["SPY", "TLT", "GLD", "HYG"], start="2021-01-01", end="2026-12-24")
    perf = backtest_regime_performance(etf_rets, regimes["macro_regime"], lag_regime_days=1)
    print(perf)

.. list-table::
   :header-rows: 1

   * - Regime
     - Asset
     - Trading Days
     - Ann. Return
     - Ann. Volatility
     - Sharpe
     - Max Drawdown
     - Daily Hit Rate
   * - Goldilocks
     - SPY
     - 220
     - +17.40%
     - 12.88%
     - 1.35
     - -6.98%
     - 60.45%
   * - Goldilocks
     - TLT
     - 220
     - +5.05%
     - 11.68%
     - 0.43
     - -9.19%
     - 50.91%
   * - Goldilocks
     - GLD
     - 220
     - +40.55%
     - 20.69%
     - 1.96
     - -11.87%
     - 60.91%
   * - Goldilocks
     - HYG
     - 220
     - +5.61%
     - 3.95%
     - 1.42
     - -1.72%
     - 53.64%
   * - Reflation
     - SPY
     - 443
     - +8.26%
     - 13.96%
     - 0.59
     - -12.06%
     - 54.18%
   * - Reflation
     - TLT
     - 443
     - +4.88%
     - 12.53%
     - 0.39
     - -14.15%
     - 49.44%
   * - Reflation
     - GLD
     - 443
     - -7.91%
     - 18.15%
     - -0.44
     - -33.31%
     - 51.69%
   * - Reflation
     - HYG
     - 443
     - +0.56%
     - 3.95%
     - 0.14
     - -4.43%
     - 51.02%
   * - Stagflation
     - SPY
     - 284
     - -4.48%
     - 21.02%
     - -0.21
     - -24.86%
     - 47.89%
   * - Stagflation
     - TLT
     - 284
     - -25.52%
     - 16.61%
     - -1.54
     - -31.55%
     - 47.18%
   * - Stagflation
     - GLD
     - 284
     - -0.47%
     - 22.58%
     - -0.02
     - -23.46%
     - 52.46%
   * - Stagflation
     - HYG
     - 284
     - -6.03%
     - 9.65%
     - -0.62
     - -14.60%
     - 46.13%
   * - Deflation
     - SPY
     - 554
     - +28.35%
     - 18.10%
     - 1.57
     - -12.88%
     - 54.69%
   * - Deflation
     - TLT
     - 554
     - -11.69%
     - 17.54%
     - -0.67
     - -26.33%
     - 49.28%
   * - Deflation
     - GLD
     - 554
     - +22.92%
     - 16.07%
     - 1.43
     - -11.35%
     - 51.81%
   * - Deflation
     - HYG
     - 554
     - +10.00%
     - 8.29%
     - 1.21
     - -6.46%
     - 53.07%

**Takeaway:** Stagflation was the harshest regime across 2021–2026—driving simultaneous drawdowns in Treasuries (``TLT`` ``-25.52%`` annualized, ``-31.55%`` max drawdown), equities (``SPY`` ``-4.48%``), and high-yield credit (``HYG`` ``-6.03%``) while gold held near flat—whereas Goldilocks and disinflationary Deflation delivered strong risk-adjusted returns for equities, gold, and credit.
