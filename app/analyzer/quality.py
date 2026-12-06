"""Per-column profiling and dataset-level quality checks."""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from app.analyzer.pii import detect_pii_types, formula_risk_count, mask_value
from app.analyzer.stats import (
    datetime_stats,
    infer_kind,
    numeric_stats,
    text_stats,
    top_values,
)
from app.models import ColumnProfile, TopValue


@dataclass
class QualitySummary:
    duplicate_rows: int = 0
    duplicate_pct: float = 0.0
    total_missing_pct: float = 0.0
    constant_columns: list[str] = field(default_factory=list)
    high_cardinality_columns: list[str] = field(default_factory=list)
    id_like_columns: list[str] = field(default_factory=list)
    pii_columns: list[str] = field(default_factory=list)
    formula_risk_columns: list[str] = field(default_factory=list)


def profile_column(
    series: pd.Series,
    name: str,
    *,
    sample_size: int = 5,
    high_cardinality_min: int = 20,
    high_cardinality_ratio: float = 0.50,
) -> ColumnProfile:
    total = len(series)
    non_null = int(series.notna().sum())
    missing = total - non_null
    unique = int(series.nunique(dropna=True))
    unique_pct = round(unique / non_null * 100, 2) if non_null else 0.0
    kind = infer_kind(series)
    pii_types = detect_pii_types(series, name)

    data: dict[str, object] = {}
    if kind == "numeric":
        data.update(numeric_stats(series))
    elif kind == "datetime":
        data.update(datetime_stats(series))
    elif kind in {"categorical", "text", "boolean"}:
        data.update(text_stats(series))

    samples: list[str] = []
    for value in series.dropna().astype(str).head(50):
        masked = mask_value(value, pii_types)[:80]
        if masked not in samples:
            samples.append(masked)
        if len(samples) >= sample_size:
            break

    top: list[TopValue] = []
    if kind in {"categorical", "text", "boolean"}:
        for item in top_values(series, sample_size):
            top.append(
                TopValue(
                    value=mask_value(item["value"], pii_types)[:80],
                    count=item["count"],
                    pct=item["pct"],
                )
            )

    constant = non_null > 0 and unique <= 1
    high_card = (
        kind in {"categorical", "text"}
        and unique >= high_cardinality_min
        and unique_pct >= high_cardinality_ratio * 100
    )
    id_like = non_null >= 20 and unique >= 20 and unique_pct >= 98.0

    return ColumnProfile(
        name=name,
        dtype=str(series.dtype),
        kind=kind,  # type: ignore[arg-type]
        non_null=non_null,
        missing=missing,
        missing_pct=round(missing / total * 100, 2) if total else 0.0,
        unique=unique,
        unique_pct=unique_pct,
        sample=samples,
        top_values=top,
        is_constant=constant,
        is_high_cardinality=high_card,
        is_id_like=id_like,
        pii_types=pii_types,
        formula_risk=formula_risk_count(series),
        outlier_count=int(data.get("outlier_count", 0) or 0),
        outlier_pct=float(data.get("outlier_pct", 0.0) or 0.0),
        minimum=data.get("minimum"),  # type: ignore[arg-type]
        maximum=data.get("maximum"),  # type: ignore[arg-type]
        mean=data.get("mean"),  # type: ignore[arg-type]
        median=data.get("median"),  # type: ignore[arg-type]
        std=data.get("std"),  # type: ignore[arg-type]
        skew=data.get("skew"),  # type: ignore[arg-type]
        date_min=data.get("date_min"),  # type: ignore[arg-type]
        date_max=data.get("date_max"),  # type: ignore[arg-type]
        avg_length=data.get("avg_length"),  # type: ignore[arg-type]
        max_length=data.get("max_length"),  # type: ignore[arg-type]
    )


def profile_frame(
    frame: pd.DataFrame,
    *,
    sample_size: int = 5,
    high_cardinality_min: int = 20,
    high_cardinality_ratio: float = 0.50,
) -> list[ColumnProfile]:
    return [
        profile_column(
            frame[column],
            str(column),
            sample_size=sample_size,
            high_cardinality_min=high_cardinality_min,
            high_cardinality_ratio=high_cardinality_ratio,
        )
        for column in frame.columns
    ]


def summarize_quality(frame: pd.DataFrame, profiles: list[ColumnProfile]) -> QualitySummary:
    rows, columns = frame.shape
    duplicate_rows = int(frame.duplicated().sum())
    cells = rows * columns
    missing_cells = int(frame.isna().sum().sum())
    return QualitySummary(
        duplicate_rows=duplicate_rows,
        duplicate_pct=round(duplicate_rows / rows * 100, 2) if rows else 0.0,
        total_missing_pct=round(missing_cells / cells * 100, 2) if cells else 0.0,
        constant_columns=[profile.name for profile in profiles if profile.is_constant],
        high_cardinality_columns=[
            profile.name for profile in profiles if profile.is_high_cardinality
        ],
        id_like_columns=[profile.name for profile in profiles if profile.is_id_like],
        pii_columns=[profile.name for profile in profiles if profile.pii_types],
        formula_risk_columns=[profile.name for profile in profiles if profile.formula_risk],
    )
