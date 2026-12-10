"""Command panel: function command tree + parameter inputs + run/clear.

Favorites were intentionally removed from the UI (per UI redesign). The
panel is designed to live in the LEFT column of a VSCode-style layout.
"""
from __future__ import annotations

from typing import Dict, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea,
    QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from core.config_loader import ConfigLoader
from core.config_manager import SettingsStore


class CommandPanel(QWidget):
    runRequested = Signal(dict)          # {"command": dict, "params": {name: value}, "source": str}
    clearRequested = Signal()
    stopRequested = Signal()             # request interruption of the running task
    logMessage = Signal(str, str)

    def __init__(self, config: ConfigLoader, settings: SettingsStore) -> None:
        super().__init__()
        self.config = config
        self.settings = settings
        self.param_inputs: Dict[str, QLineEdit] = {}
        self.current_command: Optional[dict] = None
        self._build_ui()
        self.reload_config()

    # ------------------------------------------------------------------ ui
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 6, 8, 8)
        root.setSpacing(8)

        # --- function command tree (top of left column) ---
        tree_title = QLabel("📦 功能命令")
        tree_title.setStyleSheet("font-weight:700; font-size:14px; padding:2px;")
        root.addWidget(tree_title)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.itemClicked.connect(self._on_tree_clicked)
        self.tree.itemDoubleClicked.connect(self._on_tree_double_clicked)
        root.addWidget(self.tree, 3)

        # --- parameter panel (bottom of left column) ---
        param_box = QGroupBox("📝 参数配置")
        param_layout = QVBoxLayout(param_box)
        param_layout.setContentsMargins(6, 6, 6, 6)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QScrollArea.NoFrame)
        self.param_container = QWidget()
        self.param_form = QVBoxLayout(self.param_container)
        self.param_form.setContentsMargins(4, 4, 4, 4)
        self.scroll.setWidget(self.param_container)
        param_layout.addWidget(self.scroll, 1)

        self.lbl_selected = QLabel("未选择命令")
        self.lbl_selected.setObjectName("dim")
        param_layout.addWidget(self.lbl_selected)

        btn_row = QHBoxLayout()
        self.btn_run = QPushButton("▶ 执行")
        self.btn_run.setObjectName("primary")
        self.btn_run.setProperty("primary", True)
        self.btn_run.clicked.connect(self._on_run)
        btn_row.addWidget(self.btn_run, 2)

        self.btn_clear = QPushButton("🧹 清除参数")
        self.btn_clear.clicked.connect(self._on_clear)
        btn_row.addWidget(self.btn_clear, 1)

        # Interruption control: enabled only while a task is running.
        self.btn_stop = QPushButton("⏹ 中断")
        self.btn_stop.setProperty("danger", True)
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self._on_stop)
        btn_row.addWidget(self.btn_stop, 1)
        param_layout.addLayout(btn_row)
        root.addWidget(param_box, 2)

    # ------------------------------------------------------------------ config
    def reload_config(self) -> None:
        self.config.reload()
        self.tree.clear()
        for group_name, commands in self.config.grouped_commands().items():
            group_item = QTreeWidgetItem([f"📂 {group_name}"])
            group_item.setFlags(group_item.flags() & ~Qt.ItemIsSelectable)
            for cmd in commands:
                name = str(cmd.get("name", "未命名"))
                child = QTreeWidgetItem([f"▸ {name}"])
                child.setData(0, Qt.ItemDataRole.UserRole, cmd)
                group_item.addChild(child)
            group_item.setExpanded(True)
            self.tree.addTopLevelItem(group_item)

    # ------------------------------------------------------------------ selection
    def _select_command(self, cmd: dict) -> None:
        self.current_command = cmd
        self.lbl_selected.setText(
            f"当前命令：{cmd.get('name', '')}  ({cmd.get('group', '')})"
        )
        self._build_param_fields(cmd)

    def _on_tree_clicked(self, item: QTreeWidgetItem, column: int) -> None:
        cmd = item.data(0, Qt.ItemDataRole.UserRole)
        if isinstance(cmd, dict):
            self._select_command(cmd)

    def _on_tree_double_clicked(self, item: QTreeWidgetItem, column: int) -> None:
        """Double-click a command with no parameters to run it immediately."""
        cmd = item.data(0, Qt.ItemDataRole.UserRole)
        if not isinstance(cmd, dict):
            return
        self._select_command(cmd)
        if not self.config.params_for(cmd):
            self._on_run()

    def _build_param_fields(self, cmd: dict) -> None:
        while self.param_form.count():
            child = self.param_form.takeAt(0)
            w = child.widget()
            if w:
                w.deleteLater()
        self.param_inputs.clear()

        params = self.config.params_for(cmd)
        if not params:
            lbl = QLabel("此命令无需参数")
            lbl.setObjectName("dim")
            self.param_form.addWidget(lbl)
            return

        for name in params:
            label_text = self._param_label(name)
            self.param_form.addWidget(QLabel(label_text))
            edit = QLineEdit()
            edit.setPlaceholderText(f"请输入 {label_text}")
            edit.setText(self.settings.get_param(name))
            edit.textChanged.connect(lambda text, n=name: self.settings.set_param(n, text, save=False))
            edit.editingFinished.connect(lambda n=name: self._persist(n))
            self.param_inputs[name] = edit
            self.param_form.addWidget(edit)
        self.param_form.addStretch(1)

    @staticmethod
    def _param_label(name: str) -> str:
        labels = {
            "package": "包名 (package)",
            "local_path": "本地路径 (local_path)",
            "remote_path": "远程路径 (remote_path)",
            "local_file": "本地文件 (local_file)",
            "host": "地址 (host)",
        }
        return labels.get(name, name)

    def _persist(self, name: str) -> None:
        if name in self.param_inputs:
            self.settings.set_param(name, self.param_inputs[name].text(), save=True)

    # ------------------------------------------------------------------ actions
    def _on_run(self) -> None:
        if not self.current_command:
            self.logMessage.emit("WARN", "请先选择一个命令")
            return
        for name, edit in self.param_inputs.items():
            self.settings.set_param(name, edit.text(), save=False)
        self.settings.save()
        self.runRequested.emit({
            "command": self.current_command,
            "params": {name: edit.text() for name, edit in self.param_inputs.items()},
            "source": "command",
        })

    def _on_clear(self) -> None:
        for edit in self.param_inputs.values():
            edit.clear()
        self.settings.clear_params(save=True)
        self.clearRequested.emit()
        self.logMessage.emit("OK", "参数已清空")

    def _on_stop(self) -> None:
        self.stopRequested.emit()

    def set_running(self, running: bool) -> None:
        """Enable the stop button and disable run while a task is in flight."""
        self.btn_run.setEnabled(not running)
        self.btn_stop.setEnabled(running)

    def current_params(self) -> Dict[str, str]:
        return {name: edit.text() for name, edit in self.param_inputs.items()}
