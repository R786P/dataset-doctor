# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-12-06

### Added

- Memory-only CSV ingestion with encoding fallback, delimiter sniffing, BOM
  stripping and duplicate/blank header repair.
- Configurable hard limits for upload size, rows and columns, clamped to safe
  ranges and validated before pandas parses anything.
- Per-column profiling: semantic type inference, missingness, uniqueness,
  top values, text length, datetime range and IQR-based outlier counts.
- Privacy checks with masking for emails, phone numbers, Aadhaar/PAN/SSN-like
  IDs, card numbers (Luhn), IPv4 addresses and UUIDs.
- CSV formula-injection detection.
- Target profiling for classification and regression, including class counts,
  imbalance ratio, majority baseline and missing labels.
- Leakage heuristics: ID-like columns, target-derived names and near-perfect
  numeric correlation.
- Weighted 0–100 readiness score with an A–F grade and five-dimension
  breakdown.
- Ordered, actionable recommendations with severity levels.
- FastAPI web UI, JSON API, health check and OpenAPI docs.
- CLI with summary, JSON and standalone HTML output plus `--fail-under` for
  pipelines.
- Responsive, print-friendly report template with strict security headers.
- Three synthetic sample datasets covering clean, messy and regression cases.
- 100 tests, 92% coverage, Ruff lint/format, pip-audit, Bandit, CodeQL and a
  Docker build in CI.
- MIT license, security policy, contributing guide and deployment docs.
