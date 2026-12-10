"""Workflow engine: command chains, variable passing, extraction, conditions and waits.

A step is a dict. Recognised keys (all optional except the action):

  name:            human readable label
  cmd:             command string. Runs through `adb shell` by default.
  shell:           true(default) -> adb shell <cmd>; false -> raw adb args <cmd>
  local:           true -> run on the host instead of the device (legacy alias)
  host:            true OR a command string -> run on the HOST (Windows) machine.
  extract:         {regex: "...", save_as: "var", group: 1, mode: search|findall}
  if / then / else: condition dict and nested step lists
  wait_device:     true -> wait for the device to reboot and finish booting
  sleep:           seconds to pause
  set:             {var: value} assign variables (values may contain {placeholders})
  set_from_output: {var: "regex"} shorthand extraction
  compare:         verify {left, op, right, success, fail}
  confirm:         true OR a message string -> ask the user "continue with the
                   next command?" before running this step. Declining aborts
                   the workflow. (config-driven confirmation popup)
  continue_on_error: true -> keep going even if the command fails

Log callback signature: on_log(level: str, message: str)
levels: TITLE, INFO, CMD, OUT, COND, OK, WARN, ERR, DONE
The output is intentionally concise: one main title, command output and the
key condition/verification results are reported; per-step chatter is suppressed.
"""
from __future__ import annotations

import re
import time
from typing import Any, Callable, Dict, List, Optional

from .adb_manager import ADBManager
from .condition_engine import ConditionEngine
from .variable_manager import VariableManager

LogFn = Callable[[str, str], None]
ConfirmFn = Callable[[str], bool]


