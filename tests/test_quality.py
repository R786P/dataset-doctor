"""Column profiling and dataset-level quality summary."""

from __future__ import annotations

import pandas as pd

from app.analyzer.quality import profile_column, profile_frame, summarize_quality


def test_profile_numeric_column() -> None:
    profile = profile_column(pd.Series([1.0, 2.0, None, 4.0]), "amount")
    assert profile.kind == "numeric"
    assert profile.missing == 1
    assert profile.missing_pct == 25.0
    assert profile.unique == 3
    assert profile.mean is not None


def test_profile_categorical_column() -> None:
    profile = profile_column(pd.Series(["a", "a", "b"]), "segment")
    assert profile.kind == "categorical"
    assert profile.top_values[0].value == "a"
    assert profile.top_values[0].count == 2


def test_profile_constant_column() -> None:
    profile = profile_column(pd.Series(["x", "x", "x"]), "region")
    assert profile.is_constant is True


def test_profile_high_cardinality() -> None:
    series = pd.Series([f"value-{index}" for index in range(100)])
    profile = profile_column(series, "label", high_cardinality_min=20)
    assert profile.is_high_cardinality is True
    assert profile.is_id_like is True


def test_profile_pii_is_masked_in_samples() -> None:
    series = pd.Series(["alice@example.com", "bob@example.com"])
    profile = profile_column(series, "email")
    assert "email" in profile.pii_types
    assert all("@" in value and "***" in value for value in profile.sample)


def test_profile_datetime_column() -> None:
    profile = profile_column(pd.Series(["2024-01-01", "2024-06-01"]), "created_at")
    assert profile.kind == "datetime"
    assert profile.date_min is not None


def test_profile_frame_preserves_order() -> None:
    frame = pd.DataFrame({"a": [1, 2], "b": ["x", "y"]})
    profiles = profile_frame(frame)
    assert [profile.name for profile in profiles] == ["a", "b"]


def test_summarize_quality_counts() -> None:
    frame = pd.DataFrame(
        {
            "id": [1, 1, 2, 3],
            "city": ["x", "x", "x", "x"],
            "email": [
                "a@example.com",
                "a@example.com",
                "b@example.com",
                "c@example.com",
            ],
            "notes": ["ok", "ok", "=cmd", "ok"],
        }
    )
    profiles = profile_frame(frame)
    summary = summarize_quality(frame, profiles)
    assert summary.duplicate_rows == 1
    assert summary.duplicate_pct == 25.0
    assert "city" in summary.constant_columns
    assert "email" in summary.pii_columns
    assert "notes" in summary.formula_risk_columns


def test_summarize_quality_empty_frame() -> None:
    frame = pd.DataFrame({"a": []})
    profiles = profile_frame(frame)
    summary = summarize_quality(frame, profiles)
    assert summary.duplicate_rows == 0
    assert summary.total_missing_pct == 0.0
