"""Factor registry and unified MacroFactorEngine for building point-in-time panels."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import pandas as pd

from factorset.core.base import BaseMacroFactor, FactorMetadata
from factorset.macro.analytics import classify_macro_regime, compute_pillar_scores
from factorset.macro.growth import (
    CopperGoldRatioFactor,
    CyclicalDefensiveRatioFactor,
    IndustrialProductionFactor,
    InitialClaimsMomentumFactor,
    PayrollsMomentumFactor,
    SahmRuleFactor,
    SmallLargeCapRatioFactor,
    YieldCurveSlopeFactor,
)
from factorset.macro.inflation import (
    BreakevenInflationFactor,
    CoreCPIFactor,
    CorePCEFactor,
    HeadlineCPIFactor,
    OilMomentumFactor,
    PPIFinalDemandFactor,
    WageInflationFactor,
)
from factorset.macro.liquidity import (
    CreditSpreadFactor,
    DollarMomentumFactor,
    FedNetLiquidityFactor,
    FinancialConditionsFactor,
    M2GrowthFactor,
    PolicyRateStanceFactor,
    RealRateFactor,
)
from factorset.macro.risk import (
    CreditEquityRatioFactor,
    StockBondCorrelationFactor,
    VIXTermStructureFactor,
)
from factorset.providers.bls import BLSProvider
from factorset.providers.fred import FREDProvider
from factorset.providers.yahoo import YahooProvider

FACTOR_CLASSES: dict[str, type[BaseMacroFactor]] = {
    "payrolls_momentum": PayrollsMomentumFactor,
    "sahm_rule": SahmRuleFactor,
    "yield_curve_slope": YieldCurveSlopeFactor,
    "cyclical_defensive_ratio": CyclicalDefensiveRatioFactor,
    "copper_gold_ratio": CopperGoldRatioFactor,
    "industrial_production": IndustrialProductionFactor,
    "initial_claims_momentum": InitialClaimsMomentumFactor,
    "small_large_cap_ratio": SmallLargeCapRatioFactor,
    "headline_cpi": HeadlineCPIFactor,
    "core_cpi": CoreCPIFactor,
    "core_pce": CorePCEFactor,
    "ppi_final_demand": PPIFinalDemandFactor,
    "wage_inflation": WageInflationFactor,
    "breakeven_inflation": BreakevenInflationFactor,
    "oil_momentum": OilMomentumFactor,
    "fed_net_liquidity": FedNetLiquidityFactor,
    "real_rate_10y": RealRateFactor,
    "hy_credit_spread": CreditSpreadFactor,
    "dollar_momentum": DollarMomentumFactor,
    "financial_conditions": FinancialConditionsFactor,
    "policy_rate_stance": PolicyRateStanceFactor,
    "m2_growth": M2GrowthFactor,
    "vix_term_structure": VIXTermStructureFactor,
    "stock_bond_correlation": StockBondCorrelationFactor,
    "hy_ig_credit_ratio": CreditEquityRatioFactor,
}


def list_factors(category: str | None = None) -> list[FactorMetadata]:
    """Return metadata for all built-in macro factors, optionally filtered by category."""
    metas = [cls.metadata for cls in FACTOR_CLASSES.values()]
    if category is not None:
        cat = category.strip().lower()
        metas = [m for m in metas if m.category.lower() == cat]
    return metas


class MacroFactorEngine:
    """Orchestrates providers and builds point-in-time macroeconomic factor panels."""

    def __init__(
        self,
        *,
        yahoo: YahooProvider | None = None,
        fred: FREDProvider | None = None,
        bls: BLSProvider | None = None,
        fred_api_key: str | None = None,
        bls_api_key: str | None = None,
        cache_dir: str | Path | None = None,
    ) -> None:
        self.yahoo = yahoo or YahooProvider(cache_dir=cache_dir)
        self.fred = fred or FREDProvider(api_key=fred_api_key, cache_dir=cache_dir)
        self.bls = bls or BLSProvider(api_key=bls_api_key, cache_dir=cache_dir)

    def get_factor(self, name: str, **kwargs) -> BaseMacroFactor:
        """Instantiate a built-in macro factor bound to this engine's providers."""
        key = name.strip().lower()
        if key not in FACTOR_CLASSES:
            available = ", ".join(sorted(FACTOR_CLASSES))
            raise KeyError(f"Unknown factor {name!r}. Available factors: {available}")

        cls = FACTOR_CLASSES[key]
        sources = cls.metadata.sources
        init_kwargs = dict(kwargs)
        if any(s.startswith("BLS:") for s in sources) and "bls" not in init_kwargs:
            init_kwargs["bls"] = self.bls
        if any(s.startswith("FRED:") for s in sources) and "fred" not in init_kwargs:
            init_kwargs["fred"] = self.fred
        if any(s.startswith("Yahoo:") for s in sources) and "yahoo" not in init_kwargs:
            init_kwargs["yahoo"] = self.yahoo
        return cls(**init_kwargs)

    def build_panel(
        self,
        start: str | pd.Timestamp,
        end: str | pd.Timestamp | None = None,
        *,
        factors: Sequence[str] | None = None,
        apply_lag: bool = True,
        align_daily: bool = True,
        standardize: bool = False,
        zscore_window: int = 252,
        ignore_errors: bool = False,
    ) -> pd.DataFrame:
        """Compute and align a panel of macro factors over ``[start, end]``."""
        factor_names = list(factors) if factors is not None else list(FACTOR_CLASSES.keys())
        series_list: list[pd.Series] = []

        for name in factor_names:
            factor = self.get_factor(name)
            try:
                s = factor.compute_pit(
                    start=start,
                    end=end,
                    apply_lag=apply_lag,
                    align_daily=align_daily,
                    standardize=standardize,
                    zscore_window=zscore_window,
                )
            except Exception:
                if ignore_errors:
                    continue
                raise
            series_list.append(s)

        if not series_list:
            return pd.DataFrame()
        return pd.concat(series_list, axis=1, sort=True)

    def build_regime_report(
        self,
        start: str | pd.Timestamp,
        end: str | pd.Timestamp | None = None,
        *,
        factors: Sequence[str] | None = None,
        zscore_window: int = 252,
        ignore_errors: bool = False,
    ) -> pd.DataFrame:
        """Compute standardized macro factors, pillar scores, and 4-quadrant macro regime."""
        z_panel = self.build_panel(
            start=start,
            end=end,
            factors=factors,
            apply_lag=True,
            align_daily=True,
            standardize=True,
            zscore_window=zscore_window,
            ignore_errors=ignore_errors,
        )
        pillars = compute_pillar_scores(z_panel)
        if "growth" in pillars.columns and "inflation" in pillars.columns:
            pillars["macro_regime"] = classify_macro_regime(
                pillars["growth"],
                pillars["inflation"],
            )
        return pillars


def get_factor(name: str, **kwargs) -> BaseMacroFactor:
    """Convenience helper to instantiate a built-in macro factor by name."""
    return MacroFactorEngine().get_factor(name, **kwargs)


def build_macro_panel(
    start: str | pd.Timestamp,
    end: str | pd.Timestamp | None = None,
    *,
    factors: Sequence[str] | None = None,
    apply_lag: bool = True,
    align_daily: bool = True,
    standardize: bool = False,
    zscore_window: int = 252,
    fred_api_key: str | None = None,
    bls_api_key: str | None = None,
    cache_dir: str | Path | None = None,
    ignore_errors: bool = False,
) -> pd.DataFrame:
    """Build a point-in-time macroeconomic factor panel in one call."""
    engine = MacroFactorEngine(
        fred_api_key=fred_api_key,
        bls_api_key=bls_api_key,
        cache_dir=cache_dir,
    )
    return engine.build_panel(
        start=start,
        end=end,
        factors=factors,
        apply_lag=apply_lag,
        align_daily=align_daily,
        standardize=standardize,
        zscore_window=zscore_window,
        ignore_errors=ignore_errors,
    )
