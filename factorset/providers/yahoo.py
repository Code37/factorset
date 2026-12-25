"""Yahoo Finance market data provider built on ``yfinance``."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd
import yfinance as yf

from factorset.providers.base import BaseProvider, ProviderError

YAHOO_TICKERS: dict[str, str] = {
    "SPY": "SPDR S&P 500 ETF Trust",
    "QQQ": "Invesco QQQ Trust (Nasdaq-100)",
    "IWM": "iShares Russell 2000 ETF",
    "TLT": "iShares 20+ Year Treasury Bond ETF",
    "IEF": "iShares 7-10 Year Treasury Bond ETF",
    "SHY": "iShares 1-3 Year Treasury Bond ETF",
    "TIP": "iShares TIPS Bond ETF",
    "HYG": "iShares iBoxx $ High Yield Corporate Bond ETF",
    "LQD": "iShares iBoxx $ Investment Grade Corporate Bond ETF",
    "GLD": "SPDR Gold Shares",
    "USO": "United States Oil Fund",
    "XLY": "Consumer Discretionary Select Sector SPDR",
    "XLP": "Consumer Staples Select Sector SPDR",
    "HG=F": "COMEX Copper Futures",
    "GC=F": "COMEX Gold Futures",
    "CL=F": "NYMEX WTI Crude Oil Futures",
    "^VIX": "CBOE Volatility Index (30-Day)",
    "^VIX3M": "CBOE 3-Month Volatility Index",
    "^TNX": "CBOE 10-Year US Treasury Yield Index",
    "DX-Y.NYB": "ICE US Dollar Index (DXY)",
    "UUP": "Invesco DB US Dollar Index Bullish Fund",
}


class YahooProvider(BaseProvider):
    """Fetch global market prices, ETFs, futures, FX, and volatility from Yahoo Finance."""

    def get_prices(
        self,
        tickers: str | Sequence[str],
        start: str | pd.Timestamp,
        end: str | pd.Timestamp | None = None,
        *,
        field: str = "Close",
        auto_adjust: bool = True,
        interval: str = "1d",
    ) -> pd.DataFrame:
        """Download price series for one or more Yahoo Finance tickers.

        Returns a ``DataFrame`` with a timezone-naive ``DatetimeIndex`` and one
        column per ticker.
        """
        ticker_list = [tickers] if isinstance(tickers, str) else list(tickers)
        if not ticker_list:
            raise ValueError("tickers must be a non-empty ticker string or sequence")

        start_str = pd.Timestamp(start).strftime("%Y-%m-%d")
        end_str = (
            (pd.Timestamp(end) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
            if end is not None
            else None
        )
        cache_key = f"{','.join(sorted(ticker_list))}|{start_str}|{end_str}|{field}|{auto_adjust}|{interval}"
        cached = self._read_cache("yahoo", cache_key)
        if cached is not None:
            return cached.reindex(columns=ticker_list)

        try:
            raw = yf.download(
                tickers=ticker_list,
                start=start_str,
                end=end_str,
                interval=interval,
                auto_adjust=auto_adjust,
                progress=False,
                threads=False,
            )
        except Exception as exc:
            raise ProviderError(f"Yahoo Finance download failed for {ticker_list}: {exc}") from exc

        if raw is None or raw.empty:
            raise ProviderError(f"Yahoo Finance returned empty data for {ticker_list}")

        prices = self._extract_field(raw, ticker_list, field)
        prices.index = pd.to_datetime(prices.index)
        if prices.index.tz is not None:
            prices.index = prices.index.tz_localize(None)
        prices = prices.sort_index()
        prices = prices.apply(pd.to_numeric, errors="coerce")

        if end is not None:
            prices = prices.loc[prices.index <= pd.Timestamp(end)]

        self._write_cache("yahoo", cache_key, prices)
        return prices

    def get_series(
        self,
        ticker: str,
        start: str | pd.Timestamp,
        end: str | pd.Timestamp | None = None,
        *,
        field: str = "Close",
        auto_adjust: bool = True,
        interval: str = "1d",
    ) -> pd.Series:
        """Fetch a single ticker as a named ``pd.Series``."""
        df = self.get_prices(
            [ticker],
            start=start,
            end=end,
            field=field,
            auto_adjust=auto_adjust,
            interval=interval,
        )
        series = df[ticker].dropna()
        series.name = ticker
        return series

    def get_returns(
        self,
        tickers: str | Sequence[str],
        start: str | pd.Timestamp,
        end: str | pd.Timestamp | None = None,
        *,
        log: bool = False,
    ) -> pd.DataFrame:
        """Compute daily simple or log returns for one or more Yahoo Finance tickers."""
        prices = self.get_prices(tickers, start=start, end=end, auto_adjust=True)
        if log:
            return np.log(prices / prices.shift(1)).dropna(how="all")
        return prices.pct_change().dropna(how="all")

    @staticmethod
    def _extract_field(
        raw: pd.DataFrame,
        ticker_list: list[str],
        field: str,
    ) -> pd.DataFrame:
        if isinstance(raw.columns, pd.MultiIndex):
            lvl0 = raw.columns.get_level_values(0)
            lvl1 = raw.columns.get_level_values(1)
            if field in lvl0:
                df = raw[field]
            elif field in lvl1:
                df = raw.xs(field, axis=1, level=1)
            elif "Adj Close" in lvl0:
                df = raw["Adj Close"]
            else:
                raise ProviderError(f"Field {field!r} not found in Yahoo response columns")
            if isinstance(df, pd.Series):
                df = df.to_frame(name=ticker_list[0])
            return df.reindex(columns=ticker_list)

        # Single-level columns (older yfinance or single ticker)
        col = field if field in raw.columns else ("Adj Close" if "Adj Close" in raw.columns else None)
        if col is None:
            raise ProviderError(f"Field {field!r} not found in Yahoo response columns: {list(raw.columns)}")
        return pd.DataFrame({ticker_list[0]: raw[col]}, index=raw.index)
