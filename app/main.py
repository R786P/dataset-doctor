"""FastAPI entrypoint for DatasetDoctor."""

from __future__ import annotations

import logging

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.analyzer.loader import CsvLoadError, load_csv_bytes
from app.analyzer.report import build_report
from app.config import get_settings
from app.models import DatasetReport
from app.reporting import STATIC_DIR, render_error, render_index, render_report
from app.samples import SAMPLES, sample_path

logger = logging.getLogger(__name__)
settings = get_settings()

app = FastAPI(
    title="DatasetDoctor",
    version=settings.version,
    description=(
        "Audit a CSV for missing values, duplicates, PII, leakage and ML readiness. "
        "Uploads are processed in memory and are never stored."
    ),
    license_info={"name": "MIT"},
)

if settings.allowed_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.allowed_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; script-src 'self'; object-src 'none'; "
        "base-uri 'self'; form-action 'self'; frame-ancestors 'none'",
    )
    if request.url.path.startswith("/api/") or request.url.path == "/analyze":
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(CsvLoadError)
async def csv_error_handler(request: Request, exc: CsvLoadError) -> JSONResponse | HTMLResponse:
    message = str(exc)
    if request.url.path.startswith("/api/"):
        return JSONResponse({"detail": message}, status_code=400)
    return HTMLResponse(render_error(message, status=400), status_code=400)


async def _read_upload(file: UploadFile) -> bytes:
    if not file.filename:
        raise CsvLoadError("Please choose a CSV file.")
    data = await file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        raise CsvLoadError(f"File exceeds the {settings.max_upload_mb} MB upload limit.")
    return data


async def _audit(file: UploadFile, target: str) -> DatasetReport:
    data = await _read_upload(file)
    loaded = load_csv_bytes(
        data,
        max_bytes=settings.max_upload_bytes,
        max_rows=settings.max_rows,
        max_columns=settings.max_columns,
        filename=file.filename or "upload.csv",
    )
    return build_report(
        loaded,
        filename=file.filename or "upload.csv",
        target=target.strip() or None,
        settings=settings,
    )


@app.get("/", response_class=HTMLResponse)
async def index() -> HTMLResponse:
    return HTMLResponse(
        render_index(
            samples=SAMPLES,
            max_upload_mb=settings.max_upload_mb,
            version=settings.version,
        )
    )


@app.get("/health")
async def health() -> dict[str, object]:
    return {
        "status": "ok",
        "version": settings.version,
        "max_upload_mb": settings.max_upload_mb,
        "max_rows": settings.max_rows,
        "samples": len(SAMPLES),
    }


@app.post("/analyze", response_class=HTMLResponse)
async def analyze_page(
    file: UploadFile = File(...),
    target: str = Form(""),
) -> HTMLResponse:
    report = await _audit(file, target)
    return HTMLResponse(render_report(report))


@app.post("/api/analyze", response_model=DatasetReport)
async def analyze_api(
    file: UploadFile = File(...),
    target: str = Form(""),
) -> DatasetReport:
    return await _audit(file, target)


@app.get("/sample/{slug}")
async def download_sample(slug: str) -> FileResponse:
    path = sample_path(slug)
    if path is None:
        raise HTTPException(status_code=404, detail="Sample dataset not found.")
    return FileResponse(path, media_type="text/csv", filename=path.name)


@app.get("/api/sample/{slug}")
async def download_sample_api(slug: str) -> FileResponse:
    return await download_sample(slug)


if __name__ == "__main__":  # pragma: no cover
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=False)  # noqa: S104
