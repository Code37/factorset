"""Inflation macroeconomic factors from BLS and Federal Reserve (FRED)."""

from __future__ import annotations

import pandas as pd

from factorset.core.base import BaseMacroFactor, FactorMetadata
from factorset.core.transforms import annualized_change, yoy_pct
from factorset.providers.bls import BLSProvider
from factorset.providers.fred import FREDProvider


class HeadlineCPIFactor(BaseMacroFactor):
    """U.S. Headline CPI inflation from BLS (``CUSR0000SA0``)."""

    metadata = FactorMetadata(
        name="headline_cpi",
        category="inflation",
        frequency="monthly",
        description="U.S. Headline CPI-U inflation rate from BLS (CUSR0000SA0).",
        sources=("BLS:CUSR0000SA0",),
        release_lag_days=14,
        warmup_days=450,
        unit="%",
    )

    def __init__(
        self,
        bls: BLSProvider | None = None,
        *,
        mode: str = "yoy",
    ) -> None:
        self.bls = bls or BLSProvider()
        if mode not in {"yoy", "annualized_3m"}:
            raise ValueError("mode must be 'yoy' or 'annualized_3m'")
        self.mode = mode

    def compute(
        self,
        start: str | pd.Timestamp,
        end: str | pd.Timestamp | None = None,
    ) -> pd.Series:
        cpi = self.bls.get_series("CUSR0000SA0", start=start, end=end)
        if self.mode == "yoy":
            out = yoy_pct(cpi, periods=12)
        else:
            out = annualized_change(cpi, periods=3, periods_per_year=12)
        out.name = self.name
        return out.dropna()


class CoreCPIFactor(BaseMacroFactor):
    """U.S. Core CPI (ex-Food & Energy) inflation from BLS (``CUSR0000SA0L1E``)."""

    metadata = FactorMetadata(
        name="core_cpi",
        category="inflation",
        frequency="monthly",
        description="U.S. Core CPI-U (less food and energy) inflation rate from BLS (CUSR0000SA0L1E).",
        sources=("BLS:CUSR0000SA0L1E",),
        release_lag_days=14,
        warmup_days=450,
        unit="%",
    )

    def __init__(
        self,
        bls: BLSProvider | None = None,
        *,
        mode: str = "yoy",
    ) -> None:
        self.bls = bls or BLSProvider()
        if mode not in {"yoy", "annualized_3m"}:
            raise ValueError("mode must be 'yoy' or 'annualized_3m'")
        self.mode = mode

    def compute(
        self,
        start: str | pd.Timestamp,
        end: str | pd.Timestamp | None = None,
    ) -> pd.Series:
        core_cpi = self.bls.get_series("CUSR0000SA0L1E", start=start, end=end)
        if self.mode == "yoy":
            out = yoy_pct(core_cpi, periods=12)
        else:
            out = annualized_change(core_cpi, periods=3, periods_per_year=12)
        out.name = self.name
        return out.dropna()


class WageInflationFactor(BaseMacroFactor):
    """U.S. Average Hourly Earnings YoY wage inflation from BLS (``CES0500000003``)."""

    metadata = FactorMetadata(
        name="wage_inflation",
        category="inflation",
        frequency="monthly",
        description="U.S. Average Hourly Earnings YoY growth from BLS (CES0500000003).",
        sources=("BLS:CES0500000003",),
        release_lag_days=7,
        warmup_days=450,
        unit="%",
    )

    def __init__(self, bls: BLSProvider | None = None) -> None:
        self.bls = bls or BLSProvider()

    def compute(
        self,
        start: str | pd.Timestamp,
        end: str | pd.Timestamp | None = None,
    ) -> pd.Series:
        wages = self.bls.get_series("CES0500000003", start=start, end=end)
        out = yoy_pct(wages, periods=12)
        out.name = self.name
        return out.dropna()


class BreakevenInflationFactor(BaseMacroFactor):
    """Market-implied 10-Year Breakeven Inflation Rate from FRED (``T10YIE``)."""

    metadata = FactorMetadata(
        name="breakeven_inflation",
        category="inflation",
        frequency="daily",
        description="10-Year Breakeven Inflation Rate from FRED (T10YIE).",
        sources=("FRED:T10YIE",),
        release_lag_days=0,
        warmup_days=30,
        unit="%",
    )

    def __init__(
        self,
        fred: FREDProvider | None = None,
        *,
        series_id: str = "T10YIE",
    ) -> None:
        self.fred = fred or FREDProvider()
        self.series_id = series_id.upper()

    def compute(
        self,
        start: str | pd.Timestamp,
        end: str | pd.Timestamp | None = None,
    ) -> pd.Series:
        be = self.fred.get_series(self.series_id, start=start, end=end)
        be.name = self.name
        return be.dropna()
