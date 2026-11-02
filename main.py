import sys
from pathlib import Path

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

    qss_file = (
        Path(__file__).parent / "src" / "qthemer" / "themes" / "qss" / "template.qss"
    )
    with open(qss_file, "r") as f:
        qss_template = f.read()

    manager.apply_stylesheet(qss_template)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
