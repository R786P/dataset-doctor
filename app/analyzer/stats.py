"""Column-type inference and small descriptive statistics."""

from __future__ import annotations

import math
import re
from typing import Any

import pandas as pd
from pandas.api import types as ptypes

_NUMERIC_STRING = re.compile(r"^[+-]?\d+(?:\.\d+)?$")
_SHORT_DIGITS = re.compile(r"^\d{1,6}$")
_DATE_HINT = re.compile(
    r"(?:19|20)\d{2}[-/.]\d{1,2}[-/.]\d{1,2}|"
    r"\d{1,2}[-/.]\d{1,2}[-/.](?:19|20)\d{2}"
)


def safe_float(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(number) or math.isinf(number):
        return None
    return number


def infer_kind(series: pd.Series) -> str:
    """Best-effort semantic type for a CSV column."""
    if ptypes.is_bool_dtype(series):
        return "boolean"
    if ptypes.is_numeric_dtype(series):
        return "numeric"
    if ptypes.is_datetime64_any_dtype(series):
        return "datetime"

    values = series.dropna()
    if values.empty:
        return "unknown"
    sample = values.astype(str).head(100)
    if sample.empty:
        return "unknown"

    if sample.str.fullmatch(_NUMERIC_STRING).mean() >= 0.80:
        return "categorical"

    # Short integers (IDs, codes) should not be mistaken for timestamps.
    if sample.str.fullmatch(_SHORT_DIGITS).mean() >= 0.90:
        return "categorical"

    has_date_hint = sample.str.contains(_DATE_HINT, regex=True).mean() >= 0.50
    if has_date_hint:
        parsed = pd.to_datetime(sample, errors="coerce", format="mixed")
        if parsed.notna().mean() >= 0.80:
            return "datetime"

    if sample.str.len().mean() >= 40:
        return "text"
    return "categorical"


def numeric_stats(series: pd.Series) -> dict[str, Any]:
    values = pd.to_numeric(series, errors="coerce").dropna()
    if values.empty:
        return {}
    q1 = float(values.quantile(0.25))
    q3 = float(values.quantile(0.75))
    iqr = q3 - q1
    if iqr > 0:
        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr
        outliers = int(((values < lower) | (values > upper)).sum())
    else:
        outliers = 0
    total = len(values)
    return {
        "minimum": safe_float(values.min()),
        "maximum": safe_float(values.max()),
        "mean": safe_float(values.mean()),
        "median": safe_float(values.median()),
        "std": safe_float(values.std()),
        "skew": safe_float(values.skew()),
        "outlier_count": outliers,
        "outlier_pct": round(outliers / total * 100, 2) if total else 0.0,
    }


def datetime_stats(series: pd.Series) -> dict[str, Any]:
    parsed = pd.to_datetime(series, errors="coerce", format="mixed").dropna()
    if parsed.empty:
        return {}
    return {
        "date_min": parsed.min().isoformat(),
        "date_max": parsed.max().isoformat(),
    }


def text_stats(series: pd.Series) -> dict[str, Any]:
    values = series.dropna().astype(str)
    if values.empty:
        return {}
    lengths = values.str.len()
    return {
        "avg_length": round(float(lengths.mean()), 1),
        "max_length": int(lengths.max()),
    }


def top_values(series: pd.Series, limit: int = 5) -> list[dict[str, Any]]:
    values = series.dropna().astype(str)
    if values.empty:
        return []
    counts = values.value_counts().head(limit)
    total = len(values)
    return [
        {
            "value": str(label)[:80],
            "count": int(count),
            "pct": round(int(count) / total * 100, 1),
        }
        for label, count in counts.items()
    ]


def correlate_numeric(
    frame: pd.DataFrame, threshold: float = 0.90, limit: int = 10
) -> list[dict[str, Any]]:
    numeric = frame.select_dtypes(include="number")
    if numeric.shape[1] < 2:
        return []
    correlation = numeric.corr(numeric_only=True).abs()
    pairs: list[dict[str, Any]] = []
    columns = list(correlation.columns)
    for left_index, left in enumerate(columns):
        for right in columns[left_index + 1 :]:
            value = correlation.loc[left, right]
            if pd.notna(value) and float(value) >= threshold:
                pairs.append(
                    {"left": str(left), "right": str(right), "value": round(float(value), 3)}
                )
    pairs.sort(key=lambda item: item["value"], reverse=True)
    return pairs[:limit]
