"""Ready-to-use PySide6 UI controls for selecting and toggling themes.

Provides drop-in actions and a complete modal theme selection dialog featuring
a live isolated widget preview, theme import capabilities, and global application
triggers.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from PySide6.QtCore import QObject, QSignalBlocker, Qt, Slot
from PySide6.QtGui import QAction, QIcon, QKeySequence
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

from qthemer.icons import get_colored_icon_path
from qthemer.manager import ThemeManager
from qthemer.preview import ThemePreviewWidget


def create_toggle_action(
    manager: ThemeManager,
    parent: QObject | None = None,
    *,
    text: str = "Toggle Dark/Light Theme",
    shortcut: str | QKeySequence | None = "Ctrl+Shift+T",
) -> QAction:
    """Create a ``QAction`` configured to toggle between dark and light themes.

    The action's icon automatically synchronizes with the active theme's state,
    displaying a sun icon when the current theme is dark (indicating clicking
    will switch to light) and a moon icon when the current theme is light.

    Parameters
    ----------
    manager : ThemeManager
        The ``ThemeManager`` instance whose theme will be toggled.
    parent : PySide6.QtCore.QObject or None, default=None
        Parent ``QObject`` ownership for the created action.
    text : str, default="Toggle Dark/Light Theme"
        Label text for the action in menus or toolbars.
    shortcut : str or PySide6.QtGui.QKeySequence or None, default="Ctrl+Shift+T"
        Keyboard shortcut triggering the toggle action, or ``None`` to disable
        shortcuts.

    Returns
    -------
    PySide6.QtGui.QAction
        Configured action connected to ``ThemeManager.toggle_dark_light()``.

    Notes
    -----
    The action listens to ``manager.theme_changed`` to keep its vector icon
    synchronized with theme changes made anywhere in the application. When the
    action is deleted or destroyed, the signal listener is cleanly disconnected.

    Examples
    --------
    >>> action = create_toggle_action(manager, parent=window)
    >>> menu.addAction(action)
    """
    action = QAction(text, parent)
    if shortcut is not None:
        action.setShortcut(QKeySequence(shortcut))

    def _sync_icon(_theme_name: str | None = None) -> None:
        try:
            is_dark = manager.theme.is_dark
            icon_name = "sun" if is_dark else "moon"
            hex_color = manager.theme.tokens.text.primary
            icon_path = get_colored_icon_path(icon_name, hex_color)
            action.setIcon(QIcon(icon_path))
        except RuntimeError:
            pass  # Action or manager has already been deleted

    # Initial icon setup
    _sync_icon()

    # Keep in sync on theme changes
    manager.theme_changed.connect(_sync_icon)

    # Disconnect cleanly when the action is destroyed
    # (ignore if manager is already dead)
    def _cleanup(_obj=None) -> None:
        try:
            manager.theme_changed.disconnect(_sync_icon)
        except (RuntimeError, TypeError):
            pass

    action.destroyed.connect(_cleanup)
    action.triggered.connect(manager.toggle_dark_light)
    return action


def create_dialog_action(
    manager: ThemeManager,
    parent: QWidget | None = None,
    *,
    text: str = "Select Theme...",
    shortcut: str | QKeySequence | None = None,
    import_dir: str | Path | None = None,
    copy_imported: bool = False,
) -> QAction:
    """Create a ``QAction`` that opens the ``ThemeSelectorDialog``.

    When triggered, instantiates and presents a modal ``ThemeSelectorDialog``
    centered on ``parent``, and automatically disposes of it when closed.

    Parameters
    ----------
    manager : ThemeManager
        The ``ThemeManager`` instance to pass to the dialog.
    parent : PySide6.QtWidgets.QWidget or None, default=None
        Parent widget for the action and modal dialog.
    text : str, default="Select Theme..."
        Action label text for menus and toolbars.
    shortcut : str or PySide6.QtGui.QKeySequence or None, default=None
        Optional keyboard shortcut sequence.
    import_dir : str or pathlib.Path or None, default=None
        Initial directory opened by the dialog's **Import** file picker (and
        destination folder when ``copy_imported=True``). Defaults to the user's
        home directory when ``None``.
    copy_imported : bool, default=False
        If ``True``, copies successfully imported theme files into
        ``import_dir`` so the host application can reload them on restart.
        Requires ``import_dir`` to be provided.

    Returns
    -------
    PySide6.QtGui.QAction
        Configured action that launches ``ThemeSelectorDialog`` when triggered.

    Raises
    ------
    ValueError
        If ``copy_imported`` is ``True`` while ``import_dir`` is ``None``.

    Examples
    --------
    >>> action = create_dialog_action(manager, parent=window)
    >>> view_menu.addAction(action)
    """
    if copy_imported and import_dir is None:
        raise ValueError("copy_imported=True requires import_dir to be specified.")

    action = QAction(text, parent)
    if shortcut is not None:
        action.setShortcut(QKeySequence(shortcut))

    manager.bind_icon(action, "palette")

    def _open_dialog() -> None:
        dialog = ThemeSelectorDialog(
            parent=parent,
            manager=manager,
            import_dir=import_dir,
            copy_imported=copy_imported,
        )
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    action.triggered.connect(_open_dialog)

    return action


class ThemeSelectorDialog(QDialog):
    """Interactive modal dialog for previewing, importing, and applying themes.

    Selecting a theme in the dropdown combobox updates the embedded
    ``ThemePreviewWidget`` locally without affecting the global application
    appearance. Clicking **Apply** or **OK** commits the selected theme
    globally via ``ThemeManager.set_theme()``. An **Import** button allows
    loading external ``.toml`` or ``.json`` theme files dynamically.

    Parameters
    ----------
    parent : PySide6.QtWidgets.QWidget or None, default=None
        Parent widget hosting the dialog.
    manager : ThemeManager
        Active ``ThemeManager`` instance controlling themes.
    import_dir : str or pathlib.Path or None, default=None
        Initial directory opened by the **Import** file picker (and destination
        folder when ``copy_imported=True``). Defaults to ``Path.home()`` when
        ``None``.
    copy_imported : bool, default=False
        If ``True``, copies successfully imported theme files into
        ``import_dir`` for persistence across restarts. Requires
        ``import_dir`` to be specified.

    Attributes
    ----------
    selected_theme_name : str or None
        Theme identifier currently selected in the combo box.

    Raises
    ------
    ValueError
        If ``manager`` is ``None``, or if ``copy_imported`` is ``True`` while
        ``import_dir`` is ``None``.

    Examples
    --------
    >>> dialog = ThemeSelectorDialog(parent=window, manager=manager)
    >>> dialog.exec()
    """

    def __init__(
        self,
        parent: QWidget | None = None,
        manager: ThemeManager | None = None,
        *,
        import_dir: str | Path | None = None,
        copy_imported: bool = False,
    ) -> None:
        if manager is None:
            raise ValueError(
                "ThemeSelectorDialog requires an active ThemeManager instance."
            )
        if copy_imported and import_dir is None:
            raise ValueError("copy_imported=True requires import_dir to be specified.")

        super().__init__(parent)
        self._manager = manager
        self._import_dir = Path(import_dir) if import_dir is not None else None
        self._copy_imported = copy_imported

        self._init_ui()
        self._init_preview()

        self.refresh_themes()

        self._refresh_btn.clicked.connect(self.refresh_themes)
        self._theme_combo.currentIndexChanged.connect(
            self._on_theme_combo_index_changed
        )

        apply_btn = self._button_box.button(QDialogButtonBox.StandardButton.Apply)
        if apply_btn is not None:
            apply_btn.clicked.connect(self._apply_selected_theme)
        self._manager.theme_changed.connect(self._sync_from_manager)

        self._import_btn.clicked.connect(self._on_import_clicked)

    @property
    def selected_theme_name(self) -> str | None:
        """Str or None : The theme identifier currently selected in the combo box."""
        data = self._theme_combo.currentData()
        return data if isinstance(data, str) else None

    # =========================================================================
    # Ui definition
    # =========================================================================

    def _init_ui(self) -> None:
        """Initialize GUI layout, combobox, import button, and button box."""
        self.setObjectName("ThemeSelectorDialog")
        self.resize(497, 594)
        self.setWindowTitle("Select a theme")

        main_layout = QVBoxLayout()
        top_layout = QVBoxLayout()

        # -- Top dialog side: Theme selector --
        self._select_theme_layout = QHBoxLayout()

        self.select_theme_label = QLabel(self)
        self.select_theme_label.setText("Select theme:")
        self._select_theme_layout.addWidget(self.select_theme_label, 1)

        self._theme_combo = QComboBox(self)
        self._select_theme_layout.addWidget(self._theme_combo, 2)

        self._refresh_btn = QPushButton(self)
        self._refresh_btn.setText("Refresh")
        self._select_theme_layout.addWidget(self._refresh_btn, 1)

        top_layout.addLayout(self._select_theme_layout, 1)

        self._import_btn = QPushButton()
        self._import_btn.setText("Import")
        self._select_theme_layout.addWidget(self._import_btn, 1)

        main_layout.addLayout(top_layout, 2)

        self._preview_layout = QVBoxLayout()

        main_layout.addLayout(self._preview_layout, 9)

        self._button_box = QDialogButtonBox(self)
        self._button_box.setOrientation(Qt.Orientation.Horizontal)
        self._button_box.setStandardButtons(
            QDialogButtonBox.StandardButton.Apply
            | QDialogButtonBox.StandardButton.Cancel
            | QDialogButtonBox.StandardButton.Ok
        )

        main_layout.addWidget(self._button_box, 1)

        self.setLayout(main_layout)

        self._button_box.accepted.connect(self._on_accepted)
        self._button_box.rejected.connect(self.reject)

    def _init_preview(self) -> None:
        """Initialize the embedded ``ThemePreviewWidget`` within the dialog."""
        self._preview = ThemePreviewWidget(self)
        self._preview_layout.addWidget(self._preview)

    # =========================================================================
    # Theme implementation
    # =========================================================================

    def _preview_selected_theme(self) -> None:
        """Apply the selected combo box theme strictly to the preview widget."""
        theme_name = self.selected_theme_name
        if theme_name is not None:
            self._manager.apply_theme_to_widget(self._preview, theme_name)
            theme = self._manager.get_theme(theme_name)
            self._preview.update_status_colors(theme)

    def _apply_selected_theme(self) -> None:
        """Commit the currently selected theme globally via ``ThemeManager``."""
        theme_name = self.selected_theme_name
        if theme_name is not None:
            # Force apply if style_changed is True
            self._manager.set_theme(theme_name)

    def refresh_themes(self) -> None:
        """Rebuild the combobox items from all registered themes in the manager.

        Populates the combobox with each theme's display name and associates
        its unique identifier with item user data.
        """
        self._populate_theme_combo(self._manager.theme.name)

    def _populate_theme_combo(self, selected_theme: str) -> None:
        """Repopulate the theme combobox and preview ``selected_theme``."""
        with QSignalBlocker(self._theme_combo):
            self._theme_combo.clear()
            for theme_name in self._manager.available_themes:
                theme = self._manager.get_theme(theme_name)
                self._theme_combo.addItem(theme.display_name, userData=theme_name)
        self._sync_from_manager(selected_theme)

    # =========================================================================
    # Internal
    # =========================================================================

    @Slot()
    def _on_import_clicked(self) -> None:
        """Prompt user with a file dialog to import an external theme file.

        Supports ``.toml`` and ``.json`` theme definitions. On successful import,
        registers the theme with ``ThemeManager`` (optionally copying the file
        into ``import_dir`` when ``copy_imported=True``), refreshes the dropdown
        list, and selects the new theme. Displays a warning dialog if an
        unsupported format or invalid theme file is selected.
        """
        file_path, _ = self._open_file_dialog()
        if file_path is None:
            return

        if file_path.suffix.lower() not in {".toml", ".json"}:
            QMessageBox.warning(
                self,
                "Unsupported File Type",
                f"The selected file type '{file_path.suffix}' is not supported.",
            )
            return

        try:
            theme = self._manager.register_theme(file_path)
        except (ValueError, OSError, KeyError) as exc:
            QMessageBox.warning(
                self,
                "Failed to Import Theme",
                f"Could not import theme from '{file_path.name}':\n\n{exc}",
            )
            return

        if self._copy_imported and self._import_dir is not None:
            try:
                self._import_dir.mkdir(parents=True, exist_ok=True)
                dest = self._import_dir / file_path.name
                if file_path.resolve() != dest.resolve():
                    shutil.copy2(file_path, dest)
            except OSError as exc:
                QMessageBox.warning(
                    self,
                    "Failed to Save Theme Copy",
                    f"Theme '{theme.display_name}' was loaded for this session, "
                    f"but could not be copied to '{self._import_dir}':\n\n{exc}",
                )

        self._populate_theme_combo(theme.name)

    def _open_file_dialog(
        self,
        directory: Path | None = None,
    ) -> tuple[Path | None, str]:
        """Display an open file dialog to select a ``.toml`` or ``.json`` theme.

        Parameters
        ----------
        directory : pathlib.Path or None, default=None
            Initial folder to display in the file dialog. If ``None``, uses
            ``import_dir`` when configured, otherwise falls back to
            ``Path.home()``.

        Returns
        -------
        file_path : pathlib.Path or None
            Selected file path, or ``None`` if the user canceled the dialog.
        selected_filter : str
            The filter string selected in the dialog.
        """
        if directory is None:
            directory = (
                self._import_dir if self._import_dir is not None else Path.home()
            )

        file_str, selected_filter = QFileDialog.getOpenFileName(
            parent=self,
            caption="Import Theme",
            dir=str(directory),
            filter="TOML Files (*.toml);;JSON Files (*.json);;All Files (*)",
            options=QFileDialog.Option.ReadOnly,
        )
        if not file_str:
            return None, selected_filter
        return Path(file_str), selected_filter

    def _sync_from_manager(self, theme_name: str) -> None:
        """Update the combo box selection when the manager changes active theme.

        Parameters
        ----------
        theme_name : str
            Identifier of the newly active theme.
        """
        index = self._theme_combo.findData(theme_name)
        if index >= 0 and index != self._theme_combo.currentIndex():
            with QSignalBlocker(self._theme_combo):
                self._theme_combo.setCurrentIndex(index)

        self._preview_selected_theme()

    def _on_theme_combo_index_changed(self, index: int) -> None:
        """Slot invoked when the user selects a different item in the combobox.

        Parameters
        ----------
        index : int
            Index of the newly selected item in the combobox.
        """
        if index < 0:
            return
        self._preview_selected_theme()

    def _on_accepted(self) -> None:
        """Apply the selected theme globally and close the dialog with acceptance."""
        self._apply_selected_theme()
        self.accept()
