"""Extensible scientific plot theming subsystem for PyQtGraph and Matplotlib.

Provides a lightweight ``PlotAdapter`` protocol, automatic dispatch for live
``pyqtgraph`` and ``matplotlib`` objects without importing unused plotting
libraries, and global default synchronization utilities.
"""

from __future__ import annotations

import sys
from typing import Any, Protocol, runtime_checkable

from qthemer.plots.matplotlib import MatplotlibAdapter
from qthemer.plots.pyqtgraph import PyQtGraphAdapter, trace_pen
from qthemer.theme import Theme


@runtime_checkable
class PlotAdapter(Protocol):
    """Protocol implemented by plotting-library adapters.

    Custom adapters can be registered via :func:`register_plot_adapter` to add
    support for additional plotting backends or override built-in behavior for
    specialized widget subclasses.
    """

    def can_handle(self, target: Any) -> bool:
        """Return ``True`` if this adapter knows how to theme ``target``."""
        ...

    def apply(self, target: Any, theme: Theme, **options: Any) -> None:
        """Apply ``theme`` to ``target`` using optional backend-specific kwargs."""
        ...


_BUILTIN_ADAPTERS: tuple[PlotAdapter, ...] = (
    PyQtGraphAdapter(),
    MatplotlibAdapter(),
)
_CUSTOM_ADAPTERS: list[PlotAdapter] = []


def register_plot_adapter(adapter: PlotAdapter) -> None:
    """Register a custom :class:`PlotAdapter` with priority over built-in adapters.

    Parameters
    ----------
    adapter : PlotAdapter
        Adapter object implementing ``can_handle(target)`` and
        ``apply(target, theme, **options)``.

    Raises
    ------
    TypeError
        If ``adapter`` does not satisfy the :class:`PlotAdapter` protocol.
    """
    if not isinstance(adapter, PlotAdapter):
        raise TypeError(
            f"Expected a PlotAdapter implementing can_handle() and apply(), "
            f"got {type(adapter).__name__}."
        )
    if adapter not in _CUSTOM_ADAPTERS:
        _CUSTOM_ADAPTERS.append(adapter)


def unregister_plot_adapter(adapter: PlotAdapter) -> None:
    """Remove a previously registered custom :class:`PlotAdapter`.

    Parameters
    ----------
    adapter : PlotAdapter
        Adapter instance to remove. No-op if not currently registered.
    """
    try:
        _CUSTOM_ADAPTERS.remove(adapter)
    except ValueError:
        pass


def resolve_plot_adapter(target: Any) -> PlotAdapter | None:
    """Return the highest-priority :class:`PlotAdapter` for ``target``, or ``None``."""
    for adapter in reversed(_CUSTOM_ADAPTERS):
        if adapter.can_handle(target):
            return adapter
    for adapter in _BUILTIN_ADAPTERS:
        if adapter.can_handle(target):
            return adapter
    return None


def apply_plot_theme(
    target: Any,
    theme: Theme,
    *,
    recolor_traces: bool = False,
    **options: Any,
) -> None:
    """Apply ``theme`` to a live PyQtGraph, Matplotlib, or custom-adapted plot object.

    Dispatches automatically to the matching :class:`PlotAdapter` without
    importing unused plotting libraries.

    Parameters
    ----------
    target : Any
        Live plot widget, canvas, figure, axes, or toolbar (e.g.,
        ``pyqtgraph.PlotWidget``, ``pyqtgraph.GraphicsLayoutWidget``,
        ``pyqtgraph.PlotItem``, ``FigureCanvasQTAgg``, ``matplotlib.figure.Figure``,
        ``matplotlib.axes.Axes``, ``NavigationToolbar2QT``, or any target handled
        by a registered custom adapter).
    theme : Theme
        Theme instance whose color tokens will be applied.
    recolor_traces : bool, default=False
        Whether to update existing data series colors to match
        ``theme.tokens.plot.trace_colors``.
    **options : Any
        Additional backend-specific keyword arguments forwarded to the adapter
        (e.g., ``match_window_bg=False`` for Matplotlib).

    Raises
    ------
    TypeError
        If no registered or built-in adapter recognizes ``target``.
    """
    adapter = resolve_plot_adapter(target)
    if adapter is None:
        raise TypeError(
            f"Unsupported plot target type: {type(target).__name__}. "
            "Pass a PyQtGraph widget/item, a Matplotlib canvas/figure/axes/toolbar, "
            "or register a custom PlotAdapter via register_plot_adapter()."
        )
    adapter.apply(target, theme, recolor_traces=recolor_traces, **options)


def sync_plot_defaults(
    theme: Theme,
    *,
    pyqtgraph: bool | None = None,
    matplotlib: bool | None = None,
    antialias: bool | None = None,
    match_window_bg: bool = True,
    theme_savefig: bool = False,
) -> None:
    """Synchronize global defaults for PyQtGraph and/or Matplotlib from ``theme``.

    By default (``None``), only libraries already imported in ``sys.modules``
    are configured, avoiding unnecessary imports. Pass ``True`` to explicitly
    import and configure a library, or ``False`` to skip it.

    Parameters
    ----------
    theme : Theme
        Theme definition providing plot and surface color tokens.
    pyqtgraph : bool or None, default=None
        ``True`` to force-configure PyQtGraph, ``False`` to skip, or ``None``
        to configure only if ``pyqtgraph`` is already imported.
    matplotlib : bool or None, default=None
        ``True`` to force-configure Matplotlib ``rcParams``, ``False`` to skip,
        or ``None`` to configure only if ``matplotlib`` is already imported.
    antialias : bool or None, default=None
        Passed to :func:`qthemer.plots.pyqtgraph.configure_pyqtgraph`.
    match_window_bg : bool, default=True
        Passed to :func:`qthemer.plots.matplotlib.configure_matplotlib`.
    theme_savefig : bool, default=False
        Passed to :func:`qthemer.plots.matplotlib.configure_matplotlib`.
    """
    if pyqtgraph is True or (pyqtgraph is None and "pyqtgraph" in sys.modules):
        from qthemer.plots.pyqtgraph import configure_pyqtgraph

        configure_pyqtgraph(theme, antialias=antialias)

    if matplotlib is True or (matplotlib is None and "matplotlib" in sys.modules):
        from qthemer.plots.matplotlib import configure_matplotlib

        configure_matplotlib(
            theme,
            match_window_bg=match_window_bg,
            theme_savefig=theme_savefig,
        )


__all__ = [
    "MatplotlibAdapter",
    "PlotAdapter",
    "PyQtGraphAdapter",
    "apply_plot_theme",
    "register_plot_adapter",
    "resolve_plot_adapter",
    "sync_plot_defaults",
    "trace_pen",
    "unregister_plot_adapter",
]
