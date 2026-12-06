"""CSV loader behaviour and safety limits."""

from __future__ import annotations

import pytest

from app.analyzer.loader import CsvLoadError, load_csv_bytes, load_csv_path


def test_loads_basic_csv() -> None:
    loaded = load_csv_bytes(b"a,b\n1,x\n2,y\n")
    assert list(loaded.frame.columns) == ["a", "b"]
    assert len(loaded.frame) == 2
    assert loaded.encoding == "utf-8"
    assert loaded.delimiter == ","


def test_detects_semicolon_delimiter() -> None:
    loaded = load_csv_bytes(b"a;b\n1;2\n3;4\n")
    assert loaded.delimiter == ";"
    assert list(loaded.frame.columns) == ["a", "b"]
    assert any("delimiter" in warning for warning in loaded.warnings)


def test_detects_tab_delimiter() -> None:
    loaded = load_csv_bytes(b"a\tb\n1\t2\n3\t4\n")
    assert loaded.delimiter == "\t"
    assert any("tab" in warning for warning in loaded.warnings)


def test_strips_bom() -> None:
    loaded = load_csv_bytes("\ufeffname,value\nA,1\n".encode("utf-8"))
    assert list(loaded.frame.columns) == ["name", "value"]
    assert loaded.encoding == "utf-8-sig"


def test_falls_back_to_latin1() -> None:
    loaded = load_csv_bytes(b"name,city\nAndr\xe9,Z\xfcrich\n")
    assert loaded.encoding == "latin-1"
    assert any("Latin-1" in warning for warning in loaded.warnings)


def test_repairs_blank_and_duplicate_headers() -> None:
    loaded = load_csv_bytes(b"a,,a\n1,2,3\n")
    assert list(loaded.frame.columns) == ["a", "column_2", "a_2"]
    joined = " ".join(loaded.warnings)
    assert "Blank header" in joined
    assert "Duplicate column" in joined


def test_empty_file_rejected() -> None:
    with pytest.raises(CsvLoadError, match="empty"):
        load_csv_bytes(b"")


def test_binary_file_rejected() -> None:
    with pytest.raises(CsvLoadError, match="Binary"):
        load_csv_bytes(b"a,b\n\x00\x01\x02\n")


def test_header_only_rejected() -> None:
    with pytest.raises(CsvLoadError):
        load_csv_bytes(b"a,b\n")


def test_size_limit_enforced() -> None:
    with pytest.raises(CsvLoadError, match="limit"):
        load_csv_bytes(b"a,b\n1,2\n", max_bytes=3)


def test_row_limit_enforced() -> None:
    rows = "a\n" + "\n".join(str(index) for index in range(10))
    with pytest.raises(CsvLoadError, match="rows"):
        load_csv_bytes(rows.encode(), max_rows=5)


def test_column_limit_enforced() -> None:
    too_wide = ",".join(f"c{index}" for index in range(10)) + "\n" + ",".join("1" * 10) + "\n"
    with pytest.raises(CsvLoadError, match="columns"):
        load_csv_bytes(too_wide.encode(), max_columns=5)


def test_unusable_columns_rejected() -> None:
    with pytest.raises(CsvLoadError, match="usable columns"):
        load_csv_bytes(b"a,b\n,\n,\n")


def test_unexpected_extension_warns() -> None:
    loaded = load_csv_bytes(b"a,b\n1,2\n", filename="data.xlsx")
    assert any("extension" in warning for warning in loaded.warnings)


def test_duplicate_header_values_are_preserved() -> None:
    loaded = load_csv_bytes(b"a,a\n1,2\n3,4\n")
    row = loaded.frame.iloc[0].tolist()
    assert row == [1, 2]


def test_load_csv_path_missing(tmp_path) -> None:
    with pytest.raises(CsvLoadError, match="not found"):
        load_csv_path(tmp_path / "nope.csv")


def test_load_csv_path_directory(tmp_path) -> None:
    with pytest.raises(CsvLoadError, match="Not a file"):
        load_csv_path(tmp_path)


def test_load_csv_path_ok(tmp_path) -> None:
    path = tmp_path / "ok.csv"
    path.write_text("a,b\n1,2\n", encoding="utf-8")
    loaded = load_csv_path(path)
    assert len(loaded.frame) == 1
