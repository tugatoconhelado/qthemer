"""Interactive demo showcasing live PyQtGraph and Matplotlib plot theming."""

import sys

import numpy as np
import pyqtgraph as pg
from matplotlib.backends.backend_qtagg import (
    FigureCanvasQTAgg,
    NavigationToolbar2QT,
)
from matplotlib.figure import Figure
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QHBoxLayout,
    QMainWindow,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from qthemer import ThemeManager, create_dialog_action, create_toggle_action


def main() -> None:
    """Launch the side-by-side PyQtGraph and Matplotlib theme preview window."""
    app = QApplication(sys.argv)
    manager = ThemeManager(initial_theme="catppuccin_mocha", sync_plot_defaults=True)

    window = QMainWindow()
    window.setWindowTitle("qthemer — PyQtGraph & Matplotlib Preview")
    window.resize(1200, 600)

    # Top toolbar with theme selector + dark/light toggle
    toolbar = QToolBar("Themes", window)
    window.addToolBar(toolbar)

    theme_box = QComboBox()
    theme_box.addItems(manager.available_themes)
    theme_box.setCurrentText(manager.theme.name)
    theme_box.currentTextChanged.connect(manager.set_theme)
    manager.theme_changed.connect(theme_box.setCurrentText)

    toolbar.addWidget(theme_box)
    toolbar.addAction(create_toggle_action(manager, parent=window))
    toolbar.addAction(create_dialog_action(manager, parent=window))

    x = np.linspace(0, 4 * np.pi, 300)
    names = ["Blue", "Green", "Yellow", "Red", "Mauve", "Teal"]

    # --- Left: PyQtGraph ---
    pg_plot = pg.PlotWidget(title="PyQtGraph (6 Trace Colors)")
    pg_plot.setLabel("bottom", "Time", units="s")
    pg_plot.setLabel("left", "Amplitude", units="V")
    pg_plot.showGrid(x=True, y=True, alpha=0.35)
    pg_plot.addLegend()
    for i, name in enumerate(names):
        y = np.sin(x + i * 0.5) + i * 0.6
        color = manager.theme.tokens.plot.trace_color(i)
        pg_plot.plot(x, y, pen=pg.mkPen(color, width=2), name=f"Trace {i} ({name})")

    manager.bind_plot(pg_plot, recolor_traces=True)

    # --- Right: Matplotlib ---
    fig = Figure(figsize=(5, 4), tight_layout=True)
    canvas = FigureCanvasQTAgg(fig)
    mpl_toolbar = NavigationToolbar2QT(canvas, window)

    ax = fig.add_subplot(111)
    for i, name in enumerate(names):
        y = np.sin(x + i * 0.5) + i * 0.6
        ax.plot(x, y, linewidth=2, label=f"Trace {i} ({name})")
    ax.set_title("Matplotlib (6 Trace Colors)")
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Amplitude (V)")
    ax.grid(True)
    ax.legend(loc="upper right", fontsize="small")

    manager.bind_plot(canvas, recolor_traces=True)
    manager.bind_plot(mpl_toolbar)

    mpl_panel = QWidget()
    mpl_layout = QVBoxLayout(mpl_panel)
    mpl_layout.setContentsMargins(0, 0, 0, 0)
    mpl_layout.addWidget(mpl_toolbar)
    mpl_layout.addWidget(canvas)

    # Side-by-side layout
    central = QWidget()
    layout = QHBoxLayout(central)
    layout.addWidget(pg_plot, stretch=1)
    layout.addWidget(mpl_panel, stretch=1)
    window.setCentralWidget(central)

    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
