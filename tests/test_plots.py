"""Unit tests for qthemer.plots (adapter registry, PyQtGraph, and Matplotlib)."""

from __future__ import annotations

import gc
import weakref
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from qthemer.manager import ThemeManager
from qthemer.plots import (
    apply_plot_theme,
    register_plot_adapter,
    resolve_plot_adapter,
    unregister_plot_adapter,
)
from qthemer.theme import DEFAULT_DARK_THEME, DEFAULT_LIGHT_THEME, Theme


@pytest.fixture
def temp_settings(tmp_path: Path) -> QSettings:
    """Provide an isolated INI-backed QSettings instance."""
    return QSettings(str(tmp_path / "plots_settings.ini"), QSettings.Format.IniFormat)


@pytest.fixture(scope="module")
def dark_theme() -> Theme:
    return Theme.get_builtin_themes()[DEFAULT_DARK_THEME]


@pytest.fixture(scope="module")
def light_theme() -> Theme:
    return Theme.get_builtin_themes()[DEFAULT_LIGHT_THEME]


# =============================================================================
# Core adapter registry & ThemeManager.bind_plot lifecycle (library-agnostic)
# =============================================================================


class _DummyPlot:
    """Lightweight weak-referenceable plot stand-in for testing custom adapters."""

    def __init__(self) -> None:
        self.applied: list[tuple[str, dict[str, Any]]] = []
        self.deleted: bool = False


class _DummyPlotAdapter:
    def can_handle(self, target: Any) -> bool:
        return isinstance(target, _DummyPlot)

    def apply(self, target: Any, theme: Theme, **options: Any) -> None:
        if target.deleted:
            raise RuntimeError("Internal C++ object already deleted.")
        target.applied.append((theme.name, options))


def test_custom_adapter_registration_and_manager_lifecycle(
    qapp: QApplication,
    temp_settings: QSettings,
    dark_theme: Theme,
) -> None:
    """Custom PlotAdapter integrates with apply_plot_theme and manager.bind_plot."""
    with pytest.raises(TypeError):
        register_plot_adapter(object())  # type: ignore[arg-type]

    dummy = _DummyPlot()
    with pytest.raises(TypeError, match="Unsupported plot target type"):
        apply_plot_theme(dummy, dark_theme)

    adapter = _DummyPlotAdapter()
    register_plot_adapter(adapter)
    try:
        assert resolve_plot_adapter(dummy) is adapter

        manager = ThemeManager(
            initial_theme=DEFAULT_DARK_THEME,
            settings=temp_settings,
            auto_save=False,
        )

        manager.bind_plot(dummy, recolor_traces=True, custom_flag="yes")
        assert dummy.applied == [
            (DEFAULT_DARK_THEME, {"recolor_traces": True, "custom_flag": "yes"})
        ]

        manager.set_theme(DEFAULT_LIGHT_THEME)
        assert len(dummy.applied) == 2
        assert dummy.applied[-1][0] == DEFAULT_LIGHT_THEME

        # Unbind stops further updates
        manager.unbind_plot(dummy)
        manager.set_theme(DEFAULT_DARK_THEME)
        assert len(dummy.applied) == 2

        # Weak reference cleanup
        ephemeral = _DummyPlot()
        ref = weakref.ref(ephemeral)
        manager.bind_plot(ephemeral)
        assert ephemeral in manager._bound_plots
        del ephemeral
        gc.collect()
        assert ref() is None
        assert len(manager._bound_plots) == 0

        # Deleted C++ object (RuntimeError) is safely dropped on refresh
        dying = _DummyPlot()
        manager.bind_plot(dying)
        dying.deleted = True
        manager.set_theme(DEFAULT_LIGHT_THEME)
        assert dying not in manager._bound_plots
    finally:
        unregister_plot_adapter(adapter)
        # Double-unregister is a safe no-op
        unregister_plot_adapter(adapter)


# =============================================================================
# PyQtGraph integration tests
# =============================================================================


