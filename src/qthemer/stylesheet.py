"""Targeted Qt Style Sheet (QSS) generator for workbench chrome and widgets."""

from __future__ import annotations

import re
from enum import StrEnum
from pathlib import Path
from typing import Any

from PySide6.QtGui import QColor

from qthemer.icons import get_colored_icon_path
from qthemer.theme import Theme
from qthemer.tokens import ColorTokens

# Matches ${icon:name:color_token} (groups 1, 2), ${var_name} (group 3), or $var_name (group 4)
_TOKEN_RE = re.compile(
    r"\$\{icon:([a-zA-Z0-9_-]+):([a-zA-Z_][a-zA-Z0-9_]*)\}"
    r"|\$\{([a-zA-Z_][a-zA-Z0-9_]*)\}"
    r"|\$([a-zA-Z_][a-zA-Z0-9_]*)"
)


def _flatten_dict(d, separator=".", prefix=""):
    result = {}
    for key, value in d.items():
        new_key = f"{prefix}{separator}{key}" if prefix else str(key)
        if isinstance(value, dict):
            result.update(_flatten_dict(value, separator=separator, prefix=new_key))
        else:
            result[new_key] = value
    return result


def _resolve_color(name: str, tokens: dict[str, Any], is_dark: bool) -> str:
    """Resolve a color token name to a string, handling _hover and _pressed."""
    if name in tokens:
        return str(tokens[name])
    if name.endswith("_hover"):
        base_key = name.removesuffix("_hover")
        if base_key in tokens:
            color = QColor(tokens[base_key])
            return color.lighter(118).name() if is_dark else color.darker(108).name()
    if name.endswith("_pressed"):
        base_key = name.removesuffix("_pressed")
        if base_key in tokens:
            color = QColor(tokens[base_key])
            return color.darker(120).name() if is_dark else color.darker(118).name()
    raise KeyError(f"Unknown QSS token: {name!r}")


def parse_stylesheet(stylesheet: str, theme: Theme) -> str:
    """Replace ``$group_field`` tokens in a QSS template with theme colors.

    Parameters
    ----------
    stylesheet : str
        QSS string containing token placeholders (e.g. ``"{background}"``).
    theme: Theme
        Theme containing color tokens to replace in the QSS.

    Returns
    -------
    str
        QSS string with tokens replaced by actual color values.
    """
    geometry_tokens = {
        "geometry_border_radius": "8px",
        "geometry_border_radius_small": "4px",
        "geometry_padding_loose": "5px 14px",
        "geometry_padding_tight": "6px 8px",
        "geometry_margin_top": "10px",
        "geometry_margin_bottom": "10px",
        "geometry_margin_left": "2px",
        "geometry_margin_right": "2px",
        "font_size_xs": "11px",  # Status bar, tiny badges, axis/unit hints
        "font_size_s": "12px",  # Subheadings, muted helper text, table headers
        "font_size_m": "13px",  # Default for everything (buttons, inputs, labels, tables)
        "font_size_l": "15px",  # QGroupBox titles, section headers
        "font_size_xl": "18px",  # Top-level dialog or panel titles
        "font_size_xxl": "24px",  # Big live sensor readouts (e.g. "532.04 nm", "12.4 mW")
        "icons_dir": (Path(__file__).parent / "resources" / "icons").as_posix(),
    }

    is_dark = theme.is_dark
    tokens = theme.tokens.model_dump()

    flat_tokens: dict = _flatten_dict(tokens, separator="_")
    flat_tokens.update(geometry_tokens)

    def _replace(match: re.Match[str]) -> str:
        icon_name = match.group(1)
        icon_color_token = match.group(2)
        var_name = match.group(3) or match.group(4)

        # Dynamic colored icon ($icon:name:color_token)
        if icon_name and icon_color_token:
            hex_color = _resolve_color(icon_color_token, flat_tokens, is_dark)
            return get_colored_icon_path(icon_name, hex_color)

        # Regular variable
        if var_name:
            return _resolve_color(var_name, flat_tokens, is_dark)

        raise KeyError(f"Invalid match in QSS: {match.group(0)!r}")

    return _TOKEN_RE.sub(_replace, stylesheet)


class StyleMode(StrEnum):
    FULL = "full"
    MINIMAL = "minimal"
    PALETTE = "palette"


class StyleSheetBuilder:
    def __init__(self, style_mode: StyleMode | str = StyleMode.FULL) -> None:
        self.style_mode: StyleMode = StyleMode(style_mode)
        self._qss_path: Path = (
            Path(__file__).parent / "resources" / "qss" / "template.qss"
        )
        self._qss: str | None = None

    @property
    def qss(self) -> str:
        """Return the current QSS template string, loading the built-in file lazily."""
        if self._qss is None:
            self._qss = self._qss_path.read_text(encoding="utf-8")
        return self._qss

    @qss.setter
    def qss(self, value: str | None) -> None:
        """Set a custom QSS string to be injected into the generated stylesheet."""
        self._qss = value

    def build(self, theme: Theme) -> str:

        if self.style_mode == StyleMode.FULL:
            return parse_stylesheet(
                self.qss,
                theme=theme,
            )

        elif self.style_mode == StyleMode.MINIMAL:
            return build_minimal_stylesheet(theme.tokens)

        elif self.style_mode == StyleMode.PALETTE:
            return ""

        else:
            raise ValueError(
                f"Invalid style mode: {self.style_mode!r}. "
                "Expected one of 'full', 'minimal', or 'palette'."
            )


