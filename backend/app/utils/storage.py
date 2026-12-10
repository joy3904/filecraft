"""
Isolated temporary storage with automatic cleanup and path-traversal safety.
Never logs document contents or exposes temporary files through public URLs.
"""

from __future__ import annotations

import shutil
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.config import settings


def ensure_temp_root() -> Path:
    root = settings.temp_root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


@contextmanager
def temporary_job_dir(prefix: str = "job_") -> Iterator[Path]:
    """Create an isolated temporary directory for a single job and always delete it on exit."""
    root = ensure_temp_root()
    job_id = f"{prefix}{uuid.uuid4().hex}"
    job_dir = (root / job_id).resolve()
    if root not in job_dir.parents:
        raise RuntimeError("Invalid temporary job path.")
    job_dir.mkdir(parents=True, exist_ok=True)
    try:
        yield job_dir
    finally:
        shutil.rmtree(job_dir, ignore_errors=True)


def sweep_expired_jobs(ttl_seconds: int | None = None) -> int:
    """Delete any leftover job directories older than TTL."""
    root = ensure_temp_root()
    ttl = ttl_seconds if ttl_seconds is not None else settings.temp_file_ttl_seconds
    cutoff = time.time() - ttl
    removed = 0
    for child in root.iterdir():
        try:
            if child.stat().st_mtime < cutoff:
                if child.is_dir():
                    shutil.rmtree(child, ignore_errors=True)
                else:
                    child.unlink(missing_ok=True)
                removed += 1
        except FileNotFoundError:
            continue
    return removed
