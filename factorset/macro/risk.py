"""Cross-asset market risk and correlation regime factors from Yahoo Finance."""

from __future__ import annotations

import pandas as pd

from factorset.core.base import BaseMacroFactor, FactorMetadata
from factorset.providers.yahoo import YahooProvider


class VIXTermStructureFactor(BaseMacroFactor):
    """CBOE Volatility Term Structure Ratio (``^VIX / ^VIX3M``) from Yahoo Finance.

    Values below 1.0 indicate contango (calm markets); values above 1.0 indicate
    backwardation (acute near-term market stress).
    """

    metadata = FactorMetadata(
        name="vix_term_structure",
        category="risk",
        frequency="daily",
        description="Ratio of 30-day VIX to 3-month VIX3M (^VIX / ^VIX3M) from Yahoo Finance.",
        sources=("Yahoo:^VIX", "Yahoo:^VIX3M"),
        release_lag_days=0,
        warmup_days=30,
        unit="ratio",
    )

    def __init__(self, yahoo: YahooProvider | None = None) -> None:
        self.yahoo = yahoo or YahooProvider()

    def compute(
        self,
        start: str | pd.Timestamp,
        end: str | pd.Timestamp | None = None,
    ) -> pd.Series:
        prices = self.yahoo.get_prices(["^VIX", "^VIX3M"], start=start, end=end).dropna()
        ratio = prices["^VIX"] / prices["^VIX3M"]
        ratio.name = self.name
        return ratio.dropna()


class StockBondCorrelationFactor(BaseMacroFactor):
    """Rolling Equity-Bond Return Correlation (``SPY`` vs. ``TLT``) from Yahoo Finance.

    Positive correlation typically reflects an inflation/rate-shock regime where
    stocks and bonds sell off together; negative correlation reflects a classic
    growth-driven flight-to-safety regime.
    """

    metadata = FactorMetadata(
        name="stock_bond_correlation",
        category="risk",
        frequency="daily",
        description="Rolling correlation of daily SPY and TLT returns from Yahoo Finance.",
        sources=("Yahoo:SPY", "Yahoo:TLT"),
        release_lag_days=0,
        warmup_days=140,
        unit="corr",
    )

    def __init__(
        self,
        yahoo: YahooProvider | None = None,
        *,
        window: int = 63,
        equity_ticker: str = "SPY",
        bond_ticker: str = "TLT",
    ) -> None:
        self.yahoo = yahoo or YahooProvider()
        self.window = window
        self.equity_ticker = equity_ticker
        self.bond_ticker = bond_ticker

    def compute(
        self,
        start: str | pd.Timestamp,
        end: str | pd.Timestamp | None = None,
    ) -> pd.Series:
        rets = self.yahoo.get_returns(
            [self.equity_ticker, self.bond_ticker],
            start=start,
            end=end,
        ).dropna()
        corr = rets[self.equity_ticker].rolling(window=self.window, min_periods=self.window).corr(
            rets[self.bond_ticker]
        )
        corr.name = self.name
        return corr.dropna()


class CreditEquityRatioFactor(BaseMacroFactor):
    """High-Yield vs. Investment-Grade corporate credit ratio momentum (``HYG / LQD``)."""

    metadata = FactorMetadata(
        name="hy_ig_credit_ratio",
        category="risk",
        frequency="daily",
        description="Rolling return of HYG/LQD ratio from Yahoo Finance (high-yield vs. IG credit appetite).",
        sources=("Yahoo:HYG", "Yahoo:LQD"),
        release_lag_days=0,
        warmup_days=140,
        unit="%",
    )

    def __init__(
        self,
        yahoo: YahooProvider | None = None,
        *,
        lookback_days: int = 63,
        hy_ticker: str = "HYG",
        ig_ticker: str = "LQD",
    ) -> None:
        self.yahoo = yahoo or YahooProvider()
        self.lookback_days = lookback_days
        self.hy_ticker = hy_ticker
        self.ig_ticker = ig_ticker

    def compute(
        self,
        start: str | pd.Timestamp,
        end: str | pd.Timestamp | None = None,
    ) -> pd.Series:
        prices = self.yahoo.get_prices(
            [self.hy_ticker, self.ig_ticker],
            start=start,
            end=end,
        ).dropna()
        ratio = prices[self.hy_ticker] / prices[self.ig_ticker]
        mom = ratio.pct_change(periods=self.lookback_days) * 100.0
        mom.name = self.name
        return mom.dropna()
