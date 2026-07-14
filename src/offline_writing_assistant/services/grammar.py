from __future__ import annotations

import hashlib
import logging
import os
import shutil
import socket
import subprocess
import time
from pathlib import Path
from typing import Any

import httpx

from ..domain import GrammarIssue
from ..paths import app_data_dir, resource_dir

LOGGER = logging.getLogger(__name__)


class GrammarServiceError(RuntimeError):
    pass


def utf16_offset_to_index(text: str, offset: int) -> int:
    """Convert LanguageTool's UTF-16 code-unit offset to a Python string index."""
    if offset < 0:
        raise ValueError("offset cannot be negative")
    units = 0
    for index, char in enumerate(text):
        if units >= offset:
            return index
        units += 2 if ord(char) > 0xFFFF else 1
        if units > offset:
            return index
    return len(text)


def parse_languagetool_response(text: str, payload: dict[str, Any]) -> list[GrammarIssue]:
    issues: list[GrammarIssue] = []
    for position, match in enumerate(payload.get("matches", [])):
        start16 = int(match.get("offset", 0))
        end16 = start16 + int(match.get("length", 0))
        start = utf16_offset_to_index(text, start16)
        end = utf16_offset_to_index(text, end16)
        rule = match.get("rule") or {}
        category = rule.get("category") or {}
        rule_id = str(rule.get("id") or "UNKNOWN")
        identity = f"{rule_id}:{start}:{end}:{position}".encode()
        issues.append(
            GrammarIssue(
                id=hashlib.sha1(identity).hexdigest()[:12],  # noqa: S324 - non-security ID
                start=start,
                length=end - start,
                original=text[start:end],
                replacements=[
                    str(item["value"])
                    for item in match.get("replacements", [])[:8]
                    if "value" in item
                ],
                rule_id=rule_id,
                category=str(category.get("name") or rule.get("issueType") or "Grammar"),
                message=str(match.get("message") or rule.get("description") or "Potential issue"),
            )
        )
    return issues


class GrammarService:
    def __init__(self, timeout: float = 8.0) -> None:
        self.timeout = timeout
        self.process: subprocess.Popen[bytes] | None = None
        self.port: int | None = None
        self._owns_process = False

    @property
    def endpoint(self) -> str:
        if self.port is None:
            raise GrammarServiceError("LanguageTool has not started")
        return f"http://127.0.0.1:{self.port}/v2/check"

    def _find_java(self) -> str | None:
        candidates = [
            os.environ.get("LANGUAGETOOL_JAVA"),
            str(resource_dir() / "java" / "bin" / "java.exe"),
            shutil.which("java"),
        ]
        return next(
            (candidate for candidate in candidates if candidate and Path(candidate).exists()),
            None,
        )

    def _find_server_jar(self) -> Path | None:
        configured = os.environ.get("LANGUAGETOOL_HOME")
        roots = [Path(configured) if configured else None, resource_dir() / "languagetool"]
        for root in roots:
            if root:
                jar = root / "languagetool-server.jar"
                if jar.exists():
                    return jar
        return None

    @staticmethod
    def _free_port() -> int:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            return int(sock.getsockname()[1])

    def start(self) -> None:
        external = os.environ.get("LANGUAGETOOL_URL")
        if external:
            parsed = httpx.URL(external)
            if parsed.host not in {"127.0.0.1", "localhost", "::1"}:
                raise GrammarServiceError("LANGUAGETOOL_URL must point to localhost")
            self.port = parsed.port or 8081
            self._wait_until_ready()
            return

        if self.process and self.process.poll() is None:
            return
        java = self._find_java()
        jar = self._find_server_jar()
        if not java or not jar:
            raise GrammarServiceError(
                "Không tìm thấy LanguageTool/Java local. Chạy scripts/bootstrap_runtime.ps1 "
                "hoặc đặt LANGUAGETOOL_HOME và LANGUAGETOOL_JAVA."
            )
        self.port = self._free_port()
        properties = app_data_dir() / "server.properties"
        properties.parent.mkdir(parents=True, exist_ok=True)
        properties.touch(exist_ok=True)
        command = [
            java,
            "-Xms64m",
            "-Xmx512m",
            "-cp",
            str(jar),
            "org.languagetool.server.HTTPServer",
            "--config",
            str(properties),
            "--port",
            str(self.port),
        ]
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        self.process = subprocess.Popen(
            command,
            cwd=jar.parent,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=flags,
        )
        self._owns_process = True
        self._wait_until_ready()
        LOGGER.info("LanguageTool started port=%s", self.port)

    def _wait_until_ready(self) -> None:
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            if self.process and self.process.poll() is not None:
                break
            try:
                response = httpx.post(
                    self.endpoint, data={"language": "en-US", "text": "Ready."}, timeout=1
                )
                if response.status_code == 200:
                    return
            except httpx.HTTPError:
                pass
            time.sleep(0.15)
        self.stop()
        raise GrammarServiceError("LanguageTool local không thể khởi động")

    def check(self, text: str, dialect: str = "en-US") -> list[GrammarIssue]:
        if not text.strip():
            return []
        if self.port is None:
            self.start()
        try:
            response = httpx.post(
                self.endpoint,
                data={"language": dialect, "text": text, "enabledOnly": "false"},
                timeout=self.timeout,
            )
            response.raise_for_status()
            return parse_languagetool_response(text, response.json())
        except (httpx.HTTPError, ValueError) as exc:
            raise GrammarServiceError(f"LanguageTool error: {exc}") from exc

    def stop(self) -> None:
        if self.process and self._owns_process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
        self.process = None
        self.port = None
