"""
FileCraft Configuration Module.
All free-usage limits, security thresholds, and advertisement settings are
configurable via environment variables rather than hardcoded.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _env_int(key: str, default: int) -> int:
    try:
        return int(os.getenv(key, str(default)))
    except ValueError:
        return default


def _env_bool(key: str, default: bool) -> bool:
    val = os.getenv(key)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class UsageLimits:
    max_upload_size_mb: int = field(default_factory=lambda: _env_int("FILECRAFT_MAX_UPLOAD_MB", 25))
    max_batch_files: int = field(default_factory=lambda: _env_int("FILECRAFT_MAX_BATCH_FILES", 15))
    max_pdf_pages: int = field(default_factory=lambda: _env_int("FILECRAFT_MAX_PDF_PAGES", 150))
    max_processing_seconds: int = field(default_factory=lambda: _env_int("FILECRAFT_MAX_PROCESSING_SEC", 45))
    max_concurrent_tasks: int = field(default_factory=lambda: _env_int("FILECRAFT_MAX_CONCURRENT_TASKS", 8))
    max_image_pixels: int = field(default_factory=lambda: _env_int("FILECRAFT_MAX_IMAGE_PIXELS", 40_000_000))
    rate_limit_per_minute: int = field(default_factory=lambda: _env_int("FILECRAFT_RATE_LIMIT_PER_MIN", 60))

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024


@dataclass(frozen=True)
class AdConfig:
    enabled: bool = field(default_factory=lambda: _env_bool("FILECRAFT_ADS_ENABLED", True))
    provider: str = field(default_factory=lambda: os.getenv("FILECRAFT_AD_PROVIDER", "placeholder"))
    client_id: str = field(default_factory=lambda: os.getenv("FILECRAFT_AD_CLIENT_ID", ""))


@dataclass(frozen=True)
class Settings:
    app_name: str = "FileCraft"
    environment: str = field(default_factory=lambda: os.getenv("FILECRAFT_ENV", "development"))
    temp_root: Path = field(
        default_factory=lambda: Path(os.getenv("FILECRAFT_TEMP_DIR", "/tmp/filecraft_jobs"))
    )
    temp_file_ttl_seconds: int = field(default_factory=lambda: _env_int("FILECRAFT_TEMP_TTL_SEC", 900))
    allowed_origins: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            o.strip()
            for o in os.getenv("FILECRAFT_CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
            if o.strip()
        )
    )
    ocr_default_lang: str = field(default_factory=lambda: os.getenv("FILECRAFT_OCR_LANG", "eng"))
    ocr_supported_langs: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            l.strip()
            for l in os.getenv("FILECRAFT_OCR_LANGS", "eng").split(",")
            if l.strip()
        )
    )
    limits: UsageLimits = field(default_factory=UsageLimits)
    ads: AdConfig = field(default_factory=AdConfig)


settings = Settings()
