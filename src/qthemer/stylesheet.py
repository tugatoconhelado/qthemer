"""Targeted Qt Style Sheet (QSS) generator for workbench chrome and widgets.

Provides QSS template parsing with variable and icon interpolation, predefined
geometry and typography tokens, and multi-tier styling modes (Full, Minimal,
Palette-only).
"""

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


def _flatten_dict(
    d: dict[str, Any],
    separator: str = ".",
    prefix: str = "",
) -> dict[str, Any]:
    """Recursively flatten a nested dictionary into delimited string keys.

    Parameters
    ----------
    d : dict[str, Any]
        Nested dictionary to flatten.
    separator : str, default="."
        Delimiter string to place between hierarchical keys.
    prefix : str, default=""
        Current prefix accumulated during recursion.

    Returns
    -------
    dict[str, Any]
        Flat dictionary where each key represents a delimited path to a leaf value.

    Examples
    --------
    >>> _flatten_dict({"surface": {"base": "#181825"}}, separator="_")
    {'surface_base': '#181825'}
    """
    result = {}
    for key, value in d.items():
        new_key = f"{prefix}{separator}{key}" if prefix else str(key)
        if isinstance(value, dict):
            result.update(_flatten_dict(value, separator=separator, prefix=new_key))
        else:
            result[new_key] = value
    return result


