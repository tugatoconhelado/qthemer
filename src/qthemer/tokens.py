"""Pydantic semantic color token models.

Defines strongly-typed, immutable token hierarchies for surface backgrounds,
typography, accents, status indicators, and scientific plot canvases used by
qthemer themes.
"""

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
    """Validate that a string is a valid non-empty Qt color name or hex code.

    Parameters
    ----------
    value : str
        Color string to validate (e.g., ``"#1e1e2e"``, ``"red"``, ``"#rgba"``).

    Returns
    -------
    str
        The validated color string unaltered.

    Raises
    ------
    ValueError
        If ``value`` is not a non-empty string or if ``QColor.isValidColorName``
        evaluates to ``False``.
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
    """Surface and border colors for windows, inputs, docks, and panels.

    Parameters
    ----------
    background : str
        Main window and dock area background color.
    base : str
        Base surface color for inputs, tables, consoles, and canvases.
    alt : str
        Alternating row, header, or secondary button background color.
    border : str
        Border and divider line color for docks, tabs, and inputs.
    border_focus : str, default=""
        Border color applied when an input widget has keyboard focus.
        Defaults to ``border`` if omitted in dictionary input.

    Attributes
    ----------
    background : str
        Main window and dock area background color.
    base : str
        Base surface color for inputs, tables, consoles, and canvases.
    alt : str
        Alternating row, header, or secondary button background color.
    border : str
        Border and divider line color for docks, tabs, and inputs.
    border_focus : str
        Border color applied when an input widget has keyboard focus.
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
        """Default ``border_focus`` to ``border`` if not explicitly provided.

        Parameters
        ----------
        data : Any
            Raw input data passed to the model validator.

        Returns
        -------
        Any
            Data dictionary with ``border_focus`` populated, or original data.
        """
        if isinstance(data, dict) and "border_focus" not in data and "border" in data:
            data = {**data, "border_focus": data["border"]}
        return data


class TextTokens(BaseModel):
    """Typography colors for primary, muted, and disabled text.

    Parameters
    ----------
    primary : str
        Primary foreground text color for high-contrast reading.
    muted : str
        Secondary, placeholder, or de-emphasized helper text color.
    disabled : str
        Text color for disabled widgets and inactive controls.

    Attributes
    ----------
    primary : str
        Primary foreground text color for high-contrast reading.
    muted : str
        Secondary, placeholder, or de-emphasized helper text color.
    disabled : str
        Text color for disabled widgets and inactive controls.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    primary: ColorStr
    muted: ColorStr
    disabled: ColorStr


class AccentTokens(BaseModel):
    """Interactive highlight, focus, and selection colors.

    Parameters
    ----------
    primary : str
        Primary interactive highlight and focus indicator color.
    hover : str, default=""
        Hover state color for accent buttons and interactive elements.
        If omitted, automatically computed as a 115% lighter shade of
        ``primary``.
    text : str
        Foreground text color drawn on top of ``primary`` accent backgrounds.
    selection : str
        Background color for selected text or highlighted list items.

    Attributes
    ----------
    primary : str
        Primary interactive highlight and focus indicator color.
    hover : str
        Hover state color for accent buttons and interactive elements.
    text : str
        Foreground text color drawn on top of ``primary`` accent backgrounds.
    selection : str
        Background color for selected text or highlighted list items.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    primary: ColorStr
    hover: ColorStr = ""
    text: ColorStr
    selection: ColorStr

    @model_validator(mode="before")
    @classmethod
    def _default_hover(cls, data: Any) -> Any:
        """Compute ``hover`` from ``primary`` if omitted.

        Parameters
        ----------
        data : Any
            Raw input data passed to the model validator.

        Returns
        -------
        Any
            Data dictionary with ``hover`` populated if missing, or original data.
        """
        if isinstance(data, dict) and "hover" not in data and "primary" in data:
            primary_str = data["primary"]
            if isinstance(primary_str, str) and QColor.isValidColorName(primary_str):
                data = {
                    **data,
                    "hover": QColor(primary_str).lighter(115).name(),
                }
        return data