def test_pyqtgraph_plot_widget_live_retheming(
    qapp: QApplication,
    qtbot: QtBot,
    temp_settings: QSettings,
    dark_theme: Theme,
    light_theme: Theme,
) -> None:
    """bind_plot() restyles PlotWidget background, axes, title, legend, and traces."""
    pg = pytest.importorskip("pyqtgraph")
    from qthemer.plots.pyqtgraph import (
        apply_pyqtgraph_theme,
        configure_pyqtgraph,
        trace_pen,
    )

    manager = ThemeManager(
        initial_theme=DEFAULT_DARK_THEME,
        settings=temp_settings,
        auto_save=False,
    )

    plot_widget = pg.PlotWidget()
    qtbot.addWidget(plot_widget)
    plot_widget.setTitle("Laser Power")
    plot_widget.setLabel("bottom", "Time", units="s")
    plot_widget.setLabel("left", "Power", units="mW")
    legend = plot_widget.addLegend()

    custom_pen = pg.mkPen(color="#ff00ff", width=3, style=Qt.PenStyle.DashLine)
    line_curve = plot_widget.plot([0, 1, 2], [1, 3, 2], pen=custom_pen, name="Signal")
    scatter_curve = plot_widget.plot(
        [0, 1, 2],
        [2, 1, 3],
        pen=None,
        symbol="o",
        symbolBrush="#00ffff",
        symbolPen="#00ffff",
        name="Samples",
    )

    # 1. Default recolor_traces=False preserves curve pens while theming chrome
    manager.bind_plot(plot_widget)
    assert (
        QColor(plot_widget.backgroundBrush().color()).name()
        == dark_theme.tokens.plot.background
    )
    bottom_axis = plot_widget.getAxis("bottom")
    assert bottom_axis.pen().color().name() == dark_theme.tokens.plot.axis
    assert bottom_axis.tickPen().color().name() == dark_theme.tokens.plot.axis
    assert bottom_axis.textPen().color().name() == dark_theme.tokens.plot.foreground
    # Axis label HTML color must stay plot.foreground (not overwritten by axis.setPen)
    assert bottom_axis.labelStyle["color"] == dark_theme.tokens.plot.foreground
    assert (
        dark_theme.tokens.plot.foreground
        in plot_widget.getPlotItem().titleLabel.item.toHtml()
    )
    # Legend frame + regenerated label HTML
    assert legend.brush().color().name() == dark_theme.tokens.surface.control
    assert legend.pen().color().name() == dark_theme.tokens.surface.border
    for _sample, label in legend.items:
        assert dark_theme.tokens.plot.foreground in label.item.toHtml()
    # Custom curve color untouched
    assert pg.mkPen(line_curve.opts["pen"]).color().name() == "#ff00ff"

    # 2. Switch to light theme with recolor_traces=True
    manager.bind_plot(plot_widget, recolor_traces=True)
    manager.set_theme(DEFAULT_LIGHT_THEME)

    assert (
        QColor(plot_widget.backgroundBrush().color()).name()
        == light_theme.tokens.plot.background
    )
    assert bottom_axis.pen().color().name() == light_theme.tokens.plot.axis
    assert bottom_axis.textPen().color().name() == light_theme.tokens.plot.foreground
    assert bottom_axis.labelStyle["color"] == light_theme.tokens.plot.foreground
    assert (
        light_theme.tokens.plot.foreground
        in plot_widget.getPlotItem().titleLabel.item.toHtml()
    )
    for _sample, label in legend.items:
        assert light_theme.tokens.plot.foreground in label.item.toHtml()

    # Line trace recolored while keeping width & dash style
    recolored_pen = pg.mkPen(line_curve.opts["pen"])
    assert recolored_pen.color().name() == light_theme.tokens.plot.trace_color(0)
    assert recolored_pen.width() == 3
    assert recolored_pen.style() == Qt.PenStyle.DashLine

    # Scatter-only curve keeps pen=None and recolors symbol brush/pen
    assert scatter_curve.opts["pen"] is None
    assert pg.mkBrush(
        scatter_curve.opts["symbolBrush"]
    ).color().name() == light_theme.tokens.plot.trace_color(1)

    # 3. GraphicsLayoutWidget, standalone PlotItem, GraphicsView
    layout_widget = pg.GraphicsLayoutWidget()
    qtbot.addWidget(layout_widget)
    header_label = layout_widget.addLabel("Dashboard", row=0, col=0)
    sub_plot = layout_widget.addPlot(row=1, col=0)
    apply_pyqtgraph_theme(layout_widget, dark_theme)
    assert (
        QColor(layout_widget.backgroundBrush().color()).name()
        == dark_theme.tokens.plot.background
    )
    assert (
        sub_plot.getAxis("left").textPen().color().name()
        == dark_theme.tokens.plot.foreground
    )
    assert dark_theme.tokens.plot.foreground in header_label.item.toHtml()

    standalone_item = pg.PlotItem()
    apply_pyqtgraph_theme(standalone_item, light_theme)
    assert (
        standalone_item.getAxis("bottom").textPen().color().name()
        == light_theme.tokens.plot.foreground
    )

    gfx_view = pg.GraphicsView()
    qtbot.addWidget(gfx_view)
    apply_pyqtgraph_theme(gfx_view, dark_theme)
    assert (
        QColor(gfx_view.backgroundBrush().color()).name()
        == dark_theme.tokens.plot.background
    )

    # 4. Global defaults helper (restore afterwards)
    prev_bg = pg.getConfigOption("background")
    prev_fg = pg.getConfigOption("foreground")
    prev_aa = pg.getConfigOption("antialias")
    try:
        pg.setConfigOptions(antialias=False)
        configure_pyqtgraph(dark_theme)
        assert pg.getConfigOption("background") == dark_theme.tokens.plot.background
        assert pg.getConfigOption("foreground") == dark_theme.tokens.plot.foreground
        assert pg.getConfigOption("antialias") is False

        configure_pyqtgraph(dark_theme, antialias=True)
        assert pg.getConfigOption("antialias") is True

        manager.sync_plot_defaults(pyqtgraph=True, matplotlib=False, antialias=False)
        assert pg.getConfigOption("antialias") is False
    finally:
        pg.setConfigOptions(background=prev_bg, foreground=prev_fg, antialias=prev_aa)

    with pytest.raises(TypeError, match="Unsupported PyQtGraph target type"):
        apply_pyqtgraph_theme(object(), dark_theme)

    # 5. Single polymorphic trace_pen(theme, int | PlotWidget | PlotItem)
    #    and ThemeManager.trace_pen(target, **pen_kwargs)
    pen0 = trace_pen(dark_theme, 0, width=2)
    assert pen0.color().name() == dark_theme.get_trace_color(0)
    assert pen0.width() == 2

    mgr_pen0 = manager.trace_pen(0, width=2)
    assert mgr_pen0.color().name() == manager.theme.get_trace_color(0)
    assert mgr_pen0.width() == 2

    cycle_plot = pg.PlotWidget()
    qtbot.addWidget(cycle_plot)
    p0 = manager.trace_pen(cycle_plot, width=2)
    assert p0.color().name() == manager.theme.get_trace_color(0)
    cycle_plot.plot([0, 1], [0, 1], pen=p0)

    p1 = trace_pen(dark_theme, cycle_plot.getPlotItem(), width=3)
    assert p1.color().name() == dark_theme.get_trace_color(1)
    assert p1.width() == 3

    with pytest.raises(TypeError, match="Expected an int index"):
        trace_pen(dark_theme, True)
    with pytest.raises(TypeError, match="Expected an int index"):
        trace_pen(dark_theme, object())


