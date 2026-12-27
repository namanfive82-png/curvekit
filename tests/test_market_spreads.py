"""Tests for configurable spreads and market/curve segregation."""

import math
import tempfile
import unittest
from datetime import date
from pathlib import Path

from curvekit import (
    CurveKey,
    CurveObservation,
    calculate_spread_metrics,
    calculate_spread_metrics_by_curve,
    load_curve_csv,
)


class SpreadMetricsTests(unittest.TestCase):
    def test_custom_3m_10y_spread(self):
        rows = [
            CurveObservation(date(2026, 1, 1), 0.25, 4.00),
            CurveObservation(date(2026, 1, 1), 10, 4.25),
        ]
        metric = calculate_spread_metrics(rows, 0.25, 10)[date(2026, 1, 1)]
        self.assertEqual(metric.spread_bps, 25.0)
        self.assertEqual(metric.short_maturity_years, 0.25)
        self.assertFalse(metric.is_inverted)

    def test_custom_5y_30y_spread(self):
        rows = [
            CurveObservation(date(2026, 1, 1), 5, 4.1),
            CurveObservation(date(2026, 1, 1), 30, 4.7),
        ]
        metric = calculate_spread_metrics(rows, 5, 30)[date(2026, 1, 1)]
        self.assertAlmostEqual(metric.spread_bps, 60.0)

    def test_markets_and_curve_types_are_calculated_separately(self):
        day1, day2 = date(2026, 1, 1), date(2026, 1, 2)
        rows = [
            CurveObservation(day1, 2, 4.00, "UK", "government", "Gilts"),
            CurveObservation(day1, 10, 4.25, "UK", "government", "Gilts"),
            CurveObservation(day2, 2, 4.05, "UK", "government", "Gilts"),
            CurveObservation(day2, 10, 4.20, "UK", "government", "Gilts"),
            CurveObservation(day1, 2, 4.50, "US", "government", "Treasuries"),
            CurveObservation(day1, 10, 4.00, "US", "government", "Treasuries"),
            CurveObservation(day2, 2, 4.45, "US", "government", "Treasuries"),
            CurveObservation(day2, 10, 4.05, "US", "government", "Treasuries"),
            CurveObservation(day1, 2, 3.90, "UK", "ois", "SONIA OIS"),
            CurveObservation(day1, 10, 4.10, "UK", "ois", "SONIA OIS"),
        ]
        result = calculate_spread_metrics_by_curve(rows)
        gilt = CurveKey("UK", "government", "Gilts")
        treasury = CurveKey("US", "government", "Treasuries")
        sonia = CurveKey("UK", "ois", "SONIA OIS")
        self.assertEqual(result[gilt][day1].spread_bps, 25.0)
        self.assertEqual(result[treasury][day1].spread_bps, -50.0)
        self.assertTrue(result[treasury][day1].is_inverted)
        self.assertAlmostEqual(result[sonia][day1].spread_bps, 20.0)
        self.assertAlmostEqual(result[gilt][day2].change_from_previous_bps, -10.0)
        self.assertAlmostEqual(result[treasury][day2].change_from_previous_bps, 10.0)

    def test_single_curve_api_refuses_to_mix_curves(self):
        rows = [
            CurveObservation(date(2026, 1, 1), 2, 4.0, "UK", "government", "Gilts"),
            CurveObservation(date(2026, 1, 1), 10, 4.2, "UK", "government", "Gilts"),
            CurveObservation(date(2026, 1, 1), 2, 3.9, "UK", "ois", "SONIA"),
        ]
        with self.assertRaisesRegex(ValueError, "multiple curves"):
            calculate_spread_metrics(rows)

    def test_same_tenor_can_exist_in_different_curves(self):
        rows = [
            CurveObservation(date(2026, 1, 1), 2, 4.0, "UK", "government", "Gilts"),
            CurveObservation(date(2026, 1, 1), 2, 3.9, "UK", "ois", "SONIA"),
        ]
        self.assertEqual(len(calculate_spread_metrics_by_curve(rows)), 2)

    def test_duplicate_within_curve_is_rejected(self):
        rows = [
            CurveObservation(date(2026, 1, 1), 2, 4.0, "UK", "government", "Gilts"),
            CurveObservation(date(2026, 1, 1), 2, 4.1, "UK", "government", "Gilts"),
        ]
        with self.assertRaisesRegex(ValueError, "duplicate maturity"):
            calculate_spread_metrics_by_curve(rows)

    def test_missing_custom_tenor_pair_is_skipped(self):
        rows = [
            CurveObservation(date(2026, 1, 1), 2, 4.0),
            CurveObservation(date(2026, 1, 1), 10, 4.2),
            CurveObservation(date(2026, 1, 2), 2, 4.1),
        ]
        self.assertEqual(calculate_spread_metrics(rows, 0.25, 10), {})

    def test_non_finite_yield_is_rejected(self):
        rows = [
            CurveObservation(date(2026, 1, 1), 2, math.nan),
            CurveObservation(date(2026, 1, 1), 10, 4.2),
        ]
        with self.assertRaisesRegex(ValueError, "finite"):
            calculate_spread_metrics(rows)

    def test_bad_tenor_pair_is_rejected(self):
        rows = [CurveObservation(date(2026, 1, 1), 2, 4.0)]
        with self.assertRaisesRegex(ValueError, "less than"):
            calculate_spread_metrics(rows, 10, 2)

    def test_csv_metadata_columns_are_loaded(self):
        content = (
            "date,maturity_years,yield_pct,market,curve_type,curve_name\n"
            "2026-01-01,2,4.00,UK,government,UK Gilts\n"
            "2026-01-01,10,4.25,UK,government,UK Gilts\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "curve.csv"
            path.write_text(content, encoding="utf-8")
            rows = load_curve_csv(path)
        result = calculate_spread_metrics_by_curve(rows)
        self.assertIn(CurveKey("UK", "government", "UK Gilts"), result)

    def test_legacy_csv_format_remains_supported(self):
        content = (
            "date,maturity_years,yield_pct\n"
            "2026-01-01,2,4.00\n"
            "2026-01-01,10,4.25\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "legacy.csv"
            path.write_text(content, encoding="utf-8")
            rows = load_curve_csv(path)
        self.assertEqual(rows[0].market, "UNSPECIFIED")
        self.assertAlmostEqual(
            calculate_spread_metrics(rows)[date(2026, 1, 1)].spread_bps, 25.0
        )


if __name__ == "__main__":
    unittest.main()
