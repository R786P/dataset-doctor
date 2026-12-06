"""Type inference, descriptive stats and correlations."""

from __future__ import annotations

import pandas as pd

from app.analyzer.stats import (
    correlate_numeric,
    datetime_stats,
    infer_kind,
    numeric_stats,
    safe_float,
    text_stats,
    top_values,
)


def test_safe_float() -> None:
    assert safe_float("1.5") == 1.5
    assert safe_float("nope") is None
    assert safe_float(float("nan")) is None
    assert safe_float(float("inf")) is None


def test_infer_kinds() -> None:
    assert infer_kind(pd.Series([1, 2, 3])) == "numeric"
    assert infer_kind(pd.Series([True, False])) == "boolean"
    assert infer_kind(pd.Series(["a", "b", "a"])) == "categorical"
    assert infer_kind(pd.Series(["2024-01-01", "2024-02-01", "2024-03-01"])) == "datetime"
    assert infer_kind(pd.Series(["x" * 80, "y" * 90])) == "text"
    assert infer_kind(pd.Series([None, None])) == "unknown"


def test_numeric_stats_and_outliers() -> None:
    stats = numeric_stats(pd.Series([1, 2, 3, 4, 5, 1000]))
    assert stats["minimum"] == 1
    assert stats["maximum"] == 1000
    assert stats["outlier_count"] >= 1
    assert stats["outlier_pct"] > 0


def test_numeric_stats_constant_series() -> None:
    stats = numeric_stats(pd.Series([5, 5, 5, 5]))
    assert stats["outlier_count"] == 0
    assert stats["std"] == 0


def test_numeric_stats_empty() -> None:
    assert numeric_stats(pd.Series([None, None])) == {}


def test_datetime_stats() -> None:
    stats = datetime_stats(pd.Series(["2024-01-01", "2024-03-01"]))
    assert stats["date_min"].startswith("2024-01-01")
    assert stats["date_max"].startswith("2024-03-01")


def test_text_stats() -> None:
    stats = text_stats(pd.Series(["ab", "abcd"]))
    assert stats["avg_length"] == 3.0
    assert stats["max_length"] == 4


def test_top_values() -> None:
    result = top_values(pd.Series(["a", "a", "b", "c"]), limit=2)
    assert result[0]["value"] == "a"
    assert result[0]["count"] == 2
    assert result[0]["pct"] == 50.0
    assert len(result) == 2


def test_top_values_empty() -> None:
    assert top_values(pd.Series([None, None])) == []


def test_correlate_numeric() -> None:
    frame = pd.DataFrame(
        {
            "a": [1, 2, 3, 4, 5],
            "b": [2, 4, 6, 8, 10],
            "c": [5, 3, 4, 1, 2],
        }
    )
    pairs = correlate_numeric(frame, threshold=0.9)
    names = {(item["left"], item["right"]) for item in pairs}
    assert ("a", "b") in names


def test_correlate_needs_two_columns() -> None:
    assert correlate_numeric(pd.DataFrame({"a": [1, 2, 3]})) == []
