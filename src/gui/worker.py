"""Runs a blocking function in a QThread and reports the result via signals."""

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QThread, Signal


class TaskThread(QThread):
    succeeded = Signal(object)
    failed = Signal(Exception)

    def __init__(self, task: Callable[[], Any], parent=None) -> None:
        super().__init__(parent)
        self._task = task

    def run(self) -> None:
        try:
            result = self._task()
        except Exception as exc:  # noqa: BLE001 - reported to the GUI, never swallowed
            self.failed.emit(exc)
        else:
            self.succeeded.emit(result)
