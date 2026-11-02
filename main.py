import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QDockWidget,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QSplitter,
    QStatusBar,
    QStyle,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from qthemer.demo import ThemeDemo
from qthemer.manager import ThemeManager
from qthemer.widgets import create_dialog_action, create_toggle_action


class WorkbenchDemoWindow(QMainWindow):
    """Sample scientific workbench QMainWindow to test menus, docks, and status bar."""

    def __init__(self, manager: ThemeManager) -> None:
        super().__init__()
        self.manager = manager
        self.setWindowTitle("QThemer — Scientific Workbench Demo")
        self.resize(1100, 720)

        self._build_menus_and_toolbar()
        self._build_central_area()
        self._build_dock_widgets()
        self._build_status_bar()

    def _build_menus_and_toolbar(self) -> None:
        menu_bar = self.menuBar()
        menu_bar.setNativeMenuBar(False)

        # File Menu
        file_menu = menu_bar.addMenu("&File")
        file_menu.addAction("New Experiment...")
        file_menu.addAction("Open Config...")
        file_menu.addSeparator()
        disabled_action = file_menu.addAction("Export Raw Data (Disabled)")
        disabled_action.setEnabled(False)
        file_menu.addSeparator()
        file_menu.addAction("E&xit", self.close)

        # View / Theme Menu
        view_menu = menu_bar.addMenu("&View")
        toggle_action = create_toggle_action(self.manager, self)
        dialog_action = create_dialog_action(self.manager, self)
        view_menu.addAction(toggle_action)
        view_menu.addAction(dialog_action)
        view_menu.addSeparator()

        # Submenu to test nested QMenu
        panels_menu = view_menu.addMenu("Instrument Panels")
        for name in ("Laser Controller", "Cryostat Monitor", "Event Log"):
            act = panels_menu.addAction(name)
            act.setCheckable(True)
            act.setChecked(True)

        # Top Main Toolbar
        toolbar = QToolBar("Main Toolbar", self)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, toolbar)

        run_act = toolbar.addAction(
            self.style().standardIcon(QStyle.StandardPixmap.SP_MediaPlay),
            "Start Scan",
        )
        stop_act = toolbar.addAction(
            self.style().standardIcon(QStyle.StandardPixmap.SP_MediaStop),
            "Stop",
        )
        stop_act.setEnabled(False)
        toolbar.addSeparator()
        toolbar.addAction(toggle_action)
        toolbar.addAction(dialog_action)

    def _build_central_area(self) -> None:
        splitter = QSplitter(Qt.Orientation.Horizontal, self)

        # Left side of splitter: quick hardware control card
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)

        title = QLabel("Experiment Control")
        title.setProperty("variant", "heading")
        left_layout.addWidget(title)

        subtitle = QLabel("Configure acquisition parameters and laser interlocks.")
        subtitle.setProperty("variant", "muted")
        left_layout.addWidget(subtitle)

        gb = QGroupBox("Laser Source")
        form = QFormLayout(gb)
        form.addRow("Wavelength (nm):", QSpinBox(value=532, minimum=400, maximum=1064))
        form.addRow("Sample Label:", QLineEdit("NV_Center_Diamond_04"))
        left_layout.addWidget(gb)

        btn_row = QHBoxLayout()
        arm_btn = QPushButton("Arm Laser")
        arm_btn.setProperty("variant", "primary")
        abort_btn = QPushButton("Emergency Stop")
        abort_btn.setProperty("variant", "danger")
        btn_row.addWidget(arm_btn)
        btn_row.addWidget(abort_btn)
        left_layout.addLayout(btn_row)
        left_layout.addStretch()

        # Right side of splitter: the full 6-tab ThemeDemo
        self.demo_tabs = ThemeDemo(self)
        self.manager.register_widget(
            self.demo_tabs,
            lambda theme: self.demo_tabs.update_status_colors(theme.tokens),
        )

        splitter.addWidget(left_panel)
        splitter.addWidget(self.demo_tabs)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)

        self.setCentralWidget(splitter)

    def _build_dock_widgets(self) -> None:
        # Right Dock 1: Cryostat Telemetry
        dock1 = QDockWidget("Cryostat Telemetry", self)
        dock1_body = QWidget()
        d1_layout = QVBoxLayout(dock1_body)
        readout = QLabel("4.21 K")
        readout.setProperty("variant", "heading")
        status_lbl = QLabel("● Cryostat Locked & Stable")
        status_lbl.setProperty("variant", "success")
        d1_layout.addWidget(readout)
        d1_layout.addWidget(status_lbl)
        d1_layout.addStretch()
        dock1.setWidget(dock1_body)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock1)

        # Right Dock 2: PID Loop (tabified with Dock 1 to test docked tab bars!)
        dock2 = QDockWidget("PID Loop", self)
        dock2_body = QWidget()
        d2_layout = QVBoxLayout(dock2_body)
        d2_layout.addWidget(QLabel("Proportional Gain: 1.45"))
        d2_layout.addStretch()
        dock2.setWidget(dock2_body)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock2)
        self.tabifyDockWidget(dock1, dock2)
        dock1.raise_()

        # Bottom Dock: Console Log
        log_dock = QDockWidget("System Console", self)
        console = QPlainTextEdit()
        console.setReadOnly(True)
        console.setPlainText(
            "[12:00:01] INFO: Workbench initialized.\n"
            "[12:00:02] SUCCESS: Connected to Laser Controller on COM3.\n"
            "[12:00:04] WARNING: Chamber pressure slightly elevated."
        )
        log_dock.setWidget(console)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, log_dock)

    def _build_status_bar(self) -> None:
        status = QStatusBar(self)
        self.setStatusBar(status)
        status.showMessage("Ready — Connected to hardware interlock")

        progress = QProgressBar()
        progress.setMaximumWidth(140)
        progress.setValue(65)
        status.addPermanentWidget(progress)


def main() -> None:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    manager = ThemeManager()
    qss_file = (
        Path(__file__).parent / "src" / "qthemer" / "themes" / "qss" / "template.qss"
    )
    manager.apply_stylesheet(qss_file.read_text(encoding="utf-8"))

    window = WorkbenchDemoWindow(manager)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
