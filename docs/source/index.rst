=========
factorset
=========

.. only:: html

   |pypi| |pyversions| |docs| |ci|

**factorset** is a lightweight, extensible Python framework for **macroeconomic factors**, **U.S. equity style factors**, and **portfolio analytics** built on **Yahoo Finance**, **Federal Reserve (FRED)**, and **U.S. Bureau of Labor Statistics (BLS)** data—with zero API keys required out of the box and strict point-in-time alignment.

- **Repository:** `https://github.com/Code37/factorset <https://github.com/Code37/factorset>`_
- **Documentation:** `https://factorset.readthedocs.io <https://factorset.readthedocs.io>`_
- **PyPI:** `https://pypi.org/project/factorset <https://pypi.org/project/factorset>`_

.. image:: _static/overview.png
   :alt: factorset in one picture: free public data in, macro and style factors out, portfolio analytics at the end
   :width: 100%

At a Glance
-----------

Three questions factorset answers, each drawn from real U.S. data. See :doc:`examples` for the runnable code and full tables behind every figure (``python docs/make_figures.py`` redraws them from ``tests/fixtures/``).

**1. Why did my portfolio lose money?** A 60/40 stock-bond portfolio lost ``22.83%`` in 2022; ``14.79`` points of that trace to one macro factor, the 2.62-point jump in 10-year real yields.

.. image:: _static/drawdown_attribution.png
   :alt: 10-year real yield in 2022 and a waterfall attributing a 60/40 portfolio's 2022 loss to macro factors
   :width: 100%

**2. Are two different-looking portfolios really the same bet?** An all-Treasury portfolio and one holding no Treasuries share ``0%`` of their holdings, yet their macro exposures point the same way (cosine ``0.98``), with the second about half the size.

.. image:: _static/hidden_concentration.png
   :alt: Two portfolios with zero holdings in common and nearly identical macro exposure direction
   :width: 100%

**3. What is my portfolio tilted toward, and what drove its return?** Four mega-cap stocks returned ``+28.39%``: ``+38.19%`` from the market and stock-specific moves, ``-9.80%`` net from style tilts, and the pieces add up exactly.

.. image:: _static/style_attribution.png
   :alt: Style tilt of an equal-weight AAPL, MSFT, NVDA, AMZN portfolio and a waterfall of its return attribution
   :width: 100%

Project Timeline
----------------

- **0.0.x (2018) — Equity Factors (Chinese A-Share):** Initial release featuring 19 Chinese A-share equity factors (archived under ``factorset/legacy/`` and Git tag ``v0.0.2``).
- **0.1.0 – 0.2.0 — Macroeconomic Factors:** Modernized for Python 3.11–3.14 and expanded globally with 25 built-in macroeconomic factors from Yahoo Finance, FRED, and BLS, plus point-in-time release-lag alignment and 4-quadrant regime classification.
- **0.2.1 — U.S. Style Factors & Portfolio Analytics:** Added ``factorset/portfolio/`` with 6 U.S. equity style factors rewritten from the legacy library, portfolio exposure, exact additive return attribution, strictly point-in-time factor/regime backtesting, and portfolio diagnostics.

.. toctree::
   :maxdepth: 2
   :caption: Documentation

   installation
   data
   usage
   examples
   appendix
   contributing
   authors
   history

Indices and tables
==================

* :ref:`genindex`
* :ref:`modindex`
* :ref:`search`

.. |pypi| image:: https://img.shields.io/pypi/v/factorset
   :target: https://pypi.org/project/factorset
   :alt: PyPI Version
.. |pyversions| image:: https://img.shields.io/pypi/pyversions/factorset
   :target: https://pypi.org/project/factorset
   :alt: Supported Python Versions
.. |docs| image:: https://readthedocs.org/projects/factorset/badge/?version=latest
   :target: https://factorset.readthedocs.io/en/latest/?badge=latest
   :alt: Documentation Status
.. |ci| image:: https://github.com/Code37/factorset/actions/workflows/ci.yml/badge.svg
   :target: https://github.com/Code37/factorset/actions/workflows/ci.yml
   :alt: CI Status
