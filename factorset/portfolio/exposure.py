"""Portfolio exposure calculations for equity style factors and macroeconomic factors."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

import pandas as pd

from factorset.macro.analytics import compute_macro_betas


def normalize_weights(
    weights: Mapping[str, float] | pd.Series,
    *,
    normalize: bool = False,
) -> pd.Series:
    """Convert portfolio weights into a clean float ``pd.Series``."""
    w = pd.Series(weights, dtype="float64") if isinstance(weights, Mapping) else weights.astype("float64").copy()
    w = w.dropna()
    if w.empty:
        raise ValueError("weights must contain at least one non-null position")
    if normalize:
        total = w.sum()
        if total == 0.0:
            raise ValueError("Cannot normalize weights that sum to zero")
        w = w / total
    w.name = "weight"
    return w


def compute_style_exposure(
    weights: Mapping[str, float] | pd.Series,
    style_panels: Mapping[str, pd.DataFrame],
    *,
    as_of: str | pd.Timestamp | None = None,
    normalize: bool = False,
) -> pd.Series | pd.DataFrame:
    """Compute portfolio exposure ``E_k(t) = sum_i w_i * z_{i,k}(t)`` to style factors.

    When ``as_of`` is provided, returns a ``pd.Series`` of exposures on the
    latest available date on or before ``as_of``. Otherwise returns a
    ``DataFrame`` indexed by date with one column per style factor.
    """
    w = normalize_weights(weights, normalize=normalize)
    series_map: dict[str, pd.Series] = {}

    for factor_name, panel in style_panels.items():
        common = [t for t in w.index if t in panel.columns]
        if not common:
            raise ValueError(
                f"No overlap between portfolio tickers {list(w.index)} and factor {factor_name!r}"
            )
        w_aligned = w.reindex(common)
        sub = panel[common]
        # Mask out NaN loadings per row cleanly while keeping exact weighted sum
        exp = sub.mul(w_aligned, axis=1).sum(axis=1, min_count=1)
        series_map[factor_name] = exp

    exposures = pd.DataFrame(series_map).sort_index()
    if as_of is not None:
        ts = pd.Timestamp(as_of)
        valid = exposures.loc[exposures.index <= ts].dropna(how="all")
        if valid.empty:
            raise ValueError(f"No style factor exposures available on or before {ts.date()}")
        out = valid.iloc[-1]
        out.name = valid.index[-1]
        return out
    return exposures


@dataclass(frozen=True)
class MacroExposureResult:
    """Rolling portfolio and holding-level exposures to macroeconomic factors."""

    portfolio_betas: pd.DataFrame
    asset_betas: pd.DataFrame
    latest_portfolio_betas: pd.Series
    latest_asset_betas: pd.DataFrame
    latest_contributions: pd.DataFrame
    as_of: pd.Timestamp


def compute_macro_exposure(
    weights: Mapping[str, float] | pd.Series,
    asset_returns: pd.DataFrame,
    macro_factors: pd.DataFrame,
    *,
    window: int = 63,
    use_factor_changes: bool = True,
    normalize: bool = False,
) -> MacroExposureResult:
    """Estimate rolling portfolio and asset-level exposures to macroeconomic factors.

    Computes rolling OLS betas of each holding and the weighted portfolio
    against each macroeconomic factor, together with holding-level exposure
    contributions ``w_i * beta_{i,k}`` on the latest date.
    """
    w = normalize_weights(weights, normalize=normalize)
    common = [t for t in w.index if t in asset_returns.columns]
    if not common:
        raise ValueError("No overlap between portfolio weights and asset_returns columns")

    w_sub = w.reindex(common)
    ret_sub = asset_returns[common].dropna(how="all")
    port_ret = ret_sub.fillna(0.0).mul(w_sub, axis=1).sum(axis=1)
    port_ret.name = "portfolio"

    asset_betas = compute_macro_betas(
        ret_sub,
        macro_factors,
        window=window,
        use_factor_changes=use_factor_changes,
    )
    portfolio_betas = compute_macro_betas(
        port_ret,
        macro_factors,
        window=window,
        use_factor_changes=use_factor_changes,
    )

    valid_port = portfolio_betas.dropna(how="all")
    if valid_port.empty:
        raise ValueError("Insufficient overlapping observations to compute macro betas")

    as_of = pd.Timestamp(valid_port.index[-1])
    latest_port = valid_port.iloc[-1].copy()
    latest_port.index.name = "factor"
    latest_port.name = "portfolio_beta"

    # Extract asset x factor matrix at as_of preserving macro_factors column order
    factor_order = list(macro_factors.columns)
    latest_row = asset_betas.loc[as_of]
    latest_asset_df = latest_row.unstack(level="factor").reindex(
        index=common, columns=factor_order
    )
    latest_contrib = latest_asset_df.mul(w_sub, axis=0)

    return MacroExposureResult(
        portfolio_betas=portfolio_betas,
        asset_betas=asset_betas,
        latest_portfolio_betas=latest_port,
        latest_asset_betas=latest_asset_df,
        latest_contributions=latest_contrib,
        as_of=as_of,
    )
