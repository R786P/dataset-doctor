"""Report orchestration and HTML rendering."""

from __future__ import annotations

import pandas as pd

from app.analyzer.loader import LoadedCsv
from app.analyzer.report import build_report
from app.config import Settings
from app.reporting import render_error, render_index, render_report


def _loaded(frame: pd.DataFrame) -> LoadedCsv:
    return LoadedCsv(frame=frame, encoding="utf-8", delimiter=",", warnings=[])


def test_build_report_shape() -> None:
    frame = pd.DataFrame(
        {
            "customer_id": [f"C{index:03d}" for index in range(30)],
            "amount": [float(index) for index in range(30)],
            "churn": ["Yes" if index % 3 else "No" for index in range(30)],
        }
    )
    report = build_report(_loaded(frame), filename="data.csv", target="churn", settings=Settings())
    assert report.rows == 30
    assert report.columns == 3
    assert report.filename == "data.csv"
    assert report.target is not None
    assert report.target.name == "churn"
    assert report.grade in {"A", "B", "C", "D", "F"}
    assert report.generated_at.endswith("+00:00")
    assert len(report.column_profiles) == 3
    assert report.summary()["score"] == report.score


def test_build_report_missing_target_warns() -> None:
    frame = pd.DataFrame({"a": [1, 2, 3]})
    report = build_report(_loaded(frame), filename="x.csv", target="nope", settings=Settings())
    assert report.target is None
    assert any("not found" in warning for warning in report.warnings)


def test_build_report_small_dataset_warns() -> None:
    frame = pd.DataFrame({"a": [1, 2, 3]})
    report = build_report(_loaded(frame), filename="x.csv", target=None, settings=Settings())
    assert any("100 rows" in warning for warning in report.warnings)


def test_build_report_wide_dataset_warns() -> None:
    frame = pd.DataFrame({f"c{index}": [1, 2, 3] for index in range(60)})
    report = build_report(_loaded(frame), filename="wide.csv", target=None, settings=Settings())
    assert any("Wide dataset" in warning for warning in report.warnings)


def test_render_report_contains_key_sections() -> None:
    frame = pd.DataFrame(
        {
            "email": ["a@example.com", "b@example.com"],
            "amount": [1, 2],
            "churn": ["Yes", "No"],
        }
    )
    report = build_report(_loaded(frame), filename="demo.csv", target="churn", settings=Settings())
    html = render_report(report)
    assert "DatasetDoctor" in html
    assert "demo.csv" in html
    assert "Priority actions" in html
    assert "Score breakdown" in html
    assert "PII" in html
    # Real email must never appear; the masked value must.
    assert "a@example.com" not in html
    assert "a***@example.com" in html


def test_render_index_and_error() -> None:
    index = render_index(
        samples=[{"slug": "x", "name": "X", "description": "d"}],
        max_upload_mb=5,
        version="1.0.0",
    )
    assert "DatasetDoctor" in index
    assert "v1.0.0" in index

    error = render_error("Broken CSV", status=400)
    assert "Broken CSV" in error
    assert "400" in error
