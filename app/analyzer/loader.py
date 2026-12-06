"""Safe CSV loading.

The loader is deliberately conservative: it never writes uploaded bytes to
disk, rejects binary payloads, caps rows/columns before analysis, and repairs
duplicate or blank headers instead of failing deep inside pandas.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd


class CsvLoadError(ValueError):
    """Raised when an upload cannot be parsed safely."""


@dataclass
class LoadedCsv:
    frame: pd.DataFrame
    encoding: str
    delimiter: str
    warnings: list[str] = field(default_factory=list)


def _decode(data: bytes) -> tuple[str, str, list[str]]:
    if not data:
        raise CsvLoadError("The file is empty.")
    if b"\x00" in data:
        raise CsvLoadError("Binary data is not supported. Upload a text CSV file.")

    warnings: list[str] = []
    if data.startswith(b"\xef\xbb\xbf"):
        return data.decode("utf-8-sig"), "utf-8-sig", warnings
    try:
        return data.decode("utf-8"), "utf-8", warnings
    except UnicodeDecodeError:
        warnings.append("File was not valid UTF-8; decoded as Latin-1.")
        return data.decode("latin-1"), "latin-1", warnings


def _detect_delimiter(text: str) -> tuple[str, list[str]]:
    sample = text[:8192]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        delimiter = dialect.delimiter
    except csv.Error:
        delimiter = ","
    warnings: list[str] = []
    if delimiter != ",":
        label = "tab" if delimiter == "\t" else delimiter
        warnings.append(f"Detected a non-comma delimiter ({label!r}).")
    return delimiter, warnings


def _clean_headers(raw_header: list[str]) -> tuple[list[str], list[str]]:
    warnings: list[str] = []
    seen: dict[str, int] = {}
    cleaned: list[str] = []
    duplicates: set[str] = set()

    for index, value in enumerate(raw_header, start=1):
        name = (value or "").strip().strip("\ufeff")
        if not name:
            name = f"column_{index}"
            warnings.append(f"Blank header at position {index} renamed to {name}.")
        if name in seen:
            duplicates.add(name)
            seen[name] += 1
            name = f"{name}_{seen[name]}"
        else:
            seen[name] = 1
        cleaned.append(name)

    if duplicates:
        names = ", ".join(sorted(duplicates))
        warnings.append(f"Duplicate column name(s) repaired: {names}.")
    return cleaned, warnings


def _read_header(text: str, delimiter: str) -> list[str]:
    try:
        reader = csv.reader(io.StringIO(text), delimiter=delimiter)
        return next(reader)
    except (StopIteration, csv.Error) as exc:
        raise CsvLoadError("Could not read the CSV header row.") from exc


def load_csv_bytes(
    data: bytes,
    *,
    max_bytes: int = 5 * 1024 * 1024,
    max_rows: int = 50_000,
    max_columns: int = 200,
    filename: str = "upload.csv",
) -> LoadedCsv:
    """Parse bytes into a DataFrame with hard safety limits."""
    if len(data) > max_bytes:
        raise CsvLoadError(
            f"File is {len(data) / 1024 / 1024:.1f} MB; the limit is "
            f"{max_bytes / 1024 / 1024:.0f} MB."
        )

    text, encoding, warnings = _decode(data)
    delimiter, delimiter_warnings = _detect_delimiter(text)
    warnings.extend(delimiter_warnings)

    raw_header = _read_header(text, delimiter)
    if not raw_header:
        raise CsvLoadError("The CSV has no columns.")
    if len(raw_header) > max_columns:
        raise CsvLoadError(f"CSV has {len(raw_header)} columns; the limit is {max_columns}.")
    headers, header_warnings = _clean_headers(raw_header)
    warnings.extend(header_warnings)

    try:
        frame = pd.read_csv(
            io.StringIO(text),
            sep=delimiter,
            nrows=max_rows + 1,
            low_memory=False,
            skip_blank_lines=True,
        )
    except pd.errors.EmptyDataError as exc:
        raise CsvLoadError("The CSV has no data rows.") from exc
    except (pd.errors.ParserError, ValueError, UnicodeError) as exc:
        raise CsvLoadError(f"Could not parse CSV: {exc}") from exc

    if frame.empty:
        raise CsvLoadError("The CSV has no data rows.")
    if len(frame) > max_rows:
        raise CsvLoadError(f"CSV has more than {max_rows:,} rows. Split it or raise MAX_ROWS.")

    # pandas mangles duplicate headers itself; align with our repaired names.
    if len(headers) == len(frame.columns):
        frame.columns = headers
    else:  # pragma: no cover - defensive: pandas changed header count
        frame.columns = [f"column_{i + 1}" for i in range(len(frame.columns))]

    frame = frame.dropna(axis=1, how="all")
    if frame.empty or len(frame.columns) == 0:
        raise CsvLoadError("The CSV has no usable columns after removing empty ones.")

    # Keep the upload name safe for display only; it is never used as a path.
    safe_name = Path(filename or "upload.csv").name
    if not safe_name.lower().endswith((".csv", ".tsv", ".txt")):
        warnings.append(f"Unexpected file extension in {safe_name!r}; parsed as CSV.")

    return LoadedCsv(frame=frame, encoding=encoding, delimiter=delimiter, warnings=warnings)


def load_csv_path(
    path: str | Path,
    *,
    max_bytes: int = 5 * 1024 * 1024,
    max_rows: int = 50_000,
    max_columns: int = 200,
) -> LoadedCsv:
    file_path = Path(path)
    if not file_path.exists():
        raise CsvLoadError(f"File not found: {file_path}")
    if not file_path.is_file():
        raise CsvLoadError(f"Not a file: {file_path}")
    return load_csv_bytes(
        file_path.read_bytes(),
        max_bytes=max_bytes,
        max_rows=max_rows,
        max_columns=max_columns,
        filename=file_path.name,
    )
