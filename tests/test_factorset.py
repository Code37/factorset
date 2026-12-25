"""Tests for core transforms, package exports, and CLI."""

from __future__ import annotations

import numpy as np
import pandas as pd
from click.testing import CliRunner

import factorset
from factorset import cli
from factorset.core.transforms import (
    align_to_business_days,
    annualized_change,
    apply_release_lag,
    mom_pct,
    rolling_zscore,
    winsorize,
    yoy_pct,
)


def test_version_and_public_exports():
    assert factorset.__version__ == "0.2.0"
    assert hasattr(factorset, "MacroFactorEngine")
    assert hasattr(factorset, "YahooProvider")
    assert hasattr(factorset, "FREDProvider")
    assert hasattr(factorset, "BLSProvider")


def test_transforms_basic():
    idx = pd.date_range("2020-01-31", periods=24, freq="ME")
    s = pd.Series([100.0 * (1.01**i) for i in range(24)], index=idx)

    yoy = yoy_pct(s, periods=12).dropna()
    assert len(yoy) == 12
    assert np.isclose(yoy.iloc[0], (1.01**12 - 1.0) * 100.0, rtol=1e-6)

    mom = mom_pct(s, periods=1).dropna()
    assert np.isclose(mom.iloc[0], 1.0, rtol=1e-6)

    ann3 = annualized_change(s, periods=3, periods_per_year=12).dropna()
    assert np.isclose(ann3.iloc[0], (1.01**12 - 1.0) * 100.0, rtol=1e-6)


def test_release_lag_and_business_day_alignment():
    idx = pd.DatetimeIndex(["2024-01-31", "2024-02-29"])
    s = pd.Series([3.1, 3.2], index=idx, name="cpi")

    lagged = apply_release_lag(s, lag_days=14)
    assert lagged.index[0] == pd.Timestamp("2024-02-14")
    assert lagged.index[1] == pd.Timestamp("2024-03-14")

    daily = align_to_business_days(lagged, start="2024-02-12", end="2024-03-18")
    # Before 2024-02-14 release date, no lookahead value exists
    assert pd.isna(daily.loc["2024-02-13"])
    assert daily.loc["2024-02-14"] == 3.1
    assert daily.loc["2024-03-13"] == 3.1
    assert daily.loc["2024-03-14"] == 3.2


def test_rolling_zscore_and_winsorize():
    idx = pd.bdate_range("2023-01-01", periods=100)
    s = pd.Series(np.linspace(1.0, 10.0, 100), index=idx)
    z = rolling_zscore(s, window=20, min_periods=10, clip=2.0).dropna()
    assert not z.empty
    assert z.max() <= 2.0
    assert z.min() >= -2.0

    # Constant series should produce NaN safely rather than inf
    const = pd.Series(5.0, index=idx)
    z_const = rolling_zscore(const, window=20, min_periods=10)
    assert z_const.isna().all()

    w = winsorize(pd.Series([1.0, 2.0, 3.0, 1000.0]), lower=0.1, upper=0.9)
    assert w.max() < 1000.0


def test_cli_list_and_help():
    runner = CliRunner()
    res_help = runner.invoke(cli.main, ["--help"])
    assert res_help.exit_code == 0
    assert "macroeconomic factor toolkit" in res_help.output

    res_ver = runner.invoke(cli.main, ["--version"])
    assert res_ver.exit_code == 0
    assert "0.2.0" in res_ver.output

    res_list = runner.invoke(cli.main, ["list"])
    assert res_list.exit_code == 0
    assert "fed_net_liquidity" in res_list.output
    assert "core_pce" in res_list.output
    assert "policy_rate_stance" in res_list.output
    assert "hy_ig_credit_ratio" in res_list.output

    res_cat = runner.invoke(cli.main, ["list", "--category", "inflation"])
    assert res_cat.exit_code == 0
    assert "core_cpi" in res_cat.output
    assert "vix_term_structure" not in res_cat.output
