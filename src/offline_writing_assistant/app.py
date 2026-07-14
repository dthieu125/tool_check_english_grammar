from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from .logging_config import configure_logging
from .paths import ensure_app_dirs
from .ui.main_window import MainWindow


def main() -> int:
    ensure_app_dirs()
    configure_logging()
    app = QApplication(sys.argv)
    app.setApplicationName("Offline Writing Assistant")
    app.setOrganizationName("Local")
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