class StatusTokens(BaseModel):
    """Semantic status colors for indicators, logs, and alerts.

    Parameters
    ----------
    trace : str
        Color for fine-grained trace logs (falls back to ``text.disabled``
        when populated by ``ColorTokens``).
    debug : str
        Color for debug-level messages (falls back to ``text.muted`` when
        populated by ``ColorTokens``).
    info : str
        Color for informational notices (falls back to ``accent.primary`` when
        populated by ``ColorTokens``).
    success : str
        Color for normal, connected, or ready states.
    warning : str
        Color for warnings or cautionary states.
    error : str
        Color for errors, failures, or broken states.
    critical : str
        Color for severe failures or interlock trips (falls back to ``error``
        when populated by ``ColorTokens``).

    Attributes
    ----------
    trace : str
        Color for fine-grained trace logs.
    debug : str
        Color for debug-level messages.
    info : str
        Color for informational notices.
    success : str
        Color for normal, connected, or ready states.
    warning : str
        Color for warnings or cautionary states.
    error : str
        Color for errors, failures, or broken states.
    critical : str
        Color for severe failures or interlock trips.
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
    """Scientific plot and canvas colors (e.g. pyqtgraph, matplotlib).

    Parameters
    ----------
    bg : str
        Background color for plot canvases.
    fg : str
        Foreground color for plot text, tick labels, axis titles, and legends.
    grid : str
        Grid line color for scientific plots.
    axis : str, default=""
        Color for plot axis spines and tick marks. When constructed via
        ``ColorTokens``, defaults to ``text.muted``; when constructed directly,
        defaults to ``fg``.
    trace_colors : tuple[str, ...], default=DEFAULT_TRACE_COLORS
        Ordered sequence of distinct data trace colors for multi-curve plots.

    Attributes
    ----------
    bg : str
        Background color for plot canvases.
    fg : str
        Foreground color for plot text, tick labels, axis titles, and legends.
    grid : str
        Grid line color for scientific plots.
    axis : str
        Color for plot axis spines and tick marks.
    trace_colors : tuple[str, ...]
        Ordered sequence of distinct data trace colors for multi-curve plots.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    bg: ColorStr
    fg: ColorStr
    grid: ColorStr
    axis: ColorStr = ""
    trace_colors: tuple[ColorStr, ...] = Field(
        default=DEFAULT_TRACE_COLORS, min_length=1
    )

    @model_validator(mode="before")
    @classmethod
    def _default_axis(cls, data: Any) -> Any:
        """Default ``axis`` to ``fg`` when constructed standalone without ``axis``."""
        if isinstance(data, dict) and "axis" not in data and "fg" in data:
            data = {**data, "axis": data["fg"]}
        return data

    def trace_color(self, index: int) -> str:
        """Return the trace hex color at ``index``, wrapping modulo palette length.

        Parameters
        ----------
        index : int
            Zero-based series index.

        Returns
        -------
        str
            Hex color string from ``trace_colors``.
        """
        return self.trace_colors[index % len(self.trace_colors)]


class ColorTokens(BaseModel):
    """Grouped semantic color tokens with automatic fallbacks for status and plot.

    Parameters
    ----------
    surface : SurfaceTokens or dict
        Surface and border token group.
    text : TextTokens or dict
        Typography token group.
    accent : AccentTokens or dict
        Interactive highlight and selection token group.
    status : StatusTokens or dict
        Status indicator and alert token group.
    plot : PlotTokens or dict
        Scientific plot canvas token group.

    Attributes
    ----------
    surface : SurfaceTokens
        Surface and border token group.
    text : TextTokens
        Typography token group.
    accent : AccentTokens
        Interactive highlight and selection token group.
    status : StatusTokens
        Status indicator and alert token group.
    plot : PlotTokens
        Scientific plot canvas token group.

    Notes
    -----
    When constructing ``ColorTokens`` from a dictionary, omitted ``status``
    and ``plot`` values automatically inherit from ``surface``, ``text``,
    and ``accent``:
    - ``status.trace`` defaults to ``text.disabled``
    - ``status.debug`` defaults to ``text.muted``
    - ``status.info`` defaults to ``accent.primary``
    - ``status.critical`` defaults to ``status.error``
    - ``plot.bg`` defaults to ``surface.base``
    - ``plot.fg`` defaults to ``text.primary``
    - ``plot.grid`` defaults to ``surface.alt``
    - ``plot.axis`` defaults to ``text.muted``

    Examples
    --------
    >>> tokens = ColorTokens(
    ...     surface={
    ...         "background": "#1e1e2e",
    ...         "base": "#181825",
    ...         "alt": "#313244",
    ...         "border": "#45475a",
    ...     },
    ...     text={
    ...         "primary": "#cdd6f4",
    ...         "muted": "#a6adc8",
    ...         "disabled": "#6c7086",
    ...     },
    ...     accent={
    ...         "primary": "#cba6f7",
    ...         "text": "#11111b",
    ...         "selection": "#585b70",
    ...     },
    ...     status={
    ...         "success": "#a6e3a1",
    ...         "warning": "#f9e2af",
    ...         "error": "#f38ba8",
    ...     },
    ...     plot={},
    ... )
    >>> tokens.get("surface.background")
    '#1e1e2e'
    >>> tokens.plot.bg
    '#181825'
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    surface: SurfaceTokens
    text: TextTokens
    accent: AccentTokens
    status: StatusTokens
    plot: PlotTokens

    @model_validator(mode="before")
    @classmethod
    def _populate_plot_defaults(cls, data: Any) -> Any:
        """Fill in missing ``status`` and ``plot`` tokens from ``surface`` and ``text``.

        Parameters
        ----------
        data : Any
            Raw input dictionary before Pydantic field validation.

        Returns
        -------
        Any
            Dictionary with defaulted token entries populated.
        """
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
                ("axis", _val(text, "muted")),
            ):
                if fallback is not None:
                    merged_plot.setdefault(key, fallback)
            result["plot"] = merged_plot

        return result

    @property
    def trace_colors(self) -> tuple[str, ...]:
        """tuple[str, ...] : Convenience accessor for ``self.plot.trace_colors``."""
        return self.plot.trace_colors

    def get(self, token_name: str) -> str:
        """Return the hex color string for a dotted token path.

        Parameters
        ----------
        token_name : str
            Dotted token path formatted as ``"<group>.<field>"`` (e.g.,
            ``"surface.background"``, ``"text.primary"``, ``"accent.primary"``,
            ``"plot.bg"``).

        Returns
        -------
        str
            Hex color string corresponding to the requested token.

        Raises
        ------
        KeyError
            If ``token_name`` does not correspond to a valid token group and
            field, or if the field does not resolve to a string color value.

        Examples
        --------
        >>> tokens.get("surface.base")
        '#181825'
        >>> tokens.get("accent.primary")
        '#cba6f7'
        """
        group_name, _sep, field_name = token_name.partition(".")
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
