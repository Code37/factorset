"""Strictly point-in-time single-factor and macro-regime backtesting utilities."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import pandas as pd


def _max_drawdown(returns: pd.Series) -> float:
    """Compute maximum peak-to-trough drawdown (negative number, e.g. -0.25 for -25%)."""
    clean = returns.dropna()
    if clean.empty:
        return float("nan")
    wealth = (1.0 + clean).cumprod()
    running_max = wealth.cummax()
    dd = wealth / running_max - 1.0
    return float(dd.min())


def _annualized_return(returns: pd.Series, periods_per_year: float) -> float:
    clean = returns.dropna()
    if clean.empty:
        return float("nan")
    n = len(clean)
    total = float((1.0 + clean).prod())
    if total <= 0.0:
        return -1.0
    return float(total ** (periods_per_year / n) - 1.0)


@dataclass(frozen=True)
class SingleFactorBacktestResult:
    """Output of a strictly point-in-time cross-sectional single-factor backtest."""

    ic_series: pd.DataFrame
    ic_summary: pd.Series
    quantile_returns: pd.DataFrame
    quantile_cumulative: pd.DataFrame
    long_short_returns: pd.Series
    long_short_summary: pd.Series


def backtest_single_factor(
    factor_panel: pd.DataFrame,
    prices: pd.DataFrame,
    *,
    quantiles: int = 5,
    holding_days: int = 21,
    rebalance_dates: Sequence[pd.Timestamp] | None = None,
    min_assets: int | None = None,
    trading_days_per_year: int = 252,
) -> SingleFactorBacktestResult:
    """Evaluate a cross-sectional factor with strict point-in-time forward returns.

    At each rebalance date ``t``:

    - Uses ONLY factor scores available at close of ``t`` (``factor_panel.loc[t]``).
    - Evaluates ONLY strictly future returns from ``t`` to ``t_next`` (``P[t_next] / P[t] - 1``).
    - Computes Spearman Rank IC, Pearson IC, equal-weighted quantile portfolio
      returns (``Q1`` lowest to ``Q{quantiles}`` highest), and the ``Q_top - Q_bottom``
      long-short spread.
    """
    if quantiles < 2:
        raise ValueError("quantiles must be at least 2")
    if holding_days < 1:
        raise ValueError("holding_days must be at least 1")

    common_tickers = sorted(set(factor_panel.columns) & set(prices.columns))
    if not common_tickers:
        raise ValueError("No overlapping tickers between factor_panel and prices")

    common_dates = factor_panel.index.intersection(prices.index).sort_values()
    if len(common_dates) <= holding_days:
        raise ValueError("Not enough aligned dates for the requested holding_days")

    fac = factor_panel.reindex(index=common_dates, columns=common_tickers)
    px = prices.reindex(index=common_dates, columns=common_tickers)

    if rebalance_dates is None:
        # Non-overlapping rebalance schedule stepping by holding_days
        rebal_idx = list(range(0, len(common_dates) - holding_days, holding_days))
        pairs = [(common_dates[i], common_dates[i + holding_days]) for i in rebal_idx]
    else:
        rebal_ts = sorted(pd.Timestamp(d) for d in rebalance_dates)
        # Map each rebalance date to its index in common_dates
        valid_rebal = [d for d in rebal_ts if d in common_dates]
        pairs = [
            (valid_rebal[i], valid_rebal[i + 1])
            for i in range(len(valid_rebal) - 1)
            if valid_rebal[i + 1] > valid_rebal[i]
        ]

    required_assets = min_assets if min_assets is not None else max(quantiles, 4)

    ic_rows: list[dict[str, float]] = []
    q_rows: list[dict[str, float]] = []
    period_dates: list[pd.Timestamp] = []

    q_labels = [f"Q{i}" for i in range(1, quantiles + 1)]

    for t_signal, t_exit in pairs:
        sig = fac.loc[t_signal]
        p0 = px.loc[t_signal]
        p1 = px.loc[t_exit]
        fwd_ret = (p1 / p0) - 1.0

        valid = pd.concat([sig.rename("signal"), fwd_ret.rename("fwd")], axis=1).dropna()
        if len(valid) < required_assets:
            continue
        if valid["signal"].nunique() < 2:
            continue

        rank_ic = float(
            valid["signal"].rank(method="average").corr(valid["fwd"].rank(method="average"))
        )
        pearson_ic = float(valid["signal"].corr(valid["fwd"], method="pearson"))

        # Deterministic rank-based quantile assignment handles tied factor scores cleanly
        ranks = valid["signal"].rank(method="first")
        buckets = pd.qcut(ranks, q=quantiles, labels=q_labels)
        q_means = valid.groupby(buckets, observed=False)["fwd"].mean()

        ic_rows.append({"rank_ic": rank_ic, "pearson_ic": pearson_ic, "n_assets": len(valid)})
        q_rows.append({label: float(q_means.get(label, np.nan)) for label in q_labels})
        period_dates.append(pd.Timestamp(t_exit))

    if not period_dates:
        raise ValueError("No valid rebalance periods with sufficient non-null assets")

    idx = pd.DatetimeIndex(period_dates, name="exit_date")
    ic_df = pd.DataFrame(ic_rows, index=idx)
    q_ret_df = pd.DataFrame(q_rows, index=idx)
    q_cum_df = (1.0 + q_ret_df).cumprod() - 1.0

    ls_ret = (q_ret_df[q_labels[-1]] - q_ret_df[q_labels[0]]).rename("long_short")

    rank_ic_s = ic_df["rank_ic"].dropna()
    pearson_ic_s = ic_df["pearson_ic"].dropna()
    rank_std = float(rank_ic_s.std()) if len(rank_ic_s) > 1 else float("nan")
    ic_summary = pd.Series(
        {
            "n_periods": float(len(ic_df)),
            "rank_ic_mean": float(rank_ic_s.mean()),
            "rank_ic_std": rank_std,
            "rank_icir": float(rank_ic_s.mean() / rank_std) if rank_std and rank_std > 0 else float("nan"),
            "pearson_ic_mean": float(pearson_ic_s.mean()),
            "ic_positive_rate": float((rank_ic_s > 0.0).mean()),
        },
        name="ic_summary",
    )

    periods_per_year = trading_days_per_year / float(holding_days)
    ls_ann_ret = _annualized_return(ls_ret, periods_per_year)
    ls_ann_vol = float(ls_ret.std() * np.sqrt(periods_per_year)) if len(ls_ret) > 1 else float("nan")
    ls_summary = pd.Series(
        {
            "n_periods": float(len(ls_ret)),
            "total_return": float((1.0 + ls_ret).prod() - 1.0),
            "ann_return": ls_ann_ret,
            "ann_volatility": ls_ann_vol,
            "sharpe": float(ls_ann_ret / ls_ann_vol) if ls_ann_vol and ls_ann_vol > 0 else float("nan"),
            "max_drawdown": _max_drawdown(ls_ret),
            "hit_rate": float((ls_ret > 0.0).mean()),
        },
        name="long_short_summary",
    )

    return SingleFactorBacktestResult(
        ic_series=ic_df,
        ic_summary=ic_summary,
        quantile_returns=q_ret_df,
        quantile_cumulative=q_cum_df,
        long_short_returns=ls_ret,
        long_short_summary=ls_summary,
    )


def backtest_regime_performance(
    asset_returns: pd.DataFrame,
    regime_series: pd.Series,
    *,
    lag_regime_days: int = 1,
    trading_days_per_year: int = 252,
    regime_order: Sequence[str] = ("Goldilocks", "Reflation", "Stagflation", "Deflation"),
) -> pd.DataFrame:
    """Compute strictly point-in-time asset performance statistics across macro regimes.

    By default ``lag_regime_days=1`` shifts the regime label forward by one
    trading day so that day ``t`` asset returns are evaluated under the macro
    regime known at the close of day ``t - 1`` (eliminating same-day look-ahead).

    Returns a DataFrame indexed by ``(regime, asset)`` with columns:
    ``n_days``, ``ann_return``, ``ann_volatility``, ``sharpe``,
    ``max_drawdown``, and ``hit_rate``.
    """
    if lag_regime_days < 0:
        raise ValueError("lag_regime_days must be non-negative")

    aligned_regime = regime_series.reindex(asset_returns.index).ffill()
    if lag_regime_days > 0:
        aligned_regime = aligned_regime.shift(lag_regime_days)

    joined = asset_returns.copy()
    joined["_regime"] = aligned_regime
    joined = joined.dropna(subset=["_regime"])

    present_regimes = list(joined["_regime"].unique())
    ordered_regimes = [r for r in regime_order if r in present_regimes] + [
        r for r in sorted(present_regimes) if r not in regime_order
    ]

    rows: list[dict[str, object]] = []
    for reg in ordered_regimes:
        sub = joined.loc[joined["_regime"] == reg]
        for asset in asset_returns.columns:
            r = sub[asset].dropna()
            if r.empty:
                continue
            ann_ret = _annualized_return(r, trading_days_per_year)
            ann_vol = float(r.std() * np.sqrt(trading_days_per_year)) if len(r) > 1 else float("nan")
            sharpe = float(ann_ret / ann_vol) if ann_vol and ann_vol > 0 else float("nan")
            rows.append(
                {
                    "regime": reg,
                    "asset": asset,
                    "n_days": len(r),
                    "ann_return": ann_ret,
                    "ann_volatility": ann_vol,
                    "sharpe": sharpe,
                    "max_drawdown": _max_drawdown(r),
                    "hit_rate": float((r > 0.0).mean()),
                }
            )

    if not rows:
        raise ValueError("No overlapping observations between asset_returns and lagged regime_series")

    return pd.DataFrame(rows).set_index(["regime", "asset"])
