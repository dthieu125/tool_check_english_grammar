from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..domain import AppSettings


class SettingsDialog(QDialog):
    def __init__(self, settings: AppSettings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setMinimumWidth(520)

        self.dialect = QComboBox()
        self.dialect.addItems(["en-US", "en-GB"])
        self.dialect.setCurrentText(settings.dialect)

        self.variants = QSpinBox()
        self.variants.setRange(1, 5)
        self.variants.setValue(settings.variant_count)

        self.backend = QComboBox()
        self.backend.addItems(["auto", "cuda", "cpu"])
        self.backend.setCurrentText(settings.backend)

        self.model_dir = QLineEdit(settings.model_dir)
        browse = QPushButton("Browse…")
        browse.clicked.connect(self._browse)
        path_row = QHBoxLayout()
        path_row.addWidget(self.model_dir)
        path_row.addWidget(browse)

        form = QFormLayout()
        form.addRow("English dialect", self.dialect)
        form.addRow("Rewrite variants", self.variants)
        form.addRow("LLM backend", self.backend)
        form.addRow("Model directory", path_row)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    def _browse(self) -> None:
        selected = QFileDialog.getExistingDirectory(
            self, "Select model directory", self.model_dir.text()
        )
        if selected:
            self.model_dir.setText(selected)

    def values(self) -> AppSettings:
        return AppSettings(
            dialect=self.dialect.currentText(),  # type: ignore[arg-type]
            variant_count=self.variants.value(),
            backend=self.backend.currentText(),  # type: ignore[arg-type]
            model_dir=self.model_dir.text(),
        )
