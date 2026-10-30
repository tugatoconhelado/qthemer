"""Targeted Qt Style Sheet (QSS) generator for workbench chrome and widgets."""

from __future__ import annotations

from qthemer.tokens import ColorTokens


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
""".strip()
