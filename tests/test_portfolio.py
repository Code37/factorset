"""Offline tests for factorset.portfolio using real US data snapshots in tests/fixtures/."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from factorset.macro import compute_macro_betas
from factorset.portfolio import (
    STYLE_FACTOR_CLASSES,
    StyleFactorEngine,
    attribute_macro_returns,
    attribute_style_returns,
    backtest_regime_performance,
    backtest_single_factor,
    compute_factor_risk_contribution,
    compute_macro_exposure,
    compute_style_exposure,
    detect_hidden_concentration,
    get_style_factor,
    list_style_factors,
    neutralize_factor,
    orthogonalize_factors,
)

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def real_equity_prices() -> pd.DataFrame:
    return pd.read_csv(FIXTURES_DIR / "us_equity_prices.csv", index_col=0, parse_dates=True)


@pytest.fixture(scope="module")
def real_fundamentals() -> dict:
    return json.loads((FIXTURES_DIR / "us_equity_fundamentals.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def real_etf_prices() -> pd.DataFrame:
    return pd.read_csv(FIXTURES_DIR / "etf_prices.csv", index_col=0, parse_dates=True)


@pytest.fixture(scope="module")
def real_macro_raw() -> pd.DataFrame:
    return pd.read_csv(FIXTURES_DIR / "macro_raw_panel.csv", index_col=0, parse_dates=True)


@pytest.fixture(scope="module")
def real_macro_regime() -> pd.DataFrame:
    return pd.read_csv(FIXTURES_DIR / "macro_regime_report.csv", index_col=0, parse_dates=True)


@pytest.fixture(scope="module")
def real_style_panels(real_equity_prices: pd.DataFrame, real_fundamentals: dict) -> dict[str, pd.DataFrame]:
    universe = [c for c in real_equity_prices.columns if c != "SPY"]
    engine = StyleFactorEngine()
    return engine.build_style_panels(
        universe,
        start="2024-06-01",
        end=real_equity_prices.index[-1],
        standardize=True,
        prices=real_equity_prices[universe],
        benchmark=real_equity_prices["SPY"],
        fundamentals=real_fundamentals,
    )


def test_style_factor_registry_and_real_computation(real_style_panels: dict[str, pd.DataFrame]):
    metas = list_style_factors()
    assert len(metas) == 6
    assert set(STYLE_FACTOR_CLASSES.keys()) == {
        "size",
        "momentum",
        "volatility",
        "beta",
        "value",
        "quality",
    }
    for name in STYLE_FACTOR_CLASSES:
        assert get_style_factor(name).name == name
        panel = real_style_panels[name]
        assert not panel.dropna(how="all").empty
        # Cross-sectional z-scores should have near-zero mean on populated rows
        last_row = panel.dropna(how="all").iloc[-1].dropna()
        assert len(last_row) >= 12
        assert abs(float(last_row.mean())) < 0.25


def test_style_factors_strict_filing_lag_point_in_time(
    real_equity_prices: pd.DataFrame,
    real_fundamentals: dict,
):
    """Mutating a future 2026 10-K statement must not change 2025 value/quality scores."""
    universe = [c for c in real_equity_prices.columns if c != "SPY"]
    engine = StyleFactorEngine()

    base = engine.build_style_panels(
        universe,
        start="2025-01-01",
        end="2025-12-31",
        factors=["size", "value", "quality"],
        standardize=True,
        prices=real_equity_prices[universe],
        fundamentals=real_fundamentals,
    )

    mutated_funds = copy.deepcopy(real_fundamentals)
    for ticker_data in mutated_funds.values():
        for rec in ticker_data.get("statements", []):
            if rec.get("period_end", "") >= "2026-01-01":
                if rec.get("net_income") is not None:
                    rec["net_income"] = rec["net_income"] * 10.0
                if rec.get("stockholders_equity") is not None:
                    rec["stockholders_equity"] = rec["stockholders_equity"] * 0.2

    altered = engine.build_style_panels(
        universe,
        start="2025-01-01",
        end="2025-12-31",
        factors=["size", "value", "quality"],
        standardize=True,
        prices=real_equity_prices[universe],
        fundamentals=mutated_funds,
    )

    for name in ("size", "value", "quality"):
        pd.testing.assert_frame_equal(base[name], altered[name])


def test_size_factor_does_not_backfill_current_shares_before_first_filing(
    real_equity_prices: pd.DataFrame,
    real_fundamentals: dict,
):
    """Dates prior to a company's earliest 10-K filing lag must remain NaN (no snapshot backfill)."""
    ticker = "GOOGL"
    earliest_period = min(
        pd.Timestamp(rec["period_end"])
        for rec in real_fundamentals[ticker].get("statements", [])
        if rec.get("shares") is not None and rec.get("period_end") is not None
    )
    first_avail = earliest_period + pd.Timedelta(days=60)
    pre_filing_dates = real_equity_prices.index[real_equity_prices.index < first_avail]
    assert not pre_filing_dates.empty

    size_raw = get_style_factor("size", filing_lag_days=60).compute(
        real_equity_prices[[ticker]],
        fundamentals={ticker: real_fundamentals[ticker]},
    )
    assert size_raw.loc[pre_filing_dates, ticker].isna().all()
    assert size_raw.loc[real_equity_prices.index >= first_avail, ticker].notna().all()


