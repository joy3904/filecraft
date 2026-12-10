"""
FileCraft PDF Processing Service.
Handles PDF merging, splitting (individual, ranges, equal groups, extraction),
page rotation/reordering/deletion, Ghostscript-based compression with honest
target-size reporting, and password-protected PDF detection without bypassing restrictions.
"""

from __future__ import annotations

import io
import os
import subprocess
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from pypdf import PdfReader, PdfWriter

from app.config import settings
from app.security.validator import ValidationError, sanitize_filename, validate_upload
from app.utils.storage import temporary_job_dir


class PasswordRequiredError(ValidationError):
    """Raised when a PDF is encrypted and requires a user-supplied password."""


@dataclass
class PdfOperationResult:
    data: bytes
    filename: str
    original_size_bytes: int
    final_size_bytes: int
    page_count: int
    is_zip: bool = False
    meets_size_requirement: bool = True
    warnings: list[str] = field(default_factory=list)


def _open_pdf(raw_bytes: bytes, password: str | None = None) -> PdfReader:
    try:
        reader = PdfReader(io.BytesIO(raw_bytes))
    except Exception as exc:
        raise ValidationError(f"Could not read PDF file: {exc}") from exc

    if reader.is_encrypted:
        if not password:
            raise PasswordRequiredError(
                "This PDF is password-protected. Please enter the document password to continue."
            )
        try:
            res = reader.decrypt(password)
        except Exception as exc:
            raise PasswordRequiredError("Failed to decrypt PDF with the provided password.") from exc
        if res == 0:
            raise PasswordRequiredError(
                "The password entered is incorrect. FileCraft does not bypass password protection."
            )

    if len(reader.pages) > settings.limits.max_pdf_pages:
        raise ValidationError(
            f"PDF has {len(reader.pages)} pages, exceeding the configured limit of "
            f"{settings.limits.max_pdf_pages} pages."
        )
    return reader


def inspect_pdf(filename: str, raw_bytes: bytes, password: str | None = None) -> dict:
    validate_upload(filename, raw_bytes, ("pdf",))
    reader = PdfReader(io.BytesIO(raw_bytes))
    encrypted = reader.is_encrypted
    if encrypted:
        if not password:
            return {
                "filename": filename,
                "size_bytes": len(raw_bytes),
                "is_encrypted": True,
                "requires_password": True,
                "page_count": None,
            }
        if reader.decrypt(password) == 0:
            raise PasswordRequiredError("Incorrect password for protected PDF.")
    return {
        "filename": filename,
        "size_bytes": len(raw_bytes),
        "is_encrypted": encrypted,
        "requires_password": False,
        "page_count": len(reader.pages),
    }


def merge_pdfs(
    files: list[tuple[str, bytes, str | None]],
    page_plan: list[dict] | None = None,
    desired_filename: str | None = None,
) -> PdfOperationResult:
    """
    Merge multiple PDFs.
    If page_plan is provided, each entry specifies:
      {"file_index": int, "page_index": int, "rotation": int}
    allowing drag-and-drop page reordering, per-page rotation, and deletion.
    """
    if len(files) < 1:
        raise ValidationError("Upload at least one PDF file to merge.")
    if len(files) > settings.limits.max_batch_files:
        raise ValidationError(f"Maximum {settings.limits.max_batch_files} PDF files per merge.")

    readers: list[PdfReader] = []
    total_orig_size = 0
    for fname, raw_bytes, pwd in files:
        validate_upload(fname, raw_bytes, ("pdf",))
        total_orig_size += len(raw_bytes)
        readers.append(_open_pdf(raw_bytes, pwd))

    writer = PdfWriter()
    if page_plan:
        for item in page_plan:
            f_idx = int(item["file_index"])
            p_idx = int(item["page_index"])
            rot = int(item.get("rotation", 0)) % 360
            if f_idx < 0 or f_idx >= len(readers):
                raise ValidationError(f"Invalid file_index {f_idx} in page plan.")
            reader = readers[f_idx]
            if p_idx < 0 or p_idx >= len(reader.pages):
                raise ValidationError(f"Invalid page_index {p_idx} for file {f_idx}.")
            page = reader.pages[p_idx]
            if rot:
                page.rotate(rot)
            writer.add_page(page)
    else:
        for reader in readers:
            for page in reader.pages:
                writer.add_page(page)

    if len(writer.pages) == 0:
        raise ValidationError("Resulting merged PDF has no pages.")
    if len(writer.pages) > settings.limits.max_pdf_pages:
        raise ValidationError(f"Merged PDF exceeds the {settings.limits.max_pdf_pages}-page limit.")

    buf = io.BytesIO()
    writer.write(buf)
    out_bytes = buf.getvalue()
    out_name = sanitize_filename(desired_filename, "Merged_Document", "pdf")
    return PdfOperationResult(
        data=out_bytes,
        filename=out_name,
        original_size_bytes=total_orig_size,
        final_size_bytes=len(out_bytes),
        page_count=len(writer.pages),
    )