class WorkflowEngine:
    def __init__(self, adb: ADBManager) -> None:
        self.adb = adb
        self.conditions = ConditionEngine()
        self.cancelled = False
        self._log: LogFn = lambda level, msg: None
        self._confirm: ConfirmFn = lambda message: True

    def cancel(self) -> None:
        self.cancelled = True
        self.adb.executor.cancel_all()

    def run(
        self,
        steps: List[Dict[str, Any]],
        variables: Optional[Dict[str, str]] = None,
        serial: Optional[str] = None,
        on_log: Optional[LogFn] = None,
        on_confirm: Optional[ConfirmFn] = None,
        title: str = "",
    ) -> Dict[str, Any]:
        """Execute a list of steps sequentially. Returns the final variable dict."""
        self.cancelled = False
        self._log = on_log or (lambda level, msg: None)
        self._confirm = on_confirm or (lambda message: True)
        vm = VariableManager(variables or {})
        # ONE main title line for the whole run (no per-step headers).
        self._log("TITLE", f"▶ {title}" if title else "▶ 工作流开始执行")
        ok = self._run_steps(steps, vm, serial, depth=0)
        self._log("DONE" if ok else "ERR", "✓ 执行完成" if ok else "✗ 执行中断")
        return vm.as_dict()

    # ------------------------------------------------------------------ internals
    def _ask_confirm(self, spec: Any, step: Dict[str, Any], vm: VariableManager) -> bool:
        if isinstance(spec, str) and spec.strip():
            message = vm.replace(spec)
        else:
            target = step.get("name") or step.get("cmd") or step.get("host") or step.get("adb") or "下一步"
            message = f"是否继续执行下一条命令？\n\n{vm.replace(str(target))}"
        return bool(self._confirm(message))

    def _run_steps(self, steps: List[Dict[str, Any]], vm: VariableManager,
                   serial: Optional[str], depth: int) -> bool:
        for raw in steps:
            if self.cancelled:
                self._log("WARN", "已取消")
                return False
            if not isinstance(raw, dict):
                continue
            step = raw
            name = step.get("name")

            # config-driven confirmation: ask before running this step.
            if step.get("confirm"):
                if not self._ask_confirm(step.get("confirm"), step, vm):
                    self._log("WARN", "用户取消，工作流已停止")
                    return False

            # conditional branch
            if "if" in step:
                cond_result = self.conditions.evaluate(step.get("if"), vm.get("_last_output"), vm.as_dict())
                branch = step.get("then") if cond_result else step.get("else")
                self._log("COND", f"条件判断：{'成立' if cond_result else '不成立'}")
                if branch:
                    if not self._run_steps(branch, vm, serial, depth + 1):
                        return False
                # a conditional step may also carry its own action - fall through

            # variable assignment (silent: not useful output)
            if isinstance(step.get("set"), dict):
                for key, value in step["set"].items():
                    vm.set(key, vm.replace(value))

            # sleep (silent)
            if step.get("sleep"):
                try:
                    secs = float(vm.replace(step["sleep"]))
                except (TypeError, ValueError):
                    secs = 0
                if secs > 0:
                    self._sleep(secs)

            # wait for device (silent unless it fails)
            if step.get("wait_device"):
                target = vm.replace(str(step["wait_device"])) if isinstance(step["wait_device"], str) else serial
                if not self.adb.wait_for_device(target, timeout=180):
                    self._log("WARN", "等待设备恢复超时，继续执行")

            # action: host(local) / shell / adb / cmd (produces fresh output)
            # `host` may be `true` (use `cmd`) or the command string itself.
            # `local` is the legacy alias for `host`.
            host_spec = step.get("host", None)
            is_host = bool(step.get("local")) or bool(host_spec) or host_spec == ""
            output = ""
            code = 0
            if is_host:
                output, code = self._run_local(step, vm)
            elif step.get("cmd") or step.get("adb"):
                output, code = self._run_device(step, vm, serial)
            elif step.get("extract") or step.get("compare") or step.get("set_from_output"):
                # extraction / verification-only step: operate on the previous output
                output, code = vm.get("_last_output"), int(vm.get("_last_code") or 0)
            else:
                continue

            vm.set("_last_output", output)
            vm.set("_last_code", code)

            # set_from_output shorthand extraction (operates on the output just produced)
            if isinstance(step.get("set_from_output"), dict):
                for key, regex in step["set_from_output"].items():
                    match = re.search(str(regex), output)
                    if match:
                        value = match.group(1) if match.groups() else match.group(0)
                        vm.set(key, str(value).strip())

            # extraction rules (silent: value is already visible in command output)
            extract = step.get("extract")
            if extract:
                rules = extract if isinstance(extract, list) else [extract]
                for rule in rules:
                    if not isinstance(rule, dict):
                        continue
                    pattern = str(rule.get("regex", rule.get("pattern", "")))
                    save_as = rule.get("save_as") or rule.get("var")
                    if not pattern or not save_as:
                        continue
                    mode = str(rule.get("mode", "search")).lower()
                    group = int(rule.get("group", 1))
                    value = self._extract(output, pattern, group, mode, vm)
                    if value is not None:
                        vm.set(save_as, value)
                    elif rule.get("required"):
                        self._log("ERR", f"无法提取变量 {save_as}（正则未匹配）")
                        return False

            # comparison / verification (key feedback -> logged by _compare)
            if isinstance(step.get("compare"), dict):
                if not self._compare(step["compare"], vm, output):
                    return False

            # failure handling - a cancelled command shows as a non-zero exit
            # code; report it as an interruption instead of a generic failure.
            if self.cancelled:
                self._log("WARN", "已取消")
                return False
            if code != 0 and not step.get("continue_on_error"):
                self._log("ERR", f"命令失败（退出码 {code}），工作流中断")
                return False

        return True

    def _run_device(self, step: Dict[str, Any], vm: VariableManager, serial: Optional[str]):
        raw = step.get("cmd") or step.get("adb")
        cmd = vm.replace(raw)
        shell = bool(step.get("shell", True))
        if "adb" not in step and raw.strip().lower().startswith("adb "):
            shell = False
        self._log("CMD", ("adb shell " if shell else "") + cmd)
        if shell:
            result = self.adb.shell(cmd, serial, on_line=lambda line: self._log("OUT", line))
        else:
            args_cmd = cmd[4:].strip() if cmd.strip().lower().startswith("adb ") else cmd
            result = self.adb.adb(args_cmd, serial, on_line=lambda line: self._log("OUT", line))
        return result.output, result.code

    def _run_local(self, step: Dict[str, Any], vm: VariableManager):
        host_spec = step.get("host")
        raw = None
        if isinstance(host_spec, str) and host_spec:
            raw = host_spec
        elif isinstance(step.get("local"), str) and step.get("local"):
            raw = step.get("local")
        if raw is None:
            raw = step.get("cmd")
        cmd = vm.replace(raw or "")
        self._log("CMD", cmd + "  (主机)")
        result = self.adb.executor.run(cmd, on_line=lambda line: self._log("OUT", line), shell=True)
        return result.output, result.code

    @staticmethod
    def _extract(output: str, pattern: str, group: int, mode: str, vm: VariableManager):
        try:
            if mode == "findall":
                matches = re.findall(pattern, output, re.MULTILINE)
                if not matches:
                    return None
                first = matches[0]
                if isinstance(first, tuple):
                    idx = min(group - 1, len(first) - 1) if group > 0 else 0
                    return str(first[idx]).strip()
                return str(first).strip()
            match = re.search(pattern, output, re.MULTILINE)
            if not match:
                return None
            idx = group if match.groups() else 0
            return str(match.group(idx)).strip()
        except re.error:
            return None

    def _compare(self, spec: Dict[str, Any], vm: VariableManager, output: str) -> bool:
        left = vm.replace(spec.get("left", ""))
        right = vm.replace(spec.get("right", ""))
        if spec.get("left") == "output":
            left = output
        op = str(spec.get("op", "=="))
        try:
            if op in (">", "<", ">=", "<="):
                lv, rv = float(left), float(right)
                ok = {">": lv > rv, "<": lv < rv, ">=": lv >= rv, "<=": lv <= rv}[op]
            elif op == "contains":
                ok = right in left
            elif op == "not_contains":
                ok = right not in left
            elif op in ("==", "=", "eq"):
                ok = left == right
            elif op in ("!=", "ne"):
                ok = left != right
            else:
                ok = left == right
        except (TypeError, ValueError):
            ok = False
        if ok:
            self._log("OK", str(spec.get("success", "校验通过")))
        else:
            self._log("ERR", str(spec.get("fail", f"校验失败: {left!r} {op} {right!r}")))
        return ok

    def _sleep(self, seconds: float) -> None:
        deadline = time.time() + seconds
        while time.time() < deadline and not self.cancelled:
            time.sleep(min(0.2, deadline - time.time()))