def test_portfolio_style_and_macro_exposure(
    real_style_panels: dict[str, pd.DataFrame],
    real_etf_prices: pd.DataFrame,
    real_macro_raw: pd.DataFrame,
):
    weights = {"AAPL": 0.25, "MSFT": 0.25, "NVDA": 0.25, "AMZN": 0.25}
    exp_ts = compute_style_exposure(weights, real_style_panels)
    assert set(exp_ts.columns) == set(STYLE_FACTOR_CLASSES.keys())
    # Mega-cap tech portfolio should have positive size exposure
    latest_exp = compute_style_exposure(weights, real_style_panels, as_of="2026-12-24")
    assert latest_exp["size"] > 0.5

    etf_rets = real_etf_prices[["SPY", "TLT", "GLD"]].pct_change().dropna()
    macro_sub = real_macro_raw[["real_rate_10y", "breakeven_inflation", "hy_credit_spread"]]
    macro_exp = compute_macro_exposure(
        {"SPY": 0.6, "TLT": 0.3, "GLD": 0.1},
        etf_rets,
        macro_sub,
        window=63,
    )
    # By linearity of OLS on aligned complete data, sum(w_i * beta_i) == portfolio_beta
    contrib_sum = macro_exp.latest_contributions.sum(axis=0)
    pd.testing.assert_series_equal(
        contrib_sum.rename("portfolio_beta"),
        macro_exp.latest_portfolio_betas,
        rtol=1e-10,
        atol=1e-10,
    )


@pytest.mark.parametrize("link_method", ["carino", "arithmetic"])
def test_style_attribution_exact_additivity(
    real_equity_prices: pd.DataFrame,
    real_style_panels: dict[str, pd.DataFrame],
    link_method: str,
):
    """Dedicated test: portfolio_return == sum(factor_contributions) + residual on every day and cumulatively."""
    universe = [c for c in real_equity_prices.columns if c != "SPY"]
    rets = real_equity_prices[universe].pct_change().dropna(how="all")
    weights = {"AAPL": 0.25, "MSFT": 0.25, "NVDA": 0.25, "AMZN": 0.25}

    res = attribute_style_returns(weights, rets, real_style_panels, link_method=link_method)
    factor_cols = list(real_style_panels.keys())

    # Daily exact additivity
    daily_reconstructed = res.daily[[*factor_cols, "residual"]].sum(axis=1)
    assert np.allclose(
        daily_reconstructed.to_numpy(),
        res.daily["portfolio_return"].to_numpy(),
        atol=1e-12,
        rtol=1e-12,
    )

    # Cumulative exact additivity
    cum_reconstructed = float(res.summary[[*factor_cols, "residual"]].sum())
    assert cum_reconstructed == pytest.approx(float(res.summary["portfolio_return"]), abs=1e-12)

    if link_method == "carino":
        expected_compounded = float((1.0 + res.daily["portfolio_return"]).prod() - 1.0)
        assert float(res.summary["portfolio_return"]) == pytest.approx(
            expected_compounded, abs=1e-12
        )


