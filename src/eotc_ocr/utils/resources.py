"""Runtime resource paths for source and PyInstaller builds."""

from __future__ import annotations

import sys
from pathlib import Path


def resource_path(relative_path: str) -> Path:
    candidate = Path(relative_path)
    if candidate.exists():
        return candidate
    bundle_root = Path(getattr(sys, "_MEIPASS", ""))
    if bundle_root:
        bundled = bundle_root / relative_path
        if bundled.exists():
            return bundled
    repo_root = Path(__file__).resolve().parents[3]
    return repo_root / relative_path
