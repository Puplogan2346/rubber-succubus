"""Opaque-box, requirement-driven 4-tier Playwright E2E and visual test suite
for Rubber Succubus (Puplogan2346/rubber-succubus).

Owned exclusively by the E2E Testing Track (Feature #14).
Uses Python 3.12 stdlib unittest + playwright 1.65.2 + pillow 13.0.0.
"""

from __future__ import annotations

import os
from pathlib import Path

def ensure_playwright_browsers_path() -> str:
    """Guarantee PLAYWRIGHT_BROWSERS_PATH is non-empty before Playwright launches."""
    if not os.environ.get("PLAYWRIGHT_BROWSERS_PATH", "").strip():
        os.environ["PLAYWRIGHT_BROWSERS_PATH"] = "/opt/ms-playwright"
    return os.environ["PLAYWRIGHT_BROWSERS_PATH"]


# Mandatory bootstrap before importing or launching Playwright.
ensure_playwright_browsers_path()

REPO_ROOT: Path = Path(__file__).resolve().parents[2]
E2E_DIR: Path = Path(__file__).resolve().parent

__all__ = ["REPO_ROOT", "E2E_DIR", "ensure_playwright_browsers_path"]
