"""Render the README / documentation figures from the real-data snapshots in ``tests/fixtures``.

Every number drawn here is computed by the public ``factorset`` API from the
same offline Yahoo Finance / FRED / BLS snapshots the test-suite reads, so the
figures always agree with the tables in ``docs/source/examples.rst``.

Usage::

    pip install -e ".[figures]"
    python docs/make_figures.py
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import font_manager
from matplotlib.colors import LinearSegmentedColormap, to_rgb
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, FancyBboxPatch, PathPatch, Polygon
from matplotlib.path import Path as MplPath

import factorset
from factorset import (
    StyleFactorEngine,
    attribute_macro_returns,
    attribute_style_returns,
    backtest_regime_performance,
    compute_macro_betas,
    compute_style_exposure,
    detect_hidden_concentration,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
OUT_DIR = ROOT / "docs" / "source" / "_static"

# --- Design tokens (light surface) -------------------------------------------------
SURFACE = "#ffffff"
INK = "#191919"
INK2 = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
BORDER = "#e3e3e3"
WASH = "#f5f7fa"
BLUE = "#257de0"
ORANGE = "#f47230"
AQUA = "#00b894"
RED = "#ec4647"
PATH_GRAY = "#a3a3a3"
TOTAL_GRAY = "#4a4a4a"

DIVERGING = LinearSegmentedColormap.from_list(
    "factorset_diverging",
    ["#b3282a", "#ec4647", "#f7b4b4", "#efefef", "#9dc8f7", "#338ced", "#1757ac"],
)

WIDTH = 8.8  # inches; rendered at 200 dpi -> 1760 px, shown at ~880 px
PX = 0.01  # one "CSS pixel" in inches at the displayed size

_INSTALLED_FONTS = {font.name for font in font_manager.fontManager.ttflist}
plt.rcParams["font.family"] = [
    name
    for name in ("Segoe UI", "Helvetica Neue", "Arial", "DejaVu Sans")
    if name in _INSTALLED_FONTS
]

MACRO_FACTORS = ["real_rate_10y", "breakeven_inflation", "hy_credit_spread"]
MACRO_LABELS = {
    "real_rate_10y": "10-year real yield",
    "breakeven_inflation": "10-year breakeven inflation",
    "hy_credit_spread": "High-yield credit spread",
}
REGIME_HINTS = {
    "Goldilocks": "growth ↑ · inflation ↓",
    "Reflation": "growth ↑ · inflation ↑",
    "Stagflation": "growth ↓ · inflation ↑",
    "Deflation": "growth ↓ · inflation ↓",
}
ASSET_NAMES = {
    "SPY": "U.S. stocks",
    "TLT": "Long Treasuries",
    "GLD": "Gold",
    "HYG": "High-yield bonds",
}


def signed(value: float, digits: int = 2, suffix: str = "") -> str:
    """Format with an explicit sign and a true minus sign."""
    text = f"{abs(value):.{digits}f}{suffix}"
    if round(abs(value), digits) == 0:
        return text
    return ("+" if value > 0 else "−") + text


def nice_axis(values, *, step: float) -> tuple[float, float, list[float]]:
    """Return ``(vmin, vmax, ticks)`` that always include zero and enclose ``values``."""
    lo = min(0.0, float(np.min(values)))
    hi = max(0.0, float(np.max(values)))
    first = float(np.floor(lo / step) * step)
    last = float(np.ceil(hi / step) * step)
    ticks = [float(t) for t in np.arange(first, last + step / 2, step) if lo - step < t < hi + step]
    pad = 0.12 * (hi - lo)
    return lo - pad, hi + pad, [t for t in ticks if lo - pad <= t <= hi + pad]


class Canvas:
    """A fixed-width card drawn in inch coordinates measured from the top-left corner."""

    def __init__(self, height: float, title: str, subtitle: str, footer: str) -> None:
        self.w = WIDTH
        self.h = height
        self.fig = plt.figure(figsize=(self.w, self.h), dpi=200)
        self.fig.patch.set_alpha(0.0)
        self.tr = self.fig.dpi_scale_trans
        self.rect(0.01, 0.01, self.w - 0.02, self.h - 0.02, SURFACE, r=0.14, ec=BORDER, lw=0.8, z=0)
        self.text(0.42, 0.52, title, size=13.5, weight="bold")
        self.text(0.42, 0.80, subtitle, size=9, color=INK2)
        self.text(0.42, self.h - 0.22, footer, size=7.5, color=INK2)

    def _add(self, artist):
        self.fig.add_artist(artist)
        return artist

    def text(self, x, y, s, *, size=9.0, color=INK, weight="regular", ha="left", va="baseline", **kw):
        return self.fig.text(
            x / self.w, 1.0 - y / self.h, s,
            fontsize=size, color=color, fontweight=weight, ha=ha, va=va, **kw,
        )

    def rect(self, x, y, w, h, fc, *, r=0.0, ec="none", lw=0.0, z=1, alpha=None):
        """Rectangle with its top-left corner at ``(x, y)``."""
        style = f"round,pad=0,rounding_size={r}" if r > 0 else "square,pad=0"
        return self._add(
            FancyBboxPatch(
                (x, self.h - y - h), w, h, boxstyle=style, fc=fc, ec=ec, lw=lw,
                transform=self.tr, zorder=z, alpha=alpha,
            )
        )

    def line(self, x0, y0, x1, y1, *, color=GRID, lw=0.72, ls="-", z=2):
        return self._add(
            Line2D(
                [x0, x1], [self.h - y0, self.h - y1], color=color, lw=lw, ls=ls,
                transform=self.tr, zorder=z, solid_capstyle="round",
            )
        )

    def polyline(self, xs, ys, *, color, lw=1.44, z=3):
        return self._add(
            Line2D(
                list(xs), [self.h - y for y in ys], color=color, lw=lw, transform=self.tr,
                zorder=z, solid_capstyle="round", solid_joinstyle="round",
            )
        )

    def dot(self, x, y, radius, fc, *, ring=2 * PX, z=5):
        if ring:
            self._add(Circle((x, self.h - y), radius + ring, fc=SURFACE, ec="none",
                             transform=self.tr, zorder=z))
        return self._add(Circle((x, self.h - y), radius, fc=fc, ec="none",
                                transform=self.tr, zorder=z + 0.1))

    def hbar(self, x_base, x_end, y_center, color, *, thick=0.2, r=4 * PX, z=3):
        """Horizontal bar: square at the baseline, rounded at the data end."""
        length = abs(x_end - x_base)
        if length < 0.012:
            x_end = x_base + (0.012 if x_end >= x_base else -0.012)
            length = 0.012
        s = 1.0 if x_end >= x_base else -1.0
        r = min(r, length, thick / 2)
        yc = self.h - y_center
        lo, hi = yc - thick / 2, yc + thick / 2
        verts = [
            (x_base, lo), (x_end - s * r, lo), (x_end, lo), (x_end, lo + r),
            (x_end, hi - r), (x_end, hi), (x_end - s * r, hi), (x_base, hi), (x_base, lo),
        ]
        codes = [
            MplPath.MOVETO, MplPath.LINETO, MplPath.CURVE3, MplPath.CURVE3,
            MplPath.LINETO, MplPath.CURVE3, MplPath.CURVE3, MplPath.LINETO, MplPath.CLOSEPOLY,
        ]
        return self._add(PathPatch(MplPath(verts, codes), fc=color, ec="none",
                                   transform=self.tr, zorder=z))

    def arrow(self, x, y, size=0.09, color=AXIS):
        """Small right-pointing chevron centred at ``(x, y)``."""
        yc = self.h - y
        pts = [(x - size * 0.5, yc + size), (x + size * 0.6, yc), (x - size * 0.5, yc - size)]
        return self._add(Polygon(pts, closed=True, fc=color, ec="none", transform=self.tr, zorder=3))

    def save(self, name: str) -> Path:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        path = OUT_DIR / name
        self.fig.savefig(path, dpi=200, transparent=True)
        plt.close(self.fig)
        return path


# --- Data ---------------------------------------------------------------------------
def load() -> dict:
    """Compute every plotted number from the offline real-data snapshots."""
    eq = pd.read_csv(FIXTURES / "us_equity_prices.csv", index_col=0, parse_dates=True)
    etf = pd.read_csv(FIXTURES / "etf_prices.csv", index_col=0, parse_dates=True)
    raw = pd.read_csv(FIXTURES / "macro_raw_panel.csv", index_col=0, parse_dates=True)
    regimes = pd.read_csv(FIXTURES / "macro_regime_report.csv", index_col=0, parse_dates=True)
    fundamentals = json.loads(
        (FIXTURES / "us_equity_fundamentals.json").read_text(encoding="utf-8")
    )

    macro = raw[MACRO_FACTORS]
    etf_rets = etf.pct_change().dropna(how="all").loc["2021-01-01":]

    asset_betas = compute_macro_betas(
        etf_rets[["SPY", "TLT", "GLD"]], macro, window=63, use_factor_changes=True
    ).dropna(how="all")
    betas = asset_betas.iloc[-1].unstack(level="factor").reindex(["SPY", "TLT", "GLD"])

    bond_like = ["TLT", "IEF", "LQD", "VNQ", "XLU"]
    etf_betas = compute_macro_betas(
        etf_rets[bond_like], macro, window=63, use_factor_changes=True
    ).dropna(how="all")
    loadings = etf_betas.iloc[-1].unstack(level="factor").reindex(bond_like)
    weights_a = {"TLT": 0.50, "IEF": 0.50}
    weights_b = {"LQD": 0.50, "VNQ": 0.25, "XLU": 0.25}
    hidden = detect_hidden_concentration(weights_a, weights_b, loadings)

    universe = [c for c in eq.columns if c != "SPY"]
    end = eq.index[-1]
    styles = StyleFactorEngine().build_style_panels(
        universe, start="2025-01-01", end=end,
        prices=eq[universe], benchmark=eq["SPY"], fundamentals=fundamentals,
    )
    weights = {"AAPL": 0.25, "MSFT": 0.25, "NVDA": 0.25, "AMZN": 0.25}
    exposure = compute_style_exposure(weights, styles, as_of=end)
    stock_rets = eq[universe].pct_change().dropna(how="all").loc["2025-01-01":end]
    attribution = attribute_style_returns(weights, stock_rets, styles, link_method="carino")

    perf = backtest_regime_performance(
        etf_rets[["SPY", "TLT", "GLD", "HYG"]], regimes["macro_regime"], lag_regime_days=1
    )

    # 2022 drawdown of a 60/40 portfolio, attributed with betas known the day before
    all_rets = etf.pct_change().dropna(how="all")
    first_2022 = all_rets.index.get_loc(all_rets.loc["2022"].index[0])
    window = 63
    rets_2022 = all_rets.iloc[first_2022 - window :].loc[:"2022-12-31"]
    drawdown_factors = ["real_rate_10y", "breakeven_inflation"]
    drawdown_weights = {"SPY": 0.60, "TLT": 0.40}
    drawdown = attribute_macro_returns(
        drawdown_weights, rets_2022, raw[drawdown_factors].loc[:"2022-12-31"],
        window=window, link_method="carino",
    )

    return {
        "drawdown": drawdown,
        "drawdown_weights": drawdown_weights,
        "real_yield_2022": raw["real_rate_10y"].loc["2021-12-31":"2022-12-31"].dropna(),
        "regimes": regimes,
        "betas": betas,
        "betas_asof": asset_betas.index[-1],
        "hidden": hidden,
        "weights_a": weights_a,
        "weights_b": weights_b,
        "hidden_asof": etf_betas.index[-1],
        "universe": universe,
        "weights": weights,
        "exposure": exposure,
        "attribution": attribution,
        "perf": perf,
        "perf_start": etf_rets.index[0],
        "perf_end": etf_rets.index[-1],
    }


def footer(asof: pd.Timestamp, sources: str) -> str:
    return (
        f"Real data: {sources} · through {asof:%Y-%m-%d} · "
        f"factorset {factorset.__version__} · reproduce with docs/make_figures.py"
    )


# --- Figures ------------------------------------------------------------------------
def fig_overview() -> Path:
    c = Canvas(
        4.25,
        "factorset in one picture",
        "Free public data in, macro and style factors out, portfolio answers at the end.",
        "Point-in-time by design: release lags for macro data, a 60-day filing lag for "
        "fundamentals, lagged exposures and regimes in every backtest.",
    )
    top, bottom = 1.42, 3.72
    cols = [(0.42, 2.0), (2.82, 2.2), (5.42, 2.96)]
    heads = ["1 · Free public data", "2 · Factors", "3 · Portfolio analytics"]
    for (x, w), head in zip(cols, heads, strict=True):
        c.text(x, top - 0.14, head, size=9.5, weight="bold", color=BLUE)
        c.rect(x, top, w, bottom - top, WASH, r=0.08)
    for x in (2.62, 5.22):
        c.arrow(x, (top + bottom) / 2, size=0.1)

    # Column 1: data sources
    x, w = cols[0]
    sources = [
        ("Yahoo Finance", "prices · fundamentals"),
        ("FRED", "rates · credit · liquidity"),
        ("BLS", "jobs · CPI · PPI · wages"),
    ]
    box_h, gap = 0.56, 0.1
    y = top + 0.14
    for name, hint in sources:
        c.rect(x + 0.14, y, w - 0.28, box_h, SURFACE, r=0.06, ec=BORDER, lw=0.72, z=2)
        c.text(x + 0.3, y + 0.25, name, size=9.5, weight="bold")
        c.text(x + 0.3, y + 0.44, hint, size=8, color=INK2)
        y += box_h + gap
    c.text(x + w / 2, bottom - 0.12, "no API key needed", size=8, color=INK2, ha="center")

    # Column 2: factor families
    x, w = cols[1]
    y = top + 0.14
    c.rect(x + 0.14, y, w - 0.28, 1.08, SURFACE, r=0.06, ec=BORDER, lw=0.72, z=2)
    c.text(x + 0.3, y + 0.27, "25 macro factors", size=9.5, weight="bold")
    pillars = [("Growth", 8), ("Inflation", 7), ("Liquidity & policy", 7), ("Risk & cross-asset", 3)]
    for i, (name, n) in enumerate(pillars):
        yy = y + 0.48 + i * 0.165
        c.text(x + 0.3, yy, name, size=8, color=INK2)
        c.text(x + w - 0.3, yy, str(n), size=8, color=INK2, ha="right")
    y += 1.08 + 0.1
    c.rect(x + 0.14, y, w - 0.28, 0.84, SURFACE, r=0.06, ec=BORDER, lw=0.72, z=2)
    c.text(x + 0.3, y + 0.27, "6 U.S. equity style factors", size=9.5, weight="bold")
    c.text(x + 0.3, y + 0.48, "size · momentum · volatility", size=8, color=INK2)
    c.text(x + 0.3, y + 0.645, "beta · value · quality", size=8, color=INK2)

    # Column 3: analytics
    x, w = cols[2]
    items = [
        ("Regime", "which of 4 macro states are we in?"),
        ("Exposure", "what is my portfolio sensitive to?"),
        ("Attribution", "where did the return come from?"),
        ("Backtest", "did the factor or regime matter?"),
        ("Diagnostics", "is the same bet hiding twice?"),
    ]
    row_h = (bottom - top - 0.28) / len(items)
    for i, (name, question) in enumerate(items):
        yy = top + 0.14 + i * row_h
        if i:
            c.line(x + 0.14, yy, x + w - 0.14, yy, color=GRID)
        c.text(x + 0.2, yy + row_h / 2 + 0.035, name, size=9.5, weight="bold")
        c.text(x + 1.1, yy + row_h / 2 + 0.035, question, size=8, color=INK2)
    return c.save("overview.png")


def fig_regime_map(d: dict) -> Path:
    reg = d["regimes"]
    latest = reg.iloc[-1]
    asof = reg.index[-1]
    regime = str(latest["macro_regime"])
    c = Canvas(
        5.0,
        "Where is the U.S. economy right now?",
        "25 macro factors are boiled down to a growth score and an inflation score "
        "(0 = the past year's average).",
        footer(asof, "Yahoo Finance, FRED, BLS"),
    )

    # Quadrant map, scaled to the twelve-month path it has to hold
    monthly = reg[["growth", "inflation"]].resample("ME").last().tail(13)
    lim = max(1.5, float(np.ceil(monthly.abs().to_numpy().max() * 1.25 * 2) / 2))
    left, top, size_x, size_y = 0.95, 1.12, 3.9, 3.0
    sx = lambda v: left + (v + lim) / (2 * lim) * size_x
    sy = lambda v: top + (lim - v) / (2 * lim) * size_y
    quads = {
        "Goldilocks": (left, top),
        "Reflation": (left + size_x / 2, top),
        "Deflation": (left, top + size_y / 2),
        "Stagflation": (left + size_x / 2, top + size_y / 2),
    }
    for name, (qx, qy) in quads.items():
        here = name == regime
        c.rect(qx + PX, qy + PX, size_x / 2 - 2 * PX, size_y / 2 - 2 * PX,
               BLUE if here else WASH, alpha=0.10 if here else 1.0)
        right_side = qx > left
        lower = qy > top
        tx = qx + size_x / 2 - 0.1 if right_side else qx + 0.1
        ty = qy + size_y / 2 - 0.26 if lower else qy + 0.2
        c.text(tx, ty, name, size=9.5, weight="bold", ha="right" if right_side else "left")
        c.text(tx, ty + 0.16, REGIME_HINTS[name], size=7.5, color=INK2,
               ha="right" if right_side else "left")
    c.line(sx(0), top, sx(0), top + size_y, color=AXIS)
    c.line(left, sy(0), left + size_x, sy(0), color=AXIS)
    for tick in range(-int(lim - 0.25), int(lim - 0.25) + 1):
        c.text(sx(tick), top + size_y + 0.16, signed(tick, 0), size=7.5, color=INK2, ha="center")
        c.text(left - 0.08, sy(tick) + 0.035, signed(tick, 0), size=7.5, color=INK2, ha="right")
    c.text(left + size_x / 2, top + size_y + 0.37, "Inflation score  →  hotter",
           size=8, color=INK2, ha="center")
    c.text(left - 0.42, top + size_y / 2, "Growth score  →  stronger", size=8, color=INK2,
           ha="center", va="center", rotation=90)

    # Twelve-month path (month-end points) ending at the latest observation
    xs = [sx(v) for v in monthly["inflation"]]
    ys = [sy(v) for v in monthly["growth"]]
    c.polyline(xs, ys, color=PATH_GRAY, lw=1.2)
    for px_, py_ in zip(xs[:-1], ys[:-1], strict=True):
        c.dot(px_, py_, 0.028, PATH_GRAY, ring=PX)
    first = monthly.index[0]
    c.text(xs[0] - 0.08, ys[0] + 0.15, f"{first:%b %Y}", size=7.5, color=INK2, ha="right")
    c.dot(xs[-1], ys[-1], 0.065, BLUE)
    c.text(xs[-1] + 0.13, ys[-1] - 0.1, f"{asof:%b %d, %Y}", size=8.5, weight="bold")

    # Right panel: verdict and pillar scores
    rx = 5.55
    c.text(rx, 1.3, "Current regime", size=8.5, color=INK2)
    c.text(rx, 1.68, regime, size=20, weight="bold")
    g, i = float(latest["growth"]), float(latest["inflation"])
    c.text(rx, 1.93, f"growth {signed(g)} · inflation {signed(i)}", size=8.5, color=INK2)

    c.text(rx, 2.5, "Today's four pillar scores", size=9.5, weight="bold")
    pillars = [("Growth", "growth"), ("Inflation", "inflation"),
               ("Liquidity", "liquidity"), ("Risk appetite", "risk_appetite")]
    zero, half, span = rx + 1.95, 0.72, 1.2
    c.line(zero, 2.66, zero, 2.66 + len(pillars) * 0.36, color=AXIS)
    for k, (label, col) in enumerate(pillars):
        yy = 2.86 + k * 0.36
        v = float(latest[col])
        c.text(rx, yy + 0.035, label, size=8.5)
        end = zero + max(-1.0, min(1.0, v / span)) * half
        c.hbar(zero, end, yy, BLUE, thick=0.16)
        c.text(end + (0.06 if v >= 0 else -0.06), yy + 0.035, signed(v), size=8.5,
               ha="left" if v >= 0 else "right")
    c.text(rx, 4.3, "Bars left of the line are below the one-year average.",
           size=7.5, color=INK2)
    return c.save("regime_map.png")


def fig_macro_betas(d: dict) -> Path:
    betas = d["betas"] * 100.0
    c = Canvas(
        4.65,
        "How stocks, bonds and gold react to macro moves",
        "Estimated return for each one-percentage-point rise in a macro factor "
        "(63-day rolling beta).",
        footer(d["betas_asof"], "Yahoo Finance, FRED"),
    )
    assets = [("SPY", "U.S. stocks", BLUE), ("TLT", "long Treasuries", ORANGE), ("GLD", "gold", AQUA)]
    lx = 0.42
    for ticker, name, color in assets:
        c.rect(lx, 1.07, 0.11, 0.11, color, r=0.02)
        c.text(lx + 0.17, 1.17, ticker, size=8.5, weight="bold")
        c.text(lx + 0.47, 1.17, name, size=8.5, color=INK2)
        lx += 1.75
    _grouped_bars(c, betas, [a[0] for a in assets], [a[2] for a in assets],
                  top=1.45, x0=3.0, x1=8.0)
    return c.save("macro_betas.png")


def _grouped_bars(c, table, rows, colors, *, top, x0, x1) -> float:
    """Draw grouped horizontal bars (one group per macro factor); return the bottom y."""
    vmin, vmax, ticks = nice_axis(table.loc[rows, MACRO_FACTORS].to_numpy(), step=10.0)
    sx = lambda v: x0 + (v - vmin) / (vmax - vmin) * (x1 - x0)
    thick, step = 0.17, 0.19
    group_h = len(rows) * step + 0.3
    bottom = top + len(MACRO_FACTORS) * group_h - 0.12
    for tick in ticks:
        c.line(sx(tick), top, sx(tick), bottom, color=AXIS if tick == 0 else GRID, z=1.5)
        c.text(sx(tick), bottom + 0.17, signed(tick, 0, "%"), size=7.5, color=INK2, ha="center")
    for g, factor in enumerate(MACRO_FACTORS):
        gy = top + g * group_h
        c.text(0.42, gy + group_h / 2 - 0.02, MACRO_LABELS[factor], size=9, weight="bold")
        c.text(0.42, gy + group_h / 2 + 0.15, "rises 1 percentage point", size=7.5, color=INK2)
        for k, (row, color) in enumerate(zip(rows, colors, strict=True)):
            yy = gy + 0.14 + k * step
            v = float(table.loc[row, factor])
            c.hbar(sx(0), sx(v), yy, color, thick=thick)
            c.text(sx(v) + (0.06 if v >= 0 else -0.06), yy + 0.033, signed(v, 1, "%"),
                   size=8, ha="left" if v >= 0 else "right")
    return bottom


def fig_hidden_concentration(d: dict) -> Path:
    hc = d["hidden"]
    comp = hc.comparison * 100.0
    table = pd.DataFrame({"A": comp["exposure_a"], "B": comp["exposure_b"]}).T
    c = Canvas(
        5.05,
        "Nothing in common on paper — the same macro bet underneath",
        "Portfolio A is all Treasuries; portfolio B holds none. Both lose when real yields "
        "or inflation expectations rise.",
        footer(d["hidden_asof"], "Yahoo Finance, FRED"),
    )

    def holdings(w: dict) -> str:
        return " · ".join(f"{t} {v:.0%}" for t, v in w.items())

    for k, (label, w, color) in enumerate(
        [("Portfolio A", d["weights_a"], BLUE), ("Portfolio B", d["weights_b"], ORANGE)]
    ):
        lx = 0.42 + k * 3.3
        c.rect(lx, 1.07, 0.11, 0.11, color, r=0.02)
        c.text(lx + 0.17, 1.17, label, size=8.5, weight="bold")
        c.text(lx + 0.95, 1.17, holdings(w), size=8.5, color=INK2)

    # Stat tiles
    tiles = [
        ("Holdings in common", f"{hc.holdings_overlap:.0%}", "share of weight held by both"),
        ("Macro-exposure similarity", f"{hc.factor_cosine:.2f}", "cosine · 1.00 = same direction"),
    ]
    for k, (label, value, hint) in enumerate(tiles):
        ty = 1.5 + k * 1.42
        c.rect(0.42, ty, 2.3, 1.26, WASH, r=0.08)
        c.text(0.6, ty + 0.3, label, size=8.5, color=INK2)
        c.text(0.6, ty + 0.82, value, size=26, weight="bold")
        c.text(0.6, ty + 1.07, hint, size=7.5, color=INK2)

    bottom = _grouped_bars_right(c, table, top=1.5)
    c.text(8.3, bottom + 0.4, "Estimated return for each one-percentage-point rise "
           "(63-day rolling beta)", size=7.5, color=INK2, ha="right")
    return c.save("hidden_concentration.png")


def _grouped_bars_right(c, table, *, top) -> float:
    """Two-series grouped bars in the right-hand two-thirds of the hidden-concentration card."""
    x0, x1 = 5.1, 8.3
    vmin, vmax, ticks = nice_axis(table[MACRO_FACTORS].to_numpy(), step=5.0)
    sx = lambda v: x0 + (v - vmin) / (vmax - vmin) * (x1 - x0)
    thick, step, group_h = 0.18, 0.22, 0.9
    bottom = top + len(MACRO_FACTORS) * group_h - 0.1
    for tick in ticks:
        c.line(sx(tick), top, sx(tick), bottom, color=AXIS if tick == 0 else GRID, z=1.5)
        c.text(sx(tick), bottom + 0.17, signed(tick, 0, "%"), size=7.5, color=INK2, ha="center")
    for g, factor in enumerate(MACRO_FACTORS):
        gy = top + g * group_h
        c.text(3.1, gy + 0.36, MACRO_LABELS[factor], size=9, weight="bold")
        c.text(3.1, gy + 0.53, "rises 1 percentage point", size=7.5, color=INK2)
        for k, (row, color) in enumerate([("A", BLUE), ("B", ORANGE)]):
            yy = gy + 0.3 + k * step
            v = float(table.loc[row, factor])
            c.hbar(sx(0), sx(v), yy, color, thick=thick)
            c.text(sx(v) + (0.06 if v >= 0 else -0.06), yy + 0.033, signed(v, 1, "%"),
                   size=8, ha="left" if v >= 0 else "right")
    return bottom


def fig_style_attribution(d: dict) -> Path:
    exposure = d["exposure"]
    attr = d["attribution"]
    summary = attr.summary * 100.0
    factors = [f for f in summary.index if f not in ("residual", "portfolio_return")]
    tickers = " · ".join(d["weights"])
    c = Canvas(
        4.75,
        "What is this portfolio tilted toward, and what drove its return?",
        f"Equal-weight {tickers}, measured against a {len(d['universe'])}-stock "
        "U.S. large-cap universe.",
        footer(attr.end, "Yahoo Finance prices and annual statements"),
    )

    # Left: style tilt
    c.text(0.42, 1.3, f"Style tilt on {exposure.name:%Y-%m-%d}", size=9.5, weight="bold")
    c.text(0.42, 1.47, "z-score vs. the universe · 0 = average stock", size=7.5, color=INK2)
    x0, x1 = 1.3, 3.6
    vmin, vmax, _ = nice_axis(exposure[factors].to_numpy(), step=0.5)
    sx = lambda v: x0 + (v - vmin) / (vmax - vmin) * (x1 - x0)
    row0, step = 1.84, 0.33
    c.line(sx(0), row0 - 0.2, sx(0), row0 + (len(factors) - 1) * step + 0.2, color=AXIS)
    for k, name in enumerate(factors):
        yy = row0 + k * step
        v = float(exposure[name])
        c.text(0.42, yy + 0.035, name.capitalize(), size=8.5)
        c.hbar(sx(0), sx(v), yy, BLUE, thick=0.17)
        c.text(sx(v) + (0.06 if v >= 0 else -0.06), yy + 0.035, signed(v), size=8,
               ha="left" if v >= 0 else "right")

    # Right: waterfall
    lx = 4.45
    c.text(lx, 1.3, f"Return attribution, {attr.start:%Y-%m-%d} to {attr.end:%Y-%m-%d}",
           size=9.5, weight="bold")
    c.text(lx, 1.47, "residual + six style contributions = total return, exactly",
           size=7.5, color=INK2)
    rows = [("Market + stock-specific", float(summary["residual"]))]
    rows += [(name.capitalize(), float(summary[name])) for name in factors]
    total = float(summary["portfolio_return"])
    running = np.concatenate([[0.0], np.cumsum([v for _, v in rows])])
    lo, hi = min(running.min(), 0.0), max(running.max(), total)
    wx0, wx1 = 6.35, 7.85
    wsx = lambda v: wx0 + (v - lo) / (hi - lo) * (wx1 - wx0)
    wstep = 0.33
    c.line(wsx(0), row0 - 0.2, wsx(0), row0 + len(rows) * wstep + 0.2, color=AXIS, z=1.5)
    for k, (label, v) in enumerate(rows):
        yy = row0 + k * wstep
        a, b = running[k], running[k + 1]
        c.text(lx, yy + 0.035, label, size=8.5)
        c.hbar(wsx(a), wsx(b), yy, BLUE if v >= 0 else RED, thick=0.17)
        c.line(wsx(b), yy - 0.085, wsx(b), yy + wstep - 0.085, color=AXIS, z=2.5)
        c.text(wsx(b) + (0.06 if v >= 0 else -0.06), yy + 0.035, signed(v, 2, "%"), size=8,
               ha="left" if v >= 0 else "right")
    yy = row0 + len(rows) * wstep
    c.line(lx, yy - wstep / 2, 8.38, yy - wstep / 2, color=GRID)
    c.text(lx, yy + 0.035, "Total return", size=8.5, weight="bold")
    c.hbar(wsx(0), wsx(total), yy, TOTAL_GRAY, thick=0.17)
    c.text(wsx(total) + 0.06, yy + 0.035, signed(total, 2, "%"), size=8, weight="bold")
    return c.save("style_attribution.png")


def fig_drawdown_attribution(d: dict) -> Path:
    attr = d["drawdown"]
    summary = attr.summary * 100.0
    total = float(summary["portfolio_return"])
    ry = d["real_yield_2022"]
    holdings = " · ".join(f"{t} {v:.0%}" for t, v in d["drawdown_weights"].items())
    c = Canvas(
        4.75,
        f"Why did a 60/40 portfolio lose {abs(total):.1f}% in {attr.end:%Y}?",
        f"{holdings}. Most of the loss traces to a single macro factor: the jump in real yields.",
        footer(attr.end, "Yahoo Finance, FRED"),
    )

    # Left: the macro move itself
    c.text(0.42, 1.3, f"10-year real yield, {attr.end:%Y}", size=9.5, weight="bold")
    c.text(0.42, 1.47, "TIPS yield, percent", size=7.5, color=INK2)
    x0, x1, y_top, y_bot = 0.85, 3.25, 1.8, 4.0
    vmin, vmax, ticks = nice_axis(ry.to_numpy(), step=1.0)
    days = (ry.index - ry.index[0]).days.to_numpy()
    sx = lambda t: x0 + t / days[-1] * (x1 - x0)
    sy = lambda v: y_bot - (v - vmin) / (vmax - vmin) * (y_bot - y_top)
    for tick in ticks:
        c.line(x0, sy(tick), x1, sy(tick), color=AXIS if tick == 0 else GRID, z=1.5)
        c.text(x0 - 0.08, sy(tick) + 0.035, signed(tick, 0, "%"), size=7.5, color=INK2, ha="right")
    for month in (1, 4, 7, 10):
        stamp = pd.Timestamp(year=attr.end.year, month=month, day=1)
        c.text(sx((stamp - ry.index[0]).days), y_bot + 0.2, f"{stamp:%b}", size=7.5,
               color=INK2, ha="center")
    c.polyline([sx(t) for t in days], [sy(v) for v in ry], color=BLUE)
    c.dot(sx(days[0]), sy(ry.iloc[0]), 0.045, BLUE)
    c.dot(sx(days[-1]), sy(ry.iloc[-1]), 0.045, BLUE)
    c.text(sx(days[0]) + 0.02, sy(ry.iloc[0]) + 0.24, signed(float(ry.iloc[0]), 2, "%"), size=8.5)
    c.text(sx(days[-1]) + 0.1, sy(ry.iloc[-1]) + 0.035, signed(float(ry.iloc[-1]), 2, "%"),
           size=8.5, weight="bold")

    # Right: waterfall of the portfolio's return
    lx = 4.45
    c.text(lx, 1.3, f"Where the {signed(total, 2, '%')} came from", size=9.5, weight="bold")
    c.text(lx, 1.47, "sensitivities estimated only from the prior 63 days · adds up exactly",
           size=7.5, color=INK2)
    labels = {
        "real_rate_10y": ("10-year real yield", "rose " + f"{ry.iloc[-1] - ry.iloc[0]:.2f} points"),
        "breakeven_inflation": ("Breakeven inflation", "inflation expectations"),
        "residual": ("Everything else", "not explained by the two factors"),
    }
    rows = [(key, float(summary[key])) for key in labels]
    running = np.concatenate([[0.0], np.cumsum([v for _, v in rows])])
    lo, hi = min(running.min(), total, 0.0), max(running.max(), 0.0)
    wx0, wx1 = 6.55, 8.25
    wsx = lambda v: wx0 + (v - lo) / (hi - lo) * (wx1 - wx0)
    row0, wstep = 1.95, 0.52
    c.line(wsx(0), row0 - 0.25, wsx(0), row0 + len(rows) * wstep + 0.22, color=AXIS, z=1.5)
    for k, (key, v) in enumerate(rows):
        yy = row0 + k * wstep
        a, b = running[k], running[k + 1]
        c.text(lx, yy + 0.0, labels[key][0], size=8.5)
        c.text(lx, yy + 0.15, labels[key][1], size=7.5, color=INK2)
        c.hbar(wsx(a), wsx(b), yy, BLUE if v >= 0 else RED, thick=0.2)
        c.line(wsx(b), yy - 0.1, wsx(b), yy + wstep - 0.1, color=AXIS, z=2.5)
        c.text(wsx(b) + (0.06 if v >= 0 else -0.06), yy + 0.035, signed(v, 2, "%"), size=8.5,
               ha="left" if v >= 0 else "right")
    yy = row0 + len(rows) * wstep
    c.line(lx, yy - wstep / 2, 8.38, yy - wstep / 2, color=GRID)
    c.text(lx, yy + 0.035, f"Total return, {attr.end:%Y}", size=8.5, weight="bold")
    c.hbar(wsx(0), wsx(total), yy, TOTAL_GRAY, thick=0.2)
    c.text(wsx(total) - 0.06, yy + 0.035, signed(total, 2, "%"), size=8.5, weight="bold", ha="right")
    return c.save("drawdown_attribution.png")


def fig_regime_performance(d: dict) -> Path:
    perf = d["perf"]
    regimes = list(dict.fromkeys(perf.index.get_level_values("regime")))
    assets = list(dict.fromkeys(perf.index.get_level_values("asset")))
    c = Canvas(
        4.75,
        "What each macro regime has meant for four assets",
        f"Annualized return on the days spent in each regime, {d['perf_start']:%Y-%m} to "
        f"{d['perf_end']:%Y-%m}. The regime is the one known the day before (no look-ahead).",
        footer(d["perf_end"], "Yahoo Finance, FRED, BLS"),
    )
    gx, gy, cw, ch, gap = 2.75, 1.62, 1.38, 0.55, 2 * PX
    scale = 40.0
    for j, asset in enumerate(assets):
        cx = gx + j * cw + cw / 2
        c.text(cx, gy - 0.3, asset, size=9.5, weight="bold", ha="center")
        c.text(cx, gy - 0.13, ASSET_NAMES.get(asset, ""), size=7.5, color=INK2, ha="center")
    for i, regime in enumerate(regimes):
        ry = gy + i * ch
        days = int(perf.loc[(regime, assets[0]), "n_days"])
        c.text(0.42, ry + ch / 2 - 0.02, regime, size=9.5, weight="bold")
        c.text(0.42, ry + ch / 2 + 0.15, f"{REGIME_HINTS.get(regime, '')} · {days} days",
               size=7.5, color=INK2)
        for j, asset in enumerate(assets):
            v = float(perf.loc[(regime, asset), "ann_return"]) * 100.0
            rgba = DIVERGING(0.5 + 0.5 * max(-1.0, min(1.0, v / scale)))
            c.rect(gx + j * cw + gap / 2, ry + gap / 2, cw - gap, ch - gap, rgba, r=0.04)
            red, green, blue = to_rgb(rgba)
            dark = 0.2126 * red + 0.7152 * green + 0.0722 * blue < 0.45
            c.text(gx + j * cw + cw / 2, ry + ch / 2 + 0.04, signed(v, 1, "%"), size=9.5,
                   color="#ffffff" if dark else INK, ha="center", weight="bold" if dark else "regular")

    # Colour scale
    ly = gy + len(regimes) * ch + 0.27
    lx0, lw_ = gx + cw * 1.0, cw * 2.0
    steps = 40
    for s in range(steps):
        c.rect(lx0 + s * lw_ / steps, ly, lw_ / steps + 0.005, 0.09, DIVERGING(s / (steps - 1)))
    for frac, label in ((0.0, f"−{scale:.0f}% a year"), (0.5, "0"), (1.0, f"+{scale:.0f}% a year")):
        c.text(lx0 + frac * lw_, ly + 0.26, label, size=7.5, color=INK2, ha="center")
    return c.save("regime_performance.png")


def main() -> None:
    data = load()
    paths = [
        fig_overview(),
        fig_drawdown_attribution(data),
        fig_regime_map(data),
        fig_macro_betas(data),
        fig_hidden_concentration(data),
        fig_style_attribution(data),
        fig_regime_performance(data),
    ]
    for path in paths:
        print(path.relative_to(ROOT))


if __name__ == "__main__":
    main()
