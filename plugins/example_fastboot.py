"""Example plugin: Fastboot tools.

Drop a .py file with a Plugin class into plugins/ to extend the app
without changing any application code.
"""
from core.plugin_manager import PluginBase


class Plugin(PluginBase):
    def name(self) -> str:
        return "Fastboot"

    def register(self, context) -> None:
        context["add_commands"]([
            {"name": "Fastboot Devices", "cmd": "fastboot devices", "shell": False, "local": True},
            {"name": "Fastboot Reboot", "cmd": "fastboot reboot", "shell": False, "local": True},
            {"name": "Fastboot Flash Recovery", "cmd": "fastboot flash recovery {local_file}", "shell": False},
        ])
        context["log"]("OK", "插件已加载：Fastboot")
