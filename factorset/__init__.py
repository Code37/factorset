"""factorset: Global & U.S. macroeconomic factors and portfolio analytics toolkit.

Built on Yahoo Finance, Federal Reserve (FRED), and U.S. Bureau of Labor
Statistics (BLS) data with point-in-time release-lag alignment.
"""

__version__ = "0.2.1"

from factorset.core import BaseMacroFactor, FactorMetadata
from factorset.macro import (
    MacroFactorEngine,
    build_macro_panel,
    classify_macro_regime,
    compute_macro_betas,
    compute_pillar_scores,
    get_factor,
    list_factors,
)
from factorset.portfolio import (
    StyleFactorEngine,
    attribute_macro_returns,
    attribute_style_returns,
    backtest_regime_performance,
    backtest_single_factor,
    compute_factor_risk_contribution,
    compute_macro_exposure,
    compute_style_exposure,
    detect_hidden_concentration,
    get_style_factor,
    list_style_factors,
    neutralize_factor,
    orthogonalize_factors,
)
from factorset.providers import BLSProvider, FREDProvider, ProviderError, YahooProvider

__all__ = [
    "BLSProvider",
    "BaseMacroFactor",
    "FREDProvider",
    "FactorMetadata",
    "MacroFactorEngine",
    "ProviderError",
    "StyleFactorEngine",
    "YahooProvider",
    "__version__",
    "attribute_macro_returns",
    "attribute_style_returns",
    "backtest_regime_performance",
    "backtest_single_factor",
    "build_macro_panel",
    "classify_macro_regime",
    "compute_factor_risk_contribution",
    "compute_macro_betas",
    "compute_macro_exposure",
    "compute_pillar_scores",
    "compute_style_exposure",
    "detect_hidden_concentration",
    "get_factor",
    "get_style_factor",
    "list_factors",
    "list_style_factors",
    "neutralize_factor",
    "orthogonalize_factors",
]
