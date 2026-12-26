"""Portfolio analytics: U.S. equity style factors, exposure, attribution, backtesting, and diagnostics."""

from factorset.portfolio.attribution import (
    AttributionResult,
    attribute_macro_returns,
    attribute_style_returns,
)
from factorset.portfolio.backtest import (
    SingleFactorBacktestResult,
    backtest_regime_performance,
    backtest_single_factor,
)
from factorset.portfolio.diagnostics import (
    FactorRiskResult,
    HiddenConcentrationResult,
    compute_factor_risk_contribution,
    detect_hidden_concentration,
    neutralize_factor,
    orthogonalize_factors,
)
from factorset.portfolio.exposure import (
    MacroExposureResult,
    compute_macro_exposure,
    compute_style_exposure,
    normalize_weights,
)
from factorset.portfolio.styles import (
    STYLE_FACTOR_CLASSES,
    BaseStyleFactor,
    BetaFactor,
    MomentumFactor,
    QualityFactor,
    SizeFactor,
    StyleFactorEngine,
    StyleFactorMetadata,
    ValueFactor,
    VolatilityFactor,
    get_style_factor,
    list_style_factors,
    standardize_cross_section,
)

__all__ = [
    "STYLE_FACTOR_CLASSES",
    "AttributionResult",
    "BaseStyleFactor",
    "BetaFactor",
    "FactorRiskResult",
    "HiddenConcentrationResult",
    "MacroExposureResult",
    "MomentumFactor",
    "QualityFactor",
    "SingleFactorBacktestResult",
    "SizeFactor",
    "StyleFactorEngine",
    "StyleFactorMetadata",
    "ValueFactor",
    "VolatilityFactor",
    "attribute_macro_returns",
    "attribute_style_returns",
    "backtest_regime_performance",
    "backtest_single_factor",
    "compute_factor_risk_contribution",
    "compute_macro_exposure",
    "compute_style_exposure",
    "detect_hidden_concentration",
    "get_style_factor",
    "list_style_factors",
    "neutralize_factor",
    "normalize_weights",
    "orthogonalize_factors",
    "standardize_cross_section",
]
