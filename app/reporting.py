"""HTML rendering shared by the web app and the CLI."""

from __future__ import annotations

from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.models import DatasetReport

BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"

_env = Environment(
    loader=FileSystemLoader(str(TEMPLATES_DIR)),
    autoescape=select_autoescape(["html", "xml"]),
    trim_blocks=True,
    lstrip_blocks=True,
)


def _human_bytes(value: int) -> str:
    size = float(value)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{size:.1f} GB"


def _score_class(score: int) -> str:
    if score >= 85:
        return "excellent"
    if score >= 70:
        return "good"
    if score >= 55:
        return "fair"
    if score >= 40:
        return "poor"
    return "critical"


def _commafy(value: int | float) -> str:
    return f"{value:,}"


_env.filters["human_bytes"] = _human_bytes
_env.filters["score_class"] = _score_class
_env.filters["commafy"] = _commafy


def _css() -> str:
    return (STATIC_DIR / "style.css").read_text(encoding="utf-8")


def render_index(*, samples: list[dict[str, str]], max_upload_mb: int, version: str) -> str:
    template = _env.get_template("index.html")
    return template.render(
        samples=samples,
        max_upload_mb=max_upload_mb,
        version=version,
        css=_css(),
    )


def render_report(report: DatasetReport) -> str:
    template = _env.get_template("report.html")
    return template.render(report=report, css=_css())


def render_error(message: str, *, status: int = 400) -> str:
    template = _env.get_template("error.html")
    return template.render(message=message, status=status, css=_css())
