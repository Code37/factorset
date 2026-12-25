"""Federal Reserve Economic Data (FRED) provider.

Supports two modes seamlessly:
1. Official FRED JSON API when ``api_key`` or ``FRED_API_KEY`` env var is provided.
2. Public FRED CSV endpoint (zero API key required) as the out-of-the-box default.
"""

from __future__ import annotations

import io
import os
from collections.abc import Sequence
from pathlib import Path

import pandas as pd
import requests

from factorset.providers.base import BaseProvider, ProviderError

FRED_CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"
FRED_API_URL = "https://api.stlouisfed.org/fred/series/observations"

FRED_SERIES: dict[str, str] = {
    "FEDFUNDS": "Federal Funds Effective Rate (Monthly, %)",
    "EFFR": "Effective Federal Funds Rate (Daily, %)",
    "DGS3MO": "3-Month US Treasury Constant Maturity Rate (%)",
    "DGS2": "2-Year US Treasury Constant Maturity Rate (%)",
    "DGS10": "10-Year US Treasury Constant Maturity Rate (%)",
    "T10Y2Y": "10-Year Minus 2-Year Treasury Yield Spread (%)",
    "T10Y3M": "10-Year Minus 3-Month Treasury Yield Spread (%)",
    "DFII10": "10-Year Treasury Inflation-Indexed (TIPS) Real Yield (%)",
    "T10YIE": "10-Year Breakeven Inflation Rate (%)",
    "BAMLH0A0HYM2": "ICE BofA US High Yield Option-Adjusted Spread (%)",
    "BAMLC0A0CM": "ICE BofA US Corporate IG Option-Adjusted Spread (%)",
    "WALCL": "Federal Reserve Total Assets (Weekly, Millions USD)",
    "WTREGEN": "Treasury General Account / TGA (Weekly, Millions USD)",
    "RRPONTSYD": "Overnight Reverse Repurchase Agreements / ON RRP (Daily, Billions USD)",
    "M2SL": "M2 Money Stock (Monthly, Billions USD)",
    "NFCI": "Chicago Fed National Financial Conditions Index (Weekly)",
    "INDPRO": "Industrial Production Total Index (Monthly)",
    "ICSA": "Initial Jobless Claims (Weekly, Seasonally Adjusted)",
    "UNRATE": "Unemployment Rate (Monthly, %)",
    "PAYEMS": "All Employees, Total Nonfarm (Monthly, Thousands)",
    "CPIAUCSL": "Consumer Price Index for All Urban Consumers (Monthly)",
    "CPILFESL": "Core CPI Less Food and Energy (Monthly)",
    "PCEPILFE": "Personal Consumption Expenditures Excluding Food and Energy / Core PCE (Monthly)",
}


class FREDProvider(BaseProvider):
    """Fetch Federal Reserve macroeconomic series from FRED."""

    def __init__(
        self,
        api_key: str | None = None,
        *,
        cache_dir: str | Path | None = None,
        cache_ttl_hours: float = 12.0,
        timeout: float = 30.0,
        session: requests.Session | None = None,
    ) -> None:
        super().__init__(
            cache_dir=cache_dir,
            cache_ttl_hours=cache_ttl_hours,
            timeout=timeout,
            session=session,
        )
        self.api_key = api_key if api_key is not None else os.environ.get("FRED_API_KEY")

    def get_series(
        self,
        series_id: str,
        start: str | pd.Timestamp | None = None,
        end: str | pd.Timestamp | None = None,
    ) -> pd.Series:
        """Fetch a single FRED series as a clean ``pd.Series`` with a ``DatetimeIndex``."""
        series_id = series_id.strip().upper()
        start_str = pd.Timestamp(start).strftime("%Y-%m-%d") if start is not None else None
        end_str = pd.Timestamp(end).strftime("%Y-%m-%d") if end is not None else None

        cache_key = f"{series_id}|{start_str}|{end_str}"
        cached = self._read_cache("fred", cache_key)
        if cached is not None and series_id in cached.columns:
            s = pd.to_numeric(cached[series_id], errors="coerce").dropna()
            s.name = series_id
            return s

        if self.api_key:
            series = self._fetch_via_api(series_id, start_str, end_str)
        else:
            series = self._fetch_via_csv(series_id, start_str, end_str)

        series = series.sort_index()
        series = series[~series.index.duplicated(keep="last")]
        if start is not None:
            series = series.loc[series.index >= pd.Timestamp(start)]
        if end is not None:
            series = series.loc[series.index <= pd.Timestamp(end)]
        series.name = series_id

        self._write_cache("fred", cache_key, series.to_frame())
        return series

    def get_many(
        self,
        series_ids: Sequence[str],
        start: str | pd.Timestamp | None = None,
        end: str | pd.Timestamp | None = None,
        *,
        ffill: bool = False,
    ) -> pd.DataFrame:
        """Fetch multiple FRED series and combine them into a single ``DataFrame``."""
        frames = [self.get_series(sid, start=start, end=end) for sid in series_ids]
        df = pd.concat(frames, axis=1, sort=True)
        if ffill:
            df = df.ffill()
        return df

    def _fetch_via_csv(
        self,
        series_id: str,
        start_str: str | None,
        end_str: str | None,
    ) -> pd.Series:
        params: dict[str, str] = {"id": series_id}
        if start_str:
            params["cosd"] = start_str
        if end_str:
            params["coed"] = end_str
        try:
            resp = self.session.get(FRED_CSV_URL, params=params, timeout=self.timeout)
            resp.raise_for_status()
        except requests.RequestException as exc:
            raise ProviderError(f"FRED CSV request failed for {series_id}: {exc}") from exc

        try:
            df = pd.read_csv(io.StringIO(resp.text))
        except Exception as exc:
            raise ProviderError(f"Failed to parse FRED CSV for {series_id}: {exc}") from exc

        if df.shape[1] < 2:
            raise ProviderError(f"Unexpected FRED CSV format for {series_id}")

        date_col, val_col = df.columns[0], df.columns[1]
        dates = pd.to_datetime(df[date_col], errors="coerce")
        values = pd.to_numeric(df[val_col].replace(".", pd.NA), errors="coerce")
        series = pd.Series(values.to_numpy(), index=dates, name=series_id).dropna()
        if series.empty:
            raise ProviderError(f"FRED returned no valid observations for {series_id}")
        return series

    def _fetch_via_api(
        self,
        series_id: str,
        start_str: str | None,
        end_str: str | None,
    ) -> pd.Series:
        params: dict[str, str] = {
            "series_id": series_id,
            "api_key": self.api_key or "",
            "file_type": "json",
        }
        if start_str:
            params["observation_start"] = start_str
        if end_str:
            params["observation_end"] = end_str
        try:
            resp = self.session.get(FRED_API_URL, params=params, timeout=self.timeout)
            resp.raise_for_status()
            payload = resp.json()
        except (requests.RequestException, ValueError) as exc:
            raise ProviderError(f"FRED API request failed for {series_id}: {exc}") from exc

        observations = payload.get("observations")
        if not observations:
            raise ProviderError(f"FRED API returned no observations for {series_id}: {payload}")

        dates = pd.to_datetime([row["date"] for row in observations], errors="coerce")
        values = pd.to_numeric(
            [None if row.get("value") == "." else row.get("value") for row in observations],
            errors="coerce",
        )
        series = pd.Series(values, index=dates, name=series_id).dropna()
        if series.empty:
            raise ProviderError(f"FRED API returned only missing observations for {series_id}")
        return series