@pytest.mark.parametrize("window", [63, None])
@pytest.mark.parametrize("link_method", ["carino", "arithmetic"])
def test_macro_attribution_exact_additivity(
    real_etf_prices: pd.DataFrame,
    real_macro_raw: pd.DataFrame,
    window: int | None,
    link_method: str,
):
    """Dedicated test: macro attribution sums exactly to portfolio return daily and cumulatively."""
    rets = real_etf_prices[["SPY", "TLT", "GLD"]].pct_change().dropna()
    macro_sub = real_macro_raw[["real_rate_10y", "breakeven_inflation", "hy_credit_spread"]]
    weights = {"SPY": 0.5, "TLT": 0.3, "GLD": 0.2}

    res = attribute_macro_returns(
        weights,
        rets,
        macro_sub,
        window=window,
        use_factor_changes=True,
        link_method=link_method,
    )
    factor_cols = list(macro_sub.columns)

    daily_sum = res.daily[[*factor_cols, "residual"]].sum(axis=1)
    assert np.allclose(
        daily_sum.to_numpy(),
        res.daily["portfolio_return"].to_numpy(),
        atol=1e-12,
        rtol=1e-12,
    )

    cum_sum = float(res.summary[[*factor_cols, "residual"]].sum())
    assert cum_sum == pytest.approx(float(res.summary["portfolio_return"]), abs=1e-12)


def test_style_attribution_strict_point_in_time(
    real_equity_prices: pd.DataFrame,
    real_style_panels: dict[str, pd.DataFrame],
):
    """Dedicated PIT test: mutating style exposures after cutoff T must not affect attribution on dates <= T."""
    universe = [c for c in real_equity_prices.columns if c != "SPY"]
    rets = real_equity_prices[universe].pct_change().dropna(how="all")
    weights = {"AAPL": 0.25, "MSFT": 0.25, "NVDA": 0.25, "AMZN": 0.25}

    base = attribute_style_returns(weights, rets, real_style_panels)
    cutoff = pd.Timestamp("2025-12-31")

    corrupted_styles = {k: v.copy() for k, v in real_style_panels.items()}
    for df in corrupted_styles.values():
        df.loc[df.index >= cutoff] = df.loc[df.index >= cutoff] * -5.0 + 9.0

    altered = attribute_style_returns(weights, rets, corrupted_styles)
    # Because attribution at t uses X_{t-1}, date <= cutoff is strictly unaffected
    pd.testing.assert_frame_equal(
        base.daily.loc[base.daily.index <= cutoff],
        altered.daily.loc[altered.daily.index <= cutoff],
    )


