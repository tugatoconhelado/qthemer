"""Unit tests for qthemer.palette and qthemer.stylesheet."""

from __future__ import annotations

from PySide6.QtGui import QColor, QPalette

from qthemer.builtins import DARK_TOKENS, LIGHT_TOKENS
from qthemer.palette import build_palette
from qthemer.stylesheet import build_stylesheet


def test_build_palette_active_and_inactive_roles() -> None:
    """build_palette() should map ColorTokens to expected QPalette roles."""
    palette = build_palette(DARK_TOKENS)

    assert palette.color(
        QPalette.ColorGroup.Active, QPalette.ColorRole.Window
    ) == QColor(DARK_TOKENS.surface.background)
    assert palette.color(QPalette.ColorGroup.Active, QPalette.ColorRole.Base) == QColor(
        DARK_TOKENS.surface.base
    )
    assert palette.color(QPalette.ColorGroup.Active, QPalette.ColorRole.Text) == QColor(
        DARK_TOKENS.text.primary
    )
    assert palette.color(
        QPalette.ColorGroup.Active, QPalette.ColorRole.Highlight
    ) == QColor(DARK_TOKENS.accent.primary)
    assert palette.color(
        QPalette.ColorGroup.Inactive, QPalette.ColorRole.Highlight
    ) == QColor(DARK_TOKENS.accent.selection)


def test_build_palette_disabled_group() -> None:
    """Disabled color group should use text.disabled and surface.background tokens."""
    palette = build_palette(LIGHT_TOKENS)

    assert palette.color(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text
    ) == QColor(LIGHT_TOKENS.text.disabled)
    assert palette.color(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText
    ) == QColor(LIGHT_TOKENS.text.disabled)
    assert palette.color(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.Base
    ) == QColor(LIGHT_TOKENS.surface.background)


def test_build_stylesheet_interpolates_tokens() -> None:
    """build_stylesheet() should include workbench selectors and token hex colors."""
    qss_dark = build_stylesheet(DARK_TOKENS)
    qss_light = build_stylesheet(LIGHT_TOKENS)

    assert "QDockWidget::title" in qss_dark
    assert "QTabBar::tab:selected" in qss_dark
    assert "QScrollBar::handle:vertical" in qss_dark
    assert "QSplitter::handle:hover" in qss_dark

    assert DARK_TOKENS.accent.primary in qss_dark
    assert DARK_TOKENS.surface.alt in qss_dark
    assert LIGHT_TOKENS.accent.primary in qss_light
    assert qss_dark != qss_light
