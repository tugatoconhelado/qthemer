"""Unit tests for qthemer.widgets and qthemer.preview."""

from __future__ import annotations

import gc
import json
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, QSettings, QTimer
from PySide6.QtGui import QGuiApplication, QPalette
from PySide6.QtWidgets import (
    QDialogButtonBox,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QStyle,
)
from pytestqt.qtbot import QtBot

from qthemer import (
    Theme,
    ThemeManager,
    ThemeSelectorDialog,
    create_dialog_action,
    create_toggle_action,
)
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
    """Combo selection in ThemeSelectorDialog should preview locally without leaking global state until Apply/OK."""
    dialog = ThemeSelectorDialog(manager=manager)
    qtbot.addWidget(dialog)

    assert dialog.selected_theme_name == DEFAULT_DARK_THEME
    line_edit = dialog._preview.findChild(QLineEdit)
    assert line_edit is not None
    assert (
        line_edit.palette().color(QPalette.ColorRole.Base).name()
        == dark_theme.tokens.surface.base
    )

    # 1. Select "catppuccin_latte" in combo box -> preview updates to light, manager stays "catppuccin_mocha"
    light_idx = dialog._theme_combo.findData(DEFAULT_LIGHT_THEME)
    assert light_idx >= 0
    dialog._theme_combo.setCurrentIndex(light_idx)

    assert dialog.selected_theme_name == DEFAULT_LIGHT_THEME
    assert manager.theme.name == DEFAULT_DARK_THEME
    assert (
        line_edit.palette().color(QPalette.ColorRole.Base).name()
        == light_theme.tokens.surface.base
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
    """_on_import_clicked() should handle cancel, import .json/.toml themes, and warn on unsupported extensions."""
    dialog = ThemeSelectorDialog(manager=manager)
    qtbot.addWidget(dialog)

    # 1. Cancel file dialog -> returns (None, ""), no-op
    monkeypatch.setattr(dialog, "_open_file_dialog", lambda directory=None: (None, ""))
    dialog._on_import_clicked()
    assert dialog.selected_theme_name == DEFAULT_DARK_THEME

    # 2. Import valid .json theme -> registers, refreshes combo, and previews imported theme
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

    # 3. Import valid .toml theme -> registers, refreshes combo, and previews imported theme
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
    assert dialog._open_file_dialog(tmp_path) == (toml_file, "TOML Files(*.toml)")


def test_create_toggle_action_icon_sync_and_clean_destruction(
    qtbot: QtBot,
    manager: ThemeManager,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """create_toggle_action() should update Sun/Moon icons, toggle dark/light, and disconnect cleanly on destruction."""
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

    # Triggering action calls toggle_dark_light() -> switches to light theme and updates icon to "moon"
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
    """Triggering create_dialog_action() should open a modal ThemeSelectorDialog and delete it on close."""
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
    """Opening and closing the context menu in ThemePreviewWidget should not leak QMenu instances."""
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
    """StandardPixmapGallery should populate SP_ buttons, filter by query, refresh icons, and copy enum names."""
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
    play_btn = next(
        btn for name, _, btn in gallery._items if name == "SP_MediaPlay"
    )
    assert not play_btn.icon().isNull()

    # Search filter hides non-matching items and restores visibility when cleared
    gallery.search_box.setText("mediaplay")
    visible_names = [
        name for name, _, btn in gallery._items if not btn.isHidden()
    ]
    assert visible_names == ["SP_MediaPlay"]

    gallery.search_box.setText("")
    assert all(not btn.isHidden() for _, _, btn in gallery._items)

    # Clicking copies the fully-qualified enum name to the clipboard
    gallery._copy_to_clipboard("SP_MediaPlay")
    clipboard = QGuiApplication.clipboard()
    assert clipboard is not None
    assert clipboard.text() == "QStyle.StandardPixmap.SP_MediaPlay"


def test_demo_main_window_navigation_and_live_controls(
    qtbot: QtBot, manager: ThemeManager
) -> None:
    """DemoMainWindow should switch pages exclusively and stay synced with theme, mode, and density changes."""
    from qthemer import Density, StyleMode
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
    assert manager._stylesheet_builder.density == Density.COMPACT
    assert win._density_actions[Density.COMPACT].isChecked()
