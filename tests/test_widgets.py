"""Unit tests for qthemer.widgets and qthemer.preview."""

from __future__ import annotations

import gc
import json
from pathlib import Path

import pytest
from PySide6.QtCore import QMargins, QPoint, QSettings, Qt, QTimer
from PySide6.QtGui import QGuiApplication, QPalette
from PySide6.QtWidgets import (
    QAbstractButton,
    QCheckBox,
    QDialogButtonBox,
    QDockWidget,
    QFrame,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMdiArea,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QScrollArea,
    QStyle,
    QTabBar,
    QToolBox,
    QVBoxLayout,
    QWidget,
)
from pytestqt.qtbot import QtBot

from qthemer import (
    Density,
    StyleMode,
    Theme,
    ThemeManager,
    ThemeSelectorDialog,
    create_dialog_action,
    create_toggle_action,
)
from qthemer.density import get_density_tokens
from qthemer.preview import StandardPixmapGallery, ThemePreviewWidget
from qthemer.theme import DEFAULT_DARK_THEME, DEFAULT_LIGHT_THEME


@pytest.fixture
def manager(tmp_path: Path) -> ThemeManager:
    """Provide an isolated ThemeManager backed by a temporary INI file."""
    settings = QSettings(str(tmp_path / "ui_settings.ini"), QSettings.Format.IniFormat)
    return ThemeManager(initial_theme=DEFAULT_DARK_THEME, settings=settings)


@pytest.fixture(scope="module")
def builtin_themes() -> dict[str, Theme]:
    """Load all built-in themes once per module."""
    return Theme.get_builtin_themes()


@pytest.fixture(scope="module")
def dark_theme(builtin_themes: dict[str, Theme]) -> Theme:
    """Return the default bundled dark theme."""
    return builtin_themes[DEFAULT_DARK_THEME]


@pytest.fixture(scope="module")
def light_theme(builtin_themes: dict[str, Theme]) -> Theme:
    """Return the default bundled light theme."""
    return builtin_themes[DEFAULT_LIGHT_THEME]


def test_dialog_requires_manager(qapp) -> None:
    """Constructing ThemeSelectorDialog without a manager should raise ValueError."""
    with pytest.raises(ValueError, match="requires an active ThemeManager"):
        ThemeSelectorDialog(manager=None)


def test_dialog_previews_locally_and_commits_on_apply_or_ok(
    qtbot: QtBot,
    manager: ThemeManager,
    dark_theme: Theme,
    light_theme: Theme,
) -> None:
    """Combo selection previews locally without leaking global state until Apply/OK."""
    dialog = ThemeSelectorDialog(manager=manager)
    qtbot.addWidget(dialog)

    assert dialog.selected_theme_name == DEFAULT_DARK_THEME
    line_edit = dialog._preview.findChild(QLineEdit)
    assert line_edit is not None
    assert (
        line_edit.palette().color(QPalette.ColorRole.Base).name()
        == dark_theme.tokens.surface.inset
    )

    # 1. Select "catppuccin_latte" -> preview updates, manager stays "catppuccin_mocha"
    light_idx = dialog._theme_combo.findData(DEFAULT_LIGHT_THEME)
    assert light_idx >= 0
    dialog._theme_combo.setCurrentIndex(light_idx)

    assert dialog.selected_theme_name == DEFAULT_LIGHT_THEME
    assert manager.theme.name == DEFAULT_DARK_THEME
    assert (
        line_edit.palette().color(QPalette.ColorRole.Base).name()
        == light_theme.tokens.surface.inset
    )

    # Status item foreground colors inside ThemePreviewWidget also update to light theme
    first_item, first_token_key = dialog._preview._status_items[0]
    assert first_item.foreground().color() == light_theme.get_qcolor(first_token_key)

    # 2. Click Apply button -> commits "catppuccin_latte" to manager globally
    apply_btn = dialog._button_box.button(QDialogButtonBox.StandardButton.Apply)
    assert apply_btn is not None
    apply_btn.click()
    assert manager.theme.name == DEFAULT_LIGHT_THEME

    # 3. Select "dracula" and click OK -> commits "dracula" and accepts dialog
    dracula_idx = dialog._theme_combo.findData("dracula")
    dialog._theme_combo.setCurrentIndex(dracula_idx)
    assert manager.theme.name == DEFAULT_LIGHT_THEME

    ok_btn = dialog._button_box.button(QDialogButtonBox.StandardButton.Ok)
    assert ok_btn is not None
    ok_btn.click()
    assert manager.theme.name == "dracula"


