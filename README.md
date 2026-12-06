# DatasetDoctor

**Audit a CSV before you train on it.** DatasetDoctor profiles every column, flags missing data, duplicates, outliers, personal information, target leakage and class imbalance, then returns a weighted ML-readiness score with concrete fixes.

Uploads are parsed **in memory**, PII is **masked in reports**, and there is **no external AI API** — so the same code works offline, in CI and on a free-tier host.

> **Live report demo:** <https://r786p.github.io/dataset-doctor/> — real analyzer output for the bundled samples. Uploads need the FastAPI app (run locally or use the Render button below).

[![CI](https://github.com/R786P/dataset-doctor/actions/workflows/ci.yml/badge.svg)](https://github.com/R786P/dataset-doctor/actions/workflows/ci.yml)
[![Live demo](https://img.shields.io/badge/demo-GitHub%20Pages-1d4ed8)](https://r786p.github.io/dataset-doctor/)
[![CodeQL](https://github.com/R786P/dataset-doctor/actions/workflows/codeql.yml/badge.svg)](https://github.com/R786P/dataset-doctor/actions/workflows/codeql.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)
[![Tests](https://img.shields.io/badge/tests-100%20passing-brightgreen.svg)](tests)

---

## Why this exists

Most model bugs are data bugs. A CSV can look fine in a spreadsheet and still contain:

- a column that is 97% empty,
- duplicate rows inflating validation accuracy,
- `customer_id` leaking identity into the feature matrix,
- an `email` column that should never leave the laptop,
- a target column that is a near-perfect copy of another feature,
- classes so imbalanced that 95% accuracy means nothing.

DatasetDoctor catches these in seconds, before compute is wasted and before private data is shared.

## What it does

| Area | Checks |
| --- | --- |
| **Completeness** | Missing cells, fully empty columns, duplicate rows, constant columns |
| **Types** | Numeric / categorical / datetime / text inference, high-cardinality flags, ID-like columns |
| **Outliers** | IQR-based outlier counts per numeric column |
| **Privacy** | Emails, phone numbers, Aadhaar/PAN/SSN-like IDs, card numbers (Luhn), IP addresses, UUIDs |
| **Safety** | CSV formula-injection prefixes (`=`, `+`, `-`, `@`) |
| **ML readiness** | Target type, class balance, majority baseline, missing labels, leakage |
| **Correlation** | Highly correlated numeric feature pairs |
| **Parsing** | Encoding fallback, delimiter sniffing, BOM stripping, duplicate/blank header repair |

Every report includes a **0–100 score**, an **A–F grade**, a per-dimension breakdown and ordered recommendations.

## Quickstart

```bash
git clone https://github.com/R786P/dataset-doctor.git
cd dataset-doctor
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.lock
uvicorn app.main:app --reload
```

Open <http://localhost:8000>, upload a CSV and optionally type a target column name.

Want a hosted upload form? [![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/R786P/dataset-doctor) — the blueprint in [`render.yaml`](render.yaml) sets the Docker runtime and health check.

On Termux or any small device, `pip install -r requirements.txt` is enough for the core app.

### Docker

```bash
docker build -t dataset-doctor .
docker run --rm -p 8000:8000 dataset-doctor
```

### CLI

```bash
# Human-readable summary, fails CI when score < 70
python -m app.cli data.csv --target churn --fail-under 70

# Machine-readable JSON
python -m app.cli data.csv --target churn --format json -o report.json

# Standalone HTML report (same template as the web app)
python -m app.cli data.csv --target churn --format html -o report.html
```

After `pip install .` the same commands are available as `dataset-doctor`.

### HTTP API

```bash
curl -X POST http://localhost:8000/api/analyze \
  -F "file=@sample_data/messy_customers.csv" \
  -F "target=churn"
```

```json
{
  "filename": "messy_customers.csv",
  "rows": 188,
  "columns": 14,
  "score": 75,
  "grade": "B",
  "total_missing_pct": 3.53,
  "duplicate_rows": 8,
  "pii_columns": ["full_name", "email", "phone", "city"],
  "recommendations": [{ "severity": "critical", "code": "csv_formula_risk" }]
}
```

Interactive API docs are served at `/docs` and the schema at `/openapi.json`.

## How the score works

| Dimension | Weight | What reduces it |
| --- | --- | --- |
| Completeness | 25% | Missing cells |
| Uniqueness | 15% | Duplicate rows, ID-like columns |
| Type quality | 20% | Constant columns, high cardinality, heavy outliers |
| Privacy | 15% | Columns containing personal data |
| Target readiness | 25% | Missing labels, class imbalance, leakage |

The score is meant to start a conversation, not replace one. A dataset can score 90 and still be useless for a specific problem. Details and examples live in [`docs/CHECKS.md`](docs/CHECKS.md).

## Safety model

- Uploaded bytes are parsed from memory; nothing is written to disk.
- Size, row and column limits are enforced **before** pandas sees the file (`MAX_UPLOAD_MB`, `MAX_ROWS`, `MAX_COLUMNS`).
- Binary payloads are rejected.
- PII values are masked in HTML output and sampled only for detection.
- CSV formula prefixes are reported so exported reports cannot execute on open.
- Security headers include CSP, `X-Frame-Options: DENY`, `nosniff`, `no-referrer`.
- No authentication by design: it is a single-purpose analyser. Put it behind your own gateway for private data.

See [`SECURITY.md`](SECURITY.md) for the threat model and reporting process.

## Architecture

```text
app/
├── analyzer/
│   ├── loader.py        # safe CSV decoding, limits, header repair
│   ├── stats.py         # type inference, numeric/date/text stats, correlations
│   ├── pii.py           # PII detection, masking, formula-risk checks
│   ├── quality.py       # per-column profiles + dataset summary
│   ├── ml_readiness.py  # target, leakage, scoring, recommendations
│   └── report.py        # orchestrates the pipeline
├── main.py              # FastAPI routes, security headers, errors
├── cli.py               # summary / JSON / HTML output, --fail-under
├── reporting.py         # Jinja2 environment + filters
├── config.py            # env-driven, clamped settings
├── models.py            # Pydantic response models
├── samples.py           # allow-listed demo datasets
├── templates/           # index, report, error
└── static/style.css     # responsive, print-friendly UI
```

The analyser is pure Python: `bytes → LoadedCsv → profiles → DatasetReport`. The web layer and the CLI share the exact same pipeline, so a report generated in CI is byte-for-byte the same logic as the browser.

More detail: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md). Deployment options are in [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md).

## Configuration

All settings are optional environment variables with clamped defaults:

| Variable | Default | Range |
| --- | --- | --- |
| `MAX_UPLOAD_MB` | `5` | 1–50 |
| `MAX_ROWS` | `50000` | 100–200000 |
| `MAX_COLUMNS` | `200` | 2–1000 |
| `SAMPLE_SIZE` | `5` | 1–20 |
| `HIGH_CARDINALITY_MIN` | `20` | 2–10000 |
| `HIGH_CARDINALITY_RATIO` | `0.50` | 0.01–1.0 |
| `CORRELATION_THRESHOLD` | `0.90` | 0.50–1.0 |
| `ALLOWED_ORIGINS` | empty (CORS off) | comma-separated |
| `PORT` | `8000` | Docker only |

Copy [`.env.example`](.env.example) as a starting point. Invalid values fall back to safe defaults instead of crashing at boot.

## Sample datasets

`sample_data/` contains synthetic files you can share freely:

- `clean_customers.csv` — 300-row churn dataset with a binary target.
- `messy_customers.csv` — missing values, duplicates, synthetic PII, outliers, a constant column, a high-cardinality ticket ID and formula-like text.
- `clean_housing.csv` — 220-row regression dataset with a continuous target.

## Testing

```bash
pip install -r requirements-dev.txt
pytest --cov=app --cov-report=term-missing
ruff check .
ruff format --check .
```

The suite covers the loader (encodings, delimiters, limits, header repair), PII patterns and masking, statistics, scoring, leakage, recommendations, HTML rendering, the CLI and every HTTP route. CI runs tests on Python 3.12 and 3.13, a dependency audit, a Bandit scan, CodeQL and a Docker build.

## Limitations

- CSV/TSV only. Excel, Parquet and JSON are not parsed yet.
- PII detection is heuristic. It reduces accidental exposure; it is not a compliance tool.
- Date parsing uses `format="mixed"` and can miss unusual locale formats.
- The scorer is a rubric, not a model-quality estimate.
- Large files are capped rather than streamed.

## Roadmap

- Optional Parquet/JSONL ingestion
- Column-level `--drop` suggestions in the CLI
- SARIF output for code scanning
- Baseline drift comparison between two CSV versions
- Prometheus metrics endpoint

## Contributing

Issues and pull requests are welcome. Read [`CONTRIBUTING.md`](CONTRIBUTING.md) first. Security reports should follow [`SECURITY.md`](SECURITY.md), not the public issue tracker.

## License

MIT © 2026 R786P. See [`LICENSE`](LICENSE).
