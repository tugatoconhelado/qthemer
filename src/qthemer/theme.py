from __future__ import annotations

import json
import tomllib
from pathlib import Path
from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)
from PySide6.QtGui import QColor

from qthemer.tokens import ColorStr, ColorTokens

_THEMES_DIR = Path(__file__).resolve().parent / "resources" / "themes"
DEFAULT_DARK_THEME = "catppuccin_mocha"
DEFAULT_LIGHT_THEME = "catppuccin_latte"


def _resolve_refs(obj: Any, palette: dict[str, Any]) -> Any:
    """Recursively replace palette key names in ``obj`` with their hex values."""
    if isinstance(obj, str):
        if obj.startswith("$"):
            key = obj[1:]

            if key not in palette:
                raise ValueError(
                    f"Undefined palette reference: '{obj}'. "
                    f"Make sure '{key}' is defined under [palette]."
                )

            return palette[key]
        return obj

    if isinstance(obj, dict):
        return {k: _resolve_refs(v, palette) for k, v in obj.items()}

    if isinstance(obj, (list, tuple)):
        return type(obj)(_resolve_refs(item, palette) for item in obj)

    return obj


class Theme(BaseModel):
    """Complete theme definition combining metadata and grouped ``ColorTokens``.

    Parameters
    ----------
    name: str
        Unique identifier key (e.g. ``"dark"``, ``"light"``).
    display_name: str
        Human-readable label for the theme (e.g. ``"Dark Theme"``).
        To be used in menus and comboboxes.
    is_dark: bool
        Whether this is a dark theme, used by quick-toggle logic.
    tokens: ColorTokens
        Semantic color tokens values for this theme.
    """

    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1)
    display_name: str = Field(min_length=1)
    is_dark: bool
    palette: dict[str, ColorStr] = Field(default_factory=dict)
    tokens: ColorTokens

    @model_validator(mode="before")
    @classmethod
    def _resolve_palette_references(cls, data: Any) -> Any:
        """Resolve any ``[palette]`` color names referenced inside ``[tokens]``."""
        if not isinstance(data, dict):
            return data
        palette_raw = data.get("palette", {})
        tokens_raw = data.get("tokens")

        if isinstance(palette_raw, dict) and isinstance(tokens_raw, dict):
            return {**data, "tokens": _resolve_refs(tokens_raw, palette_raw)}
        return data

    def to_dict(self) -> dict[str, Any]:
        """Serialize theme to a JSON-compatible dictionary.

        Returns
        -------
        dict[str, Any]
            Dictionary containing theme metadata and nested token dictionary.
        """
        return self.model_dump(mode="json", exclude_none=True, by_alias=True)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Theme:
        """Validate and construct a ``Theme`` from a dictionary."""
        return cls.model_validate(data)

    @classmethod
    def from_file(cls, file: str | Path) -> Theme:
        """Load a ``Theme`` from a ``.toml`` or a ``.json`` file based on extension.

        Parameters
        ----------
        file : str | Path
            Path to the theme definition file.

        Returns
        -------
        Theme
            Loaded and validated ``Theme`` instance.
        """
        file_path = Path(file)
        if not file_path.is_file():
            raise FileNotFoundError(f"Theme file not found: {file_path}")

        suffix = file_path.suffix.lower()
        if suffix == ".toml":
            raw = tomllib.loads(file_path.read_text(encoding="utf-8"))
        elif suffix == ".json":
            raw = json.loads(file_path.read_text(encoding="utf-8"))
        else:
            raise ValueError(
                f"Unsupported theme file extension '{suffix!r}' for {file_path}. "
                "Expected '.toml' or '.json'."
            )

        return cls.from_dict(raw)

    def get_color(self, token_name: str) -> str:
        """Return the hex color string for ``token_name`` in the active theme.

        Parameters
        ----------
        token_name : str
            Semantic token name (e.g. ``"surface.background"``, ``"accent.primary"``)
            or palette color name (e.g. ``"mauve"``).

        Returns
        -------
        str
            Hex color string.
        """
        try:
            return self.tokens.get(token_name)
        except KeyError:
            if token_name in self.palette:
                return self.palette[token_name]
            raise KeyError(f"Unknown token or palette color: {token_name!r}")

    def get_qcolor(self, token_name: str) -> QColor:
        """Return a ``QColor`` for ``token_name`` in the active theme.
        Parameters
        ----------
        token_name : str
            Semantic token name (e.g. ``"surface.background"``, ``"accent.primary"``)
            or palette color name.
        Returns
        -------
        QColor
            Constructed ``QColor`` object.
        """
        return QColor(self.get_color(token_name))

    @classmethod
    def get_builtin_themes(cls) -> dict[str, Theme]:
        """Return a fresh mapping of all bundled ``.toml`` themes."""
        themes: dict[str, Theme] = {}

        if _THEMES_DIR.is_dir():
            for toml_path in sorted(_THEMES_DIR.glob("*.toml")):
                theme = cls.from_file(toml_path)
                themes[theme.name] = theme

        return themes