def test_single_factor_backtest_strict_point_in_time(
    real_equity_prices: pd.DataFrame,
    real_style_panels: dict[str, pd.DataFrame],
):
    """Dedicated PIT test: corrupting future prices/factors after T must not change results for exits <= T."""
    universe = [c for c in real_equity_prices.columns if c != "SPY"]
    px = real_equity_prices[universe]
    mom = real_style_panels["momentum"]

    base = backtest_single_factor(mom, px, quantiles=4, holding_days=21)
    assert len(base.ic_series) >= 15
    assert set(base.quantile_returns.columns) == {"Q1", "Q2", "Q3", "Q4"}
    assert "rank_icir" in base.ic_summary.index
    assert "max_drawdown" in base.long_short_summary.index

    # Pick an interior exit date and corrupt all data strictly after it
    cutoff = base.ic_series.index[len(base.ic_series) // 2]
    px_corrupt = px.copy()
    mom_corrupt = mom.copy()
    px_corrupt.loc[px_corrupt.index > cutoff] = px_corrupt.loc[px_corrupt.index > cutoff] * 3.0
    mom_corrupt.loc[mom_corrupt.index > cutoff] = -99.0

    altered = backtest_single_factor(mom_corrupt, px_corrupt, quantiles=4, holding_days=21)
    pd.testing.assert_frame_equal(
        base.ic_series.loc[base.ic_series.index <= cutoff],
        altered.ic_series.loc[altered.ic_series.index <= cutoff],
    )
    pd.testing.assert_frame_equal(
        base.quantile_returns.loc[base.quantile_returns.index <= cutoff],
        altered.quantile_returns.loc[altered.quantile_returns.index <= cutoff],
    )
    pd.testing.assert_series_equal(
        base.long_short_returns.loc[base.long_short_returns.index <= cutoff],
        altered.long_short_returns.loc[altered.long_short_returns.index <= cutoff],
    )


def test_regime_backtest_strict_point_in_time(
    real_etf_prices: pd.DataFrame,
    real_macro_regime: pd.DataFrame,
):
    """Dedicated PIT test: 1-day lagged regime prevents same-day look-ahead."""
    rets = real_etf_prices[["SPY", "TLT", "GLD", "HYG"]].pct_change().dropna().loc["2021-01-01":]
    regimes = real_macro_regime["macro_regime"]

    perf = backtest_regime_performance(rets, regimes, lag_regime_days=1)
    present_regimes = set(perf.index.get_level_values("regime"))
    assert present_regimes == {"Goldilocks", "Reflation", "Stagflation", "Deflation"}
    assert (perf["max_drawdown"] <= 0.0).all()

    # Mutating the regime on the very last date must NOT affect performance through that date
    last_dt = rets.index[-1]
    regimes_mut = regimes.copy()
    regimes_mut.loc[regimes_mut.index >= last_dt] = "Stagflation"
    perf_mut = backtest_regime_performance(rets, regimes_mut, lag_regime_days=1)
    pd.testing.assert_frame_equal(perf, perf_mut)


def test_hidden_concentration_on_real_disjoint_etfs(
    real_etf_prices: pd.DataFrame,
    real_macro_raw: pd.DataFrame,
):
    """Disjoint ETF portfolios (TLT/IEF vs LQD/VNQ/XLU) share high interest-rate exposure."""
    etfs = ["TLT", "IEF", "LQD", "VNQ", "XLU"]
    rets = real_etf_prices[etfs].pct_change().dropna()
    macro_sub = real_macro_raw[["real_rate_10y", "breakeven_inflation", "hy_credit_spread"]]
    betas = compute_macro_betas(rets, macro_sub, window=63, use_factor_changes=True).dropna(how="all")
    loadings = betas.iloc[-1].unstack(level="factor").reindex(etfs)

    res = detect_hidden_concentration(
        {"TLT": 0.50, "IEF": 0.50},
        {"LQD": 0.50, "VNQ": 0.25, "XLU": 0.25},
        loadings,
    )
    assert res.holdings_overlap == pytest.approx(0.0)
    assert res.holdings_cosine == pytest.approx(0.0)
    assert res.factor_cosine > 0.85
    assert res.is_hidden_concentration is True


def test_factor_risk_contribution_euler_additivity(
    real_equity_prices: pd.DataFrame,
    real_style_panels: dict[str, pd.DataFrame],
):
    universe = [c for c in real_equity_prices.columns if c != "SPY"]
    rets = real_equity_prices[universe].pct_change().dropna(how="all")
    weights = {"AAPL": 0.25, "MSFT": 0.25, "NVDA": 0.25, "AMZN": 0.25}

    attr = attribute_style_returns(weights, rets, real_style_panels)
    factor_cols = list(real_style_panels.keys())
    factor_cov = attr.factor_returns[factor_cols].cov()

    as_of = attr.end
    loadings = pd.DataFrame({k: v.loc[as_of] for k, v in real_style_panels.items()})
    spec_var = rets[list(weights)].var() * 0.25

    risk = compute_factor_risk_contribution(
        weights,
        loadings,
        factor_cov,
        specific_var=spec_var,
        annualization=252.0,
    )
    total_rc = float(risk.factor_risk_contribution.sum()) + risk.specific_risk_contribution
    total_pct = float(risk.factor_pct_contribution.sum()) + risk.specific_pct_contribution
    assert total_rc == pytest.approx(risk.portfolio_volatility, abs=1e-12)
    assert total_pct == pytest.approx(1.0, abs=1e-12)


def test_neutralize_and_orthogonalize_on_real_styles(real_style_panels: dict[str, pd.DataFrame]):
    as_of = real_style_panels["momentum"].dropna(how="all").index[-1]
    cross_section = pd.DataFrame(
        {k: v.loc[as_of] for k, v in real_style_panels.items()}
    ).dropna()

    # Single cross-section neutralization
    neut_s = neutralize_factor(cross_section["momentum"], cross_section[["size", "beta"]])
    assert abs(float(neut_s.corr(cross_section["size"]))) < 1e-10
    assert abs(float(neut_s.corr(cross_section["beta"]))) < 1e-10

    # Time-series panel neutralization
    sub_dates = real_style_panels["momentum"].index[-10:]
    neut_df = neutralize_factor(
        real_style_panels["momentum"].loc[sub_dates],
        {
            "size": real_style_panels["size"].loc[sub_dates],
            "beta": real_style_panels["beta"].loc[sub_dates],
        },
    )
    last_neut = neut_df.iloc[-1].dropna()
    assert abs(float(last_neut.corr(real_style_panels["size"].loc[sub_dates[-1]]))) < 1e-10

    # Orthogonalization (both symmetric and gram_schmidt)
    for method in ("symmetric", "gram_schmidt"):
        orth = orthogonalize_factors(cross_section, method=method)
        corr = orth.corr().to_numpy()
        assert np.allclose(corr, np.eye(cross_section.shape[1]), atol=1e-10)
