"""
File validation, filename sanitization, SVG sanitization, archive-bomb protection,
and in-memory sliding-window rate limiting.
"""

from __future__ import annotations

import io
import re
import time
import zipfile
from collections import defaultdict, deque
from pathlib import Path
from typing import Iterable
from xml.etree import ElementTree as ET

import defusedxml.ElementTree as SafeET

from app.config import settings

# Magic-byte signatures for strict file-type verification
MAGIC_SIGNATURES: dict[str, tuple[bytes, ...]] = {
    "jpg": (b"\xff\xd8\xff",),
    "jpeg": (b"\xff\xd8\xff",),
    "png": (b"\x89PNG\r\n\x1a\n",),
    "webp": (b"RIFF",),
    "pdf": (b"%PDF-",),
    "docx": (b"PK\x03\x04", b"PK\x05\x06"),
    "xlsx": (b"PK\x03\x04", b"PK\x05\x06"),
    "pptx": (b"PK\x03\x04", b"PK\x05\x06"),
    "doc": (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",),
    "xls": (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",),
    "ppt": (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",),
}

HEIF_BRANDS = (b"ftypheic", b"ftypheix", b"ftyphevc", b"ftypmif1", b"ftypmsf1", b"ftypheif")

ALLOWED_SVG_TAGS = {
    "svg", "g", "path", "circle", "ellipse", "rect", "line", "polyline", "polygon",
    "defs", "lineargradient", "radialgradient", "stop", "clippath", "mask", "title", "desc",
    "text", "tspan", "use", "symbol",
}

DANGEROUS_SVG_TAGS = {"script", "foreignobject", "iframe", "object", "embed", "applet", "meta", "link"}

SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._ -]+")


class ValidationError(ValueError):
    """Raised when an uploaded file fails security or format validation."""


def sanitize_filename(
    desired_name: str | None,
    fallback_stem: str,
    target_extension: str,
    existing_names: set[str] | None = None,
) -> str:
    """
    Sanitize an output filename, enforce the exact target extension,
    prevent duplicated extensions (e.g. Passport_Photo.jpg.jpg),
    prevent path traversal, and safely deduplicate within a batch.
    """
    ext = target_extension.lower().lstrip(".")
    raw = (desired_name or "").strip()
    if raw:
        # Strip any directory traversal components
        raw = Path(raw).name
        raw = SAFE_FILENAME_RE.sub("_", raw).strip(" ._")
    if not raw:
        raw = SAFE_FILENAME_RE.sub("_", fallback_stem).strip(" ._") or "FileCraft_File"

    # Strip repeated trailing extensions matching target_extension or common image/doc extensions
    known_exts = {
        ext, "jpg", "jpeg", "png", "webp", "heic", "heif", "raw", "dng", "cr2", "nef", "arw", "svg",
        "pdf", "docx", "doc", "txt", "xlsx", "xls", "csv", "pptx", "ppt", "zip",
    }
    stem = raw
    while "." in stem:
        base, suffix = stem.rsplit(".", 1)
        if suffix.lower() in known_exts and base.strip(" ._"):
            stem = base.strip(" ._")
        else:
            break

    stem = stem[:120] or "FileCraft_File"
    candidate = f"{stem}.{ext}"

    if existing_names is not None:
        counter = 1
        while candidate.lower() in existing_names:
            candidate = f"{stem}_{counter}.{ext}"
            counter += 1
        existing_names.add(candidate.lower())

    return candidate


def validate_file_size(data: bytes, max_bytes: int | None = None) -> None:
    limit = max_bytes if max_bytes is not None else settings.limits.max_upload_bytes
    if not data:
        raise ValidationError("The uploaded file is empty.")
    if len(data) > limit:
        raise ValidationError(
            f"File exceeds the maximum allowed size of {limit // (1024 * 1024)} MB."
        )


def detect_extension(filename: str) -> str:
    ext = Path(filename or "").suffix.lower().lstrip(".")
    if not ext:
        raise ValidationError("File must have a valid extension.")
    return ext


def validate_magic_bytes(data: bytes, ext: str) -> None:
    ext = ext.lower().lstrip(".")
    if ext in ("raw", "dng", "cr2", "nef", "arw"):
        # TIFF-based camera RAW (II*00 or MM00*) or generic camera RAW container
        if len(data) < 64:
            raise ValidationError("RAW file is too small or corrupted.")
        return

    if ext in ("heic", "heif"):
        header = data[:32]
        if not any(brand in header for brand in HEIF_BRANDS):
            raise ValidationError("File does not have a valid HEIC/HEIF signature.")
        return

    if ext == "webp":
        if not (data[:4] == b"RIFF" and data[8:12] == b"WEBP"):
            raise ValidationError("File does not have a valid WEBP signature.")
        return

    if ext == "svg":
        head = data[:2048].decode("utf-8", errors="ignore").lower()
        if "<svg" not in head:
            raise ValidationError("File does not appear to be a valid SVG document.")
        return

    if ext in ("txt", "csv"):
        # Reject binary executables or null-byte payloads masquerading as text/CSV
        if b"\x00" in data[:4096]:
            raise ValidationError(f"File contains binary data and is not a valid {ext.upper()} file.")
        return

    sigs = MAGIC_SIGNATURES.get(ext)
    if sigs:
        if not any(data.startswith(sig) for sig in sigs):
            raise ValidationError(
                f"File contents do not match the declared .{ext} format. "
                "Please upload a genuine file rather than renaming an extension."
            )

    # Guard OOXML zip archives against zip bombs
    if ext in ("docx", "xlsx", "pptx"):
        check_zip_bomb(data)


def check_zip_bomb(data: bytes, max_uncompressed_bytes: int = 200 * 1024 * 1024, max_ratio: int = 100) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            total_uncompressed = 0
            for info in zf.infolist():
                if info.file_size > max_uncompressed_bytes:
                    raise ValidationError("Archive rejected: uncompressed entry exceeds safety limit.")
                total_uncompressed += info.file_size
                if info.compress_size > 0 and (info.file_size / info.compress_size) > max_ratio:
                    if info.file_size > 5 * 1024 * 1024:
                        raise ValidationError("Archive rejected: suspicious compression ratio detected.")
            if total_uncompressed > max_uncompressed_bytes:
                raise ValidationError("Archive rejected: total uncompressed size exceeds safety limit.")
    except zipfile.BadZipFile as exc:
        raise ValidationError("Uploaded Office file is corrupted or not a valid archive.") from exc


def sanitize_svg(svg_bytes: bytes) -> bytes:
    """
    Parse SVG using defusedxml (blocks XXE/billion-laughs) and strip scripts,
    event handlers (onload, onclick, etc.), javascript: URLs, and unsafe elements.
    """
    try:
        root = SafeET.fromstring(svg_bytes)
    except Exception as exc:
        raise ValidationError("SVG file is malformed or contains unsafe XML constructs.") from exc

    def _local_name(tag: str) -> str:
        return tag.split("}", 1)[-1].lower()

    if _local_name(root.tag) != "svg":
        raise ValidationError("Root element is not <svg>.")

    def _clean(elem: ET.Element) -> None:
        # Remove unsafe child elements
        for child in list(elem):
            lname = _local_name(child.tag)
            if lname in DANGEROUS_SVG_TAGS or lname not in ALLOWED_SVG_TAGS:
                elem.remove(child)
            else:
                _clean(child)

        # Strip event handlers and javascript:/data:script URIs
        for attr in list(elem.attrib.keys()):
            attr_lower = attr.split("}", 1)[-1].lower()
            val = elem.attrib.get(attr, "").strip().lower()
            if attr_lower.startswith("on"):
                del elem.attrib[attr]
            elif attr_lower in {"href", "xlink:href", "src"} and (
                val.startswith("javascript:") or val.startswith("data:text/html")
            ):
                del elem.attrib[attr]
            elif "javascript:" in val or "expression(" in val:
                del elem.attrib[attr]

    _clean(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def validate_upload(filename: str, data: bytes, allowed_extensions: Iterable[str]) -> str:
    validate_file_size(data)
    ext = detect_extension(filename)
    allowed = {e.lower().lstrip(".") for e in allowed_extensions}
    if ext not in allowed:
        raise ValidationError(
            f"Unsupported file format '.{ext}'. Supported formats: {', '.join(sorted(allowed)).upper()}."
        )
    validate_magic_bytes(data, ext)
    return ext


class RateLimiter:
    """Simple per-client sliding-window rate limiter."""

    def __init__(self, max_requests: int, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, client_key: str) -> bool:
        now = time.monotonic()
        bucket = self._hits[client_key]
        cutoff = now - self.window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            return False
        bucket.append(now)
        return True
