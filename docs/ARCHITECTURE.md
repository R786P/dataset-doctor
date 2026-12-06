# Architecture

## Pipeline

```text
HTTP upload ─┐
CLI file ────┼─> loader.load_csv_bytes ─> LoadedCsv
             │                              │
             │                              ▼
             │                    quality.profile_frame
             │                              │
             │                              ▼
             │                    quality.summarize_quality
             │                              │
             │                              ▼
             │                  ml_readiness.profile_target
             │                              │
             │                              ▼
             │                  ml_readiness.find_leakage
             │                              │
             │                              ▼
             │                  ml_readiness.score_report
             │                              │
             │                              ▼
             │                ml_readiness.build_recommendations
             │                              │
             └──────────────> report.build_report ─> DatasetReport ─> JSON / HTML / CLI
```

The dependency direction is strictly one way:

```text
config ─┐
models ─┼─> analyzer ─> report ─> reporting ─> main / cli
```

`app/analyzer` never imports FastAPI, Jinja2 or CLI code. That is deliberate:
the same analysis runs in a GitHub Action, in a notebook and in the browser,
and a bug can be reproduced from the CLI alone.

## Modules

### `app/analyzer/loader.py`

Turns raw bytes into a `LoadedCsv`.

1. Reject empty files and payloads containing NUL bytes.
2. Decode UTF-8, UTF-8 with BOM, or fall back to Latin-1.
3. Sniff `, ; \t |` on the first 8 KB.
4. Read the header with the `csv` module, repair blank and duplicate names.
5. Enforce `max_columns` before pandas allocates anything.
6. `read_csv` with `nrows=max_rows + 1` so oversize files are detected without
   reading the rest.
7. Drop all-empty columns and fail if nothing usable remains.

Uploaded bytes never touch the filesystem. The filename is sanitised with
`Path(...).name` and used for display only.

### `app/analyzer/stats.py`

Pure functions over `pandas.Series`:

- `infer_kind` — boolean, numeric, datetime, categorical, text or unknown.
- `numeric_stats` — min/max/mean/median/std/skew and IQR outliers.
- `datetime_stats`, `text_stats`, `top_values`.
- `correlate_numeric` — absolute Pearson pairs above a threshold.
- `safe_float` — converts `NaN`/`inf` to `None` so JSON stays valid.

### `app/analyzer/pii.py`

Detection runs on the first 200 non-null values plus column-name tokens, so a
single dirty row cannot flag a clean column. Masking is centralised in
`mask_value`; every display path calls it.

### `app/analyzer/quality.py`

`profile_column` builds one `ColumnProfile` per column. `summarize_quality`
aggregates cross-column facts (duplicates, total missingness, column lists).
The profile is the only object the templates read, which keeps rendering dumb.

### `app/analyzer/ml_readiness.py`

- `profile_target` decides classification vs regression by dtype and unique
  count.
- `find_leakage` combines name heuristics, ID-like detection and correlation
  with a numeric target.
- `score_report` applies the weighted rubric in `docs/CHECKS.md`.
- `build_recommendations` emits a de-duplicated, severity-sorted list.

### `app/analyzer/report.py`

The only orchestration point. It calls the above, adds parser warnings and
returns the immutable `DatasetReport` Pydantic model.

### `app/main.py`

FastAPI routes:

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/` | Upload page |
| `POST` | `/analyze` | HTML report |
| `POST` | `/api/analyze` | JSON report |
| `GET` | `/sample/{slug}` | Allow-listed CSV download |
| `GET` | `/api/sample/{slug}` | Same, under the API prefix |
| `GET` | `/health` | Liveness + limits |
| `GET` | `/docs` | OpenAPI UI (FastAPI built-in) |

Security headers are applied in one HTTP middleware. `CsvLoadError` maps to a
400 JSON or HTML response depending on the path.

### `app/cli.py`

`--format summary|json|html`, `-o` for file output, `--fail-under` for CI.
Limits can be overridden per run and are clamped the same way as env settings.

## Design decisions

**Why no authentication?** A single-purpose analyser with no persistence and
no outbound calls is easier to reason about. Deployers add auth at the edge.
Adding accounts would enlarge the attack surface without helping the primary
use case.

**Why not stream rows?** The checks need whole-column statistics (quantiles,
correlations, uniqueness). Hard caps keep memory bounded; streaming would
weaken the analysis.

**Why heuristic PII?** A model or paid API would add latency, cost and a data
transfer. Regex + column-name tokens catch the common cases and are auditable.

**Why a rubric score?** Users need a single number to prioritise work. The
breakdown and recommendations make the number explainable, and the weights are
documented and tested.
