"""Command-line interface for CurveKit."""

from __future__ import annotations

import argparse

from .core import calculate_curve_metrics, load_curve_csv


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Calculate basic 2s10s government-bond yield curve metrics."
    )
    parser.add_argument("csv_file", help="CSV containing date, maturity_years, yield_pct")
    args = parser.parse_args()

    metrics_by_date = calculate_curve_metrics(load_curve_csv(args.csv_file))
    if not metrics_by_date:
        print("No dates contain both 2-year and 10-year observations.")
        return

    print("Date        2Y (%)   10Y (%)   2s10s (bp)   Inverted   Change (bp)")
    for metric in metrics_by_date.values():
        change = (
            "—"
            if metric.change_from_previous_bps is None
            else f"{metric.change_from_previous_bps:>11.1f}"
        )
        print(
            f"{metric.date}  {metric.yield_2y_pct:>6.3f}  "
            f"{metric.yield_10y_pct:>7.3f}  "
            f"{metric.spread_10y_2y_bps:>10.1f}  "
            f"{str(metric.is_inverted):>8}  {change}"
        )


if __name__ == "__main__":
    main()
