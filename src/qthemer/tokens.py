"""Pydantic semantic color token models and TOML/JSON theme loaders."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path
from typing import Annotated, Any

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)
from PySide6.QtGui import QColor

DEFAULT_TRACE_COLORS: tuple[str, ...] = (
    "#89b4fa",
    "#a6e3a1",
    "#f9e2af",
    "#f38ba8",
    "#cba6f7",
    "#94e2d5",
)

_TOKEN_ALIASES: dict[str, tuple[str, str]] = {
    "background": ("surface", "background"),
    "surface": ("surface", "base"),
    "surface_alt": ("surface", "alt"),
    "border": ("surface", "border"),
    "text": ("text", "primary"),
    "text_muted": ("text", "muted"),
    "text_disabled": ("text", "disabled"),
    "accent": ("accent", "primary"),
    "accent_hover": ("accent", "hover"),
    "accent_text": ("accent", "text"),
    "selection": ("accent", "selection"),
    "trace": ("status", "trace"),
    "debug": ("status", "debug"),
    "info": ("status", "info"),
    "success": ("status", "success"),
    "warning": ("status", "warning"),
    "error": ("status", "error"),
    "critical": ("status", "critical"),
    "plot_bg": ("plot", "bg"),
    "plot_fg": ("plot", "fg"),
    "plot_grid": ("plot", "grid"),
}


def _validate_qt_color(value: str) -> str:
    """Validate that a string is a valid non-empty Qt color name/hex.

    Parameters
    ----------
    value : str
        Color string (e.g. ``"#1e1e2e"``).

    Returns
    -------
    str
        Validated color string.

    Raises
    ------
    ValueError
        If ``value`` is not a non-empty string or not a valid `QColor`.
    """
    if (
        not isinstance(value, str)
        or not value.strip()
        or not QColor.isValidColorName(value)
    ):
        raise ValueError(f"Invalid color value: '{value!r}'")
    return value


def _resolve_refs(obj: Any, palette: dict[str, Any]) -> Any:
    """Recursively replace palette key names in ``obj`` with their hex values."""
    if isinstance(obj, str):
        key = obj[1:] if obj.startswith("$") else obj
        if key in palette and isinstance(palette[key], str):
            return palette[key]
        return obj
    if isinstance(obj, dict):
        return {k: _resolve_refs(v, palette) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return type(obj)(_resolve_refs(item, palette) for item in obj)
    return obj


ColorStr = Annotated[str, AfterValidator(_validate_qt_color)]


class SurfaceTokens(BaseModel):
    """Surface and border colors for windows, inputs, docks and panels.

    Parameters
    ----------
    background : str
        Main window and dock area background color.
    base: str
        Base surface color for inputs, tables, consoles, and canvases.
    alt: str
        Alternating row, header, or secondary button background color.
    border : str
        Border and divider line color for docks, tabs, and inputs.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    background: ColorStr
    base: ColorStr
    alt: ColorStr
    border: ColorStr


class TextTokens(BaseModel):
    """Typography colors for primary, muted, and disabled text.

    Parameters
    ----------
    primary: str
        Primary foreground text color.
    muted: str
        Secondary or placeholder text color.
    disabled : str
        Disabled widget text color.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    primary: ColorStr
    muted: ColorStr
    disabled: ColorStr


class AccentTokens(BaseModel):
    """Interactive highlight, focus, and selection colors.

    Parameters
    ----------
    primary: str
        Primary interactive highlight and focus color.
    hover : str
        Hover or active state for accent elements.
    text : str
        Foreground text color drawn on top of ``accent`` backgrounds.
    selection : str
        Background color for selected text or list items.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    primary: ColorStr
    hover: ColorStr = ""
    text: ColorStr
    selection: ColorStr

    @model_validator(mode="before")
    @classmethod
    def _default_hover(cls, data: Any) -> Any:
        """Compute ``hover`` from ``primary`` if omitted."""
        if isinstance(data, dict) and not data.get("hover") and data.get("primary"):
            primary_str = data["primary"]
            if isinstance(primary_str, str) and QColor.isValidColorName(primary_str):
                data = {**data, "hover": QColor(primary_str).lighter(115).name()}
        return data


