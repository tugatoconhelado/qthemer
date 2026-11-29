"""Matplotlib theming adapter, ``rcParams`` builder, and live Figure restyler.

Provides both global/context ``rcParams`` generation and live runtime retheming
for embedded Matplotlib Qt canvases (``FigureCanvasQTAgg`` / ``FigureCanvasBase``),
``Figure`` objects, ``Axes`` objects, and ``NavigationToolbar2QT`` toolbars.

``matplotlib`` is imported lazily so ``qthemer`` remains usable without it.
"""

from __future__ import annotations

import sys
from typing import Any

from qthemer.theme import Theme


def _require_matplotlib() -> tuple[Any, Any]:
    """Import and return ``(matplotlib, cycler)``, raising a helpful error if absent."""
    try:
        import matplotlib as mpl
        from cycler import cycler
    except ImportError as exc:
        raise ImportError(
            "matplotlib is required for Matplotlib plot theming. "
            "Install it with `pip install qthemer[matplotlib]` "
            "or `pip install matplotlib`."
        ) from exc
    return mpl, cycler


def build_matplotlib_rcparams(
    theme: Theme,
    *,
    match_window_bg: bool = True,
    theme_savefig: bool = False,
) -> dict[str, Any]:
    """Build a Matplotlib ``rcParams`` dictionary from ``theme``.

    Suitable for passing to ``matplotlib.rcParams.update(...)`` or
    ``with matplotlib.rc_context(...):``.

    Parameters
    ----------
    theme : Theme
        Theme definition providing ``plot`` and ``surface`` color tokens.
    match_window_bg : bool, default=True
        If ``True``, maps ``figure.facecolor`` and ``figure.edgecolor`` to
        ``tokens.surface.window`` so embedded figures blend seamlessly into
        surrounding Qt panels while ``axes.facecolor`` uses ``tokens.plot.background``.
        If ``False``, maps both figure and axes backgrounds to
        ``tokens.plot.background``.
    theme_savefig : bool, default=False
        If ``True``, also sets ``savefig.facecolor`` and ``savefig.edgecolor``
        to match ``figure.facecolor``. Defaults to ``False`` so exported
        publication figures are not unexpectedly darkened.

    Returns
    -------
    dict[str, Any]
        Mapping of Matplotlib ``rcParams`` keys to resolved color values and
        the ``axes.prop_cycle`` cycler.
    """
    _mpl, cycler = _require_matplotlib()
    plot = theme.tokens.plot
    surface = theme.tokens.surface
    fig_bg = surface.window if match_window_bg else plot.background

    params: dict[str, Any] = {
        "figure.facecolor": fig_bg,
        "figure.edgecolor": fig_bg,
        "axes.facecolor": plot.background,
        "axes.edgecolor": plot.axis,
        "axes.labelcolor": plot.foreground,
        "axes.titlecolor": plot.foreground,
        "axes.prop_cycle": cycler(color=list(plot.trace_colors)),
        "text.color": plot.foreground,
        "xtick.color": plot.axis,
        "ytick.color": plot.axis,
        "xtick.labelcolor": plot.foreground,
        "ytick.labelcolor": plot.foreground,
        "grid.color": plot.grid,
        "legend.facecolor": surface.control,
        "legend.edgecolor": surface.border,
        "legend.labelcolor": plot.foreground,
        "patch.edgecolor": plot.axis,
    }
    if theme_savefig:
        params["savefig.facecolor"] = fig_bg
        params["savefig.edgecolor"] = fig_bg

    return params


def configure_matplotlib(
    theme: Theme,
    *,
    match_window_bg: bool = True,
    theme_savefig: bool = False,
) -> None:
    """Update ``matplotlib.rcParams`` globally from ``theme``.

    Notes
    -----
    Updating ``rcParams`` only affects ``Figure`` and ``Axes`` instances created
    *after* this call. Use :func:`apply_matplotlib_theme` or
    :meth:`ThemeManager.bind_plot` to restyle live embedded canvases.

    Parameters
    ----------
    theme : Theme
        Theme definition providing plot and surface color tokens.
    match_window_bg : bool, default=True
        Whether ``figure.facecolor`` follows ``surface.window`` or ``plot.background``.
    theme_savefig : bool, default=False
        Whether to also update ``savefig.facecolor`` and ``savefig.edgecolor``.
    """
    mpl, _cycler = _require_matplotlib()
    mpl.rcParams.update(
        build_matplotlib_rcparams(
            theme,
            match_window_bg=match_window_bg,
            theme_savefig=theme_savefig,
        )
    )


