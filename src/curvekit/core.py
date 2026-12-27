"""Core yield-curve calculations and CSV input handling.

Yields are stored in percentage points (for example, 4.25 means 4.25%).
Curve observations are grouped by market, curve type, and curve name so
sovereign, OIS, and swap curves are never blended accidentally.
"""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Iterable

SUPPORTED_CURVE_TYPES = frozenset({"government", "ois", "swap"})


@dataclass(frozen=True)
class CurveObservation:
    """One yield observation for a date, maturity, and identified curve.

    The final three fields are optional to preserve compatibility with the
    original three-argument constructor. Older records are labelled
    ``UNSPECIFIED`` rather than being silently assigned to a real market.
    """

    date: date
    maturity_years: float
    yield_pct: float
    market: str = "UNSPECIFIED"
    curve_type: str = "government"
    curve_name: str = ""


@dataclass(frozen=True, order=True)
class CurveKey:
    """Identity of a curve stream within a market."""

    market: str
    curve_type: str
    curve_name: str = ""


@dataclass(frozen=True)
class SpreadMetrics:
    """Generic long-tenor minus short-tenor spread metrics for one date."""

    date: date
    short_maturity_years: float
    long_maturity_years: float
    short_yield_pct: float
    long_yield_pct: float
    spread_bps: float
    is_inverted: bool
    change_from_previous_bps: float | None = None


@dataclass(frozen=True)
class CurveMetrics:
    """Backward-compatible 2s10s metrics for one observation date."""

    date: date
    yield_2y_pct: float
    yield_10y_pct: float
    spread_10y_2y_bps: float
    is_inverted: bool
    change_from_previous_bps: float | None = None


def _curve_key(item: CurveObservation) -> CurveKey:
    market = str(item.market or "UNSPECIFIED").strip().upper() or "UNSPECIFIED"
    curve_type = str(item.curve_type or "government").strip().lower()
    curve_name = str(item.curve_name or "").strip()
    if curve_type not in SUPPORTED_CURVE_TYPES:
        supported = ", ".join(sorted(SUPPORTED_CURVE_TYPES))
        raise ValueError(f"curve_type must be one of: {supported}")
    return CurveKey(market=market, curve_type=curve_type, curve_name=curve_name)


def _group_observations(
    observations: Iterable[CurveObservation],
) -> dict[CurveKey, dict[date, dict[float, float]]]:
    grouped: dict[CurveKey, dict[date, dict[float, float]]] = {}
    for item in observations:
        try:
            maturity = float(item.maturity_years)
            yield_pct = float(item.yield_pct)
        except (TypeError, ValueError) as exc:
            raise ValueError("maturity_years and yield_pct must be numeric") from exc
        if not math.isfinite(maturity) or maturity <= 0:
            raise ValueError("maturity_years must be positive and finite")
        if not math.isfinite(yield_pct):
            raise ValueError("yield_pct must be a finite number")

        key = _curve_key(item)
        by_date = grouped.setdefault(key, {})
        tenors = by_date.setdefault(item.date, {})
        if maturity in tenors:
            raise ValueError(
                f"duplicate maturity {maturity} for {item.date} in "
                f"{key.market}/{key.curve_type}/{key.curve_name or 'unnamed curve'}"
            )
        tenors[maturity] = yield_pct
    return grouped


def _validate_tenor_pair(short_maturity_years: float, long_maturity_years: float) -> tuple[float, float]:
    try:
        short = float(short_maturity_years)
        long = float(long_maturity_years)
    except (TypeError, ValueError) as exc:
        raise ValueError("tenor pair must contain numeric year values") from exc
    if not math.isfinite(short) or not math.isfinite(long):
        raise ValueError("tenors must be finite numbers")
    if short <= 0 or long <= 0:
        raise ValueError("tenors must be positive")
    if short >= long:
        raise ValueError("short maturity must be less than long maturity")
    return short, long


