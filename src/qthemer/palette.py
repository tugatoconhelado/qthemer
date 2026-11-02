"""QPalette generator translating semantic ColorTokens into Qt palette roles."""

from __future__ import annotations

from PySide6.QtGui import QColor, QPalette

from qthemer.tokens import ColorTokens


def build_palette(tokens: ColorTokens) -> QPalette:
    """Construct a ``QPalette`` from semantic ``ColorTokens``.

    Populates ``Active``, ``Inactive``, and ``Disabled`` color groups for
    use with Qt's ``Fusion`` style.

    Parameters
    ----------
    tokens : ColorTokens
        Semantic color tokens for the target theme.

    Returns
    -------
    QPalette
        Configured Qt palette ready for ``QApplication.setPalette()`` or
        ``QWidget.setPalette()``.
    """
    palette = QPalette()

    # Extract tokens
    bg = QColor(tokens.surface.background)
    surface = QColor(tokens.surface.base)
    surface_alt = QColor(tokens.surface.alt)
    border = QColor(tokens.surface.border)
    text = QColor(tokens.text.primary)
    text_muted = QColor(tokens.text.muted)
    text_disabled = QColor(tokens.text.disabled)
    accent = QColor(tokens.accent.primary)
    accent_text = QColor(tokens.accent.text)
    selection = QColor(tokens.accent.selection)
    error = QColor(tokens.status.error)

    # 1. Base roles across all color groups
    palette.setColor(QPalette.ColorRole.Window, bg)
    palette.setColor(QPalette.ColorRole.WindowText, text)
    palette.setColor(QPalette.ColorRole.Base, surface)
    palette.setColor(QPalette.ColorRole.AlternateBase, surface_alt)
    palette.setColor(QPalette.ColorRole.ToolTipBase, surface_alt)
    palette.setColor(QPalette.ColorRole.ToolTipText, text)
    palette.setColor(QPalette.ColorRole.PlaceholderText, text_muted)
    palette.setColor(QPalette.ColorRole.Text, text)
    palette.setColor(QPalette.ColorRole.Button, surface_alt)
    palette.setColor(QPalette.ColorRole.ButtonText, text)
    palette.setColor(QPalette.ColorRole.BrightText, error)
    palette.setColor(QPalette.ColorRole.Link, accent)
    palette.setColor(QPalette.ColorRole.LinkVisited, accent)
    palette.setColor(QPalette.ColorRole.Accent, accent)

    # 2. Selection / highlight roles
    palette.setColor(QPalette.ColorGroup.Active, QPalette.ColorRole.Highlight, accent)
    palette.setColor(
        QPalette.ColorGroup.Active, QPalette.ColorRole.HighlightedText, accent_text
    )
    palette.setColor(
        QPalette.ColorGroup.Inactive, QPalette.ColorRole.Highlight, selection
    )
    palette.setColor(
        QPalette.ColorGroup.Inactive, QPalette.ColorRole.HighlightedText, text
    )

    # 3. 3D bevel and border roles used by Fusion for frames and buttons
    palette.setColor(QPalette.ColorRole.Light, surface_alt.lighter(115))
    palette.setColor(QPalette.ColorRole.Midlight, border)
    palette.setColor(QPalette.ColorRole.Mid, border)
    palette.setColor(QPalette.ColorRole.Dark, border)
    palette.setColor(QPalette.ColorRole.Shadow, surface.darker(130))

    # 4. Disabled state overrides
    palette.setColor(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, text_disabled
    )
    palette.setColor(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, text_disabled
    )
    palette.setColor(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, text_disabled
    )
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Button, bg)
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Light, bg)
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Base, bg)
    palette.setColor(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.Accent, text_disabled
    )
    palette.setColor(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.Highlight, surface_alt
    )
    palette.setColor(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.HighlightedText, text_disabled
    )

    return palette
