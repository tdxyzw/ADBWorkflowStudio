"""Example plugin: Logcat helpers."""
from core.plugin_manager import PluginBase


class Plugin(PluginBase):
    def name(self) -> str:
        return "Logcat"

    def register(self, context) -> None:
        context["add_commands"]([
            {"name": "Clear Logcat", "cmd": "logcat -c"},
            {"name": "Logcat Crash Buffer", "cmd": "logcat -b crash -d -t 200"},
        ])
        context["log"]("OK", "插件已加载：Logcat")
