"""Configuration loader for command groups and workflows (YAML, no code changes needed)."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

import yaml

from .paths import config_path


class ConfigLoader:
    def __init__(self, path: str | Path | None = None) -> None:
        self.path: Path = Path(path) if path else config_path("command_groups.yaml")
        self.groups: List[Dict[str, Any]] = []
        self.workflows: List[Dict[str, Any]] = []
        self.load()

    def load(self) -> None:
        try:
            with self.path.open("r", encoding="utf-8") as fh:
                data = yaml.safe_load(fh) or {}
        except Exception:
            data = {}
        groups = data.get("groups", []) or []
        workflows = data.get("workflows", []) or []
        self.groups = [g for g in groups if isinstance(g, dict)]
        self.workflows = [w for w in workflows if isinstance(w, dict)]

    def reload(self) -> None:
        self.load()

    def all_commands(self) -> List[Dict[str, Any]]:
        """Flatten every command with its group name attached."""
        out: List[Dict[str, Any]] = []
        for group in self.groups:
            gname = str(group.get("name", "未命名"))
            for cmd in group.get("commands", []) or []:
                if not isinstance(cmd, dict):
                    continue
                item = dict(cmd)
                item.setdefault("group", gname)
                out.append(item)
        return out

    def grouped_commands(self) -> Dict[str, List[Dict[str, Any]]]:
        result: Dict[str, List[Dict[str, Any]]] = {}
        for group in self.groups:
            gname = str(group.get("name", "未命名"))
            result[gname] = [c for c in (group.get("commands") or []) if isinstance(c, dict)]
        return result

    def params_for(self, command: Dict[str, Any]) -> List[str]:
        """Return the parameter names used by a command.

        Explicit `params:` wins; otherwise scan {placeholders} in the command
        and, when it references a named workflow, in that workflow's steps too.
        """
        explicit = command.get("params")
        if explicit:
            return [str(p) for p in explicit]
        found: List[str] = []
        texts = [self._collect_text(command)]
        wf_name = command.get("workflow_name")
        if wf_name:
            for wf in self.workflows:
                if wf.get("name") == wf_name:
                    texts.append(self._collect_text(wf.get("steps", wf.get("workflow", []))))
                    break
        text = " ".join(texts)
        import re

        for name in re.findall(r"\{([A-Za-z_][A-Za-z0-9_]*)\}", text):
            if name not in found:
                found.append(name)
        return found

    @staticmethod
    def _collect_text(node: Any) -> str:
        parts: List[str] = []
        if isinstance(node, str):
            parts.append(node)
        elif isinstance(node, dict):
            # `host` may hold a command string with {placeholders}
            for key, value in node.items():
                if key not in ("extract", "if", "then", "else"):
                    parts.append(ConfigLoader._collect_text(value))
        elif isinstance(node, list):
            for item in node:
                parts.append(ConfigLoader._collect_text(item))
        return " ".join(parts)
