"""U.S. equity style factors rewritten from ``factorset/legacy/factors/`` for Yahoo Finance data.

All fundamental-based factors (``size``, ``value``, ``quality``) apply a
configurable SEC filing lag (default 60 calendar days after fiscal period end)
to prevent look-ahead bias.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from factorset.providers.yahoo import YahooProvider


@dataclass(frozen=True)
class StyleFactorMetadata:
    """Descriptive metadata for a cross-sectional equity style factor."""

    name: str
    legacy_equivalent: str
    frequency: str
    description: str
    sources: tuple[str, ...]
    filing_lag_days: int = 0
    unit: str = ""


def standardize_cross_section(
    panel: pd.DataFrame,
    *,
    clip: float | None = 3.0,
) -> pd.DataFrame:
    """Compute cross-sectional z-scores across tickers on each date."""
    mean = panel.mean(axis=1)
    std = panel.std(axis=1).replace(0.0, np.nan)
    z = panel.sub(mean, axis=0).div(std, axis=0)
    if clip is not None:
        z = z.clip(lower=-abs(clip), upper=abs(clip))
    return z


def _build_pit_fundamental_panel(
    dates: pd.DatetimeIndex,
    tickers: Sequence[str],
    fundamentals: Mapping[str, dict],
    field: str,
    *,
    filing_lag_days: int = 60,
    info_fallback: str | None = None,
) -> pd.DataFrame:
    """Align annual statement items strictly point-in-time onto ``dates``."""
    data: dict[str, pd.Series] = {}
    for ticker in tickers:
        entry = fundamentals.get(ticker, {})
        statements = entry.get("statements", [])
        pts: dict[pd.Timestamp, float] = {}
        for rec in statements:
            val = rec.get(field)
            period_end = rec.get("period_end")
            if val is None or period_end is None or pd.isna(val):
                continue
            avail_date = pd.Timestamp(period_end) + pd.Timedelta(days=filing_lag_days)
            pts[avail_date] = float(val)

        if pts:
            s = pd.Series(pts, dtype="float64").sort_index()
            # Forward-fill strictly from available date onward; never backfill past
            combined = s.reindex(s.index.union(dates)).sort_index().ffill()
            aligned = combined.reindex(dates)
        elif info_fallback is not None:
            fallback_val = entry.get("info", {}).get(info_fallback)
            if fallback_val is not None and pd.notna(fallback_val):
                aligned = pd.Series(float(fallback_val), index=dates, dtype="float64")
            else:
                aligned = pd.Series(np.nan, index=dates, dtype="float64")
        else:
            aligned = pd.Series(np.nan, index=dates, dtype="float64")

        data[ticker] = aligned
    return pd.DataFrame(data, index=dates)


def _compute_pit_market_cap(
    prices: pd.DataFrame,
    fundamentals: Mapping[str, dict],
    *,
    filing_lag_days: int = 60,
) -> pd.DataFrame:
    """Compute daily point-in-time market capitalization (Close * PIT Shares)."""
    tickers = list(prices.columns)
    shares_panel = _build_pit_fundamental_panel(
        prices.index,
        tickers,
        fundamentals,
        "shares",
        filing_lag_days=filing_lag_days,
        info_fallback="sharesOutstanding",
    )
    mcap = prices * shares_panel
    return mcap.where(mcap > 0.0)


class BaseStyleFactor(ABC):
    """Abstract base class for U.S. equity cross-sectional style factors."""

    metadata: StyleFactorMetadata

    @property
    def name(self) -> str:
        return self.metadata.name

    @abstractmethod
    def compute(
        self,
        prices: pd.DataFrame,
        *,
        fundamentals: Mapping[str, dict] | None = None,
        benchmark: pd.Series | None = None,
    ) -> pd.DataFrame:
        """Return a ``(date x ticker)`` DataFrame of raw factor scores."""


class SizeFactor(BaseStyleFactor):
    """Log market capitalization (``log(MarketCap)``), rewritten from ``legacy/data/OtherData.py``."""

    metadata = StyleFactorMetadata(
        name="size",
        legacy_equivalent="legacy/data/OtherData.py (market_value)",
        frequency="daily",
        description="Logarithm of daily point-in-time market capitalization (higher = larger cap).",
        sources=("Yahoo:Close", "Yahoo:OrdinaryShares"),
        filing_lag_days=60,
        unit="log_usd",
    )

    def __init__(self, *, filing_lag_days: int = 60) -> None:
        self.filing_lag_days = filing_lag_days

    def compute(
        self,
        prices: pd.DataFrame,
        *,
        fundamentals: Mapping[str, dict] | None = None,
        benchmark: pd.Series | None = None,
    ) -> pd.DataFrame:
        if not fundamentals:
            raise ValueError("SizeFactor requires fundamentals data from YahooProvider")
        mcap = _compute_pit_market_cap(
            prices, fundamentals, filing_lag_days=self.filing_lag_days
        )
        return np.log(mcap)


class MomentumFactor(BaseStyleFactor):
    """Classic 12-1 month price momentum, rewritten from ``legacy/factors/Momentum.py``."""

    metadata = StyleFactorMetadata(
        name="momentum",
        legacy_equivalent="legacy/factors/Momentum.py",
        frequency="daily",
        description="Trailing total return over lookback_days skipping the most recent skip_days (12-1M default).",
        sources=("Yahoo:Close",),
        filing_lag_days=0,
        unit="return",
    )

    def __init__(self, *, lookback_days: int = 252, skip_days: int = 21) -> None:
        if lookback_days <= skip_days:
            raise ValueError("lookback_days must be greater than skip_days")
        self.lookback_days = lookback_days
        self.skip_days = skip_days

    def compute(
        self,
        prices: pd.DataFrame,
        *,
        fundamentals: Mapping[str, dict] | None = None,
        benchmark: pd.Series | None = None,
    ) -> pd.DataFrame:
        end_px = prices.shift(self.skip_days) if self.skip_days > 0 else prices
        start_px = prices.shift(self.lookback_days)
        return (end_px / start_px) - 1.0


class VolatilityFactor(BaseStyleFactor):
    """Annualized rolling realized volatility of daily equity returns."""

    metadata = StyleFactorMetadata(
        name="volatility",
        legacy_equivalent="legacy/factors/Beta.py (risk companion)",
        frequency="daily",
        description="Annualized rolling standard deviation of daily equity returns.",
        sources=("Yahoo:Close",),
        filing_lag_days=0,
        unit="ann_vol",
    )

    def __init__(self, *, window: int = 63, annualization: int = 252) -> None:
        self.window = window
        self.annualization = annualization

    def compute(
        self,
        prices: pd.DataFrame,
        *,
        fundamentals: Mapping[str, dict] | None = None,
        benchmark: pd.Series | None = None,
    ) -> pd.DataFrame:
        rets = prices.pct_change()
        min_periods = max(20, self.window // 2)
        return rets.rolling(window=self.window, min_periods=min_periods).std() * np.sqrt(
            self.annualization
        )


class BetaFactor(BaseStyleFactor):
    """Rolling OLS market beta vs. SPY benchmark, rewritten from ``legacy/factors/Beta.py``."""

    metadata = StyleFactorMetadata(
        name="beta",
        legacy_equivalent="legacy/factors/Beta.py",
        frequency="daily",
        description="Vectorized rolling OLS beta of daily stock returns relative to SPY.",
        sources=("Yahoo:Close", "Yahoo:SPY"),
        filing_lag_days=0,
        unit="beta",
    )

    def __init__(self, *, window: int = 126) -> None:
        self.window = window

    def compute(
        self,
        prices: pd.DataFrame,
        *,
        fundamentals: Mapping[str, dict] | None = None,
        benchmark: pd.Series | None = None,
    ) -> pd.DataFrame:
        if benchmark is None:
            raise ValueError("BetaFactor requires a benchmark price series (e.g. SPY)")
        rets = prices.pct_change()
        bench_rets = benchmark.reindex(prices.index).pct_change()
        min_periods = max(20, self.window // 2)
        bench_var = (
            bench_rets.rolling(window=self.window, min_periods=min_periods)
            .var()
            .replace(0.0, np.nan)
        )
        betas: dict[str, pd.Series] = {}
        for col in rets.columns:
            cov = rets[col].rolling(window=self.window, min_periods=min_periods).cov(bench_rets)
            betas[col] = cov / bench_var
        return pd.DataFrame(betas, index=prices.index)


class ValueFactor(BaseStyleFactor):
    """Point-in-time Earnings-to-Price + Book-to-Price composite, rewritten from ``legacy/factors/EP_TTM.py``."""

    metadata = StyleFactorMetadata(
        name="value",
        legacy_equivalent="legacy/factors/EP_TTM.py",
        frequency="daily",
        description="Equal-weighted cross-sectional z-score of point-in-time E/P and B/P yields.",
        sources=("Yahoo:Close", "Yahoo:NetIncome", "Yahoo:StockholdersEquity"),
        filing_lag_days=60,
        unit="zscore",
    )

    def __init__(self, *, filing_lag_days: int = 60) -> None:
        self.filing_lag_days = filing_lag_days

    def compute(
        self,
        prices: pd.DataFrame,
        *,
        fundamentals: Mapping[str, dict] | None = None,
        benchmark: pd.Series | None = None,
    ) -> pd.DataFrame:
        if not fundamentals:
            raise ValueError("ValueFactor requires fundamentals data from YahooProvider")
        tickers = list(prices.columns)
        mcap = _compute_pit_market_cap(
            prices, fundamentals, filing_lag_days=self.filing_lag_days
        )
        net_income = _build_pit_fundamental_panel(
            prices.index,
            tickers,
            fundamentals,
            "net_income",
            filing_lag_days=self.filing_lag_days,
        )
        book_equity = _build_pit_fundamental_panel(
            prices.index,
            tickers,
            fundamentals,
            "stockholders_equity",
            filing_lag_days=self.filing_lag_days,
        )

        ep = net_income / mcap
        bp = book_equity / mcap

        z_ep = standardize_cross_section(ep, clip=3.0)
        z_bp = standardize_cross_section(bp, clip=3.0)

        # Average available components row/cell-wise so negative/missing book value degrades cleanly
        stacked = pd.concat({"ep": z_ep, "bp": z_bp}, axis=1)
        out = pd.DataFrame(index=prices.index, columns=tickers, dtype="float64")
        for ticker in tickers:
            cols = [c for c in (("ep", ticker), ("bp", ticker)) if c in stacked.columns]
            out[ticker] = stacked[cols].mean(axis=1)
        return out


class QualityFactor(BaseStyleFactor):
    """Point-in-time ROE + ROA profitability composite, rewritten from ``legacy/factors/ROIC.py`` and ``GrossMarginTTM.py``."""

    metadata = StyleFactorMetadata(
        name="quality",
        legacy_equivalent="legacy/factors/ROIC.py, GPOA.py, GrossMarginTTM.py",
        frequency="daily",
        description="Equal-weighted cross-sectional z-score of point-in-time ROE and ROA.",
        sources=("Yahoo:NetIncome", "Yahoo:StockholdersEquity", "Yahoo:TotalAssets"),
        filing_lag_days=60,
        unit="zscore",
    )

    def __init__(self, *, filing_lag_days: int = 60) -> None:
        self.filing_lag_days = filing_lag_days

    def compute(
        self,
        prices: pd.DataFrame,
        *,
        fundamentals: Mapping[str, dict] | None = None,
        benchmark: pd.Series | None = None,
    ) -> pd.DataFrame:
        if not fundamentals:
            raise ValueError("QualityFactor requires fundamentals data from YahooProvider")
        tickers = list(prices.columns)
        net_income = _build_pit_fundamental_panel(
            prices.index,
            tickers,
            fundamentals,
            "net_income",
            filing_lag_days=self.filing_lag_days,
        )
        equity = _build_pit_fundamental_panel(
            prices.index,
            tickers,
            fundamentals,
            "stockholders_equity",
            filing_lag_days=self.filing_lag_days,
        ).where(lambda df: df > 0.0)
        assets = _build_pit_fundamental_panel(
            prices.index,
            tickers,
            fundamentals,
            "total_assets",
            filing_lag_days=self.filing_lag_days,
        ).where(lambda df: df > 0.0)

        roe = net_income / equity
        roa = net_income / assets

        z_roe = standardize_cross_section(roe, clip=3.0)
        z_roa = standardize_cross_section(roa, clip=3.0)

        stacked = pd.concat({"roe": z_roe, "roa": z_roa}, axis=1)
        out = pd.DataFrame(index=prices.index, columns=tickers, dtype="float64")
        for ticker in tickers:
            cols = [c for c in (("roe", ticker), ("roa", ticker)) if c in stacked.columns]
            out[ticker] = stacked[cols].mean(axis=1)
        return out


STYLE_FACTOR_CLASSES: dict[str, type[BaseStyleFactor]] = {
    "size": SizeFactor,
    "momentum": MomentumFactor,
    "volatility": VolatilityFactor,
    "beta": BetaFactor,
    "value": ValueFactor,
    "quality": QualityFactor,
}


def list_style_factors() -> list[StyleFactorMetadata]:
    """Return metadata for all 6 registered U.S. equity style factors."""
    return [cls.metadata for cls in STYLE_FACTOR_CLASSES.values()]


def get_style_factor(name: str, **kwargs) -> BaseStyleFactor:
    """Instantiate a registered U.S. equity style factor by name."""
    key = name.strip().lower()
    if key not in STYLE_FACTOR_CLASSES:
        available = ", ".join(sorted(STYLE_FACTOR_CLASSES))
        raise KeyError(f"Unknown style factor {name!r}. Available: {available}")
    return STYLE_FACTOR_CLASSES[key](**kwargs)


class StyleFactorEngine:
    """Fetches Yahoo Finance market & fundamental data and builds U.S. style factor panels."""

    def __init__(
        self,
        *,
        yahoo: YahooProvider | None = None,
        benchmark_ticker: str = "SPY",
        cache_dir: str | Path | None = None,
    ) -> None:
        self.yahoo = yahoo or YahooProvider(cache_dir=cache_dir)
        self.benchmark_ticker = benchmark_ticker

    def build_style_panels(
        self,
        tickers: Sequence[str],
        start: str | pd.Timestamp,
        end: str | pd.Timestamp | None = None,
        *,
        factors: Sequence[str] | None = None,
        standardize: bool = True,
        clip: float | None = 3.0,
        warmup_days: int = 400,
        prices: pd.DataFrame | None = None,
        benchmark: pd.Series | None = None,
        fundamentals: Mapping[str, dict] | None = None,
    ) -> dict[str, pd.DataFrame]:
        """Compute ``{factor_name: DataFrame(date x ticker)}`` over ``[start, end]``.

        Pre-fetched ``prices``, ``benchmark``, and ``fundamentals`` may be passed
        directly for offline testing or repeated analysis.
        """
        ticker_list = list(tickers)
        factor_names = list(factors) if factors is not None else list(STYLE_FACTOR_CLASSES)
        start_ts = pd.Timestamp(start)
        end_ts = pd.Timestamp(end) if end is not None else pd.Timestamp.today().normalize()
        fetch_start = start_ts - pd.Timedelta(days=warmup_days)

        if prices is None:
            prices = self.yahoo.get_prices(ticker_list, start=fetch_start, end=end_ts)
        else:
            prices = prices.reindex(columns=ticker_list)

        needs_benchmark = "beta" in [f.lower() for f in factor_names]
        if needs_benchmark and benchmark is None:
            benchmark = self.yahoo.get_series(
                self.benchmark_ticker, start=fetch_start, end=end_ts
            )

        needs_fundamentals = any(
            f.lower() in {"size", "value", "quality"} for f in factor_names
        )
        if needs_fundamentals and fundamentals is None:
            fundamentals = self.yahoo.get_fundamentals(ticker_list)

        panels: dict[str, pd.DataFrame] = {}
        for name in factor_names:
            factor = get_style_factor(name)
            raw = factor.compute(
                prices,
                fundamentals=fundamentals,
                benchmark=benchmark,
            )
            if standardize:
                raw = standardize_cross_section(raw, clip=clip)
            panels[factor.name] = raw.loc[
                (raw.index >= start_ts) & (raw.index <= end_ts)
            ]
        return panels
