=========
factorset
=========

|pypi|
|pyversions|
|docs|
|ci|

**factorset** is a lightweight, extensible Python framework for building **global and U.S. macroeconomic factors** from **Yahoo Finance**, **Federal Reserve (FRED)**, and **U.S. Bureau of Labor Statistics (BLS)** data—with built-in point-in-time release-lag alignment, rolling standardization, macro pillar scoring, regime classification, and asset macro-beta estimation.

``factorset`` 是一个轻量、可扩展的宏观因子构建框架。从 ``0.1.0`` 版本开始，项目由作者以个人名义独立持续维护，全面扩展至全球与美国市场，整合 **Yahoo Finance**、**美联储 FRED** 与 **美国劳工统计局 BLS** 数据，提供开箱即用的宏观因子计算、防未来函数（Release Lag）对齐、宏观四象限划分与资产宏观 Beta 分析。

- **Repository:** `https://github.com/Code37/factorset <https://github.com/Code37/factorset>`_
- **Documentation:** `https://factorset.readthedocs.io <https://factorset.readthedocs.io>`_
- **PyPI:** `https://pypi.org/project/factorset <https://pypi.org/project/factorset>`_

Highlights
~~~~~~~~~~

- **Zero API Key Required Out of the Box:** Yahoo Finance (``yfinance``), FRED public CSV endpoint, and BLS Public Data API v1 all work immediately without registration. Optionally set ``FRED_API_KEY`` or ``BLS_API_KEY`` for higher quotas and API v2 access.
- **Point-in-Time Release Lag Alignment:** Monthly and weekly macro prints (CPI, Nonfarm Payrolls, Unemployment, Fed Balance Sheet) are shifted forward by realistic publication lags before aligning to business days to avoid look-ahead bias.
- **25 Built-in Macro Factors Across 4 Pillars:**

  - **Growth (8):** Nonfarm Payrolls Momentum (BLS), Sahm Rule Recession Indicator (BLS), Industrial Production (FRED), Initial Jobless Claims Momentum (FRED), Treasury Yield Curve Slope 10Y-2Y (FRED), Cyclical/Defensive Equity Ratio ``XLY/XLP`` (Yahoo), Copper/Gold Ratio ``HG=F/GC=F`` (Yahoo), Small/Large-Cap Breadth ``IWM/SPY`` (Yahoo)
  - **Inflation (7):** Headline CPI (BLS), Core CPI (BLS), Core PCE (FRED), PPI Final Demand (BLS), Wage Inflation / Average Hourly Earnings (BLS), 10Y Breakeven Inflation (FRED), WTI Crude Oil Momentum ``CL=F`` (Yahoo)
  - **Liquidity & Monetary Policy (7):** Fed Net Liquidity ``WALCL - TGA - ON RRP`` with automatic unit normalization (FRED), 10Y TIPS Real Rate (FRED), High Yield Credit Spread OAS (FRED), Chicago Fed Financial Conditions ``NFCI`` (FRED), Fed Policy Rate Stance ``DGS2 - EFFR`` (FRED), M2 Money Supply Growth (FRED), US Dollar Index Momentum (Yahoo)
  - **Risk & Cross-Asset (3):** VIX Term Structure ``^VIX / ^VIX3M`` (Yahoo), Rolling Stock-Bond Correlation ``SPY`` vs. ``TLT`` (Yahoo), High-Yield vs. Investment-Grade Credit Ratio ``HYG/LQD`` (Yahoo)

- **Regime & Macro Beta Analytics:** Aggregate standardized factors into composite ``growth``, ``inflation``, ``liquidity``, and ``risk_appetite`` pillars, classify 4-quadrant regimes (``Goldilocks``, ``Reflation``, ``Stagflation``, ``Deflation``), and compute rolling macro betas for any Yahoo Finance ticker.

Installation
~~~~~~~~~~~~

.. code-block:: bash

    pip install factorset

Optional API keys (recommended for heavy usage):

.. code-block:: bash

    export FRED_API_KEY="your_fred_api_key"
    export BLS_API_KEY="your_bls_v2_api_key"

Quickstart
~~~~~~~~~~

Build a point-in-time macroeconomic factor panel and classify macro regimes:

.. code-block:: python

    from factorset import (
        MacroFactorEngine,
        YahooProvider,
        compute_macro_betas,
    )

    engine = MacroFactorEngine(cache_dir=".factorset_cache")

    # 1. Build a standardized, point-in-time daily macro panel
    panel = engine.build_panel(
        start="2020-01-01",
        end="2025-12-31",
        factors=[
            "yield_curve_slope",
            "cyclical_defensive_ratio",
            "headline_cpi",
            "core_cpi",
            "breakeven_inflation",
            "fed_net_liquidity",
            "real_rate_10y",
            "hy_credit_spread",
            "vix_term_structure",
        ],
        standardize=True,
    )
    print(panel.tail())

    # 2. Compute composite pillar scores and 4-quadrant macro regime
    regimes = engine.build_regime_report(start="2020-01-01", end="2025-12-31")
    print(regimes[["growth", "inflation", "liquidity", "macro_regime"]].tail())

    # 3. Estimate rolling macro betas for SPY, QQQ, TLT, GLD
    yahoo = YahooProvider(cache_dir=".factorset_cache")
    returns = yahoo.get_returns(["SPY", "QQQ", "TLT", "GLD"], start="2020-01-01", end="2025-12-31")
    betas = compute_macro_betas(returns, panel[["real_rate_10y", "breakeven_inflation"]], window=63)
    print(betas.tail())

Command-Line Interface
~~~~~~~~~~~~~~~~~~~~~~

.. code-block:: bash

    # List all built-in macro factors
    factorset list

    # Build a factor panel and save to CSV
    factorset build --start 2022-01-01 --factors yield_curve_slope,fed_net_liquidity,vix_term_structure -o macro.csv

    # Compute macro pillar scores and regimes
    factorset regime --start 2022-01-01

Legacy Chinese A-Share Release
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The original 2018 Chinese A-share factor library (``0.0.2``) is preserved in the repository under Git tag ``v0.0.2`` and archived under ``factorset/legacy/`` for historical reference.

License
~~~~~~~

MIT License. Copyright (c) 2018-2026, Wenchao Zhang.

.. |pypi| image:: https://img.shields.io/pypi/v/factorset.svg
   :target: https://pypi.org/project/factorset
   :alt: PyPI Version
.. |pyversions| image:: https://img.shields.io/pypi/pyversions/factorset.svg
   :target: https://pypi.org/project/factorset
   :alt: Supported Python Versions
.. |docs| image:: https://readthedocs.org/projects/factorset/badge/?version=latest
   :target: https://factorset.readthedocs.io/en/latest/?badge=latest
   :alt: Documentation Status
.. |ci| image:: https://github.com/Code37/factorset/actions/workflows/ci.yml/badge.svg
   :target: https://github.com/Code37/factorset/actions/workflows/ci.yml
   :alt: CI Status
