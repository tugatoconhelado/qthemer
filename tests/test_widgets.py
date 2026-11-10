"""Unit tests for qthemer.widgets and qthemer.demo."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QDialogButtonBox, QLineEdit
from pytestqt.qtbot import QtBot

from qthemer import (
    DARK_TOKENS,
    LIGHT_TOKENS,
    ThemeManager,
    ThemeSelectorDialog,
    create_dialog_action,
    create_toggle_action,
)


@pytest.fixture
def manager(tmp_path: Path) -> ThemeManager:
    """Provide an isolated ThemeManager backed by a temporary INI file."""
    settings = QSettings(str(tmp_path / "ui_settings.ini"), QSettings.Format.IniFormat)
    return ThemeManager(initial_theme="catppuccin_mocha", settings=settings)


def test_dialog_previews_locally_before_apply(
    qtbot: QtBot, manager: ThemeManager
) -> None:
    """Changing combo box in ThemeSelectorDialog should preview without global apply."""
    dialog = ThemeSelectorDialog(manager=manager)
    qtbot.addWidget(dialog)

    assert dialog.selected_theme_name == "catppuccin_mocha"
    line_edit = dialog.preview.findChild(QLineEdit)
    assert line_edit is not None
    assert (
        line_edit.palette().color(QPalette.ColorRole.Base).name()
        == DARK_TOKENS.surface.base
    )

    # 1. Select "catppuccin_latte" in combo box -> preview updates to light, manager stays "catppuccin_mocha"
    light_idx = dialog._theme_combo.findData("catppuccin_latte")
    dialog._theme_combo.setCurrentIndex(light_idx)

    assert dialog.selected_theme_name == "catppuccin_latte"
    assert manager.current_theme_name == "catppuccin_mocha"
    assert (
        line_edit.palette().color(QPalette.ColorRole.Base).name()
        == LIGHT_TOKENS.surface.base
    )

    # 2. Click Apply button -> commits "catppuccin_latte" to manager globally
    apply_btn = dialog.buttonBox.button(QDialogButtonBox.StandardButton.Apply)
    assert apply_btn is not None
    apply_btn.click()
    assert manager.current_theme_name == "catppuccin_latte"


def test_dialog_cancel_does_not_change_manager(
    qtbot: QtBot, manager: ThemeManager
) -> None:
    """Rejecting ThemeSelectorDialog should leave active theme unchanged."""
    dialog = ThemeSelectorDialog(manager=manager)
    qtbot.addWidget(dialog)

    light_idx = dialog._theme_combo.findData("catppuccin_latte")
    dialog._theme_combo.setCurrentIndex(light_idx)
    dialog.reject()

    assert manager.current_theme_name == "catppuccin_mocha"


def test_dialog_ok_applies_and_accepts(qtbot: QtBot, manager: ThemeManager) -> None:
    """Accepting ThemeSelectorDialog via OK should commit the selected theme."""
    dialog = ThemeSelectorDialog(manager=manager)
    qtbot.addWidget(dialog)

    light_idx = dialog._theme_combo.findData("catppuccin_latte")
    dialog._theme_combo.setCurrentIndex(light_idx)

    ok_btn = dialog.buttonBox.button(QDialogButtonBox.StandardButton.Ok)
    assert ok_btn is not None
    ok_btn.click()

    assert manager.current_theme_name == "catppuccin_latte"


def test_create_actions(manager: ThemeManager) -> None:
    """create_toggle_action and create_dialog_action should return configured QActions."""
    toggle_act = create_toggle_action(manager, shortcut="Ctrl+Shift+T")
    assert not toggle_act.shortcut().isEmpty()
    toggle_act.trigger()
    assert manager.current_theme_name == "catppuccin_latte"

    dialog_act = create_dialog_action(manager, text="Theme Settings...")
    assert dialog_act.text() == "Theme Settings..."


def test_create_dialog_action_cleans_up_dialog(
    qtbot: QtBot, manager: ThemeManager
) -> None:
    """Triggering create_dialog_action and closing it should delete the dialog."""
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QMainWindow

    win = QMainWindow()
    qtbot.addWidget(win)

    action = create_dialog_action(manager, parent=win)

    def close_dialog() -> None:
        for child in win.children():
            if isinstance(child, ThemeSelectorDialog):
                child.reject()

    # Trigger action and close it
    QTimer.singleShot(20, close_dialog)
    action.trigger()

    # qtbot waits for Qt event loop to complete DeferredDelete
    qtbot.waitUntil(
        lambda: (
            len([c for c in win.children() if isinstance(c, ThemeSelectorDialog)]) == 0
        ),
        timeout=1000,
    )

    # Verify subsequent theme switch doesn't crash on deleted dialog
    manager.set_theme("catppuccin_latte")


def test_demo_context_menu_cleans_up_qmenu(qtbot: QtBot) -> None:
    """Opening and closing context menu in ThemePreviewWidget should not leak QMenu instances."""
    from PySide6.QtCore import QPoint, QTimer
    from PySide6.QtWidgets import QMenu
    from qthemer.demo import ThemePreviewWidget

    demo = ThemePreviewWidget()
    qtbot.addWidget(demo)

    def close_active_menu() -> None:
        for child in demo.children():
            if isinstance(child, QMenu) and child.isVisible():
                child.close()

    # Trigger context menu 3 times
    for _ in range(3):
        QTimer.singleShot(20, close_active_menu)
        demo._show_context_menu(demo, QPoint(10, 10))

    # Assert that all temporary QMenu instances were deleted
    qtbot.waitUntil(
        lambda: len([c for c in demo.children() if isinstance(c, QMenu)]) == 0,
        timeout=1000,
    )


def test_dialog_requires_manager(qapp) -> None:
    """Constructing ThemeSelectorDialog without a manager should raise ValueError."""
    with pytest.raises(ValueError, match="requires an active ThemeManager"):
        ThemeSelectorDialog(manager=None)


def test_dialog_import_qss_cancel_and_apply(
    qtbot: QtBot,
    manager: ThemeManager,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Cancelling QSS import should be a no-op; selecting a file should apply and preview."""
    dialog = ThemeSelectorDialog(manager=manager)
    qtbot.addWidget(dialog)

    # 1. Cancel file dialog -> returns (None, ""), should not raise FileNotFoundError
    monkeypatch.setattr(dialog, "_open_file_dialog", lambda ext="": (None, ""))
    dialog._on_import_qss()
    assert manager._custom_qss is None

    # 2. Valid QSS file -> applies to manager and refreshes preview
    qss_file = tmp_path / "custom.qss"
    qss_file.write_text("QWidget { color: $text_primary; }", encoding="utf-8")
    monkeypatch.setattr(
        dialog, "_open_file_dialog", lambda ext="": (qss_file, "QSS Files (*.qss)")
    )
    dialog._on_import_qss()
    assert manager._custom_qss == "QWidget { color: $text_primary; }"
    assert DARK_TOKENS.text.primary in dialog.preview.styleSheet()
