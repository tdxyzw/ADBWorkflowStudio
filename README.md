# 🚀 ADB Workflow Studio

配置驱动、模块化、支持插件的 Windows 桌面版 Android ADB 工具。
Python + PySide6 开发，PyInstaller 打包为**单文件 exe**，目标电脑**无需 Python 环境**即可运行。

---

## 一、项目目录结构

```
ADBWorkflowStudio/
├─ main.py                      # 程序入口
├─ core/
│  ├─ paths.py                  # 路径/资源助手（兼容 PyInstaller one-file，配置自愈）
│  ├─ config_manager.py         # settings.json 读写（收藏功能已移除）
│  ├─ config_loader.py          # command_groups.yaml 加载器
│  ├─ command_executor.py       # 子进程执行 + 实时逐行输出 + 取消
│  ├─ adb_manager.py            # ADB 发现、-s/-t 设备选择、记忆、设备命令
│  ├─ variable_manager.py       # 变量存储与 {name} 占位符替换
│  ├─ condition_engine.py       # 条件判断（contains/regex/var_* 等）
│  ├─ workflow_engine.py        # 工作流引擎（命令链/变量/提取/条件/确认弹窗）
│  └─ plugin_manager.py         # 插件自动扫描加载
├─ ui/
│  ├─ theme.py                  # 深色主题 QSS
│  ├─ device_panel.py           # -s/-t 设备选择/刷新/重启/无线连接
│  ├─ command_panel.py          # 功能命令树 + 参数配置（左列）
│  ├─ output_panel.py           # 精简实时输出（右列上）
│  ├─ console_panel.py          # ADB Console（右列下）
│  └─ main_window.py            # VSCode 风格主窗口
├─ config/
│  ├─ command_groups.yaml       # ★ 所有命令/工作流都在这里配置
│  ├─ favorites.json            # 保留文件（UI 已移除收藏功能）
│  └─ settings.json             # 上次设备、设备模式、参数持久化
├─ plugins/                     # 插件目录（放入 .py 自动加载）
│  ├─ example_fastboot.py
│  └─ example_logcat.py
├─ logs/
├─ adb/                         # adb.exe + AdbWinApi.dll + AdbWinUsbApi.dll
├─ requirements.txt
├─ build.py / build.bat
└─ README.md
```

---

## 二、运行与打包

### 源码运行
```bash
pip install -r requirements.txt
python main.py
```

### 打包单文件 exe
```bash
python -m PyInstaller -F -w -n ADBWorkflowStudio --add-data "config;config" --add-data "adb;adb" --add-data "plugins;plugins" main.py
# 或双击 build.bat / 运行 python build.py
```
输出：`dist/ADBWorkflowStudio.exe`

> 目标电脑**无需安装** Python / pip / 环境变量，双击 exe 即可运行。

---

## 三、核心功能

1. **多设备管理**：启动自动 `adb devices -l`，下拉框切换；支持 **`-s 序列号`** 和 **`-t TransportID`** 两种 adb 设备选择方式（界面可切换并记忆），记忆上次选择（保存到 settings.json），重启恢复；支持刷新、ADB 重启、无线连接。
2. **命令组配置化**：所有功能从 `config/command_groups.yaml` 读取，新增功能只改 YAML，无需改代码。
3. **参数自动生成 + 持久化**：根据命令中的 `{占位符}` 自动生成输入框（引用工作流时也会扫描工作流步骤中的占位符），输入内容保存到 settings.json，重启仍在；一键“清除参数”。
4. **实时输出**：Workflow Output 只显示**一个主标题 + 命令输出 + 关键条件判断/校验结果**，不显示多余无效信息；彩色日志、自动滚动（可暂停）。
5. **ADB Console**：类似 `adb shell`，输入命令自动按当前 `-s`/`-t` 选择走对应设备执行；**也支持原始 adb 命令**（如 `adb pull <远程> <本地>`、`adb install app.apk`），自动剥离 `adb` 前缀并注入当前设备选择参数。
6. **双击执行**：**无需输入参数的功能命令，双击即可直接运行**（有参数的命令双击仅选中并生成输入框，需填好后点“执行”）。
7. **执行中断**：功能执行时可点 **“⏹ 中断”** 按钮随时终止当前工作流 / Console 命令；引擎会停止后续步骤、杀掉子进程，并在输出中显示“已取消”。
8. **工作流引擎**：命令链、变量传递、输出提取（regex）、条件判断、等待设备重启、**配置驱动的弹窗确认**。
9. **VSCode 风格布局**：左侧为“功能命令 + 参数配置”，右侧为“Workflow Output（上）+ ADB Console（下）”。

> 收藏栏与“示例工作流”菜单已从界面移除；示例以命令组中的 `workflow_name` 命令提供，仍可一键运行。

### 交互补充（最新三项）

- **双击执行**：在左侧“功能命令”树中，双击一个**不需要参数**的命令即可立即执行；需要参数的命令双击只会选中它并生成参数输入框。
- **中断执行**：任务运行中“▶ 执行”按钮变为“⏹ 中断”，点击后立即终止当前命令并停止后续步骤；Workflow Output 显示“已取消”，随后恢复可用。
- **Console 原始 adb 命令**：Console 既可输入 shell 命令（如 `pm list packages`），也可输入以 `adb ` 开头的完整命令（如 `adb pull /sdcard/a.txt D:\a.txt`）。程序会自动去掉 `adb` 前缀、使用当前 `-s`/`-t` 设备选择参数，避免与设备上命令混淆。