class StatusTokens(BaseModel):
    """
    Semantic status colors for indicators, logs, and alerts.

    Parameters
    ----------
    trace : str
        Color for fine-grained trace logs (defaults to ``text.disabled``).
    debug : str
        Color for debug messages (defaults to ``text.muted``).
    info : str
        Color for informational messages (defaults to ``accent.primary``).
    success : str
        Color for normal/connected/ready states.
    warning : str
        Color for warnings or caution states.
    error : str
        Color for errors or faults.
    critical : str
        Color for critical failures or interlock trips (defaults to ``error``).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    trace: ColorStr
    debug: ColorStr
    info: ColorStr
    success: ColorStr
    warning: ColorStr
    error: ColorStr
    critical: ColorStr


class PlotTokens(BaseModel):
    """Plot and anvas colors (e.g. pyqtgraph, matplotlib).

    Parameters
    ----------
    bg: str
        Background color for scientific plot canvases (e.g. pyqtgraph).
    fg: str
        Foreground color for plot axes, ticks, and labels.
    grid: str
        Grid line color for scientific plots.
    trace_colors : tuple[str, ...]
        Ordered tuple of distinct data trace colors for multi-curve plots.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    bg: ColorStr
    fg: ColorStr
    grid: ColorStr
    trace_colors: tuple[ColorStr, ...] = Field(
        default=DEFAULT_TRACE_COLORS, min_length=1
    )


