"""Command-line interface: audit a CSV without starting a server."""

from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from pathlib import Path

from app.analyzer.loader import CsvLoadError, load_csv_path
from app.analyzer.report import build_report
from app.config import get_settings
from app.reporting import render_report


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dataset-doctor",
        description="Audit a CSV for quality, privacy, leakage and ML readiness.",
    )
    parser.add_argument("csv", type=Path, help="Path to the CSV file.")
    parser.add_argument("--target", help="Optional target column name.")
    parser.add_argument(
        "--format",
        choices=("summary", "json", "html"),
        default="summary",
        help="Output format (default: summary).",
    )
    parser.add_argument("-o", "--output", type=Path, help="Write output to a file.")
    parser.add_argument("--max-mb", type=int, default=None, help="Override upload size limit.")
    parser.add_argument("--max-rows", type=int, default=None, help="Override row limit.")
    parser.add_argument("--max-columns", type=int, default=None, help="Override column limit.")
    parser.add_argument(
        "--fail-under",
        type=int,
        default=0,
        metavar="SCORE",
        help="Exit with status 1 when the readiness score is below SCORE.",
    )
    parser.add_argument("--version", action="version", version="%(prog)s 1.0.0")
    return parser


def _summary(report) -> str:
    lines = [
        f"DatasetDoctor report for {report.filename}",
        f"Score: {report.score}/100 (grade {report.grade})",
        f"Shape: {report.rows:,} rows x {report.columns} columns",
        f"Missing cells: {report.total_missing_pct:.1f}%",
        f"Duplicate rows: {report.duplicate_rows:,}",
        f"PII columns: {len(report.pii_columns)}",
    ]
    if report.target:
        lines.append(f"Target: {report.target.name} ({report.target.kind})")
    if report.recommendations:
        lines.append("")
        lines.append("Top actions:")
        for item in report.recommendations[:5]:
            lines.append(f"  [{item.severity.upper()}] {item.title}: {item.action}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    settings = get_settings()
    overrides: dict[str, int] = {}
    if args.max_mb is not None:
        overrides["max_upload_mb"] = max(1, min(50, args.max_mb))
    if args.max_rows is not None:
        overrides["max_rows"] = max(100, min(200_000, args.max_rows))
    if args.max_columns is not None:
        overrides["max_columns"] = max(2, min(1_000, args.max_columns))
    if overrides:
        settings = replace(settings, **overrides)

    try:
        loaded = load_csv_path(
            args.csv,
            max_bytes=settings.max_upload_bytes,
            max_rows=settings.max_rows,
            max_columns=settings.max_columns,
        )
        report = build_report(
            loaded,
            filename=args.csv.name,
            target=args.target.strip() if args.target else None,
            settings=settings,
        )
    except CsvLoadError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.format == "json":
        output = report.model_dump_json(indent=2)
    elif args.format == "html":
        output = render_report(report)
    else:
        output = _summary(report)

    if args.output:
        args.output.write_text(output + ("" if output.endswith("\n") else "\n"), encoding="utf-8")
        print(f"wrote {args.output}")
    else:
        print(output)

    if args.fail_under and report.score < args.fail_under:
        print(
            f"error: score {report.score} is below --fail-under {args.fail_under}",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
