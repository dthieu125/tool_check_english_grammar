from __future__ import annotations

import hashlib
import os
import shutil
import threading
from collections.abc import Callable
from pathlib import Path

import httpx

MODEL_FILENAME = "Qwen3-4B-Q4_K_M.gguf"
MODEL_URL = (
    "https://huggingface.co/Qwen/Qwen3-4B-GGUF/resolve/"
    "bc640142c66e1fdd12af0bd68f40445458f3869b/Qwen3-4B-Q4_K_M.gguf"
)
MODEL_SIZE = 2_497_280_256
MODEL_SHA256 = "7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5"


class ModelDownloadError(RuntimeError):
    pass


class ModelManager:
    def __init__(self, model_dir: Path) -> None:
        self.model_dir = model_dir

    @property
    def model_path(self) -> Path:
        return self.model_dir / MODEL_FILENAME

    def is_installed(self, verify: bool = False) -> bool:
        if not self.model_path.is_file() or self.model_path.stat().st_size != MODEL_SIZE:
            return False
        return not verify or self.sha256(self.model_path) == MODEL_SHA256

    @staticmethod
    def sha256(path: Path, chunk_size: int = 4 * 1024 * 1024) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as file:
            while chunk := file.read(chunk_size):
                digest.update(chunk)
        return digest.hexdigest()

    def download(
        self,
        progress: Callable[[int, int], None] | None = None,
        cancel: threading.Event | None = None,
    ) -> Path:
        self.model_dir.mkdir(parents=True, exist_ok=True)
        if self.is_installed(verify=True):
            return self.model_path
        free = shutil.disk_usage(self.model_dir).free
        if free < MODEL_SIZE + 512 * 1024 * 1024:
            raise ModelDownloadError("Cần ít nhất khoảng 3 GB dung lượng trống để tải model")

        partial = self.model_path.with_suffix(".gguf.part")
        downloaded = partial.stat().st_size if partial.exists() else 0
        if downloaded > MODEL_SIZE:
            partial.unlink()
            downloaded = 0
        headers = {"Range": f"bytes={downloaded}-"} if downloaded else {}
        try:
            with httpx.stream(
                "GET", MODEL_URL, headers=headers, follow_redirects=True, timeout=60
            ) as response:
                if downloaded and response.status_code != 206:
                    downloaded = 0
                    partial.unlink(missing_ok=True)
                response.raise_for_status()
                mode = "ab" if downloaded else "wb"
                with partial.open(mode) as file:
                    for chunk in response.iter_bytes(1024 * 1024):
                        if cancel and cancel.is_set():
                            raise ModelDownloadError("Đã hủy tải model")
                        file.write(chunk)
                        downloaded += len(chunk)
                        if progress:
                            progress(downloaded, MODEL_SIZE)
        except httpx.HTTPError as exc:
            raise ModelDownloadError(f"Không thể tải model: {exc}") from exc

        if partial.stat().st_size != MODEL_SIZE:
            raise ModelDownloadError("Kích thước model tải xuống không hợp lệ")
        if self.sha256(partial) != MODEL_SHA256:
            partial.unlink(missing_ok=True)
            raise ModelDownloadError("SHA-256 của model không khớp; file đã bị xóa")
        os.replace(partial, self.model_path)
        return self.model_path
