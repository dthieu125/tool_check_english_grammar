from pathlib import Path

from offline_writing_assistant.services.model_manager import ModelManager


def test_sha256(tmp_path: Path) -> None:
    file = tmp_path / "model.gguf"
    file.write_bytes(b"abc")
    assert ModelManager.sha256(file) == (
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    )


def test_wrong_size_is_not_installed(tmp_path: Path) -> None:
    manager = ModelManager(tmp_path)
    manager.model_path.write_bytes(b"not a model")
    assert not manager.is_installed()

