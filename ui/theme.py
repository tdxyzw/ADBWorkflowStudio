"""Central dark theme (QSS) and shared color palette for the modern UI."""
from __future__ import annotations

# Palette inspired by the reference design: near-black background, blue accents.
BG_DEEP = "#0d1117"
BG_PANEL = "#161b22"
BG_CARD = "#1c2330"
BG_HOVER = "#232c3b"
BG_INPUT = "#0f141c"
BORDER = "#2b3444"
TEXT = "#e6edf3"
TEXT_DIM = "#8b98a9"
ACCENT = "#2f81f7"
ACCENT_HOVER = "#4c9aff"
GREEN = "#3fb950"
YELLOW = "#d29922"
RED = "#f85149"
PURPLE = "#a371f7"

STYLESHEET = f"""
* {{
    font-family: "Segoe UI", "Microsoft YaHei", "PingFang SC", sans-serif;
    font-size: 13px;
    color: {TEXT};
}}
QWidget {{ background: {BG_DEEP}; }}
QMainWindow, QDialog {{ background: {BG_DEEP}; }}

/* Top title bar */
#titleBar {{ background: {BG_PANEL}; border-bottom: 1px solid {BORDER}; }}
#appTitle {{ font-size: 17px; font-weight: 700; color: {TEXT}; }}
#appTitle .icon, QLabel#appIcon {{ color: {ACCENT}; }}

/* Section headers */
QGroupBox {{
    background: {BG_PANEL};
    border: 1px solid {BORDER};
    border-radius: 8px;
    margin-top: 10px;
    padding-top: 8px;
    font-weight: 600;
}}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 4px; color: {TEXT}; }}

QLabel {{ color: {TEXT}; }}
QLabel[dim="true"] {{ color: {TEXT_DIM}; }}

/* Buttons */
QPushButton {{
    background: {BG_CARD};
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 7px 14px;
}}
QPushButton:hover {{ background: {BG_HOVER}; border-color: {ACCENT}; }}
QPushButton:pressed {{ background: {ACCENT}; color: #ffffff; }}
QPushButton:disabled {{ color: {TEXT_DIM}; border-color: {BORDER}; background: {BG_PANEL}; }}
QPushButton[primary="true"] {{
    background: {ACCENT}; color: #ffffff; border: 1px solid {ACCENT}; font-weight: 600;
}}
QPushButton[primary="true"]:hover {{ background: {ACCENT_HOVER}; }}
QPushButton[danger="true"] {{ background: transparent; color: {RED}; border-color: {RED}; }}
QPushButton[star="true"] {{ color: {YELLOW}; }}

/* Inputs */
QLineEdit, QTextEdit, QPlainTextEdit, QComboBox {{
    background: {BG_INPUT};
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 6px 8px;
    selection-background-color: {ACCENT};
}}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{
    border-color: {ACCENT};
}}
QComboBox {{ padding: 6px 8px; }}
QComboBox::drop-down {{ border: none; }}
QComboBox QAbstractItemView {{
    background: {BG_CARD}; color: {TEXT};
    selection-background-color: {ACCENT};
    border: 1px solid {BORDER};
}}

/* Lists */
QListWidget, QTreeWidget, QTableWidget {{
    background: {BG_INPUT};
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 4px;
}}
QListWidget::item, QTreeWidget::item {{
    padding: 8px 10px;
    border-radius: 6px;
    margin: 2px 0;
}}
QListWidget::item:hover, QTreeWidget::item:hover {{ background: {BG_HOVER}; }}
QListWidget::item:selected, QTreeWidget::item:selected {{
    background: {ACCENT}; color: #ffffff;
}}
QTreeWidget::item:selected {{ background: {ACCENT}; }}

/* Scrollbars */
QScrollBar:vertical {{
    background: {BG_PANEL}; width: 10px; border-radius: 5px; margin: 0;
}}
QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 5px; min-height: 24px; }}
QScrollBar::handle:vertical:hover {{ background: {TEXT_DIM}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{
    background: {BG_PANEL}; height: 10px; border-radius: 5px;
}}
QScrollBar::handle:horizontal {{ background: {BORDER}; border-radius: 5px; min-width: 24px; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}

/* Console / output */
#outputView, #consoleView {{
    background: {BG_DEEP};
    border: 1px solid {BORDER};
    border-radius: 8px;
    font-family: "Consolas", "Cascadia Mono", "Courier New", monospace;
    font-size: 12px;
    padding: 8px;
}}

/* Status bar */
QStatusBar {{ background: {BG_PANEL}; color: {TEXT_DIM}; border-top: 1px solid {BORDER}; }}
QStatusBar QLabel {{ color: {TEXT_DIM}; }}

/* Tool buttons / tabs */
QToolButton {{ background: transparent; color: {TEXT}; border: none; padding: 6px; border-radius: 6px; }}
QToolButton:hover {{ background: {BG_HOVER}; }}
QTabWidget::pane {{ border: 1px solid {BORDER}; border-radius: 8px; }}
QTabBar::tab {{ background: {BG_PANEL}; color: {TEXT_DIM}; padding: 8px 16px; border-radius: 6px; }}
QTabBar::tab:selected {{ background: {ACCENT}; color: #ffffff; }}

/* Splitter */
QSplitter::handle {{ background: {BORDER}; }}
QSplitter::handle:horizontal {{ width: 3px; }}
QSplitter::handle:vertical {{ height: 3px; }}

/* Checkbox */
QCheckBox {{ color: {TEXT}; spacing: 6px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid {BORDER}; border-radius: 4px; background: {BG_INPUT}; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}
"""


def level_color(level: str) -> str:
    return {
        "TITLE": ACCENT_HOVER,  # single main title of a workflow run
        "INFO": TEXT_DIM,
        "CMD": ACCENT,
        "OUT": TEXT_DIM,        # command output: readable but not dominant
        "COND": PURPLE,         # key condition decision
        "OK": GREEN,
        "WARN": YELLOW,
        "ERR": RED,
        "DONE": GREEN,
    }.get(str(level).upper(), TEXT)
