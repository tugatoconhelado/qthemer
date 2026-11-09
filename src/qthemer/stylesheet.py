"""Targeted Qt Style Sheet (QSS) generator for workbench chrome and widgets."""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path

from qthemer.theme import Theme
from qthemer.tokens import ColorTokens
from qthemer.utils import parse_stylesheet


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
        self._qss: str = self._qss_path.read_text(encoding="utf-8")

    @property
    def qss(self) -> str:
        """Return the current QSS string to be injected into the generated stylesheet."""
        return self._qss

    @qss.setter
    def qss(self, value: str | None) -> None:
        """Set a custom QSS string to be injected into the generated stylesheet."""
        if value is None:
            self._qss: str = self._qss_path.read_text(encoding="utf-8")
        else:
            self._qss = value

    def build(self, theme: Theme, style_mode: StyleMode | str | None = None) -> str:
        style = StyleMode(style_mode) if style_mode is not None else self.style_mode
        if style == StyleMode.FULL:
            return parse_stylesheet(
                self._qss,
                theme=theme,
            )

        elif style == StyleMode.MINIMAL:
            return build_stylesheet(theme.tokens)

        elif style == StyleMode.PALETTE:
            return ""

        else:
            raise ValueError(
                f"Invalid style mode: {style!r}. "
                "Expected one of 'full', 'minimal', or 'palette'."
            )


def build_stylesheet(tokens: ColorTokens) -> str:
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