def test_dialog_cancel_does_not_change_manager(
    qtbot: QtBot, manager: ThemeManager
) -> None:
    """Rejecting ThemeSelectorDialog should leave the active global theme unchanged."""
    dialog = ThemeSelectorDialog(manager=manager)
    qtbot.addWidget(dialog)

    light_idx = dialog._theme_combo.findData(DEFAULT_LIGHT_THEME)
    dialog._theme_combo.setCurrentIndex(light_idx)
    dialog.reject()

    assert manager.theme.name == DEFAULT_DARK_THEME


def test_dialog_import_toml_json_cancel_and_unsupported_warning(
    qtbot: QtBot,
    manager: ThemeManager,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    dark_theme: Theme,
) -> None:
    """_on_import_clicked() handles cancel, .json/.toml import, and bad extensions."""
    dialog = ThemeSelectorDialog(manager=manager)
    qtbot.addWidget(dialog)

    # 1. Cancel file dialog -> returns (None, ""), no-op
    monkeypatch.setattr(dialog, "_open_file_dialog", lambda directory=None: (None, ""))
    dialog._on_import_clicked()
    assert dialog.selected_theme_name == DEFAULT_DARK_THEME

    # 2. Import valid .json theme -> registers, refreshes, and previews imported theme
    json_file = tmp_path / "imported_json.json"
    json_payload = dark_theme.to_dict()
    json_payload["name"] = "imported_json"
    json_payload["display_name"] = "Imported JSON"
    json_file.write_text(json.dumps(json_payload), encoding="utf-8")

    monkeypatch.setattr(
        dialog,
        "_open_file_dialog",
        lambda directory=None: (json_file, "JSON Files (*.json)"),
    )
    dialog._on_import_clicked()
    assert "imported_json" in manager.available_themes
    assert dialog.selected_theme_name == "imported_json"

    # 3. Import valid .toml theme -> registers, refreshes, and previews imported theme
    toml_src = (
        Path(__file__).resolve().parent.parent
        / "src"
        / "qthemer"
        / "resources"
        / "themes"
        / "dracula.toml"
    )
    toml_file = tmp_path / "imported_toml.toml"
    toml_file.write_text(
        toml_src.read_text(encoding="utf-8").replace(
            'name = "dracula"', 'name = "imported_toml"'
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        dialog,
        "_open_file_dialog",
        lambda directory=None: (toml_file, "TOML Files(*.toml)"),
    )
    dialog._on_import_clicked()
    assert "imported_toml" in manager.available_themes
    assert dialog.selected_theme_name == "imported_toml"

    # 4. Unsupported extension shows QMessageBox.warning
    warnings_shown: list[str] = []
    monkeypatch.setattr(
        QMessageBox,
        "warning",
        lambda parent, title, text: warnings_shown.append(f"{title}: {text}"),
    )
    bad_file = tmp_path / "unsupported.txt"
    bad_file.write_text("invalid", encoding="utf-8")
    monkeypatch.setattr(
        dialog,
        "_open_file_dialog",
        lambda directory=None: (bad_file, "All Files (*)"),
    )
    dialog._on_import_clicked()
    assert len(warnings_shown) == 1
    assert ".txt" in warnings_shown[0]

    # 5. _open_file_dialog delegates to QFileDialog.getOpenFileName
    monkeypatch.undo()
    from PySide6.QtWidgets import QFileDialog

    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileName",
        lambda **_kwargs: ("", "TOML Files(*.toml)"),
    )
    assert dialog._open_file_dialog() == (None, "TOML Files(*.toml)")

    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileName",
        lambda **_kwargs: (str(toml_file), "TOML Files(*.toml)"),
    )
    assert dialog._open_file_dialog(tmp_path) == (
        toml_file,
        "TOML Files(*.toml)",
    )


