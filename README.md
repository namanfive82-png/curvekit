# CurveKit

A small, dependency-free Python toolkit for inspecting government-bond yield curves from CSV data.

CurveKit calculates common curve measures such as the 2-year/10-year spread, curve inversion status, and changes between observation dates. It is designed as a transparent research utility: it does **not** fetch market data, make trading recommendations, or validate the quality of a data vendor's feed.

## Project status

This repository is an initial public release. It needs real-world testing, feedback, and ongoing maintenance before it can be considered established or widely used. Contributions and reproducible bug reports are welcome.

## Requirements

- Python 3.10 or later
- No third-party dependencies for core calculations

## Quick start

Clone the repository, then run:

```bash
python -m curvekit.cli examples/sample_curve.csv
```

Or install it locally:

```bash
python -m pip install -e .
curvekit examples/sample_curve.csv
```

## CSV format

The input CSV must contain these columns:

| Column | Meaning | Example |
|---|---|---|
| `date` | Observation date in ISO format (`YYYY-MM-DD`) | `2026-12-24` |
| `maturity_years` | Tenor expressed in years | `2` |
| `yield_pct` | Yield in percentage points, not a decimal | `3.85` |

Each date should have one row per maturity. Duplicate date/maturity pairs are rejected. Missing 2-year or 10-year observations are reported rather than silently estimated.

## Python usage

```python
from curvekit import load_curve_csv, calculate_curve_metrics

observations = load_curve_csv("examples/sample_curve.csv")
for date, metrics in calculate_curve_metrics(observations).items():
    print(metrics.spread_10y_2y_bps, metrics.is_inverted)
```

## Metrics

- 10-year minus 2-year spread, in basis points
- Whether the 2s10s curve is inverted (spread below zero)
- Change in the 2s10s spread between available observation dates

A positive spread means the 10-year yield is above the 2-year yield. A negative spread means the 10-year yield is below the 2-year yield. These are descriptive calculations, not forecasts.

## Development and tests

Run:

```bash
python -m unittest discover -s tests -v
```

## Roadmap

- Configurable tenor pairs (for example, 3m/10y and 5y/30y)
- Data-quality diagnostics
- Optional chart output
- Additional test fixtures for missing tenors, duplicate rows, and irregular dates
- Versioned releases after review and testing

## Contributions

Bug reports and pull requests are welcome. Please include a reproducible example and tests for calculation changes. Never submit confidential, proprietary, or non-public market data.

## Licence

MIT. See [LICENSE](LICENSE).
