"""Macroeconomic pillar scoring, regime classification, and asset macro-beta analytics."""

from __future__ import annotations

from collections.abc import Mapping

import numpy as np
import pandas as pd

# Default sign conventions for composite macro pillar scores:
# +1 means higher factor value increases the pillar score;
# -1 means higher factor value reduces the pillar score.
DEFAULT_PILLAR_WEIGHTS: dict[str, dict[str, float]] = {
    "growth": {
        "payrolls_momentum": 1.0,
        "sahm_rule": -1.0,
        "yield_curve_slope": 1.0,
        "cyclical_defensive_ratio": 1.0,
        "copper_gold_ratio": 1.0,
        "industrial_production": 1.0,
        "initial_claims_momentum": -1.0,
        "small_large_cap_ratio": 1.0,
    },
    "inflation": {
        "headline_cpi": 1.0,
        "core_cpi": 1.0,
        "core_pce": 1.0,
        "ppi_final_demand": 1.0,
        "wage_inflation": 1.0,
        "breakeven_inflation": 1.0,
        "oil_momentum": 1.0,
    },
    "liquidity": {
        "fed_net_liquidity": 1.0,
        "real_rate_10y": -1.0,
        "hy_credit_spread": -1.0,
        "dollar_momentum": -1.0,
        "financial_conditions": -1.0,
        "policy_rate_stance": 1.0,
        "m2_growth": 1.0,
    },
    "risk_appetite": {
        "vix_term_structure": -1.0,
        "hy_credit_spread": -1.0,
        "hy_ig_credit_ratio": 1.0,
    },
}


def compute_pillar_scores(
    standardized_panel: pd.DataFrame,
    pillar_weights: Mapping[str, Mapping[str, float]] | None = None,
) -> pd.DataFrame:
    """Aggregate standardized macro factors into composite pillar scores.

    For each pillar, computes the equal-magnitude signed average across all
    available factor columns present in ``standardized_panel``.
    """
    weights_map = pillar_weights or DEFAULT_PILLAR_WEIGHTS
    scores: dict[str, pd.Series] = {}

    for pillar, factor_weights in weights_map.items():
        cols = [c for c in factor_weights if c in standardized_panel.columns]
        if not cols:
            continue
        weighted = pd.DataFrame(
            {c: standardized_panel[c] * factor_weights[c] for c in cols},
            index=standardized_panel.index,
        )
        weight_abs = pd.Series({c: abs(factor_weights[c]) for c in cols})
        # Row-wise weighted average ignoring NaNs
        denom = weighted.notna().mul(weight_abs, axis=1).sum(axis=1).replace(0.0, np.nan)
        scores[pillar] = weighted.sum(axis=1, min_count=1) / denom

    return pd.DataFrame(scores, index=standardized_panel.index)


def classify_macro_regime(
    growth: pd.Series,
    inflation: pd.Series,
    *,
    growth_threshold: float = 0.0,
    inflation_threshold: float = 0.0,
) -> pd.Series:
    """Classify each observation into the classic 4-quadrant macro regime.

    Quadrants:
    - ``Goldilocks``: growth >= threshold and inflation < threshold
    - ``Reflation``: growth >= threshold and inflation >= threshold
    - ``Stagflation``: growth < threshold and inflation >= threshold
    - ``Deflation``: growth < threshold and inflation < threshold
    """
    aligned = pd.concat([growth.rename("growth"), inflation.rename("inflation")], axis=1, sort=True)
    regime = pd.Series(index=aligned.index, dtype="object", name="macro_regime")
    valid = aligned["growth"].notna() & aligned["inflation"].notna()

    high_g = aligned["growth"] >= growth_threshold
    high_i = aligned["inflation"] >= inflation_threshold

    regime.loc[valid & high_g & ~high_i] = "Goldilocks"
    regime.loc[valid & high_g & high_i] = "Reflation"
    regime.loc[valid & ~high_g & high_i] = "Stagflation"
    regime.loc[valid & ~high_g & ~high_i] = "Deflation"
    return regime


def compute_macro_betas(
    asset_returns: pd.Series | pd.DataFrame,
    macro_factors: pd.DataFrame,
    *,
    window: int = 63,
    use_factor_changes: bool = True,
) -> pd.DataFrame:
    """Compute rolling univariate OLS betas of asset return(s) to each macro factor.

    When ``asset_returns`` is a ``pd.Series``, returns a ``DataFrame`` with one
    column per macro factor. When ``asset_returns`` is a ``pd.DataFrame``,
    returns a ``DataFrame`` with a ``MultiIndex`` of columns ``(asset, factor)``.
    """
    if isinstance(asset_returns, pd.Series):
        asset_name = asset_returns.name or "asset"
        ret_df = asset_returns.to_frame(name=asset_name)
        single = True
    else:
        ret_df = asset_returns.copy()
        single = False

    fac_df = macro_factors.diff() if use_factor_changes else macro_factors.copy()
    common_idx = ret_df.index.intersection(fac_df.index)
    ret_df = ret_df.loc[common_idx]
    fac_df = fac_df.loc[common_idx]

    min_periods = max(10, window // 2)
    result: dict[tuple[str, str], pd.Series] = {}

    for asset in ret_df.columns:
        y = ret_df[asset]
        for factor in fac_df.columns:
            x = fac_df[factor]
            cov = y.rolling(window=window, min_periods=min_periods).cov(x)
            var = x.rolling(window=window, min_periods=min_periods).var().replace(0.0, np.nan)
            result[(str(asset), str(factor))] = cov / var

    out = pd.DataFrame(result, index=common_idx)
    if single:
        out.columns = out.columns.get_level_values(1)
    else:
        out.columns = pd.MultiIndex.from_tuples(out.columns, names=["asset", "factor"])
    return out
