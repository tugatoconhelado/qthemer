"""CLI entry point and interactive demonstration workbench application.

Launches a self-contained PySide6 demonstration workbench exercising qthemer's
dynamic theme switching, style modes, density presets, proxy-style vector icons,
dock widgets, dialogs, standard pixmap gallery, and optional live plots.
"""

from __future__ import annotations

import math
import sys
from typing import Literal

from PySide6.QtCore import QDate, QDateTime, QSignalBlocker, Qt, QTime
from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import (
    QApplication,
    QCalendarWidget,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDateTimeEdit,
    QDial,
    QDialog,
    QDialogButtonBox,
    QDockWidget,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QLCDNumber,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QStatusBar,
    QStyle,
    QTabWidget,
    QTimeEdit,
    QToolBar,
    QToolBox,
    QVBoxLayout,
    QWidget,
)

from qthemer import (
    Density,
    StyleMode,
    create_dialog_action,
    create_toggle_action,
)
from qthemer.manager import ThemeManager
from qthemer.preview import StandardPixmapGallery, ThemePreviewWidget


class _SampleDialog(QDialog):
    """Lightweight modal dialog showcasing form controls and dialog buttons."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Sample Configuration Dialog")
        self.resize(380, 220)

        layout = QVBoxLayout(self)

        heading = QLabel("Instrument Parameters")
        heading.setProperty("variant", "heading")
        layout.addWidget(heading)

        form = QFormLayout()
        name_edit = QLineEdit("Spectrometer A")
        name_edit.setClearButtonEnabled(True)
        samples_spin = QSpinBox()
        samples_spin.setRange(1, 10000)
        samples_spin.setValue(256)
        mode_combo = QComboBox()
        mode_combo.addItems(["Continuous", "Triggered", "Single Shot"])
        form.addRow("Device Name:", name_edit)
        form.addRow("Samples:", samples_spin)
        form.addRow("Acquisition:", mode_combo)
        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class DemoMainWindow(QMainWindow):
    """Interactive PySide6 workbench demonstrating qthemer features.

    Parameters
    ----------
    manager : ThemeManager
        Theme manager instance used for global styling, icon bindings, and
        optional plot bindings.

    Attributes
    ----------
    manager : ThemeManager
        Theme manager instance.
    """

    def __init__(self, manager: ThemeManager) -> None:
        super().__init__()
        self.manager = manager
        self.setWindowTitle("qthemer — Interactive Workbench Demo")
        self.resize(1240, 820)

        self._nav_group = QActionGroup(self)
        self._nav_group.setExclusive(True)
        self._style_mode_actions: dict[StyleMode, QAction] = {}
        self._density_actions: dict[Density, QAction] = {}

        self._stack = QStackedWidget(self)
        self.setCentralWidget(self._stack)

        self._preview_widget = ThemePreviewWidget(self)
        self._preview_widget.update_status_colors(self.manager.theme)
        self._controls_page = self._build_controls_and_dialogs_page()
        self._pixmap_gallery = StandardPixmapGallery(self)
        self._plots_page = self._build_plots_page()
        self._tabs_page = self._build_tabs_page()

        self._stack.addWidget(self._preview_widget)
        self._stack.addWidget(self._controls_page)
        self._stack.addWidget(self._pixmap_gallery)
        self._stack.addWidget(self._plots_page)
        self._stack.addWidget(self._tabs_page)

        self._inspector_dock = self._build_inspector_dock()
        self._console_dock = self._build_console_dock()
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self._inspector_dock)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self._console_dock)
        self.tabifyDockWidget(self._inspector_dock, self._console_dock)
        self._inspector_dock.raise_()

        self._build_menus_and_toolbars()
        self._build_status_bar()
        self._sync_controls_from_manager()

        self.manager.theme_changed.connect(self._on_theme_changed)

    def _build_menus_and_toolbars(self) -> None:
        """Build the menu bar, navigation toolbar, and theme control toolbar."""
        menu_bar = self.menuBar()
        menu_bar.setNativeMenuBar(False)

        # File menu
        file_menu = menu_bar.addMenu("&File")
        file_menu.addAction("Open File Dialog...", self._open_file_dialog)
        file_menu.addAction("Open Folder Dialog...", self._open_folder_dialog)
        file_menu.addAction("Open Sample Dialog...", self._open_example_dialog)
        file_menu.addSeparator()
        disabled_action = file_menu.addAction("Export Raw Data (Disabled)")
        disabled_action.setEnabled(False)
        file_menu.addSeparator()
        file_menu.addAction("E&xit", self.close)

        # View menu
        view_menu = menu_bar.addMenu("&View")
        toggle_action = create_toggle_action(self.manager, self)
        dialog_action = create_dialog_action(self.manager, self)
        view_menu.addAction(toggle_action)
        view_menu.addAction(dialog_action)
        view_menu.addSeparator()

        # Style mode submenu (exclusive)
        style_menu = view_menu.addMenu("Style Mode")
        style_group = QActionGroup(self)
        style_group.setExclusive(True)
        for mode in StyleMode:
            act = style_menu.addAction(mode.value.capitalize())
            act.setCheckable(True)
            style_group.addAction(act)
            act.triggered.connect(
                lambda _checked=False, m=mode: self.manager.set_style_mode(m)
            )
            self._style_mode_actions[mode] = act

        # Density submenu (exclusive)
        density_menu = view_menu.addMenu("Density")
        density_group = QActionGroup(self)
        density_group.setExclusive(True)
        for density in Density:
            act = density_menu.addAction(density.value.capitalize())
            act.setCheckable(True)
            density_group.addAction(act)
            act.triggered.connect(
                lambda _checked=False, d=density: self.manager.set_density(d)
            )
            self._density_actions[density] = act

        view_menu.addSeparator()
        panels_menu = view_menu.addMenu("Panels")
        panels_menu.addAction(self._inspector_dock.toggleViewAction())
        panels_menu.addAction(self._console_dock.toggleViewAction())

        # Main toolbar: page navigation + quick theme/mode/density controls
        toolbar = QToolBar("Main Toolbar", self)
        toolbar.setObjectName("MainToolbar")
        toolbar.setMovable(False)
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, toolbar)

        nav_specs = (
            ("Widgets", 0, QStyle.StandardPixmap.SP_DesktopIcon),
            (
                "Controls && Dialogs",
                1,
                QStyle.StandardPixmap.SP_FileDialogDetailedView,
            ),
            (
                "Standard Icons",
                2,
                QStyle.StandardPixmap.SP_FileDialogContentsView,
            ),
            ("Plots", 3, QStyle.StandardPixmap.SP_FileDialogInfoView),
            ("Tabs", 4, QStyle.StandardPixmap.SP_FileDialogListView),
        )
        self._nav_actions: list[QAction] = []
        for label, page_index, sp in nav_specs:
            act = QAction(label, self)
            act.setCheckable(True)
            self.manager.bind_icon(act, sp)
            self._nav_group.addAction(act)
            act.triggered.connect(
                lambda _checked=False, idx=page_index: self._stack.setCurrentIndex(idx)
            )
            toolbar.addAction(act)
            self._nav_actions.append(act)

        self._nav_actions[0].setChecked(True)
        self._stack.setCurrentIndex(0)

        toolbar.addSeparator()

        self._theme_combo = QComboBox(self)
        self._theme_combo.setToolTip("Active theme")
        for name in self.manager.available_themes:
            theme = self.manager.get_theme(name)
            self._theme_combo.addItem(theme.display_name, userData=name)
        self._theme_combo.currentIndexChanged.connect(self._on_theme_combo_changed)
        toolbar.addWidget(self._theme_combo)

        self._mode_combo = QComboBox(self)
        self._mode_combo.setToolTip("QSS StyleMode")
        for mode in StyleMode:
            self._mode_combo.addItem(
                f"Mode: {mode.value.capitalize()}", userData=mode.value
            )
        self._mode_combo.currentIndexChanged.connect(self._on_mode_combo_changed)
        toolbar.addWidget(self._mode_combo)

        self._density_combo = QComboBox(self)
        self._density_combo.setToolTip("UI Density preset")
        for density in Density:
            self._density_combo.addItem(
                f"Density: {density.value.capitalize()}", userData=density.value
            )
        self._density_combo.currentIndexChanged.connect(self._on_density_combo_changed)
        toolbar.addWidget(self._density_combo)

        toolbar.addSeparator()
        toolbar.addAction(toggle_action)
        toolbar.addAction(dialog_action)

        # Left vertical toolbar to verify vertical toolbar QSS & bound media icons
        side_bar = QToolBar("Transport", self)
        side_bar.setObjectName("TransportToolbar")
        self.addToolBar(Qt.ToolBarArea.LeftToolBarArea, side_bar)

        play_act = side_bar.addAction("Start Scan")
        pause_act = side_bar.addAction("Pause")
        stop_act = side_bar.addAction("Stop")
        stop_act.setEnabled(False)
        self.manager.bind_icon(play_act, QStyle.StandardPixmap.SP_MediaPlay)
        self.manager.bind_icon(pause_act, QStyle.StandardPixmap.SP_MediaPause)
        self.manager.bind_icon(stop_act, QStyle.StandardPixmap.SP_MediaStop)

    def _build_controls_and_dialogs_page(self) -> QWidget:
        """Build the secondary page showcasing dialogs, date/time, and misc controls."""
        container = QWidget(self)
        layout = QVBoxLayout(container)

        # Dialogs & message boxes
        dialogs_group = QGroupBox("Dialogs & Message Boxes", container)
        dialogs_grid = QGridLayout(dialogs_group)

        btn_dialog = QPushButton("Custom QDialog")
        btn_dialog.setProperty("variant", "primary")
        btn_dialog.clicked.connect(self._open_example_dialog)

        btn_file = QPushButton("File Dialog")
        btn_file.clicked.connect(self._open_file_dialog)

        btn_folder = QPushButton("Folder Dialog")
        btn_folder.clicked.connect(self._open_folder_dialog)

        btn_info = QPushButton("Info Box")
        btn_info.clicked.connect(lambda: self._open_example_messagebox("info"))

        btn_question = QPushButton("Question Box")
        btn_question.clicked.connect(lambda: self._open_example_messagebox("question"))

        btn_warning = QPushButton("Warning Box")
        btn_warning.clicked.connect(lambda: self._open_example_messagebox("warning"))

        btn_critical = QPushButton("Critical Box")
        btn_critical.setProperty("variant", "danger")
        btn_critical.clicked.connect(lambda: self._open_example_messagebox("critical"))

        dialogs_grid.addWidget(btn_dialog, 0, 0)
        dialogs_grid.addWidget(btn_file, 0, 1)
        dialogs_grid.addWidget(btn_folder, 0, 2)
        dialogs_grid.addWidget(btn_info, 1, 0)
        dialogs_grid.addWidget(btn_question, 1, 1)
        dialogs_grid.addWidget(btn_warning, 1, 2)
        dialogs_grid.addWidget(btn_critical, 1, 3)
        layout.addWidget(dialogs_group)

        # Date/time, dial, LCD, shortcut editor, and QToolBox
        row = QHBoxLayout()

        datetime_group = QGroupBox("Date, Time & Shortcuts", container)
        dt_form = QFormLayout(datetime_group)
        date_edit = QDateEdit(QDate.currentDate())
        date_edit.setCalendarPopup(True)
        time_edit = QTimeEdit(QTime.currentTime())
        datetime_edit = QDateTimeEdit(QDateTime.currentDateTime())
        key_edit = QKeySequenceEdit("Ctrl+Shift+T")
        dt_form.addRow("QDateEdit:", date_edit)
        dt_form.addRow("QTimeEdit:", time_edit)
        dt_form.addRow("QDateTimeEdit:", datetime_edit)
        dt_form.addRow("QKeySequenceEdit:", key_edit)
        row.addWidget(datetime_group, 1)

        gauges_group = QGroupBox("Dial & LCD", container)
        gauges_layout = QHBoxLayout(gauges_group)
        lcd = QLCDNumber()
        lcd.setDigitCount(4)
        lcd.display(42)
        dial = QDial()
        dial.setRange(0, 100)
        dial.setValue(42)
        dial.setNotchesVisible(True)
        dial.valueChanged.connect(lcd.display)
        gauges_layout.addWidget(dial)
        gauges_layout.addWidget(lcd)
        row.addWidget(gauges_group, 1)

        layout.addLayout(row)

        bottom_row = QHBoxLayout()

        calendar_group = QGroupBox("Calendar", container)
        cal_layout = QVBoxLayout(calendar_group)
        cal_layout.addWidget(QCalendarWidget())
        bottom_row.addWidget(calendar_group, 1)

        toolbox_group = QGroupBox("QToolBox", container)
        tb_layout = QVBoxLayout(toolbox_group)
        toolbox = QToolBox()

        timing_page = QWidget()
        timing_layout = QVBoxLayout(timing_page)
        timing_cb = QCheckBox("Enable hardware trigger")
        timing_cb.setChecked(True)
        timing_radio_a = QRadioButton("Rising edge")
        timing_radio_a.setChecked(True)
        timing_radio_b = QRadioButton("Falling edge")
        timing_btn = QPushButton("Arm Trigger")
        timing_layout.addWidget(timing_cb)
        timing_layout.addWidget(timing_radio_a)
        timing_layout.addWidget(timing_radio_b)
        timing_layout.addWidget(timing_btn)
        timing_layout.addStretch()
        toolbox.addItem(timing_page, "Timing")

        cal_notes = QPlainTextEdit(
            "Direct QPlainTextEdit page inside QToolBox.\n"
            "Should keep surface_inset background."
        )
        toolbox.addItem(cal_notes, "Calibration Notes")

        toolbox.addItem(QLabel("System status and safety limits."), "Safety")
        tb_layout.addWidget(toolbox)
        bottom_row.addWidget(toolbox_group, 1)

        layout.addLayout(bottom_row)
        layout.addStretch()

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setWidget(container)
        return scroll

    def _build_plots_page(self) -> QWidget:
        """Build an optional live plots preview page when plotting extras exist."""
        page = QWidget(self)
        layout = QHBoxLayout(page)

        xs = [i * (4.0 * math.pi / 120) for i in range(120)]
        series = [[math.sin(x + idx * 0.6) + idx * 0.5 for x in xs] for idx in range(4)]

        added_any = False

        try:
            import pyqtgraph as pg

            from qthemer.plots.pyqtgraph import trace_pen

            pg_plot = pg.PlotWidget(title="PyQtGraph Live Preview")
            pg_plot.setLabel("bottom", "Time", units="s")
            pg_plot.setLabel("left", "Amplitude", units="V")
            pg_plot.showGrid(x=True, y=True, alpha=0.35)
            pg_plot.addLegend()
            for idx, ys in enumerate(series):
                pg_plot.plot(
                    xs,
                    ys,
                    pen=trace_pen(self.manager.theme, idx, width=2),
                    name=f"Channel {idx + 1}",
                )
            self.manager.bind_plot(pg_plot, recolor_traces=True)
            layout.addWidget(pg_plot, 1)
            added_any = True
        except ImportError:
            pass

        try:
            from matplotlib.backends.backend_qtagg import (
                FigureCanvasQTAgg,
                NavigationToolbar2QT,
            )
            from matplotlib.figure import Figure

            fig = Figure(figsize=(5, 4), tight_layout=True)
            canvas = FigureCanvasQTAgg(fig)
            mpl_toolbar = NavigationToolbar2QT(canvas, page)
            ax = fig.add_subplot(111)
            for idx, ys in enumerate(series):
                ax.plot(xs, ys, linewidth=2, label=f"Channel {idx + 1}")
            ax.set_title("Matplotlib Live Preview")
            ax.set_xlabel("Time (s)")
            ax.set_ylabel("Amplitude (V)")
            ax.grid(True)
            ax.legend(loc="upper right", fontsize="small")

            self.manager.bind_plot(canvas, recolor_traces=True)
            self.manager.bind_plot(mpl_toolbar)

            mpl_panel = QWidget(page)
            mpl_layout = QVBoxLayout(mpl_panel)
            mpl_layout.setContentsMargins(0, 0, 0, 0)
            mpl_layout.addWidget(mpl_toolbar)
            mpl_layout.addWidget(canvas)
            layout.addWidget(mpl_panel, 1)
            added_any = True
        except ImportError:
            pass

        if not added_any:
            placeholder = QLabel(
                "Install optional plotting extras to preview live plot theming:\n"
                'pip install "qthemer[plots]"'
            )
            placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
            placeholder.setProperty("variant", "muted")
            layout.addWidget(placeholder)

        return page

    def _build_tabs_page(self) -> QWidget:
        """Build a nested QTabWidget showcase covering all 4 orientations & states."""
        page = QWidget(self)
        layout = QVBoxLayout(page)

        all_tab_widgets: list[QTabWidget] = []

        def _make_nested_stack(closable: bool) -> QTabWidget:
            positions = (
                ("North", QTabWidget.TabPosition.North),
                ("South", QTabWidget.TabPosition.South),
                ("West", QTabWidget.TabPosition.West),
                ("East", QTabWidget.TabPosition.East),
            )
            inner: QWidget = QLabel(
                "Closable Tabs\n(North → South → West → East)"
                if closable
                else "Standard Tabs\n(North → South → West → East)"
            )
            inner.setAlignment(Qt.AlignmentFlag.AlignCenter)
            inner.setProperty("variant", "muted")

            for label, pos in reversed(positions):
                tw = QTabWidget()
                tw.setTabPosition(pos)
                tw.setTabsClosable(closable)
                tw.tabCloseRequested.connect(
                    lambda idx, widget=tw: self.statusBar().showMessage(
                        f"Close requested on '{widget.tabText(idx)}'", 3000
                    )
                )
                tw.addTab(inner, f"{label} 1")
                second = QLabel(f"{label} 2 content")
                second.setAlignment(Qt.AlignmentFlag.AlignCenter)
                second.setProperty("variant", "muted")
                tw.addTab(second, f"{label} 2")
                disabled = QLabel(f"{label} disabled content")
                disabled.setAlignment(Qt.AlignmentFlag.AlignCenter)
                tw.addTab(disabled, f"{label} Off")
                tw.setTabEnabled(2, False)
                all_tab_widgets.append(tw)
                inner = tw

            assert isinstance(inner, QTabWidget)
            return inner

        # Top toggles for live document-mode and movable inspection
        controls = QHBoxLayout()
        doc_mode_cb = QCheckBox("Document mode", page)
        movable_cb = QCheckBox("Movable tabs", page)
        doc_mode_cb.toggled.connect(
            lambda checked: [tw.setDocumentMode(checked) for tw in all_tab_widgets]
        )
        movable_cb.toggled.connect(
            lambda checked: [tw.setMovable(checked) for tw in all_tab_widgets]
        )
        controls.addWidget(doc_mode_cb)
        controls.addWidget(movable_cb)
        controls.addStretch()
        layout.addLayout(controls)

        splitter = QSplitter(Qt.Orientation.Horizontal, page)
        standard_group = QGroupBox("Standard (Non-closable)", splitter)
        standard_layout = QVBoxLayout(standard_group)
        standard_layout.addWidget(_make_nested_stack(closable=False))

        closable_group = QGroupBox("Closable", splitter)
        closable_layout = QVBoxLayout(closable_group)
        closable_layout.addWidget(_make_nested_stack(closable=True))

        splitter.addWidget(standard_group)
        splitter.addWidget(closable_group)
        layout.addWidget(splitter, 1)

        return page

    def _build_inspector_dock(self) -> QDockWidget:
        """Build a dockable theme inspector displaying active token values."""
        dock = QDockWidget("Theme Inspector", self)
        dock.setObjectName("ThemeInspectorDock")
        dock.setAllowedAreas(
            Qt.DockWidgetArea.LeftDockWidgetArea
            | Qt.DockWidgetArea.RightDockWidgetArea
            | Qt.DockWidgetArea.BottomDockWidgetArea
        )

        body = QFrame(dock)
        body.setFrameShape(QFrame.Shape.Box)
        layout = QVBoxLayout(body)

        heading = QLabel("Active Configuration")
        heading.setProperty("variant", "heading")
        layout.addWidget(heading)

        self._inspector_labels: dict[str, QLabel] = {}
        form = QFormLayout()
        for key, title in (
            ("theme", "Theme:"),
            ("polarity", "Polarity:"),
            ("style_mode", "Style Mode:"),
            ("density", "Density:"),
            ("surface.window", "Window:"),
            ("surface.inset", "Inset:"),
            ("surface.control", "Control:"),
            ("accent.primary", "Accent:"),
            ("text.primary", "Text:"),
        ):
            lbl = QLabel()
            self._inspector_labels[key] = lbl
            form.addRow(title, lbl)
        layout.addLayout(form)
        layout.addStretch()

        dock.setWidget(body)
        return dock

    def _build_console_dock(self) -> QDockWidget:
        """Build a tabified dockable activity log using a QFrame card container."""
        dock = QDockWidget("Activity Log", self)
        dock.setObjectName("ActivityLogDock")
        dock.setAllowedAreas(
            Qt.DockWidgetArea.LeftDockWidgetArea
            | Qt.DockWidgetArea.RightDockWidgetArea
            | Qt.DockWidgetArea.BottomDockWidgetArea
        )

        body = QFrame(dock)
        body.setFrameShape(QFrame.Shape.NoFrame)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)

        log_edit = QPlainTextEdit(body)
        log_edit.setPlainText(
            "[info] qthemer workbench initialized\n"
            "[info] QFrame card dock container\n"
            "[info] Tabified with Theme Inspector"
        )
        layout.addWidget(log_edit)

        dock.setWidget(body)
        return dock

    def _build_status_bar(self) -> None:
        """Initialize the main window status bar with a progress indicator."""
        status = QStatusBar(self)
        self.setStatusBar(status)
        status.showMessage("Ready — qthemer dynamic workbench")

        progress = QProgressBar()
        progress.setMaximumWidth(140)
        progress.setValue(65)
        status.addPermanentWidget(progress)

    def _sync_controls_from_manager(self) -> None:
        """Synchronize toolbars, menus, and inspector labels with manager state."""
        theme = self.manager.theme
        style_mode = self.manager.style_mode
        density = self.manager.density

        with QSignalBlocker(self._theme_combo):
            idx = self._theme_combo.findData(theme.name)
            if idx >= 0:
                self._theme_combo.setCurrentIndex(idx)

        with QSignalBlocker(self._mode_combo):
            idx = self._mode_combo.findData(style_mode.value)
            if idx >= 0:
                self._mode_combo.setCurrentIndex(idx)

        with QSignalBlocker(self._density_combo):
            idx = self._density_combo.findData(density.value)
            if idx >= 0:
                self._density_combo.setCurrentIndex(idx)

        if style_mode in self._style_mode_actions:
            self._style_mode_actions[style_mode].setChecked(True)
        if density in self._density_actions:
            self._density_actions[density].setChecked(True)

        self._inspector_labels["theme"].setText(f"{theme.display_name} ({theme.name})")
        self._inspector_labels["polarity"].setText("Dark" if theme.is_dark else "Light")
        self._inspector_labels["style_mode"].setText(style_mode.value)
        self._inspector_labels["density"].setText(density.value)
        for token_key in (
            "surface.window",
            "surface.inset",
            "surface.control",
            "accent.primary",
            "text.primary",
        ):
            self._inspector_labels[token_key].setText(theme.get_color(token_key))

    def _on_theme_changed(self, _theme_name: str) -> None:
        """Refresh preview widgets and inspector state when theme changes."""
        self._preview_widget.update_status_colors(self.manager.theme)
        self._pixmap_gallery.refresh_icons()
        self._sync_controls_from_manager()

    def _on_theme_combo_changed(self, index: int) -> None:
        theme_name = self._theme_combo.itemData(index)
        if isinstance(theme_name, str):
            self.manager.set_theme(theme_name)

    def _on_mode_combo_changed(self, index: int) -> None:
        mode = self._mode_combo.itemData(index)
        if isinstance(mode, str):
            self.manager.set_style_mode(mode)

    def _on_density_combo_changed(self, index: int) -> None:
        density = self._density_combo.itemData(index)
        if isinstance(density, str):
            self.manager.set_density(density)

    def _open_file_dialog(self) -> None:
        QFileDialog.getOpenFileName(self, "Select File")

    def _open_folder_dialog(self) -> None:
        QFileDialog.getExistingDirectory(self, "Select Folder")

    def _open_example_dialog(self) -> None:
        dialog = _SampleDialog(self)
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    def _open_example_messagebox(
        self,
        kind: Literal["info", "warning", "critical", "question"] | None = None,
    ) -> None:
        msg_box = QMessageBox(self)
        kind_str = kind if kind is not None else "info"
        msg_box.setWindowTitle("Example QMessageBox")
        msg_box.setText(f"This is an example {kind_str} message box.")
        msg_box.setInformativeText("You can add more details here.")
        msg_box.setDetailedText("This is the detailed text that can be expanded.")

        if kind == "warning":
            msg_box.setIcon(QMessageBox.Icon.Warning)
            msg_box.setStandardButtons(
                QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel
            )
        elif kind == "critical":
            msg_box.setIcon(QMessageBox.Icon.Critical)
            msg_box.setStandardButtons(
                QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel
            )
        elif kind == "question":
            msg_box.setIcon(QMessageBox.Icon.Question)
            msg_box.setStandardButtons(
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No
                | QMessageBox.StandardButton.Cancel
            )
        else:
            msg_box.setIcon(QMessageBox.Icon.Information)
            msg_box.setStandardButtons(
                QMessageBox.StandardButton.Save
                | QMessageBox.StandardButton.Discard
                | QMessageBox.StandardButton.Cancel
                | QMessageBox.StandardButton.Ok
            )

        msg_box.setDefaultButton(QMessageBox.StandardButton.Ok)
        msg_box.exec()


def main() -> None:
    """Launch the qthemer demonstration workbench application."""
    app = QApplication(sys.argv)

    manager = ThemeManager(
        style_mode=StyleMode.FULL, density=Density.NORMAL, apply_on_init=False
    )
    manager.restore_state()
    window = DemoMainWindow(manager=manager)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
