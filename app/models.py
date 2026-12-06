"""Typed response models shared by the API, CLI and HTML report."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

Severity = Literal["critical", "warning", "info"]
ColumnKind = Literal["numeric", "categorical", "datetime", "text", "boolean", "unknown"]


class TopValue(BaseModel):
    value: str
    count: int
    pct: float


class ColumnProfile(BaseModel):
    name: str
    dtype: str
    kind: ColumnKind
    non_null: int
    missing: int
    missing_pct: float
    unique: int
    unique_pct: float
    sample: list[str] = Field(default_factory=list)
    top_values: list[TopValue] = Field(default_factory=list)
    is_constant: bool = False
    is_high_cardinality: bool = False
    is_id_like: bool = False
    pii_types: list[str] = Field(default_factory=list)
    formula_risk: int = 0
    outlier_count: int = 0
    outlier_pct: float = 0.0
    minimum: float | None = None
    maximum: float | None = None
    mean: float | None = None
    median: float | None = None
    std: float | None = None
    skew: float | None = None
    date_min: str | None = None
    date_max: str | None = None
    avg_length: float | None = None
    max_length: int | None = None


class ClassCount(BaseModel):
    label: str
    count: int
    pct: float


class TargetProfile(BaseModel):
    name: str
    kind: Literal["classification", "regression"]
    missing: int
    unique: int
    classes: list[ClassCount] = Field(default_factory=list)
    imbalance_ratio: float | None = None
    majority_pct: float | None = None
    baseline_accuracy: float | None = None
    mean: float | None = None
    std: float | None = None
    minimum: float | None = None
    maximum: float | None = None


class Recommendation(BaseModel):
    severity: Severity
    code: str
    title: str
    detail: str
    action: str


class Correlation(BaseModel):
    left: str
    right: str
    value: float


class DatasetReport(BaseModel):
    filename: str
    generated_at: str
    rows: int
    columns: int
    memory_bytes: int
    duplicate_rows: int
    duplicate_pct: float
    total_missing_pct: float
    score: int
    grade: str
    breakdown: dict[str, int] = Field(default_factory=dict)
    target: TargetProfile | None = None
    column_profiles: list[ColumnProfile] = Field(default_factory=list)
    recommendations: list[Recommendation] = Field(default_factory=list)
    correlations: list[Correlation] = Field(default_factory=list)
    pii_columns: list[str] = Field(default_factory=list)
    constant_columns: list[str] = Field(default_factory=list)
    high_cardinality_columns: list[str] = Field(default_factory=list)
    id_like_columns: list[str] = Field(default_factory=list)
    formula_risk_columns: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    encoding: str = "utf-8"
    delimiter: str = ","

    def summary(self) -> dict[str, Any]:
        """Small, stable subset used by CLI and health checks."""
        return {
            "filename": self.filename,
            "rows": self.rows,
            "columns": self.columns,
            "score": self.score,
            "grade": self.grade,
            "duplicate_rows": self.duplicate_rows,
            "total_missing_pct": self.total_missing_pct,
            "pii_columns": self.pii_columns,
        }
