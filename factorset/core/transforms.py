"""Time-series transformations for macroeconomic factor construction."""

from __future__ import annotations

from typing import TypeVar

import numpy as np
import pandas as pd

FrameOrSeries = TypeVar("FrameOrSeries", pd.Series, pd.DataFrame)


def yoy_pct(data: FrameOrSeries, periods: int = 12) -> FrameOrSeries:
    """Compute year-over-year percentage change (in percentage points, e.g. 3.2 for 3.2%)."""
    return data.pct_change(periods=periods) * 100.0


def mom_pct(data: FrameOrSeries, periods: int = 1) -> FrameOrSeries:
    """Compute period-over-period percentage change (in percentage points)."""
    return data.pct_change(periods=periods) * 100.0


def annualized_change(
    data: FrameOrSeries,
    periods: int = 3,
    periods_per_year: int = 12,
) -> FrameOrSeries:
    """Compute annualized percentage change over ``periods`` observations.

    For monthly series, ``periods=3, periods_per_year=12`` gives the 3-month
    annualized rate (commonly used for CPI and payroll momentum).
    """
    ratio = data / data.shift(periods)
    return (np.power(ratio, periods_per_year / periods) - 1.0) * 100.0


def rolling_zscore(
    data: FrameOrSeries,
    window: int = 252,
    min_periods: int | None = None,
    clip: float | None = None,
) -> FrameOrSeries:
    """Compute rolling z-score standardization safely handling zero variance."""
    if min_periods is None:
        min_periods = max(5, window // 4)
    mean = data.rolling(window=window, min_periods=min_periods).mean()
    std = data.rolling(window=window, min_periods=min_periods).std()
    if isinstance(std, pd.DataFrame):
        std = std.replace(0.0, np.nan)
    else:
        std = std.where(std != 0.0, np.nan)
    z = (data - mean) / std
    if clip is not None:
        z = z.clip(lower=-abs(clip), upper=abs(clip))
    return z


def apply_release_lag(data: FrameOrSeries, lag_days: int) -> FrameOrSeries:
    """Shift a DatetimeIndex forward by ``lag_days`` to prevent look-ahead bias.

    Macroeconomic releases (such as CPI or Nonfarm Payrolls) are stamped with
    their reference period end date, but are published weeks later. Shifting
    forward by the typical release lag aligns each print with the date it first
    becomes tradable information.
    """
    if lag_days <= 0:
        return data.copy()
    shifted = data.copy()
    if not isinstance(shifted.index, pd.DatetimeIndex):
        shifted.index = pd.to_datetime(shifted.index)
    shifted.index = shifted.index + pd.Timedelta(days=lag_days)
    return shifted


def align_to_business_days(
    data: FrameOrSeries,
    start: str | pd.Timestamp | None = None,
    end: str | pd.Timestamp | None = None,
    method: str = "ffill",
) -> FrameOrSeries:
    """Reindex a series or DataFrame onto a business-day calendar."""
    if data.empty:
        return data.copy()
    obj = data.copy()
    if not isinstance(obj.index, pd.DatetimeIndex):
        obj.index = pd.to_datetime(obj.index)
    obj = obj.sort_index()
    start_ts = pd.Timestamp(start) if start is not None else obj.index.min()
    end_ts = pd.Timestamp(end) if end is not None else obj.index.max()
    bday_index = pd.bdate_range(start=start_ts, end=end_ts)
    combined = obj.reindex(obj.index.union(bday_index)).sort_index()
    if method == "ffill":
        combined = combined.ffill()
    elif method == "bfill":
        combined = combined.bfill()
    elif method is not None:
        raise ValueError(f"Unsupported alignment method: {method!r}")
    return combined.reindex(bday_index)


def winsorize(
    data: FrameOrSeries,
    lower: float = 0.01,
    upper: float = 0.99,
) -> FrameOrSeries:
    """Clip extreme values at the specified lower and upper quantiles."""
    lo = data.quantile(lower)
    hi = data.quantile(upper)
    if isinstance(data, pd.DataFrame):
        return data.clip(lower=lo, upper=hi, axis=1)
    return data.clip(lower=lo, upper=hi)
