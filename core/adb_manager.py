"""ADB discovery, device listing, selection memory and device commands.

Device selection supports BOTH global adb flags:
  -s <serial>        select by device serial (default)
  -t <transport_id>  select by transport id (from `adb devices -l`)

The active mode lives in ``self.device_mode`` and is consulted by ``base()``
so every adb command (shell / raw adb / wait / console) uses the same selector.
"""
from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Callable, List, Optional

from .command_executor import CommandExecutor, CommandResult
from .paths import adb_dir


class ADBManager:
    def __init__(self, executor: Optional[CommandExecutor] = None, adb_path: str = "") -> None:
        self.executor = executor or CommandExecutor()
        self._adb_path = adb_path or self._detect_adb()
        self.last_device: str = ""
        self.device_mode: str = "serial"   # "serial" (-s) or "transport" (-t)
        self.devices: List[str] = []
        self.devices_detailed: List[dict] = []

    def _detect_adb(self) -> str:
        """Prefer bundled adb, then PATH."""
        bundled = adb_dir() / ("adb.exe" if os.name == "nt" else "adb")
        if bundled.exists():
            return str(bundled)
        from shutil import which

        found = which("adb.exe" if os.name == "nt" else "adb")
        return found or ("adb.exe" if os.name == "nt" else "adb")

    @property
    def adb_path(self) -> str:
        return self._adb_path

    def set_adb_path(self, path: str) -> None:
        if path:
            self._adb_path = path

    def set_device_mode(self, mode: str) -> None:
        if mode in ("serial", "transport"):
            self.device_mode = mode

    def base(self, serial: Optional[str] = None) -> List[str]:
        """Global adb options: -s <serial> or -t <transport_id>."""
        cmd = [self._adb_path]
        target = serial if serial else self.last_device
        if target:
            if self.device_mode == "transport":
                cmd += ["-t", str(target)]
            else:
                cmd += ["-s", str(target)]
        return cmd

    # ------------------------------------------------------------------ server
    def start_server(self, on_line: Optional[Callable[[str], None]] = None) -> CommandResult:
        return self.executor.run([self._adb_path, "start-server"], on_line=on_line)

    def kill_server(self, on_line: Optional[Callable[[str], None]] = None) -> CommandResult:
        return self.executor.run([self._adb_path, "kill-server"], on_line=on_line)

    def reboot_server(self, on_line: Optional[Callable[[str], None]] = None) -> CommandResult:
        return self.executor.run([self._adb_path, "reboot-server"], on_line=on_line)

    # ------------------------------------------------------------------ devices
    def list_devices_detailed(self) -> List[dict]:
        """Parse `adb devices -l` into [{serial, transport_id, model}] entries."""
        try:
            result = self.executor.run([self._adb_path, "devices", "-l"], timeout=20)
            devices: List[dict] = []
            for line in result.output.splitlines():
                parts = line.split()
                if len(parts) < 2 or parts[1] != "device":
                    continue
                entry = {"serial": parts[0], "transport_id": "", "model": ""}
                for token in parts[2:]:
                    if token.startswith("transport_id:"):
                        entry["transport_id"] = token.split(":", 1)[1]
                    elif token.startswith("model:"):
                        entry["model"] = token.split(":", 1)[1].replace("_", " ")
                devices.append(entry)
            self.devices_detailed = devices
            self.devices = [d["serial"] for d in devices]
            return devices
        except Exception:
            return []

    def list_devices(self) -> List[str]:
        """Parse `adb devices` into a list of online serials (backward compatible)."""
        try:
            result = self.executor.run([self._adb_path, "devices"], timeout=20)
            serials: List[str] = []
            for line in result.output.splitlines():
                line = line.strip()
                if not line or line.lower().startswith("list of devices"):
                    continue
                parts = line.split()
                if len(parts) >= 2 and parts[1] == "device":
                    serials.append(parts[0])
            self.devices = serials
            if not self.devices_detailed:
                self.devices_detailed = [{"serial": s, "transport_id": "", "model": ""} for s in serials]
            return serials
        except Exception:
            return []

    def selector_label(self) -> str:
        return "-t" if self.device_mode == "transport" else "-s"

    def _target_online(self, target: str) -> bool:
        if self.device_mode == "transport":
            return any(d.get("transport_id") == target for d in self.list_devices_detailed())
        return target in self.list_devices()

    # ------------------------------------------------------------------ operations
    def is_boot_completed(self, serial: Optional[str] = None, timeout: float = 15) -> bool:
        try:
            result = self.shell("getprop sys.boot_completed", serial, timeout=timeout)
            return "1" in result.output.strip().splitlines()[-1:]
        except Exception:
            return False

    def wait_for_device(self, serial: Optional[str], timeout: float = 120,
                        on_line: Optional[Callable[[str], None]] = None) -> bool:
        """Block until the device is back online and boot completed."""
        deadline = time.time() + timeout
        cmd = self.base(serial) + ["wait-for-device"]
        try:
            self.executor.run(cmd, timeout=timeout, on_line=on_line)
        except Exception:
            pass
        while time.time() < deadline:
            if serial and self._target_online(serial) and self.is_boot_completed(serial):
                return True
            time.sleep(2)
        return False

    def shell(self, command: str, serial: Optional[str] = None,
              timeout: Optional[float] = None,
              on_line: Optional[Callable[[str], None]] = None) -> CommandResult:
        return self.executor.run(self.base(serial) + ["shell", command],
                                 on_line=on_line, timeout=timeout)

    def adb(self, args: str | List[str], serial: Optional[str] = None,
            timeout: Optional[float] = None,
            on_line: Optional[Callable[[str], None]] = None) -> CommandResult:
        """Run a raw adb command; args may be a string that is split safely."""
        if isinstance(args, str):
            args = self.executor._split(args)
        return self.executor.run(self.base(serial) + list(args),
                                 on_line=on_line, timeout=timeout)

    def connect_wireless(self, host_port: str, on_line: Optional[Callable[[str], None]] = None) -> CommandResult:
        return self.executor.run([self._adb_path, "connect", host_port], on_line=on_line)
