"""Portfolio diagnostics: hidden concentration, factor risk decomposition, neutralization, and orthogonalization."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np
import pandas as pd

from factorset.portfolio.exposure import normalize_weights


@dataclass(frozen=True)
class HiddenConcentrationResult:
    """Comparison of holdings overlap versus factor exposure similarity between two portfolios."""

    holdings_overlap: float
    holdings_cosine: float
    factor_cosine: float
    factor_euclidean: float
    comparison: pd.DataFrame
    is_hidden_concentration: bool


def detect_hidden_concentration(
    weights_a: Mapping[str, float] | pd.Series,
    weights_b: Mapping[str, float] | pd.Series,
    factor_loadings: pd.DataFrame,
    *,
    overlap_threshold: float = 0.25,
    similarity_threshold: float = 0.80,
    normalize: bool = False,
) -> HiddenConcentrationResult:
    """Detect hidden factor concentration between two portfolios with different holdings.

    ``factor_loadings`` is an ``(asset x factor)`` DataFrame (e.g. style scores or
    macro betas per asset). Computes:

    - ``holdings_overlap``: ``sum_i min(|w_A,i|, |w_B,i|)`` in ``[0, 1]`` for long-only unit weights
    - ``holdings_cosine``: cosine similarity of the holding weight vectors
    - ``factor_cosine``: cosine similarity of the portfolio factor exposure vectors
    - ``is_hidden_concentration``: ``True`` when holdings overlap is low but factor
      cosine similarity is high.
    """
    wa = normalize_weights(weights_a, normalize=normalize)
    wb = normalize_weights(weights_b, normalize=normalize)

    all_assets = sorted(set(wa.index) | set(wb.index))
    missing = [a for a in all_assets if a not in factor_loadings.index]
    if missing:
        raise ValueError(f"Assets missing from factor_loadings index: {missing}")

    wa_full = wa.reindex(all_assets, fill_value=0.0)
    wb_full = wb.reindex(all_assets, fill_value=0.0)

    holdings_overlap = float(np.minimum(wa_full.abs(), wb_full.abs()).sum())
    norm_wa = float(np.linalg.norm(wa_full.to_numpy()))
    norm_wb = float(np.linalg.norm(wb_full.to_numpy()))
    holdings_cosine = (
        float(np.dot(wa_full.to_numpy(), wb_full.to_numpy()) / (norm_wa * norm_wb))
        if norm_wa > 0 and norm_wb > 0
        else 0.0
    )

    loadings = factor_loadings.reindex(index=all_assets).astype("float64")
    exp_a = loadings.mul(wa_full, axis=0).sum(axis=0)
    exp_b = loadings.mul(wb_full, axis=0).sum(axis=0)

    va = exp_a.to_numpy(dtype="float64")
    vb = exp_b.to_numpy(dtype="float64")
    norm_a = float(np.linalg.norm(va))
    norm_b = float(np.linalg.norm(vb))
    factor_cosine = (
        float(np.dot(va, vb) / (norm_a * norm_b)) if norm_a > 0 and norm_b > 0 else 0.0
    )
    factor_euclidean = float(np.linalg.norm(va - vb))

    comparison = pd.DataFrame(
        {
            "exposure_a": exp_a,
            "exposure_b": exp_b,
            "diff": exp_a - exp_b,
        }
    )

    flagged = (holdings_overlap <= overlap_threshold) and (
        factor_cosine >= similarity_threshold
    )

    return HiddenConcentrationResult(
        holdings_overlap=holdings_overlap,
        holdings_cosine=holdings_cosine,
        factor_cosine=factor_cosine,
        factor_euclidean=factor_euclidean,
        comparison=comparison,
        is_hidden_concentration=flagged,
    )


@dataclass(frozen=True)
class FactorRiskResult:
    """Euler factor-model risk decomposition (exact additivity to portfolio volatility)."""

    portfolio_volatility: float
    factor_risk_contribution: pd.Series
    specific_risk_contribution: float
    factor_pct_contribution: pd.Series
    specific_pct_contribution: float
    summary: pd.DataFrame


def compute_factor_risk_contribution(
    weights: Mapping[str, float] | pd.Series,
    factor_loadings: pd.DataFrame,
    factor_cov: pd.DataFrame,
    *,
    specific_var: Mapping[str, float] | pd.Series | None = None,
    annualization: float = 1.0,
    normalize: bool = False,
) -> FactorRiskResult:
    """Decompose portfolio volatility into exact Euler factor and specific risk contributions.

    Given portfolio weights ``w``, asset-by-factor loadings ``X``, factor
    covariance matrix ``Sigma_f``, and optional diagonal specific variances ``D``:

        sigma_p^2 = E' Sigma_f E + w' D w,   where E = X' w

    Factor ``k`` risk contribution is ``RC_k = E_k * (Sigma_f E)_k / sigma_p``,
    specific risk contribution is ``RC_spec = (w' D w) / sigma_p``, and
    ``sum_k RC_k + RC_spec == sigma_p`` exactly.
    """
    w = normalize_weights(weights, normalize=normalize)
    assets = [a for a in w.index if a in factor_loadings.index]
    if len(assets) != len(w):
        missing = sorted(set(w.index) - set(assets))
        raise ValueError(f"Portfolio holdings missing from factor_loadings: {missing}")

    factors = [f for f in factor_loadings.columns if f in factor_cov.index and f in factor_cov.columns]
    if not factors:
        raise ValueError("No overlapping factors between factor_loadings and factor_cov")

    w_vec = w.reindex(assets).to_numpy(dtype="float64")
    x_mat = factor_loadings.reindex(index=assets, columns=factors).to_numpy(dtype="float64")
    sigma_f = factor_cov.reindex(index=factors, columns=factors).to_numpy(dtype="float64") * annualization

    exp_vec = x_mat.T @ w_vec
    factor_var = float(exp_vec @ sigma_f @ exp_vec)

    if specific_var is not None:
        spec_s = (
            pd.Series(specific_var, dtype="float64")
            if isinstance(specific_var, Mapping)
            else specific_var.astype("float64")
        )
        spec_vec = spec_s.reindex(assets).fillna(0.0).to_numpy(dtype="float64") * annualization
        spec_var_total = float(np.sum((w_vec**2) * spec_vec))
    else:
        spec_var_total = 0.0

    total_var = factor_var + spec_var_total
    if total_var <= 0.0:
        raise ValueError("Total portfolio variance must be strictly positive")

    port_vol = float(np.sqrt(total_var))
    mrc_factor = (sigma_f @ exp_vec) / port_vol
    rc_factor = pd.Series(exp_vec * mrc_factor, index=factors, name="risk_contribution")
    rc_spec = float(spec_var_total / port_vol)

    pct_factor = (rc_factor / port_vol).rename("pct_contribution")
    pct_spec = float(rc_spec / port_vol)

    summary = pd.DataFrame(
        {
            "exposure": pd.Series(exp_vec, index=factors),
            "risk_contribution": rc_factor,
            "pct_contribution": pct_factor,
        }
    )
    summary.loc["specific"] = {
        "exposure": np.nan,
        "risk_contribution": rc_spec,
        "pct_contribution": pct_spec,
    }

    return FactorRiskResult(
        portfolio_volatility=port_vol,
        factor_risk_contribution=rc_factor,
        specific_risk_contribution=rc_spec,
        factor_pct_contribution=pct_factor,
        specific_pct_contribution=pct_spec,
        summary=summary,
    )


def _neutralize_cross_section(
    y: pd.Series,
    controls: pd.DataFrame,
    *,
    add_intercept: bool = True,
) -> pd.Series:
    aligned = pd.concat([y.rename("_y"), controls], axis=1).dropna()
    out = pd.Series(np.nan, index=y.index, name=y.name, dtype="float64")
    n_controls = controls.shape[1]
    if len(aligned) <= n_controls + (1 if add_intercept else 0):
        return out

    yv = aligned["_y"].to_numpy(dtype="float64")
    xv = aligned[controls.columns].to_numpy(dtype="float64")
    design = np.column_stack([np.ones(len(yv)), xv]) if add_intercept else xv
    coef, *_ = np.linalg.lstsq(design, yv, rcond=None)
    resid = yv - design @ coef
    out.loc[aligned.index] = resid
    return out


def neutralize_factor(
    factor: pd.Series | pd.DataFrame,
    controls: pd.Series | pd.DataFrame | Mapping[str, pd.DataFrame],
    *,
    add_intercept: bool = True,
) -> pd.Series | pd.DataFrame:
    """Neutralize a factor against one or more control factors via OLS residualization.

    Supports both:

    - Single cross-section: ``factor`` is a ``pd.Series`` (indexed by ticker) and
      ``controls`` is a ``pd.Series`` or ``pd.DataFrame`` (indexed by ticker).
    - Time-series panel: ``factor`` is a ``pd.DataFrame`` (date x ticker) and
      ``controls`` is a ``Mapping[str, pd.DataFrame]`` of ``(date x ticker)`` control panels.
    """
    if isinstance(factor, pd.Series):
        ctrl_df = controls.to_frame() if isinstance(controls, pd.Series) else pd.DataFrame(controls)
        return _neutralize_cross_section(factor, ctrl_df, add_intercept=add_intercept)

    if not isinstance(controls, Mapping):
        raise TypeError(
            "When factor is a (date x ticker) DataFrame, controls must be a mapping of {name: DataFrame}"
        )

    out = pd.DataFrame(np.nan, index=factor.index, columns=factor.columns, dtype="float64")
    for dt in factor.index:
        ctrl_cols: dict[str, pd.Series] = {}
        for name, panel in controls.items():
            if dt in panel.index:
                ctrl_cols[name] = panel.loc[dt]
        if not ctrl_cols:
            continue
        ctrl_df = pd.DataFrame(ctrl_cols, index=factor.columns)
        out.loc[dt] = _neutralize_cross_section(
            factor.loc[dt], ctrl_df, add_intercept=add_intercept
        )
    return out


def orthogonalize_factors(
    factors_df: pd.DataFrame,
    *,
    method: str = "symmetric",
) -> pd.DataFrame:
    """Orthogonalize a cross-sectional ``(asset x factor)`` DataFrame.

    Methods:

    - ``"symmetric"`` (Lowdin): order-independent orthogonalization minimizing
      squared distortion from the original standardized factors.
    - ``"gram_schmidt"``: sequential Gram-Schmidt orthogonalization in column order.

    Returns unit-variance, zero-mean orthogonalized factors with identity correlation.
    """
    if method not in {"symmetric", "gram_schmidt"}:
        raise ValueError("method must be 'symmetric' or 'gram_schmidt'")

    clean = factors_df.dropna()
    if len(clean) <= clean.shape[1]:
        raise ValueError("Need more complete rows than factor columns to orthogonalize")

    x = clean.to_numpy(dtype="float64")
    x = x - x.mean(axis=0, keepdims=True)

    if method == "symmetric":
        # Lowdin symmetric orthogonalization via eigendecomposition of X'X
        gram = (x.T @ x) / (len(x) - 1)
        eigvals, eigvecs = np.linalg.eigh(gram)
        if np.any(eigvals <= 1e-12):
            raise ValueError("Factor matrix is rank-deficient; cannot symmetrically orthogonalize")
        inv_sqrt = eigvecs @ np.diag(1.0 / np.sqrt(eigvals)) @ eigvecs.T
        orth = x @ inv_sqrt
    else:
        n_rows, n_cols = x.shape
        orth = np.zeros((n_rows, n_cols), dtype="float64")
        for j in range(n_cols):
            v = x[:, j].copy()
            for k in range(j):
                u = orth[:, k]
                denom = float(np.dot(u, u))
                if denom > 1e-12:
                    v = v - (float(np.dot(v, u)) / denom) * u
            std = float(np.std(v, ddof=1))
            if std <= 1e-12:
                raise ValueError(f"Column {clean.columns[j]!r} is collinear with preceding columns")
            orth[:, j] = v / std

    out = pd.DataFrame(np.nan, index=factors_df.index, columns=factors_df.columns, dtype="float64")
    out.loc[clean.index] = orth
    return out
