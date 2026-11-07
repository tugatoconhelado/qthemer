"""qthemer: Runtime dynamic PySide6 theme manager for custom applications."""

from __future__ import annotations

from qthemer.manager import ThemeManager
from qthemer.theme import Theme
from qthemer.tokens import ColorTokens
from qthemer.widgets import (
    create_dialog_action,
    create_toggle_action,
)

__all__ = [
    "ColorTokens",
    "Theme",
    "ThemeManager",
    "create_dialog_action",
    "create_toggle_action",
    "detect_system_dark_mode",
]
