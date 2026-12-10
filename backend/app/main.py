"""
FileCraft FastAPI Backend Application.
Exposes REST endpoints for:
  1. Photo & Image Preparation Tools (/api/v1/images/*)
  2. Document Conversion, PDF, Spreadsheet & OCR Tools (/api/v1/documents/*, /api/v1/pdf/*, /api/v1/ocr/*)
  3. Public Config & Limits (/api/v1/config)
Zero accounts required, automatic temp cleanup, strict validation, and rate limiting.
"""

from __future__ import annotations

import base64
import json
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response

from app.config import settings
from app.security.validator import RateLimiter, ValidationError
from app.services.document_service import VALID_CONVERSIONS, convert_document
from app.services.image_service import ImageProcessOptions, batch_process_images, process_image
from app.services.ocr_service import run_ocr
from app.services.pdf_service import (
    PasswordRequiredError,
    compress_pdf,
    inspect_pdf,
    merge_pdfs,
    organize_pdf_pages,
    split_pdf,
)
from app.services.spreadsheet_service import csv_to_xlsx, xlsx_to_csv
from app.utils.storage import sweep_expired_jobs

app = FastAPI(
    title="FileCraft API",
    version="1.0.0",
    description="Privacy-first photo, signature, and document preparation API for official submissions.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.allowed_origins),
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition", "X-FileCraft-Meta"],
)

rate_limiter = RateLimiter(max_requests=settings.limits.rate_limit_per_minute, window_seconds=60)


@app.middleware("http")
async def security_and_rate_limit_middleware(request: Request, call_next):
    client_ip = request.client.host if request.client else "unknown"
    if request.url.path.startswith("/api/v1/") and not rate_limiter.check(client_ip):
        return JSONResponse(
            status_code=429,
            content={"detail": "Too many requests. Please wait a moment and try again."},
        )
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Cache-Control"] = "no-store"
    return response


def _file_response(data: bytes, filename: str, media_type: str, meta: dict) -> Response:
    encoded_meta = base64.b64encode(json.dumps(meta).encode("utf-8")).decode("ascii")
    return Response(
        content=data,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-FileCraft-Meta": encoded_meta,
        },
    )


def _handle_error(exc: Exception) -> None:
    if isinstance(exc, PasswordRequiredError):
        raise HTTPException(status_code=423, detail=str(exc)) from exc
    if isinstance(exc, ValidationError):
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    raise HTTPException(status_code=500, detail="An unexpected processing error occurred.") from exc


@app.get("/api/v1/health")
def health_check():
    swept = sweep_expired_jobs()
    return {"status": "ok", "app": settings.app_name, "swept_temp_jobs": swept}


@app.get("/api/v1/config")
def get_public_config():
    return {
        "app_name": settings.app_name,
        "limits": {
            "max_upload_size_mb": settings.limits.max_upload_size_mb,
            "max_batch_files": settings.limits.max_batch_files,
            "max_pdf_pages": settings.limits.max_pdf_pages,
            "max_processing_seconds": settings.limits.max_processing_seconds,
            "max_concurrent_tasks": settings.limits.max_concurrent_tasks,
        },
        "ads": {
            "enabled": settings.ads.enabled,
            "provider": settings.ads.provider,
        },
        "valid_document_conversions": VALID_CONVERSIONS,
        "ocr_languages": list(settings.ocr_supported_langs),
    }


# ---------------------------------------------------------------------------
# SECTION 1: PHOTO & IMAGE PREPARATION TOOLS
# ---------------------------------------------------------------------------


