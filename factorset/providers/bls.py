"""U.S. Bureau of Labor Statistics (BLS) Public Data API provider.

Automatically uses:

- BLS Public Data API v2 when ``api_key`` or ``BLS_API_KEY`` env var is set
  (up to 20 years per request, 50 series per request, 500 requests/day).
- BLS Public Data API v1 when no API key is configured
  (up to 10 years per request, 25 series per request, 25 requests/day).

Long date spans are transparently chunked across API window limits.
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path

import pandas as pd
import requests

from factorset.providers.base import BaseProvider, ProviderError

BLS_API_V1_URL = "https://api.bls.gov/publicAPI/v1/timeseries/data/"
BLS_API_V2_URL = "https://api.bls.gov/publicAPI/v2/timeseries/data/"

BLS_SERIES: dict[str, str] = {
    "CUSR0000SA0": "CPI-U All Items, Seasonally Adjusted (1982-84=100)",
    "CUSR0000SA0L1E": "Core CPI-U Less Food and Energy, Seasonally Adjusted",
    "WPSFD4": "Producer Price Index (PPI) Final Demand, Seasonally Adjusted",
    "CES0000000001": "Total Nonfarm Payrolls (Thousands, Seasonally Adjusted)",
    "LNS14000000": "Civilian Unemployment Rate U-3 (%, Seasonally Adjusted)",
    "CES0500000003": "Average Hourly Earnings of All Private Employees ($/hr, SA)",
    "LNS11300000": "Civilian Labor Force Participation Rate (%, SA)",
}


class BLSProvider(BaseProvider):
    """Fetch official U.S. inflation and labor market data from the BLS API."""

    def __init__(
        self,
        api_key: str | None = None,
        *,
        cache_dir: str | Path | None = None,
        cache_ttl_hours: float = 24.0,
        timeout: float = 30.0,
        session: requests.Session | None = None,
    ) -> None:
        super().__init__(
            cache_dir=cache_dir,
            cache_ttl_hours=cache_ttl_hours,
            timeout=timeout,
            session=session,
        )
        self.api_key = api_key if api_key is not None else os.environ.get("BLS_API_KEY")

    @property
    def api_url(self) -> str:
        return BLS_API_V2_URL if self.api_key else BLS_API_V1_URL

    @property
    def max_years_per_request(self) -> int:
        return 20 if self.api_key else 10

    @property
    def max_series_per_request(self) -> int:
        return 50 if self.api_key else 25

    def get_many(
        self,
        series_ids: Sequence[str],
        start: str | pd.Timestamp,
        end: str | pd.Timestamp | None = None,
    ) -> pd.DataFrame:
        """Fetch one or more BLS series over ``[start, end]`` as a month-end ``DataFrame``."""
        ids = [s.strip().upper() for s in series_ids]
        if not ids:
            raise ValueError("series_ids must be non-empty")

        start_ts = pd.Timestamp(start)
        end_ts = pd.Timestamp(end) if end is not None else pd.Timestamp.today().normalize()
        start_year = start_ts.year
        end_year = end_ts.year

        cache_key = f"{','.join(sorted(ids))}|{start_year}|{end_year}"
        cached = self._read_cache("bls", cache_key)
        if cached is not None:
            df = cached.reindex(columns=ids)
            return df.loc[(df.index >= start_ts) & (df.index <= end_ts)]

        collected: dict[str, dict[pd.Timestamp, float]] = {sid: {} for sid in ids}

        # Batch series and year windows to respect BLS API v1/v2 limits
        for i in range(0, len(ids), self.max_series_per_request):
            batch_ids = ids[i : i + self.max_series_per_request]
            for win_start, win_end in self._year_chunks(start_year, end_year):
                payload = self._post_request(batch_ids, win_start, win_end)
                for item in payload.get("Results", {}).get("series", []):
                    sid = item.get("seriesID", "").upper()
                    if sid not in collected:
                        continue
                    for obs in item.get("data", []):
                        dt = self._parse_period(obs.get("year"), obs.get("period"))
                        if dt is None:
                            continue
                        try:
                            val = float(obs["value"])
                        except (KeyError, TypeError, ValueError):
                            continue
                        collected[sid][dt] = val

        series_map = {
            sid: pd.Series(vals, name=sid, dtype="float64").sort_index()
            for sid, vals in collected.items()
        }
        df = pd.concat(series_map.values(), axis=1, sort=True)
        df = df.reindex(columns=ids)
        if df.dropna(how="all").empty:
            raise ProviderError(f"BLS API returned no valid data for {ids} ({start_year}-{end_year})")

        self._write_cache("bls", cache_key, df)
        return df.loc[(df.index >= start_ts) & (df.index <= end_ts)]

    def get_series(
        self,
        series_id: str,
        start: str | pd.Timestamp,
        end: str | pd.Timestamp | None = None,
    ) -> pd.Series:
        """Fetch a single BLS series as a named ``pd.Series``."""
        sid = series_id.strip().upper()
        df = self.get_many([sid], start=start, end=end)
        series = df[sid].dropna()
        series.name = sid
        return series

    def _year_chunks(self, start_year: int, end_year: int) -> list[tuple[int, int]]:
        step = self.max_years_per_request
        chunks: list[tuple[int, int]] = []
        cur = start_year
        while cur <= end_year:
            nxt = min(cur + step - 1, end_year)
            chunks.append((cur, nxt))
            cur = nxt + 1
        return chunks

    def _post_request(
        self,
        series_ids: list[str],
        start_year: int,
        end_year: int,
    ) -> dict:
        body: dict[str, object] = {
            "seriesid": series_ids,
            "startyear": str(start_year),
            "endyear": str(end_year),
        }
        if self.api_key:
            body["registrationkey"] = self.api_key

        try:
            resp = self.session.post(
                self.api_url,
                json=body,
                headers={"Content-Type": "application/json"},
                timeout=self.timeout,
            )
            resp.raise_for_status()
            payload = resp.json()
        except (requests.RequestException, ValueError) as exc:
            raise ProviderError(f"BLS API request failed for {series_ids}: {exc}") from exc

        status = payload.get("status")
        if status != "REQUEST_SUCCEEDED":
            msgs = "; ".join(payload.get("message", []))
            raise ProviderError(f"BLS API error ({status}): {msgs}")
        return payload

    @staticmethod
    def _parse_period(year_str: str | None, period: str | None) -> pd.Timestamp | None:
        if not year_str or not period:
            return None
        try:
            year = int(year_str)
        except ValueError:
            return None

        # Monthly periods: M01..M12 (skip M13 annual average)
        if period.startswith("M") and len(period) == 3:
            month = int(period[1:])
            if 1 <= month <= 12:
                return pd.Timestamp(year=year, month=month, day=1) + pd.offsets.MonthEnd(0)
            return None

        # Quarterly periods: Q01..Q04
        if period.startswith("Q") and len(period) == 3:
            quarter = int(period[1:])
            if 1 <= quarter <= 4:
                month = quarter * 3
                return pd.Timestamp(year=year, month=month, day=1) + pd.offsets.MonthEnd(0)
            return None

        return None