def _resolve_color(name: str, tokens: dict[str, Any], is_dark: bool) -> str:
    """Resolve a color token name to a hex color string, handling pseudo-modifiers.

    Supports ``_hover`` and ``_pressed`` suffix modifiers to dynamically compute
    lighter or darker variants of a base color token depending on whether the
    theme is dark or light.

    Parameters
    ----------
    name : str
        Token key to look up (e.g., ``"surface_base"``, ``"accent_primary_hover"``).
    tokens : dict[str, Any]
        Flat dictionary of available token names and their concrete values.
    is_dark : bool
        Whether the active theme is dark, determining whether states lighten or
        darken.

    Returns
    -------
    str
        Resolved hex color string.

    Raises
    ------
    KeyError
        If ``name`` (or its base token without suffix) cannot be found in ``tokens``.
    """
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
    """Interpolate theme color tokens and dynamic icons into a QSS stylesheet template.

    Replaces ``$token``, ``${token}``, and ``${icon:name:color_token}`` placeholders
    with resolved hex colors and disk paths to dynamically recolored SVGs. Also
    injects geometry constants (border radius, padding, margins) and standard font sizes.

    Parameters
    ----------
    stylesheet : str
        Raw QSS stylesheet template string containing token placeholders.
    theme : Theme
        Theme instance whose tokens and dark/light mode are used for substitution.

    Returns
    -------
    str
        Parsed QSS stylesheet ready to be applied via ``QApplication.setStyleSheet()``.

    Raises
    ------
    KeyError
        If a token placeholder within the stylesheet cannot be resolved.

    Notes
    -----
    In addition to theme color tokens (accessible via flattened names like
    ``$surface_background`` or ``$accent_primary``), the template environment
    provides:
    - ``$geometry_border_radius`` (``"8px"``)
    - ``$geometry_border_radius_small`` (``"4px"``)
    - ``$geometry_padding_loose`` (``"5px 14px"``)
    - ``$geometry_padding_tight`` (``"6px 8px"``)
    - ``$geometry_margin_top``, ``$geometry_margin_bottom`` (``"10px"``)
    - ``$geometry_margin_left``, ``$geometry_margin_right`` (``"2px"``)
    - ``$font_size_xs`` through ``$font_size_xxl`` (``"11px"`` to ``"24px"``)
    - ``$icons_dir``: POSIX path to the bundled SVG icons directory.

    Examples
    --------
    >>> template = "QWidget { background-color: $surface_background; }"
    >>> qss = parse_stylesheet(template, theme)
    >>> "background-color: #" in qss
    True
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
    """Enumeration of QSS styling levels supported by the theme manager.

    Attributes
    ----------
    FULL : str
        Comprehensive custom stylesheet (``"full"``). Restyles all standard
        Qt widgets (buttons, text inputs, combo boxes, scrollbars, tabs, docks)
        with modern borders, paddings, and vector icons.
    MINIMAL : str
        Lightweight stylesheet (``"minimal"``). Targets only workbench chrome
        such as dock panels, tab bars, splitters, scrollbars, and tooltips,
        leaving native button and input metrics untouched.
    PALETTE : str
        No stylesheet injected (``"palette"``). Relies entirely on native
        ``QPalette`` roles and ``ThemedProxyStyle`` icon substitution.
    """

    FULL = "full"
    MINIMAL = "minimal"
    PALETTE = "palette"


class StyleSheetBuilder:
    """Builds and caches application stylesheets according to the configured style mode.

    Parameters
    ----------
    style_mode : StyleMode or str, default=StyleMode.FULL
        Styling mode to apply (``StyleMode.FULL``, ``StyleMode.MINIMAL``, or
        ``StyleMode.PALETTE``).

    Attributes
    ----------
    style_mode : StyleMode
        Currently configured stylesheet rendering mode.

    Examples
    --------
    >>> builder = StyleSheetBuilder(StyleMode.FULL)
    >>> qss = builder.build(theme)
    >>> len(qss) > 0
    True
    """

    def __init__(self, style_mode: StyleMode | str = StyleMode.FULL) -> None:
        self.style_mode: StyleMode = StyleMode(style_mode)
        self._qss_path: Path = (
            Path(__file__).parent / "resources" / "qss" / "template.qss"
        )
        self._qss: str | None = None

    @property
    def qss(self) -> str:
        """Return the current QSS template string, loading the built-in file lazily.

        Returns
        -------
        str
            Raw QSS template content.
        """
        if self._qss is None:
            self._qss = self._qss_path.read_text(encoding="utf-8")
        return self._qss

    @qss.setter
    def qss(self, value: str | None) -> None:
        """Set a custom QSS template string to override the built-in template.

        Parameters
        ----------
        value : str or None
            Custom QSS template containing ``$token`` placeholders, or ``None``
            to revert back to the bundled template file.
        """
        self._qss = value

    def build(self, theme: Theme) -> str:
        """Generate a complete stylesheet string for the given theme and style mode.

        Parameters
        ----------
        theme : Theme
            Theme providing semantic color tokens and dark/light configuration.

        Returns
        -------
        str
            Generated CSS/QSS string, or an empty string if ``style_mode`` is
            ``StyleMode.PALETTE``.

        Raises
        ------
        ValueError
            If ``style_mode`` is not a recognized member of ``StyleMode``.
        """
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
    """Generate a targeted minimal QSS string from semantic ``ColorTokens``.

    Designed to complement Qt's ``Fusion`` style and ``QPalette`` by styling
    workbench chrome (dock widgets, tab bars, splitters, scrollbars, group boxes,
    headers, and tooltips) without modifying native widget geometry or metrics
    for buttons and text inputs.

    Parameters
    ----------
    tokens : ColorTokens
        Semantic color tokens for the target theme.

    Returns
    -------
    str
        Formatted QSS stylesheet string.

    Notes
    -----
    Widgets styled by this minimal sheet:
    - ``QLabel``: Supports ``heading="true"`` and ``variant="muted"`` dynamic properties.
    - ``QToolTip``: Themed background, text, and border.
    - ``QMainWindow::separator`` & ``QSplitter::handle``: Accent hover lines.
    - ``QDockWidget`` & ``QTabBar``: Clean tabs with accent indicator lines.
    - ``QScrollBar``: Slim modern scrollbar track and handle.
    - ``QGroupBox``: Clean border and highlighted title.
    - ``QHeaderView``: Themed table and tree column headers.
    - ``QProgressBar``: Accent fill bar.
    - ``QMenuBar`` & ``QMenu``: Themed menu surfaces and selection states.

    Examples
    --------
    >>> qss = build_minimal_stylesheet(theme.tokens)
    >>> "QDockWidget" in qss
    True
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
