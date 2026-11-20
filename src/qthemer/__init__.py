"""qthemer: Runtime dynamic PySide6 theme manager for custom applications.

Provides seamless dynamic theme switching for PySide6 desktop applications,
generating tailored ``QPalette`` color roles and Qt Style Sheets (QSS), dynamically
recoloring standard SVG icons, tracking host OS light/dark modes, and persisting
user preferences via ``QSettings``.

Exported Symbols
----------------
ThemeManager
    Central controller for application-wide theme switching, persistence,
    icon binding, and live plot binding.
Theme
    Theme definition model combining metadata, base palette mappings, and
    semantic color tokens.
ColorTokens
    Strongly-typed Pydantic model hierarchy for surface, text, accent, status,
    and plot colors.
StyleMode
    Enumeration of styling levels: ``FULL``, ``MINIMAL``, or ``PALETTE``.
ThemeSelectorDialog
    Ready-to-use modal dialog for previewing, importing, and applying themes.
create_toggle_action
    Helper creating a ``QAction`` that toggles between dark and light themes
    with an auto-updating sun/moon icon.
create_dialog_action
    Helper creating a ``QAction`` that presents the ``ThemeSelectorDialog``.
apply_plot_theme
    Stateless dispatcher that applies a ``Theme`` to a live PyQtGraph,
    Matplotlib, or custom-adapted plot target.
PlotAdapter
    Protocol for implementing custom plotting backend adapters.
register_plot_adapter / unregister_plot_adapter
    Register or remove custom ``PlotAdapter`` implementations.

Examples
--------
>>> import sys
>>> from PySide6.QtWidgets import QApplication, QMainWindow
>>> from qthemer import ThemeManager, create_toggle_action, create_dialog_action
>>>
>>> app = QApplication(sys.argv)
>>> manager = ThemeManager(initial_theme="catppuccin_mocha")
>>>
>>> window = QMainWindow()
>>> view_menu = window.menuBar().addMenu("&View")
>>> view_menu.addAction(create_toggle_action(manager, parent=window))
>>> view_menu.addAction(create_dialog_action(manager, parent=window))
"""

from __future__ import annotations

from qthemer.density import Density
from qthemer.icons import clear_icon_cache
from qthemer.manager import IconSource, ThemeManager
from qthemer.plots import (
    PlotAdapter,
    apply_plot_theme,
    register_plot_adapter,
    unregister_plot_adapter,
)
from qthemer.plots.pyqtgraph import trace_pen
from qthemer.stylesheet import StyleMode
from qthemer.theme import Theme
from qthemer.tokens import ColorTokens
from qthemer.widgets import (
    ThemeSelectorDialog,
    create_dialog_action,
    create_toggle_action,
)

__all__ = [
    "ColorTokens",
    "Density",
    "IconSource",
    "PlotAdapter",
    "StyleMode",
    "Theme",
    "ThemeManager",
    "ThemeSelectorDialog",
    "apply_plot_theme",
    "clear_icon_cache",
    "create_dialog_action",
    "create_toggle_action",
    "register_plot_adapter",
    "trace_pen",
    "unregister_plot_adapter",
]
