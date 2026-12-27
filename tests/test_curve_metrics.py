"""Tests for CurveKit's core calculations."""

import unittest
from datetime import date

from curvekit import (
    CurveObservation,
    calculate_curve_metrics,
    load_curve_csv,
)


class CurveMetricsTests(unittest.TestCase):
    def test_positive_spread_and_change(self):
        rows = [
            CurveObservation(date(2026, 1, 1), 2, 4.0),
            CurveObservation(date(2026, 1, 1), 10, 4.5),
            CurveObservation(date(2026, 1, 2), 2, 4.1),
            CurveObservation(date(2026, 1, 2), 10, 4.4),
        ]
        result = calculate_curve_metrics(rows)
        self.assertEqual(result[date(2026, 1, 1)].spread_10y_2y_bps, 50.0)
        self.assertFalse(result[date(2026, 1, 1)].is_inverted)
        self.assertAlmostEqual(
            result[date(2026, 1, 2)].change_from_previous_bps, -20.0
        )

    def test_inverted_curve(self):
        rows = [
            CurveObservation(date(2026, 1, 1), 2, 4.5),
            CurveObservation(date(2026, 1, 1), 10, 4.0),
        ]
        result = calculate_curve_metrics(rows)
        self.assertTrue(result[date(2026, 1, 1)].is_inverted)
        self.assertEqual(result[date(2026, 1, 1)].spread_10y_2y_bps, -50.0)

    def test_duplicate_tenor_is_rejected(self):
        rows = [
            CurveObservation(date(2026, 1, 1), 2, 4.0),
            CurveObservation(date(2026, 1, 1), 2, 4.1),
        ]
        with self.assertRaisesRegex(ValueError, "duplicate maturity"):
            calculate_curve_metrics(rows)

    def test_missing_required_tenor_is_skipped(self):
        rows = [CurveObservation(date(2026, 1, 1), 2, 4.0)]
        self.assertEqual(calculate_curve_metrics(rows), {})

    def test_non_positive_maturity_is_rejected(self):
        rows = [CurveObservation(date(2026, 1, 1), 0, 4.0)]
        with self.assertRaisesRegex(ValueError, "must be positive"):
            calculate_curve_metrics(rows)

    def test_csv_loader(self):
        rows = load_curve_csv("examples/sample_curve.csv")
        self.assertGreater(len(rows), 0)


if __name__ == "__main__":
    unittest.main()