@app.post("/api/v1/images/process")
async def api_process_image(
    file: UploadFile = File(...),
    output_format: str = Form("jpg"),
    width: Optional[int] = Form(None),
    height: Optional[int] = Form(None),
    fit_mode: str = Form("crop"),
    rotation: int = Form(0),
    crop_box: Optional[str] = Form(None),
    min_kb: Optional[float] = Form(None),
    max_kb: Optional[float] = Form(None),
    target_kb: Optional[float] = Form(None),
    quality: int = Form(88),
    background_color: Optional[str] = Form(None),
    remove_background: bool = Form(False),
    desired_filename: Optional[str] = Form(None),
):
    raw = await file.read()
    parsed_crop = None
    if crop_box:
        try:
            vals = json.loads(crop_box)
            parsed_crop = (float(vals[0]), float(vals[1]), float(vals[2]), float(vals[3]))
        except Exception as exc:
            raise HTTPException(status_code=400, detail="Invalid crop_box JSON.") from exc
    try:
        opts = ImageProcessOptions(
            output_format=output_format,
            width=width,
            height=height,
            fit_mode=fit_mode,  # type: ignore[arg-type]
            rotation=rotation,
            crop_box=parsed_crop,
            min_kb=min_kb,
            max_kb=max_kb,
            target_kb=target_kb,
            quality=quality,
            background_color=background_color,
            remove_background=remove_background,
            desired_filename=desired_filename,
        )
        result = process_image(file.filename or "image.jpg", raw, opts)
    except Exception as exc:
        _handle_error(exc)

    mime_map = {"JPG": "image/jpeg", "JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}
    meta = {
        "original_filename": result.original_filename,
        "output_filename": result.filename,
        "output_format": result.output_format,
        "original_size_bytes": result.original_size_bytes,
        "final_size_bytes": result.final_size_bytes,
        "original_dimensions": f"{result.original_width}x{result.original_height}",
        "final_dimensions": f"{result.final_width}x{result.final_height}",
        "quality_used": result.quality_used,
        "meets_size_requirement": result.meets_size_requirement,
        "warnings": result.warnings,
    }
    return _file_response(result.data, result.filename, mime_map.get(result.output_format, "application/octet-stream"), meta)


@app.post("/api/v1/images/batch")
async def api_batch_images(
    files: list[UploadFile] = File(...),
    output_format: str = Form("jpg"),
    width: Optional[int] = Form(None),
    height: Optional[int] = Form(None),
    fit_mode: str = Form("crop"),
    max_kb: Optional[float] = Form(None),
    quality: int = Form(85),
    custom_filenames: Optional[str] = Form(None),
    zip_filename: Optional[str] = Form("FileCraft_Batch_Images.zip"),
):
    names_list: list[str | None] = []
    if custom_filenames:
        try:
            names_list = json.loads(custom_filenames)
        except Exception as exc:
            raise HTTPException(status_code=400, detail="Invalid custom_filenames JSON.") from exc

    payloads: list[tuple[str, bytes, str | None]] = []
    for idx, f in enumerate(files):
        raw = await f.read()
        cname = names_list[idx] if idx < len(names_list) else None
        payloads.append((f.filename or f"image_{idx+1}.jpg", raw, cname))

    try:
        opts = ImageProcessOptions(
            output_format=output_format,
            width=width,
            height=height,
            fit_mode=fit_mode,  # type: ignore[arg-type]
            max_kb=max_kb,
            quality=quality,
        )
        zip_bytes, summaries = batch_process_images(payloads, opts)
    except Exception as exc:
        _handle_error(exc)

    return _file_response(
        zip_bytes,
        zip_filename or "FileCraft_Batch_Images.zip",
        "application/zip",
        {"files": summaries, "count": len(summaries)},
    )


# ---------------------------------------------------------------------------
# SECTION 2: DOCUMENT CONVERSION, PDF, SPREADSHEET & OCR TOOLS
# ---------------------------------------------------------------------------


@app.post("/api/v1/documents/convert")
async def api_convert_document(
    file: UploadFile = File(...),
    target_format: str = Form(...),
    password: Optional[str] = Form(None),
    desired_filename: Optional[str] = Form(None),
):
    raw = await file.read()
    try:
        res = convert_document(
            file.filename or "document",
            raw,
            target_format=target_format,
            password=password,
            desired_filename=desired_filename,
        )
    except Exception as exc:
        _handle_error(exc)

    return _file_response(
        res.data,
        res.filename,
        "application/octet-stream",
        {
            "original_filename": res.original_filename,
            "output_filename": res.filename,
            "source_format": res.source_format,
            "target_format": res.target_format,
            "original_size_bytes": res.original_size_bytes,
            "final_size_bytes": res.final_size_bytes,
            "warnings": res.warnings,
        },
    )


@app.post("/api/v1/spreadsheets/convert")
async def api_convert_spreadsheet(
    file: UploadFile = File(...),
    target_format: str = Form(...),
    delimiter: str = Form(","),
    encoding: str = Form("utf-8"),
    preserve_all_as_text: bool = Form(False),
    desired_filename: Optional[str] = Form(None),
):
    raw = await file.read()
    tgt = target_format.lower().lstrip(".")
    try:
        if tgt == "csv":
            res = xlsx_to_csv(
                file.filename or "sheet.xlsx",
                raw,
                delimiter=delimiter,
                encoding=encoding,
                desired_filename=desired_filename,
            )
            mime = "text/csv; charset=utf-8"
        elif tgt == "xlsx":
            res = csv_to_xlsx(
                file.filename or "data.csv",
                raw,
                delimiter=delimiter,
                encoding=encoding,
                preserve_all_as_text=preserve_all_as_text,
                desired_filename=desired_filename,
            )
            mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        else:
            raise ValidationError("Target format for spreadsheet conversion must be CSV or XLSX.")
    except Exception as exc:
        _handle_error(exc)

    return _file_response(
        res.data,
        res.filename,
        mime,
        {
            "original_filename": res.original_filename,
            "output_filename": res.filename,
            "row_count": res.row_count,
            "column_count": res.column_count,
            "original_size_bytes": res.original_size_bytes,
            "final_size_bytes": res.final_size_bytes,
            "warnings": res.warnings,
        },
    )


@app.post("/api/v1/pdf/inspect")
async def api_inspect_pdf(file: UploadFile = File(...), password: Optional[str] = Form(None)):
    raw = await file.read()
    try:
        return inspect_pdf(file.filename or "doc.pdf", raw, password)
    except Exception as exc:
        _handle_error(exc)


@app.post("/api/v1/pdf/merge")
async def api_merge_pdfs(
    files: list[UploadFile] = File(...),
    page_plan: Optional[str] = Form(None),
    passwords: Optional[str] = Form(None),
    desired_filename: Optional[str] = Form(None),
):
    pwd_list = json.loads(passwords) if passwords else []
    plan = json.loads(page_plan) if page_plan else None
    payloads = []
    for idx, f in enumerate(files):
        raw = await f.read()
        pwd = pwd_list[idx] if idx < len(pwd_list) else None
        payloads.append((f.filename or f"doc_{idx+1}.pdf", raw, pwd))
    try:
        res = merge_pdfs(payloads, page_plan=plan, desired_filename=desired_filename)
    except Exception as exc:
        _handle_error(exc)

    return _file_response(
        res.data,
        res.filename,
        "application/pdf",
        {
            "output_filename": res.filename,
            "original_size_bytes": res.original_size_bytes,
            "final_size_bytes": res.final_size_bytes,
            "page_count": res.page_count,
            "warnings": res.warnings,
        },
    )


@app.post("/api/v1/pdf/split")
async def api_split_pdf(
    file: UploadFile = File(...),
    mode: str = Form("ranges"),
    ranges_expr: Optional[str] = Form(None),
    group_size: Optional[int] = Form(None),
    password: Optional[str] = Form(None),
    desired_filename: Optional[str] = Form(None),
):
    raw = await file.read()
    try:
        res = split_pdf(
            file.filename or "doc.pdf",
            raw,
            mode=mode,  # type: ignore[arg-type]
            ranges_expr=ranges_expr,
            group_size=group_size,
            password=password,
            desired_filename=desired_filename,
        )
    except Exception as exc:
        _handle_error(exc)

    mime = "application/zip" if res.is_zip else "application/pdf"
    return _file_response(
        res.data,
        res.filename,
        mime,
        {
            "output_filename": res.filename,
            "original_size_bytes": res.original_size_bytes,
            "final_size_bytes": res.final_size_bytes,
            "page_count": res.page_count,
            "is_zip": res.is_zip,
            "warnings": res.warnings,
        },
    )


@app.post("/api/v1/pdf/organize")
async def api_organize_pdf(
    file: UploadFile = File(...),
    page_actions: str = Form(...),
    password: Optional[str] = Form(None),
    desired_filename: Optional[str] = Form(None),
):
    raw = await file.read()
    try:
        actions = json.loads(page_actions)
        res = organize_pdf_pages(
            file.filename or "doc.pdf",
            raw,
            page_actions=actions,
            password=password,
            desired_filename=desired_filename,
        )
    except Exception as exc:
        _handle_error(exc)

    return _file_response(
        res.data,
        res.filename,
        "application/pdf",
        {
            "output_filename": res.filename,
            "original_size_bytes": res.original_size_bytes,
            "final_size_bytes": res.final_size_bytes,
            "page_count": res.page_count,
            "warnings": res.warnings,
        },
    )


@app.post("/api/v1/pdf/compress")
async def api_compress_pdf(
    file: UploadFile = File(...),
    level: str = Form("medium"),
    target_kb: Optional[float] = Form(None),
    password: Optional[str] = Form(None),
    desired_filename: Optional[str] = Form(None),
):
    raw = await file.read()
    try:
        res = compress_pdf(
            file.filename or "doc.pdf",
            raw,
            level=level,  # type: ignore[arg-type]
            target_kb=target_kb,
            password=password,
            desired_filename=desired_filename,
        )
    except Exception as exc:
        _handle_error(exc)

    return _file_response(
        res.data,
        res.filename,
        "application/pdf",
        {
            "output_filename": res.filename,
            "original_size_bytes": res.original_size_bytes,
            "final_size_bytes": res.final_size_bytes,
            "page_count": res.page_count,
            "meets_size_requirement": res.meets_size_requirement,
            "warnings": res.warnings,
        },
    )


@app.post("/api/v1/ocr/extract")
async def api_ocr_extract(
    file: UploadFile = File(...),
    output_format: str = Form("txt"),
    lang: Optional[str] = Form(None),
    password: Optional[str] = Form(None),
    desired_filename: Optional[str] = Form(None),
):
    raw = await file.read()
    try:
        res = run_ocr(
            file.filename or "scan.png",
            raw,
            output_format=output_format,  # type: ignore[arg-type]
            lang=lang,
            password=password,
            desired_filename=desired_filename,
        )
    except Exception as exc:
        _handle_error(exc)

    mime_map = {
        "TXT": "text/plain; charset=utf-8",
        "DOCX": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "PDF": "application/pdf",
    }
    return _file_response(
        res.data,
        res.filename,
        mime_map.get(res.output_format, "application/octet-stream"),
        {
            "output_filename": res.filename,
            "output_format": res.output_format,
            "average_confidence": res.average_confidence,
            "page_count": res.page_count,
            "extracted_preview": res.extracted_text[:1000],
            "original_size_bytes": res.original_size_bytes,
            "final_size_bytes": res.final_size_bytes,
            "warnings": res.warnings,
        },
    )
