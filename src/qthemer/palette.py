"""Qt palette generation from semantic color tokens.

Translates high-level ``ColorTokens`` into native PySide6 ``QPalette`` color
roles across Active, Inactive, and Disabled color groups, designed to pair
with Qt's ``Fusion`` style.
"""

from __future__ import annotations

from PySide6.QtGui import QColor, QPalette

from qthemer.tokens import ColorTokens


def build_palette(tokens: ColorTokens) -> QPalette:
    """Construct a ``QPalette`` from semantic ``ColorTokens``.

    Populates ``Active``, ``Inactive``, and ``Disabled`` color groups for
    all standard Qt palette roles, ensuring consistent rendering across
    buttons, text fields, item views, highlights, and window chrome when
    paired with Qt's ``Fusion`` widget style.

    Parameters
    ----------
    tokens : ColorTokens
        Semantic color tokens providing surface, typography, accent, and
        status color definitions.

    Returns
    -------
    PySide6.QtGui.QPalette
        Configured Qt palette ready for ``QApplication.setPalette()`` or
        ``QWidget.setPalette()``.

    Notes
    -----
    The constructed palette maps tokens as follows:
    - **Window / Chrome**: ``surface.background`` -> ``Window``;
      ``text.primary`` -> ``WindowText``.
    - **Inputs & Canvas**: ``surface.base`` -> ``Base``;
      ``surface.alt`` -> ``AlternateBase``, ``Button``, ``ToolTipBase``.
    - **Text**: ``text.primary`` -> ``Text``, ``ButtonText``, ``ToolTipText``;
      ``text.muted`` -> ``PlaceholderText``; ``text.disabled`` -> ``Disabled`` roles.
    - **Accents & Selection**: ``accent.primary`` -> ``Highlight`` (Active),
      ``Accent``, ``Link``; ``accent.selection`` -> ``Highlight`` (Inactive);
      ``accent.text`` -> ``HighlightedText`` (Active).
    - **Bevels & 3D borders**: ``surface.border`` -> ``Mid``, ``Dark``, ``Midlight``;
      ``surface.alt.lighter(115)`` -> ``Light``;
      ``surface.base.darker(130)`` -> ``Shadow``.

    Examples
    --------
    >>> from qthemer.theme import Theme
    >>> theme = Theme.get_builtin_themes()["catppuccin_mocha"]
    >>> palette = build_palette(theme.tokens)
    >>> palette.color(QPalette.ColorRole.Window).name()
    '#1e1e2e'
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
        QPalette.ColorGroup.Active,
        QPalette.ColorRole.HighlightedText,
        accent_text,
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
        QPalette.ColorGroup.Disabled,
        QPalette.ColorRole.WindowText,
        text_disabled,
    )
    palette.setColor(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, text_disabled
    )
    palette.setColor(
        QPalette.ColorGroup.Disabled,
        QPalette.ColorRole.ButtonText,
        text_disabled,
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
        QPalette.ColorGroup.Disabled,
        QPalette.ColorRole.HighlightedText,
        text_disabled,
    )

    return palette
