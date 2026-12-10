"""
FileCraft Document Format Conversion Service.
Exposes ONLY verified, supported conversion paths.
Uses LibreOffice headless (with isolated temporary profile) for Office -> PDF/DOCX/DOC/TXT
and pypdf + python-docx for PDF -> DOCX/TXT with honest formatting notices.
"""

from __future__ import annotations

import io
import os
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from docx import Document
from pypdf import PdfReader

from app.config import settings
from app.security.validator import ValidationError, sanitize_filename, validate_upload
from app.services.pdf_service import _open_pdf
from app.services.spreadsheet_service import csv_to_xlsx, xlsx_to_csv
from app.utils.storage import temporary_job_dir

# Strictly verified conversion matrix — UI displays only these valid targets
VALID_CONVERSIONS: dict[str, list[str]] = {
    "docx": ["pdf", "doc", "txt"],
    "doc": ["pdf", "docx", "txt"],
    "txt": ["pdf", "docx"],
    "xlsx": ["pdf", "csv"],
    "xls": ["pdf", "xlsx", "csv"],
    "csv": ["xlsx", "pdf"],
    "pptx": ["pdf"],
    "ppt": ["pdf"],
    "pdf": ["docx", "txt"],
}


@dataclass
class DocumentConversionResult:
    data: bytes
    filename: str
    source_format: str
    target_format: str
    original_filename: str
    original_size_bytes: int
    final_size_bytes: int
    warnings: list[str] = field(default_factory=list)


def _run_libreoffice_convert(input_path: Path, output_dir: Path, target_ext: str) -> Path:
    with tempfile.TemporaryDirectory(prefix="lo_profile_") as lo_profile:
        cmd = [
            "libreoffice",
            "--headless",
            "--nologo",
            "--nofirststartwizard",
            f"-env:UserInstallation=file://{lo_profile}",
            "--convert-to",
            target_ext,
            "--outdir",
            str(output_dir),
            str(input_path),
        ]
        res = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=settings.limits.max_processing_seconds,
            env={**os.environ, "HOME": "/tmp", "TMPDIR": "/tmp"},
        )
        if res.returncode != 0:
            raise ValidationError(
                f"Document conversion failed (converter exit code {res.returncode}). "
                "Please ensure the file is not corrupted or password-locked."
            )
        expected = output_dir / f"{input_path.stem}.{target_ext}"
        if not expected.exists() or expected.stat().st_size == 0:
            raise ValidationError("Converter produced an empty output file.")
        return expected


def convert_document(
    filename: str,
    raw_bytes: bytes,
    target_format: str,
    password: str | None = None,
    desired_filename: str | None = None,
) -> DocumentConversionResult:
    source_ext = validate_upload(filename, raw_bytes, VALID_CONVERSIONS.keys())
    target_ext = target_format.lower().lstrip(".")

    allowed_targets = VALID_CONVERSIONS.get(source_ext, [])
    if target_ext not in allowed_targets:
        raise ValidationError(
            f"Conversion from .{source_ext.upper()} to .{target_ext.upper()} is not supported. "
            f"Supported outputs for .{source_ext.upper()}: {', '.join(t.upper() for t in allowed_targets)}."
        )

    warnings: list[str] = []

    # Delegate XLSX <-> CSV to data-preserving spreadsheet service
    if source_ext == "xlsx" and target_ext == "csv":
        res = xlsx_to_csv(filename, raw_bytes, desired_filename=desired_filename)
        return DocumentConversionResult(
            data=res.data,
            filename=res.filename,
            source_format="XLSX",
            target_format="CSV",
            original_filename=filename,
            original_size_bytes=len(raw_bytes),
            final_size_bytes=res.final_size_bytes,
            warnings=res.warnings,
        )
    if source_ext == "csv" and target_ext == "xlsx":
        res = csv_to_xlsx(filename, raw_bytes, desired_filename=desired_filename)
        return DocumentConversionResult(
            data=res.data,
            filename=res.filename,
            source_format="CSV",
            target_format="XLSX",
            original_filename=filename,
            original_size_bytes=len(raw_bytes),
            final_size_bytes=res.final_size_bytes,
            warnings=res.warnings,
        )

    # PDF -> TXT or PDF -> DOCX
    if source_ext == "pdf":
        reader = _open_pdf(raw_bytes, password)
        extracted_pages = [page.extract_text() or "" for page in reader.pages]
        total_chars = sum(len(t.strip()) for t in extracted_pages)

        if total_chars == 0:
            warnings.append(
                "No selectable text was found in this PDF. It appears to be a scanned document — "
                "use FileCraft's OCR tool to extract text from scanned PDFs."
            )

        if target_ext == "txt":
            out_bytes = "\n\n--- Page Break ---\n\n".join(extracted_pages).encode("utf-8")
            out_name = sanitize_filename(desired_filename, Path(filename).stem, "txt")
            return DocumentConversionResult(
                data=out_bytes,
                filename=out_name,
                source_format="PDF",
                target_format="TXT",
                original_filename=filename,
                original_size_bytes=len(raw_bytes),
                final_size_bytes=len(out_bytes),
                warnings=warnings,
            )

        if target_ext == "docx":
            doc = Document()
            for idx, page_text in enumerate(extracted_pages):
                if idx > 0:
                    doc.add_page_break()
                for line in page_text.splitlines():
                    if line.strip():
                        doc.add_paragraph(line)
            buf = io.BytesIO()
            doc.save(buf)
            out_bytes = buf.getvalue()
            warnings.append(
                "Complex multi-column PDFs, embedded tables, scanned pages, or unusual fonts may "
                "require manual formatting adjustments after conversion to DOCX."
            )
            out_name = sanitize_filename(desired_filename, Path(filename).stem, "docx")
            return DocumentConversionResult(
                data=out_bytes,
                filename=out_name,
                source_format="PDF",
                target_format="DOCX",
                original_filename=filename,
                original_size_bytes=len(raw_bytes),
                final_size_bytes=len(out_bytes),
                warnings=warnings,
            )

    # LibreOffice headless conversion for Office/TXT -> PDF/DOCX/DOC/TXT/XLSX
    with temporary_job_dir("doc_conv_") as job_dir:
        in_path = job_dir / f"source.{source_ext}"
        in_path.write_bytes(raw_bytes)
        out_path = _run_libreoffice_convert(in_path, job_dir, target_ext)
        out_bytes = out_path.read_bytes()

    if source_ext in ("docx", "doc", "pptx", "ppt") and target_ext == "pdf":
        warnings.append(
            "Converted using LibreOffice layout engine. Custom proprietary fonts not installed on "
            "the server may fall back to metric-compatible system fonts."
        )

    out_name = sanitize_filename(desired_filename, Path(filename).stem, target_ext)
    return DocumentConversionResult(
        data=out_bytes,
        filename=out_name,
        source_format=source_ext.upper(),
        target_format=target_ext.upper(),
        original_filename=filename,
        original_size_bytes=len(raw_bytes),
        final_size_bytes=len(out_bytes),
        warnings=warnings,
    )
