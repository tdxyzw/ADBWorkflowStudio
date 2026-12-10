"""Main window: VSCode-style layout - commands on the LEFT, output & console on the RIGHT."""
from __future__ import annotations

import threading
from typing import Any, Dict, List

from PySide6.QtCore import Qt, QThread, QTimer, QObject, Signal, Slot
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QApplication, QHBoxLayout, QLabel, QMainWindow, QMessageBox, QSplitter,
    QVBoxLayout, QWidget,
)

from core import APP_NAME, ensure_runtime_dirs
from core.adb_manager import ADBManager
from core.command_executor import CommandExecutor
from core.config_loader import ConfigLoader
from core.config_manager import SettingsStore
from core.plugin_manager import PluginManager
from core.workflow_engine import WorkflowEngine
from .command_panel import CommandPanel
from .console_panel import ConsolePanel
from .device_panel import DevicePanel
from .output_panel import OutputPanel
from .theme import STYLESHEET


class WorkerThread(QThread):
    """Runs blocking adb/workflow work off the GUI thread."""
    log = Signal(str, str)
    finishedWork = Signal(object)

    def __init__(self, fn, *args, **kwargs) -> None:
        super().__init__()
        self._fn = fn
        self._args = args
        self._kwargs = kwargs

    def run(self) -> None:  # pragma: no cover - threading
        try:
            result = self._fn(*self._args, log=self.log.emit, **self._kwargs)
            self.finishedWork.emit(result)
        except Exception as exc:
            self.log.emit("ERR", f"异常：{exc}")
            self.finishedWork.emit(None)


