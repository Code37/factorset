"""Liquidity, monetary policy, and credit macroeconomic factors."""

from __future__ import annotations

import pandas as pd

from factorset.core.base import BaseMacroFactor, FactorMetadata
from factorset.core.transforms import align_to_business_days
from factorset.providers.fred import FREDProvider
from factorset.providers.yahoo import YahooProvider


class FedNetLiquidityFactor(BaseMacroFactor):
    """Federal Reserve Net Liquidity (``WALCL - TGA - ON RRP``) from FRED.

    Unit normalization is handled explicitly:
    - ``WALCL`` (Fed Total Assets): Millions of USD -> converted to Billions USD
    - ``WTREGEN`` (Treasury General Account): Millions of USD -> converted to Billions USD
    - ``RRPONTSYD`` (Overnight Reverse Repo): Billions of USD
    """

    metadata = FactorMetadata(
        name="fed_net_liquidity",
        category="liquidity",
        frequency="daily",
        description="Federal Reserve Net Liquidity (WALCL - TGA - RRP) YoY % change or level.",
        sources=("FRED:WALCL", "FRED:WTREGEN", "FRED:RRPONTSYD"),
        release_lag_days=2,
        warmup_days=420,
        unit="%",
    )

    def __init__(
        self,
        fred: FREDProvider | None = None,
        *,
        mode: str = "yoy",
    ) -> None:
        self.fred = fred or FREDProvider()
        if mode not in {"yoy", "level", "change_13w"}:
            raise ValueError("mode must be 'yoy', 'level', or 'change_13w'")
        self.mode = mode

    def compute(
        self,
        start: str | pd.Timestamp,
        end: str | pd.Timestamp | None = None,
    ) -> pd.Series:
        df = self.fred.get_many(["WALCL", "WTREGEN", "RRPONTSYD"], start=start, end=end)
        daily = align_to_business_days(df, method="ffill").dropna()
        # Normalize all three series to Billions of USD
        net_liq_bn = (daily["WALCL"] / 1000.0) - (daily["WTREGEN"] / 1000.0) - daily["RRPONTSYD"]

        if self.mode == "level":
            out = net_liq_bn
        elif self.mode == "change_13w":
            out = net_liq_bn.diff(periods=65)
        else:
            out = net_liq_bn.pct_change(periods=252) * 100.0

        out.name = self.name
        return out.dropna()


class RealRateFactor(BaseMacroFactor):
    """U.S. 10-Year TIPS Real Yield from FRED (``DFII10``)."""

    metadata = FactorMetadata(
        name="real_rate_10y",
        category="liquidity",
        frequency="daily",
        description="10-Year US Treasury Inflation-Indexed (TIPS) Real Yield from FRED (DFII10).",
        sources=("FRED:DFII10",),
        release_lag_days=0,
        warmup_days=30,
        unit="%",
    )

    def __init__(
        self,
        fred: FREDProvider | None = None,
        *,
        series_id: str = "DFII10",
    ) -> None:
        self.fred = fred or FREDProvider()
        self.series_id = series_id.upper()

    def compute(
        self,
        start: str | pd.Timestamp,
        end: str | pd.Timestamp | None = None,
    ) -> pd.Series:
        real_rate = self.fred.get_series(self.series_id, start=start, end=end)
        real_rate.name = self.name
        return real_rate.dropna()


class CreditSpreadFactor(BaseMacroFactor):
    """U.S. High Yield Option-Adjusted Credit Spread from FRED (``BAMLH0A0HYM2``)."""

    metadata = FactorMetadata(
        name="hy_credit_spread",
        category="liquidity",
        frequency="daily",
        description="ICE BofA US High Yield Option-Adjusted Spread from FRED (BAMLH0A0HYM2).",
        sources=("FRED:BAMLH0A0HYM2",),
        release_lag_days=1,
        warmup_days=30,
        unit="%",
    )

    def __init__(
        self,
        fred: FREDProvider | None = None,
        *,
        series_id: str = "BAMLH0A0HYM2",
    ) -> None:
        self.fred = fred or FREDProvider()
        self.series_id = series_id.upper()

    def compute(
        self,
        start: str | pd.Timestamp,
        end: str | pd.Timestamp | None = None,
    ) -> pd.Series:
        oas = self.fred.get_series(self.series_id, start=start, end=end)
        oas.name = self.name
        return oas.dropna()


class DollarMomentumFactor(BaseMacroFactor):
    """U.S. Dollar Index momentum from Yahoo Finance (``DX-Y.NYB``)."""

    metadata = FactorMetadata(
        name="dollar_momentum",
        category="liquidity",
        frequency="daily",
        description="Rolling return of the US Dollar Index (DX-Y.NYB) from Yahoo Finance.",
        sources=("Yahoo:DX-Y.NYB",),
        release_lag_days=0,
        warmup_days=140,
        unit="%",
    )

    def __init__(
        self,
        yahoo: YahooProvider | None = None,
        *,
        ticker: str = "DX-Y.NYB",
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
        dxy = self.yahoo.get_series(self.ticker, start=start, end=end)
        mom = dxy.pct_change(periods=self.lookback_days) * 100.0
        mom.name = self.name
        return mom.dropna()