def test_dialog_import_errors_and_import_dir_options(
    qtbot: QtBot,
    manager: ThemeManager,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    dark_theme: Theme,
) -> None:
    """Import errors warn gracefully; import_dir and copy_imported work end to end."""
    from PySide6.QtWidgets import QFileDialog

    # 1. copy_imported=True without import_dir raises ValueError
    with pytest.raises(ValueError, match="copy_imported=True requires import_dir"):
        ThemeSelectorDialog(manager=manager, copy_imported=True)
    with pytest.raises(ValueError, match="copy_imported=True requires import_dir"):
        create_dialog_action(manager, copy_imported=True)

    # 2. Default _open_file_dialog opens Path.home(); configured import_dir overrides
    seen_dirs: list[str] = []

    def fake_open_file_name(**kwargs):
        seen_dirs.append(kwargs["dir"])
        return "", "TOML Files (*.toml)"

    monkeypatch.setattr(QFileDialog, "getOpenFileName", fake_open_file_name)

    default_dialog = ThemeSelectorDialog(manager=manager)
    qtbot.addWidget(default_dialog)
    default_dialog._open_file_dialog()
    assert seen_dirs[-1] == str(Path.home())

    user_themes_dir = tmp_path / "user_themes"
    configured_dialog = ThemeSelectorDialog(
        manager=manager, import_dir=user_themes_dir, copy_imported=True
    )
    qtbot.addWidget(configured_dialog)
    configured_dialog._open_file_dialog()
    assert seen_dirs[-1] == str(user_themes_dir)

    # 3. Invalid TOML, invalid JSON, and reserved 'system' name warn without crashing
    warnings_shown: list[tuple[str, str]] = []
    monkeypatch.setattr(
        QMessageBox,
        "warning",
        lambda _parent, title, text: warnings_shown.append((title, text)),
    )

    bad_toml = tmp_path / "broken.toml"
    bad_toml.write_text("name = [unclosed", encoding="utf-8")
    monkeypatch.setattr(
        configured_dialog,
        "_open_file_dialog",
        lambda directory=None: (bad_toml, "TOML Files (*.toml)"),
    )
    configured_dialog._on_import_clicked()
    assert len(warnings_shown) == 1
    assert warnings_shown[-1][0] == "Failed to Import Theme"
    assert not user_themes_dir.exists()  # Invalid theme must not be copied

    bad_json = tmp_path / "broken.json"
    bad_json.write_text("{not valid json", encoding="utf-8")
    monkeypatch.setattr(
        configured_dialog,
        "_open_file_dialog",
        lambda directory=None: (bad_json, "JSON Files (*.json)"),
    )
    configured_dialog._on_import_clicked()
    assert len(warnings_shown) == 2
    assert warnings_shown[-1][0] == "Failed to Import Theme"

    reserved_json = tmp_path / "reserved.json"
    reserved_payload = dark_theme.to_dict()
    reserved_payload["name"] = "system"
    reserved_json.write_text(json.dumps(reserved_payload), encoding="utf-8")
    monkeypatch.setattr(
        configured_dialog,
        "_open_file_dialog",
        lambda directory=None: (reserved_json, "JSON Files (*.json)"),
    )
    configured_dialog._on_import_clicked()
    assert len(warnings_shown) == 3
    assert "reserved" in warnings_shown[-1][1].lower()
    assert not user_themes_dir.exists()

    # 4. Valid theme with copy_imported=True copies file into import_dir
    valid_json = tmp_path / "my_custom.json"
    valid_payload = dark_theme.to_dict()
    valid_payload["name"] = "my_custom"
    valid_payload["display_name"] = "My Custom"
    valid_json.write_text(json.dumps(valid_payload), encoding="utf-8")

    monkeypatch.setattr(
        configured_dialog,
        "_open_file_dialog",
        lambda directory=None: (valid_json, "JSON Files (*.json)"),
    )
    configured_dialog._on_import_clicked()
    copied_file = user_themes_dir / "my_custom.json"
    assert copied_file.is_file()
    assert "my_custom" in manager.available_themes
    assert configured_dialog.selected_theme_name == "my_custom"

    # 5. Re-importing a file already inside import_dir skips self-copy cleanly
    monkeypatch.setattr(
        configured_dialog,
        "_open_file_dialog",
        lambda directory=None: (copied_file, "JSON Files (*.json)"),
    )
    warnings_before = len(warnings_shown)
    configured_dialog._on_import_clicked()
    assert len(warnings_shown) == warnings_before

    # 6. Disk copy failure warns gracefully while still registering theme in memory
    def fail_copy(_src, _dst):
        raise OSError("disk full")

    monkeypatch.setattr("qthemer.widgets.shutil.copy2", fail_copy)
    second_json = tmp_path / "second_custom.json"
    second_payload = dark_theme.to_dict()
    second_payload["name"] = "second_custom"
    second_payload["display_name"] = "Second Custom"
    second_json.write_text(json.dumps(second_payload), encoding="utf-8")
    monkeypatch.setattr(
        configured_dialog,
        "_open_file_dialog",
        lambda directory=None: (second_json, "JSON Files (*.json)"),
    )
    configured_dialog._on_import_clicked()
    assert warnings_shown[-1][0] == "Failed to Save Theme Copy"
    assert "second_custom" in manager.available_themes

    # 7. create_dialog_action forwards import_dir and copy_imported
    win = QMainWindow()
    qtbot.addWidget(win)
    captured_dirs: list[Path | None] = []
    captured_copy: list[bool] = []
    action = create_dialog_action(
        manager,
        parent=win,
        import_dir=user_themes_dir,
        copy_imported=True,
    )

    def inspect_and_close() -> None:
        for child in win.children():
            if isinstance(child, ThemeSelectorDialog):
                captured_dirs.append(child._import_dir)
                captured_copy.append(child._copy_imported)
                child.reject()

    QTimer.singleShot(20, inspect_and_close)
    action.trigger()
    assert captured_dirs == [user_themes_dir]
    assert captured_copy == [True]


