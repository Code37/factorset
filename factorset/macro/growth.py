"""Economic growth and business-cycle macroeconomic factors."""

from __future__ import annotations

import pandas as pd

from factorset.core.base import BaseMacroFactor, FactorMetadata
from factorset.core.transforms import annualized_change, yoy_pct
from factorset.providers.bls import BLSProvider
from factorset.providers.fred import FREDProvider
from factorset.providers.yahoo import YahooProvider


class PayrollsMomentumFactor(BaseMacroFactor):
    """U.S. Nonfarm Payrolls growth / momentum from BLS (``CES0000000001``)."""

    metadata = FactorMetadata(
        name="payrolls_momentum",
        category="growth",
        frequency="monthly",
        description="U.S. Total Nonfarm Payrolls growth (BLS CES0000000001).",
        sources=("BLS:CES0000000001",),
        release_lag_days=7,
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
        if mode not in {"yoy", "annualized_3m", "acceleration"}:
            raise ValueError("mode must be 'yoy', 'annualized_3m', or 'acceleration'")
        self.mode = mode

    def compute(
        self,
        start: str | pd.Timestamp,
        end: str | pd.Timestamp | None = None,
    ) -> pd.Series:
        payrolls = self.bls.get_series("CES0000000001", start=start, end=end)
        if self.mode == "yoy":
            out = yoy_pct(payrolls, periods=12)
        elif self.mode == "annualized_3m":
            out = annualized_change(payrolls, periods=3, periods_per_year=12)
        else:
            out = annualized_change(payrolls, periods=3, periods_per_year=12) - yoy_pct(
                payrolls, periods=12
            )
        out.name = self.name
        return out.dropna()


class SahmRuleFactor(BaseMacroFactor):
    """Sahm Rule recession indicator computed from BLS Unemployment Rate (``LNS14000000``).

    Defined as the 3-month moving average of the U-3 unemployment rate minus
    its minimum over the prior 12 months. Readings at or above 0.50 percentage
    points have historically coincided with the onset of U.S. recessions.
    """

    metadata = FactorMetadata(
        name="sahm_rule",
        category="growth",
        frequency="monthly",
        description="Sahm Rule recession indicator from BLS unemployment rate (LNS14000000).",
        sources=("BLS:LNS14000000",),
        release_lag_days=7,
        warmup_days=500,
        unit="pp",
    )

    def __init__(self, bls: BLSProvider | None = None) -> None:
        self.bls = bls or BLSProvider()

    def compute(
        self,
        start: str | pd.Timestamp,
        end: str | pd.Timestamp | None = None,
    ) -> pd.Series:
        unrate = self.bls.get_series("LNS14000000", start=start, end=end)
        ma3 = unrate.rolling(window=3, min_periods=3).mean()
        prior_min = ma3.rolling(window=12, min_periods=12).min()
        sahm = ma3 - prior_min
        sahm.name = self.name
        return sahm.dropna()


class YieldCurveSlopeFactor(BaseMacroFactor):
    """U.S. Treasury yield curve slope from FRED (``T10Y2Y`` or ``T10Y3M``)."""

    metadata = FactorMetadata(
        name="yield_curve_slope",
        category="growth",
        frequency="daily",
        description="U.S. Treasury 10Y-2Y (or 10Y-3M) yield curve spread from FRED.",
        sources=("FRED:T10Y2Y",),
        release_lag_days=0,
        warmup_days=30,
        unit="%",
    )

    def __init__(
        self,
        fred: FREDProvider | None = None,
        *,
        series_id: str = "T10Y2Y",
    ) -> None:
        self.fred = fred or FREDProvider()
        self.series_id = series_id.upper()

    def compute(
        self,
        start: str | pd.Timestamp,
        end: str | pd.Timestamp | None = None,
    ) -> pd.Series:
        slope = self.fred.get_series(self.series_id, start=start, end=end)
        slope.name = self.name
        return slope.dropna()


class CyclicalDefensiveRatioFactor(BaseMacroFactor):
    """Market-implied growth momentum via Consumer Discretionary vs. Staples (``XLY / XLP``)."""

    metadata = FactorMetadata(
        name="cyclical_defensive_ratio",
        category="growth",
        frequency="daily",
        description="Rolling return of XLY/XLP ratio from Yahoo Finance (cyclical vs. defensive equities).",
        sources=("Yahoo:XLY", "Yahoo:XLP"),
        release_lag_days=0,
        warmup_days=140,
        unit="%",
    )

    def __init__(
        self,
        yahoo: YahooProvider | None = None,
        *,
        lookback_days: int = 63,
        cyclical_ticker: str = "XLY",
        defensive_ticker: str = "XLP",
    ) -> None:
        self.yahoo = yahoo or YahooProvider()
        self.lookback_days = lookback_days
        self.cyclical_ticker = cyclical_ticker
        self.defensive_ticker = defensive_ticker

    def compute(
        self,
        start: str | pd.Timestamp,
        end: str | pd.Timestamp | None = None,
    ) -> pd.Series:
        prices = self.yahoo.get_prices(
            [self.cyclical_ticker, self.defensive_ticker],
            start=start,
            end=end,
        ).dropna()
        ratio = prices[self.cyclical_ticker] / prices[self.defensive_ticker]
        mom = ratio.pct_change(periods=self.lookback_days) * 100.0
        mom.name = self.name
        return mom.dropna()


class CopperGoldRatioFactor(BaseMacroFactor):
    """Market-implied global growth proxy via Copper/Gold futures ratio (``HG=F / GC=F``)."""

    metadata = FactorMetadata(
        name="copper_gold_ratio",
        category="growth",
        frequency="daily",
        description="Rolling return of Copper/Gold ratio (HG=F / GC=F) from Yahoo Finance.",
        sources=("Yahoo:HG=F", "Yahoo:GC=F"),
        release_lag_days=0,
        warmup_days=140,
        unit="%",
    )

    def __init__(
        self,
        yahoo: YahooProvider | None = None,
        *,
        lookback_days: int = 63,
        copper_ticker: str = "HG=F",
        gold_ticker: str = "GC=F",
    ) -> None:
        self.yahoo = yahoo or YahooProvider()
        self.lookback_days = lookback_days
        self.copper_ticker = copper_ticker
        self.gold_ticker = gold_ticker

    def compute(
        self,
        start: str | pd.Timestamp,
        end: str | pd.Timestamp | None = None,
    ) -> pd.Series:
        prices = self.yahoo.get_prices(
            [self.copper_ticker, self.gold_ticker],
            start=start,
            end=end,
        ).dropna()
        ratio = prices[self.copper_ticker] / prices[self.gold_ticker]
        mom = ratio.pct_change(periods=self.lookback_days) * 100.0
        mom.name = self.name
        return mom.dropna()


class IndustrialProductionFactor(BaseMacroFactor):
    """U.S. Industrial Production growth from FRED (``INDPRO``)."""

    metadata = FactorMetadata(
        name="industrial_production",
        category="growth",
        frequency="monthly",
        description="U.S. Industrial Production Index YoY or 3M annualized growth (FRED INDPRO).",
        sources=("FRED:INDPRO",),
        release_lag_days=16,
        warmup_days=450,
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
        indpro = self.fred.get_series("INDPRO", start=start, end=end)
        if self.mode == "yoy":
            out = yoy_pct(indpro, periods=12)
        else:
            out = annualized_change(indpro, periods=3, periods_per_year=12)
        out.name = self.name
        return out.dropna()


class InitialClaimsMomentumFactor(BaseMacroFactor):
    """U.S. Initial Jobless Claims 4-week moving average YoY change from FRED (``ICSA``).

    Higher values indicate rising layoffs and softening labor-market growth.
    """

    metadata = FactorMetadata(
        name="initial_claims_momentum",
        category="growth",
        frequency="weekly",
        description="4-week moving average YoY % change in U.S. Initial Jobless Claims (FRED ICSA).",
        sources=("FRED:ICSA",),
        release_lag_days=5,
        warmup_days=430,
        unit="%",
    )

    def __init__(
        self,
        fred: FREDProvider | None = None,
        *,
        smoothing_weeks: int = 4,
    ) -> None:
        self.fred = fred or FREDProvider()
        self.smoothing_weeks = smoothing_weeks

    def compute(
        self,
        start: str | pd.Timestamp,
        end: str | pd.Timestamp | None = None,
    ) -> pd.Series:
        claims = self.fred.get_series("ICSA", start=start, end=end)
        smoothed = claims.rolling(window=self.smoothing_weeks, min_periods=self.smoothing_weeks).mean()
        out = yoy_pct(smoothed, periods=52)
        out.name = self.name
        return out.dropna()


class SmallLargeCapRatioFactor(BaseMacroFactor):
    """Domestic cyclical equity breadth via Russell 2000 vs. S&P 500 (``IWM / SPY``)."""

    metadata = FactorMetadata(
        name="small_large_cap_ratio",
        category="growth",
        frequency="daily",
        description="Rolling return of IWM/SPY ratio from Yahoo Finance (small-cap vs. large-cap breadth).",
        sources=("Yahoo:IWM", "Yahoo:SPY"),
        release_lag_days=0,
        warmup_days=140,
        unit="%",
    )

    def __init__(
        self,
        yahoo: YahooProvider | None = None,
        *,
        lookback_days: int = 63,
        small_ticker: str = "IWM",
        large_ticker: str = "SPY",
    ) -> None:
        self.yahoo = yahoo or YahooProvider()
        self.lookback_days = lookback_days
        self.small_ticker = small_ticker
        self.large_ticker = large_ticker

    def compute(
        self,
        start: str | pd.Timestamp,
        end: str | pd.Timestamp | None = None,
    ) -> pd.Series:
        prices = self.yahoo.get_prices(
            [self.small_ticker, self.large_ticker],
            start=start,
            end=end,
        ).dropna()
        ratio = prices[self.small_ticker] / prices[self.large_ticker]
        mom = ratio.pct_change(periods=self.lookback_days) * 100.0
        mom.name = self.name
        return mom.dropna()
