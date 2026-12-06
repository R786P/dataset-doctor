"""Runtime configuration for DatasetDoctor.

All limits are intentionally environment-overridable so the same code can run
on a laptop, a small free-tier host, or a locked-down internal deployment.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache


def _env_int(name: str, default: int, minimum: int, maximum: int) -> int:
    try:
        value = int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        value = default
    return max(minimum, min(maximum, value))


def _env_float(name: str, default: float, minimum: float, maximum: float) -> float:
    try:
        value = float(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        value = default
    return max(minimum, min(maximum, value))


@dataclass(frozen=True)
class Settings:
    """Immutable process settings."""

    app_name: str = "DatasetDoctor"
    version: str = "1.0.0"
    max_upload_mb: int = 5
    max_rows: int = 50_000
    max_columns: int = 200
    sample_size: int = 5
    high_cardinality_min: int = 20
    high_cardinality_ratio: float = 0.50
    correlation_threshold: float = 0.90
    allowed_origins: tuple[str, ...] = ()

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    origins = tuple(
        item.strip() for item in os.getenv("ALLOWED_ORIGINS", "").split(",") if item.strip()
    )
    return Settings(
        max_upload_mb=_env_int("MAX_UPLOAD_MB", 5, 1, 50),
        max_rows=_env_int("MAX_ROWS", 50_000, 100, 200_000),
        max_columns=_env_int("MAX_COLUMNS", 200, 2, 1_000),
        sample_size=_env_int("SAMPLE_SIZE", 5, 1, 20),
        high_cardinality_min=_env_int("HIGH_CARDINALITY_MIN", 20, 2, 10_000),
        high_cardinality_ratio=_env_float("HIGH_CARDINALITY_RATIO", 0.50, 0.01, 1.0),
        correlation_threshold=_env_float("CORRELATION_THRESHOLD", 0.90, 0.50, 1.0),
        allowed_origins=origins,
    )
