"""
FileCraft OCR Service.
Extracts text from scanned PDFs and document images (JPG, JPEG, PNG, WEBP, HEIC)
using Tesseract OCR, exports TXT, DOCX, or Searchable PDF, computes honest
word-level confidence scores, and warns when recognition quality is low.
Architecture supports adding additional Tesseract language packs via config.
"""

from __future__ import annotations

import io
import os
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import pytesseract
from docx import Document
from PIL import Image, ImageOps
from pypdf import PdfReader, PdfWriter

from app.config import settings
from app.security.validator import ValidationError, sanitize_filename, validate_upload
from app.services.pdf_service import _open_pdf
from app.utils.storage import temporary_job_dir

SUPPORTED_OCR_INPUTS = ("pdf", "jpg", "jpeg", "png", "webp", "heic", "heif")


@dataclass
class OcrResult:
    data: bytes
    filename: str
    output_format: str
    extracted_text: str
    average_confidence: float
    page_count: int
    original_size_bytes: int
    final_size_bytes: int
    warnings: list[str] = field(default_factory=list)


def _preprocess_for_ocr(img: Image.Image) -> Image.Image:
    img = ImageOps.exif_transpose(img)
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    return img


def _ocr_single_image(img: Image.Image, lang: str) -> tuple[str, float, bytes]:
    prepped = _preprocess_for_ocr(img)
    tsv_data = pytesseract.image_to_data(prepped, lang=lang, output_type=pytesseract.Output.DICT)
    confs = [float(c) for c in tsv_data.get("conf", []) if str(c).lstrip("-").isdigit() and float(c) >= 0]
    avg_conf = sum(confs) / len(confs) if confs else 0.0
    text = pytesseract.image_to_string(prepped, lang=lang)
    searchable_pdf_bytes = pytesseract.image_to_pdf_or_hocr(prepped, lang=lang, extension="pdf")
    return text, avg_conf, searchable_pdf_bytes


def run_ocr(
    filename: str,
    raw_bytes: bytes,
    output_format: Literal["txt", "docx", "searchable_pdf"] = "txt",
    lang: str | None = None,
    password: str | None = None,
    desired_filename: str | None = None,
) -> OcrResult:
    ext = validate_upload(filename, raw_bytes, SUPPORTED_OCR_INPUTS)
    ocr_lang = (lang or settings.ocr_default_lang).strip()
    if ocr_lang not in settings.ocr_supported_langs:
        raise ValidationError(
            f"OCR language '{ocr_lang}' is not enabled. Available: {', '.join(settings.ocr_supported_langs)}."
        )

    images: list[Image.Image] = []
    if ext == "pdf":
        reader = _open_pdf(raw_bytes, password)
        with temporary_job_dir("ocr_pdf_") as job_dir:
            in_pdf = job_dir / "input.pdf"
            if reader.is_encrypted:
                w = PdfWriter()
                for p in reader.pages:
                    w.add_page(p)
                with open(in_pdf, "wb") as f:
                    w.write(f)
            else:
                in_pdf.write_bytes(raw_bytes)

            prefix = job_dir / "page"
            res = subprocess.run(
                ["pdftoppm", "-png", "-r", "200", str(in_pdf), str(prefix)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=settings.limits.max_processing_seconds,
                env={**os.environ, "HOME": "/tmp", "TMPDIR": "/tmp"},
            )
            if res.returncode != 0:
                raise ValidationError("Failed to rasterize PDF pages for OCR.")
            page_pngs = sorted(job_dir.glob("page-*.png"))
            if not page_pngs:
                raise ValidationError("No pages could be rendered from the PDF.")
            for png in page_pngs:
                with Image.open(png) as im:
                    images.append(im.copy())
    else:
        try:
            with Image.open(io.BytesIO(raw_bytes)) as im:
                images.append(im.copy())
        except Exception as exc:
            raise ValidationError(f"Unable to open image for OCR: {exc}") from exc

    page_texts: list[str] = []
    page_confs: list[float] = []
    searchable_pdfs: list[bytes] = []

    for im in images:
        text, conf, pdf_bytes = _ocr_single_image(im, ocr_lang)
        page_texts.append(text.strip())
        page_confs.append(conf)
        searchable_pdfs.append(pdf_bytes)

    combined_text = "\n\n".join(page_texts).strip()
    avg_conf = round(sum(page_confs) / len(page_confs), 1) if page_confs else 0.0
    warnings: list[str] = []

    if not combined_text:
        warnings.append(
            "No readable text was detected. Ensure the scan is upright, well-lit, and at least 200 DPI."
        )
    elif avg_conf < 65.0:
        warnings.append(
            f"OCR confidence is low ({avg_conf}%). Blurry scans, handwriting, or skewed pages may "
            "contain recognition errors — please review the extracted text carefully."
        )

    stem = Path(filename).stem
    if output_format == "txt":
        out_bytes = combined_text.encode("utf-8")
        out_name = sanitize_filename(desired_filename, f"{stem}_ocr", "txt")
        fmt_label = "TXT"
    elif output_format == "docx":
        doc = Document()
        for idx, ptxt in enumerate(page_texts):
            if idx > 0:
                doc.add_page_break()
            for line in ptxt.splitlines():
                if line.strip():
                    doc.add_paragraph(line)
        buf = io.BytesIO()
        doc.save(buf)
        out_bytes = buf.getvalue()
        out_name = sanitize_filename(desired_filename, f"{stem}_ocr", "docx")
        fmt_label = "DOCX"
    elif output_format == "searchable_pdf":
        writer = PdfWriter()
        for pdf_b in searchable_pdfs:
            r = PdfReader(io.BytesIO(pdf_b))
            for p in r.pages:
                writer.add_page(p)
        buf = io.BytesIO()
        writer.write(buf)
        out_bytes = buf.getvalue()
        out_name = sanitize_filename(desired_filename, f"{stem}_searchable", "pdf")
        fmt_label = "PDF"
    else:
        raise ValidationError(f"Unsupported OCR output format: {output_format}")

    return OcrResult(
        data=out_bytes,
        filename=out_name,
        output_format=fmt_label,
        extracted_text=combined_text,
        average_confidence=avg_conf,
        page_count=len(images),
        original_size_bytes=len(raw_bytes),
        final_size_bytes=len(out_bytes),
        warnings=warnings,
    )
