"""Theme data model and deserialization utilities.

Provides the ``Theme`` model representing a complete application theme,
including metadata, palette definitions, and semantic color tokens, as well
as loading functions for TOML and JSON files.
"""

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
    """Recursively replace palette key references in ``obj`` with their hex values.

    Parameters
    ----------
    obj : Any
        A string, list, dictionary, or primitive value. String values prefixed
        with ``"$"`` (e.g. ``"$base"``) are looked up in ``palette``.
    palette : dict[str, Any]
        Mapping from color names (without the ``"$"`` prefix) to hex color strings.

    Returns
    -------
    Any
        Data structure with all ``"$name"`` references replaced by concrete hex colors.

    Raises
    ------
    ValueError
        If a reference of the form ``"$key"`` is encountered but ``key`` is not
        defined in ``palette``.
    """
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

    A theme contains metadata (name, human-readable display name, dark/light
    classification), an optional base palette mapping names to hex colors, and
    a structured ``ColorTokens`` tree for styling surfaces, text, accents,
    status badges, and plots.

    Parameters
    ----------
    name : str
        Unique identifier key for the theme (e.g., ``"catppuccin_mocha"``,
        ``"nord"``).
    display_name : str
        Human-readable label for menus, dialogs, and comboboxes (e.g.,
        ``"Catppuccin Mocha"``).
    is_dark : bool
        Whether this is a dark theme, used by dark/light toggling logic.
    palette : dict[str, str], default={}
        Optional mapping of color names to hex codes. Tokens in the theme
        file may reference palette entries using ``"$<name>"`` syntax.
    tokens : ColorTokens or dict
        Semantic color tokens defining surface, text, accent, status, and
        plot styling.

    Attributes
    ----------
    name : str
        Unique identifier key for the theme.
    display_name : str
        Human-readable label.
    is_dark : bool
        Whether this is a dark theme.
    palette : dict[str, str]
        Underlying base color palette mapping.
    tokens : ColorTokens
        Strongly-typed semantic color tokens.

    Examples
    --------
    >>> theme = Theme.from_dict({
    ...     "name": "custom_dark",
    ...     "display_name": "Custom Dark",
    ...     "is_dark": True,
    ...     "palette": {"bg": "#121212", "fg": "#ffffff"},
    ...     "tokens": {
    ...         "surface": {
    ...             "background": "$bg",
    ...             "base": "$bg",
    ...             "alt": "#222222",
    ...             "border": "#333333",
    ...         },
    ...         "text": {
    ...             "primary": "$fg",
    ...             "muted": "#888888",
    ...             "disabled": "#555555",
    ...         },
    ...         "accent": {
    ...             "primary": "#336699",
    ...             "text": "#ffffff",
    ...             "selection": "#224466",
    ...         },
    ...         "status": {
    ...             "success": "#00aa00",
    ...             "warning": "#ffaa00",
    ...             "error": "#ff0000",
    ...         },
    ...     },
    ... })
    >>> theme.get_color("surface.background")
    '#121212'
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
        """Resolve any ``[palette]`` color names referenced inside ``[tokens]``.

        Parameters
        ----------
        data : Any
            Raw data dictionary passed before field validation.

        Returns
        -------
        Any
            Dictionary with all ``"$palette_key"`` references in ``tokens``
            replaced with concrete hex color strings.
        """
        if not isinstance(data, dict):
            return data
        palette_raw = data.get("palette", {})
        tokens_raw = data.get("tokens")

        if isinstance(palette_raw, dict) and isinstance(tokens_raw, dict):
            return {**data, "tokens": _resolve_refs(tokens_raw, palette_raw)}
        return data

    def to_dict(self) -> dict[str, Any]:
        """Serialize the theme to a JSON-compatible dictionary.

        Returns
        -------
        dict[str, Any]
            Dictionary containing theme metadata, palette, and nested token
            dictionaries.

        Examples
        --------
        >>> theme_dict = theme.to_dict()
        >>> theme_dict["name"]
        'custom_dark'
        """
        return self.model_dump(mode="json", exclude_none=True, by_alias=True)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Theme:
        """Validate and construct a ``Theme`` from a dictionary.

        Parameters
        ----------
        data : dict[str, Any]
            Dictionary matching the ``Theme`` schema, optionally using
            ``"$name"`` palette references in the ``tokens`` block.

        Returns
        -------
        Theme
            Validated, immutable ``Theme`` instance.

        Raises
        ------
        pydantic.ValidationError
            If required fields are missing or token values are invalid.
        ValueError
            If an unresolved palette reference is found.
        """
        return cls.model_validate(data)

    @classmethod
    def from_file(cls, file: str | Path) -> Theme:
        """Load and validate a ``Theme`` from a ``.toml`` or ``.json`` file.

        Parameters
        ----------
        file : str or pathlib.Path
            Path to the theme configuration file on disk.

        Returns
        -------
        Theme
            Loaded and validated ``Theme`` instance.

        Raises
        ------
        FileNotFoundError
            If ``file`` does not exist or is not a file.
        ValueError
            If the file extension is not ``.toml`` or ``.json``, or if
            palette references cannot be resolved.
        pydantic.ValidationError
            If the file content fails schema validation.

        Examples
        --------
        >>> theme = Theme.from_file("resources/themes/catppuccin_mocha.toml")
        >>> theme.name
        'catppuccin_mocha'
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
        """Return the hex color string for a semantic token or palette entry.

        Parameters
        ----------
        token_name : str
            Semantic token path (e.g., ``"surface.background"``,
            ``"accent.primary"``, ``"text.muted"``) or a raw palette color name
            (e.g., ``"mauve"``, ``"base"``).

        Returns
        -------
        str
            Hex color string (e.g., ``"#1e1e2e"``).

        Raises
        ------
        KeyError
            If ``token_name`` is neither a valid semantic token nor a key in
            the theme's ``palette`` mapping.

        Examples
        --------
        >>> theme.get_color("surface.background")
        '#1e1e2e'
        >>> theme.get_color("mauve")
        '#cba6f7'
        """
        try:
            return self.tokens.get(token_name)
        except KeyError:
            if token_name in self.palette:
                return self.palette[token_name]
            raise KeyError(f"Unknown token or palette color: {token_name!r}") from None

    def get_qcolor(self, token_name: str) -> QColor:
        """Return a PySide6 ``QColor`` object for a semantic token or palette entry.

        Parameters
        ----------
        token_name : str
            Semantic token path (e.g., ``"surface.background"``,
            ``"accent.primary"``) or palette color name.

        Returns
        -------
        PySide6.QtGui.QColor
            Constructed ``QColor`` object matching the resolved hex color.

        Raises
        ------
        KeyError
            If ``token_name`` is neither a valid semantic token nor a key in
            the theme's ``palette`` mapping.

        Examples
        --------
        >>> qcolor = theme.get_qcolor("accent.primary")
        >>> qcolor.isValid()
        True
        """
        return QColor(self.get_color(token_name))

    def get_trace_color(self, index: int) -> str:
        """Return the hex color string for a plot trace at ``index``.

        Wraps modulo the length of ``tokens.plot.trace_colors``, making it safe
        to call for arbitrary zero-based series indices.

        Parameters
        ----------
        index : int
            Zero-based data series index.

        Returns
        -------
        str
            Hex color string from ``tokens.plot.trace_colors``.

        Examples
        --------
        >>> theme.get_trace_color(0)
        '#89b4fa'
        """
        return self.tokens.plot.trace_color(index)

    def get_trace_qcolor(self, index: int) -> QColor:
        """Return a PySide6 ``QColor`` for a plot trace at ``index``.

        Wraps modulo the length of ``tokens.plot.trace_colors``.

        Parameters
        ----------
        index : int
            Zero-based data series index.

        Returns
        -------
        PySide6.QtGui.QColor
            Constructed ``QColor`` matching ``get_trace_color(index)``.

        Examples
        --------
        >>> qcolor = theme.get_trace_qcolor(0)
        >>> qcolor.isValid()
        True
        """
        return QColor(self.get_trace_color(index))

    @classmethod
    def get_builtin_themes(cls) -> dict[str, Theme]:
        """Return a mapping of all bundled built-in themes.

        Scans the package's ``resources/themes/`` directory for ``.toml`` theme
        files and loads them into memory.

        Returns
        -------
        dict[str, Theme]
            Dictionary mapping theme identifiers (e.g. ``"catppuccin_mocha"``)
            to validated ``Theme`` instances.

        Examples
        --------
        >>> themes = Theme.get_builtin_themes()
        >>> "catppuccin_mocha" in themes
        True
        """
        themes: dict[str, Theme] = {}

        if _THEMES_DIR.is_dir():
            for toml_path in sorted(_THEMES_DIR.glob("*.toml")):
                theme = cls.from_file(toml_path)
                themes[theme.name] = theme

        return themes
