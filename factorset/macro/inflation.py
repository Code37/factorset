"""Inflation macroeconomic factors from BLS and Federal Reserve (FRED)."""

from __future__ import annotations

import pandas as pd

from factorset.core.base import BaseMacroFactor, FactorMetadata
from factorset.core.transforms import annualized_change, yoy_pct
from factorset.providers.bls import BLSProvider
from factorset.providers.fred import FREDProvider
from factorset.providers.yahoo import YahooProvider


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


class CorePCEFactor(BaseMacroFactor):
    """Federal Reserve preferred Core PCE inflation from FRED (``PCEPILFE``)."""

    metadata = FactorMetadata(
        name="core_pce",
        category="inflation",
        frequency="monthly",
        description="U.S. Core PCE (ex-Food & Energy) inflation rate from FRED (PCEPILFE).",
        sources=("FRED:PCEPILFE",),
        release_lag_days=28,
        warmup_days=460,
        unit="%",
    )

    def __init__(
        self,
        fred: FREDProvider | None = None,
        *,
        mode: str = "yoy",
    ) -> None:
        self.fred = fred or FREDProvider()
        if mode not in {"yoy", "annualized_3m"}:
            raise ValueError("mode must be 'yoy' or 'annualized_3m'")
        self.mode = mode

    def compute(
        self,
        start: str | pd.Timestamp,
        end: str | pd.Timestamp | None = None,
    ) -> pd.Series:
        pce = self.fred.get_series("PCEPILFE", start=start, end=end)
        if self.mode == "yoy":
            out = yoy_pct(pce, periods=12)
        else:
            out = annualized_change(pce, periods=3, periods_per_year=12)
        out.name = self.name
        return out.dropna()


class PPIFinalDemandFactor(BaseMacroFactor):
    """U.S. Producer Price Index Final Demand inflation from BLS (``WPSFD4``)."""

    metadata = FactorMetadata(
        name="ppi_final_demand",
        category="inflation",
        frequency="monthly",
        description="U.S. Producer Price Index (PPI) Final Demand inflation from BLS (WPSFD4).",
        sources=("BLS:WPSFD4",),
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
        ppi = self.bls.get_series("WPSFD4", start=start, end=end)
        if self.mode == "yoy":
            out = yoy_pct(ppi, periods=12)
        else:
            out = annualized_change(ppi, periods=3, periods_per_year=12)
        out.name = self.name
        return out.dropna()


class OilMomentumFactor(BaseMacroFactor):
    """WTI Crude Oil price momentum from Yahoo Finance (``CL=F``)."""

    metadata = FactorMetadata(
        name="oil_momentum",
        category="inflation",
        frequency="daily",
        description="Rolling return of WTI Crude Oil futures (CL=F) from Yahoo Finance.",
        sources=("Yahoo:CL=F",),
        release_lag_days=0,
        warmup_days=140,
        unit="%",
    )

    def __init__(
        self,
        yahoo: YahooProvider | None = None,
        *,
        ticker: str = "CL=F",
        lookback_days: int = 63,
    ) -> None:
        self.yahoo = yahoo or YahooProvider()
        self.ticker = ticker
        self.lookback_days = lookback_days

    def compute(
        self,
        start: str | pd.Timestamp,
        end: str | pd.Timestamp | None = None,
    ) -> pd.Series:
        oil = self.yahoo.get_series(self.ticker, start=start, end=end)
        mom = oil.pct_change(periods=self.lookback_days) * 100.0
        mom.name = self.name
        return mom.dropna()
