"""Real-time workflow output panel: one main title, command output, key results only."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCharFormat, QTextCursor, QColor
from PySide6.QtWidgets import QPlainTextEdit, QPushButton, QHBoxLayout, QLabel, QWidget, QVBoxLayout

from .theme import level_color


class OutputPanel(QWidget):
    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 6, 0, 0)

        header = QHBoxLayout()
        title = QLabel("📄 Workflow Output")
        title.setStyleSheet("font-weight:700; font-size:14px;")
        header.addWidget(title)
        header.addStretch(1)
        self.btn_pause = QPushButton("暂停滚动")
        self.btn_pause.setCheckable(True)
        header.addWidget(self.btn_pause)
        self.btn_clear = QPushButton("清空")
        self.btn_clear.clicked.connect(self.clear)
        header.addWidget(self.btn_clear)
        layout.addLayout(header)

        self.view = QPlainTextEdit()
        self.view.setObjectName("outputView")
        self.view.setReadOnly(True)
        self.view.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.view.setMaximumBlockCount(5000)
        layout.addWidget(self.view)

    def append(self, level: str, message: str) -> None:
        level = str(level).upper()
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(level_color(level)))
        if level in ("TITLE", "OK", "ERR", "DONE"):
            fmt.setFontWeight(700 if level == "TITLE" else 600)
        if level == "OUT":
            # command output: monospace, dimmer, indented - no timestamp noise
            fmt.setForeground(QColor(level_color(level)))

        self.view.moveCursor(QTextCursor.End)
        self.view.setCurrentCharFormat(fmt)
        # No timestamp / level tag: the engine already emits concise, meaningful lines.
        # OUT is indented so it reads as the result of the preceding CMD line.
        prefix = "    " if level == "OUT" else ""
        self.view.insertPlainText(f"{prefix}{message}\n")
        if not self.btn_pause.isChecked():
            self.view.moveCursor(QTextCursor.End)

    def clear(self) -> None:
        self.view.clear()
