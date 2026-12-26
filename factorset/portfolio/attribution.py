"""Exact additive return attribution for equity style factors and macroeconomic factors.

Guarantees the accounting identity:

    portfolio_return == sum(factor_contributions) + residual

both on every individual period and over the full evaluation horizon (under
either arithmetic summation or exact Carino geometric linking).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np
import pandas as pd

from factorset.portfolio.exposure import normalize_weights


@dataclass(frozen=True)
class AttributionResult:
    """Period-by-period and cumulative factor return attribution."""

    daily: pd.DataFrame
    summary: pd.Series
    factor_returns: pd.DataFrame
    link_method: str
    start: pd.Timestamp
    end: pd.Timestamp


def _carino_linking_factors(port_returns: pd.Series) -> tuple[pd.Series, float]:
    """Compute exact Carino multi-period smoothing coefficients.

    For period returns ``r_t`` with total compounded return ``R = prod(1+r_t) - 1``,
    Carino weights ``k_t`` satisfy ``sum_t (k_t * r_t) == R`` exactly.
    """
    r = port_returns.astype("float64")
    total_return = float(np.prod(1.0 + r.to_numpy()) - 1.0)
    if abs(total_return) < 1e-12:
        k_total = 1.0
    else:
        k_total = float(np.log1p(total_return) / total_return)

    k_t = np.where(
        np.abs(r.to_numpy()) < 1e-12,
        1.0,
        np.log1p(r.to_numpy()) / r.to_numpy(),
    )
    weights = pd.Series(k_t / k_total, index=r.index, dtype="float64")
    return weights, total_return


def _summarize_attribution(
    daily: pd.DataFrame,
    factor_cols: list[str],
    link_method: str,
) -> pd.Series:
    if link_method not in {"carino", "arithmetic"}:
        raise ValueError("link_method must be 'carino' or 'arithmetic'")

    cols = [*factor_cols, "residual"]
    if link_method == "arithmetic":
        summary = daily[cols].sum()
        summary["portfolio_return"] = float(daily["portfolio_return"].sum())
    else:
        k_weights, total_ret = _carino_linking_factors(daily["portfolio_return"])
        linked = daily[cols].mul(k_weights, axis=0).sum()
        summary = linked.copy()
        summary["portfolio_return"] = total_ret

    summary.name = f"cumulative_{link_method}"
    return summary


def attribute_style_returns(
    weights: Mapping[str, float] | pd.Series,
    asset_returns: pd.DataFrame,
    style_panels: Mapping[str, pd.DataFrame],
    *,
    link_method: str = "carino",
    add_intercept: bool = True,
    normalize: bool = False,
) -> AttributionResult:
    """Attribute portfolio returns to equity style factors via strictly lagged cross-sectional OLS.

    On each period ``t``:

    1. Uses exposures ``X_{t-1}`` observed strictly before period ``t`` (point-in-time).
    2. Estimates cross-sectional factor returns ``f_t`` across the full universe in
       ``asset_returns`` by OLS: ``r_t = alpha_t + X_{t-1} f_t + eps_t``.
    3. Computes portfolio factor contributions ``C_{k,t} = (w' X_{t-1})_k * f_{k,t}``
       and exact residual ``residual_t = R_{p,t} - sum_k C_{k,t}``.
    """
    w = normalize_weights(weights, normalize=normalize)
    factor_names = list(style_panels.keys())
    if not factor_names:
        raise ValueError("style_panels must contain at least one factor")

    # Universe is the intersection of tickers across asset_returns and all style panels
    universe = set(asset_returns.columns)
    for panel in style_panels.values():
        universe &= set(panel.columns)
    universe_list = sorted(universe)

    missing_holdings = [t for t in w.index if t not in universe]
    if missing_holdings:
        raise ValueError(f"Portfolio holdings missing from returns/styles: {missing_holdings}")

    # Align common calendar
    common_dates = asset_returns.index
    for panel in style_panels.values():
        common_dates = common_dates.intersection(panel.index)
    common_dates = common_dates.sort_values()

    if len(common_dates) < 2:
        raise ValueError("Need at least 2 aligned dates for point-in-time style attribution")

    rets_u = asset_returns.reindex(index=common_dates, columns=universe_list)
    lagged_panels = {
        name: panel.reindex(index=common_dates, columns=universe_list).shift(1)
        for name, panel in style_panels.items()
    }

    w_u = w.reindex(universe_list).fillna(0.0)
    daily_records: list[dict[str, float]] = []
    factor_ret_records: list[dict[str, float]] = []
    valid_dates: list[pd.Timestamp] = []

    min_obs = len(factor_names) + (2 if add_intercept else 1)

    for dt in common_dates[1:]:
        y_all = rets_u.loc[dt]
        # Require all portfolio holdings to have returns and exposures on this date
        x_frame = pd.DataFrame(
            {name: lagged_panels[name].loc[dt] for name in factor_names},
            index=universe_list,
        )
        valid_mask = y_all.notna() & x_frame.notna().all(axis=1)
        holdings_mask = w_u != 0.0
        if not valid_mask[holdings_mask].all() or int(valid_mask.sum()) < min_obs:
            continue

        y_vec = y_all.loc[valid_mask].to_numpy(dtype="float64")
        x_mat = x_frame.loc[valid_mask].to_numpy(dtype="float64")
        design = np.column_stack([np.ones(len(y_vec)), x_mat]) if add_intercept else x_mat

        coef, *_ = np.linalg.lstsq(design, y_vec, rcond=None)
        f_ret = coef[1:] if add_intercept else coef

        # Exact portfolio return and lagged portfolio exposure
        w_vec = w_u.loc[valid_mask].to_numpy(dtype="float64")
        port_ret = float(w_vec @ y_vec)
        port_exp = w_vec @ x_mat
        contribs = port_exp * f_ret
        residual = port_ret - float(np.sum(contribs))

        rec = {name: float(c) for name, c in zip(factor_names, contribs, strict=True)}
        rec["residual"] = residual
        rec["portfolio_return"] = port_ret
        daily_records.append(rec)

        frec = {name: float(v) for name, v in zip(factor_names, f_ret, strict=True)}
        if add_intercept:
            frec["intercept"] = float(coef[0])
        factor_ret_records.append(frec)
        valid_dates.append(pd.Timestamp(dt))

    if not valid_dates:
        raise ValueError("No valid dates with complete holdings returns and lagged style exposures")

    idx = pd.DatetimeIndex(valid_dates, name="date")
    daily = pd.DataFrame(daily_records, index=idx)
    factor_returns = pd.DataFrame(factor_ret_records, index=idx)
    summary = _summarize_attribution(daily, factor_names, link_method)

    return AttributionResult(
        daily=daily,
        summary=summary,
        factor_returns=factor_returns,
        link_method=link_method,
        start=idx[0],
        end=idx[-1],
    )


def attribute_macro_returns(
    weights: Mapping[str, float] | pd.Series,
    asset_returns: pd.DataFrame,
    macro_factors: pd.DataFrame,
    *,
    window: int | None = 63,
    use_factor_changes: bool = True,
    link_method: str = "carino",
    normalize: bool = False,
) -> AttributionResult:
    """Attribute portfolio returns to macroeconomic factors with exact additivity.

    When ``window`` is an integer, estimates multivariate OLS betas on trailing
    ``[t - window, t - 1]`` (strictly point-in-time) and attributes period ``t``
    portfolio return as ``sum_k beta_{k,t-1} * x_{k,t} + residual_t``.
    When ``window`` is ``None``, fits a single full-sample multivariate OLS.
    """
    w = normalize_weights(weights, normalize=normalize)
    common = [t for t in w.index if t in asset_returns.columns]
    if not common:
        raise ValueError("No overlap between portfolio weights and asset_returns columns")

    w_sub = w.reindex(common)
    port_ret = asset_returns[common].dropna(how="any").mul(w_sub, axis=1).sum(axis=1)
    fac_df = macro_factors.diff() if use_factor_changes else macro_factors.copy()
    factor_names = list(fac_df.columns)

    aligned = pd.concat([port_ret.rename("_port"), fac_df], axis=1, sort=True).dropna()
    if len(aligned) < len(factor_names) + 2:
        raise ValueError("Insufficient aligned observations for macro return attribution")

    y_all = aligned["_port"].to_numpy(dtype="float64")
    x_all = aligned[factor_names].to_numpy(dtype="float64")
    dates = aligned.index

    daily_records: list[dict[str, float]] = []
    beta_records: list[dict[str, float]] = []
    valid_dates: list[pd.Timestamp] = []

    if window is None:
        design = np.column_stack([np.ones(len(y_all)), x_all])
        coef, *_ = np.linalg.lstsq(design, y_all, rcond=None)
        betas = coef[1:]
        for i, dt in enumerate(dates):
            contribs = betas * x_all[i]
            pr = float(y_all[i])
            res = pr - float(np.sum(contribs))
            rec = {name: float(c) for name, c in zip(factor_names, contribs, strict=True)}
            rec["residual"] = res
            rec["portfolio_return"] = pr
            daily_records.append(rec)
            beta_records.append(
                {name: float(b) for name, b in zip(factor_names, betas, strict=True)}
            )
            valid_dates.append(pd.Timestamp(dt))
    else:
        if window <= len(factor_names) + 1:
            raise ValueError("window must exceed number of macro factors + 1")
        for i in range(window, len(dates)):
            y_win = y_all[i - window : i]
            x_win = x_all[i - window : i]
            design = np.column_stack([np.ones(window), x_win])
            coef, *_ = np.linalg.lstsq(design, y_win, rcond=None)
            betas = coef[1:]
            contribs = betas * x_all[i]
            pr = float(y_all[i])
            res = pr - float(np.sum(contribs))
            rec = {name: float(c) for name, c in zip(factor_names, contribs, strict=True)}
            rec["residual"] = res
            rec["portfolio_return"] = pr
            daily_records.append(rec)
            beta_records.append(
                {name: float(b) for name, b in zip(factor_names, betas, strict=True)}
            )
            valid_dates.append(pd.Timestamp(dates[i]))

    if not valid_dates:
        raise ValueError("Not enough observations after rolling window warmup")

    idx = pd.DatetimeIndex(valid_dates, name="date")
    daily = pd.DataFrame(daily_records, index=idx)
    betas_df = pd.DataFrame(beta_records, index=idx)
    summary = _summarize_attribution(daily, factor_names, link_method)

    return AttributionResult(
        daily=daily,
        summary=summary,
        factor_returns=betas_df,
        link_method=link_method,
        start=idx[0],
        end=idx[-1],
    )
