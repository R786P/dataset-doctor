"""Allow-listed sample datasets served by the demo UI."""

from __future__ import annotations

from pathlib import Path

SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample_data"

SAMPLES: list[dict[str, str]] = [
    {
        "slug": "clean_customers",
        "filename": "clean_customers.csv",
        "name": "Clean customer churn",
        "description": "Balanced churn data with a binary target. Expect a high score.",
    },
    {
        "slug": "messy_customers",
        "filename": "messy_customers.csv",
        "name": "Messy CRM export",
        "description": "Missing values, duplicates, PII, outliers and class imbalance.",
    },
    {
        "slug": "clean_housing",
        "filename": "clean_housing.csv",
        "name": "Regression-ready housing",
        "description": "Numeric and categorical features with a continuous price target.",
    },
]

_BY_SLUG = {item["slug"]: item for item in SAMPLES}


def sample_path(slug: str) -> Path | None:
    item = _BY_SLUG.get(slug)
    if item is None:
        return None
    candidate = (SAMPLE_DIR / item["filename"]).resolve()
    try:
        candidate.relative_to(SAMPLE_DIR.resolve())
    except ValueError:
        return None
    return candidate if candidate.is_file() else None