---

## 四、工作流配置语法

在 `command_groups.yaml` 的 `workflows:` 中定义，命令可通过 `workflow_name` 引用。

```yaml
workflows:
  - name: 示例1 PullAPK
    steps:
      - cmd: pm path {package}
      - extract:
          - regex: "package:(.*)"
            save_as: apk_path
      - cmd: adb pull {apk_path} {local_path}
        shell: false
```

### 步骤支持的键

| 键 | 说明 |
|---|---|
| `name` | 步骤显示名 |
| `cmd` | 命令（默认走 `adb shell`；`shell:false` 时为原始 adb 命令） |
| `shell` | `true`(默认)/`false` |
| `host` | 在 Windows 主机本机执行命令（见下方说明），可写 `host: true` 配合 `cmd`，或写 `host: <命令>` |
| `local` | `true` 在本机执行（`host` 的旧别名，向后兼容） |
| `extract` | `{regex, save_as, group, mode, required}`，可为列表 |
| `set_from_output` | `{var: regex}` 从上次输出提取 |
| `set` | `{var: value}` 赋值，value 可含 `{占位符}` |
| `if` / `then` / `else` | 条件分支，可嵌套步骤 |
| `wait_device` | 等待设备重启并启动完成 |
| `sleep` | 等待秒数 |
| `compare` | `{left, op, right, success, fail}`，op: `> < >= <= == != contains` |
| `continue_on_error` | 命令失败时继续 |
| **`confirm`** | **`true` 或提示字符串：执行该步骤前弹窗“是否继续执行下一条命令？”，取消则中断工作流（见下）** |

条件 `if` 支持：`contains` / `not_contains` / `equals` / `not_equals` / `regex` /
`var_exists` / `var_not_exists` / `var_contains` / `var_equals`。

---

## 五、示例工作流

- **示例1 Pull APK**：`pm path` → 正则提取路径 → `adb pull` → 保存到本地目录。
- **示例2 Remount 自动重启**：`adb remount` → 检测 `reboot required` → 重启 → 等待设备恢复 → 再次 remount。
- **示例3 Push 成功校验**：Push 前后 `ls -l` 比较时间戳，成功/失败提示。
- **示例4 Push 前自动备份**：检查 `_bak` 是否存在，不存在则 `cp` 备份，再 Push。
- **示例5 Push 后删除主机文件**：Push 成功后，在 Windows 主机删除源文件（见下）。

示例已作为命令组中的 `workflow_name` 命令提供（如“系统工具 → Remount 自动重启”、“文件工具 → Push 成功校验”、“主机工具 → Push后删除源文件”），在左侧命令树中点击即可运行。

### 🖥️ 在主机（Windows）执行命令

除了在手机上执行 adb 命令，也支持在**本机 Windows** 执行命令，例如 Push 成功后删掉主机上的源文件：

```yaml
workflows:
  - name: Push后删除源文件
    steps:
      - cmd: adb push {local_file} {remote_path}
        shell: false
      - host: del /q "{local_file}"     # 主机命令，仅在上一步成功后执行
```

`host` 的三种写法：
- `host: del /q "D:\APK\demo.apk"` —— 直接写命令字符串（推荐）
- `cmd: del /q "D:\APK\demo.apk"` + `host: true` —— `cmd` 当主机命令执行
- `local: true` + `cmd: ...` —— 旧写法，兼容早期版本

> 工作流默认“失败即中断”：Push 失败时后续的删除主机文件步骤**不会**执行，避免误删。
> 命令组里也能直接用：`host: del /q "{local_file}"`，`{占位符}` 会自动生成输入框。

### ❓ 弹窗确认（config-driven）

在任意步骤（或单条命令）上加 `confirm`，执行前会弹窗询问“是否继续执行下一条命令？”：

```yaml
groups:
  - name: 系统工具
    commands:
      - name: Reboot
        cmd: adb reboot
        shell: false
        confirm: 即将重启设备，是否继续执行？   # true 也可用默认提示

workflows:
  - name: 示例5 Push后删除主机文件
    steps:
      - cmd: adb push {local_file} {remote_path}
        shell: false
      - host: del /q "{local_file}"
        confirm: Push 已完成，是否继续删除主机源文件 {local_file}？
```

点击“否”会立即中断后续命令；`confirm` 字符串中的 `{占位符}` 会被变量值替换。

---

## 六、插件系统

在 `plugins/` 放入 `.py` 文件，定义 `Plugin` 类：

```python
class Plugin:
    def name(self):
        return "MyPlugin"
    def register(self, context):
        context["add_commands"]([{"name": "My Cmd", "cmd": "getprop"}])
        context["log"]("OK", "loaded")
```

启动时自动扫描加载，无需修改主代码。context 提供：`app / adb / executor / engine /
config / settings / log / add_commands`。

---

## 七、开发顺序（已全部实现）

ADB设备管理 → 命令组配置 → 参数自动生成 → 实时输出 → Workflow引擎 →
变量传递 → 条件判断 → Console → PyInstaller 单文件打包。
（收藏系统按最新 UI 需求已从界面移除，配置文件保留兼容。）
