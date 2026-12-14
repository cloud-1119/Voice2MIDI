"""Nordic ten-colour theme for the GUI, applied as one Qt stylesheet (QSS).

Every colour the window uses comes from PALETTE. Pure Python, so the palette
and stylesheet can be tested without PySide6 installed.
"""

PALETTE = {
    "matte_black": "#1A1A1A",
    "slate_gray": "#333D42",
    "forest_green": "#1E352F",
    "mossy_sage": "#3A5040",
    "muted_teal": "#4A6B6C",
    "smoky_blue": "#5C7A89",
    "dusty_turquoise": "#83A6A5",
    "tundra_green": "#A3B19B",
    "cool_gray": "#D0D7D7",
    "arctic_white": "#F4F7F6",
}

_QSS = """
* {{ font-family: "Microsoft JhengHei UI", "Microsoft JhengHei", "Segoe UI", sans-serif; }}
QMainWindow, QWidget#root {{ background: {matte_black}; color: {cool_gray}; }}
QLabel {{ color: {cool_gray}; background: transparent; }}
QLabel#title {{ color: {arctic_white}; font-size: 18px; font-weight: 600; }}
QLabel#warning {{ color: {tundra_green}; }}
QFrame#panel {{ background: {slate_gray}; border-radius: 8px; }}
QLineEdit, QDoubleSpinBox, QSpinBox {{
    background: {slate_gray}; color: {cool_gray};
    border: 1px solid {mossy_sage}; border-radius: 4px; padding: 4px;
}}
QLineEdit:focus, QDoubleSpinBox:focus, QSpinBox:focus {{ border: 1px solid {dusty_turquoise}; }}
QLineEdit:disabled, QDoubleSpinBox:disabled, QSpinBox:disabled {{ color: {smoky_blue}; }}
QCheckBox {{ color: {cool_gray}; spacing: 6px; }}
QCheckBox:disabled {{ color: {smoky_blue}; }}
QPushButton {{
    background: {slate_gray}; color: {cool_gray};
    border: 1px solid {mossy_sage}; border-radius: 4px; padding: 6px 12px;
}}
QPushButton:hover {{ border: 1px solid {dusty_turquoise}; }}
QPushButton:pressed {{ background: {forest_green}; }}
QPushButton:disabled {{ color: {smoky_blue}; border: 1px solid {slate_gray}; }}
QPushButton#primary {{ background: {muted_teal}; color: {arctic_white}; border: none; font-weight: 600; }}
QPushButton#primary:hover {{ background: {smoky_blue}; }}
QPushButton#primary:disabled {{ background: {slate_gray}; color: {smoky_blue}; }}
QStatusBar {{ background: {slate_gray}; color: {cool_gray}; }}
QToolTip {{ background: {slate_gray}; color: {arctic_white}; border: 1px solid {mossy_sage}; }}
"""


def stylesheet() -> str:
    """The full QSS text, with every colour taken from PALETTE."""
    return _QSS.format(**PALETTE)