def _style_legend(legend: Any, theme: Theme) -> None:
    """Apply theme frame and typography colors to a Matplotlib ``Legend``."""
    plot = theme.tokens.plot
    surface = theme.tokens.surface

    frame = legend.get_frame()
    if frame is not None:
        frame.set_facecolor(surface.control)
        frame.set_edgecolor(surface.border)

    for text in legend.get_texts():
        text.set_color(plot.foreground)

    title = legend.get_title()
    if title is not None:
        title.set_color(plot.foreground)


def _sync_legend_handles(ax: Any, legend: Any) -> None:
    """Sync legend line handle colors after recoloring plotted ``Line2D`` traces."""
    label_to_color = {
        line.get_label(): line.get_color()
        for line in ax.get_lines()
        if line.get_label() and not str(line.get_label()).startswith("_")
    }
    handles = getattr(legend, "legend_handles", None)
    if handles is None:
        handles = getattr(legend, "legendHandles", ())
    for handle, text in zip(handles, legend.get_texts(), strict=False):
        label = text.get_text()
        if label in label_to_color and hasattr(handle, "set_color"):
            handle.set_color(label_to_color[label])


def _style_axes(ax: Any, theme: Theme, *, recolor_traces: bool = False) -> None:
    """Apply theme colors to a Matplotlib ``Axes`` (including colorbars and 3D)."""
    plot = theme.tokens.plot

    ax.set_facecolor(plot.background)

    for spine in ax.spines.values():
        spine.set_color(plot.axis)

    ax.xaxis.label.set_color(plot.foreground)
    ax.yaxis.label.set_color(plot.foreground)
    ax.title.set_color(plot.foreground)

    for title_attr in ("_left_title", "_right_title"):
        extra_title = getattr(ax, title_attr, None)
        if extra_title is not None:
            extra_title.set_color(plot.foreground)

    ax.xaxis.get_offset_text().set_color(plot.foreground)
    ax.yaxis.get_offset_text().set_color(plot.foreground)
    ax.tick_params(
        axis="both", which="both", color=plot.axis, labelcolor=plot.foreground
    )

    for gridline in (*ax.get_xgridlines(), *ax.get_ygridlines()):
        gridline.set_color(plot.grid)

    if hasattr(ax, "zaxis"):
        ax.zaxis.label.set_color(plot.foreground)
        ax.zaxis.get_offset_text().set_color(plot.foreground)
        ax.tick_params(
            axis="z", which="both", color=plot.axis, labelcolor=plot.foreground
        )

    lines = ax.get_lines()
    if recolor_traces:
        for idx, line in enumerate(lines):
            line.set_color(plot.trace_color(idx))

    # Update the axes property cycle rotated by existing line count so future
    # ax.plot() calls continue cleanly in the new theme's trace palette.
    colors = list(plot.trace_colors)
    offset = len(lines) % len(colors)
    rotated = colors[offset:] + colors[:offset]
    ax.set_prop_cycle(color=rotated)

    legend = ax.get_legend()
    if legend is not None:
        _style_legend(legend, theme)
        if recolor_traces:
            _sync_legend_handles(ax, legend)


def _style_figure(
    fig: Any,
    theme: Theme,
    *,
    match_window_bg: bool = True,
    recolor_traces: bool = False,
) -> None:
    """Apply theme colors across a Matplotlib ``Figure`` and all its ``Axes``."""
    plot = theme.tokens.plot
    surface = theme.tokens.surface
    fig_bg = surface.window if match_window_bg else plot.background

    fig.set_facecolor(fig_bg)
    fig.set_edgecolor(fig_bg)

    for text_attr in ("_suptitle", "_supxlabel", "_supylabel"):
        text_artist = getattr(fig, text_attr, None)
        if text_artist is not None:
            text_artist.set_color(plot.foreground)

    for fig_legend in getattr(fig, "legends", ()):
        _style_legend(fig_legend, theme)

    for ax in fig.axes:
        _style_axes(ax, theme, recolor_traces=recolor_traces)