class ColorTokens(BaseModel):
    """Grouped semantic color tokens with automatic defaults for ``plot``."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    surface: SurfaceTokens
    text: TextTokens
    accent: AccentTokens
    status: StatusTokens
    plot: PlotTokens

    @model_validator(mode="before")
    @classmethod
    def _populate_plot_defaults(cls, data: Any) -> Any:
        """Fill in missing ``plot`` tokens from ``surface`` and ``text``."""
        if not isinstance(data, dict):
            return data

        surface_raw = data.get("surface")
        text_raw = data.get("text")
        accent_raw = data.get("accent")
        status_raw = data.get("status")
        plot_raw = data.get("plot") or {}

        surf_base = (
            surface_raw.base
            if isinstance(surface_raw, SurfaceTokens)
            else (surface_raw.get("base") if isinstance(surface_raw, dict) else None)
        )
        surf_alt = (
            surface_raw.alt
            if isinstance(surface_raw, SurfaceTokens)
            else (surface_raw.get("alt") if isinstance(surface_raw, dict) else None)
        )
        txt_primary = (
            text_raw.primary
            if isinstance(text_raw, TextTokens)
            else (text_raw.get("primary") if isinstance(text_raw, dict) else None)
        )
        txt_muted = (
            text_raw.muted
            if isinstance(text_raw, TextTokens)
            else (text_raw.get("muted") if isinstance(text_raw, dict) else None)
        )
        txt_disabled = (
            text_raw.disabled
            if isinstance(text_raw, TextTokens)
            else (text_raw.get("disabled") if isinstance(text_raw, dict) else None)
        )
        acc_primary = (
            accent_raw.primary
            if isinstance(accent_raw, AccentTokens)
            else (accent_raw.get("primary") if isinstance(accent_raw, dict) else None)
        )
        result = dict(data)

        # Populate optional status fields (trace, debug, info, critical)
        if isinstance(status_raw, dict):
            merged_status = dict(status_raw)
            if "trace" not in merged_status and txt_disabled is not None:
                merged_status["trace"] = txt_disabled
            if "debug" not in merged_status and txt_muted is not None:
                merged_status["debug"] = txt_muted
            if "info" not in merged_status and acc_primary is not None:
                merged_status["info"] = acc_primary
            if "critical" not in merged_status and "error" in merged_status:
                merged_status["critical"] = merged_status["error"]
            result["status"] = merged_status

        # Populate optional plot fields (bg, fg, grid)
        if isinstance(plot_raw, dict):
            merged_plot = dict(plot_raw)
            if "bg" not in merged_plot and surf_base is not None:
                merged_plot["bg"] = surf_base
            if "fg" not in merged_plot and txt_primary is not None:
                merged_plot["fg"] = txt_primary
            if "grid" not in merged_plot and surf_alt is not None:
                merged_plot["grid"] = surf_alt
            result["plot"] = merged_plot
        return result

    @property
    def trace_colors(self) -> tuple[str, ...]:
        """Convenience accessor for ``self.plot.trace_colors``."""
        return self.plot.trace_colors

    def get(self, token_name: str) -> str:
        """Return the hex color string for a dotted path or alias name.

        Supports both dotted paths (e.g. ``"surface.base"``, ``"text.primary"``,
        ``"plot.bg"``) and shorthand aliases (e.g. ``"background"``, ``"surface"``,
        ``"accent"``, ``"plot_bg"``).

        Parameters
        ----------
        token_name : str
            Dotted token path or shorthand alias.

        Returns
        -------
        str
            Hex color string.

        Raises
        ------
        KeyError
            If ``token_name`` is unknown or does not resolve to a single color string.
        """
        if token_name in _TOKEN_ALIASES:
            group_name, field_name = _TOKEN_ALIASES[token_name]

        elif "." in token_name:
            parts = token_name.split(".", maxsplit=1)
            group_name, field_name = parts[0], parts[1]

        else:
            raise KeyError(f"Unknown single-color token: {token_name!r}")

        if field_name == "trace_colors":
            raise KeyError(f"Unknown single-color token: {token_name!r}")

        group = getattr(self, group_name, None)
        if group is None or not hasattr(group, field_name):
            raise KeyError(f"Unknown single-color token: {token_name!r}")

        value = getattr(group, field_name)
        if not isinstance(value, str):
            raise KeyError(f"Unknown single-color token: {token_name!r}")

        return value

    def get_qcolor(self, token_name: str) -> QColor:
        """Return a ``QColor`` instance for a dotted path or alias name."""
        return QColor(self.get(token_name))

    def to_dict(self) -> dict[str, Any]:
        """Serialize tokens to a plain dictionary with ``trace_colors`` as a list."""
        data = self.model_dump()
        data["plot"]["trace_colors"] = list(self.plot.trace_colors)
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ColorTokens:
        """Validate and construct ``ColorTokens`` from a nested dictionary."""
        return cls.model_validate(data)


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

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    display_name: str
    is_dark: bool
    palette: dict[str, ColorStr] = Field(default_factory=dict)
    tokens: ColorTokens

    @model_validator(mode="before")
    @classmethod
    def _resolve_palette_references(cls, data: Any) -> Any:
        """Resolve any ``[palette]`` color names referenced inside ``[tokens]``."""
        if not isinstance(data, dict):
            return data
        palette_raw = data.get("palette")
        tokens_raw = data.get("tokens")

        if (
            isinstance(palette_raw, dict)
            and palette_raw
            and isinstance(tokens_raw, dict)
        ):
            return {**data, "tokens": _resolve_refs(tokens_raw, palette_raw)}
        return data

    @field_validator("name", "display_name")
    @classmethod
    def _validate_non_empty(cls, value: str) -> str:
        """Ensure ``name`` and ``dispay_name`` are non-empty strings."""
        if not value or not value.strip():
            raise ValueError("Theme name and display_name must be non-empty strings")
        return value

    def to_dict(self) -> dict[str, Any]:
        """Serialize theme to a JSON-compatible dictionary.

        Returns
        -------
        dict[str, Any]
            Dictionary containing theme metadata and nested token dictionary.
        """
        return {
            "name": self.name,
            "display_name": self.display_name,
            "is_dark": self.is_dark,
            "palette": self.palette,
            "tokens": self.tokens.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Theme:
        """Validate and construct a ``Theme`` from a dictionary."""
        return cls.model_validate(data)

    @classmethod
    def from_toml_file(cls, path: str | Path) -> Theme:
        """Load a ``Theme`` from a TOML file on disk.

        Parameters
        ----------
        path: str | Path
             Path to the ``.toml`` theme definition file.

        Returns
        -------
        Theme
            Validated ``Theme`` instance.
        """
        file_path = Path(path)
        if not file_path.is_file():
            raise FileNotFoundError(f"Theme TOML file not found: {file_path}")
        raw = tomllib.loads(file_path.read_text(encoding="utf-8"))
        return cls.from_dict(raw)

    @classmethod
    def from_json_file(cls, path: str | Path) -> Theme:
        """Load a ``Theme`` from a JSON file on disk.

        Parameters
        ----------
        path : str | Path
            Path to the JSON theme definition file.

        Returns
        -------
        Theme
            Loaded and validated ``Theme`` instance.

        Raises
        ------
        FileNotFoundError
            If the specified file does not exist.
        TypeError
            If the file does not contain a dictionary at the top level.
        """
        file_path = Path(path)
        if not file_path.is_file():
            raise FileNotFoundError(f"Theme JSON file not found: {file_path}")
        raw = json.loads(file_path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise TypeError(
                f"Expected JSON object in {file_path}, got {type(raw).__name__}"
            )
        return cls.from_dict(raw)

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
            return cls.from_toml_file(file_path)

        elif suffix == ".json":
            return cls.from_json_file(file_path)

        else:
            raise ValueError(
                f"Unsupported theme file extension '{suffix!r}' for {file_path}. "
                "Expected '.toml' or '.json'."
            )
