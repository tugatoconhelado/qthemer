import sys

from PySide6.QtWidgets import QApplication, QMainWindow

from qthemer.builtins import get_builtin_themes
from qthemer.demo import ThemeDemo
from qthemer.manager import ThemeManager
from qthemer.palette import build_palette
from qthemer.stylesheet import build_stylesheet
from qthemer.widgets import ThemeSelectorDialog


def main():

    app = QApplication([])
    app.setStyle("Fusion")

    manager = ThemeManager()
    theme_selector = ThemeSelectorDialog(manager=manager)
    theme_selector.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
