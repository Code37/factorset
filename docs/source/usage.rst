=====
Usage
=====

Building a Point-in-Time Macro Panel
------------------------------------

``MacroFactorEngine`` automatically fetches required lookback warmup windows, shifts monthly and weekly economic releases forward by their typical publication lag (``release_lag_days``), aligns mixed frequencies to business days, and optionally applies rolling z-score standardization.

.. code-block:: python

    from factorset import MacroFactorEngine, list_factors

    for meta in list_factors():
        print(f"{meta.name:26s} [{meta.category:9s}] lag={meta.release_lag_days}d -> {meta.sources}")

    engine = MacroFactorEngine(cache_dir=".factorset_cache")
    panel = engine.build_panel(
        start="2021-01-01",
        end="2026-12-25",
        standardize=True,
        zscore_window=252,
    )

Macro Pillars & 4-Quadrant Regimes
----------------------------------

.. code-block:: python

    regimes = engine.build_regime_report(start="2021-01-01", end="2026-12-25")
    print(regimes[["growth", "inflation", "liquidity", "macro_regime"]].tail(10))

Asset Macro Betas (Raw Factor Changes)
--------------------------------------

Always pass **unstandardized** macro factors (``standardize=False``) when estimating macro betas so that each slope measures daily asset return per 1-unit (e.g. 1 percentage point) change in the underlying macro series:

.. code-block:: python

    from factorset import YahooProvider, compute_macro_betas

    yahoo = YahooProvider(cache_dir=".factorset_cache")
    rets = yahoo.get_returns(["SPY", "TLT", "GLD"], start="2021-01-01", end="2026-12-24")
    raw_macro = engine.build_panel(
        start="2021-01-01",
        end="2026-12-24",
        factors=["real_rate_10y", "breakeven_inflation", "hy_credit_spread"],
        standardize=False,
    )
    betas = compute_macro_betas(rets, raw_macro, window=63, use_factor_changes=True)

U.S. Equity Style Factors, Exposure & Attribution
-------------------------------------------------

.. code-block:: python

    from factorset import (
        StyleFactorEngine,
        attribute_style_returns,
        backtest_single_factor,
        compute_factor_risk_contribution,
        compute_style_exposure,
        neutralize_factor,
        orthogonalize_factors,
    )

    universe = [
        "AAPL", "MSFT", "NVDA", "AMZN", "META", "GOOGL",
        "JPM", "BAC", "XOM", "CVX", "JNJ", "UNH", "PG", "KO", "CAT", "HD",
    ]
    style_engine = StyleFactorEngine(cache_dir=".factorset_cache")
    styles = style_engine.build_style_panels(universe, start="2025-01-01", end="2026-12-24")

    weights = {"AAPL": 0.25, "MSFT": 0.25, "NVDA": 0.25, "AMZN": 0.25}
    exposure = compute_style_exposure(weights, styles, as_of="2026-12-24")

    stock_rets = yahoo.get_returns(universe, start="2025-01-01", end="2026-12-24")
    attr = attribute_style_returns(weights, stock_rets, styles, link_method="carino")

    # Single-factor point-in-time backtest
    stock_prices = yahoo.get_prices(universe, start="2025-01-01", end="2026-12-24")
    bt = backtest_single_factor(styles["momentum"], stock_prices, quantiles=4, holding_days=21)

    # Neutralize momentum against size and beta, or symmetrically orthogonalize all 6 styles
    import pandas as pd

    mom_neutral = neutralize_factor(styles["momentum"], {"size": styles["size"], "beta": styles["beta"]})
    latest_cs = pd.DataFrame({name: df.iloc[-1] for name, df in styles.items()})
    orth = orthogonalize_factors(latest_cs, method="symmetric")

Writing a Custom Macro Factor
-----------------------------

Subclass ``BaseMacroFactor`` and implement ``compute(start, end)``:

.. code-block:: python

    import pandas as pd
    from factorset import BaseMacroFactor, FactorMetadata, FREDProvider

    class FedFundsSpreadFactor(BaseMacroFactor):
        metadata = FactorMetadata(
            name="ten_year_minus_fedfunds",
            category="liquidity",
            frequency="daily",
            description="10Y Treasury Yield minus Effective Federal Funds Rate.",
            sources=("FRED:DGS10", "FRED:EFFR"),
            release_lag_days=0,
            warmup_days=30,
            unit="%",
        )

        def __init__(self, fred: FREDProvider | None = None):
            self.fred = fred or FREDProvider()

        def compute(self, start, end=None) -> pd.Series:
            df = self.fred.get_many(["DGS10", "EFFR"], start=start, end=end, ffill=True).dropna()
            return (df["DGS10"] - df["EFFR"]).rename(self.name)
