"""Built-in themes."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication

from qthemer.theme import Theme

THEMES_DIR = Path(__file__).resolve().parent / "themes"
DEFAULT_DARK_THEME = "catppuccin_mocha"
DEFAULT_LIGHT_THEME = "catppuccin_latte"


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


def get_builtin_themes() -> dict[str, Theme]:
    """Return a fresh mapping of all bundled ``.toml`` themes plus ``"system"``."""
    themes: dict[str, Theme] = {}

    if THEMES_DIR.is_dir():
        for toml_path in sorted(THEMES_DIR.glob("*.toml")):
            theme = Theme.from_file(toml_path)
            themes[theme.name] = theme

    return themes
