"""Lightweight plugin loader.

A plugin module in plugins/ may define a `Plugin` class with:
    name()     -> str
    register() -> called at startup with (app_context)
Drop a .py file into plugins/ to add features without touching the app code.
"""
from __future__ import annotations

import importlib.util
import sys
import traceback
from pathlib import Path
from typing import Any, Dict, List

from .paths import app_dir


class PluginBase:
    def name(self) -> str:
        return self.__class__.__name__

    def register(self, context: Any) -> None:
        pass


class PluginManager:
    def __init__(self) -> None:
        self.plugins: Dict[str, Any] = {}
        self.errors: List[str] = []

    def scan(self, context: Any = None) -> None:
        """Scan the plugins directory and register every Plugin class found."""
        self.plugins.clear()
        self.errors.clear()
        folder = app_dir() / "plugins"
        if not folder.exists():
            return
        for file in sorted(folder.glob("*.py")):
            if file.name.startswith("_"):
                continue
            try:
                module = self._load_module(file)
                plugin_cls = getattr(module, "Plugin", None)
                if plugin_cls is None:
                    for attr in dir(module):
                        obj = getattr(module, attr)
                        if (isinstance(obj, type) and issubclass(obj, PluginBase)
                                and obj is not PluginBase):
                            plugin_cls = obj
                            break
                if plugin_cls is None:
                    continue
                plugin = plugin_cls()
                pname = plugin.name() if hasattr(plugin, "name") else file.stem
                if hasattr(plugin, "register"):
                    plugin.register(context)
                self.plugins[str(pname)] = plugin
            except Exception:
                self.errors.append(f"{file.name}: {traceback.format_exc(limit=2)}")

    @staticmethod
    def _load_module(file: Path):
        module_name = f"adbstudio_plugin_{file.stem}"
        spec = importlib.util.spec_from_file_location(module_name, str(file))
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load {file}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)
        return module