# =============================================================================
# Matplotlib integration tests
# =============================================================================


def test_matplotlib_rcparams_and_live_canvas_retheming(
    qapp: QApplication,
    qtbot: QtBot,
    temp_settings: QSettings,
    dark_theme: Theme,
    light_theme: Theme,
) -> None:
    """Matplotlib rcParams builder and live canvas retheming work end to end."""
    mpl = pytest.importorskip("matplotlib")
    from matplotlib.backends.backend_qtagg import (
        FigureCanvasQTAgg,
        NavigationToolbar2QT,
    )
    from matplotlib.colors import to_hex
    from matplotlib.figure import Figure

    from qthemer.plots.matplotlib import (
        apply_matplotlib_theme,
        build_matplotlib_rcparams,
        configure_matplotlib,
    )

    # 1. rcParams builder options
    params_default = build_matplotlib_rcparams(dark_theme)
    assert params_default["figure.facecolor"] == dark_theme.tokens.surface.window
    assert params_default["axes.facecolor"] == dark_theme.tokens.plot.background
    assert params_default["axes.edgecolor"] == dark_theme.tokens.plot.axis
    assert params_default["axes.labelcolor"] == dark_theme.tokens.plot.foreground
    assert params_default["grid.color"] == dark_theme.tokens.plot.grid
    assert params_default["legend.facecolor"] == dark_theme.tokens.surface.control
    assert params_default["legend.edgecolor"] == dark_theme.tokens.surface.border
    assert "savefig.facecolor" not in params_default
    assert params_default["axes.prop_cycle"].by_key()["color"] == list(
        dark_theme.tokens.plot.trace_colors
    )

    params_flat = build_matplotlib_rcparams(
        light_theme, match_window_bg=False, theme_savefig=True
    )
    assert params_flat["figure.facecolor"] == light_theme.tokens.plot.background
    assert params_flat["savefig.facecolor"] == light_theme.tokens.plot.background

    # 2. Live FigureCanvasQTAgg + NavigationToolbar2QT via ThemeManager.bind_plot
    manager = ThemeManager(
        initial_theme=DEFAULT_DARK_THEME,
        settings=temp_settings,
        auto_save=False,
    )

    fig = Figure(figsize=(4, 3))
    canvas = FigureCanvasQTAgg(fig)
    toolbar = NavigationToolbar2QT(canvas, None)
    qtbot.addWidget(canvas)
    qtbot.addWidget(toolbar)

    ax = fig.add_subplot(111)
    (line1,) = ax.plot([0, 1, 2], [1, 2, 3], color="#ff00ff", label="Channel A")
    (line2,) = ax.plot([0, 1, 2], [3, 2, 1], color="#00ff00", label="Channel B")
    ax.set_title("Spectrum")
    ax.set_xlabel("Wavelength (nm)")
    ax.set_ylabel("Intensity")
    ax.grid(True)
    legend = ax.legend(title="Signals")
    fig.suptitle("Experiment Overview")

    manager.bind_plot(canvas)
    manager.bind_plot(toolbar)

    # Dark theme applied, custom trace colors preserved when recolor_traces=False
    assert to_hex(fig.get_facecolor()) == dark_theme.tokens.surface.window
    assert to_hex(ax.get_facecolor()) == dark_theme.tokens.plot.background
    assert to_hex(ax.spines["bottom"].get_edgecolor()) == dark_theme.tokens.plot.axis
    assert to_hex(ax.xaxis.label.get_color()) == dark_theme.tokens.plot.foreground
    assert to_hex(ax.title.get_color()) == dark_theme.tokens.plot.foreground
    assert to_hex(fig._suptitle.get_color()) == dark_theme.tokens.plot.foreground
    assert (
        to_hex(legend.get_frame().get_facecolor()) == dark_theme.tokens.surface.control
    )
    assert (
        to_hex(legend.get_frame().get_edgecolor()) == dark_theme.tokens.surface.border
    )
    assert all(
        to_hex(t.get_color()) == dark_theme.tokens.plot.foreground
        for t in legend.get_texts()
    )
    assert to_hex(legend.get_title().get_color()) == dark_theme.tokens.plot.foreground
    assert to_hex(line1.get_color()) == "#ff00ff"

    # Rebind with recolor_traces=True and switch to light theme
    manager.bind_plot(canvas, recolor_traces=True, match_window_bg=False)
    manager.set_theme(DEFAULT_LIGHT_THEME)

    assert to_hex(fig.get_facecolor()) == light_theme.tokens.plot.background
    assert to_hex(ax.get_facecolor()) == light_theme.tokens.plot.background
    assert to_hex(ax.spines["left"].get_edgecolor()) == light_theme.tokens.plot.axis
    assert to_hex(ax.yaxis.label.get_color()) == light_theme.tokens.plot.foreground
    assert (
        to_hex(ax.xaxis.get_offset_text().get_color())
        == light_theme.tokens.plot.foreground
    )
    assert to_hex(fig._suptitle.get_color()) == light_theme.tokens.plot.foreground
    assert all(
        to_hex(gl.get_color()) == light_theme.tokens.plot.grid
        for gl in (*ax.get_xgridlines(), *ax.get_ygridlines())
    )
    # Existing lines and legend handles recolored
    assert to_hex(line1.get_color()) == light_theme.tokens.plot.trace_color(0)
    assert to_hex(line2.get_color()) == light_theme.tokens.plot.trace_color(1)
    assert to_hex(
        legend.legend_handles[0].get_color()
    ) == light_theme.tokens.plot.trace_color(0)
    assert to_hex(
        legend.legend_handles[1].get_color()
    ) == light_theme.tokens.plot.trace_color(1)

    # Next plotted line should pick up trace index 2 (not reset to 0!)
    (line3,) = ax.plot([0, 1, 2], [2, 2, 2], label="Channel C")
    assert to_hex(line3.get_color()) == light_theme.tokens.plot.trace_color(2)

    # Colorbar axes & figure-level legend are also styled automatically
    cb_fig = Figure(figsize=(4, 3))
    cb_ax = cb_fig.add_subplot(111)
    im = cb_ax.imshow([[0, 1], [1, 0]])
    cbar = cb_fig.colorbar(im, ax=cb_ax)
    cbar.set_label("Amplitude")
    fig_leg = cb_fig.legend([line1], ["Global"])
    apply_matplotlib_theme(cb_fig, dark_theme)
    assert to_hex(cbar.ax.yaxis.label.get_color()) == dark_theme.tokens.plot.foreground
    assert (
        to_hex(fig_leg.get_frame().get_facecolor()) == dark_theme.tokens.surface.control
    )

    # Standalone Figure and Axes
    standalone_fig = Figure()
    standalone_ax = standalone_fig.add_subplot(111)
    apply_matplotlib_theme(standalone_ax, dark_theme)
    assert to_hex(standalone_ax.get_facecolor()) == dark_theme.tokens.plot.background
    apply_matplotlib_theme(standalone_fig, light_theme)
    assert to_hex(standalone_fig.get_facecolor()) == light_theme.tokens.surface.window

    # Global rcParams sync via configure_matplotlib & sync_plot_defaults=True
    saved_rc = mpl.rcParams.copy()
    try:
        configure_matplotlib(dark_theme)
        assert mpl.rcParams["axes.facecolor"] == dark_theme.tokens.plot.background

        sync_manager = ThemeManager(
            initial_theme=DEFAULT_LIGHT_THEME,
            settings=temp_settings,
            auto_save=False,
            sync_plot_defaults=True,
        )
        assert mpl.rcParams["axes.facecolor"] == light_theme.tokens.plot.background
        sync_manager.set_theme(DEFAULT_DARK_THEME)
        assert mpl.rcParams["axes.facecolor"] == dark_theme.tokens.plot.background

        # Explicit ThemeManager.sync_plot_defaults() invocation
        manual_manager = ThemeManager(
            initial_theme=DEFAULT_LIGHT_THEME,
            settings=temp_settings,
            auto_save=False,
            sync_plot_defaults=False,
        )
        manual_manager.sync_plot_defaults(matplotlib=True, pyqtgraph=False)
        assert mpl.rcParams["axes.facecolor"] == light_theme.tokens.plot.background
    finally:
        mpl.rcParams.update(saved_rc)

    # 3D Axes styling covers z-axis labels and offset text
    fig_3d = Figure(figsize=(4, 3))
    ax_3d = fig_3d.add_subplot(111, projection="3d")
    ax_3d.set_zlabel("Height")
    apply_matplotlib_theme(ax_3d, dark_theme)
    assert to_hex(ax_3d.zaxis.label.get_color()) == dark_theme.tokens.plot.foreground
    assert (
        to_hex(ax_3d.zaxis.get_offset_text().get_color())
        == dark_theme.tokens.plot.foreground
    )

    with pytest.raises(TypeError, match="Unsupported Matplotlib target type"):
        apply_matplotlib_theme(object(), dark_theme)


def test_optional_plot_backend_missing_dependency_errors(
    monkeypatch: pytest.MonkeyPatch, dark_theme: Theme
) -> None:
    """Plot helpers raise helpful ImportError when optional backends are missing."""
    import builtins

    from qthemer.plots.matplotlib import build_matplotlib_rcparams
    from qthemer.plots.pyqtgraph import configure_pyqtgraph

    real_import = builtins.__import__

    def block_imports(name: str, *args: Any, **kwargs: Any) -> Any:
        if name in ("matplotlib", "pyqtgraph") or name.startswith(
            ("matplotlib.", "pyqtgraph.")
        ):
            raise ImportError(f"Blocked optional dependency: {name}")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", block_imports)

    with pytest.raises(ImportError, match="qthemer\\[matplotlib\\]"):
        build_matplotlib_rcparams(dark_theme)

    with pytest.raises(ImportError, match="qthemer\\[pyqtgraph\\]"):
        configure_pyqtgraph(dark_theme)
