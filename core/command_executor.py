"""Low level, non-blocking-ish subprocess runner with live line callbacks."""
from __future__ import annotations

import os
import subprocess
import threading
from typing import Callable, List, Optional, Tuple

# Hide the console window on Windows for every child process.
_CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


class CommandResult:
    def __init__(self, code: int = 0, output: str = "") -> None:
        self.code = code
        self.output = output

    @property
    def ok(self) -> bool:
        return self.code == 0

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"CommandResult(code={self.code}, output={self.output[:60]!r})"


class CommandExecutor:
    """Run commands, stream stdout/stderr line by line, support cancellation."""

    def __init__(self) -> None:
        self._processes: List[subprocess.Popen] = []
        self._lock = threading.Lock()

    def run(
        self,
        command: str | List[str],
        on_line: Optional[Callable[[str], None]] = None,
        timeout: Optional[float] = None,
        shell: bool = False,
        cwd: Optional[str] = None,
    ) -> CommandResult:
        """Run a command and return its result.

        on_line is called for each decoded line (stdout + stderr) as it arrives.
        timeout raises subprocess.TimeoutExpired (the process is killed first).
        """
        if isinstance(command, str) and not shell:
            command = self._split(command)
        proc = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            shell=shell,
            cwd=cwd,
            creationflags=_CREATE_NO_WINDOW,
            bufsize=1,
        )
        with self._lock:
            self._processes.append(proc)
        lines: List[str] = []
        try:
            assert proc.stdout is not None
            for raw in iter(proc.stdout.readline, b""):
                try:
                    line = raw.decode("utf-8", "replace")
                except Exception:
                    line = str(raw)
                line = line.rstrip("\r\n")
                lines.append(line)
                if on_line:
                    on_line(line)
            proc.wait(timeout=timeout)
            code = proc.returncode if proc.returncode is not None else 0
        except subprocess.TimeoutExpired:
            self._terminate(proc)
            raise
        except Exception:
            self._terminate(proc)
            raise
        finally:
            with self._lock:
                if proc in self._processes:
                    self._processes.remove(proc)
        return CommandResult(code, "\n".join(lines))

    def cancel_all(self) -> None:
        with self._lock:
            procs = list(self._processes)
        for proc in procs:
            self._terminate(proc)

    @staticmethod
    def _terminate(proc: subprocess.Popen) -> None:
        try:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill()
        except OSError:
            pass

    @staticmethod
    def _split(command: str) -> List[str]:
        try:
            import shlex

            return shlex.split(command, posix=False)
        except Exception:
            return command.split()
