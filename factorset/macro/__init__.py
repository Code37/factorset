"""Macroeconomic factors, pillar scoring, regime classification, and panel builder."""

from factorset.macro.analytics import (
    DEFAULT_PILLAR_WEIGHTS,
    classify_macro_regime,
    compute_macro_betas,
    compute_pillar_scores,
)
from factorset.macro.growth import (
    CopperGoldRatioFactor,
    CyclicalDefensiveRatioFactor,
    PayrollsMomentumFactor,
    SahmRuleFactor,
    YieldCurveSlopeFactor,
)
from factorset.macro.inflation import (
    BreakevenInflationFactor,
    CoreCPIFactor,
    HeadlineCPIFactor,
    WageInflationFactor,
)
from factorset.macro.liquidity import (
    CreditSpreadFactor,
    DollarMomentumFactor,
    FedNetLiquidityFactor,
    RealRateFactor,
)
from factorset.macro.registry import (
    FACTOR_CLASSES,
    MacroFactorEngine,
    build_macro_panel,
    get_factor,
    list_factors,
)
from factorset.macro.risk import StockBondCorrelationFactor, VIXTermStructureFactor

__all__ = [
    "DEFAULT_PILLAR_WEIGHTS",
    "FACTOR_CLASSES",
    "BreakevenInflationFactor",
    "CopperGoldRatioFactor",
    "CoreCPIFactor",
    "CreditSpreadFactor",
    "CyclicalDefensiveRatioFactor",
    "DollarMomentumFactor",
    "FedNetLiquidityFactor",
    "HeadlineCPIFactor",
    "MacroFactorEngine",
    "PayrollsMomentumFactor",
    "RealRateFactor",
    "SahmRuleFactor",
    "StockBondCorrelationFactor",
    "VIXTermStructureFactor",
    "WageInflationFactor",
    "YieldCurveSlopeFactor",
    "build_macro_panel",
    "classify_macro_regime",
    "compute_macro_betas",
    "compute_pillar_scores",
    "get_factor",
    "list_factors",
]
