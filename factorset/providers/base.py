"""Shared base provider utilities including HTTP session and optional disk cache."""

from __future__ import annotations

import hashlib
import time
from pathlib import Path

import pandas as pd
import requests


class ProviderError(RuntimeError):
    """Raised when an upstream data provider fails to return valid data."""


class BaseProvider:
    """Base class for remote market and macroeconomic data providers."""

    def __init__(
        self,
        *,
        cache_dir: str | Path | None = None,
        cache_ttl_hours: float = 12.0,
        timeout: float = 30.0,
        session: requests.Session | None = None,
    ) -> None:
        self.cache_dir = Path(cache_dir) if cache_dir is not None else None
        self.cache_ttl_seconds = max(0.0, cache_ttl_hours * 3600.0)
        self.timeout = timeout
        self.session = session or requests.Session()
        self.session.headers.setdefault(
            "User-Agent",
            "factorset/0.2.1 (+https://github.com/Code37/factorset)",
        )

    def _cache_path(self, namespace: str, key: str) -> Path | None:
        if self.cache_dir is None:
            return None
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:24]
        return self.cache_dir / namespace / f"{digest}.csv"

    def _read_cache(self, namespace: str, key: str) -> pd.DataFrame | None:
        path = self._cache_path(namespace, key)
        if path is None or not path.exists():
            return None
        age = time.time() - path.stat().st_mtime
        if self.cache_ttl_seconds > 0 and age > self.cache_ttl_seconds:
            return None
        try:
            df = pd.read_csv(path, index_col=0, parse_dates=True)
            return df
        except (OSError, ValueError, pd.errors.ParserError, pd.errors.EmptyDataError):
            return None

    def _write_cache(self, namespace: str, key: str, df: pd.DataFrame) -> None:
        path = self._cache_path(namespace, key)
        if path is None:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(path)
