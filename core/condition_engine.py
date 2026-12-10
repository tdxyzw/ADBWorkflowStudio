"""Evaluate step conditions against the previous step's output and variables."""
from __future__ import annotations

import re
from typing import Any, Dict


class ConditionEngine:
    """Supported condition keys (combined with AND when several are present):

    contains / not_contains : substring of the last output
    equals / not_equals     : exact (stripped) match of the last output
    regex                   : regular expression search in the last output
    var_exists / var_not_exists : variable name presence
    var_contains            : {name: substring} - variable contains substring
    var_equals              : {name: value} - variable equals value
    """

    def evaluate(self, condition: Any, last_output: str, variables: Dict[str, str]) -> bool:
        if not condition:
            return True
        if isinstance(condition, bool):
            return condition
        if isinstance(condition, str):
            return condition.strip().lower() in ("true", "1", "yes", "ok")
        if not isinstance(condition, dict):
            return bool(condition)

        out = last_output or ""
        stripped = out.strip()
        results: list[bool] = []

        if "contains" in condition:
            results.append(str(condition["contains"]) in out)
        if "not_contains" in condition:
            results.append(str(condition["not_contains"]) not in out)
        if "equals" in condition:
            results.append(stripped == str(condition["equals"]).strip())
        if "not_equals" in condition:
            results.append(stripped != str(condition["not_equals"]).strip())
        if "regex" in condition:
            try:
                results.append(re.search(str(condition["regex"]), out, re.MULTILINE) is not None)
            except re.error:
                results.append(False)
        if "var_exists" in condition:
            results.append(str(condition["var_exists"]) in variables)
        if "var_not_exists" in condition:
            results.append(str(condition["var_not_exists"]) not in variables)
        if "var_contains" in condition:
            spec = condition["var_contains"]
            if isinstance(spec, dict):
                for name, needle in spec.items():
                    results.append(str(needle) in variables.get(str(name), ""))
        if "var_equals" in condition:
            spec = condition["var_equals"]
            if isinstance(spec, dict):
                for name, expected in spec.items():
                    results.append(variables.get(str(name), "") == str(expected))

        return all(results) if results else True
