"""PyQtGraph theming adapter and stateless styling utilities.

Provides live runtime retheming for ``pyqtgraph`` widgets and items
(``PlotWidget``, ``GraphicsLayoutWidget``, ``PlotItem``, ``GraphicsView``) as
well as global default configuration via ``pyqtgraph.setConfigOptions``.

``pyqtgraph`` is imported lazily so ``qthemer`` remains usable without it.
"""

from __future__ import annotations

import sys
from typing import Any

from qthemer.theme import Theme


def _require_pyqtgraph() -> Any:
    """Import and return the ``pyqtgraph`` module, raising a helpful error if absent."""
    try:
        import pyqtgraph as pg
    except ImportError as exc:
        raise ImportError(
            "pyqtgraph is required for PyQtGraph plot theming. "
            "Install it with `pip install qthemer[pyqtgraph]` "
            "or `pip install pyqtgraph`."
        ) from exc
    return pg


def configure_pyqtgraph(
    theme: Theme,
    *,
    antialias: bool | None = None,
) -> None:
    """Configure PyQtGraph's global background and foreground defaults from ``theme``.

    Notes
    -----
    ``pyqtgraph.setConfigOptions`` only affects widgets instantiated *after*
    this call. Use :func:`apply_pyqtgraph_theme` or :meth:`ThemeManager.bind_plot`
    to restyle existing live plots.

    Parameters
    ----------
    theme : Theme
        Theme whose ``tokens.plot`` values will be applied globally.
    antialias : bool or None, default=None
        If ``True`` or ``False``, also sets PyQtGraph's global ``antialias``
        option. If ``None``, leaves the current PyQtGraph antialias setting
        unchanged.
    """
    pg = _require_pyqtgraph()
    options: dict[str, Any] = {
        "background": theme.tokens.plot.background,
        "foreground": theme.tokens.plot.foreground,
    }
    if antialias is not None:
        options["antialias"] = antialias
    pg.setConfigOptions(**options)


def trace_pen(theme: Theme, target: int | Any, **pen_kwargs: Any) -> Any:
    """Construct a PyQtGraph ``QPen`` from ``theme.tokens.plot.trace_colors``.

    Parameters
    ----------
    theme : Theme
        Theme providing the trace color palette.
    target : int or pyqtgraph.PlotWidget or pyqtgraph.PlotItem
        Either an explicit zero-based series index (wrapping modulo palette
        length), or a ``PlotWidget`` / ``PlotItem`` whose current curve count
        (``len(plot_item.listDataItems())``) selects the next trace color
        automatically.
    **pen_kwargs : Any
        Additional keyword arguments forwarded to ``pyqtgraph.mkPen`` (e.g.,
        ``width=2``, ``style=Qt.PenStyle.DashLine``).

    Returns
    -------
    PySide6.QtGui.QPen
        Configured pen ready to pass to ``plot(..., pen=...)``.

    Raises
    ------
    TypeError
        If ``target`` is not an ``int``, ``PlotWidget``, or ``PlotItem``.
    """
    pg = _require_pyqtgraph()
    if isinstance(target, int) and not isinstance(target, bool):
        index = target
    elif isinstance(target, pg.PlotWidget):
        index = len(target.getPlotItem().listDataItems())
    elif isinstance(target, pg.PlotItem):
        index = len(target.listDataItems())
    else:
        raise TypeError(
            "Expected an int index, pyqtgraph.PlotWidget, or pyqtgraph.PlotItem, "
            f"got {type(target).__name__}."
        )
    return pg.mkPen(color=theme.get_trace_color(index), **pen_kwargs)


def _recolor_traces(plot_item: Any, theme: Theme, pg: Any) -> None:
    """Recolor existing ``PlotDataItem`` curves while preserving stroke geometry."""
    for idx, data_item in enumerate(plot_item.listDataItems()):
        hex_color = theme.tokens.plot.trace_color(idx)
        qcolor = pg.mkColor(hex_color)
        opts = getattr(data_item, "opts", {})

        existing_pen = opts.get("pen")
        if existing_pen is not None:
            pen = pg.mkPen(existing_pen)
            pen.setColor(qcolor)
            data_item.setPen(pen)

        if opts.get("symbol") is not None:
            if opts.get("symbolBrush") is not None:
                data_item.setSymbolBrush(pg.mkBrush(qcolor))
            existing_symbol_pen = opts.get("symbolPen")
            if existing_symbol_pen is not None:
                symbol_pen = pg.mkPen(existing_symbol_pen)
                symbol_pen.setColor(qcolor)
                data_item.setSymbolPen(symbol_pen)


