"""HTTP API and page rendering tests."""

from __future__ import annotations

from dataclasses import replace

from fastapi.testclient import TestClient

import app.main as main_module
from app.main import app


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["version"] == "1.0.0"
    assert body["samples"] == 3


def test_index(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "DatasetDoctor" in response.text
    assert "Run an audit" in response.text


def test_security_headers(client: TestClient) -> None:
    response = client.get("/")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "Content-Security-Policy" in response.headers


def test_sample_download(client: TestClient) -> None:
    response = client.get("/sample/clean_customers")
    assert response.status_code == 200
    assert "text/csv" in response.headers["content-type"]
    assert "customer_id" in response.text


def test_unknown_sample_404(client: TestClient) -> None:
    assert client.get("/sample/does-not-exist").status_code == 404
    assert client.get("/api/sample/does-not-exist").status_code == 404


def test_api_sample_download(client: TestClient) -> None:
    response = client.get("/api/sample/clean_housing")
    assert response.status_code == 200
    assert "price_lakh" in response.text


def test_api_analyze_ok(client: TestClient, clean_csv: bytes) -> None:
    response = client.post(
        "/api/analyze",
        files={"file": ("customers.csv", clean_csv, "text/csv")},
        data={"target": "churn"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["filename"] == "customers.csv"
    assert body["rows"] == 4
    assert body["target"]["name"] == "churn"
    assert isinstance(body["column_profiles"], list)


def test_api_analyze_without_target(client: TestClient, clean_csv: bytes) -> None:
    response = client.post(
        "/api/analyze",
        files={"file": ("customers.csv", clean_csv, "text/csv")},
    )
    assert response.status_code == 200
    assert response.json()["target"] is None


def test_page_analyze_renders(client: TestClient, clean_csv: bytes) -> None:
    response = client.post(
        "/analyze",
        files={"file": ("customers.csv", clean_csv, "text/csv")},
        data={"target": "churn"},
    )
    assert response.status_code == 200
    assert "customers.csv" in response.text
    assert "Priority actions" in response.text


def test_api_bad_csv_returns_400(client: TestClient) -> None:
    response = client.post(
        "/api/analyze",
        files={"file": ("bad.csv", b"", "text/csv")},
    )
    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()


def test_page_bad_csv_renders_error(client: TestClient) -> None:
    response = client.post(
        "/analyze",
        files={"file": ("bad.csv", b"a,b\n", "text/csv")},
    )
    assert response.status_code == 400
    assert "Could not analyse file" in response.text


def test_api_missing_file_field(client: TestClient) -> None:
    assert client.post("/api/analyze").status_code == 422


def test_upload_limit_enforced(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(
        main_module,
        "settings",
        replace(main_module.settings, max_upload_mb=1),
    )
    payload = b"a,b\n" + b"1,2\n" * 300_000
    with TestClient(app) as fresh:
        response = fresh.post(
            "/api/analyze",
            files={"file": ("big.csv", payload, "text/csv")},
        )
    assert response.status_code == 400
    assert "limit" in response.json()["detail"].lower()


def test_analyze_returns_no_store_cache_header(client: TestClient, clean_csv: bytes) -> None:
    response = client.post(
        "/api/analyze",
        files={"file": ("c.csv", clean_csv, "text/csv")},
    )
    assert response.headers["Cache-Control"] == "no-store"