def build_minimal_stylesheet(tokens: ColorTokens) -> str:
    """Generate a targeted QSS string from semantic ``ColorTokens``.

    Designed to complement Qt's ``Fusion`` style and ``QPalette`` by styling
    workbench chrome (dock widgets, tab bars, splitters, scrollbars, and
    tooltips) without breaking native widget metrics.

    Parameters
    ----------
    tokens : ColorTokens
        Semantic color tokens for the target theme.

    Returns
    -------
    str
        Formatted QSS stylesheet string.
    """
    return f"""
/* --- Label Variants --- */
QLabel[heading="true"], QLabel[variant="heading"] {{
    color: {tokens.accent.primary};
    font-weight: bold;
    font-size: 13px;
    margin-top: 4px;
}}
QLabel[variant="muted"] {{
    color: {tokens.text.muted};
}}
QLabel:disabled {{
    color: {tokens.text.disabled};
}}


/* --- Tooltips --- */
QToolTip {{
    background-color: {tokens.surface.alt};
    color: {tokens.text.primary};
    border: 1px solid {tokens.surface.border};
    padding: 4px 6px;
}}

/* --- Main Window & Splitter Dividers --- */
QMainWindow::separator {{
    background-color: {tokens.surface.border};
    width: 2px;
    height: 2px;
}}
QMainWindow::separator:hover {{
    background-color: {tokens.accent.primary};
}}
QSplitter::handle {{
    background-color: {tokens.surface.border};
}}
QSplitter::handle:hover {{
    background-color: {tokens.accent.primary};
}}

/* --- Dock Widgets (Workbench Panels) --- */
QDockWidget {{
    color: {tokens.text.primary};
    titlebar-close-icon: url(none);
}}
QDockWidget::title {{
    background-color: {tokens.surface.alt};
    border: 1px solid {tokens.surface.border};
    padding: 5px 8px;
    text-align: left;
}}

/* --- Tab Widgets & Tab Bars --- */
QTabWidget::pane {{
    border: 1px solid {tokens.surface.border};
    background-color: {tokens.surface.background};
}}
QTabBar::tab {{
    background-color: {tokens.surface.alt};
    color: {tokens.text.muted};
    border: 1px solid {tokens.surface.border};
    border-bottom: none;
    padding: 6px 12px;
    margin-right: 2px;
}}
QTabBar::tab:hover {{
    color: {tokens.text.primary};
    background-color: {tokens.accent.selection};
}}
QTabBar::tab:selected {{
    background-color: {tokens.surface.background};
    color: {tokens.text.primary};
    border-top: 2px solid {tokens.accent.primary};
}}

/* --- Slim Modern Scrollbars --- */
QScrollBar:vertical {{
    background: {tokens.surface.base};
    width: 10px;
    margin: 0px;
}}
QScrollBar::handle:vertical {{
    background: {tokens.surface.border};
    min-height: 24px;
    border-radius: 4px;
    margin: 2px;
}}
QScrollBar::handle:vertical:hover {{
    background: {tokens.text.muted};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
QScrollBar:horizontal {{
    background: {tokens.surface.base};
    height: 10px;
    margin: 0px;
}}
QScrollBar::handle:horizontal {{
    background: {tokens.surface.border};
    min-width: 24px;
    border-radius: 4px;
    margin: 2px;
}}
QScrollBar::handle:horizontal:hover {{
    background: {tokens.text.muted};
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0px;
}}

/* --- Group Boxes  --- */
QGroupBox {{
    border: 1px solid {tokens.surface.border};
    border-radius: 4px;
    margin-top: 8px;
    padding-top: 8px;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 10px;
    padding: 0px 4px;
    color: {tokens.text.muted};
    font-weight: bold;
}}

/* --- Table & Tree Headers (Data Views) --- */
QTableView {{
    gridline-color: {tokens.surface.border};
}}
QHeaderView::section {{
    background-color: {tokens.surface.alt};
    color: {tokens.text.primary};
    border: none;
    border-right: 1px solid {tokens.surface.border};
    border-bottom: 1px solid {tokens.surface.border};
    padding: 4px 8px;
    font-weight: bold;
}}
QTableCornerButton::section {{
    background-color: {tokens.surface.alt};
    border: none;
    border-right: 1px solid {tokens.surface.border};
    border-bottom: 1px solid {tokens.surface.border};
}}

/* --- Progress Bars --- */
QProgressBar {{
    background-color: {tokens.surface.base};
    color: {tokens.text.primary};
    border: 1px solid {tokens.surface.border};
    border-radius: 4px;
    text-align: center;
}}
QProgressBar::chunk {{
    background-color: {tokens.accent.primary};
    border-radius: 3px;
}}

/* --- Menus & Menu Bars --- */
QMenuBar {{
    background-color: {tokens.surface.background};
    color: {tokens.text.primary};
    border-bottom: 1px solid {tokens.surface.border};
}}
QMenuBar::item:selected {{
    background-color: {tokens.accent.selection};
}}
QMenu {{
    background-color: {tokens.surface.base};
    color: {tokens.text.primary};
    border: 1px solid {tokens.surface.border};
    padding: 4px;
}}
QMenu::item {{
    padding: 4px 20px 4px 12px;
    border-radius: 3px;
}}
QMenu::item:selected {{
    background-color: {tokens.accent.selection};
    color: {tokens.text.primary};
}}
QMenu::separator {{
    height: 1px;
    background: {tokens.surface.border};
    margin: 4px 0px;
}}
""".strip()
