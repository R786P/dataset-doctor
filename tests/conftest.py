"""Shared pytest fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import app
from app.samples import SAMPLE_DIR

ROOT = Path(__file__).resolve().parent.parent
SAMPLE_DATA = SAMPLE_DIR


@pytest.fixture(scope="session")
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def settings() -> Settings:
    return Settings()


@pytest.fixture()
def clean_csv() -> bytes:
    return (
        b"customer_id,tenure,monthly_charges,contract,churn\n"
        b"C0001,12,20.5,Month-to-month,Yes\n"
        b"C0002,48,90.0,Two year,No\n"
        b"C0003,36,55.0,One year,No\n"
        b"C0004,5,110.0,Month-to-month,Yes\n"
    )


@pytest.fixture()
def sample_path() -> Path:
    return SAMPLE_DATA / "messy_customers.csv"
