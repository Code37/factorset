============
Installation
============

Requirements
------------

- Python ``3.11`` through ``3.14`` (tested up to latest Python 3.14).
- Core dependencies (installed automatically): ``pandas``, ``numpy``, ``requests``, ``yfinance``, ``click``.

Install from PyPI
-----------------

.. code-block:: bash

    pip install factorset

Install from Source
-------------------

.. code-block:: bash

    git clone https://github.com/Code37/factorset.git
    cd factorset
    pip install -e ".[dev,docs]"

Optional API Keys
-----------------

``factorset`` works out of the box with **zero API keys**:

- **Yahoo Finance** uses ``yfinance`` directly.
- **FRED (Federal Reserve)** defaults to FRED's public CSV endpoint. Setting ``FRED_API_KEY`` automatically switches to the official FRED JSON API.
- **BLS (Bureau of Labor Statistics)** defaults to Public Data API v1 (10-year window, 25 requests/day). Setting ``BLS_API_KEY`` automatically upgrades to Public Data API v2 (20-year window, 500 requests/day).

.. code-block:: bash

    export FRED_API_KEY="your_fred_key"
    export BLS_API_KEY="your_bls_key"
