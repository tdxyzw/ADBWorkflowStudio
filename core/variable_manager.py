"""Variable storage and {name} placeholder substitution shared by the engine."""
from __future__ import annotations

import re
from typing import Any, Dict, Mapping

_PLACEHOLDER = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")


class VariableManager:
    def __init__(self, initial: Mapping[str, Any] | None = None) -> None:
        self._vars: Dict[str, str] = {}
        if initial:
            for key, value in initial.items():
                self.set(key, value)

    def set(self, name: str, value: Any) -> None:
        self._vars[str(name)] = "" if value is None else str(value)

    def get(self, name: str, default: str = "") -> str:
        return self._vars.get(str(name), default)

    def has(self, name: str) -> bool:
        return str(name) in self._vars

    def update(self, values: Mapping[str, Any]) -> None:
        for key, value in values.items():
            self.set(key, value)

    def as_dict(self) -> Dict[str, str]:
        return dict(self._vars)

    def replace(self, text: Any) -> str:
        """Replace every {name} with its value; unknown names are left intact."""
        if text is None:
            return ""
        s = str(text)

        def _sub(match: re.Match) -> str:
            key = match.group(1)
            return self._vars.get(key, match.group(0))

        # a couple of passes allow one variable to reference another
        for _ in range(3):
            new = _PLACEHOLDER.sub(_sub, s)
            if new == s:
                break
            s = new
        return s

    def missing(self, text: Any) -> list[str]:
        """Names referenced in text that have no value yet."""
        return [n for n in _PLACEHOLDER.findall(str(text or "")) if not self.has(n)]
