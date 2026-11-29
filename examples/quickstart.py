"""Minimal quickstart example demonstrating qthemer in a PySide6 application."""

import sys

from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from qthemer import ThemeManager, create_dialog_action, create_toggle_action


def main() -> None:
    """Launch the minimal qthemer quickstart window."""
    app = QApplication(sys.argv)

    # 1. Initialize ThemeManager (automatically installs proxy style and themes app)
    manager = ThemeManager(initial_theme="catppuccin_mocha")

    # 2. Build your window
    window = QMainWindow()
    window.setWindowTitle("qthemer Quickstart")
    window.resize(600, 400)

    # 3. Add drop-in theme actions to menu
    view_menu = window.menuBar().addMenu("&View")
    view_menu.addAction(create_toggle_action(manager, parent=window))
    view_menu.addAction(create_dialog_action(manager, parent=window))

    # 4. Central content
    central = QWidget()
    layout = QVBoxLayout(central)

    btn_toggle = QPushButton("Toggle Dark / Light")
    btn_toggle.clicked.connect(manager.toggle_dark_light)
    layout.addWidget(btn_toggle)

    window.setCentralWidget(central)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
