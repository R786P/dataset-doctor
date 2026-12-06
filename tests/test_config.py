"""Configuration and sample allow-list."""

from __future__ import annotations

from app.config import Settings, get_settings
from app.samples import SAMPLES, sample_path


def test_defaults() -> None:
    settings = Settings()
    assert settings.max_upload_bytes == settings.max_upload_mb * 1024 * 1024
    assert settings.version == "1.0.0"


def test_env_overrides(monkeypatch) -> None:
    monkeypatch.setenv("MAX_UPLOAD_MB", "12")
    monkeypatch.setenv("MAX_ROWS", "1000")
    monkeypatch.setenv("SAMPLE_SIZE", "2")
    monkeypatch.setenv("CORRELATION_THRESHOLD", "0.8")
    monkeypatch.setenv("ALLOWED_ORIGINS", "https://a.example, https://b.example")
    get_settings.cache_clear()
    settings = get_settings()
    assert settings.max_upload_mb == 12
    assert settings.max_rows == 1000
    assert settings.sample_size == 2
    assert settings.correlation_threshold == 0.8
    assert settings.allowed_origins == ("https://a.example", "https://b.example")
    get_settings.cache_clear()


def test_invalid_env_falls_back(monkeypatch) -> None:
    monkeypatch.setenv("MAX_UPLOAD_MB", "not-a-number")
    monkeypatch.setenv("MAX_ROWS", "999999999")
    get_settings.cache_clear()
    settings = get_settings()
    assert settings.max_upload_mb == 5
    assert settings.max_rows == 200_000
    get_settings.cache_clear()


def test_sample_allow_list() -> None:
    slugs = {item["slug"] for item in SAMPLES}
    assert slugs == {"clean_customers", "messy_customers", "clean_housing"}
    for slug in slugs:
        assert sample_path(slug) is not None


def test_unknown_sample_slug() -> None:
    assert sample_path("../../etc/passwd") is None
