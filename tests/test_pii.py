"""PII detection and masking."""

from __future__ import annotations

import pandas as pd

from app.analyzer.pii import (
    detect_pii_types,
    formula_risk_count,
    is_formula_risk,
    mask_value,
)
from app.analyzer.stats import infer_kind


def test_detects_email_by_value() -> None:
    series = pd.Series(["a@example.com", "b@example.org", "c@example.net"])
    assert "email" in detect_pii_types(series, "contact")


def test_detects_phone_by_name_and_value() -> None:
    series = pd.Series(["9876543210", "9123456780", "9000000001"])
    assert "phone" in detect_pii_types(series, "mobile_number")


def test_detects_government_id() -> None:
    series = pd.Series(["1234 5678 9012", "2345 6789 0123", "3456 7890 1234"])
    assert "government_id" in detect_pii_types(series, "aadhaar")


def test_detects_pan() -> None:
    series = pd.Series(["ABCDE1234F", "PQRSX9876Z"])
    assert "government_id" in detect_pii_types(series, "pan_card")


def test_detects_card_with_luhn() -> None:
    series = pd.Series(["4111111111111111", "5500005555555559"])
    assert "financial" in detect_pii_types(series, "payment")


def test_detects_ip_address() -> None:
    series = pd.Series(["192.168.1.10", "10.0.0.4", "172.16.5.9"])
    assert "ip_address" in detect_pii_types(series, "source")


def test_detects_uuid() -> None:
    series = pd.Series(
        [
            "123e4567-e89b-12d3-a456-426614174000",
            "223e4567-e89b-12d3-a456-426614174001",
        ]
    )
    assert "uuid" in detect_pii_types(series, "request")


def test_non_pii_values_are_clean() -> None:
    series = pd.Series(["alpha", "beta", "gamma"])
    assert detect_pii_types(series, "category") == []


def test_mask_email() -> None:
    masked = mask_value("alice@example.com", ["email"])
    assert masked == "a***@example.com"


def test_mask_card() -> None:
    masked = mask_value("4111 1111 1111 1111", ["financial"])
    assert masked.endswith("1111")
    assert "4111 1111" not in masked


def test_mask_phone() -> None:
    assert mask_value("9876543210", ["phone"]) == "***10"


def test_mask_ip() -> None:
    assert mask_value("192.168.1.10", ["ip_address"]) == "192.***.***.10"


def test_mask_uuid() -> None:
    masked = mask_value("123e4567-e89b-12d3-a456-426614174000", ["uuid"])
    assert masked.startswith("123e")
    assert masked.endswith("4000")


def test_mask_default_and_empty() -> None:
    assert mask_value("hello") == "hello"
    assert mask_value("x", ["email"]) == "*"
    assert mask_value(None, ["phone"]) == ""
    assert mask_value(float("nan"), ["phone"]) == ""


def test_formula_risk() -> None:
    series = pd.Series(["=SUM(A1:A2)", "+1", "-1", "@cmd", "hello"])
    assert formula_risk_count(series) == 2
    assert is_formula_risk("=cmd|'/c calc'!A0")
    assert not is_formula_risk("-42")


def test_numeric_strings_are_categorical_not_datetime() -> None:
    assert infer_kind(pd.Series(["1", "2", "3"])) == "categorical"
