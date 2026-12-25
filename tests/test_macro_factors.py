"""Unit tests for all 15 built-in macro factors, engine, regime classifier, and macro betas."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from factorset.macro import (
    FACTOR_CLASSES,
    CorePCEFactor,
    FedNetLiquidityFactor,
    InitialClaimsMomentumFactor,
    MacroFactorEngine,
    PolicyRateStanceFactor,
    SahmRuleFactor,
    classify_macro_regime,
    compute_macro_betas,
    compute_pillar_scores,
    list_factors,
)


class FakeYahooProvider:
    def __init__(self) -> None:
        self.idx = pd.bdate_range("2018-01-01", "2024-12-31")
        rng = np.random.default_rng(42)
        n = len(self.idx)
        self.data = {
            "XLY": 100.0 * np.exp(np.cumsum(rng.normal(0.0005, 0.01, n))),
            "XLP": 100.0 * np.exp(np.cumsum(rng.normal(0.0002, 0.007, n))),
            "HG=F": 3.0 * np.exp(np.cumsum(rng.normal(0.0003, 0.012, n))),
            "GC=F": 1500.0 * np.exp(np.cumsum(rng.normal(0.0002, 0.008, n))),
            "DX-Y.NYB": 95.0 * np.exp(np.cumsum(rng.normal(0.0001, 0.004, n))),
            "^VIX": np.clip(18.0 + rng.normal(0.0, 3.0, n), 10.0, 50.0),
            "^VIX3M": np.clip(20.0 + rng.normal(0.0, 2.0, n), 12.0, 45.0),
            "SPY": 300.0 * np.exp(np.cumsum(rng.normal(0.0004, 0.01, n))),
            "IWM": 160.0 * np.exp(np.cumsum(rng.normal(0.0003, 0.012, n))),
            "TLT": 120.0 * np.exp(np.cumsum(rng.normal(-0.0001, 0.009, n))),
            "CL=F": 70.0 * np.exp(np.cumsum(rng.normal(0.0002, 0.018, n))),
            "HYG": 80.0 * np.exp(np.cumsum(rng.normal(0.0002, 0.005, n))),
            "LQD": 115.0 * np.exp(np.cumsum(rng.normal(0.0001, 0.004, n))),
        }

    def get_prices(self, tickers, start, end=None, **kwargs) -> pd.DataFrame:
        tlist = [tickers] if isinstance(tickers, str) else list(tickers)
        df = pd.DataFrame({t: self.data[t] for t in tlist}, index=self.idx)
        df = df.loc[df.index >= pd.Timestamp(start)]
        if end is not None:
            df = df.loc[df.index <= pd.Timestamp(end)]
        return df

    def get_series(self, ticker, start, end=None, **kwargs) -> pd.Series:
        return self.get_prices([ticker], start=start, end=end)[ticker]

    def get_returns(self, tickers, start, end=None, **kwargs) -> pd.DataFrame:
        return self.get_prices(tickers, start=start, end=end).pct_change().dropna(how="all")


class FakeFREDProvider:
    def __init__(self) -> None:
        self.daily_idx = pd.bdate_range("2018-01-01", "2024-12-31")
        self.weekly_idx = pd.date_range("2018-01-03", "2024-12-25", freq="W-WED")
        self.monthly_idx = pd.date_range("2018-01-31", "2024-12-31", freq="ME")
        n_d = len(self.daily_idx)
        n_w = len(self.weekly_idx)
        n_m = len(self.monthly_idx)
        self.series_map = {
            "T10Y2Y": pd.Series(np.sin(np.linspace(0, 8, n_d)), index=self.daily_idx),
            "T10YIE": pd.Series(2.2 + 0.4 * np.cos(np.linspace(0, 6, n_d)), index=self.daily_idx),
            "DFII10": pd.Series(1.0 + 0.8 * np.sin(np.linspace(0, 5, n_d)), index=self.daily_idx),
            "BAMLH0A0HYM2": pd.Series(
                4.0 + 1.2 * np.cos(np.linspace(0, 7, n_d)), index=self.daily_idx
            ),
            "DGS2": pd.Series(3.5 + 0.5 * np.sin(np.linspace(0, 6, n_d)), index=self.daily_idx),
            "EFFR": pd.Series(4.0 + 0.2 * np.cos(np.linspace(0, 4, n_d)), index=self.daily_idx),
            # Millions USD: 7,500,000M = 7,500B
            "WALCL": pd.Series(np.linspace(7_000_000.0, 8_000_000.0, n_w), index=self.weekly_idx),
            # Millions USD: 500,000M = 500B
            "WTREGEN": pd.Series(np.linspace(400_000.0, 600_000.0, n_w), index=self.weekly_idx),
            # Billions USD: 1,000B -> 500B
            "RRPONTSYD": pd.Series(np.linspace(1_000.0, 500.0, n_d), index=self.daily_idx),
            "NFCI": pd.Series(-0.3 + 0.4 * np.sin(np.linspace(0, 5, n_w)), index=self.weekly_idx),
            "ICSA": pd.Series(np.linspace(210_000.0, 260_000.0, n_w), index=self.weekly_idx),
            "INDPRO": pd.Series(100.0 * (1.0015 ** np.arange(n_m)), index=self.monthly_idx),
            "PCEPILFE": pd.Series(110.0 * (1.002 ** np.arange(n_m)), index=self.monthly_idx),
            "M2SL": pd.Series(15_000.0 * (1.004 ** np.arange(n_m)), index=self.monthly_idx),
        }

    def get_series(self, series_id, start=None, end=None) -> pd.Series:
        s = self.series_map[series_id.upper()].copy()
        s.name = series_id.upper()
        if start is not None:
            s = s.loc[s.index >= pd.Timestamp(start)]
        if end is not None:
            s = s.loc[s.index <= pd.Timestamp(end)]
        return s

    def get_many(self, series_ids, start=None, end=None, ffill=False) -> pd.DataFrame:
        df = pd.concat([self.get_series(sid, start=start, end=end) for sid in series_ids], axis=1, sort=True)
        return df.ffill() if ffill else df


class FakeBLSProvider:
    def __init__(self) -> None:
        self.monthly_idx = pd.date_range("2018-01-31", "2024-12-31", freq="ME")
        n = len(self.monthly_idx)
        self.series_map = {
            "CES0000000001": pd.Series(np.linspace(148000.0, 159000.0, n), index=self.monthly_idx),
            "LNS14000000": pd.Series(
                np.concatenate([np.full(60, 3.6), np.linspace(3.6, 5.2, n - 60)]),
                index=self.monthly_idx,
            ),
            "CUSR0000SA0": pd.Series(250.0 * (1.0025 ** np.arange(n)), index=self.monthly_idx),
            "CUSR0000SA0L1E": pd.Series(255.0 * (1.0022 ** np.arange(n)), index=self.monthly_idx),
            "WPSFD4": pd.Series(120.0 * (1.002 ** np.arange(n)), index=self.monthly_idx),
            "CES0500000003": pd.Series(27.0 * (1.003 ** np.arange(n)), index=self.monthly_idx),
        }

    def get_series(self, series_id, start, end=None) -> pd.Series:
        s = self.series_map[series_id.upper()].copy()
        s.name = series_id.upper()
        s = s.loc[s.index >= pd.Timestamp(start)]
        if end is not None:
            s = s.loc[s.index <= pd.Timestamp(end)]
        return s


def test_fed_net_liquidity_unit_normalization():
    """Verify WALCL (M USD), WTREGEN (M USD), and RRPONTSYD (B USD) normalize to Billions USD."""
    fred = FakeFREDProvider()
    factor = FedNetLiquidityFactor(fred=fred, mode="level")
    level = factor.compute(start="2018-01-01", end="2018-02-01")
    # At start: WALCL=7000B, WTREGEN=400B, RRP=1000B => Net Liquidity ~ 5600B
    assert 5500.0 < level.iloc[0] < 5700.0


def test_sahm_rule_triggers_on_rising_unemployment():
    bls = FakeBLSProvider()
    factor = SahmRuleFactor(bls=bls)
    sahm = factor.compute(start="2018-01-01", end="2024-12-31")
    # Flat unemployment -> 0.0; rising unemployment in 2023-2024 -> > 0.50
    assert sahm.loc["2021-12-31"] == pytest.approx(0.0)
    assert sahm.iloc[-1] > 0.5


def test_new_v02_macro_factors():
    fred = FakeFREDProvider()
    pce = CorePCEFactor(fred=fred, mode="yoy").compute("2018-01-01", "2024-12-31")
    assert np.isclose(pce.iloc[-1], (1.002**12 - 1.0) * 100.0, rtol=1e-5)

    claims = InitialClaimsMomentumFactor(fred=fred).compute("2018-01-01", "2024-12-31")
    assert claims.iloc[-1] > 0.0

    stance = PolicyRateStanceFactor(fred=fred).compute("2020-01-01", "2024-12-31")
    assert not stance.empty


def test_engine_builds_all_25_factors_and_regime_report():
    assert len(list_factors()) == 25
    engine = MacroFactorEngine(
        yahoo=FakeYahooProvider(),
        fred=FakeFREDProvider(),
        bls=FakeBLSProvider(),
    )

    panel = engine.build_panel(
        start="2022-01-03",
        end="2024-06-28",
        standardize=False,
    )
    assert set(panel.columns) == set(FACTOR_CLASSES.keys())
    assert not panel.dropna(how="all").empty

    report = engine.build_regime_report(start="2022-01-03", end="2024-06-28", zscore_window=126)
    for col in ("growth", "inflation", "liquidity", "risk_appetite", "macro_regime"):
        assert col in report.columns
    valid_regimes = {"Goldilocks", "Reflation", "Stagflation", "Deflation"}
    assert set(report["macro_regime"].dropna().unique()).issubset(valid_regimes)


def test_pillar_scores_and_regime_classifier_quadrants():
    idx = pd.date_range("2024-01-01", periods=4, freq="D")
    growth = pd.Series([1.0, 1.0, -1.0, -1.0], index=idx)
    inflation = pd.Series([-0.5, 0.8, 0.8, -0.5], index=idx)

    regimes = classify_macro_regime(growth, inflation)
    assert list(regimes) == ["Goldilocks", "Reflation", "Stagflation", "Deflation"]

    z_panel = pd.DataFrame(
        {
            "payrolls_momentum": [1.0, 1.0, -1.0, -1.0],
            "sahm_rule": [-1.0, -1.0, 1.0, 1.0],  # negative weight -> flips sign
            "headline_cpi": [-0.5, 0.5, 0.5, -0.5],
        },
        index=idx,
    )
    pillars = compute_pillar_scores(z_panel)
    assert pillars["growth"].iloc[0] == pytest.approx(1.0)
    assert pillars["growth"].iloc[2] == pytest.approx(-1.0)
    assert pillars["inflation"].iloc[1] == pytest.approx(0.5)


def test_compute_macro_betas_recovers_known_slope():
    idx = pd.bdate_range("2023-01-02", periods=150)
    rng = np.random.default_rng(7)
    x_changes = rng.normal(0.0, 0.05, len(idx))
    macro = pd.DataFrame({"rate_factor": np.cumsum(x_changes)}, index=idx)

    # Asset with exact beta = -2.5 to rate_factor changes
    y = pd.Series(-2.5 * macro["rate_factor"].diff(), index=idx, name="TLT")
    betas_single = compute_macro_betas(y, macro, window=40, use_factor_changes=True)
    assert betas_single["rate_factor"].iloc[-1] == pytest.approx(-2.5, abs=1e-6)

    multi_y = pd.DataFrame({"TLT": y, "SPY": 1.2 * macro["rate_factor"].diff()}, index=idx)
    betas_multi = compute_macro_betas(multi_y, macro, window=40, use_factor_changes=True)
    assert betas_multi[("TLT", "rate_factor")].iloc[-1] == pytest.approx(-2.5, abs=1e-6)
    assert betas_multi[("SPY", "rate_factor")].iloc[-1] == pytest.approx(1.2, abs=1e-6)
