"""Pydantic semantic color token models."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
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
    border_focus: ColorStr = ""

    @model_validator(mode="before")
    @classmethod
    def _default_border_focus(cls, data: Any) -> Any:
        if isinstance(data, dict) and "border_focus" not in data and "border" in data:
            data = {**data, "border_focus": data["border"]}
        return data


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
        if isinstance(data, dict) and "hover" not in data and "primary" in data:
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

        def _val(group: Any, key: str) -> Any:
            return (
                getattr(group, key, None)
                if isinstance(group, BaseModel)
                else (group.get(key) if isinstance(group, dict) else None)
            )

        surface, text, accent = (
            data.get("surface"),
            data.get("text"),
            data.get("accent"),
        )
        result = dict(data)
        if isinstance(status := data.get("status"), dict):
            merged_status = dict(status)
            for key, fallback in (
                ("trace", _val(text, "disabled")),
                ("debug", _val(text, "muted")),
                ("info", _val(accent, "primary")),
                ("critical", merged_status.get("error")),
            ):
                if fallback is not None:
                    merged_status.setdefault(key, fallback)
            result["status"] = merged_status

        if isinstance(plot := data.get("plot", {}), dict):
            merged_plot = dict(plot)
            for key, fallback in (
                ("bg", _val(surface, "base")),
                ("fg", _val(text, "primary")),
                ("grid", _val(surface, "alt")),
            ):
                if fallback is not None:
                    merged_plot.setdefault(key, fallback)
            result["plot"] = merged_plot

        return result

    @property
    def trace_colors(self) -> tuple[str, ...]:
        """Convenience accessor for ``self.plot.trace_colors``."""
        return self.plot.trace_colors

    def get(self, token_name: str) -> str:
        """Return the hex color string for a dotted token path.

        Parameters
        ----------
        token_name : str
            Dotted token path (e.g. ``"surface.background"``, ``"text.primary"``,
            ``"accent.primary"``, ``"plot.bg"``).

        Returns
        -------
        str
            Hex color string.

        Raises
        ------
        KeyError
            If ``token_name`` is unknown or does not resolve to a single color string.
        """
        group_name, sep, field_name = token_name.partition(".")
        group = (
            getattr(self, group_name, None)
            if group_name in type(self).model_fields
            else None
        )
        value = (
            getattr(group, field_name, None)
            if isinstance(group, BaseModel) and field_name in type(group).model_fields
            else None
        )
        if not isinstance(value, str):
            raise KeyError(f"Unknown QSS token: {token_name!r}")
        return value

    def get_qcolor(self, token_name: str) -> QColor:
        """Return a ``QColor`` instance for a dotted token path."""
        return QColor(self.get(token_name))
