"""Command-line interface for CurveKit."""

from __future__ import annotations

import argparse

from .core import calculate_spread_metrics_by_curve, load_curve_csv


def _tenor_label(value: float) -> str:
    if value == 0.25:
        return "3M"
    if value == 0.5:
        return "6M"
    if value == 1.0:
        return "1Y"
    return f"{value:g}Y"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Calculate configurable yield-curve spreads from CSV data."
    )
    parser.add_argument("csv_file", help="CSV containing date, maturity_years, yield_pct")
    parser.add_argument(
        "--short-tenor", type=float, default=2.0,
        help="short maturity in years (default: 2)",
    )
    parser.add_argument(
        "--long-tenor", type=float, default=10.0,
        help="long maturity in years (default: 10)",
    )
    args = parser.parse_args()

    metrics_by_curve = calculate_spread_metrics_by_curve(
        load_curve_csv(args.csv_file), args.short_tenor, args.long_tenor
    )
    if not any(metrics_by_curve.values()):
        print(
            f"No dates contain both {args.short_tenor:g}-year and "
            f"{args.long_tenor:g}-year observations."
        )
        return

    for curve, metrics_by_date in metrics_by_curve.items():
        if not metrics_by_date:
            continue
        label = curve.curve_name or "unnamed curve"
        print(f"\n{curve.market} | {curve.curve_type.upper()} | {label}")
        short_label = _tenor_label(args.short_tenor)
        long_label = _tenor_label(args.long_tenor)
        print(
            f"Date        {short_label} (%)  {long_label} (%)  "
            "Spread (bp)  Status      Change (bp)"
        )
        for metric in metrics_by_date.values():
            change = (
                "—"
                if metric.change_from_previous_bps is None
                else f"{metric.change_from_previous_bps:>11.1f}"
            )
            status = "INVERTED" if metric.is_inverted else "normal"
            print(
                f"{metric.date}  {metric.short_yield_pct:>7.3f}  "
                f"{metric.long_yield_pct:>7.3f}  {metric.spread_bps:>10.1f}  "
                f"{status:>8}  {change}"
            )


if __name__ == "__main__":
    main()
