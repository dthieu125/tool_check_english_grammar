from __future__ import annotations

from collections.abc import Callable
from functools import partial
from pathlib import Path

from PySide6.QtCore import Qt, QThreadPool, Signal
from PySide6.QtGui import QColor, QFont, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTabWidget,
    QTextEdit,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from ..domain import GrammarIssue, RewriteRequest, RewriteVariant, apply_replacements, word_count
from ..services.explanations import ExplanationService
from ..services.grammar import GrammarService
from ..services.llm import LocalLLM
from ..services.model_manager import ModelManager
from ..services.rewrite import RewriteService
from ..settings import SettingsStore
from .settings_dialog import SettingsDialog
from .workers import TaskWorker

MAX_WORDS = 500


def py_index_to_utf16(text: str, index: int) -> int:
    return len(text[:index].encode("utf-16-le")) // 2


class IssueCard(QFrame):
    accept_requested = Signal(str, str)
    ignore_requested = Signal(str)

    def __init__(self, issue: GrammarIssue, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.issue = issue
        self.setObjectName("issueCard")
        self.setFrameShape(QFrame.StyledPanel)
        layout = QVBoxLayout(self)

        heading = QLabel(f"{issue.category} · {issue.rule_id}")
        heading.setObjectName("cardHeading")
        layout.addWidget(heading)
        original = QLabel(f'“{issue.original or "∅"}” — {issue.message}')
        original.setWordWrap(True)
        layout.addWidget(original)
        explanation = QLabel(issue.explanation_vi or "Đang tạo giải thích…")
        explanation.setWordWrap(True)
        explanation.setObjectName("explanation")
        layout.addWidget(explanation)

        row = QHBoxLayout()
        self.replacements = QComboBox()
        self.replacements.setEditable(True)
        self.replacements.addItems(issue.replacements)
        self.replacements.setPlaceholderText("Nhập nội dung thay thế")
        accept = QPushButton("Accept")
        ignore = QPushButton("Ignore")
        accept.setEnabled(bool(issue.replacements))
        accept.clicked.connect(
            lambda: self.accept_requested.emit(issue.id, self.replacements.currentText())
        )
        ignore.clicked.connect(lambda: self.ignore_requested.emit(issue.id))
        row.addWidget(self.replacements, 1)
        row.addWidget(accept)
        row.addWidget(ignore)
        layout.addLayout(row)


class RewriteCard(QFrame):
    replace_requested = Signal(str)

    def __init__(self, variant: RewriteVariant, index: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFrameShape(QFrame.StyledPanel)
        layout = QVBoxLayout(self)
        title = QLabel(f"Phương án {index}")
        title.setObjectName("cardHeading")
        text = QTextEdit()
        text.setPlainText(variant.text)
        text.setReadOnly(True)
        text.setMinimumHeight(115)
        buttons = QHBoxLayout()
        copy = QPushButton("Copy")
        replace = QPushButton("Replace editor")
        copy.clicked.connect(lambda: QApplication.clipboard().setText(variant.text))
        replace.clicked.connect(lambda: self.replace_requested.emit(variant.text))
        buttons.addStretch()
        buttons.addWidget(copy)
        buttons.addWidget(replace)
        layout.addWidget(title)
        layout.addWidget(text)
        layout.addLayout(buttons)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Offline Writing Assistant")
        self.resize(1220, 760)
        self.settings_store = SettingsStore()
        self.settings = self.settings_store.load()
        self.grammar = GrammarService()
        self.thread_pool = QThreadPool.globalInstance()
        self.current_worker: TaskWorker | None = None
        self._after_finish: Callable[[], None] | None = None
        self.issues: list[GrammarIssue] = []
        self.ignored_issue_ids: set[str] = set()
        self._build_ui()
        self._apply_style()
        self._refresh_model_status()

    def _build_ui(self) -> None:
        toolbar = QToolBar("Actions")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)
        check = QPushButton("Check grammar")
        check.clicked.connect(self.check_grammar)
        clear = QPushButton("Clear")
        clear.clicked.connect(self._clear)
        settings = QPushButton("Settings")
        settings.clicked.connect(self.open_settings)
        toolbar.addWidget(check)
        toolbar.addWidget(clear)
        toolbar.addSeparator()
        toolbar.addWidget(settings)

        self.editor = QTextEdit()
        self.editor.setPlaceholderText("Paste or write up to 500 English words here…")
        self.editor.setAcceptRichText(False)
        font = QFont("Segoe UI", 12)
        self.editor.setFont(font)
        self.word_label = QLabel("0 / 500 words")
        self.editor.textChanged.connect(self._update_word_count)
        editor_panel = QWidget()
        editor_layout = QVBoxLayout(editor_panel)
        editor_layout.addWidget(self.editor, 1)
        editor_layout.addWidget(self.word_label)

        self.tabs = QTabWidget()
        self.grammar_content = QWidget()
        self.grammar_layout = QVBoxLayout(self.grammar_content)
        self.grammar_layout.setAlignment(Qt.AlignTop)
        grammar_scroll = QScrollArea()
        grammar_scroll.setWidgetResizable(True)
        grammar_scroll.setWidget(self.grammar_content)
        self.tabs.addTab(grammar_scroll, "Grammar")

        rewrite_panel = QWidget()
        rewrite_layout = QVBoxLayout(rewrite_panel)
        modes = QHBoxLayout()
        for key, label in (
            ("natural", "Natural"),
            ("formal", "Formal"),
            ("professional", "Professional"),
            ("friendly", "Friendly"),
        ):
            button = QPushButton(label)
            button.clicked.connect(partial(self.rewrite, key))
            modes.addWidget(button)
        rewrite_layout.addLayout(modes)
        self.rewrite_content = QWidget()
        self.rewrite_layout = QVBoxLayout(self.rewrite_content)
        self.rewrite_layout.setAlignment(Qt.AlignTop)
        rewrite_scroll = QScrollArea()
        rewrite_scroll.setWidgetResizable(True)
        rewrite_scroll.setWidget(self.rewrite_content)
        rewrite_layout.addWidget(rewrite_scroll, 1)
        self.tabs.addTab(rewrite_panel, "Rewrite")

        splitter = QSplitter()
        splitter.addWidget(editor_panel)
        splitter.addWidget(self.tabs)
        splitter.setSizes([650, 570])
        self.setCentralWidget(splitter)

        self.offline_label = QLabel("● Offline")
        self.offline_label.setStyleSheet("color: #16803c; font-weight: 600")
        self.model_label = QLabel()
        self.download_button = QPushButton("Download model")
        self.download_button.clicked.connect(self.download_model)
        self.progress = QProgressBar()
        self.progress.setMaximumWidth(190)
        self.progress.hide()
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.clicked.connect(self.cancel_task)
        self.cancel_button.hide()
        self.statusBar().addPermanentWidget(self.offline_label)
        self.statusBar().addPermanentWidget(self.model_label)
        self.statusBar().addPermanentWidget(self.download_button)
        self.statusBar().addPermanentWidget(self.progress)
        self.statusBar().addPermanentWidget(self.cancel_button)
        self.statusBar().showMessage("Ready")

    def _apply_style(self) -> None:
        self.setStyleSheet(
            """
            QMainWindow { background: #f5f7fb; }
            QTextEdit, QScrollArea {
                background: white; border: 1px solid #d8deea; border-radius: 6px;
            }
            QPushButton { padding: 6px 11px; }
            QFrame#issueCard, QFrame[frameShape="6"] {
                background: white; border: 1px solid #d8deea; border-radius: 7px;
            }
            QLabel#cardHeading { font-weight: 700; color: #25324b; }
            QLabel#explanation { color: #4a5872; }
            """
        )

    def _model_manager(self) -> ModelManager:
        return ModelManager(Path(self.settings.model_dir))

    def _llm(self) -> LocalLLM:
        return LocalLLM(self._model_manager().model_path, self.settings.backend)

    def _refresh_model_status(self) -> None:
        installed = self._model_manager().is_installed()
        self.model_label.setText("Model: ready" if installed else "Model: not installed")
        self.download_button.setVisible(not installed)

    def _validate_text(self) -> str | None:
        text = self.editor.toPlainText()
        if not text.strip():
            self.statusBar().showMessage("Please enter English text")
            return None
        if word_count(text) > MAX_WORDS:
            QMessageBox.warning(self, "Text too long", "MVP hỗ trợ tối đa 500 từ.")
            return None
        return text

    def _start_worker(self, worker: TaskWorker, message: str) -> None:
        if self.current_worker:
            QMessageBox.information(self, "Busy", "Một tác vụ khác đang chạy.")
            return
        self.current_worker = worker
        self.cancel_button.show()
        self.statusBar().showMessage(message)
        worker.signals.error.connect(self._task_error)
        worker.signals.finished.connect(self._task_finished)
        self.thread_pool.start(worker)

    def check_grammar(self) -> None:
        text = self._validate_text()
        if text is None:
            return
        worker = TaskWorker(self.grammar.check, text, self.settings.dialect)
        worker.signals.result.connect(partial(self._grammar_ready, text))
        self._start_worker(worker, "Checking grammar locally…")

    def _grammar_ready(self, source_text: str, result: object) -> None:
        if self.editor.toPlainText() != source_text:
            self.statusBar().showMessage("Text changed; discarded outdated grammar results")
            return
        self.issues = list(result)  # type: ignore[arg-type]
        self.ignored_issue_ids.clear()
        self._render_issues()
        self._highlight_issues()
        self.statusBar().showMessage(f"Found {len(self.issues)} potential issue(s)")
        if not self.issues:
            return
        if not self._model_manager().is_installed():
            self.issues = ExplanationService(None).explain(source_text, self.issues)
            self._render_issues()
            return
        service = ExplanationService(self._llm())
        worker = TaskWorker(service.explain, source_text, self.issues)
        worker.signals.result.connect(partial(self._explanations_ready, source_text))
        self._after_finish = lambda: self._start_worker(
            worker, "Creating Vietnamese explanations locally…"
        )

    def _explanations_ready(self, source_text: str, result: object) -> None:
        if self.editor.toPlainText() != source_text:
            return
        self.issues = list(result)  # type: ignore[arg-type]
        self._render_issues()

    def _render_issues(self) -> None:
        self._clear_layout(self.grammar_layout)
        visible = [item for item in self.issues if item.id not in self.ignored_issue_ids]
        if not visible:
            label = QLabel("No issues found. Your text looks good.")
            label.setWordWrap(True)
            self.grammar_layout.addWidget(label)
            return
        for issue in visible:
            card = IssueCard(issue)
            card.accept_requested.connect(self._accept_issue)
            card.ignore_requested.connect(self._ignore_issue)
            self.grammar_layout.addWidget(card)

    def _highlight_issues(self) -> None:
        text = self.editor.toPlainText()
        selections: list[QTextEdit.ExtraSelection] = []
        for issue in self.issues:
            if issue.id in self.ignored_issue_ids:
                continue
            cursor = QTextCursor(self.editor.document())
            start = py_index_to_utf16(text, issue.start)
            end = py_index_to_utf16(text, issue.start + issue.length)
            cursor.setPosition(start)
            cursor.setPosition(end, QTextCursor.KeepAnchor)
            selection = QTextEdit.ExtraSelection()
            selection.cursor = cursor
            selection.format = QTextCharFormat()
            selection.format.setUnderlineStyle(QTextCharFormat.WaveUnderline)
            selection.format.setUnderlineColor(QColor("#dc3545"))
            selection.format.setBackground(QColor("#fff1f2"))
            selections.append(selection)
        self.editor.setExtraSelections(selections)

    def _accept_issue(self, issue_id: str, replacement: str) -> None:
        issue = next((item for item in self.issues if item.id == issue_id), None)
        if not issue:
            return
        updated = apply_replacements(
            self.editor.toPlainText(), [(issue.start, issue.length, replacement)]
        )
        self.editor.setPlainText(updated)
        self.check_grammar()

    def _ignore_issue(self, issue_id: str) -> None:
        self.ignored_issue_ids.add(issue_id)
        self._render_issues()
        self._highlight_issues()

    def rewrite(self, mode: str) -> None:
        text = self._validate_text()
        if text is None:
            return
        if not self._model_manager().is_installed():
            QMessageBox.information(
                self, "Model required", "Hãy tải model local trước khi rewrite."
            )
            return
        request = RewriteRequest(
            text=text,
            mode=mode,  # type: ignore[arg-type]
            variant_count=self.settings.variant_count,
            dialect=self.settings.dialect,
        )
        worker = TaskWorker(RewriteService(self._llm()).rewrite, request)
        worker.signals.result.connect(self._rewrite_ready)
        self._start_worker(worker, f"Creating {mode} variants locally…")

    def _rewrite_ready(self, result: object) -> None:
        self._clear_layout(self.rewrite_layout)
        for index, variant in enumerate(result, start=1):  # type: ignore[union-attr]
            card = RewriteCard(variant, index)
            card.replace_requested.connect(self.editor.setPlainText)
            self.rewrite_layout.addWidget(card)
        self.tabs.setCurrentIndex(1)

    def download_model(self) -> None:
        worker = TaskWorker(self._model_manager().download, with_progress=True)
        worker.signals.result.connect(lambda _: self._refresh_model_status())
        worker.signals.progress.connect(self._download_progress)
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.show()
        self._start_worker(worker, "Downloading local model…")

    def _download_progress(self, current: int, total: int) -> None:
        self.progress.setValue(int(current * 100 / total))
        self.progress.setFormat(f"{current / 1e9:.2f} / {total / 1e9:.2f} GB")

    def cancel_task(self) -> None:
        if self.current_worker:
            self.current_worker.cancel()
            self.statusBar().showMessage("Cancellation requested")

    def _task_error(self, message: str) -> None:
        QMessageBox.critical(self, "Local processing error", message)
        self.statusBar().showMessage("Task failed")

    def _task_finished(self) -> None:
        self.current_worker = None
        self.cancel_button.hide()
        self.progress.hide()
        self._refresh_model_status()
        follow_up = self._after_finish
        self._after_finish = None
        if follow_up:
            follow_up()

    def _update_word_count(self) -> None:
        count = word_count(self.editor.toPlainText())
        self.word_label.setText(f"{count} / {MAX_WORDS} words")
        self.word_label.setStyleSheet("color: #b42318" if count > MAX_WORDS else "")

    def _clear(self) -> None:
        self.editor.clear()
        self.issues.clear()
        self.ignored_issue_ids.clear()
        self._render_issues()
        self._clear_layout(self.rewrite_layout)

    @staticmethod
    def _clear_layout(layout: QVBoxLayout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

    def open_settings(self) -> None:
        dialog = SettingsDialog(self.settings, self)
        if dialog.exec():
            self.settings = dialog.values()
            self.settings_store.save(self.settings)
            self._refresh_model_status()

    def closeEvent(self, event: object) -> None:
        if self.current_worker:
            self.current_worker.cancel()
        self.grammar.stop()
        event.accept()  # type: ignore[attr-defined]
