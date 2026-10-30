"""Built-in themes."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication

from qthemer.tokens import Theme

THEMES_DIR = Path(__file__).resolve().parent / "themes"
DEFAULT_DARK_THEME = "catppuccin_mocha"
DEFAULT_LIGHT_THEME = "catppuccin_latte"
DARK_THEME = Theme.from_toml_file(THEMES_DIR / f"{DEFAULT_DARK_THEME}.toml")
LIGHT_THEME = Theme.from_toml_file(THEMES_DIR / f"{DEFAULT_LIGHT_THEME}.toml")
DARK_TOKENS = DARK_THEME.tokens
LIGHT_TOKENS = LIGHT_THEME.tokens


def detect_system_dark_mode(default: bool = True) -> bool:
    """Detect whether the host OS prefers a dark color scheme.

    Parameters
    ----------
    default : bool, optional
        Fallback value when no ``QGuiApplication`` is running or the OS
        reports an unknown color scheme, by default ``True``.

    Returns
    -------
    bool
        ``True`` if the OS color scheme is dark, ``False`` if light.
    """
    app = QGuiApplication.instance()
    if not isinstance(app, QGuiApplication):
        return default
    scheme = app.styleHints().colorScheme()
    if scheme == Qt.ColorScheme.Dark:
        return True
    if scheme == Qt.ColorScheme.Light:
        return False
    return default


def get_system_theme(default_dark: bool = True) -> Theme:
    """Build the ``"system"`` theme matching the current OS color scheme.

    Parameters
    ----------
    default_dark : bool, optional
        Fallback dark-mode preference when OS detection is unavailable,
        by default ``True``.

    Returns
    -------
    Theme
        A ``Theme`` with ``name="system"`` and tokens matching the OS mode.
    """
    is_dark = detect_system_dark_mode(default=default_dark)
    base_theme = DARK_THEME if is_dark else LIGHT_THEME
    return Theme(
        name="system",
        display_name="System Default",
        is_dark=is_dark,
        palette=base_theme.palette,
        tokens=base_theme.tokens,
    )


def get_builtin_themes() -> dict[str, Theme]:
    """Return a fresh mapping of all bundled ``.toml`` themes plus ``"system"``."""
    themes: dict[str, Theme] = {}

    if THEMES_DIR.is_dir():
        for toml_path in sorted(THEMES_DIR.glob("*.toml")):
            theme = Theme.from_toml_file(toml_path)
            themes[theme.name] = theme

    themes["system"] = get_system_theme()
    return themes
