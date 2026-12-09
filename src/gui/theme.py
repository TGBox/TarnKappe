"""Dark and light Qt stylesheets with high contrast."""

COLORS = {
    "dark": {"foreground": "#f0f0f0", "accent": "#5aa9ff"},
    "light": {"foreground": "#111111", "accent": "#0a5ad4"},
}

_BASE = """
QWidget {{ background: {bg}; color: {fg}; font-size: 10.5pt; }}
QLineEdit, QPlainTextEdit, QComboBox {{
    background: {field}; border: 1px solid {border}; border-radius: 4px; padding: 4px;
}}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{ border: 1px solid {accent}; }}
QPushButton {{
    background: {field}; border: 1px solid {border}; border-radius: 4px; padding: 6px 14px;
}}
QPushButton:hover {{ border-color: {accent}; }}
QPushButton#primary {{ background: {accent}; color: {accent_fg}; border: none; font-weight: bold; }}
QPushButton:disabled {{ color: {muted}; }}
QTabWidget::pane {{ border: 1px solid {border}; border-radius: 4px; }}
QTabBar::tab {{ padding: 8px 18px; background: {bg}; border-bottom: 2px solid transparent; }}
QTabBar::tab:selected {{ border-bottom: 2px solid {accent}; font-weight: bold; }}
QLabel#hint {{ color: {muted}; }}
QLabel#error {{ color: {error}; }}
QMenuBar, QMenu {{ background: {bg}; }}
QMenu::item:selected, QMenuBar::item:selected {{ background: {field}; }}
"""

DARK = _BASE.format(
    bg="#1e1f22",
    fg="#f0f0f0",
    field="#2b2d31",
    border="#4a4d55",
    accent="#5aa9ff",
    accent_fg="#0b1a2b",
    muted="#a0a4ad",
    error="#ff7b7b",
)
LIGHT = _BASE.format(
    bg="#f7f7f8",
    fg="#111111",
    field="#ffffff",
    border="#b8bcc4",
    accent="#0a5ad4",
    accent_fg="#ffffff",
    muted="#555a63",
    error="#b00020",
)
