"""Path and resource helpers that work both in source and in a PyInstaller one-file build."""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

APP_NAME = "ADB Workflow Studio"
EXE_NAME = "ADBWorkflowStudio.exe"


def is_frozen() -> bool:
    """True when running inside a PyInstaller bundle."""
    return bool(getattr(sys, "frozen", False))


def source_root() -> Path:
    """Project root when running from source."""
    return Path(__file__).resolve().parent.parent


def bundle_dir() -> Path:
    """Directory PyInstaller extracted the one-file archive to (_MEIPASS)."""
    return Path(getattr(sys, "_MEIPASS", source_root()))


def app_dir() -> Path:
    """Persistent directory next to the executable (or the project root in dev).

    Any file the user can change (settings, favorites, logs, custom config)
    lives here so it survives restarts and is not lost when _MEI* is cleaned.
    """
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return source_root()


def resource_path(relative: str) -> Path:
    """Return the first existing path for a bundled resource.

    Order: user override next to the exe -> bundled copy -> source copy.
    """
    candidates = [app_dir() / relative, bundle_dir() / relative, source_root() / relative]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[-1]


def user_config_path(name: str) -> Path:
    """Writable path for a user config file (config/<name>)."""
    p = app_dir() / "config" / name
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def default_config_path(name: str) -> Path:
    """Read-only (bundled) default config shipped with the app."""
    return bundle_dir() / "config" / name


def config_path(name: str) -> Path:
    """Resolve a config file: prefer the user copy, fall back to the bundled default."""
    user = user_config_path(name)
    if user.exists():
        return user
    default = default_config_path(name)
    if default.exists():
        return default
    return user


def adb_dir() -> Path:
    """Folder containing adb.exe and its DLLs."""
    return resource_path("adb")


# Bundled default files copied into the writable app directory on first run
# (or again if the user deletes them).  Keeps the app self-healing after a
# config/ folder is removed.
DEFAULT_FILES = (
    "config/command_groups.yaml",
    "config/favorites.json",
    "config/settings.json",
    "plugins/example_fastboot.py",
    "plugins/example_logcat.py",
)


def seed_defaults(force: bool = False) -> None:
    """Copy missing default config/plugin files from the bundle to app_dir().

    Existing user files are never overwritten unless force=True, so personal
    settings, favorites and custom commands survive a restart.  A deleted
    config/ (or plugin) file is recreated from the packaged default.
    """
    for rel in DEFAULT_FILES:
        dst = app_dir() / rel
        if dst.exists() and not force:
            continue
        # Find a bundled/source copy to seed from.
        src = bundle_dir() / rel
        if not src.exists():
            src = source_root() / rel
        if not src.exists() or src.resolve() == dst.resolve():
            continue
        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        except OSError:
            pass


def ensure_runtime_dirs() -> None:
    """Create directories the application writes to and seed default files."""
    for rel in ("config", "plugins", "logs"):
        try:
            (app_dir() / rel).mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
    seed_defaults()
