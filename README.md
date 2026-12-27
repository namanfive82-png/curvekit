# CurveKit

CurveKit is a dependency-free Python toolkit and local browser dashboard for analysing fixed-income yield curves. It supports separate UK, US and European market datasets, configurable tenor spreads, curve inversion checks, historical spread changes and basic data-quality validation.

CurveKit is a transparent research utility. It does **not** fetch live market data, create forecasts, or make trading recommendations.

## What it covers

CurveKit keeps each curve stream separate by `market`, `curve_type` and `curve_name`:

| Market | Government curve examples | OIS / swap curve examples |
|---|---|---|
| UK | UK Gilts | SONIA OIS |
| US | US Treasuries | SOFR OIS |
| Europe | German Bunds | €STR OIS, EURIBOR swaps |

These are related but not interchangeable instruments. Government yields, OIS rates and swap rates must be analysed as separate curves. Listed short-rate futures are **not** yield observations: a futures price must not be loaded as `yield_pct`. Converting futures prices into rates requires contract-specific product, expiry, quotation, day-count and settlement conventions, so CurveKit deliberately does not guess that conversion.

## Requirements and installation

- Python 3.10 or later
- No third-party dependencies for core calculations

```bash
python -m pip install -e .
```

## Dashboard

Open `dashboard.html` in a modern browser. The dashboard runs locally and has no CDN, external JavaScript dependency or market-data connection. Alternatively, serve the repository directory:

```bash
python -m http.server 8000
```

Then open `http://localhost:8000/dashboard.html`.

The dashboard includes:

- Market, curve-family and curve-name selectors for UK, US and Europe.
- Upload of your own CSV file and a downloadable sample CSV.
- A latest-date yield-curve chart and historical configurable-spread chart.
- Latest spread, change versus the previous available observation, inversion status and an observation table.
- Custom tenor inputs, such as 3m/10y, 2y/10y and 5y/30y.

The initial dashboard dataset is synthetic and illustrative; it is not a representation of current or historical market quotes. Uploaded files are processed in your browser and are not sent to a server.

## CSV format

Required columns:

| Column | Meaning | Example |
|---|---|---|
| `date` | Observation date in ISO format (`YYYY-MM-DD`) | `2026-12-24` |
| `maturity_years` | Tenor expressed in years | `2`, `0.25`, `30` |
| `yield_pct` | Yield in percentage points, not a decimal | `4.25` means 4.25% |

Optional curve-identity columns:

| Column | Meaning | Example |
|---|---|---|
| `market` | Market identifier | `UK`, `US`, `EUROPE` |
| `curve_type` | `government`, `ois` or `swap` | `ois` |
| `curve_name` | Human-readable curve name | `SONIA OIS` |

Older files with only the three required columns remain supported. Such rows are tagged `UNSPECIFIED` / `government`; they are not silently assigned to a country or currency. Each date must have at most one observation per maturity within a particular market/curve/name. Duplicate observations, non-finite values and non-positive maturities are rejected. Missing tenor pairs are skipped rather than interpolated.

## Python usage

The original 2s10s API remains available:

```python
from curvekit import load_curve_csv, calculate_curve_metrics

observations = load_curve_csv("examples/sample_curve.csv")
for date, metrics in calculate_curve_metrics(observations).items():
    print(metrics.spread_10y_2y_bps, metrics.is_inverted)
```

For configurable tenor pairs and multiple curves:

```python
from curvekit import load_curve_csv, calculate_spread_metrics_by_curve

observations = load_curve_csv("examples/sample_curves.csv")
curves = calculate_spread_metrics_by_curve(
    observations,
    short_maturity_years=2,
    long_maturity_years=10,
)
for curve, history in curves.items():
    latest = next(reversed(history.values()), None)
    if latest is not None:
        print(curve.market, curve.curve_name, latest.spread_bps)
```

`calculate_spread_metrics()` calculates one identified curve and raises an error if multiple curves are passed. Use `calculate_spread_metrics_by_curve()` for multi-market datasets so different curves cannot be mixed accidentally.

## Financial conventions

- Input yields are percentage points: `4.25` means 4.25%, not `0.0425`.
- Spread in basis points = `(long-tenor yield − short-tenor yield) × 100`.
- For 2s10s, 2Y = 4.00% and 10Y = 4.25% gives `+25 bp`; 10Y = 3.90% gives `−10 bp` and is inverted.
- A positive long-minus-short spread is normal/positive sloping; a negative spread is inverted. A move higher is steepening; a move lower is flattening, regardless of whether the spread is above or below zero.
- Historical change is the difference from the prior date with a complete tenor pair, not necessarily the prior calendar day.
- No interpolation, extrapolation, curve fitting or futures-price conversion is performed.

## CLI

Default 2s10s spread:

```bash
curvekit examples/sample_curves.csv
```

Custom tenor pair:

```bash
curvekit examples/sample_curves.csv --short-tenor 0.25 --long-tenor 10
curvekit examples/sample_curves.csv --short-tenor 5 --long-tenor 30
```

## Development and tests

```bash
python -m unittest discover -s tests -v
node --check dashboard.js
```

The GitHub Actions workflow tests Python 3.10–3.14 and checks dashboard JavaScript syntax.

## Sample data

- `examples/sample_curve.csv` is the original minimal-format regression fixture.
- `examples/sample_curves.csv` contains synthetic UK, US and European government/OIS/swap examples for exploration and testing. It is not market data.

Never commit confidential, proprietary or non-public trading data.

## Licence

MIT. See [LICENSE](LICENSE).
