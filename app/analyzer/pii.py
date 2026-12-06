"""Privacy checks and masking.

DatasetDoctor never shows raw PII in a report. Detection is heuristic: column
names catch obvious cases, and value patterns catch the rest. False positives
are much cheaper than leaking an email address in a shared HTML report.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

import pandas as pd

_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_PHONE = re.compile(r"(?<!\d)(?:\+\d{1,3}[\s.\-]?)?[6-9]\d{9}(?!\d)")
_INTL_PHONE = re.compile(r"(?<!\d)\+\d{10,15}(?!\d)")
_AADHAAR = re.compile(r"(?<!\d)\d{4}[\s\-]?\d{4}[\s\-]?\d{4}(?!\d)")
_PAN = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")
_CARD = re.compile(r"(?<!\d)(?:\d[ \-]?){13,19}(?!\d)")
_IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_UUID = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)
_FORMULA = re.compile(r"^[=+\-@]")
_NUMERIC = re.compile(r"^[+-]?\d+(?:\.\d+)?$")

_KEYWORDS: dict[str, set[str]] = {
    "email": {"email", "mail", "e-mail"},
    "phone": {"phone", "mobile", "telephone", "whatsapp", "contact", "cell"},
    "name": {"name", "fullname", "surname", "firstname", "lastname", "username"},
    "address": {
        "address",
        "street",
        "city",
        "state",
        "zip",
        "postal",
        "pincode",
        "location",
        "latitude",
        "longitude",
        "geo",
    },
    "government_id": {
        "aadhaar",
        "aadhar",
        "pan",
        "ssn",
        "passport",
        "license",
        "voter",
        "nationalid",
    },
    "financial": {"card", "creditcard", "debitcard", "cvv", "account", "iban", "bank"},
    "date_of_birth": {"dob", "birth", "birthdate"},
    "ip_address": {"ip", "ipaddress"},
}


def _tokens(name: str) -> set[str]:
    return {token for token in re.split(r"[^a-z0-9]+", name.lower()) if token}


def _matches(pattern: re.Pattern[str], values: Iterable[str]) -> int:
    return sum(1 for value in values if pattern.search(value))


def _luhn(number: str) -> bool:
    digits = [int(char) for char in number if char.isdigit()]
    if not 13 <= len(digits) <= 19:
        return False
    checksum = 0
    parity = len(digits) % 2
    for index, digit in enumerate(digits):
        if index % 2 == parity:
            digit *= 2
            if digit > 9:
                digit -= 9
        checksum += digit
    return checksum % 10 == 0


def detect_pii_types(series: pd.Series, column_name: str) -> list[str]:
    """Return a sorted list such as ``["email", "phone"]``."""
    found: set[str] = set()
    tokens = _tokens(column_name)
    for pii_type, words in _KEYWORDS.items():
        if tokens & words:
            found.add(pii_type)

    values = [str(value) for value in series.dropna().astype(str).head(200)]
    if not values:
        return sorted(found)

    if any(_EMAIL.search(value) for value in values):
        found.add("email")

    phone_hits = _matches(_PHONE, values) + _matches(_INTL_PHONE, values)
    if phone_hits >= 2 or ("phone" in found and phone_hits >= 1):
        found.add("phone")

    aadhaar_hits = _matches(_AADHAAR, values)
    if aadhaar_hits >= 2 or ("government_id" in found and aadhaar_hits >= 1):
        found.add("government_id")

    if any(_PAN.search(value) for value in values):
        found.add("government_id")

    if any(_luhn(value) for value in values if _CARD.fullmatch(value.strip())):
        found.add("financial")

    if _matches(_IPV4, values) >= 2:
        found.add("ip_address")

    if any(_UUID.search(value) for value in values):
        found.add("uuid")

    return sorted(found)


def mask_value(value: object, pii_types: list[str] | None = None) -> str:
    """Mask a single value; safe to call for non-PII values too."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    text = str(value)
    types = set(pii_types or [])
    if not types:
        return text

    if "email" in types and "@" in text:
        local, _, domain = text.partition("@")
        return f"{local[:1]}***@{domain}"

    digits = re.sub(r"\D", "", text)
    if "financial" in types and len(digits) >= 4:
        return f"**** **** **** {digits[-4:]}"
    if "government_id" in types and len(digits) >= 4:
        return f"XXXX XXXX {digits[-4:]}"
    if "phone" in types and len(digits) >= 2:
        return f"***{digits[-2:]}"
    if "ip_address" in types:
        parts = text.split(".")
        if len(parts) == 4:
            return f"{parts[0]}.***.***.{parts[-1]}"
    if "uuid" in types and len(text) >= 8:
        return f"{text[:4]}...{text[-4:]}"

    if len(text) <= 1:
        return "*"
    return f"{text[:1]}***"


def formula_risk_count(series: pd.Series) -> int:
    """Count spreadsheet-formula-looking strings (CSV injection signal)."""
    values = series.dropna().astype(str)
    if values.empty:
        return 0
    risky = values.str.match(_FORMULA, na=False)
    numeric_like = values.str.match(_NUMERIC, na=False)
    return int((risky & ~numeric_like).sum())


def is_formula_risk(value: object) -> bool:
    text = "" if value is None else str(value)
    return bool(_FORMULA.match(text)) and not bool(_NUMERIC.match(text))
