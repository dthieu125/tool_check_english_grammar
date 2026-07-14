from __future__ import annotations

import json
import logging
import threading
from pathlib import Path
from typing import Any

LOGGER = logging.getLogger(__name__)


class LLMError(RuntimeError):
    pass


class LocalLLM:
    """Lazy, serialized llama.cpp wrapper; never opens a network connection."""

    def __init__(self, model_path: Path, backend: str = "auto", context_size: int = 4096) -> None:
        self.model_path = model_path
        self.backend = backend
        self.context_size = context_size
        self._model: Any = None
        self._lock = threading.Lock()

    @property
    def loaded(self) -> bool:
        return self._model is not None

    def load(self) -> None:
        if self._model is not None:
            return
        if not self.model_path.exists():
            raise LLMError("Model chưa được tải")
        try:
            from llama_cpp import Llama
        except ImportError as exc:
            raise LLMError(
                "Thiếu llama-cpp-python. Cài wheel CPU/CUDA theo hướng dẫn trong README."
            ) from exc
        gpu_layers = 0 if self.backend == "cpu" else -1
        try:
            self._model = Llama(
                model_path=str(self.model_path),
                n_ctx=self.context_size,
                n_gpu_layers=gpu_layers,
                flash_attn=self.backend != "cpu",
                verbose=False,
            )
            LOGGER.info("LLM loaded backend=%s context=%s", self.backend, self.context_size)
        except Exception as exc:
            if self.backend == "auto":
                LOGGER.warning("GPU load failed; retrying CPU error_type=%s", type(exc).__name__)
                try:
                    self._model = Llama(
                        model_path=str(self.model_path),
                        n_ctx=self.context_size,
                        n_gpu_layers=0,
                        verbose=False,
                    )
                    return
                except Exception as cpu_exc:
                    raise LLMError(f"Không thể load model local: {cpu_exc}") from cpu_exc
            raise LLMError(f"Không thể load model local: {exc}") from exc

    def complete_json(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: dict[str, Any],
        max_tokens: int = 900,
        temperature: float = 0.25,
    ) -> dict[str, Any]:
        self.load()
        with self._lock:
            try:
                response = self._model.create_chat_completion(
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt + "\n/no_think"},
                    ],
                    response_format={"type": "json_object", "schema": schema},
                    max_tokens=max_tokens,
                    temperature=temperature,
                )
                content = response["choices"][0]["message"]["content"]
                value = json.loads(content)
                if not isinstance(value, dict):
                    raise ValueError("root response is not an object")
                return value
            except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
                raise LLMError(f"Model trả về dữ liệu không hợp lệ: {exc}") from exc

