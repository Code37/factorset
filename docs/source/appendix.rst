========================
Factor Catalog & API Ref
========================

Built-in Macro Factors
----------------------

.. list-table::
   :header-rows: 1
   :widths: 22 12 10 8 48

   * - Factor Name
     - Pillar
     - Freq
     - Lag
     - Source & Definition
   * - ``payrolls_momentum``
     - growth
     - monthly
     - 7d
     - BLS ``CES0000000001`` Nonfarm Payrolls YoY / 3M annualized
   * - ``sahm_rule``
     - growth
     - monthly
     - 7d
     - BLS ``LNS14000000`` 3M avg unemployment minus 12M min
   * - ``yield_curve_slope``
     - growth
     - daily
     - 0d
     - FRED ``T10Y2Y`` (10Y minus 2Y Treasury yield spread)
   * - ``cyclical_defensive_ratio``
     - growth
     - daily
     - 0d
     - Yahoo ``XLY / XLP`` 63-day return momentum
   * - ``copper_gold_ratio``
     - growth
     - daily
     - 0d
     - Yahoo ``HG=F / GC=F`` 63-day return momentum
   * - ``industrial_production``
     - growth
     - monthly
     - 16d
     - FRED ``INDPRO`` Industrial Production YoY / 3M annualized
   * - ``initial_claims_momentum``
     - growth
     - weekly
     - 5d
     - FRED ``ICSA`` 4-week avg Initial Jobless Claims YoY %
   * - ``small_large_cap_ratio``
     - growth
     - daily
     - 0d
     - Yahoo ``IWM / SPY`` 63-day return momentum
   * - ``headline_cpi``
     - inflation
     - monthly
     - 14d
     - BLS ``CUSR0000SA0`` Headline CPI-U YoY / 3M annualized
   * - ``core_cpi``
     - inflation
     - monthly
     - 14d
     - BLS ``CUSR0000SA0L1E`` Core CPI-U YoY / 3M annualized
   * - ``core_pce``
     - inflation
     - monthly
     - 28d
     - FRED ``PCEPILFE`` Core PCE (Fed preferred inflation) YoY / 3M annualized
   * - ``ppi_final_demand``
     - inflation
     - monthly
     - 14d
     - BLS ``WPSFD4`` Producer Price Index Final Demand YoY / 3M annualized
   * - ``wage_inflation``
     - inflation
     - monthly
     - 7d
     - BLS ``CES0500000003`` Average Hourly Earnings YoY
   * - ``breakeven_inflation``
     - inflation
     - daily
     - 0d
     - FRED ``T10YIE`` 10-Year Breakeven Inflation Rate
   * - ``oil_momentum``
     - inflation
     - daily
     - 0d
     - Yahoo ``CL=F`` WTI Crude Oil 63-day return momentum
   * - ``fed_net_liquidity``
     - liquidity
     - daily
     - 2d
     - FRED ``WALCL - WTREGEN - RRPONTSYD`` (Billions USD, YoY %)
   * - ``real_rate_10y``
     - liquidity
     - daily
     - 0d
     - FRED ``DFII10`` 10-Year TIPS Real Yield
   * - ``hy_credit_spread``
     - liquidity
     - daily
     - 1d
     - FRED ``BAMLH0A0HYM2`` High Yield OAS
   * - ``dollar_momentum``
     - liquidity
     - daily
     - 0d
     - Yahoo ``DX-Y.NYB`` 63-day return momentum
   * - ``financial_conditions``
     - liquidity
     - weekly
     - 3d
     - FRED ``NFCI`` Chicago Fed National Financial Conditions Index
   * - ``policy_rate_stance``
     - liquidity
     - daily
     - 0d
     - FRED ``DGS2 - EFFR`` 2Y Treasury minus Effective Fed Funds Rate
   * - ``m2_growth``
     - liquidity
     - monthly
     - 25d
     - FRED ``M2SL`` M2 Money Stock YoY % growth
   * - ``vix_term_structure``
     - risk
     - daily
     - 0d
     - Yahoo ``^VIX / ^VIX3M`` volatility term structure ratio
   * - ``stock_bond_correlation``
     - risk
     - daily
     - 0d
     - Yahoo ``SPY`` vs. ``TLT`` 63-day rolling return correlation
   * - ``hy_ig_credit_ratio``
     - risk
     - daily
     - 0d
     - Yahoo ``HYG / LQD`` 63-day return momentum

API Reference
-------------

Core
^^^^

.. automodule:: factorset.core.base
   :members:

.. automodule:: factorset.core.transforms
   :members:

Providers
^^^^^^^^^

.. automodule:: factorset.providers.yahoo
   :members:

.. automodule:: factorset.providers.fred
   :members:

.. automodule:: factorset.providers.bls
   :members:

Macro Factors & Analytics
^^^^^^^^^^^^^^^^^^^^^^^^^

.. automodule:: factorset.macro.registry
   :members:

.. automodule:: factorset.macro.analytics
   :members:
