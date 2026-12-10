"""Small JSON store helpers with safe defaults and atomic-ish writes."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from .paths import config_path, user_config_path


def load_json(path: Path, default: Any) -> Any:
    try:
        if path.exists():
            with path.open("r", encoding="utf-8") as fh:
                return json.load(fh)
    except (OSError, ValueError):
        pass
    return default


def save_json(path: Path, data: Any) -> bool:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        with tmp.open("w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
        tmp.replace(path)
        return True
    except OSError:
        return False


class SettingsStore:
    """settings.json: last device, persisted params, window state, adb path."""

    DEFAULTS: Dict[str, Any] = {
        "last_device": "",
        "params": {},
        "adb_path": "",
        "geometry": "",
        "console_history": [],
        "auto_refresh_ms": 0,
    }

    def __init__(self) -> None:
        self.path = config_path("settings.json")
        data = load_json(self.path, {})
        self.data = {**self.DEFAULTS, **(data if isinstance(data, dict) else {})}

    def get(self, key: str, default: Any = None) -> Any:
        return self.data.get(key, default)

    def set(self, key: str, value: Any, save: bool = True) -> None:
        self.data[key] = value
        if save:
            self.save()

    def save(self) -> None:
        save_json(user_config_path("settings.json"), self.data)

    # convenience for persisted params
    def get_param(self, name: str, default: str = "") -> str:
        return str(self.data.get("params", {}).get(name, default))

    def set_param(self, name: str, value: str, save: bool = True) -> None:
        self.data.setdefault("params", {})[name] = value
        if save:
            self.save()

    def clear_params(self, save: bool = True) -> None:
        self.data["params"] = {}
        if save:
            self.save()


class FavoritesStore:
    """favorites.json: list of command ids (group + command name)."""

    def __init__(self) -> None:
        self.path = config_path("favorites.json")
        data = load_json(self.path, {})
        items = data.get("favorites", []) if isinstance(data, dict) else []
        self.favorites = [str(x) for x in items]

    @staticmethod
    def make_id(group: str, name: str) -> str:
        return f"{group}::{name}"

    def is_favorite(self, key: str) -> bool:
        return key in self.favorites

    def add(self, key: str) -> None:
        if key and key not in self.favorites:
            self.favorites.append(key)
            self.save()

    def remove(self, key: str) -> None:
        if key in self.favorites:
            self.favorites.remove(key)
            self.save()

    def toggle(self, key: str) -> bool:
        if self.is_favorite(key):
            self.remove(key)
            return False
        self.add(key)
        return True

    def save(self) -> None:
        save_json(user_config_path("favorites.json"), {"favorites": self.favorites})