def _calculate_one_curve(
    by_date: dict[date, dict[float, float]],
    short_maturity_years: float,
    long_maturity_years: float,
) -> dict[date, SpreadMetrics]:
    raw: list[tuple[date, float, float, float]] = []
    for observation_date in sorted(by_date):
        tenors = by_date[observation_date]
        if short_maturity_years not in tenors or long_maturity_years not in tenors:
            # No interpolation or extrapolation is performed implicitly.
            continue
        short_yield = tenors[short_maturity_years]
        long_yield = tenors[long_maturity_years]
        spread_bps = (long_yield - short_yield) * 100.0
        raw.append((observation_date, short_yield, long_yield, spread_bps))

    results: dict[date, SpreadMetrics] = {}
    previous_spread: float | None = None
    for observation_date, short_yield, long_yield, spread_bps in raw:
        change = None if previous_spread is None else spread_bps - previous_spread
        results[observation_date] = SpreadMetrics(
            date=observation_date,
            short_maturity_years=short_maturity_years,
            long_maturity_years=long_maturity_years,
            short_yield_pct=short_yield,
            long_yield_pct=long_yield,
            spread_bps=spread_bps,
            is_inverted=spread_bps < 0,
            change_from_previous_bps=change,
        )
        previous_spread = spread_bps
    return results


def calculate_spread_metrics(
    observations: Iterable[CurveObservation],
    short_maturity_years: float = 2.0,
    long_maturity_years: float = 10.0,
) -> dict[date, SpreadMetrics]:
    """Calculate a configurable spread for a *single* identified curve.

    The spread is ``(long-tenor yield - short-tenor yield) * 100`` because
    input yields are percentage points and output spreads are basis points.
    Missing tenors are skipped; no curve fitting is attempted.

    Raises ValueError when more than one market/curve is supplied. Use
    :func:`calculate_spread_metrics_by_curve` for multi-curve datasets.
    """
    short, long = _validate_tenor_pair(short_maturity_years, long_maturity_years)
    grouped = _group_observations(observations)
    if len(grouped) > 1:
        raise ValueError(
            "observations contain multiple curves; use "
            "calculate_spread_metrics_by_curve() to keep them separate"
        )
    if not grouped:
        return {}
    return _calculate_one_curve(next(iter(grouped.values())), short, long)


def calculate_spread_metrics_by_curve(
    observations: Iterable[CurveObservation],
    short_maturity_years: float = 2.0,
    long_maturity_years: float = 10.0,
) -> dict[CurveKey, dict[date, SpreadMetrics]]:
    """Calculate a configurable spread independently for every curve."""
    short, long = _validate_tenor_pair(short_maturity_years, long_maturity_years)
    grouped = _group_observations(observations)
    return {
        key: _calculate_one_curve(by_date, short, long)
        for key, by_date in sorted(grouped.items())
    }


def calculate_curve_metrics(
    observations: Iterable[CurveObservation],
) -> dict[date, CurveMetrics]:
    """Calculate legacy 2s10s metrics for one curve.

    This function and its return shape are retained for compatibility with
    the original CurveKit 0.1 API. Multi-curve inputs are rejected rather
    than silently combined.
    """
    generic = calculate_spread_metrics(observations, 2.0, 10.0)
    return {
        observation_date: CurveMetrics(
            date=metric.date,
            yield_2y_pct=metric.short_yield_pct,
            yield_10y_pct=metric.long_yield_pct,
            spread_10y_2y_bps=metric.spread_bps,
            is_inverted=metric.is_inverted,
            change_from_previous_bps=metric.change_from_previous_bps,
        )
        for observation_date, metric in generic.items()
    }


def load_curve_csv(path: str | Path) -> list[CurveObservation]:
    """Load a curve CSV.

    Required columns: ``date,maturity_years,yield_pct``.
    Optional columns: ``market,curve_type,curve_name``. When omitted, the
    row is tagged as an unspecified government curve for backwards
    compatibility. Yields must be in percentage points, not decimals.
    """
    observations: list[CurveObservation] = []
    with Path(path).open("r", newline="", encoding="utf-8-sig") as handle:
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
                        market=(row.get("market") or "UNSPECIFIED").strip(),
                        curve_type=(row.get("curve_type") or "government").strip(),
                        curve_name=(row.get("curve_name") or "").strip(),
                    )
                )
            except (AttributeError, TypeError, ValueError) as exc:
                raise ValueError(
                    f"invalid value on CSV line {line_number}: {exc}"
                ) from exc
    return observations
