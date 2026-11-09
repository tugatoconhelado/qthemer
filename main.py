import sys

from PySide6.QtWidgets import (
    QApplication,
)

from qthemer import StyleMode, ThemeSelectorDialog
from qthemer.manager import ThemeManager


def main() -> None:
    app = QApplication(sys.argv)

    manager = ThemeManager(style_mode=StyleMode.FULL)
    dialog = ThemeSelectorDialog(manager=manager)
    dialog.show()
    manager.restore_state()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
