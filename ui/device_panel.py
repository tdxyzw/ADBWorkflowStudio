"""Device panel: dropdown switching, -s/-t selection, refresh, memory, ADB restart, wireless."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox, QHBoxLayout, QInputDialog, QLabel, QPushButton, QVBoxLayout, QWidget,
)

from core.adb_manager import ADBManager


class DevicePanel(QWidget):
    deviceChanged = Signal(str)
    message = Signal(str, str)  # level, text

    def __init__(self, adb: ADBManager, settings) -> None:
        super().__init__()
        self.adb = adb
        self.settings = settings
        self._updating = False
        # device id currently shown in the combo (serial or transport id)
        self._current_ids: list[str] = []
        self._build_ui()
        self._restore_mode()

    def _build_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(10)

        lbl = QLabel("📱 当前设备:")
        lbl.setObjectName("dim")
        layout.addWidget(lbl)

        # -s / -t selector
        self.combo_mode = QComboBox()
        self.combo_mode.addItems(["-s 序列号", "-t TransportID"])
        self.combo_mode.setToolTip("选择 adb 全局设备参数：-s 按序列号 / -t 按 transport id")
        self.combo_mode.currentIndexChanged.connect(self._on_mode_changed)
        layout.addWidget(self.combo_mode)

        self.combo = QComboBox()
        self.combo.setMinimumWidth(220)
        self.combo.currentTextChanged.connect(self._on_combo_changed)
        layout.addWidget(self.combo, 1)

        self.btn_refresh = QPushButton("🔄 刷新")
        self.btn_refresh.clicked.connect(self.refresh)
        layout.addWidget(self.btn_refresh)

        self.btn_restart = QPushButton("♻️ ADB重启")
        self.btn_restart.clicked.connect(self.restart_adb)
        layout.addWidget(self.btn_restart)

        self.btn_wireless = QPushButton("📶 无线连接")
        self.btn_wireless.clicked.connect(self.connect_wireless)
        layout.addWidget(self.btn_wireless)

        self.lbl_status = QLabel("未检测到设备")
        self.lbl_status.setObjectName("dim")
        layout.addWidget(self.lbl_status)

    # ------------------------------------------------------------------ mode
    def _restore_mode(self) -> None:
        mode = str(self.settings.get("device_mode", "serial") or "serial")
        self.adb.set_device_mode(mode)
        self._updating = True
        self.combo_mode.setCurrentIndex(1 if mode == "transport" else 0)
        self._updating = False

    def _on_mode_changed(self, index: int) -> None:
        if self._updating:
            return
        mode = "transport" if index == 1 else "serial"
        self.adb.set_device_mode(mode)
        self.settings.set("device_mode", mode, save=True)
        self.message.emit("INFO", f"设备选择方式切换为 adb {self.adb.selector_label()}")
        self.refresh()

    # ------------------------------------------------------------------ api
    def refresh(self) -> list[str]:
        devices = self.adb.list_devices_detailed() or [
            {"serial": s, "transport_id": "", "model": ""} for s in self.adb.list_devices()
        ]
        previous_id = self.combo.currentText().strip()
        remembered = str(
            self.settings.get("last_device_id", "") or self.settings.get("last_device", "") or ""
        )
        transport = self.adb.device_mode == "transport"

        def identifier(d: dict) -> str:
            return (d.get("transport_id") or d.get("serial", "")) if transport else d.get("serial", "")

        def label(d: dict) -> str:
            ident = identifier(d)
            if not ident:
                return ""
            parts = [ident]
            if transport and d.get("serial") and d.get("serial") != ident:
                parts.append(f"({d['serial']})")
            elif not transport and d.get("model"):
                parts.append(f"[{d['model']}]")
            if transport and d.get("model"):
                parts.append(f"[{d['model']}]")
            return " ".join(parts)

        self._updating = True
        self.combo.clear()
        self._current_ids = []
        for d in devices:
            ident = identifier(d)
            if not ident:
                continue
            self.combo.addItem(label(d))
            self._current_ids.append(ident)

        if self._current_ids:
            target = remembered if remembered in self._current_ids else (
                previous_id if previous_id in self._current_ids else self._current_ids[0]
            )
            idx = self._current_ids.index(target)
            self.combo.setCurrentIndex(idx)
            self.lbl_status.setText(f"已连接 {len(self._current_ids)} 台设备")
        else:
            self.lbl_status.setText("未检测到设备")
        self._updating = False
        self.settings.set("last_device_id", self.current_device(), save=True)
        self.settings.set("last_device", self.current_serial(), save=True)
        self.adb.last_device = self.current_device()
        self.message.emit("INFO", f"设备列表已刷新：{len(self._current_ids)} 台")
        return self.adb.devices

    def _selected_index(self) -> int:
        return self.combo.currentIndex()

    def current_device(self) -> str:
        """Return the active adb target id (serial for -s, transport id for -t)."""
        idx = self._selected_index()
        if 0 <= idx < len(self._current_ids):
            return self._current_ids[idx]
        return ""

    def current_serial(self) -> str:
        """Always return the device serial, regardless of -s/-t mode."""
        idx = self._selected_index()
        if 0 <= idx < len(self.adb.devices_detailed):
            return self.adb.devices_detailed[idx].get("serial", "")
        text = self.combo.currentText().strip()
        return text.split()[0] if text else ""

    def _on_combo_changed(self, text: str) -> None:
        if self._updating or not text:
            return
        target = self.current_device()
        self.adb.last_device = target
        self.settings.set("last_device_id", target, save=False)
        self.settings.set("last_device", self.current_serial(), save=True)
        self.deviceChanged.emit(target)

    def restore_selection(self) -> None:
        self._restore_mode()
        self.refresh()

    def restart_adb(self) -> None:
        self.message.emit("INFO", "正在重启 ADB 服务…")
        try:
            self.adb.kill_server()
            self.adb.start_server()
            self.message.emit("OK", "ADB 服务已重启")
            self.refresh()
        except Exception as exc:  # pragma: no cover
            self.message.emit("ERR", f"ADB 重启失败：{exc}")

    def connect_wireless(self) -> None:
        text, ok = QInputDialog.getText(
            self, "无线连接", "输入设备地址和端口（例如 192.168.1.50:5555）:"
        )
        if not ok or not text.strip():
            return
        self.message.emit("INFO", f"正在连接 {text.strip()} …")
        try:
            result = self.adb.connect_wireless(text.strip())
            lines = result.output.strip() or "连接命令已发送"
            self.message.emit("OK" if "connected" in lines.lower() else "WARN", lines)
            self.refresh()
        except Exception as exc:  # pragma: no cover
            self.message.emit("ERR", f"连接失败：{exc}")
