import json
from pathlib import Path

from offline_writing_assistant.domain import AppSettings
from offline_writing_assistant.settings import SettingsStore


def test_settings_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    store = SettingsStore(path)
    expected = AppSettings(dialect="en-GB", variant_count=2, backend="cpu", model_dir="models")
    store.save(expected)
    assert store.load() == expected


def test_invalid_settings_fall_back(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text("not-json", encoding="utf-8")
    assert SettingsStore(path).load().dialect == "en-US"


def test_unknown_keys_are_ignored(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"dialect": "en-GB", "future": True}), encoding="utf-8")
    assert SettingsStore(path).load().dialect == "en-GB"

