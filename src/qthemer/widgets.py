"""Ready-to-use PySide6 UI controls for selecting and toggling themes."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QSignalBlocker, Qt, Slot
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from qthemer.demo import ThemeDemo
from qthemer.manager import ThemeManager
from qthemer.stylesheet import StyleMode


def create_toggle_action(
    manager: ThemeManager,
    parent: QObject | None = None,
    *,
    text: str = "Toggle Dark/Light Theme",
    shortcut: str | QKeySequence | None = "Ctrl+Shift+T",
) -> QAction:
    """Create a ``QAction`` that toggles between dark and light themes.

    Parameters
    ----------
    manager : ThemeManager
        The ``ThemeManager`` instance to control.
    parent : QObject | None, optional
        Parent object for the action, by default ``None``.
    text : str, optional
        Action label text, by default ``"Toggle Dark/Light Theme"``.
    shortcut : str | QKeySequence | None, optional
        Keyboard shortcut for the action, by default ``"Ctrl+Shift+T"``.
        Pass ``None`` to disable the shortcut.

    Returns
    -------
    QAction
        Configured action connected to ``manager.toggle_dark_light()``.
    """
    action = QAction(text, parent)
    if shortcut is not None:
        action.setShortcut(QKeySequence(shortcut))
    action.triggered.connect(manager.toggle_dark_light)
    return action


def create_dialog_action(
    manager: ThemeManager,
    parent: QWidget | None = None,
    *,
    text: str = "Select Theme...",
    shortcut: str | QKeySequence | None = None,
) -> QAction:
    """Create a ``QAction`` that opens the ``ThemeSelectorDialog``.

    Parameters
    ----------
    manager : ThemeManager
        The ``ThemeManager`` instance to pass to the dialog.
    parent : QWidget | None, optional
        Parent widget for the action and dialog, by default ``None``.
    text : str, optional
        Action label text, by default ``"Select Theme..."``.
    shortcut : str | QKeySequence | None, optional
        Optional keyboard shortcut, by default ``None``.

    Returns
    -------
    QAction
        Configured action that launches ``ThemeSelectorDialog`` when triggered.
    """
    action = QAction(text, parent)
    if shortcut is not None:
        action.setShortcut(QKeySequence(shortcut))

    def _open_dialog() -> None:
        dialog = ThemeSelectorDialog(parent=parent, manager=manager)
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    action.triggered.connect(_open_dialog)
    return action


class ThemeSelectorDialog(QDialog):
    """Interactive dialog for previewing, importing, and applying themes.

    Selecting a theme in the combo box previews it strictly inside the
    embedded ``ThemeDemo`` widget. Clicking **Apply** or **OK** commits
    the selected theme globally via ``ThemeManager.set_theme()``.

    Parameters
    ----------
    parent : QWidget | None, optional
        Parent widget, by default ``None``.
    manager : ThemeManager
        ``ThemeManager`` instance to control.
    """

    def __init__(self, parent=None, manager: ThemeManager | None = None):
        if manager is None:
            raise ValueError(
                "ThemeSelectorDialog requires an active ThemeManager instance."
            )

        super().__init__(parent)
        self._manager = manager

        self._init_ui()
        self._init_preview()

        self.refresh_themes()

        self._refresh_btn.clicked.connect(self.refresh_themes)
        self._theme_combo.currentIndexChanged.connect(
            self._on_theme_combo_index_changed
        )

        apply_btn = self.buttonBox.button(QDialogButtonBox.StandardButton.Apply)
        if apply_btn is not None:
            apply_btn.clicked.connect(self.apply_selected_theme)
        self._manager.theme_changed.connect(self._sync_from_manager)

        self.import_button.clicked.connect(self._on_import_clicked)
        self._style_combo.currentIndexChanged.connect(
            self._on_style_combo_index_changed
        )

    @property
    def selected_theme_name(self) -> str | None:
        """Return the theme identifier currently selected in the combo box."""
        data = self._theme_combo.currentData()
        return data if isinstance(data, str) else None

    # =========================================================================
    # Ui definition
    # =========================================================================

    def _init_ui(self):
        """Initialize GUI components."""
        self.setObjectName("ThemeSelectorDialog")
        self.resize(497, 594)
        self.setWindowTitle("Select a theme")

        self.main_layout = QVBoxLayout()
        self.top_layout = QVBoxLayout()

        # -- Top dialog side: Theme selector --
        self.select_theme_layout = QHBoxLayout()

        self.select_theme_label = QLabel(self)
        self.select_theme_label.setText("Select theme:")
        self.select_theme_layout.addWidget(self.select_theme_label, 1)

        self._theme_combo = QComboBox(self)
        self.select_theme_layout.addWidget(self._theme_combo, 2)

        self._refresh_btn = QPushButton(self)
        self._refresh_btn.setText("Refresh")
        self.select_theme_layout.addWidget(self._refresh_btn, 1)

        self.top_layout.addLayout(self.select_theme_layout, 1)

        self.select_style_layout = QHBoxLayout()
        self.select_style_label = QLabel(self)
        self.select_style_label.setText("Select style:")
        self.select_style_layout.addWidget(self.select_style_label, 1)

        self._style_combo = QComboBox(self)
        self._style_combo.addItems([mode.value for mode in StyleMode])
        self._style_combo.setCurrentText(self._manager.style_mode.value)
        self.select_style_layout.addWidget(self._style_combo, 2)

        self.import_button = QPushButton()
        self.import_button.setText("Import")
        self.select_style_layout.addWidget(self.import_button, 1)

        self.top_layout.addLayout(self.select_style_layout, 1)

        self.main_layout.addLayout(self.top_layout, 2)

        self.preview_layout = QVBoxLayout()

        self.main_layout.addLayout(self.preview_layout, 9)

        self.buttonBox = QDialogButtonBox(self)
        self.buttonBox.setOrientation(Qt.Orientation.Horizontal)
        self.buttonBox.setStandardButtons(
            QDialogButtonBox.StandardButton.Apply
            | QDialogButtonBox.StandardButton.Cancel
            | QDialogButtonBox.StandardButton.Ok
        )

        self.main_layout.addWidget(self.buttonBox, 1)

        self.setLayout(self.main_layout)

        self.buttonBox.accepted.connect(self._on_accepted)
        self.buttonBox.rejected.connect(self.reject)

    def _init_preview(self):
        """Initialize the preview area with a default theme."""
        self.preview = ThemeDemo(self)
        self.preview_layout.addWidget(self.preview)

    # =========================================================================
    # Theme implementation
    # =========================================================================

    def preview_selected_theme(self) -> None:
        """Apply the currently selected combo box theme to ``self.preview`` only."""
        selected_mode = self._style_combo.currentText()
        theme_name = self.selected_theme_name
        if theme_name is not None:
            self._manager.apply_theme_to_widget(
                self.preview, theme_name, style_mode=selected_mode
            )
            theme = self._manager.get_theme(theme_name)
            self.preview.update_status_colors(theme.tokens)

    def apply_selected_theme(self) -> None:
        """Commit the currently selected theme globally to ``ThemeManager``."""
        theme_name = self.selected_theme_name
        selected_mode = self._style_combo.currentText()

        # Apply state without triggering apply_theme in the manager
        style_changed = self._manager.set_style_mode(selected_mode, apply=False)

        if theme_name is not None:
            # Force apply if style_changed is True
            self._manager.set_theme(theme_name, force=style_changed)

    def refresh_themes(self) -> None:
        """Rebuild the combo box items from the manager's registered themes."""
        with QSignalBlocker(self._theme_combo):
            self._theme_combo.clear()
            for theme_name in self._manager.available_themes:
                theme = self._manager.get_theme(theme_name)
                self._theme_combo.addItem(theme.display_name, userData=theme_name)
            self._sync_from_manager(self._manager.theme.name)

    # =========================================================================
    # Internal
    # =========================================================================

    @Slot()
    def _on_import_clicked(self):
        """
        Handle the import of a `.qss` or `.toml` file and add it as a new theme.

        Detects the file extension and uses the appropriate method to load the
        theme or qss.
        """
        file_path, _ = self._open_file_dialog()
        if file_path is None:
            return

        if file_path.suffix.lower() == ".qss":
            qss_content = file_path.read_text(encoding="utf-8")
            self._manager.set_stylesheet(qss_content)

        elif file_path.suffix.lower() == ".toml" or file_path.suffix.lower() == ".json":
            theme = self._manager.register_theme(file_path)
            self.refresh_themes()
            self._sync_from_manager(theme.name)

        else:
            QMessageBox.warning(
                self,
                "Unsupported File Type",
                f"The selected file type '{file_path.suffix}' is not supported.",
            )
            return

        self.preview_selected_theme()

    def _open_file_dialog(
        self, extension: str = "", dir: Path | None = None
    ) -> tuple[Path | None, str]:
        """Open a file dialog to select a file."""

        if dir is None:
            dir = Path(__file__).parent / "resources" / "themes"

        file_str, selected_filter = QFileDialog.getOpenFileName(
            parent=self,
            caption="Import QSS Theme",
            dir=str(dir),
            filter="QSS Files (*.qss);; TOML Files(*.toml);;JSON Files (*.json);;All Files (*)",
            options=QFileDialog.Option.ReadOnly,
        )
        if not file_str:
            return None, selected_filter
        return Path(file_str), selected_filter

    def _sync_from_manager(self, theme_name: str) -> None:
        """Update the combo box selection when the manager changes theme."""
        index = self._theme_combo.findData(theme_name)
        if index >= 0 and index != self._theme_combo.currentIndex():
            with QSignalBlocker(self._theme_combo):
                self._theme_combo.setCurrentIndex(index)

        style_index = self._style_combo.findText(self._manager.style_mode.value)
        if style_index >= 0 and style_index != self._style_combo.currentIndex():
            with QSignalBlocker(self._style_combo):
                self._style_combo.setCurrentIndex(style_index)
        self.preview_selected_theme()

    def _on_theme_combo_index_changed(self, index: int) -> None:
        """Activate the selected theme when the user changes the combo box."""
        if index < 0:
            return
        self.preview_selected_theme()

    def _on_accepted(self) -> None:
        """Apply the selected theme globally and accept the dialog."""
        self.apply_selected_theme()
        self.accept()

    def _on_style_combo_index_changed(self, index: int) -> None:
        """Update the preview when the user changes the style combo box."""
        if index < 0:
            return
        self.preview_selected_theme()
