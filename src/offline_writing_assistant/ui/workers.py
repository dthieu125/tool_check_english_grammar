from __future__ import annotations

import threading
import traceback
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QRunnable, Signal, Slot


class WorkerSignals(QObject):
    result = Signal(object)
    error = Signal(str)
    progress = Signal(int, int)
    finished = Signal()


class TaskWorker(QRunnable):
    def __init__(
        self, function: Callable[..., Any], *args: Any, with_progress: bool = False
    ) -> None:
        super().__init__()
        self.function = function
        self.args = args
        self.with_progress = with_progress
        self.signals = WorkerSignals()
        self.cancel_event = threading.Event()

    @Slot()
    def run(self) -> None:
        try:
            if self.with_progress:
                value = self.function(
                    *self.args,
                    progress=self.signals.progress.emit,
                    cancel=self.cancel_event,
                )
            else:
                value = self.function(*self.args)
            if not self.cancel_event.is_set():
                self.signals.result.emit(value)
        except Exception as exc:  # exceptions cross the Qt thread boundary as safe text
            traceback.print_exc()
            if not self.cancel_event.is_set():
                self.signals.error.emit(str(exc))
        finally:
            self.signals.finished.emit()

    def cancel(self) -> None:
        self.cancel_event.set()
