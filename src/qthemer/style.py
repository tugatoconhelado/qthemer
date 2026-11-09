"""Custom QProxyStyle providing vector SVG icons for Qt standard pixmaps."""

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

from qthemer._icon_map import STANDARD_ICON_MAP
from qthemer.stylesheet import StyleMode
from qthemer.theme import Theme
from qthemer.utils import _get_colored_icon_path

if TYPE_CHECKING:
    from qthemer.manager import ThemeManager


class ThemedProxyStyle(QProxyStyle):
    """A Fusion proxy style that injects dynamically colored SVGs for system pixmaps."""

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
        """Update the local Theme used to resolve standard icons."""
        self._theme = theme

    def standardIcon(
        self,
        standardIcon: QStyle.StandardPixmap,
        option: QStyleOption | None = None,
        widget: QWidget | None = None,
    ) -> QIcon:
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

                svg_path = _get_colored_icon_path(name, hex_color)
                return QIcon(svg_path)
            except FileNotFoundError:
                pass  # Fall back to Fusion's native icon if SVG template is missing

        return super().standardIcon(standardIcon, option, widget)

    def polish(
        self,
        target: QApplication | QWidget | QPalette | QColor | Qt.GlobalColor,
    ) -> None:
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
