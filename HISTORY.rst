=======
History
=======

0.1.0 (2026-12-25)
------------------

* Independent continuation and complete modernization under ``Code37/factorset`` (Python 3.10+, ``pyproject.toml``).
* Expanded scope beyond Chinese A-shares to global and U.S. macroeconomic factors.
* Added unified data providers: ``YahooProvider`` (Yahoo Finance via ``yfinance``), ``FREDProvider`` (Federal Reserve Economic Data, zero-API-key CSV default + optional FRED API), and ``BLSProvider`` (U.S. Bureau of Labor Statistics Public Data API v1/v2 with automatic date-range chunking).
* Added 15 built-in macroeconomic factors across Growth, Inflation, Liquidity & Policy, and Risk pillars with point-in-time release-lag alignment.
* Added ``MacroFactorEngine``, composite pillar scoring, 4-quadrant macro regime classifier (``Goldilocks``, ``Reflation``, ``Stagflation``, ``Deflation``), and rolling asset macro-beta estimation.
* Added modern Click CLI (``factorset list``, ``factorset build``, ``factorset regime``).
* Archived original 2018 Chinese A-share modules under ``factorset/legacy/`` and Git tag ``v0.0.2``.

0.0.2 (2018-05-04)
------------------

* Add Factors module with 20 sample Chinese A-share factors.
* Improved data collection module.

0.0.1 (2018-04-19)
------------------

* First release on PyPI.
