"""ADB Console: type shell commands or raw `adb ...` commands (e.g. adb pull)."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget

from .theme import level_color
from PySide6.QtGui import QColor, QTextCharFormat


class ConsolePanel(QWidget):
    commandSubmitted = Signal(str)
    logMessage = Signal(str, str)

    def __init__(self, history: list[str] | None = None) -> None:
        super().__init__()
        self.history = list(history or [])
        self._hist_index = len(self.history)
        self._build_ui()
        for entry in self.history[-100:]:
            self.write_line("OUT", entry)

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 6, 0, 0)
        title = QLabel("💻 ADB Console")
        title.setStyleSheet("font-weight:700; font-size:14px;")
        layout.addWidget(title)

        self.view = QPlainTextEdit()
        self.view.setObjectName("consoleView")
        self.view.setReadOnly(True)
        self.view.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.view.setMaximumBlockCount(3000)
        layout.addWidget(self.view, 1)

        row = QHBoxLayout()
        self.prompt = QLabel(">")
        self.prompt.setStyleSheet(f"color:{level_color('CMD')}; font-family:Consolas; font-weight:bold;")
        row.addWidget(self.prompt)
        self.input = QLineEdit()
        self.input.setPlaceholderText("输入命令：pm list packages / adb pull <远程> <本地>（回车执行）")
        self.input.returnPressed.connect(self._submit)
        self.input.installEventFilter(self)
        row.addWidget(self.input, 1)
        self.btn_send = QPushButton("发送")
        self.btn_send.clicked.connect(self._submit)
        row.addWidget(self.btn_send)
        layout.addLayout(row)

    def eventFilter(self, obj, event):
        from PySide6.QtCore import QEvent
        if obj is self.input and event.type() == QEvent.KeyPress:
            key = event.key()
            from PySide6.QtCore import Qt
            if key == Qt.Key_Up:
                self._history_prev()
                return True
            if key == Qt.Key_Down:
                self._history_next()
                return True
        return super().eventFilter(obj, event)

    def _history_prev(self) -> None:
        if not self.history or self._hist_index <= 0:
            return
        self._hist_index -= 1
        self.input.setText(self.history[self._hist_index])

    def _history_next(self) -> None:
        if self._hist_index >= len(self.history):
            return
        self._hist_index += 1
        self.input.setText(self.history[self._hist_index] if self._hist_index < len(self.history) else "")

    def _submit(self) -> None:
        text = self.input.text().strip()
        if not text:
            return
        self.input.clear()
        self.history.append(text)
        self._hist_index = len(self.history)
        self.write_line("CMD", "> " + text)
        self.commandSubmitted.emit(text)

    def write_line(self, level: str, message: str) -> None:
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(level_color(level)))
        self.view.moveCursor(QTextCursor.End)
        self.view.setCurrentCharFormat(fmt)
        self.view.insertPlainText(message + "\n")
        self.view.moveCursor(QTextCursor.End)

    def clear(self) -> None:
        self.view.clear()
