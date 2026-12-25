"""Command-line interface for ``factorset``."""

from __future__ import annotations

import click

from factorset import __version__
from factorset.macro.registry import MacroFactorEngine, list_factors


@click.group()
@click.version_option(version=__version__, prog_name="factorset")
def main() -> None:
    """factorset: Global & US macroeconomic factor toolkit (Yahoo Finance, FRED, BLS)."""


@main.command("list")
@click.option(
    "--category",
    type=str,
    default=None,
    help="Filter by category (growth, inflation, liquidity, risk).",
)
def list_cmd(category: str | None) -> None:
    """List all built-in macroeconomic factors."""
    metas = list_factors(category=category)
    if not metas:
        click.echo("No factors matched the requested category.")
        return

    click.echo(f"{'NAME':<26} {'CATEGORY':<11} {'FREQ':<9} {'LAG':<5} SOURCES")
    click.echo("-" * 82)
    for m in metas:
        sources = ", ".join(m.sources)
        click.echo(
            f"{m.name:<26} {m.category:<11} {m.frequency:<9} {m.release_lag_days:<5} {sources}"
        )


@main.command("build")
@click.option("--start", required=True, help="Start date (YYYY-MM-DD).")
@click.option("--end", default=None, help="End date (YYYY-MM-DD). Defaults to today.")
@click.option(
    "--factors",
    default=None,
    help="Comma-separated factor names. Omit to build all built-in factors.",
)
@click.option("--standardize/--raw", default=False, help="Apply rolling z-score standardization.")
@click.option("--window", default=252, show_default=True, help="Rolling z-score window.")
@click.option("--no-lag", is_flag=True, help="Disable point-in-time release lag shift.")
@click.option("--cache-dir", default=None, help="Optional local cache directory.")
@click.option("--output", "-o", default=None, help="Optional CSV path to save the factor panel.")
def build_cmd(
    start: str,
    end: str | None,
    factors: str | None,
    standardize: bool,
    window: int,
    no_lag: bool,
    cache_dir: str | None,
    output: str | None,
) -> None:
    """Build a point-in-time macroeconomic factor panel."""
    factor_list = [f.strip() for f in factors.split(",") if f.strip()] if factors else None
    engine = MacroFactorEngine(cache_dir=cache_dir)
    panel = engine.build_panel(
        start=start,
        end=end,
        factors=factor_list,
        apply_lag=not no_lag,
        standardize=standardize,
        zscore_window=window,
    )
    if output:
        panel.to_csv(output)
        click.echo(f"Saved factor panel ({panel.shape[0]} rows x {panel.shape[1]} cols) to {output}")
    else:
        click.echo(panel.tail(10).to_string())


@main.command("regime")
@click.option("--start", required=True, help="Start date (YYYY-MM-DD).")
@click.option("--end", default=None, help="End date (YYYY-MM-DD). Defaults to today.")
@click.option("--window", default=252, show_default=True, help="Rolling z-score window.")
@click.option("--cache-dir", default=None, help="Optional local cache directory.")
@click.option("--output", "-o", default=None, help="Optional CSV path to save regime history.")
def regime_cmd(
    start: str,
    end: str | None,
    window: int,
    cache_dir: str | None,
    output: str | None,
) -> None:
    """Compute composite macro pillar scores and 4-quadrant macro regime."""
    engine = MacroFactorEngine(cache_dir=cache_dir)
    report = engine.build_regime_report(start=start, end=end, zscore_window=window)
    if output:
        report.to_csv(output)
        click.echo(f"Saved macro regime report to {output}")
    else:
        click.echo(report.tail(10).to_string())


if __name__ == "__main__":
    main()
