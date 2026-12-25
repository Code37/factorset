"""factorset: Global & US macroeconomic factor construction toolkit.

Built on Yahoo Finance, Federal Reserve (FRED), and U.S. Bureau of Labor
Statistics (BLS) data with point-in-time release-lag alignment.
"""

__version__ = "0.2.0"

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
from factorset.providers import BLSProvider, FREDProvider, ProviderError, YahooProvider

__all__ = [
    "BLSProvider",
    "BaseMacroFactor",
    "FREDProvider",
    "FactorMetadata",
    "MacroFactorEngine",
    "ProviderError",
    "YahooProvider",
    "__version__",
    "build_macro_panel",
    "classify_macro_regime",
    "compute_macro_betas",
    "compute_pillar_scores",
    "get_factor",
    "list_factors",
]