def test_create_toggle_action_icon_sync_and_clean_destruction(
    qtbot: QtBot,
    manager: ThemeManager,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """create_toggle_action() syncs icons, toggles dark/light, and disconnects."""
    requested_icons: list[tuple[str, str]] = []
    orig_get_icon = __import__(
        "qthemer.widgets", fromlist=["get_colored_icon_path"]
    ).get_colored_icon_path

    def spy_get_icon(name: str, color: str) -> str:
        requested_icons.append((name, color))
        return orig_get_icon(name, color)

    monkeypatch.setattr("qthemer.widgets.get_colored_icon_path", spy_get_icon)

    toggle_act = create_toggle_action(manager, shortcut="Ctrl+Shift+T")
    assert not toggle_act.shortcut().isEmpty()
    assert not toggle_act.icon().isNull()
    # Dark theme active initially -> shows "sun" icon
    assert requested_icons[-1][0] == "sun"

    # Triggering calls toggle_dark_light() -> switches to light theme & "moon" icon
    toggle_act.trigger()
    assert manager.theme.name == DEFAULT_LIGHT_THEME
    assert requested_icons[-1][0] == "moon"

    # Triggering again switches back to dark theme and updates icon to "sun"
    toggle_act.trigger()
    assert manager.theme.name == DEFAULT_DARK_THEME
    assert requested_icons[-1][0] == "sun"

    # Destroying the QAction disconnects from manager.theme_changed without RuntimeError
    toggle_act.deleteLater()
    del toggle_act
    gc.collect()
    qtbot.wait(20)

    requested_icons.clear()
    # Subsequent theme changes must not invoke _sync_icon or raise RuntimeError
    manager.set_theme(DEFAULT_LIGHT_THEME)
    assert requested_icons == []


def test_create_dialog_action_opens_modal_and_cleans_up(
    qtbot: QtBot, manager: ThemeManager
) -> None:
    """create_dialog_action() opens a modal ThemeSelectorDialog and deletes on close."""
    win = QMainWindow()
    qtbot.addWidget(win)

    action = create_dialog_action(
        manager, parent=win, text="Theme Settings...", shortcut="Ctrl+Shift+D"
    )
    assert action.text() == "Theme Settings..."
    assert not action.shortcut().isEmpty()

    def close_dialog() -> None:
        for child in win.children():
            if isinstance(child, ThemeSelectorDialog):
                child.reject()

    QTimer.singleShot(20, close_dialog)
    action.trigger()

    qtbot.waitUntil(
        lambda: (
            len([c for c in win.children() if isinstance(c, ThemeSelectorDialog)]) == 0
        ),
        timeout=1000,
    )

    # Subsequent theme switch does not crash on deleted dialog
    manager.set_theme(DEFAULT_LIGHT_THEME)


def test_preview_widget_context_menu_cleanup(qtbot: QtBot) -> None:
    """Opening and closing the preview context menu should not leak QMenu instances."""
    preview = ThemePreviewWidget()
    qtbot.addWidget(preview)

    def close_active_menu() -> None:
        for child in preview.children():
            if isinstance(child, QMenu) and child.isVisible():
                child.close()

    for _ in range(3):
        QTimer.singleShot(20, close_active_menu)
        preview._show_context_menu(preview, QPoint(10, 10))

    qtbot.waitUntil(
        lambda: len([c for c in preview.children() if isinstance(c, QMenu)]) == 0,
        timeout=1000,
    )


def test_standard_pixmap_gallery_population_filter_and_clipboard(
    qtbot: QtBot, manager: ThemeManager
) -> None:
    """StandardPixmapGallery populates SP_ buttons, filters, refreshes, and copies."""
    gallery = StandardPixmapGallery()
    qtbot.addWidget(gallery)

    expected_sp_names = sorted(
        name for name in dir(QStyle.StandardPixmap) if name.startswith("SP_")
    )
    assert [name for name, _, _ in gallery._items] == expected_sp_names
    assert all(
        btn.text() == name.removeprefix("SP_") for name, _, btn in gallery._items
    )

    # Refreshing icons after a theme switch keeps mapped icons non-null
    manager.set_theme(DEFAULT_LIGHT_THEME)
    gallery.refresh_icons()
    play_btn = next(btn for name, _, btn in gallery._items if name == "SP_MediaPlay")
    assert not play_btn.icon().isNull()

    # Search filter hides non-matching items and restores visibility when cleared
    gallery.search_box.setText("mediaplay")
    visible_names = [name for name, _, btn in gallery._items if not btn.isHidden()]
    assert visible_names == ["SP_MediaPlay"]

    gallery.search_box.setText("")
    assert all(not btn.isHidden() for _, _, btn in gallery._items)

    # Clicking copies the fully-qualified enum name to the clipboard
    gallery._copy_to_clipboard("SP_MediaPlay")
    clipboard = QGuiApplication.clipboard()
    assert clipboard is not None
    assert clipboard.text() == "QStyle.StandardPixmap.SP_MediaPlay"


class _ZeroMarginDockPanel(QWidget):
    """Composite QWidget subclass with zero layout margins (e.g. RichJupyterWidget)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.editor = QPlainTextEdit("Panel content")
        layout.addWidget(self.editor)


@pytest.mark.parametrize("density", list(Density))
def test_dock_widget_aligns_plain_qwidget_and_qframe_identically(
    qtbot: QtBot,
    manager: ThemeManager,
    density: Density,
) -> None:
    """Plain QWidget, QWidget subclasses, and QFrame align inside QDockWidget."""
    manager.set_style_mode(StyleMode.FULL)
    manager.set_density(density)

    win = QMainWindow()
    win.resize(900, 450)
    win.setCentralWidget(QLabel("Central"))
    qtbot.addWidget(win)

    # 1. Custom QWidget subclass with zero layout margins
    dock_custom = QDockWidget("CustomPanel", win)
    panel = _ZeroMarginDockPanel(dock_custom)
    dock_custom.setWidget(panel)
    win.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, dock_custom)

    # 2. QFrame container with zero layout margins
    dock_frame = QDockWidget("QFrame", win)
    frame = QFrame(dock_frame)
    frame_layout = QVBoxLayout(frame)
    frame_layout.setContentsMargins(0, 0, 0, 0)
    frame_editor = QPlainTextEdit("Frame content")
    frame_layout.addWidget(frame_editor)
    dock_frame.setWidget(frame)
    win.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock_frame)

    # 3. Direct QPlainTextEdit keeps its own symmetric padding/border
    dock_direct = QDockWidget("DirectEditor", win)
    direct_editor = QPlainTextEdit("Direct content")
    dock_direct.setWidget(direct_editor)
    win.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, dock_direct)

    # 4. Custom QWidget subclass with local stylesheet
    dock_local_qss = QDockWidget("LocalQSS", win)
    local_panel = _ZeroMarginDockPanel(dock_local_qss)
    local_panel.setStyleSheet("QPlainTextEdit { color: red; }")
    dock_local_qss.setWidget(local_panel)
    win.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, dock_local_qss)

    win.show()
    qtbot.waitExposed(win)

    # Custom QWidget, QFrame, and local-QSS QWidget all align identically to dock width
    spacing_s = int(
        get_density_tokens(density)["geometry_spacing_s"].removesuffix("px")
    )
    assert panel.contentsMargins() == QMargins(0, 0, 0, 0)
    assert frame.contentsMargins() == QMargins(0, 0, 0, spacing_s)
    assert local_panel.contentsMargins() == QMargins(0, 0, 0, 0)
    assert panel.geometry().width() == dock_custom.width()
    assert panel.editor.geometry().width() == dock_custom.width()
    assert frame.geometry().width() == dock_frame.width()
    assert frame_editor.geometry().width() == dock_frame.width()
    assert local_panel.geometry().width() == dock_local_qss.width()
    assert local_panel.editor.geometry().width() == dock_local_qss.width()

    # Title bar left/right borders align flush with dock edges (x=0 and x=width-1)
    title_img = dock_custom.grab().toImage()
    dpr = title_img.devicePixelRatio()
    border_hex = manager.theme.tokens.surface.border.lower()
    title_y = round(panel.geometry().y() * dpr) - 1
    assert title_img.pixelColor(0, title_y).name().lower() == border_hex
    assert (
        title_img.pixelColor(title_img.width() - 1, title_y).name().lower()
        == border_hex
    )

    # Direct editor retains symmetric margins rather than being clobbered
    direct_margins = direct_editor.contentsMargins()
    assert direct_margins.left() == direct_margins.right()
    assert direct_margins.top() == direct_margins.bottom()
    assert direct_margins.top() > 0


def test_demo_main_window_navigation_and_live_controls(
    qtbot: QtBot, manager: ThemeManager
) -> None:
    """DemoMainWindow switches pages exclusively and syncs theme, mode, and density."""
    from qthemer.__main__ import DemoMainWindow

    win = DemoMainWindow(manager=manager)
    qtbot.addWidget(win)

    # Exclusive navigation QActionGroup switches stacked pages cleanly
    assert win._stack.currentIndex() == 0
    assert win._nav_actions[0].isChecked()
    for idx, action in enumerate(win._nav_actions):
        action.trigger()
        assert win._stack.currentIndex() == idx
        assert [a.isChecked() for a in win._nav_actions] == [
            i == idx for i in range(len(win._nav_actions))
        ]

    # Toolbar combos drive ThemeManager and keep inspector & menus synced
    light_idx = win._theme_combo.findData(DEFAULT_LIGHT_THEME)
    assert light_idx >= 0
    win._theme_combo.setCurrentIndex(light_idx)
    assert manager.theme.name == DEFAULT_LIGHT_THEME
    assert DEFAULT_LIGHT_THEME in win._inspector_labels["theme"].text()

    minimal_idx = win._mode_combo.findData(StyleMode.MINIMAL)
    assert minimal_idx >= 0
    win._mode_combo.setCurrentIndex(minimal_idx)
    assert manager.style_mode == StyleMode.MINIMAL
    assert win._style_mode_actions[StyleMode.MINIMAL].isChecked()

    compact_idx = win._density_combo.findData(Density.COMPACT)
    assert compact_idx >= 0
    win._density_combo.setCurrentIndex(compact_idx)
    assert manager.density == Density.COMPACT
    assert win._density_actions[Density.COMPACT].isChecked()


def test_qframe_shapes_and_shadows_styled_without_affecting_subclasses(
    qtbot: QtBot,
    manager: ThemeManager,
) -> None:
    """Exact .QFrame rules style QFrame shapes/shadows without leaking to subclasses."""
    manager.set_style_mode(StyleMode.FULL)
    tokens = manager.theme.tokens

    # 1. NoFrame stays borderless with zero contents margins
    no_frame = QFrame()
    no_frame.setFrameShape(QFrame.Shape.NoFrame)
    no_frame.resize(80, 40)
    qtbot.addWidget(no_frame)
    no_frame.show()
    qtbot.waitExposed(no_frame)
    assert no_frame.contentsMargins() == QMargins(0, 0, 0, 0)

    # 2. Container shapes honor 1px border margins and distinct shadow surface fills
    expected_fills = {
        (QFrame.Shape.StyledPanel, QFrame.Shadow.Plain): tokens.surface.window,
        (QFrame.Shape.StyledPanel, QFrame.Shadow.Raised): tokens.surface.control,
        (QFrame.Shape.StyledPanel, QFrame.Shadow.Sunken): tokens.surface.inset,
        (QFrame.Shape.Box, QFrame.Shadow.Plain): tokens.surface.window,
        (QFrame.Shape.Box, QFrame.Shadow.Sunken): tokens.surface.inset,
        (QFrame.Shape.Panel, QFrame.Shadow.Plain): tokens.surface.window,
        (QFrame.Shape.Panel, QFrame.Shadow.Raised): tokens.surface.control,
        (QFrame.Shape.Panel, QFrame.Shadow.Sunken): tokens.surface.inset,
        (QFrame.Shape.WinPanel, QFrame.Shadow.Plain): tokens.surface.window,
        (QFrame.Shape.WinPanel, QFrame.Shadow.Raised): tokens.surface.control,
        (QFrame.Shape.WinPanel, QFrame.Shadow.Sunken): tokens.surface.inset,
    }
    for (shape, shadow), expected_hex in expected_fills.items():
        frame = QFrame()
        frame.setFrameShape(shape)
        frame.setFrameShadow(shadow)
        frame.resize(80, 40)
        qtbot.addWidget(frame)
        frame.show()
        qtbot.waitExposed(frame)

        assert frame.contentsMargins() == QMargins(1, 1, 1, 1)
        img = frame.grab().toImage()
        center_hex = img.pixelColor(img.width() // 2, img.height() // 2).name().lower()
        assert center_hex == expected_hex.lower()

    # 3. QFrame subclasses (StyledPanel by default) must not be clobbered by .QFrame
    editor = QPlainTextEdit("Hello")
    editor.resize(120, 60)
    qtbot.addWidget(editor)
    editor.show()
    qtbot.waitExposed(editor)
    assert editor.frameShape() == QFrame.Shape.StyledPanel
    assert editor.contentsMargins().left() > 1
    ed_img = editor.grab().toImage()
    assert (
        ed_img.pixelColor(ed_img.width() // 2, ed_img.height() - 4).name().lower()
        == tokens.surface.inset.lower()
    )

    scroll = QScrollArea()
    scroll.resize(120, 60)
    qtbot.addWidget(scroll)
    scroll.show()
    qtbot.waitExposed(scroll)
    assert scroll.contentsMargins() == QMargins(0, 0, 0, 0)


def test_container_direct_children_preserve_surface_inset_background(
    qtbot: QtBot,
    manager: ThemeManager,
) -> None:
    """Direct QPlainTextEdit children inside containers keep surface_inset fill."""
    manager.set_style_mode(StyleMode.FULL)
    tokens = manager.theme.tokens
    inset_hex = tokens.surface.inset.lower()
    window_hex = tokens.surface.window.lower()

    def _center_hex(widget: QWidget) -> str:
        img = widget.grab().toImage()
        return img.pixelColor(img.width() // 2, img.height() // 2).name().lower()

    # 1. Direct QPlainTextEdit inside QScrollArea
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll_editor = QPlainTextEdit()
    scroll.setWidget(scroll_editor)
    scroll.resize(200, 120)
    qtbot.addWidget(scroll)
    scroll.show()
    qtbot.waitExposed(scroll)
    assert _center_hex(scroll_editor) == inset_hex

    # 2. Direct QPlainTextEdit inside QMdiSubWindow
    mdi = QMdiArea()
    mdi.resize(320, 220)
    mdi_editor = QPlainTextEdit()
    sub = mdi.addSubWindow(mdi_editor)
    sub.resize(200, 120)
    qtbot.addWidget(mdi)
    mdi.show()
    qtbot.waitExposed(mdi)
    assert _center_hex(mdi_editor) == inset_hex

    # 3. Direct QPlainTextEdit inside QToolBox
    toolbox = QToolBox()
    tb_editor = QPlainTextEdit()
    toolbox.addItem(tb_editor, "Editor")
    toolbox.resize(240, 180)
    qtbot.addWidget(toolbox)
    toolbox.show()
    qtbot.waitExposed(toolbox)
    assert _center_hex(tb_editor) == inset_hex

    # 4. Plain QWidget containers inside QScrollArea & QMdiSubWindow stay transparent
    win = QMainWindow()
    plain_scroll = QScrollArea(win)
    plain_scroll.setWidgetResizable(True)
    plain_scroll.setWidget(QWidget())
    win.setCentralWidget(plain_scroll)
    win.resize(200, 120)
    qtbot.addWidget(win)
    win.show()
    qtbot.waitExposed(win)
    assert _center_hex(win) == window_hex

    plain_sub = mdi.addSubWindow(QWidget())
    plain_sub.resize(200, 120)
    plain_sub.show()
    qtbot.waitExposed(plain_sub)
    assert _center_hex(plain_sub) == inset_hex


@pytest.mark.parametrize("density", list(Density))
def test_toolbox_header_height_does_not_leak_onto_nested_buttons(
    qtbot: QtBot,
    manager: ThemeManager,
    density: Density,
) -> None:
    """QToolBox > QAbstractButton sizes accordion headers without stretching pages."""
    manager.set_style_mode(StyleMode.FULL)
    manager.set_density(density)

    toolbox = QToolBox()
    page = QWidget()
    layout = QVBoxLayout(page)
    nested_cb = QCheckBox("Nested option")
    layout.addWidget(nested_cb)
    toolbox.addItem(page, "Section 1")
    toolbox.resize(260, 200)
    qtbot.addWidget(toolbox)

    standalone_cb = QCheckBox("Standalone option")
    qtbot.addWidget(standalone_cb)

    toolbox.show()
    standalone_cb.show()
    qtbot.waitExposed(toolbox)
    qtbot.waitExposed(standalone_cb)

    assert nested_cb.sizeHint().height() == standalone_cb.sizeHint().height()

    expected_row_height = int(
        get_density_tokens(density)["geometry_row_height"].removesuffix("px")
    )
    header_buttons = [
        child for child in toolbox.children() if isinstance(child, QAbstractButton)
    ]
    assert header_buttons
    for btn in header_buttons:
        assert btn.height() >= expected_row_height


@pytest.mark.parametrize("density", list(Density))
def test_tabified_dock_qframe_card_and_tabbar_margins(
    qtbot: QtBot,
    manager: ThemeManager,
    density: Density,
) -> None:
    """Tabified QFrame docks fuse cleanly with title and QTabBar keeps clean gaps."""
    manager.set_style_mode(StyleMode.FULL)
    manager.set_density(density)
    spacing_s = int(
        get_density_tokens(density)["geometry_spacing_s"].removesuffix("px")
    )

    win = QMainWindow()
    win.resize(600, 400)
    win.setCentralWidget(QLabel("Central"))
    qtbot.addWidget(win)

    dock_box = QDockWidget("BoxDock", win)
    box_frame = QFrame(dock_box)
    box_frame.setFrameShape(QFrame.Shape.Box)
    dock_box.setWidget(box_frame)

    dock_noframe = QDockWidget("NoFrameDock", win)
    no_frame = QFrame(dock_noframe)
    no_frame.setFrameShape(QFrame.Shape.NoFrame)
    dock_noframe.setWidget(no_frame)

    win.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock_box)
    win.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock_noframe)
    win.tabifyDockWidget(dock_box, dock_noframe)
    dock_box.raise_()

    win.show()
    qtbot.waitExposed(win)

    # Box card fuses seamlessly with title (top=0) and keeps 1px sides + bottom spacing
    assert box_frame.contentsMargins() == QMargins(1, 0, 1, 1 + spacing_s)
    assert no_frame.contentsMargins() == QMargins(0, 0, 0, spacing_s)

    # Tabified QMainWindow > QTabBar clips its background cleanly on top and bottom
    tabbar = next(child for child in win.children() if isinstance(child, QTabBar))
    img = win.grab().toImage()
    dpr = img.devicePixelRatio()
    tb_rect = tabbar.geometry()
    unsel_x = round((tb_rect.x() + tabbar.tabRect(1).center().x()) * dpr)
    window_hex = manager.theme.tokens.surface.window.lower()
    control_hex = manager.theme.tokens.surface.control.lower()

    # Top and bottom outer margin rows show surface_window (no stretched control fill)
    top_y = round(tb_rect.top() * dpr)
    bottom_y = round(tb_rect.bottom() * dpr)
    mid_y = round((tb_rect.top() + tb_rect.height() // 2) * dpr)
    assert img.pixelColor(unsel_x, top_y).name().lower() == window_hex
    assert img.pixelColor(unsel_x, bottom_y).name().lower() == window_hex
    # Unselected tab interior renders on the surface_control track (not window/black)
    assert img.pixelColor(unsel_x, mid_y).name().lower() != window_hex
    # Top edge inside the pill (offset by spacing_s) paints surface_control
    pill_top_y = round((tb_rect.top() + spacing_s + 1) * dpr)
    assert img.pixelColor(unsel_x, pill_top_y).name().lower() == control_hex