def parse_page_ranges(ranges_expr: str, total_pages: int) -> list[list[int]]:
    """
    Parse expressions like "1-5, 12-15, 30-35" into lists of 0-based page indices.
    """
    groups: list[list[int]] = []
    for part in ranges_expr.split(","):
        token = part.strip()
        if not token:
            continue
        if "-" in token:
            pieces = token.split("-", 1)
            try:
                start = int(pieces[0].strip())
                end = int(pieces[1].strip())
            except ValueError as exc:
                raise ValidationError(f"Invalid page range '{token}'.") from exc
            if start < 1 or end < start or end > total_pages:
                raise ValidationError(
                    f"Page range '{token}' is out of bounds (document has {total_pages} pages)."
                )
            groups.append(list(range(start - 1, end)))
        else:
            try:
                p = int(token)
            except ValueError as exc:
                raise ValidationError(f"Invalid page number '{token}'.") from exc
            if p < 1 or p > total_pages:
                raise ValidationError(
                    f"Page {p} is out of bounds (document has {total_pages} pages)."
                )
            groups.append([p - 1])
    if not groups:
        raise ValidationError("Please specify at least one valid page or page range (e.g. 1-5, 12-15).")
    return groups


def split_pdf(
    filename: str,
    raw_bytes: bytes,
    mode: Literal["individual", "ranges", "equal_groups", "extract_single"],
    ranges_expr: str | None = None,
    group_size: int | None = None,
    password: str | None = None,
    desired_filename: str | None = None,
) -> PdfOperationResult:
    validate_upload(filename, raw_bytes, ("pdf",))
    reader = _open_pdf(raw_bytes, password)
    total = len(reader.pages)
    stem = Path(desired_filename or filename).stem

    if mode == "individual":
        groups = [[i] for i in range(total)]
    elif mode == "equal_groups":
        if not group_size or group_size < 1:
            raise ValidationError("Group size must be at least 1 page.")
        groups = [list(range(i, min(i + group_size, total))) for i in range(0, total, group_size)]
    elif mode in ("ranges", "extract_single"):
        if not ranges_expr:
            raise ValidationError("Please enter page ranges (e.g. 1-5, 12-15).")
        groups = parse_page_ranges(ranges_expr, total)
    else:
        raise ValidationError(f"Unsupported split mode: {mode}")

    if mode == "extract_single":
        writer = PdfWriter()
        flat_pages = [p for grp in groups for p in grp]
        for idx in flat_pages:
            writer.add_page(reader.pages[idx])
        buf = io.BytesIO()
        writer.write(buf)
        out_bytes = buf.getvalue()
        out_name = sanitize_filename(desired_filename, f"{stem}_extracted", "pdf")
        return PdfOperationResult(
            data=out_bytes,
            filename=out_name,
            original_size_bytes=len(raw_bytes),
            final_size_bytes=len(out_bytes),
            page_count=len(flat_pages),
            is_zip=False,
        )

    # Otherwise produce a ZIP of split PDFs
    zip_buf = io.BytesIO()
    used_names: set[str] = set()
    with zipfile.ZipFile(zip_buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for idx, grp in enumerate(groups, start=1):
            writer = PdfWriter()
            for p_idx in grp:
                writer.add_page(reader.pages[p_idx])
            part_buf = io.BytesIO()
            writer.write(part_buf)
            label = f"p{grp[0]+1}" if len(grp) == 1 else f"p{grp[0]+1}-{grp[-1]+1}"
            part_name = sanitize_filename(f"{stem}_{label}", f"part_{idx}", "pdf", used_names)
            zf.writestr(part_name, part_buf.getvalue())

    out_bytes = zip_buf.getvalue()
    zip_name = sanitize_filename(desired_filename, f"{stem}_split", "zip")
    return PdfOperationResult(
        data=out_bytes,
        filename=zip_name,
        original_size_bytes=len(raw_bytes),
        final_size_bytes=len(out_bytes),
        page_count=total,
        is_zip=True,
    )


def organize_pdf_pages(
    filename: str,
    raw_bytes: bytes,
    page_actions: list[dict],
    password: str | None = None,
    desired_filename: str | None = None,
) -> PdfOperationResult:
    """
    Reorder, rotate, and delete pages in a single PDF.
    page_actions: [{"page_index": 0, "rotation": 90}, ...]
    Pages omitted from page_actions are deleted.
    """
    validate_upload(filename, raw_bytes, ("pdf",))
    reader = _open_pdf(raw_bytes, password)
    total = len(reader.pages)
    if not page_actions:
        raise ValidationError("At least one page must remain in the document.")

    writer = PdfWriter()
    for action in page_actions:
        p_idx = int(action["page_index"])
        rot = int(action.get("rotation", 0)) % 360
        if p_idx < 0 or p_idx >= total:
            raise ValidationError(f"Page index {p_idx} is out of bounds.")
        page = reader.pages[p_idx]
        if rot:
            page.rotate(rot)
        writer.add_page(page)

    buf = io.BytesIO()
    writer.write(buf)
    out_bytes = buf.getvalue()
    out_name = sanitize_filename(desired_filename, f"{Path(filename).stem}_organized", "pdf")
    return PdfOperationResult(
        data=out_bytes,
        filename=out_name,
        original_size_bytes=len(raw_bytes),
        final_size_bytes=len(out_bytes),
        page_count=len(writer.pages),
    )


def _run_ghostscript_compress(input_pdf: Path, output_pdf: Path, pdf_settings: str, dpi: int) -> bool:
    cmd = [
        "gs",
        "-sDEVICE=pdfwrite",
        "-dCompatibilityLevel=1.4",
        f"-dPDFSETTINGS={pdf_settings}",
        "-dDownsampleColorImages=true",
        f"-dColorImageResolution={dpi}",
        "-dDownsampleGrayImages=true",
        f"-dGrayImageResolution={dpi}",
        "-dDownsampleMonoImages=true",
        f"-dMonoImageResolution={max(150, dpi)}",
        "-dNOPAUSE",
        "-dQUIET",
        "-dBATCH",
        f"-sOutputFile={output_pdf}",
        str(input_pdf),
    ]
    res = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=settings.limits.max_processing_seconds,
        env={**os.environ, "HOME": "/tmp", "TMPDIR": "/tmp"},
    )
    return res.returncode == 0 and output_pdf.exists() and output_pdf.stat().st_size > 0


