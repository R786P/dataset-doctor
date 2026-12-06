"""Orchestrates all analyzers into one report."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from app.analyzer.loader import LoadedCsv
from app.analyzer.ml_readiness import (
    build_recommendations,
    find_leakage,
    grade_for,
    profile_target,
    score_report,
)
from app.analyzer.quality import profile_frame, summarize_quality
from app.analyzer.stats import correlate_numeric
from app.config import Settings
from app.models import Correlation, DatasetReport


def build_report(
    loaded: LoadedCsv,
    *,
    filename: str,
    target: str | None,
    settings: Settings,
) -> DatasetReport:
    frame = loaded.frame
    profiles = profile_frame(
        frame,
        sample_size=settings.sample_size,
        high_cardinality_min=settings.high_cardinality_min,
        high_cardinality_ratio=settings.high_cardinality_ratio,
    )
    quality = summarize_quality(frame, profiles)
    target_profile = profile_target(frame, target) if target else None
    leakage = find_leakage(frame, target_profile, profiles)
    score, breakdown = score_report(frame, quality, profiles, target_profile, leakage)
    correlations = [
        Correlation(**item)
        for item in correlate_numeric(frame, threshold=settings.correlation_threshold)
    ]
    recommendations = build_recommendations(
        frame,
        quality,
        profiles,
        target_profile,
        target,
        leakage,
        correlations,
    )

    warnings = list(loaded.warnings)
    if len(frame) < 100:
        warnings.append("Fewer than 100 rows: model metrics will be unstable.")
    if len(frame.columns) > 50:
        warnings.append(
            f"Wide dataset ({len(frame.columns)} columns): review the column table carefully."
        )
    if target and target_profile is None:
        warnings.append(f"Target column {target!r} was not found.")

    return DatasetReport(
        filename=Path(filename or "upload.csv").name,
        generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        rows=len(frame),
        columns=len(frame.columns),
        memory_bytes=int(frame.memory_usage(deep=True).sum()),
        duplicate_rows=quality.duplicate_rows,
        duplicate_pct=quality.duplicate_pct,
        total_missing_pct=quality.total_missing_pct,
        score=score,
        grade=grade_for(score),
        breakdown=breakdown,
        target=target_profile,
        column_profiles=profiles,
        recommendations=recommendations,
        correlations=correlations,
        pii_columns=quality.pii_columns,
        constant_columns=quality.constant_columns,
        high_cardinality_columns=quality.high_cardinality_columns,
        id_like_columns=quality.id_like_columns,
        formula_risk_columns=quality.formula_risk_columns,
        warnings=warnings,
        encoding=loaded.encoding,
        delimiter=loaded.delimiter,
    )
