"""Target profiling, leakage detection, scoring and recommendations."""

from __future__ import annotations

import pandas as pd

from app.analyzer.ml_readiness import (
    build_recommendations,
    find_leakage,
    grade_for,
    profile_target,
    score_report,
)
from app.analyzer.quality import profile_frame, summarize_quality
from app.models import Correlation


def test_profile_binary_target() -> None:
    frame = pd.DataFrame({"churn": ["No", "No", "No", "Yes"]})
    target = profile_target(frame, "churn")
    assert target is not None
    assert target.kind == "classification"
    assert target.imbalance_ratio == 3.0
    assert target.majority_pct == 75.0
    assert target.baseline_accuracy == 0.75


def test_profile_regression_target() -> None:
    frame = pd.DataFrame({"price": [float(index) for index in range(30)]})
    target = profile_target(frame, "price")
    assert target is not None
    assert target.kind == "regression"
    assert target.mean is not None
    assert target.minimum == 0.0


def test_profile_target_missing_column() -> None:
    assert profile_target(pd.DataFrame({"a": [1, 2]}), "nope") is None


def test_profile_target_all_missing() -> None:
    target = profile_target(pd.DataFrame({"churn": [None, None]}), "churn")
    assert target is not None
    assert target.unique == 0
    assert target.imbalance_ratio is None


def test_leakage_detects_correlated_feature() -> None:
    frame = pd.DataFrame(
        {
            "target": [float(index) for index in range(30)],
            "copy": [float(index) * 2 for index in range(30)],
            "noise": [index % 5 for index in range(30)],
        }
    )
    profiles = profile_frame(frame)
    target = profile_target(frame, "target")
    findings = find_leakage(frame, target, profiles)
    by_column = {finding.column: finding for finding in findings}
    assert by_column["copy"].severity == "critical"


def test_leakage_detects_target_derived_name() -> None:
    frame = pd.DataFrame(
        {"churn": ["Yes", "No", "Yes", "No"], "churn_reason": ["x", "y", "z", "w"]}
    )
    profiles = profile_frame(frame)
    target = profile_target(frame, "churn")
    findings = find_leakage(frame, target, profiles)
    assert any(finding.column == "churn_reason" for finding in findings)


def test_leakage_without_target_is_empty() -> None:
    frame = pd.DataFrame({"a": [1, 2, 3]})
    assert find_leakage(frame, None, profile_frame(frame)) == []


def test_score_is_bounded() -> None:
    frame = pd.DataFrame({"a": [1, 2, 3], "b": ["x", "y", "z"]})
    profiles = profile_frame(frame)
    summary = summarize_quality(frame, profiles)
    score, breakdown = score_report(frame, summary, profiles, None, [])
    assert 0 <= score <= 100
    assert set(breakdown) == {
        "Completeness",
        "Uniqueness",
        "Type quality",
        "Privacy",
        "Target readiness",
    }


def test_dirty_dataset_scores_lower_than_clean() -> None:
    clean = pd.DataFrame({"a": [1, 2, 3, 4], "b": ["w", "x", "y", "z"]})
    clean_profiles = profile_frame(clean)
    clean_score, _ = score_report(
        clean, summarize_quality(clean, clean_profiles), clean_profiles, None, []
    )

    dirty = pd.DataFrame(
        {
            "a": [None, None, None, 1],
            "b": ["x", "x", "x", "x"],
            "email": ["a@example.com", "b@example.com", "c@example.com", "d@example.com"],
        }
    )
    dirty_profiles = profile_frame(dirty)
    dirty_score, _ = score_report(
        dirty, summarize_quality(dirty, dirty_profiles), dirty_profiles, None, []
    )
    assert dirty_score < clean_score


def test_grade_bands() -> None:
    assert grade_for(95) == "A"
    assert grade_for(80) == "B"
    assert grade_for(60) == "C"
    assert grade_for(45) == "D"
    assert grade_for(10) == "F"


def test_recommendations_cover_common_problems() -> None:
    frame = pd.DataFrame(
        {
            "id": [f"ID{index}" for index in range(40)],
            "constant": ["x"] * 40,
            "email": [f"user{index}@example.com" for index in range(40)],
            "notes": ["=cmd"] + ["ok"] * 39,
            "amount": [1.0] * 39 + [1000.0],
            "churn": ["Yes"] * 35 + ["No"] * 5,
        }
    )
    profiles = profile_frame(frame)
    summary = summarize_quality(frame, profiles)
    target = profile_target(frame, "churn")
    leakage = find_leakage(frame, target, profiles)
    recommendations = build_recommendations(
        frame,
        summary,
        profiles,
        target,
        "churn",
        leakage,
        [Correlation(left="amount", right="amount_copy", value=0.99)],
    )
    codes = {item.code for item in recommendations}
    assert "csv_formula_risk" in codes
    assert "constant_columns" in codes
    assert "pii_columns" in codes
    assert "class_imbalance" in codes
    assert "correlated_features" in codes

    severities = [item.severity for item in recommendations]
    assert severities == sorted(
        severities, key=lambda value: {"critical": 0, "warning": 1, "info": 2}[value]
    )


def test_clean_dataset_recommendation() -> None:
    frame = pd.DataFrame({"a": [1.0, 2.0, 3.0], "b": ["x", "y", "z"]})
    profiles = profile_frame(frame)
    summary = summarize_quality(frame, profiles)
    recommendations = build_recommendations(frame, summary, profiles, None, None, [], [])
    assert any(item.code == "no_target" for item in recommendations)


def test_missing_target_recommendation() -> None:
    frame = pd.DataFrame({"a": [1.0, 2.0, 3.0]})
    profiles = profile_frame(frame)
    summary = summarize_quality(frame, profiles)
    recommendations = build_recommendations(frame, summary, profiles, None, "price", [], [])
    assert any(
        item.code == "target_missing" and item.severity == "critical" for item in recommendations
    )


def test_small_dataset_recommendation() -> None:
    frame = pd.DataFrame({"a": [1.0, 2.0, 3.0]})
    profiles = profile_frame(frame)
    summary = summarize_quality(frame, profiles)
    recommendations = build_recommendations(frame, summary, profiles, None, None, [], [])
    assert any(item.code == "small_dataset" for item in recommendations)
