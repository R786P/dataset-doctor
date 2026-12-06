"""CLI behaviour."""

from __future__ import annotations

import json

from app.cli import main


def _write_csv(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text(
        "customer_id,amount,churn\nC1,10.0,Yes\nC2,20.0,No\nC3,30.0,Yes\nC4,40.0,No\n",
        encoding="utf-8",
    )
    return path


def test_cli_summary(tmp_path, capsys) -> None:
    path = _write_csv(tmp_path)
    assert main([str(path), "--target", "churn"]) == 0
    out = capsys.readouterr().out
    assert "DatasetDoctor report" in out
    assert "Score:" in out
    assert "Target: churn" in out


def test_cli_json(tmp_path, capsys) -> None:
    path = _write_csv(tmp_path)
    assert main([str(path), "--format", "json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["rows"] == 4
    assert payload["filename"] == "data.csv"


def test_cli_html_output_file(tmp_path, capsys) -> None:
    path = _write_csv(tmp_path)
    out = tmp_path / "report.html"
    assert main([str(path), "--format", "html", "-o", str(out)]) == 0
    assert "wrote" in capsys.readouterr().out
    html = out.read_text(encoding="utf-8")
    assert "DatasetDoctor" in html


def test_cli_missing_file(tmp_path, capsys) -> None:
    assert main([str(tmp_path / "nope.csv")]) == 2
    assert "not found" in capsys.readouterr().err.lower()


def test_cli_fail_under(tmp_path, capsys) -> None:
    path = _write_csv(tmp_path)
    assert main([str(path), "--fail-under", "101"]) == 1
    assert "fail-under" in capsys.readouterr().err


def test_cli_limits_are_clamped(tmp_path, capsys) -> None:
    path = _write_csv(tmp_path)
    assert main([str(path), "--max-mb", "999", "--max-rows", "1", "--max-columns", "1"]) in {
        0,
        2,
    }


def test_cli_version(capsys) -> None:
    try:
        main(["--version"])
    except SystemExit as exc:  # argparse exits 0
        assert exc.code == 0
    assert "1.0.0" in capsys.readouterr().out
