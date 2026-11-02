"""Demo application for theming system."""

import dis

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QRadioButton,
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

from qthemer.builtins import DARK_TOKENS
from qthemer.tokens import ColorTokens


class _TabMixin:
    """Mini-mixin with common helpers for demo tabs."""

    @staticmethod
    def _heading(text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setProperty("variant", "heading")
        return lbl

    @staticmethod
    def _group(title: str, layout) -> QGroupBox:
        gb = QGroupBox(title)
        gb.setLayout(layout)
        return gb


class ThemeDemo(QWidget, _TabMixin):
    """A demonstration window for the available themes."""

    def __init__(self, parent=None, *args, **kwargs):
        super().__init__(*args, parent=parent, **kwargs)
        self.setWindowTitle("Quest Modern Theme Demo")
        self.resize(660, 540)
        self._status_items: list[tuple[QStandardItem | QListWidgetItem, str]] = []

        layout = QVBoxLayout(self)

        tabs = QTabWidget(parent=self)
        layout.addWidget(tabs)

        tabs.addTab(self._build_inputs_tab(), "Inputs")
        tabs.addTab(self._build_buttons_tab(), "Buttons")
        tabs.addTab(self._build_selection_tab(), "Selection")
        tabs.addTab(self._build_views_tab(), "Views")
        tabs.addTab(self._build_structure_tab(), "Structure")
        tabs.addTab(self._build_labels_tab(), "Labels")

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

        text_edit = QTextEdit()
        text_edit.setPlainText(
            "QTextEdit – Rich text editor widget.\nSecond line for testing."
        )

        plain = QPlainTextEdit()
        plain.setPlainText("QPlainTextEdit – Plain text editor.\nLine two.")

        layout.addWidget(normal)
        layout.addWidget(disabled)
        layout.addWidget(with_placeholder)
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
        return tab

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

        toolbar.widgetForAction(toolbar.addAction("Normal"))
        toolbar.addSeparator()

        checkable = QToolButton()
        checkable.setCheckable(True)
        checkable.setText("Checkable")
        toolbar.addWidget(checkable)

        checked = QToolButton()
        checked.setCheckable(True)
        checked.setChecked(True)
        checked.setText("Checked")
        toolbar.addWidget(checked)

        disabled_tb = QToolButton()
        disabled_tb.setText("Disabled")
        disabled_tb.setEnabled(False)
        toolbar.addWidget(disabled_tb)

        disabled_checked_tb = QToolButton()
        disabled_checked_tb.setText("Checked & Disabled")
        disabled_checked_tb.setCheckable(True)
        disabled_checked_tb.setChecked(True)
        disabled_checked_tb.setEnabled(False)
        toolbar.addWidget(disabled_checked_tb)

        layout.addWidget(toolbar)

        layout.addStretch()
        return tab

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

        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(0, 100)
        slider.setValue(60)
        slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        slider.setTickInterval(20)
        layout.addWidget(slider)

        disabled_slider = QSlider(Qt.Orientation.Horizontal)
        disabled_slider.setRange(0, 100)
        disabled_slider.setValue(30)
        disabled_slider.setEnabled(False)
        layout.addWidget(disabled_slider)

        layout.addWidget(self._heading("Progress"))

        progress = QProgressBar()
        progress.setValue(75)
        layout.addWidget(progress)

        progress_indeterminate = QProgressBar()
        progress_indeterminate.setMinimum(0)
        progress_indeterminate.setMaximum(0)  # Busy indicator
        layout.addWidget(progress_indeterminate)

        layout.addStretch()
        return tab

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
            ("Module 1", "Device", "Idle (Ready)", "success"),
            ("Module 2", "Measurement", "Busy (Scanning)", "warning"),
            ("Module 3", "GUI", "Fault Detected", "error"),
            ("Module 4", "Experiment", "Disconnected", "trace"),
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
            ("trace", "TRACE — Fine-grained hardware register poll"),
            ("debug", "DEBUG — Connected to controller on port"),
            ("info", "INFO — Experiment sequence initialized"),
            ("success", "SUCCESS — Laser locked and stabilized"),
            ("warning", "WARNING — Temperature approaching upper threshold"),
            ("error", "ERROR — Timeout waiting for trigger pulse"),
            ("critical", "CRITICAL — Safety interlock tripped!"),
        ]
        for token_key, label in log_entries:
            item = QListWidgetItem(label)
            list_widget.addItem(item)
            self._status_items.append((item, token_key))
        list_widget.setMinimumHeight(110)
        layout.addWidget(list_widget)

        layout.addStretch()
        return tab

    # ================================================================
    # Tab 5 — Structure (panels, splitters, scrollbars, tooltips)
    # ================================================================

    def _build_structure_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        layout.addWidget(self._heading("Group Boxes"))

        gb_row = QHBoxLayout()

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
        gb_row.addWidget(gb2)
        layout.addLayout(gb_row)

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

        layout.addWidget(self._heading("Label Variants"))

        lbl_row = QHBoxLayout()
        heading = QLabel("Heading label")
        heading.setProperty("heading", True)
        lbl_row.addWidget(heading)
        lbl_row.addWidget(QLabel("Normal label"))
        disabled_lbl = QLabel("Disabled label")
        disabled_lbl.setProperty("disabled", True)
        lbl_row.addWidget(disabled_lbl)
        layout.addLayout(lbl_row)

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
            "The popup border and background come from your theme."
        )
        layout.addWidget(tip_label)

        layout.addStretch()
        return tab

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

        succes_lbl = QLabel("Success label")
        succes_lbl.setProperty("variant", "success")
        warning_lbl = QLabel("Warning label")
        warning_lbl.setProperty("variant", "warning")
        error_lbl = QLabel("Error label")
        error_lbl.setProperty("variant", "error")
        danger_lbl = QLabel("Danger label")
        danger_lbl.setProperty("variant", "danger")
        lbl_row.addWidget(succes_lbl)
        lbl_row.addWidget(warning_lbl)
        lbl_row.addWidget(error_lbl)
        lbl_row.addWidget(danger_lbl)
        layout.addLayout(lbl_row)

        layout.addStretch()
        return tab

    # ================================================================
    # Helpers
    # ================================================================

    def update_status_colors(self, tokens: ColorTokens) -> None:
        """Update foreground colors of all status items from ``tokens.status``."""
        for item, token_key in self._status_items:
            color = tokens.get_qcolor(token_key)
            item.setForeground(QBrush(color))