class ConfirmBridge(QObject):
    """Lets a worker thread ask the GUI thread a yes/no question and wait."""

    request = Signal(str)

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self._parent = parent
        self._event = threading.Event()
        self._result = False
        # queued: the dialog is always shown on the GUI thread
        self.request.connect(self._show_question, Qt.ConnectionType.QueuedConnection)

    def ask(self, message: str) -> bool:
        self._event.clear()
        self._result = False
        self.request.emit(message)
        self._event.wait()
        return self._result

    @Slot(str)
    def _show_question(self, message: str) -> None:
        reply = QMessageBox.question(
            self._parent, "确认继续执行", message,
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes,
        )
        self._result = reply == QMessageBox.Yes
        self._event.set()


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        ensure_runtime_dirs()
        self.setWindowTitle(f"🚀 {APP_NAME}")
        self.resize(1360, 860)
        self.setStyleSheet(STYLESHEET)

        # --- core services ---
        self.executor = CommandExecutor()
        self.settings = SettingsStore()
        self.config = ConfigLoader()
        self.adb = ADBManager(self.executor, str(self.settings.get("adb_path", "") or ""))
        self.adb.last_device = str(self.settings.get("last_device", "") or "")
        self.engine = WorkflowEngine(self.adb)

        self._worker: WorkerThread | None = None
        self._running = False

        self._build_ui()
        self._build_menu()
        self._restore_state()
        self.confirm_bridge = ConfirmBridge(self)

        self.plugin_manager = PluginManager()
        self.plugin_manager.scan(self._plugin_context())
        if self.plugin_manager.errors:
            for err in self.plugin_manager.errors:
                self.output.append("WARN", f"插件加载失败：{err.splitlines()[0]}")

        # initial device refresh in background
        QTimer.singleShot(300, self._initial_refresh)

    # ------------------------------------------------------------------ ui
    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # title bar
        title = QLabel(f"  🚀 {APP_NAME}")
        title.setObjectName("titleBar")
        title.setFixedHeight(44)
        title.setStyleSheet(
            "QLabel#titleBar { background:#161b22; border-bottom:1px solid #2b3444; "
            "font-size:16px; font-weight:700; }"
        )
        root.addWidget(title)

        # device bar
        self.device_panel = DevicePanel(self.adb, self.settings)
        self.device_panel.message.connect(self._device_message)
        self.device_panel.deviceChanged.connect(self._on_device_changed)
        root.addWidget(self.device_panel)

        # VSCode-style: LEFT column = function commands + params; RIGHT = output + console
        self.command_panel = CommandPanel(self.config, self.settings)
        self.command_panel.runRequested.connect(self.on_run_requested)
        self.command_panel.stopRequested.connect(self.on_stop_requested)
        self.command_panel.logMessage.connect(self._log)

        self.output = OutputPanel()
        self.console = ConsolePanel(
            str(self.settings.get("console_history", "") or "").splitlines()
            if isinstance(self.settings.get("console_history"), str)
            else self.settings.get("console_history")
        )
        self.console.commandSubmitted.connect(self.on_console_command)

        right = QSplitter(Qt.Vertical)
        right.addWidget(self.output)
        right.addWidget(self.console)
        right.setStretchFactor(0, 2)
        right.setStretchFactor(1, 1)

        main_splitter = QSplitter(Qt.Horizontal)
        main_splitter.addWidget(self.command_panel)
        main_splitter.addWidget(right)
        main_splitter.setStretchFactor(0, 1)
        main_splitter.setStretchFactor(1, 2)
        main_splitter.setSizes([420, 940])
        root.addWidget(main_splitter, 1)

        self.statusBar().showMessage("就绪")

    def _build_menu(self) -> None:
        menubar = self.menuBar()
        settings_menu = menubar.addMenu("⚙️ 设置")
        for text, slot in (
            ("打开配置目录", self._open_config_dir),
            ("重新加载命令配置", self._reload_config),
            ("设置 adb.exe 路径…", self._set_adb_path),
        ):
            action = QAction(text, self)
            action.triggered.connect(slot)
            settings_menu.addAction(action)

        about = menubar.addMenu("👤 关于")
        act_about = QAction("关于 " + APP_NAME, self)
        act_about.triggered.connect(self._about)
        about.addAction(act_about)

    def _restore_state(self) -> None:
        geo = self.settings.get("geometry", "")
        if geo:
            try:
                self.restoreGeometry(bytes.fromhex(geo))
            except (ValueError, TypeError):
                pass

    def closeEvent(self, event) -> None:  # noqa: N802
        self.settings.set("geometry", bytes(self.saveGeometry()).hex(), save=False)
        self.settings.set("console_history", self.console.history[-100:], save=False)
        self.settings.save()
        if self._running and self._worker:
            self.engine.cancel()
        event.accept()

    # ------------------------------------------------------------------ helpers
    def _log(self, level: str, message: str) -> None:
        self.output.append(level, message)
        if str(level).upper() in ("ERR", "WARN", "DONE", "OK"):
            self.statusBar().showMessage(message)

    def _device_message(self, level: str, message: str) -> None:
        """Device housekeeping goes to the status bar, not the workflow output."""
        self.statusBar().showMessage(message)
        if str(level).upper() in ("ERR", "WARN"):
            self.output.append(level, message)

    def _plugin_context(self) -> Dict[str, Any]:
        return {
            "app": self,
            "adb": self.adb,
            "executor": self.executor,
            "engine": self.engine,
            "config": self.config,
            "settings": self.settings,
            "log": self._log,
            "add_commands": self._plugin_add_commands,
        }

    def _plugin_add_commands(self, commands: List[Dict[str, Any]]) -> None:
        self.config.groups.append({"name": "插件功能", "commands": commands})
        self.command_panel.reload_config()

    def _initial_refresh(self) -> None:
        self._run_async(lambda log: self.device_panel.refresh(), done=None)

    def _on_device_changed(self, target: str) -> None:
        self.adb.last_device = target
        self.statusBar().showMessage(f"已切换设备：{target}（adb {self.adb.selector_label()}）")

    def _run_async(self, fn, done=None) -> None:
        if self._running:
            self._log("WARN", "仍有任务在执行中")
            return
        self._running = True
        self.device_panel.btn_refresh.setEnabled(False)
        self.command_panel.set_running(True)
        worker = WorkerThread(fn)
        worker.log.connect(self._log)
        if done:
            worker.finishedWork.connect(done)
        worker.finishedWork.connect(self._on_worker_done)
        self._worker = worker
        worker.start()

    def _on_worker_done(self, result) -> None:
        self._running = False
        self._worker = None
        self.device_panel.btn_refresh.setEnabled(True)
        self.command_panel.set_running(False)

    # ------------------------------------------------------------------ execution
    def on_run_requested(self, payload: dict) -> None:
        command = payload["command"]
        params = payload["params"]
        target = self.device_panel.current_device()  # serial for -s, transport id for -t
        if not target:
            self._log("WARN", "请先选择设备（刷新设备列表）")
            return
        steps = self._steps_for_command(command, params)
        if not steps:
            self._log("WARN", "该命令没有可执行步骤")
            return
        title = str(command.get("name") or "工作流")

        def task(log):
            return self.engine.run(
                steps, variables=params, serial=target, on_log=log,
                on_confirm=self.confirm_bridge.ask, title=title,
            )

        self._run_async(task, done=lambda result: self.statusBar().showMessage("执行结束"))

    def on_stop_requested(self) -> None:
        """Interrupt the currently running workflow / console command."""
        if not self._running:
            return
        self._log("WARN", "正在中断任务…")
        self.engine.cancel()
        self.statusBar().showMessage("已请求中断")

    def _steps_for_command(self, command: dict, params: dict) -> List[Dict[str, Any]]:
        """Turn a configured command into workflow steps.

        Supports: cmd (single) / steps / workflow_name / host-only, each with
        an optional ``confirm`` key (true or a message) for a popup prompt.
        """
        if command.get("workflow_name"):
            for wf in self.config.workflows:
                if wf.get("name") == command["workflow_name"]:
                    return list(wf.get("steps", wf.get("workflow", [])))
            self._log("WARN", f"找不到工作流：{command['workflow_name']}")
            return []
        steps = command.get("steps") or command.get("workflow")
        if isinstance(steps, list):
            return list(steps)
        step: Dict[str, Any] = {"name": command.get("name", "")}
        if command.get("cmd"):
            step.update({
                "cmd": command["cmd"],
                "shell": command.get("shell", True),
                "local": command.get("local", False),
                "host": command.get("host", None),
            })
        elif command.get("host"):
            step["host"] = command["host"]
        else:
            return []
        if command.get("confirm"):
            step["confirm"] = command["confirm"]
        return [step]

    @staticmethod
    def _parse_console_args(text: str) -> List[str]:
        """Split a console command into clean argv tokens (quotes removed)."""
        import shlex

        tokens = shlex.split(text, posix=False)
        cleaned: List[str] = []
        for tok in tokens:
            if len(tok) >= 2 and tok[0] == tok[-1] and tok[0] in ("'", '"'):
                tok = tok[1:-1]
            cleaned.append(tok)
        return cleaned

    def on_console_command(self, text: str) -> None:
        target = self.device_panel.current_device()
        if not target:
            self._log("WARN", "请先选择设备")
            return
        selector = self.adb.selector_label()

        stripped = text.strip()
        is_adb_command = stripped == "adb" or stripped.lower().startswith(("adb ", "adb.exe "))

        if is_adb_command:
            # Raw adb command (pull/push/install/...): strip the leading "adb"
            # and route through the same -s/-t device selector as everything else.
            args = self._parse_console_args(stripped)
            if args and args[0].lower() in ("adb", "adb.exe"):
                args = args[1:]
            # If the user supplied their own -s/-t, drop it and use current device.
            if len(args) >= 2 and args[0] in ("-s", "-t"):
                args = args[2:]
            shown = "adb " + selector + " " + target + " " + " ".join(args)
            self.console.write_line("INFO", shown)

            def task(log):
                result = self.adb.adb(args, target, on_line=lambda line: (
                    log("OUT", line), self.console.write_line("OUT", line)
                ))
                if result.code != 0:
                    log("WARN", f"退出码 {result.code}")
                return result.output
        else:
            # Plain shell command (legacy behavior): run through `adb shell`.
            self.console.write_line("INFO", f"adb {selector} {target} shell {text}")

            def task(log):
                result = self.adb.shell(text, target, on_line=lambda line: (
                    log("OUT", line), self.console.write_line("OUT", line)
                ))
                if result.code != 0:
                    log("WARN", f"退出码 {result.code}")
                return result.output

        self._run_async(task)

    # ------------------------------------------------------------------ menu actions
    def _open_config_dir(self) -> None:
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtCore import QUrl
        from core.paths import app_dir

        QDesktopServices.openUrl(QUrl.fromLocalFile(str(app_dir() / "config")))

    def _reload_config(self) -> None:
        self.config.reload()
        self.command_panel.reload_config()
        self.statusBar().showMessage("命令配置已重新加载")

    def _set_adb_path(self) -> None:
        from PySide6.QtWidgets import QFileDialog

        path, _ = QFileDialog.getOpenFileName(self, "选择 adb.exe", "", "adb (adb.exe)")
        if path:
            self.settings.set("adb_path", path)
            self.adb.set_adb_path(path)
            self.statusBar().showMessage(f"adb 路径已设置为 {path}")

    def _about(self) -> None:
        QMessageBox.information(
            self, "关于",
            f"{APP_NAME}\n\n配置驱动、模块化、支持插件的 Android ADB 桌面工具。\n"
            "Python + PySide6 + PyInstaller 单文件打包。",
        )


def run_app() -> int:
    import sys

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    window = MainWindow()
    window.show()
    return app.exec()