def _apply_to_plot_item(
    plot_item: Any,
    theme: Theme,
    pg: Any,
    *,
    recolor_traces: bool = False,
) -> None:
    """Apply theme colors to a ``pyqtgraph.PlotItem`` and its child elements."""
    plot = theme.tokens.plot
    surface = theme.tokens.surface

    # Update all four axes. setTextPen MUST follow setPen because AxisItem.setPen
    # overwrites axis.labelStyle["color"] with the spine color.
    for axis_name in ("left", "bottom", "top", "right"):
        axis = plot_item.getAxis(axis_name)
        if axis is None:
            continue
        axis.setPen(plot.axis)
        axis.setTickPen(plot.axis)
        axis.setTextPen(plot.foreground)

    # Update plot title while preserving existing size/font/bold options.
    title_label = getattr(plot_item, "titleLabel", None)
    if title_label is not None:
        title_label.setAttr("color", plot.foreground)
        if getattr(title_label, "text", ""):
            title_label.setText(title_label.text, color=plot.foreground)

    # Update legend frame and text. PyQtGraph's LegendItem.setLabelTextColor only
    # mutates label.opts['color'] without regenerating HTML, so we explicitly call
    # label.setText(label.text) to force a live repaint of existing legend entries.
    legend = getattr(plot_item, "legend", None)
    if legend is not None:
        legend.setBrush(surface.control)
        legend.setPen(surface.border)
        legend.setLabelTextColor(plot.foreground)
        for _sample, label in getattr(legend, "items", ()):
            label.setText(label.text)

    if recolor_traces:
        _recolor_traces(plot_item, theme, pg)

    if legend is not None:
        legend.update()
    plot_item.update()


def apply_pyqtgraph_theme(
    target: Any,
    theme: Theme,
    *,
    recolor_traces: bool = False,
) -> None:
    """Apply a ``qthemer.Theme`` to a live PyQtGraph widget or plot item.

    Parameters
    ----------
    target : pyqtgraph.PlotWidget or GraphicsLayoutWidget or PlotItem or GraphicsView
        Live PyQtGraph object to style.
    theme : Theme
        Theme definition providing ``plot`` and ``surface`` color tokens.
    recolor_traces : bool, default=False
        If ``True``, updates existing ``PlotDataItem`` curves (and symbol colors
        when present) to follow ``theme.tokens.plot.trace_colors`` while
        preserving line widths, dash styles, and scatter-only curves.

    Raises
    ------
    ImportError
        If ``pyqtgraph`` is not installed.
    TypeError
        If ``target`` is not a supported PyQtGraph object.
    """
    pg = _require_pyqtgraph()
    plot = theme.tokens.plot

    if isinstance(target, pg.PlotWidget):
        target.setBackground(plot.background)
        _apply_to_plot_item(
            target.getPlotItem(),
            theme,
            pg,
            recolor_traces=recolor_traces,
        )
        return

    if isinstance(target, pg.GraphicsLayoutWidget):
        target.setBackground(plot.background)
        for item in list(target.ci.items.keys()):
            if isinstance(item, pg.PlotItem):
                _apply_to_plot_item(item, theme, pg, recolor_traces=recolor_traces)
            elif isinstance(item, pg.LabelItem):
                item.setAttr("color", plot.foreground)
                if getattr(item, "text", ""):
                    item.setText(item.text, color=plot.foreground)
        return

    if isinstance(target, pg.PlotItem):
        vb = target.getViewBox()
        if vb is not None:
            vb.setBackgroundColor(plot.background)
        _apply_to_plot_item(target, theme, pg, recolor_traces=recolor_traces)
        return

    if isinstance(target, pg.GraphicsView):
        target.setBackground(plot.background)
        return

    raise TypeError(
        f"Unsupported PyQtGraph target type: {type(target).__name__}. "
        "Expected PlotWidget, GraphicsLayoutWidget, PlotItem, or GraphicsView."
    )


class PyQtGraphAdapter:
    """``PlotAdapter`` implementation for PyQtGraph widgets and items."""

    def can_handle(self, target: Any) -> bool:
        """Return ``True`` if ``pyqtgraph`` is loaded and ``target`` is supported."""
        pg = sys.modules.get("pyqtgraph")
        if pg is None:
            return False
        return isinstance(
            target,
            (
                pg.PlotWidget,
                pg.GraphicsLayoutWidget,
                pg.PlotItem,
                pg.GraphicsView,
            ),
        )

    def apply(
        self,
        target: Any,
        theme: Theme,
        *,
        recolor_traces: bool = False,
        **options: Any,
    ) -> None:
        """Apply ``theme`` to a PyQtGraph target."""
        apply_pyqtgraph_theme(target, theme, recolor_traces=recolor_traces)
