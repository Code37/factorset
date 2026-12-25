=====
Usage
=====

Building a Point-in-Time Macro Panel
------------------------------------

``MacroFactorEngine`` automatically fetches required lookback warmup windows, shifts monthly/weekly economic releases forward by their typical publication lag (``release_lag_days``), aligns mixed frequencies to business days, and optionally applies rolling z-score standardization.

.. code-block:: python

    from factorset import MacroFactorEngine, list_factors

    for meta in list_factors():
        print(f"{meta.name:26s} [{meta.category:9s}] lag={meta.release_lag_days}d -> {meta.sources}")

    engine = MacroFactorEngine(cache_dir=".cache")
    panel = engine.build_panel(
        start="2020-01-01",
        end="2025-12-31",
        standardize=True,
        zscore_window=252,
    )

Macro Pillars & 4-Quadrant Regimes
----------------------------------

.. code-block:: python

    regimes = engine.build_regime_report(start="2020-01-01", end="2025-12-31")
    print(regimes[["growth", "inflation", "liquidity", "macro_regime"]].tail(10))

Asset Macro Betas
-----------------

Estimate rolling sensitivities of any ETF or stock to macroeconomic factor changes:

.. code-block:: python

    from factorset import YahooProvider, compute_macro_betas

    yahoo = YahooProvider(cache_dir=".cache")
    rets = yahoo.get_returns(["SPY", "TLT", "GLD"], start="2020-01-01", end="2025-12-31")
    raw_macro = engine.build_panel(
        start="2020-01-01",
        end="2025-12-31",
        factors=["real_rate_10y", "breakeven_inflation", "hy_credit_spread"],
        standardize=False,
    )
    betas = compute_macro_betas(rets, raw_macro, window=63)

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