def compress_pdf(
    filename: str,
    raw_bytes: bytes,
    level: Literal["low", "medium", "high"] = "medium",
    target_kb: float | None = None,
    password: str | None = None,
    desired_filename: str | None = None,
) -> PdfOperationResult:
    """
    Compress a PDF using Ghostscript presets + optional target KB matching.
    Never falsely claims a target size was met if the resulting PDF is larger.
    """
    validate_upload(filename, raw_bytes, ("pdf",))
    reader = _open_pdf(raw_bytes, password)
    page_count = len(reader.pages)
    warnings: list[str] = []

    presets = {
        "low": ("/printer", 200),
        "medium": ("/ebook", 130),
        "high": ("/screen", 85),
    }

    with temporary_job_dir("pdf_comp_") as job_dir:
        in_path = job_dir / "input.pdf"
        # If password-protected, write decrypted copy to isolated temp dir for gs
        if reader.is_encrypted:
            w = PdfWriter()
            for p in reader.pages:
                w.add_page(p)
            with open(in_path, "wb") as f:
                w.write(f)
        else:
            in_path.write_bytes(raw_bytes)

        best_bytes = raw_bytes
        target_bytes = int(target_kb * 1024) if target_kb else None

        if target_bytes:
            # Try progressively stronger compression until target is met
            attempts = [
                ("/printer", 200),
                ("/ebook", 140),
                ("/ebook", 100),
                ("/screen", 75),
                ("/screen", 55),
            ]
            for idx, (gs_preset, dpi) in enumerate(attempts):
                out_path = job_dir / f"out_{idx}.pdf"
                if _run_ghostscript_compress(in_path, out_path, gs_preset, dpi):
                    cand = out_path.read_bytes()
                    if len(cand) < len(best_bytes):
                        best_bytes = cand
                    if len(best_bytes) <= target_bytes:
                        if dpi <= 75:
                            warnings.append(
                                f"Reached target size using strong image downsampling ({dpi} DPI). "
                                "Please preview the PDF to confirm small text remains legible."
                            )
                        break
        else:
            gs_preset, dpi = presets.get(level, ("/ebook", 130))
            out_path = job_dir / "out.pdf"
            if _run_ghostscript_compress(in_path, out_path, gs_preset, dpi):
                cand = out_path.read_bytes()
                if len(cand) < len(best_bytes):
                    best_bytes = cand
                else:
                    warnings.append(
                        "This PDF is already tightly compressed; further reduction was not possible without quality loss."
                    )

    meets_req = True
    if target_bytes and len(best_bytes) > target_bytes:
        meets_req = False
        warnings.append(
            f"Smallest readable PDF achieved is {len(best_bytes) / 1024:.1f} KB, which exceeds your "
            f"{target_kb:.1f} KB target. Try splitting pages or reducing scan resolution before upload."
        )

    out_name = sanitize_filename(desired_filename, f"{Path(filename).stem}_compressed", "pdf")
    return PdfOperationResult(
        data=best_bytes,
        filename=out_name,
        original_size_bytes=len(raw_bytes),
        final_size_bytes=len(best_bytes),
        page_count=page_count,
        meets_size_requirement=meets_req,
        warnings=warnings,
    )
