"""Custom QProxyStyle providing vector SVG icons for Qt standard pixmaps.

Wraps a base Qt style (typically ``Fusion``) and overrides standard pixmap icon
lookups with dynamically recolored vector SVG icons mapped to theme tokens. Also
applies targeted widget ergonomics (such as tab focus and spin box margins)
during widget polishing.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtGui import QColor, QIcon, QPalette, Qt
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractSpinBox,
    QApplication,
    QProxyStyle,
    QStyle,
    QStyleOption,
    QWidget,
)

from qthemer.icons import STANDARD_ICON_MAP, get_colored_icon_path
from qthemer.stylesheet import StyleMode
from qthemer.theme import Theme

if TYPE_CHECKING:
    from qthemer.manager import ThemeManager

_PM_TOOLBAR_EXT = QStyle.PixelMetric.PM_ToolBarExtensionExtent
_PM_DOCK_SEP_EXT = QStyle.PixelMetric.PM_DockWidgetSeparatorExtent
_PM_TAB_CLOSE_W = QStyle.PixelMetric.PM_TabCloseIndicatorWidth
_PM_TAB_CLOSE_H = QStyle.PixelMetric.PM_TabCloseIndicatorHeight


class ThemedProxyStyle(QProxyStyle):
    """Qt proxy style injecting dynamically recolored vector SVGs for standard pixmaps.

    Extends ``QProxyStyle`` (defaulting to ``Fusion``) to intercept
    ``standardIcon()`` queries. Standard Qt system pixmaps (such as message
    box icons, title bar controls, and navigation arrows) are mapped to SVG
    templates and recolored using the active theme's semantic color tokens.

    In addition, during ``polish()``, minor ergonomic adjustments (such as
    keyboard tab-focus policies for buttons and internal padding for spinboxes)
    are applied when ``style_mode`` is ``StyleMode.FULL``.

    Parameters
    ----------
    manager : ThemeManager
        Parent ``ThemeManager`` instance providing theme tokens and style mode.
    theme : Theme or None, default=None
        Explicit theme override for resolving icon tokens. If ``None``, the
        style queries ``manager.theme`` dynamically on each request.
    base_style : str, default="Fusion"
        Key for the underlying Qt style to wrap (e.g., ``"Fusion"``, ``"Windows"``).

    Attributes
    ----------
    _manager : ThemeManager
        Associated theme manager instance.
    _theme : Theme or None
        Local theme override, if set.

    Examples
    --------
    >>> proxy = ThemedProxyStyle(manager=theme_manager)
    >>> icon = proxy.standardIcon(QStyle.StandardPixmap.SP_MessageBoxInformation)
    >>> icon.isNull()
    False
    """

    def __init__(
        self,
        manager: ThemeManager,
        theme: Theme | None = None,
        base_style: str = "Fusion",
    ) -> None:
        super().__init__(base_style)
        self._manager = manager
        self._theme = theme

    def set_theme(self, theme: Theme | None) -> None:
        """Update the explicit local theme override used to resolve standard icons.

        Parameters
        ----------
        theme : Theme or None
            Theme instance to use for icon colors, or ``None`` to track
            ``manager.theme`` dynamically.
        """
        self._theme = theme

    def standardIcon(
        self,
        standardIcon: QStyle.StandardPixmap,
        option: QStyleOption | None = None,
        widget: QWidget | None = None,
    ) -> QIcon:
        """Return a themed vector icon for a Qt standard pixmap enum.

        Checks ``STANDARD_ICON_MAP`` for a corresponding SVG template and color
        token path. If found, retrieves or generates a recolored SVG icon. If
        unmapped or if the template file is missing, delegates to the base
        style's ``standardIcon()`` implementation.

        Parameters
        ----------
        standardIcon : PySide6.QtWidgets.QStyle.StandardPixmap
            Standard Qt pixmap identifier being requested.
        option : PySide6.QtWidgets.QStyleOption or None, default=None
            Optional style options describing the rendering context.
        widget : PySide6.QtWidgets.QWidget or None, default=None
            Optional widget requesting the icon.

        Returns
        -------
        PySide6.QtGui.QIcon
            Themed vector ``QIcon`` if mapped and template found, otherwise
            the base style's native icon.
        """
        tokens = (
            self._theme.tokens
            if self._theme is not None
            else self._manager.theme.tokens
        )

        # Map Qt Standard Pixmaps -> (icon_name, color_hex)
        if standardIcon in STANDARD_ICON_MAP:
            icon = STANDARD_ICON_MAP[standardIcon]
            name: str | None = icon.get("id")
            color: str = icon.get("color", "text.primary")

            if name is None:
                return super().standardIcon(standardIcon, option, widget)

            try:
                try:
                    hex_color = tokens.get(color)
                except KeyError:
                    hex_color = tokens.text.primary

                svg_path = get_colored_icon_path(name, hex_color)
                return QIcon(svg_path)
            except FileNotFoundError:
                pass  # Fall back to Fusion's native icon if SVG template is missing

        return super().standardIcon(standardIcon, option, widget)

    def pixelMetric(
        self,
        metric: QStyle.PixelMetric,
        option: QStyleOption | None = None,
        widget: QWidget | None = None,
    ) -> int:
        """Return style pixel metrics adjusted for ``StyleMode.FULL`` styling.

        - ``PM_ToolBarExtensionExtent``: returns ``22`` (Fusion's default is
          12px) so ``QToolBarLayout`` reserves enough room for the styled
          overflow chevron button without edge clipping.
        - ``PM_DockWidgetSeparatorExtent``: returns ``5`` so
          ``QMainWindow::separator`` matches ``QSplitter::handle`` pill sizing.
        - ``PM_TabCloseIndicatorWidth`` / ``PM_TabCloseIndicatorHeight``:
          returns ``12`` so closable ``QTabBar`` tabs match the slim height of
          non-closable tabs across all density presets.
        """
        if self._manager.style_mode == StyleMode.FULL:
            if metric == _PM_TOOLBAR_EXT:
                return 22
            if metric == _PM_DOCK_SEP_EXT:
                return 5
            if metric in (_PM_TAB_CLOSE_W, _PM_TAB_CLOSE_H):
                return 12
        return super().pixelMetric(metric, option, widget)

    def polish(
        self,
        target: QApplication | QWidget | QPalette | QColor | Qt.GlobalColor,
    ) -> None:
        """Apply theme-specific style polish adjustments to a widget or application.

        When the manager is in ``StyleMode.FULL``:
        - Changes ``QAbstractButton`` with ``StrongFocus`` to ``TabFocus`` to
          prevent ugly dotted outline boxes after mouse clicks.
        - Adds a 6px left margin to ``QAbstractSpinBox`` text fields if null.

        Sets temporary dynamic properties (``_qthemer_tab_focus``,
        ``_qthemer_spin_margins``) so changes can be reverted in ``unpolish()``.

        Parameters
        ----------
        target : QApplication or QWidget or QPalette or QColor or Qt.GlobalColor
            Object being polished by the Qt style engine.
        """
        super().polish(target)
        if self._manager.style_mode == StyleMode.FULL:
            if (
                isinstance(target, QAbstractButton)
                and target.focusPolicy() == Qt.FocusPolicy.StrongFocus
            ):
                target.setFocusPolicy(Qt.FocusPolicy.TabFocus)
                target.setProperty("_qthemer_tab_focus", True)
            if (
                isinstance(target, QAbstractSpinBox)
                and target.lineEdit().textMargins().isNull()
            ):
                target.lineEdit().setTextMargins(6, 0, 0, 0)
                target.setProperty("_qthemer_spin_margins", True)

    def unpolish(
        self,
        target: QApplication | QWidget,
    ) -> None:
        """Revert style polish adjustments applied to a widget or application.

        Restores ``StrongFocus`` on buttons and removes margins from spinboxes
        if they were previously modified by ``polish()``.

        Parameters
        ----------
        target : PySide6.QtWidgets.QApplication or PySide6.QtWidgets.QWidget
            Object being unpolished by the Qt style engine.
        """
        if isinstance(target, QAbstractButton) and target.property(
            "_qthemer_tab_focus"
        ):
            target.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            target.setProperty("_qthemer_tab_focus", None)
        if isinstance(target, QAbstractSpinBox) and target.property(
            "_qthemer_spin_margins"
        ):
            target.lineEdit().setTextMargins(0, 0, 0, 0)
            target.setProperty("_qthemer_spin_margins", None)
        super().unpolish(target)
