"""Core yield curve calculations and CSV input handling."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class CurveObservation:
    """One yield observation for a given date and maturity."""

    date: date
    maturity_years: float
    yield_pct: float


@dataclass(frozen=True)
class CurveMetrics:
    """Descriptive 2s10s metrics for one observation date."""

    date: date
    yield_2y_pct: float
    yield_10y_pct: float
    spread_10y_2y_bps: float
    is_inverted: bool
    change_from_previous_bps: float | None = None


def calculate_curve_metrics(
    observations: Iterable[CurveObservation],
) -> dict[date, CurveMetrics]:
    """Calculate the 2s10s spread and change for each date.

    Yields are expressed in percentage points. The spread is converted to
    basis points: (10-year yield - 2-year yield) * 100.
    """
    grouped: dict[date, dict[float, float]] = {}
    for item in observations:
        if item.maturity_years <= 0:
            raise ValueError("maturity_years must be positive")
        if item.date not in grouped:
            grouped[item.date] = {}
        if item.maturity_years in grouped[item.date]:
            raise ValueError(
                f"duplicate maturity {item.maturity_years} for {item.date}"
            )
        grouped[item.date][item.maturity_years] = item.yield_pct

    raw: list[tuple[date, float, float, float]] = []
    for observation_date in sorted(grouped):
        tenors = grouped[observation_date]
        if 2.0 not in tenors or 10.0 not in tenors:
            continue
        yield_2y = tenors[2.0]
        yield_10y = tenors[10.0]
        spread_bps = (yield_10y - yield_2y) * 100.0
        raw.append((observation_date, yield_2y, yield_10y, spread_bps))

    results: dict[date, CurveMetrics] = {}
    previous_spread: float | None = None
    for observation_date, yield_2y, yield_10y, spread_bps in raw:
        change = (
            None if previous_spread is None else spread_bps - previous_spread
        )
        results[observation_date] = CurveMetrics(
            date=observation_date,
            yield_2y_pct=yield_2y,
            yield_10y_pct=yield_10y,
            spread_10y_2y_bps=spread_bps,
            is_inverted=spread_bps < 0,
            change_from_previous_bps=change,
        )
        previous_spread = spread_bps
    return results


def load_curve_csv(path: str | Path) -> list[CurveObservation]:
    """Load observations from a CSV with date, maturity_years, yield_pct."""
    observations: list[CurveObservation] = []
    with Path(path).open("r", newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        required = {"date", "maturity_years", "yield_pct"}
        if reader.fieldnames is None or not required.issubset(reader.fieldnames):
            raise ValueError(
                "CSV must contain columns: date, maturity_years, yield_pct"
            )
        for line_number, row in enumerate(reader, start=2):
            try:
                observations.append(
                    CurveObservation(
                        date=date.fromisoformat(row["date"].strip()),
                        maturity_years=float(row["maturity_years"]),
                        yield_pct=float(row["yield_pct"]),
                    )
                )
            except (AttributeError, TypeError, ValueError) as exc:
                raise ValueError(
                    f"invalid value on CSV line {line_number}: {exc}"
                ) from exc
    return observations
