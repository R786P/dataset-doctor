"""Target analysis, leakage checks, readiness scoring and recommendations."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from app.analyzer.quality import QualitySummary
from app.analyzer.stats import numeric_stats, safe_float
from app.models import (
    ClassCount,
    ColumnProfile,
    Correlation,
    Recommendation,
    TargetProfile,
)


@dataclass
class LeakageFinding:
    column: str
    severity: str
    reason: str


def profile_target(
    frame: pd.DataFrame, target: str, *, class_limit: int = 20
) -> TargetProfile | None:
    if not target or target not in frame.columns:
        return None
    series = frame[target]
    values = series.dropna()
    unique = int(values.nunique())
    missing = int(series.isna().sum())

    numeric = pd.api.types.is_numeric_dtype(series)
    is_regression = numeric and unique > 10
    if is_regression:
        stats = numeric_stats(series)
        return TargetProfile(
            name=target,
            kind="regression",
            missing=missing,
            unique=unique,
            mean=stats.get("mean"),
            std=stats.get("std"),
            minimum=stats.get("minimum"),
            maximum=stats.get("maximum"),
        )

    counts = values.astype(str).value_counts()
    total = int(counts.sum())
    classes = [
        ClassCount(
            label=str(label)[:60],
            count=int(count),
            pct=round(int(count) / total * 100, 1) if total else 0.0,
        )
        for label, count in counts.head(class_limit).items()
    ]
    if counts.empty:
        imbalance_ratio = None
        majority_pct = None
        baseline = None
    else:
        smallest = int(counts.min())
        largest = int(counts.max())
        imbalance_ratio = round(largest / smallest, 2) if smallest else None
        majority_pct = round(largest / total * 100, 1)
        baseline = round(largest / total, 3)

    return TargetProfile(
        name=target,
        kind="classification",
        missing=missing,
        unique=unique,
        classes=classes,
        imbalance_ratio=imbalance_ratio,
        majority_pct=majority_pct,
        baseline_accuracy=baseline,
    )


def find_leakage(
    frame: pd.DataFrame,
    target: TargetProfile | None,
    profiles: list[ColumnProfile],
) -> list[LeakageFinding]:
    if target is None:
        return []

    findings: dict[str, LeakageFinding] = {}
    target_lower = target.name.lower()

    for profile in profiles:
        if profile.name == target.name:
            continue
        if profile.is_id_like:
            findings[profile.name] = LeakageFinding(
                column=profile.name,
                severity="warning",
                reason="Unique per row; may identify rows instead of teaching a pattern.",
            )
        if target_lower and target_lower in profile.name.lower():
            findings[profile.name] = LeakageFinding(
                column=profile.name,
                severity="warning",
                reason="Column name appears derived from the target.",
            )

    if target.name in frame.columns and pd.api.types.is_numeric_dtype(frame[target.name]):
        for profile in profiles:
            if profile.name == target.name or profile.kind != "numeric":
                continue
            pair = frame[[profile.name, target.name]].dropna()
            if len(pair) < 20 or pair[profile.name].nunique() < 2:
                continue
            value = pair.corr(numeric_only=True).iloc[0, 1]
            value = safe_float(value)
            if value is None:
                continue
            if abs(value) >= 0.98:
                findings[profile.name] = LeakageFinding(
                    column=profile.name,
                    severity="critical",
                    reason=f"Nearly perfectly correlated with the target ({value:.3f}).",
                )
            elif abs(value) >= 0.90 and profile.name not in findings:
                findings[profile.name] = LeakageFinding(
                    column=profile.name,
                    severity="warning",
                    reason=f"Very high correlation with the target ({value:.3f}).",
                )

    order = {"critical": 0, "warning": 1}
    return sorted(findings.values(), key=lambda item: order.get(item.severity, 2))


def _clamp(value: float) -> int:
    return int(max(0, min(100, round(value))))


def score_report(
    frame: pd.DataFrame,
    quality: QualitySummary,
    profiles: list[ColumnProfile],
    target: TargetProfile | None,
    leakage: list[LeakageFinding],
) -> tuple[int, dict[str, int]]:
    outlier_columns = [profile for profile in profiles if profile.outlier_pct >= 5.0]
    completeness = 100 - quality.total_missing_pct * 2.0
    uniqueness = 100 - quality.duplicate_pct * 2.0 - len(quality.id_like_columns) * 2.0
    type_quality = (
        100
        - len(quality.constant_columns) * 6.0
        - len(quality.high_cardinality_columns) * 3.0
        - len(outlier_columns) * 2.0
    )
    privacy = 100 - len(quality.pii_columns) * 20.0

    if target is None:
        target_readiness = 75.0
    else:
        target_readiness = 100.0
        missing_pct = target.missing / len(frame) * 100 if len(frame) else 0.0
        target_readiness -= missing_pct * 1.5
        if target.kind == "classification" and target.imbalance_ratio:
            if target.imbalance_ratio > 10:
                target_readiness -= 35.0
            elif target.imbalance_ratio > 3:
                target_readiness -= 18.0
            elif target.imbalance_ratio > 1.5:
                target_readiness -= 8.0
        if any(item.severity == "critical" for item in leakage):
            target_readiness -= 40.0
        elif leakage:
            target_readiness -= 15.0

    breakdown = {
        "Completeness": _clamp(completeness),
        "Uniqueness": _clamp(uniqueness),
        "Type quality": _clamp(type_quality),
        "Privacy": _clamp(privacy),
        "Target readiness": _clamp(target_readiness),
    }
    total = _clamp(
        completeness * 0.25
        + uniqueness * 0.15
        + type_quality * 0.20
        + privacy * 0.15
        + target_readiness * 0.25
    )
    return total, breakdown


def grade_for(score: int) -> str:
    if score >= 85:
        return "A"
    if score >= 70:
        return "B"
    if score >= 55:
        return "C"
    if score >= 40:
        return "D"
    return "F"


def build_recommendations(
    frame: pd.DataFrame,
    quality: QualitySummary,
    profiles: list[ColumnProfile],
    target: TargetProfile | None,
    target_name: str | None,
    leakage: list[LeakageFinding],
    correlations: list[Correlation],
) -> list[Recommendation]:
    recommendations: list[Recommendation] = []
    seen: set[str] = set()

    def add(
        severity: str,
        code: str,
        title: str,
        detail: str,
        action: str,
    ) -> None:
        if code in seen:
            return
        seen.add(code)
        recommendations.append(
            Recommendation(
                severity=severity,  # type: ignore[arg-type]
                code=code,
                title=title,
                detail=detail,
                action=action,
            )
        )

    if quality.formula_risk_columns:
        names = ", ".join(quality.formula_risk_columns[:5])
        add(
            "critical",
            "csv_formula_risk",
            "Spreadsheet formula risk",
            f"Cells in {names} start with =, +, - or @ and may execute when opened in Excel.",
            "Neutralise formula prefixes before exporting or sharing the CSV.",
        )

    for finding in leakage:
        if finding.severity == "critical":
            add(
                "critical",
                f"leakage_{finding.column}",
                f"Possible target leakage: {finding.column}",
                finding.reason,
                "Drop the column or rebuild it using only information available before prediction.",
            )

    if target_name and target is None:
        add(
            "critical",
            "target_missing",
            "Target column not found",
            f"'{target_name}' is not present in the uploaded CSV.",
            "Check the exact column name, or run the audit without a target.",
        )

    if quality.total_missing_pct > 0:
        worst = sorted(
            (profile for profile in profiles if profile.missing > 0),
            key=lambda profile: profile.missing_pct,
            reverse=True,
        )[:3]
        detail = ", ".join(f"{profile.name} ({profile.missing_pct:.1f}%)" for profile in worst)
        add(
            "warning",
            "missing_values",
            "Missing values need a strategy",
            f"{quality.total_missing_pct:.1f}% of all cells are empty. Worst columns: {detail}.",
            "Impute, drop or explicitly model missingness before training.",
        )

    if quality.duplicate_rows > 0:
        add(
            "critical" if quality.duplicate_pct >= 50 else "warning",
            "duplicate_rows",
            "Duplicate rows detected",
            f"{quality.duplicate_rows:,} duplicate rows ({quality.duplicate_pct:.1f}%).",
            "Drop exact duplicates and verify the deduplication key.",
        )

    if quality.constant_columns:
        add(
            "warning",
            "constant_columns",
            "Constant columns carry no signal",
            ", ".join(quality.constant_columns[:8]),
            "Remove constant columns before feature selection.",
        )

    if quality.high_cardinality_columns:
        add(
            "warning",
            "high_cardinality",
            "High-cardinality categorical columns",
            ", ".join(quality.high_cardinality_columns[:8]),
            "Group rare categories, target-encode with cross-validation, or drop the column.",
        )

    if quality.id_like_columns:
        add(
            "warning",
            "id_like_columns",
            "ID-like columns may leak identity",
            ", ".join(quality.id_like_columns[:8]),
            "Keep IDs out of the feature matrix; use them only for joins or tracking.",
        )

    if quality.pii_columns:
        add(
            "warning",
            "pii_columns",
            "Personal data detected",
            f"{len(quality.pii_columns)} column(s) look like personal data: "
            + ", ".join(quality.pii_columns[:8]),
            "Drop, hash or tokenise these columns before sharing the dataset.",
        )

    outlier_columns = [
        profile for profile in profiles if profile.outlier_pct >= 5.0 and profile.outlier_count > 0
    ]
    if outlier_columns:
        detail = ", ".join(
            f"{profile.name} ({profile.outlier_pct:.1f}%)" for profile in outlier_columns[:5]
        )
        add(
            "warning",
            "outliers",
            "Outliers may distort the model",
            detail,
            "Inspect outliers, cap them, or use a model robust to extreme values.",
        )

    if target is not None and target.kind == "classification":
        if target.imbalance_ratio and target.imbalance_ratio > 3:
            add(
                "warning",
                "class_imbalance",
                "Class imbalance",
                f"Largest class is {target.imbalance_ratio:.1f}x the smallest; "
                f"majority baseline is {target.majority_pct:.1f}%.",
                "Use stratified splits, class weights, or resampling; report precision/recall.",
            )
        if target.missing > 0:
            add(
                "warning",
                "target_missing",
                "Missing target values",
                f"{target.missing:,} rows have no target label.",
                "Drop or label these rows before training.",
            )

    if correlations:
        pair = correlations[0]
        add(
            "warning",
            "correlated_features",
            "Highly correlated features",
            f"{pair.left} and {pair.right} have |r| = {pair.value:.3f}.",
            "Keep one feature, combine them, or use regularisation.",
        )

    if len(frame) < 100:
        add(
            "warning",
            "small_dataset",
            "Very small dataset",
            f"Only {len(frame):,} rows. Metrics will be unstable.",
            "Collect more rows or use cross-validation with repeated splits.",
        )

    if target_name is None:
        add(
            "info",
            "no_target",
            "No target selected",
            "Quality checks ran, but target readiness is neutral.",
            "Re-run with a target column to get an ML-readiness target score.",
        )

    if not recommendations:
        add(
            "info",
            "clean_dataset",
            "No blocking issues found",
            "Completeness, uniqueness, privacy and types look healthy.",
            "Proceed to EDA, feature engineering and a baseline model.",
        )

    order = {"critical": 0, "warning": 1, "info": 2}
    recommendations.sort(key=lambda item: order.get(item.severity, 3))
    return recommendations
