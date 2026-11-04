import sys
from pathlib import Path
from typing import Literal

from PySide6.QtCore import QFile, Qt
from PySide6.QtUiTools import QUiLoader
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QStatusBar,
    QStyle,
    QToolBar,
)

from qthemer.manager import ThemeManager
from qthemer.resources.ui.main_window import Ui_MainWindow
from qthemer.widgets import create_dialog_action, create_toggle_action


class WorkbenchDemoWindow(QMainWindow, Ui_MainWindow):
    """Sample scientific workbench QMainWindow to test menus, docks, and status bar."""

    def __init__(self, manager: ThemeManager) -> None:
        super().__init__()
        self.manager = manager

        self.setupUi(self)

        self.resize(1560, 1148)

        self._build_menus_and_toolbar()
        self._build_status_bar()

        self.pushButton_file_dialog.clicked.connect(
            lambda: QFileDialog.getOpenFileName(self)
        )
        self.pushButton_folder_dialog.clicked.connect(
            lambda: QFileDialog.getExistingDirectory(self)
        )

        # Wire up the stack navigation actions
        self.action_widgets.triggered.connect(
            lambda: self.stackedWidget.setCurrentIndex(0)
        )
        self.action_tabs.triggered.connect(
            lambda: self.stackedWidget.setCurrentIndex(1)
        )
        self.action_examples.triggered.connect(
            lambda: self.stackedWidget.setCurrentIndex(2)
        )

        self.dialog_btn.clicked.connect(self._open_example_dialog)
        self.messagebox_btn.clicked.connect(lambda _: self._open_example_messagebox())
        self.info_btn.clicked.connect(lambda _: self._open_example_messagebox("info"))
        self.question_btn.clicked.connect(
            lambda _: self._open_example_messagebox("question")
        )
        self.warning_btn.clicked.connect(
            lambda _: self._open_example_messagebox("warning")
        )
        self.critical_btn.clicked.connect(
            lambda _: self._open_example_messagebox("critical")
        )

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

    def _build_status_bar(self) -> None:
        status = QStatusBar(self)
        self.setStatusBar(status)
        status.showMessage("Ready — Connected to hardware interlock")

        progress = QProgressBar()
        progress.setMaximumWidth(140)
        progress.setValue(65)
        status.addPermanentWidget(progress)

    def _open_example_dialog(self) -> None:

        file_path = (
            Path(__file__).parent
            / "src"
            / "qthemer"
            / "resources"
            / "ui"
            / "example_dialog.ui"
        )

        ui_file = QFile(file_path.as_posix())
        ui_file.open(QFile.OpenModeFlag.ReadOnly)
        loader = QUiLoader()
        dialog = loader.load(ui_file, self)
        ui_file.close()

        if isinstance(dialog, QDialog):
            dialog.show()
            dialog.exec()

    def _open_example_messagebox(
        self, kind: Literal["info", "warning", "critical", "question"] | None = None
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
                | QMessageBox.StandardButton.Ok
            )
        elif kind == "info":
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
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    manager = ThemeManager()
    qss_file = (
        Path(__file__).parent / "src" / "qthemer" / "themes" / "qss" / "template.qss"
    )

    window = WorkbenchDemoWindow(manager)
    window.show()

    manager.apply_stylesheet(qss_file.read_text(encoding="utf-8"))

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
