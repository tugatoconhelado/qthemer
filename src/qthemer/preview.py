"""Demonstration and preview widget for qthemer themes.

Provides ``ThemePreviewWidget``, an interactive tabbed gallery showcasing common
Qt widgets (inputs, buttons, selection controls, table/tree/list views, splitters,
labels, and disabled states) used inside ``ThemeSelectorDialog`` and standalone demos.
"""

from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import (
    QBrush,
    QGuiApplication,
    QIcon,
    QPixmap,
    QStandardItem,
    QStandardItemModel,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QScrollBar,
    QSlider,
    QSpinBox,
    QSplitter,
    QStyle,
    QTableView,
    QTabWidget,
    QTextEdit,
    QToolBar,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

import qthemer
from qthemer.theme import Theme


class _TabMixin:
    """Mixin providing common UI factory helpers for gallery preview tabs."""

    @staticmethod
    def _heading(text: str) -> QLabel:
        """Create a styled heading label using the ``variant="heading"`` property."""
        lbl = QLabel(text)
        lbl.setProperty("variant", "heading")
        return lbl

    @staticmethod
    def _group(title: str, layout) -> QGroupBox:
        """Create a styled ``QGroupBox`` with the given title and layout."""
        gb = QGroupBox(title)
        gb.setLayout(layout)
        return gb


class ThemePreviewWidget(QWidget, _TabMixin):
    """Interactive tabbed widget demonstrating theme styling across standard Qt widgets.

    Displays multiple categories of controls in tabbed pages:
    - **Inputs**: Line edits, text areas, password inputs, spinners, comboboxes.
    - **Buttons**: Push buttons, tool buttons, accent variants, toolbars.
    - **Selection**: Checkboxes, radio buttons, sliders, progress bars.
    - **Views**: Tables, trees, lists, and status indicator item colors.
    - **Structure**: Group boxes, frames, splitters, tab panes.
    - **Labels**: Heading, muted, and status text styling.
    - **Disabled**: Gallery of inactive/disabled widgets.

    Parameters
    ----------
    parent : PySide6.QtWidgets.QWidget or None, default=None
        Parent widget.
    *args : Any
        Additional positional arguments passed to ``QWidget.__init__``.
    **kwargs : Any
        Additional keyword arguments passed to ``QWidget.__init__``.

    Attributes
    ----------
    _status_items : list[tuple[QStandardItem | QListWidgetItem, str]]
        Tracked items whose foreground brush is updated via ``update_status_colors()``.

    Examples
    --------
    >>> preview = ThemePreviewWidget()
    >>> manager.apply_theme_to_widget(preview, "catppuccin_mocha")
    """

    def __init__(self, parent=None, *args, **kwargs):
        super().__init__(*args, parent=parent, **kwargs)
        self.setWindowTitle("Theme Preview")
        self.resize(660, 540)
        self._status_items: list[tuple[QStandardItem | QListWidgetItem, str]] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 0, 4)

        tabs = QTabWidget(parent=self)
        layout.addWidget(tabs)

        tabs.addTab(self._build_inputs_tab(), "Inputs")
        tabs.addTab(self._build_buttons_tab(), "Buttons")
        tabs.addTab(self._build_selection_tab(), "Selection")
        tabs.addTab(self._build_views_tab(), "Views")
        tabs.addTab(self._build_structure_tab(), "Structure")
        tabs.addTab(self._build_labels_tab(), "Labels")
        tabs.addTab(self._build_disabled_tab(), "Disabled")

    # ================================================================
    # Tab 1 — Inputs
    # ================================================================

    def _build_inputs_tab(self) -> QWidget:
        tab = QWidget(parent=self)
        layout = QVBoxLayout(tab)

        layout.addWidget(self._heading("Text Inputs"))

        normal = QLineEdit("Normal text input", parent=tab)
        disabled = QLineEdit("Disabled text input", parent=tab)
        disabled.setEnabled(False)
        with_placeholder = QLineEdit(parent=tab)
        with_placeholder.setPlaceholderText("Placeholder text...")
        password_edit = QLineEdit("some password", parent=tab)
        password_edit.setClearButtonEnabled(True)
        password_edit.setEchoMode(QLineEdit.EchoMode.Password)

        text_edit = QTextEdit()
        text_edit.setPlainText(
            "QTextEdit — Rich text editor widget.\nSecond line for testing."
        )

        plain = QPlainTextEdit()
        plain.setPlainText("QPlainTextEdit — Plain text editor.\nLine two.")

        layout.addWidget(normal)
        layout.addWidget(disabled)
        layout.addWidget(with_placeholder)
        layout.addWidget(password_edit)
        layout.addWidget(text_edit)
        layout.addWidget(plain)

        layout.addWidget(self._heading("Spinners"))

        spin_row = QHBoxLayout()
        spin_row.addWidget(QLabel("QSpinBox:"))
        spin = QSpinBox()
        spin.setRange(0, 100)
        spin.setValue(42)
        spin_row.addWidget(spin)

        spin_row.addWidget(QLabel("QDoubleSpinBox:"))
        dspin = QDoubleSpinBox()
        dspin.setRange(0.0, 1.0)
        dspin.setSingleStep(0.1)
        dspin.setValue(0.75)
        spin_row.addWidget(dspin)
        layout.addLayout(spin_row)

        layout.addWidget(self._heading("Combo Boxes"))

        combo_row = QHBoxLayout()
        combo = QComboBox()
        combo.addItems(["Option One", "Option Two", "Option Three"])
        combo.setCurrentIndex(1)
        combo_row.addWidget(combo)

        combo_editable = QComboBox()
        combo_editable.setEditable(True)
        combo_editable.addItems(["Apple", "Banana", "Cherry"])
        combo_editable.setCurrentText("Banana")
        combo_row.addWidget(combo_editable)
        layout.addLayout(combo_row)

        # Disabled combos
        disabled_row = QHBoxLayout()
        combo_disabled = QComboBox()
        combo_disabled.addItems(["Disabled Combo"])
        combo_disabled.setEnabled(False)
        disabled_row.addWidget(combo_disabled)

        spin_disabled = QSpinBox()
        spin_disabled.setValue(10)
        spin_disabled.setEnabled(False)
        disabled_row.addWidget(spin_disabled)
        layout.addLayout(disabled_row)

        layout.addStretch()
        scrollable_tab = QScrollArea(self, widgetResizable=True)
        scrollable_tab.setWidget(tab)
        return scrollable_tab

    # ================================================================
    # Tab 2 — Buttons
    # ================================================================

    def _build_buttons_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        layout.addWidget(self._heading("Button Variants"))

        # Normal buttons
        normal_row = QHBoxLayout()
        normal_row.addWidget(QPushButton("Normal", autoDefault=False))
        normal_row.addWidget(QPushButton("Hover Test", autoDefault=False))
        nrm_disabled = QPushButton("Disabled")
        nrm_disabled.setEnabled(False)
        normal_row.addWidget(nrm_disabled)
        layout.addLayout(normal_row)

        # Accent buttons
        accent_row = QHBoxLayout()
        prim = QPushButton("Primary")
        prim.setObjectName("primaryButton")
        prim.setProperty("variant", "primary")
        accent_row.addWidget(prim)

        sec = QPushButton("Secondary", autoDefault=False)
        sec.setObjectName("secondaryButton")
        sec.setProperty("variant", "secondary")
        accent_row.addWidget(sec)

        danger = QPushButton("Danger", autoDefault=False)
        danger.setObjectName("dangerButton")
        danger.setProperty("variant", "danger")
        accent_row.addWidget(danger)
        layout.addLayout(accent_row)

        # Disabled accent buttons
        disabled_accent_row = QHBoxLayout()
        prim_d = QPushButton("Primary Disabled")
        prim_d.setObjectName("primaryButton")
        prim_d.setEnabled(False)
        disabled_accent_row.addWidget(prim_d)

        sec_d = QPushButton("Secondary Disabled")
        sec_d.setObjectName("secondaryButton")
        sec_d.setEnabled(False)
        disabled_accent_row.addWidget(sec_d)

        danger_d = QPushButton("Danger Disabled")
        danger_d.setObjectName("dangerButton")
        danger_d.setEnabled(False)
        disabled_accent_row.addWidget(danger_d)
        layout.addLayout(disabled_accent_row)

        layout.addWidget(self._heading("Tool Buttons"))

        # Toolbar with tool buttons
        toolbar = QToolBar("Demo Toolbar")
        icon_btn = QToolButton()
        icon_btn.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_MediaPlay))
        icon_btn.setToolTip("Run Experiment")
        toolbar.addWidget(icon_btn)

        toolbar.addAction("Normal")
        toolbar.addSeparator()

        checkable = QToolButton()
        checkable.setCheckable(True)
        checkable.setText("Checkable")
        toolbar.addWidget(checkable)

        bottom_tb = QToolBar("Bottom Toolbar")
        checked = QToolButton()
        checked.setCheckable(True)
        checked.setChecked(True)
        checked.setText("Checked")
        bottom_tb.addWidget(checked)

        disabled_tb = QToolButton()
        disabled_tb.setText("Disabled")
        disabled_tb.setEnabled(False)
        bottom_tb.addWidget(disabled_tb)

        disabled_checked_tb = QToolButton()
        disabled_checked_tb.setText("Checked & Disabled")
        disabled_checked_tb.setCheckable(True)
        disabled_checked_tb.setChecked(True)
        disabled_checked_tb.setEnabled(False)
        bottom_tb.addWidget(disabled_checked_tb)

        menu_tb = QToolButton()
        menu_tb.setText("Menu")
        menu_tb.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        menu = QMenu(menu_tb)
        menu.addAction("Menu Item 1")
        menu.addAction("Menu Item 2")
        menu_tb.setMenu(menu)
        bottom_tb.addWidget(menu_tb)

        layout.addWidget(toolbar)
        layout.addWidget(bottom_tb)

        layout.addStretch()
        scrollable_tab = QScrollArea(self, widgetResizable=True)
        scrollable_tab.setWidget(tab)
        return scrollable_tab

    # ================================================================
    # Tab 3 — Selection widgets
    # ================================================================

    def _build_selection_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        layout.addWidget(self._heading("Checkboxes"))

        cb_row = QHBoxLayout()
        cb_col1 = QVBoxLayout()
        cb_col1.addWidget(QCheckBox("Unchecked"))
        cb1 = QCheckBox("Checked")
        cb1.setChecked(True)
        cb_col1.addWidget(cb1)
        cb_row.addLayout(cb_col1)

        cb_col2 = QVBoxLayout()
        cb_tri = QCheckBox("Tristate (partial)")
        cb_tri.setTristate(True)
        cb_tri.setCheckState(Qt.CheckState.PartiallyChecked)
        cb_col2.addWidget(cb_tri)
        cb_dis = QCheckBox("Disabled")
        cb_dis.setEnabled(False)
        cb_col2.addWidget(cb_dis)
        cb_row.addLayout(cb_col2)

        cb_checked_dis = QCheckBox("Checked & Disabled")
        cb_checked_dis.setChecked(True)
        cb_checked_dis.setEnabled(False)
        cb_row.addWidget(cb_checked_dis)
        layout.addLayout(cb_row)

        layout.addWidget(self._heading("Radio Buttons"))

        rb_row = QHBoxLayout()
        rb_col1 = QVBoxLayout()
        rb1 = QRadioButton("Option A")
        rb1.setChecked(True)
        rb_col1.addWidget(rb1)
        rb_col1.addWidget(QRadioButton("Option B"))
        rb_row.addLayout(rb_col1)

        rb_col2 = QVBoxLayout()
        rb_dis = QRadioButton("Disabled")
        rb_dis.setEnabled(False)
        rb_col2.addWidget(rb_dis)
        rb_sel_dis = QRadioButton("Selected & Disabled")
        rb_sel_dis.setChecked(True)
        rb_sel_dis.setEnabled(False)
        rb_col2.addWidget(rb_sel_dis)
        rb_row.addLayout(rb_col2)
        layout.addLayout(rb_row)

        layout.addWidget(self._heading("Slider"))

        slider_layout = QHBoxLayout()
        slider_left_layout = QVBoxLayout()

        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(0, 100)
        slider.setValue(60)
        slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        slider.setTickInterval(20)
        slider_left_layout.addWidget(slider)

        disabled_slider = QSlider(Qt.Orientation.Horizontal)
        disabled_slider.setRange(0, 100)
        disabled_slider.setValue(30)
        disabled_slider.setEnabled(False)
        slider_left_layout.addWidget(disabled_slider)
        slider_layout.addLayout(slider_left_layout)

        vertical_slider = QSlider(Qt.Orientation.Vertical)
        vertical_slider.setRange(0, 100)
        vertical_slider.setValue(80)
        vertical_slider.setTickPosition(QSlider.TickPosition.TicksLeft)
        vertical_slider.setTickInterval(10)
        vertical_slider.setMinimumHeight(100)
        slider_layout.addWidget(vertical_slider)

        vertical_slider_disabled = QSlider(Qt.Orientation.Vertical)
        vertical_slider_disabled.setRange(0, 100)
        vertical_slider_disabled.setValue(20)
        vertical_slider_disabled.setEnabled(False)
        vertical_slider_disabled.setTickPosition(QSlider.TickPosition.TicksLeft)
        vertical_slider_disabled.setTickInterval(10)
        vertical_slider_disabled.setMinimumHeight(100)
        slider_layout.addWidget(vertical_slider_disabled)

        layout.addLayout(slider_layout)

        layout.addWidget(self._heading("Progress"))

        progress = QProgressBar()
        progress.setValue(75)
        layout.addWidget(progress)

        progress_indeterminate = QProgressBar()
        progress_indeterminate.setMinimum(0)
        progress_indeterminate.setMaximum(0)  # Busy indicator
        layout.addWidget(progress_indeterminate)

        progress_low = QProgressBar()
        progress_low.setValue(10)
        layout.addWidget(progress_low)

        layout.addStretch()
        scrollable_tab = QScrollArea(self, widgetResizable=True)
        scrollable_tab.setWidget(tab)
        return scrollable_tab

    # ================================================================
    # Tab 4 — Data Views
    # ================================================================

    def _build_views_tab(self):
        tab = QWidget(self)
        layout = QVBoxLayout(tab)

        layout.addWidget(self._heading("Tree Widget"))

        tree = QTreeWidget(tab)
        tree.setHeaderLabels(["Column 1", "Column 2"])
        tree.setAlternatingRowColors(True)
        for i in range(3):
            parent = QTreeWidgetItem(tree, [f"Parent {i}", f"Value {i}"])
            for j in range(3):
                QTreeWidgetItem(parent, [f"Child {i}.{j}", f"Data {i}.{j}"])
        tree.setMinimumHeight(120)
        layout.addWidget(tree)
        tree.header().setSectionsClickable(True)
        tree.expandAll()

        layout.addWidget(self._heading("Table View"))

        model = QStandardItemModel(4, 3, tab)
        model.setHorizontalHeaderLabels(["Name", "Type", "Status"])
        table_rows = [
            ("Module 1", "Device", "Idle (Ready)", "status.success"),
            ("Module 2", "Measurement", "Busy (Scanning)", "status.warning"),
            ("Module 3", "GUI", "Fault Detected", "status.error"),
            ("Module 4", "Experiment", "Disconnected", "status.trace"),
        ]
        for row, (mod_name, mod_type, status_text, token_key) in enumerate(table_rows):
            model.setItem(row, 0, QStandardItem(mod_name))
            model.setItem(row, 1, QStandardItem(mod_type))
            status_item = QStandardItem(status_text)
            model.setItem(row, 2, status_item)
            self._status_items.append((status_item, token_key))

        table = QTableView()
        table.setModel(model)
        table.setAlternatingRowColors(True)
        table.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        table.horizontalHeader().setStretchLastSection(True)
        table.setMinimumHeight(120)
        layout.addWidget(table)

        layout.addWidget(self._heading("List Widget (Status / Log Levels)"))

        list_widget = QListWidget()
        log_entries = [
            ("status.trace", "TRACE — Fine-grained hardware register poll"),
            ("status.debug", "DEBUG — Connected to controller on port"),
            ("status.info", "INFO — Experiment sequence initialized"),
            ("status.success", "SUCCESS — Laser locked and stabilized"),
            (
                "status.warning",
                "WARNING — Temperature approaching upper threshold",
            ),
            ("status.error", "ERROR — Timeout waiting for trigger pulse"),
            ("status.critical", "CRITICAL — Unrecoverable error occurred!"),
        ]
        for token_key, label in log_entries:
            item = QListWidgetItem(label)
            list_widget.addItem(item)
            self._status_items.append((item, token_key))
        list_widget.setMinimumHeight(110)
        layout.addWidget(list_widget)

        layout.addStretch()
        scrollable_tab = QScrollArea(self, widgetResizable=True)
        scrollable_tab.setWidget(tab)
        return scrollable_tab

    # ================================================================
    # Tab 5 — Structure (panels, splitters, scrollbars, tooltips)
    # ================================================================

    def _build_structure_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        layout.addWidget(self._heading("Group Boxes"))

        gb_row = QHBoxLayout()
        gb_row_2 = QHBoxLayout()

        # Simple vertical group
        vbox = QVBoxLayout()
        vbox.addWidget(QPushButton("Button in group"))
        vbox.addWidget(QCheckBox("Checkbox in group"))
        gb1 = self._group("Vertical Group", vbox)
        gb_row.addWidget(gb1)

        # Form-like group
        fbox = QVBoxLayout()
        fbox.addWidget(QLabel("Name:"))
        fbox.addWidget(QLineEdit("Input in group"))
        fbox.addWidget(QLabel("Description:"))
        fbox.addWidget(QTextEdit("Multi-line\ntext in a group box."))
        gb2 = self._group("Form Group", fbox)
        gb2.setCheckable(True)
        gb_row.addWidget(gb2)
        layout.addLayout(gb_row)

        disabled_gb_layout = QVBoxLayout()
        disabled_gb = self._group("Disabled Group", disabled_gb_layout)
        disabled_gb.setEnabled(False)
        disabled_gb_layout.addWidget(QLabel("This group is disabled"))
        disabled_gb_layout.addWidget(QPushButton("Button"))
        gb_row_2.addWidget(disabled_gb)

        disabled_gb2_layout = QVBoxLayout()
        disabled_gb_checkable = self._group(
            "Disabled Checkable Group", disabled_gb2_layout
        )
        disabled_gb_checkable.setCheckable(True)
        disabled_gb_checkable.setChecked(True)
        disabled_gb_checkable.setEnabled(False)
        disabled_gb2_layout.addWidget(QLabel("This checkable group is disabled"))
        disabled_gb2_layout.addWidget(QPushButton("Button"))
        gb_row_2.addWidget(disabled_gb_checkable)
        layout.addLayout(gb_row_2)

        layout.addWidget(self._heading("Frames & Dividers"))

        shadow_row = QHBoxLayout()
        shadow_row.addWidget(QLabel("Frame shadow:"))
        shadow_combo = QComboBox()
        for shadow in (
            QFrame.Shadow.Plain,
            QFrame.Shadow.Raised,
            QFrame.Shadow.Sunken,
        ):
            shadow_combo.addItem(shadow.name, userData=shadow)
        shadow_row.addWidget(shadow_combo)
        shadow_row.addStretch()
        layout.addLayout(shadow_row)

        frames_grid = QGridLayout()
        for col in range(3):
            frames_grid.setColumnStretch(col, 1)

        sample_frames: list[QFrame] = []
        for idx, shape in enumerate(
            (
                QFrame.Shape.StyledPanel,
                QFrame.Shape.Panel,
                QFrame.Shape.Box,
                QFrame.Shape.WinPanel,
                QFrame.Shape.NoFrame,
            )
        ):
            frame = QFrame()
            frame.setFrameShape(shape)
            f_layout = QVBoxLayout(frame)
            f_layout.addWidget(QLabel(f"QFrame ({shape.name})"))
            f_muted = QLabel(f"{shape.name} framed container")
            f_muted.setProperty("variant", "muted")
            f_layout.addWidget(f_muted)
            frames_grid.addWidget(frame, idx // 3, idx % 3)
            sample_frames.append(frame)

        dividers_frame = QFrame()
        dividers_frame.setFrameShape(QFrame.Shape.NoFrame)
        dividers_layout = QHBoxLayout(dividers_frame)

        hf_layout = QVBoxLayout()
        hf_layout.addWidget(QLabel("HLine Frame"))
        hline = QFrame()
        hline.setFrameShape(QFrame.Shape.HLine)
        hf_layout.addWidget(hline)
        dividers_layout.addLayout(hf_layout)

        vline_row = QHBoxLayout()
        vline_row.addWidget(QLabel("Left of VLine"))
        vline = QFrame()
        vline.setFrameShape(QFrame.Shape.VLine)
        vline_row.addWidget(vline)
        vline_row.addWidget(QLabel("Right of VLine"))
        dividers_layout.addLayout(vline_row)

        sample_frames.extend((hline, vline))
        frames_grid.addWidget(dividers_frame, 1, 2)
        layout.addLayout(frames_grid)

        def _on_shadow_changed(index: int) -> None:
            selected = shadow_combo.itemData(index)
            if isinstance(selected, QFrame.Shadow):
                for sample in sample_frames:
                    sample.setFrameShadow(selected)
                    sample.style().unpolish(sample)
                    sample.style().polish(sample)
                    sample.update()

        shadow_combo.currentIndexChanged.connect(_on_shadow_changed)

        layout.addWidget(self._heading("Splitter"))

        splitter = QSplitter(Qt.Orientation.Horizontal)
        left_frame = QFrame()
        left_frame.setFrameShape(QFrame.Shape.StyledPanel)
        left_layout = QVBoxLayout(left_frame)
        left_layout.addWidget(QLabel("Left panel"))

        right_frame = QFrame()
        right_frame.setFrameShape(QFrame.Shape.StyledPanel)
        right_layout = QVBoxLayout(right_frame)
        right_layout.addWidget(QLabel("Right panel"))

        splitter.addWidget(left_frame)
        splitter.addWidget(right_frame)
        splitter.setMinimumHeight(60)
        layout.addWidget(splitter)

        layout.addWidget(self._heading("Scrollbar"))

        scroll_row = QHBoxLayout()
        scroll_row.addWidget(QLabel("Horizontal scrollbar:"))

        h_scroll = QScrollBar(Qt.Orientation.Horizontal)
        h_scroll.setRange(0, 100)
        h_scroll.setValue(30)
        h_scroll.setMinimumWidth(200)
        scroll_row.addWidget(h_scroll)
        layout.addLayout(scroll_row)

        v_scroll_row = QHBoxLayout()
        v_scroll_row.addWidget(QLabel("Vertical scrollbar:"))

        v_scroll = QScrollBar(Qt.Orientation.Vertical)
        v_scroll.setRange(0, 100)
        v_scroll.setValue(50)
        v_scroll.setMinimumHeight(100)
        v_scroll_row.addWidget(v_scroll)
        v_scroll_row.addStretch()
        layout.addLayout(v_scroll_row)

        layout.addWidget(self._heading("Tool Tip Area (hover me)"))
        tip_label = QLabel("Hover over this label to see a themed tooltip")
        tip_label.setToolTip(
            "This is a themed tooltip!\n"
            "The popup border and background come from your theme.\n"
            "Try right clicking this item"
        )
        tip_label.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        tip_label.customContextMenuRequested.connect(
            lambda pos: self._show_context_menu(tip_label, pos)
        )
        layout.addWidget(tip_label)

        layout.addStretch()
        scrollable_tab = QScrollArea(self, widgetResizable=True)
        scrollable_tab.setWidget(tab)
        return scrollable_tab

    # ================================================================
    # Tab 6 — Labels
    # ================================================================

    def _build_labels_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        layout.addWidget(self._heading("Label Variants"))

        lbl_row = QVBoxLayout()
        heading = QLabel("Heading label")
        heading.setProperty("variant", "heading")
        lbl_row.addWidget(heading)

        subheading = QLabel("Subheading label")
        subheading.setProperty("variant", "subheading")
        lbl_row.addWidget(subheading)
        lbl_row.addWidget(QLabel("Normal label"))

        disabled_lbl = QLabel("Disabled label")
        disabled_lbl.setProperty("disabled", True)
        disabled_lbl.setEnabled(False)
        lbl_row.addWidget(disabled_lbl)

        muted_lbl = QLabel("Muted label")
        muted_lbl.setProperty("variant", "muted")
        lbl_row.addWidget(muted_lbl)

        success_lbl = QLabel("Success label")
        success_lbl.setProperty("variant", "success")
        warning_lbl = QLabel("Warning label")
        warning_lbl.setProperty("variant", "warning")
        error_lbl = QLabel("Error label")
        error_lbl.setProperty("variant", "error")
        danger_lbl = QLabel("Danger label")
        danger_lbl.setProperty("variant", "danger")
        lbl_row.addWidget(success_lbl)
        lbl_row.addWidget(warning_lbl)
        lbl_row.addWidget(error_lbl)
        lbl_row.addWidget(danger_lbl)
        layout.addLayout(lbl_row)

        layout.addWidget(self._heading("Icons"))

        icons_dir = Path(qthemer.__file__).parent / "resources" / "icons"
        row = QHBoxLayout()

        for name in ("check", "minus", "chevron_down", "chevron_right"):
            lbl = QLabel()
            lbl.setPixmap(QPixmap(str(icons_dir / f"{name}.svg")))
            row.addWidget(lbl)

        for sp in (
            QStyle.StandardPixmap.SP_MediaPlay,
            QStyle.StandardPixmap.SP_DialogOkButton,
            QStyle.StandardPixmap.SP_TrashIcon,
        ):
            icon = self.style().standardIcon(sp)
            for mode in (QIcon.Mode.Normal, QIcon.Mode.Disabled):
                lbl = QLabel()
                lbl.setPixmap(icon.pixmap(16, 16, mode))
                row.addWidget(lbl)

        row.addStretch()
        layout.addLayout(row)

        layout.addStretch()
        scrollable_tab = QScrollArea(self, widgetResizable=True)
        scrollable_tab.setWidget(tab)
        return scrollable_tab

    # ================================================================
    # Tab 7 — Disabled tab
    # ================================================================

    def _build_disabled_tab(self):
        tab = QWidget()
        tab.setEnabled(False)
        layout = QVBoxLayout(tab)
        layout.addWidget(QLabel("This tab is disabled."))
        layout.addWidget(
            QLabel("You can still see it, but you can't interact with it.")
        )
        layout.addWidget(
            QLabel(
                "This is useful for showing information that is not currently relevant."
            )
        )
        layout.addWidget(QPushButton("Button"))
        scrollable_tab = QScrollArea(self, widgetResizable=True)
        scrollable_tab.setWidget(tab)
        return scrollable_tab

    # ================================================================
    # Helpers
    # ================================================================

    def update_status_colors(self, theme: Theme) -> None:
        """Update foreground colors of all tracked status items from ``tokens.status``.

        Parameters
        ----------
        theme : Theme
            Active theme providing updated status colors.
        """
        for item, token_key in self._status_items:
            color = theme.get_qcolor(token_key)
            item.setForeground(QBrush(color))

    def _show_context_menu(self, widget: QWidget, pos) -> None:
        menu = QMenu(self)

        menu.addAction("Regular action")
        menu.addAction("Checked action").setCheckable(True)
        menu.actions()[1].setChecked(True)

        disabled = menu.addAction("Disabled action")
        disabled.setEnabled(False)

        menu.addSeparator()

        # Shows icon tinting inside menus too
        play = menu.addAction(
            self.style().standardIcon(QStyle.StandardPixmap.SP_MediaPlay),
            "Icon action",
        )
        play.triggered.connect(lambda: None)

        sub_menu = QMenu("Submenu", menu)
        sub_menu.addAction("Submenu action 1")
        sub_menu.addAction("Submenu action 2")
        menu.addMenu(sub_menu)

        try:
            menu.exec(widget.mapToGlobal(pos))
        finally:
            menu.deleteLater()


class StandardPixmapGallery(QWidget):
    """Gallery displaying all QStyle.StandardPixmap icons."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._items: list[tuple[str, QStyle.StandardPixmap, QToolButton]] = []

        layout = QVBoxLayout(self)

        # Optional search bar
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText(
            "Filter standard icons (e.g., 'dialog', 'arrow', 'file')..."
        )
        self.search_box.textChanged.connect(self._filter_items)
        layout.addWidget(self.search_box)

        # Scroll Area for the grid of icons
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        self.grid = QGridLayout(container)
        self.grid.setSpacing(12)

        # Introspect all SP_ enums
        self._populate_grid()

        scroll.setWidget(container)
        layout.addWidget(scroll)

    def _populate_grid(self) -> None:
        # Dynamically discover all standard pixmaps
        sp_members = sorted(
            [name for name in dir(QStyle.StandardPixmap) if name.startswith("SP_")]
        )

        cols = 3  # Or 4 depending on window width
        for index, name in enumerate(sp_members):
            sp_enum = getattr(QStyle.StandardPixmap, name)

            btn = QToolButton()
            btn.setIconSize(QSize(32, 32))
            btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            # Strip SP_ prefix for cleaner label, or keep it
            clean_name = name.removeprefix("SP_")
            btn.setText(clean_name)
            btn.setToolTip(f"QStyle.StandardPixmap.{name}\n(Click to copy)")
            btn.setSizePolicy(
                btn.sizePolicy().horizontalPolicy(),
                btn.sizePolicy().verticalPolicy(),
            )

            # Click to copy
            btn.clicked.connect(lambda _, n=name: self._copy_to_clipboard(n))

            row, col = divmod(index, cols)
            self.grid.addWidget(btn, row, col)
            self._items.append((name, sp_enum, btn))

        self.refresh_icons()

    def refresh_icons(self) -> None:
        """Refresh icon pixmaps from the current active QStyle."""
        style = self.style()
        for _name, sp_enum, btn in self._items:
            btn.setIcon(style.standardIcon(sp_enum))

    def _filter_items(self, text: str) -> None:
        query = text.strip().lower()
        for name, _, btn in self._items:
            btn.setVisible(query in name.lower())

    def _copy_to_clipboard(self, enum_name: str) -> None:
        clipboard = QGuiApplication.clipboard()
        if clipboard:
            clipboard.setText(f"QStyle.StandardPixmap.{enum_name}")
