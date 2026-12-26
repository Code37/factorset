==============
Data Providers
==============

``factorset`` unifies three public data sources for global and U.S. macroeconomic and equity research. All providers support optional local disk caching via ``cache_dir``.

Yahoo Finance (``YahooProvider``)
---------------------------------

Fetches daily/weekly/monthly prices, returns, and annual financial statements for U.S. equities, ETFs, futures, FX, and volatility indices via ``yfinance``.

.. code-block:: python

    from factorset import YahooProvider

    yahoo = YahooProvider(cache_dir=".factorset_cache")
    prices = yahoo.get_prices(["SPY", "TLT", "GLD", "^VIX"], start="2021-01-01")
    returns = yahoo.get_returns(["SPY", "TLT"], start="2021-01-01")
    fundamentals = yahoo.get_fundamentals(["AAPL", "MSFT", "JPM"])

Federal Reserve / FRED (``FREDProvider``)
-----------------------------------------

Fetches Federal Reserve rates, Treasury yields, TIPS real yields, breakeven inflation, Core PCE, credit spreads, Chicago Fed NFCI, initial claims, industrial production, M2, and Fed balance-sheet components.

.. code-block:: python

    from factorset import FREDProvider

    fred = FREDProvider(cache_dir=".factorset_cache")  # uses public CSV; set FRED_API_KEY for JSON API
    spreads = fred.get_many(["T10Y2Y", "DFII10", "BAMLH0A0HYM2"], start="2021-01-01")

U.S. Bureau of Labor Statistics (``BLSProvider``)
-------------------------------------------------

Fetches official U.S. inflation (CPI, Core CPI, PPI Final Demand) and labor market (Nonfarm Payrolls, Unemployment Rate, Average Hourly Earnings) series. Multi-decade date ranges are automatically chunked to respect BLS API window limits.

.. code-block:: python

    from factorset import BLSProvider

    bls = BLSProvider(cache_dir=".factorset_cache")  # auto-selects API v2 if BLS_API_KEY is set
    cpi = bls.get_series("CUSR0000SA0", start="2015-01-01")