def _style_navigation_toolbar(toolbar: Any) -> None:
    """Force a ``NavigationToolbar2QT`` to repaint its palette-aware icons."""
    from PySide6.QtWidgets import QToolButton

    for action in toolbar.actions():
        icon = action.icon()
        if not icon.isNull():
            # Re-setting the QIcon invalidates Qt's cached pixmap so Matplotlib's
            # palette-aware _IconEngine re-renders for the new dark/light mode.
            action.setIcon(icon)

    for button in toolbar.findChildren(QToolButton):
        button.update()

    loc_label = getattr(toolbar, "locLabel", None)
    if loc_label is not None:
        loc_label.update()

    toolbar.update()


def _is_navigation_toolbar(target: Any) -> bool:
    """Check whether ``target`` is a ``NavigationToolbar2QT`` without Qt imports."""
    backend_qt = sys.modules.get("matplotlib.backends.backend_qt")
    if backend_qt is None:
        return False
    toolbar_cls = getattr(backend_qt, "NavigationToolbar2QT", None)
    return toolbar_cls is not None and isinstance(target, toolbar_cls)


def apply_matplotlib_theme(
    target: Any,
    theme: Theme,
    *,
    match_window_bg: bool = True,
    recolor_traces: bool = False,
) -> None:
    """Apply a ``qthemer.Theme`` to a live Matplotlib canvas, figure, axes, or toolbar.

    Parameters
    ----------
    target : FigureCanvasBase or Figure or Axes or NavigationToolbar2QT
        Live Matplotlib object to restyle.
    theme : Theme
        Theme definition providing ``plot`` and ``surface`` color tokens.
    match_window_bg : bool, default=True
        If ``True``, uses ``tokens.surface.window`` for ``Figure`` facecolor
        and ``tokens.plot.background`` for ``Axes`` facecolor. If ``False``,
        uses ``tokens.plot.background`` for both.
    recolor_traces : bool, default=False
        If ``True``, updates existing plotted ``Line2D`` colors (and matching
        legend handles) to follow ``theme.tokens.plot.trace_colors``.

    Raises
    ------
    ImportError
        If ``matplotlib`` is not installed.
    TypeError
        If ``target`` is not a supported Matplotlib object.
    """
    _require_matplotlib()
    from matplotlib.axes import Axes
    from matplotlib.backend_bases import FigureCanvasBase
    from matplotlib.figure import Figure

    if _is_navigation_toolbar(target):
        _style_navigation_toolbar(target)
        return

    if isinstance(target, FigureCanvasBase):
        _style_figure(
            target.figure,
            theme,
            match_window_bg=match_window_bg,
            recolor_traces=recolor_traces,
        )
        target.draw_idle()
        return

    if isinstance(target, Figure):
        _style_figure(
            target,
            theme,
            match_window_bg=match_window_bg,
            recolor_traces=recolor_traces,
        )
        if target.canvas is not None:
            target.canvas.draw_idle()
        return

    if isinstance(target, Axes):
        _style_axes(target, theme, recolor_traces=recolor_traces)
        if target.figure is not None and target.figure.canvas is not None:
            target.figure.canvas.draw_idle()
        return

    raise TypeError(
        f"Unsupported Matplotlib target type: {type(target).__name__}. "
        "Expected FigureCanvasBase, Figure, Axes, or NavigationToolbar2QT."
    )


class MatplotlibAdapter:
    """``PlotAdapter`` for Matplotlib canvases, figures, axes, and toolbars."""

    def can_handle(self, target: Any) -> bool:
        """Return ``True`` if ``matplotlib`` is loaded and ``target`` is supported."""
        if "matplotlib" not in sys.modules:
            return False

        if _is_navigation_toolbar(target):
            return True

        from matplotlib.axes import Axes
        from matplotlib.backend_bases import FigureCanvasBase
        from matplotlib.figure import Figure

        return isinstance(target, (FigureCanvasBase, Figure, Axes))

    def apply(
        self,
        target: Any,
        theme: Theme,
        *,
        match_window_bg: bool = True,
        recolor_traces: bool = False,
        **options: Any,
    ) -> None:
        """Apply ``theme`` to a Matplotlib target."""
        apply_matplotlib_theme(
            target,
            theme,
            match_window_bg=match_window_bg,
            recolor_traces=recolor_traces,
        )
