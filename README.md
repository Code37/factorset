# factorset

[![PyPI Version](https://img.shields.io/pypi/v/factorset)](https://pypi.org/project/factorset)
[![Supported Python Versions](https://img.shields.io/pypi/pyversions/factorset)](https://pypi.org/project/factorset)
[![Documentation Status](https://readthedocs.org/projects/factorset/badge/?version=latest)](https://factorset.readthedocs.io/en/latest/?badge=latest)
[![CI Status](https://github.com/Code37/factorset/actions/workflows/ci.yml/badge.svg)](https://github.com/Code37/factorset/actions/workflows/ci.yml)

**factorset** is a lightweight, extensible Python framework for **macroeconomic factors**, **U.S. equity style factors**, and **portfolio analytics** built on **Yahoo Finance**, **Federal Reserve (FRED)**, and **U.S. Bureau of Labor Statistics (BLS)** data—with zero API keys required out of the box and strict point-in-time alignment.

- **Repository:** <https://github.com/Code37/factorset>
- **Documentation:** <https://factorset.readthedocs.io>
- **PyPI:** <https://pypi.org/project/factorset>

![factorset in one picture: free public data in, macro and style factors out, portfolio analytics at the end](https://raw.githubusercontent.com/Code37/factorset/master/docs/source/_static/overview.png)

## At a Glance

Three questions factorset answers, each drawn from real U.S. data. The code and full tables behind every figure are on the [Examples page](https://factorset.readthedocs.io/en/latest/examples.html); `python docs/make_figures.py` redraws them.

**1. Why did my portfolio lose money?** A 60/40 stock-bond portfolio lost `22.83%` in 2022; `14.79` points of that trace to one macro factor, the 2.62-point jump in 10-year real yields.

![10-year real yield in 2022 and a waterfall attributing a 60/40 portfolio's 2022 loss to macro factors](https://raw.githubusercontent.com/Code37/factorset/master/docs/source/_static/drawdown_attribution.png)

**2. Are two different-looking portfolios really the same bet?** An all-Treasury portfolio and one holding no Treasuries share `0%` of their holdings, yet their macro exposures point the same way (cosine `0.98`), with the second about half the size.

![Two portfolios with zero holdings in common and nearly identical macro exposure direction](https://raw.githubusercontent.com/Code37/factorset/master/docs/source/_static/hidden_concentration.png)

**3. What is my portfolio tilted toward, and what drove its return?** Four mega-cap stocks returned `+28.39%`: `+38.19%` from the market and stock-specific moves, `-9.80%` net from style tilts, and the pieces add up exactly.

![Style tilt of an equal-weight AAPL, MSFT, NVDA, AMZN portfolio and a waterfall of its return attribution](https://raw.githubusercontent.com/Code37/factorset/master/docs/source/_static/style_attribution.png)

## Project Timeline

- **0.0.x (2018) — Equity Factors (Chinese A-Share):** Initial release featuring 19 Chinese A-share equity factors (archived under `factorset/legacy/` and Git tag `v0.0.2`).
- **0.1.0 – 0.2.0 — Macroeconomic Factors:** Modernized for Python 3.11–3.14 and expanded globally with 25 built-in macroeconomic factors from Yahoo Finance, FRED, and BLS, plus point-in-time release-lag alignment and 4-quadrant regime classification.
- **0.2.1 — U.S. Style Factors & Portfolio Analytics:** Added `factorset/portfolio/` with 6 U.S. equity style factors rewritten from the legacy library, portfolio exposure, exact additive return attribution, strictly point-in-time factor/regime backtesting, and portfolio diagnostics.

## Highlights

- **Zero API Key Required Out of the Box:** Yahoo Finance (`yfinance`), FRED public CSV endpoints, and BLS Public Data API v1 all work immediately without registration. Optionally set `FRED_API_KEY` or `BLS_API_KEY` for higher rate limits.
- **25 Built-in Macroeconomic Factors Across 4 Pillars:**
  - **Growth (8):** Nonfarm Payrolls Momentum (BLS), Sahm Rule Recession Indicator (BLS), Industrial Production (FRED), Initial Jobless Claims Momentum (FRED), Treasury Yield Curve Slope 10Y-2Y (FRED), Cyclical/Defensive Equity Ratio `XLY/XLP` (Yahoo), Copper/Gold Ratio `HG=F/GC=F` (Yahoo), Small/Large-Cap Breadth `IWM/SPY` (Yahoo).
  - **Inflation (7):** Headline CPI (BLS), Core CPI (BLS), Core PCE (FRED), PPI Final Demand (BLS), Wage Inflation / Average Hourly Earnings (BLS), 10Y Breakeven Inflation (FRED), WTI Crude Oil Momentum `CL=F` (Yahoo).
  - **Liquidity & Monetary Policy (7):** Fed Net Liquidity `WALCL - TGA - ON RRP` with automatic unit normalization (FRED), 10Y TIPS Real Rate (FRED), High Yield Credit Spread OAS (FRED), Chicago Fed Financial Conditions `NFCI` (FRED), Fed Policy Rate Stance `DGS2 - EFFR` (FRED), M2 Money Supply Growth (FRED), US Dollar Index Momentum (Yahoo).
  - **Risk & Cross-Asset (3):** VIX Term Structure `^VIX / ^VIX3M` (Yahoo), Rolling Stock-Bond Correlation `SPY` vs. `TLT` (Yahoo), High-Yield vs. Investment-Grade Credit Ratio `HYG/LQD` (Yahoo).
- **6 Registered U.S. Equity Style Factors (`factorset.portfolio`):** `size`, `momentum`, `volatility`, `beta`, `value`, and `quality` computed from Yahoo Finance market prices and SEC-lagged financial statements.
- **Portfolio Analytics:** Style and macro exposure, exact additive return attribution (`sum(factor_contributions) + residual == portfolio_return` with arithmetic or Carino multi-period linking), strictly point-in-time single-factor IC / quantile / long-short and 4-regime backtesting, hidden factor concentration detection, Euler factor risk decomposition, neutralization, and orthogonalization.

## Installation

Requires **Python 3.11 – 3.14**:

```bash
pip install factorset
```

Optional API keys (recommended for heavy usage):

```bash
export FRED_API_KEY="your_fred_api_key"
export BLS_API_KEY="your_bls_v2_api_key"
```

## Quickstart

Build macro panels, estimate raw macro betas (using unstandardized factor changes so beta units are directly interpretable per percentage-point move), and attribute portfolio returns:

```python
from factorset import (
    MacroFactorEngine,
    YahooProvider,
    attribute_macro_returns,
    compute_macro_betas,
)

engine = MacroFactorEngine(cache_dir=".factorset_cache")
yahoo = YahooProvider(cache_dir=".factorset_cache")

# 1. Estimate rolling macro betas on raw (unstandardized) factor changes
raw_macro = engine.build_panel(
    start="2021-01-01",
    end="2026-12-24",
    factors=["real_rate_10y", "breakeven_inflation", "hy_credit_spread"],
    standardize=False,
)
returns = yahoo.get_returns(["SPY", "TLT", "GLD"], start="2021-01-01", end="2026-12-24")
betas = compute_macro_betas(returns, raw_macro, window=63, use_factor_changes=True)
print(betas.tail())

# 2. Attribute a 60/40 portfolio's 2022 return to macro factors (exact additivity)
rets_60_40 = yahoo.get_returns(["SPY", "TLT"], start="2021-10-01", end="2022-12-31")
attr = attribute_macro_returns(
    {"SPY": 0.60, "TLT": 0.40},
    rets_60_40,
    raw_macro[["real_rate_10y", "breakeven_inflation"]],
    window=63,
    link_method="carino",
)
print(attr.summary)
```

## Command-Line Interface

```bash
# List all 25 built-in macro factors
factorset list

# Build a factor panel and save to CSV
factorset build --start 2022-01-01 --factors yield_curve_slope,fed_net_liquidity,vix_term_structure -o macro.csv

# Compute macro pillar scores and regimes
factorset regime --start 2022-01-01
```

## License

MIT License. Copyright (c) 2018-2026, Wenchao Zhang.
