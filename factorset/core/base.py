"""Base classes and metadata definitions for macroeconomic factors."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import pandas as pd

from factorset.core.transforms import (
    align_to_business_days,
    apply_release_lag,
    rolling_zscore,
)


@dataclass(frozen=True)
class FactorMetadata:
    """Descriptive metadata for a macroeconomic factor."""

    name: str
    category: str
    frequency: str
    description: str
    sources: tuple[str, ...] = field(default_factory=tuple)
    release_lag_days: int = 0
    warmup_days: int = 400
    unit: str = ""


class BaseMacroFactor(ABC):
    """Abstract base class for all macroeconomic factors in ``factorset``.

    Subclasses define :attr:`metadata` and implement :meth:`compute`.
    """

    metadata: FactorMetadata

    @property
    def name(self) -> str:
        return self.metadata.name

    @property
    def category(self) -> str:
        return self.metadata.category

    @property
    def release_lag_days(self) -> int:
        return self.metadata.release_lag_days

    @abstractmethod
    def compute(
        self,
        start: str | pd.Timestamp,
        end: str | pd.Timestamp | None = None,
    ) -> pd.Series:
        """Compute the raw factor values on their native observation calendar."""

    def compute_pit(
        self,
        start: str | pd.Timestamp,
        end: str | pd.Timestamp | None = None,
        *,
        apply_lag: bool = True,
        align_daily: bool = True,
        standardize: bool = False,
        zscore_window: int = 252,
        zscore_clip: float | None = 4.0,
    ) -> pd.Series:
        """Compute a point-in-time aligned factor series over ``[start, end]``.

        Automatically fetches extra warmup history prior to ``start`` so that
        year-over-year differences and rolling windows are populated from the
        beginning of the requested range.
        """
        start_ts = pd.Timestamp(start)
        end_ts = pd.Timestamp(end) if end is not None else pd.Timestamp.today().normalize()

        extra_days = self.metadata.warmup_days
        if standardize:
            # Ensure rolling z-score window has sufficient warmup observations
            extra_days = max(extra_days, int(zscore_window * 1.6) + self.release_lag_days)
        fetch_start = start_ts - pd.Timedelta(days=extra_days)

        series = self.compute(start=fetch_start, end=end_ts).dropna()
        series = series.sort_index()
        series.name = self.name

        if apply_lag and self.release_lag_days > 0:
            series = apply_release_lag(series, self.release_lag_days)

        if align_daily:
            series = align_to_business_days(series, start=fetch_start, end=end_ts, method="ffill")

        if standardize:
            series = rolling_zscore(series, window=zscore_window, clip=zscore_clip)

        series = series.loc[(series.index >= start_ts) & (series.index <= end_ts)]
        series.name = self.name
        return series
