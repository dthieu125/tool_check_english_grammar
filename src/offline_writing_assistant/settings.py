from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from .domain import AppSettings
from .paths import app_data_dir


class SettingsStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or app_data_dir() / "settings.json"

    def load(self) -> AppSettings:
        if not self.path.exists():
            return AppSettings(model_dir=str(app_data_dir() / "models"))
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            allowed = {field.name for field in AppSettings.__dataclass_fields__.values()}
            values = {key: value for key, value in raw.items() if key in allowed}
            return AppSettings(**values)
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            return AppSettings(model_dir=str(app_data_dir() / "models"))

    def save(self, settings: AppSettings) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(asdict(settings), indent=2), encoding="utf-8")
        temporary.replace(self.path)

