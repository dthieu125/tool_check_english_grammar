from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "OfflineWritingAssistant"


def app_data_dir() -> Path:
    base = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share"))
    return base / APP_NAME


def resource_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "resources"
    return Path(__file__).resolve().parents[2] / "resources"


def ensure_app_dirs() -> None:
    for path in (app_data_dir(), app_data_dir() / "models", app_data_dir() / "logs"):
        path.mkdir(parents=True, exist_ok=True)

