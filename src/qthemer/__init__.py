"""qthemer: Runtime dynamic PySide6 theme manager for custom applications."""

from __future__ import annotations

from qthemer.builtins import (
    DARK_THEME,
    DARK_TOKENS,
    LIGHT_THEME,
    LIGHT_TOKENS,
    detect_system_dark_mode,
    get_builtin_themes,
    get_system_theme,
)
from qthemer.demo import ThemeDemo
from qthemer.manager import ThemeManager
from qthemer.palette import build_palette
from qthemer.stylesheet import build_stylesheet
from qthemer.tokens import ColorTokens, Theme
from qthemer.widgets import (
    ThemeSelectorDialog,
    create_dialog_action,
    create_toggle_action,
)

__all__ = [
    "DARK_THEME",
    "DARK_TOKENS",
    "LIGHT_THEME",
    "LIGHT_TOKENS",
    "ColorTokens",
    "Theme",
    "ThemeDemo",
    "ThemeManager",
    "ThemeSelectorDialog",
    "build_palette",
    "build_stylesheet",
    "create_dialog_action",
    "create_toggle_action",
    "detect_system_dark_mode",
    "get_builtin_themes",
    "get_system_theme",
]
