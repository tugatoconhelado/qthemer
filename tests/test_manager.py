"""Unit tests for qthemer.manager.ThemeManager."""

from __future__ import annotations

import gc
import json
import weakref
from pathlib import Path

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QApplication, QWidget
from pytestqt.qtbot import QtBot

from qthemer.builtins import (
    DARK_TOKENS,
    DEFAULT_DARK_THEME,
    DEFAULT_LIGHT_THEME,
    LIGHT_TOKENS,
)
from qthemer.manager import ThemeManager
from qthemer.style import ThemedProxyStyle


@pytest.fixture
def temp_settings(tmp_path: Path) -> QSettings:
    """Provide an isolated INI-backed QSettings instance in tmp_path."""
    ini_path = tmp_path / "test_settings.ini"
    return QSettings(str(ini_path), QSettings.Format.IniFormat)


def test_manager_initialization_and_token_lookups(
    qapp: QApplication, temp_settings: QSettings
) -> None:
    """ThemeManager should initialize with default dark theme and expose lookups."""
    manager = ThemeManager(settings=temp_settings)

    assert manager.current_theme_name == DEFAULT_DARK_THEME
    assert manager.current_theme.is_dark is True
    assert manager.get_color("surface.background") == DARK_TOKENS.surface.background
    assert manager.get_color("status.critical") == DARK_TOKENS.status.critical
    # Named palette lookup works too
    assert manager.get_color("mauve") == "#cba6f7"
    assert manager.get_qcolor("accent.primary").name() == DARK_TOKENS.accent.primary
    assert manager.trace_colors == DARK_TOKENS.trace_colors
    assert {DEFAULT_DARK_THEME, DEFAULT_LIGHT_THEME, "system"}.issubset(
        set(manager.available_themes().keys())
    )

    with pytest.raises(KeyError):
        ThemeManager(initial_theme="nonexistent", settings=temp_settings)

    with pytest.raises(KeyError):
        manager.get_theme("nonexistent")


def test_set_theme_updates_qapp_and_emits_signal(
    qapp: QApplication, qtbot: QtBot, temp_settings: QSettings
) -> None:
    """set_theme() should update QApplication palette/QSS and emit theme_changed."""
    manager = ThemeManager(settings=temp_settings)

    with qtbot.waitSignal(manager.theme_changed, timeout=1000) as blocker:
        manager.set_theme(DEFAULT_LIGHT_THEME)

    assert blocker.args == [DEFAULT_LIGHT_THEME]
    assert manager.current_theme_name == DEFAULT_LIGHT_THEME
    assert (
        qapp.palette().color(QPalette.ColorRole.Window).name()
        == LIGHT_TOKENS.surface.background
    )
    assert LIGHT_TOKENS.accent.primary in qapp.styleSheet()


def test_toggle_dark_light(qapp: QApplication, temp_settings: QSettings) -> None:
    """toggle_dark_light() should alternate between default dark and light themes."""
    manager = ThemeManager(settings=temp_settings)

    new_theme = manager.toggle_dark_light()
    assert new_theme == DEFAULT_LIGHT_THEME
    assert manager.current_theme_name == DEFAULT_LIGHT_THEME

    new_theme = manager.toggle_dark_light()
    assert new_theme == DEFAULT_DARK_THEME
    assert manager.current_theme_name == DEFAULT_DARK_THEME


def test_register_custom_theme_and_load_file(
    qapp: QApplication, tmp_path: Path, temp_settings: QSettings
) -> None:
    """Custom themes should register from dict or file and respect overwrite."""
    manager = ThemeManager(settings=temp_settings, apply_on_init=False)

    custom_dict = {
        "name": "custom_solarized",
        "display_name": "Custom Solarized",
        "is_dark": True,
        "tokens": DARK_TOKENS.to_dict(),
    }
    registered = manager.register_theme(custom_dict, overwrite=False)
    assert registered.name == "custom_solarized"
    assert "custom_solarized" in manager.available_themes()

    with pytest.raises(ValueError, match="already registered"):
        manager.register_theme(custom_dict, overwrite=False)

    json_path = tmp_path / "custom_nord.json"
    nord_dict = {**custom_dict, "name": "custom_nord", "display_name": "Custom Nord"}
    json_path.write_text(json.dumps(nord_dict), encoding="utf-8")

    loaded = manager.load_theme_file(json_path)
    assert loaded.name == "custom_nord"
    manager.set_theme("custom_nord")
    assert manager.current_theme_name == "custom_nord"


def test_qsettings_persistence_save_and_restore(
    qapp: QApplication, temp_settings: QSettings
) -> None:
    """Selected theme should persist in QSettings and restore across instances."""
    manager1 = ThemeManager(settings=temp_settings)
    manager1.set_theme(DEFAULT_LIGHT_THEME)

    manager2 = ThemeManager(settings=temp_settings, apply_on_init=False)
    restored = manager2.restore_state()
    assert restored == DEFAULT_LIGHT_THEME
    assert manager2.current_theme_name == DEFAULT_LIGHT_THEME

    temp_settings.setValue("theme/active_theme", "deleted_theme")
    fallback = manager2.restore_state()
    assert fallback == DEFAULT_DARK_THEME


def test_apply_theme_to_widget_and_register_widget(
    qtbot: QtBot, temp_settings: QSettings
) -> None:
    """apply_theme_to_widget and register_widget should style and update widgets."""
    manager = ThemeManager(settings=temp_settings)
    widget = QWidget()
    qtbot.addWidget(widget)

    manager.apply_theme_to_widget(widget, DEFAULT_LIGHT_THEME)
    assert (
        widget.palette().color(QPalette.ColorRole.Window).name()
        == LIGHT_TOKENS.surface.background
    )

    seen_themes: list[str] = []
    manager.register_widget(widget, lambda theme: seen_themes.append(theme.name))

    assert seen_themes == [DEFAULT_DARK_THEME]

    manager.set_theme(DEFAULT_LIGHT_THEME)
    assert seen_themes == [DEFAULT_DARK_THEME, DEFAULT_LIGHT_THEME]


def test_apply_theme_to_widget_reuses_owned_proxy_style(
    qtbot: QtBot, temp_settings: QSettings
) -> None:
    """Repeated apply_theme_to_widget calls should reuse a single widget-owned ThemedProxyStyle."""

    manager = ThemeManager(settings=temp_settings)
    widget = QWidget()
    child = QWidget(widget)
    qtbot.addWidget(widget)

    manager.apply_theme_to_widget(widget, DEFAULT_LIGHT_THEME)
    gc.collect()  # Ensure local style is not garbage-collected when out of scope

    first_style = widget.findChild(ThemedProxyStyle)
    assert isinstance(first_style, ThemedProxyStyle)
    assert first_style.parent() is widget
    assert first_style._theme == manager.get_theme(DEFAULT_LIGHT_THEME)

    # Switching preview theme should update and reuse the same style instance
    manager.apply_theme_to_widget(widget, DEFAULT_DARK_THEME)
    assert widget.findChild(ThemedProxyStyle) is first_style
    assert len(widget.findChildren(ThemedProxyStyle)) == 1
    assert first_style._theme == manager.get_theme(DEFAULT_DARK_THEME)


def test_invalid_stylesheet_does_not_corrupt_manager_state(
    qapp: QApplication, temp_settings: QSettings
) -> None:
    """A failing custom QSS template should not overwrite _custom_qss or break subsequent set_theme calls."""
    manager = ThemeManager(settings=temp_settings)
    previous_qss = qapp.styleSheet()

    with pytest.raises(KeyError, match="Unknown QSS token"):
        manager.apply_stylesheet("QWidget { color: $nonexistent_token_xyz; }")

    # State and visible stylesheet remain valid and uncorrupted
    assert manager._custom_qss is None
    assert qapp.styleSheet() == previous_qss

    # Subsequent theme switches still succeed
    manager.set_theme(DEFAULT_LIGHT_THEME)
    assert manager.current_theme_name == DEFAULT_LIGHT_THEME


def test_register_widget_unsubscribe_and_failing_callback(
    qtbot: QtBot, temp_settings: QSettings
) -> None:
    """register_widget should roll back if initial call fails and support manual unsubscribe."""
    manager = ThemeManager(settings=temp_settings)
    widget = QWidget()
    qtbot.addWidget(widget)

    # 1. Failing initial callback must not leave a registered slot behind
    def bad_callback(_theme) -> None:
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError, match="boom"):
        manager.register_widget(widget, bad_callback)

    assert len(manager._widget_callbacks) == 0

    # 2. Manual unsubscribe stops future notifications and is idempotent
    seen: list[str] = []
    unsubscribe = manager.register_widget(widget, lambda t: seen.append(t.name))
    assert seen == [DEFAULT_DARK_THEME]

    unsubscribe()
    unsubscribe()  # Second call should be a safe no-op
    assert len(manager._widget_callbacks) == 0

    manager.set_theme(DEFAULT_LIGHT_THEME)
    assert seen == [DEFAULT_DARK_THEME]

    class CustomPlot(QWidget):
        def refresh(self, _theme) -> None:
            pass

    plot = CustomPlot()
    plot_ref = weakref.ref(plot)
    manager.register_widget(plot, plot.refresh)
    del plot
    gc.collect()
    assert plot_ref() is None


def test_register_theme_reserves_system_and_reapplies_if_active(
    qapp: QApplication, qtbot: QtBot, temp_settings: QSettings
) -> None:
    """register_theme should reject 'system' and auto-reapply when overwriting the active theme."""
    manager = ThemeManager(settings=temp_settings)

    # 1. 'system' is reserved
    with pytest.raises(ValueError, match="reserved"):
        manager.register_theme(
            {
                "name": "system",
                "display_name": "Custom System",
                "is_dark": True,
                "tokens": DARK_TOKENS.to_dict(),
            }
        )

    # 2. Replacing the currently active theme updates QApplication and emits theme_changed
    updated_active = {
        "name": DEFAULT_DARK_THEME,
        "display_name": "Updated Mocha",
        "is_dark": False,
        "tokens": LIGHT_TOKENS.to_dict(),
    }
    with qtbot.waitSignal(manager.theme_changed, timeout=1000) as blocker:
        manager.register_theme(updated_active, overwrite=True)

    assert blocker.args == [DEFAULT_DARK_THEME]
    assert manager.current_theme.display_name == "Updated Mocha"
    assert (
        qapp.palette().color(QPalette.ColorRole.Window).name()
        == LIGHT_TOKENS.surface.background
    )


def test_apply_stylesheet_and_reset_to_builtin(
    qapp: QApplication, temp_settings: QSettings
) -> None:
    """apply_stylesheet(None) should clear the custom QSS template and restore the built-in QSS."""
    manager = ThemeManager(settings=temp_settings)
    builtin_qss = qapp.styleSheet()

    manager.apply_stylesheet("QPushButton { color: $accent_primary; }")
    assert manager._custom_qss is not None
    assert (
        qapp.styleSheet() == f"QPushButton {{ color: {DARK_TOKENS.accent.primary}; }}"
    )

    # Reset back to built-in stylesheet
    manager.apply_stylesheet(None)
    assert manager._custom_qss is None
    assert qapp.styleSheet() == builtin_qss


def test_custom_dark_light_pair_for_toggle_and_system(
    qapp: QApplication,
    temp_settings: QSettings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Configuring custom dark/light themes should control both toggle_dark_light and 'system'."""
    manager = ThemeManager(
        initial_theme="dracula",
        dark_theme="dracula",
        light_theme="solarized_light",
        settings=temp_settings,
    )

    # 1. Toggling uses configured dark/light pair
    assert manager.toggle_dark_light() == "solarized_light"
    assert manager.toggle_dark_light() == "dracula"

    # 2. Updating pair to a newly registered custom theme works for 'system'
    custom_dark = {
        "name": "brand_dark",
        "display_name": "Brand Dark",
        "is_dark": True,
        "tokens": DARK_TOKENS.to_dict(),
    }
    custom_dark["tokens"]["accent"]["primary"] = "#123456"
    manager.register_theme(custom_dark)
    manager.set_dark_light_themes(dark="brand_dark")

    monkeypatch.setattr(
        "qthemer.manager.detect_system_dark_mode", lambda default=True: True
    )
    manager.set_theme("system")
    assert manager.get_color("accent.primary") == "#123456"


def test_init_with_custom_themes_and_restore_validation(
    qapp: QApplication, temp_settings: QSettings
) -> None:
    """ThemeManager should accept custom themes at init and validate default_theme in restore_state."""
    custom_theme = {
        "name": "startup_custom",
        "display_name": "Startup Custom",
        "is_dark": True,
        "tokens": DARK_TOKENS.to_dict(),
    }
    manager = ThemeManager(
        initial_theme="startup_custom",
        themes=[custom_theme],
        settings=temp_settings,
    )
    assert manager.current_theme_name == "startup_custom"

    # Invalid default_theme in restore_state raises KeyError even if a valid theme is saved
    manager.save_state()
    with pytest.raises(KeyError, match="Default theme"):
        manager.restore_state(default_theme="nonexistent_fallback")


def test_set_theme_force_is_keyword_only_and_icon_cache_normalizes_hex(
    qapp: QApplication, temp_settings: QSettings
) -> None:
    """set_theme(force=...) must be keyword-only and _get_colored_icon_path must normalize colors."""
    from qthemer.utils import _get_colored_icon_path

    manager = ThemeManager(settings=temp_settings)
    with pytest.raises(TypeError):
        manager.set_theme(DEFAULT_DARK_THEME, True)  # type: ignore

    path_upper = _get_colored_icon_path("check", "#CBA6F7")
    path_lower = _get_colored_icon_path("check", "#cba6f7")
    assert path_upper == path_lower
    assert path_lower.endswith("check_cba6f7.svg")


def test_system_backing_theme_replacement_and_atomic_pair_update(
    qapp: QApplication,
    qtbot: QtBot,
    temp_settings: QSettings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Replacing active system backing theme should refresh UI; failed pair updates must be atomic."""
    monkeypatch.setattr(
        "qthemer.manager.detect_system_dark_mode", lambda default=True: True
    )
    manager = ThemeManager(
        initial_theme="system",
        dark_theme="dracula",
        light_theme="solarized_light",
        settings=temp_settings,
    )

    # 1. Partial invalid pair update must not mutate dark_theme
    with pytest.raises(KeyError, match="Light theme"):
        manager.set_dark_light_themes(dark="nord", light="nonexistent_light")
    assert manager._dark_theme_name == "dracula"

    # 2. Replacing the active backing theme ('dracula') while 'system' is active refreshes 'system'
    updated_dracula = manager.get_theme("dracula").to_dict()
    updated_dracula["tokens"]["accent"]["primary"] = "#abcdef"
    with qtbot.waitSignal(manager.theme_changed, timeout=1000) as blocker:
        manager.register_theme(updated_dracula, overwrite=True)

    assert blocker.args == ["system"]
    assert manager.get_color("accent.primary") == "#abcdef"

    # 3. Compilation failure during OS change must not corrupt published 'system' theme
    manager._custom_qss = "QWidget { color: $invalid_token_xyz; }"
    monkeypatch.setattr(
        "qthemer.manager.detect_system_dark_mode", lambda default=True: False
    )
    with pytest.raises(KeyError, match="Unknown QSS token"):
        manager._on_system_color_scheme_changed()
    assert (
        manager.current_theme.is_dark is True
    )  # Still the previous valid dark system snapshot


def test_unsubscribe_releases_closure_captures_while_handle_retained(
    qapp: QApplication, qtbot: QtBot, temp_settings: QSettings
) -> None:
    """Calling unsubscribe() should release captured closure objects even if unsubscribe handle is kept."""
    manager = ThemeManager(settings=temp_settings)
    widget = QWidget()
    qtbot.addWidget(widget)

    class Payload:
        pass

    payload = Payload()
    payload_ref = weakref.ref(payload)

    def callback(_theme, _p: object = payload) -> None:
        pass

    unsub = manager.register_widget(widget, callback)
    del callback
    del payload
    gc.collect()
    assert payload_ref() is not None  # Alive while subscribed

    unsub()
    gc.collect()
    assert payload_ref() is None  # Released even though 'unsub' is still in scope


def test_icon_cache_preserves_alpha_and_polish_restores_original_state(
    qapp: QApplication, qtbot: QtBot, temp_settings: QSettings
) -> None:
    """Icon cache must distinguish alpha values, and unpolish must restore preconfigured widget state."""
    from pathlib import Path

    from PySide6.QtCore import QMargins, Qt
    from PySide6.QtWidgets import QPushButton, QSpinBox

    from qthemer.utils import _get_colored_icon_path

    # 1. Alpha vs opaque colors produce distinct cache files and SVG opacity
    opaque_path = _get_colored_icon_path("check", "#ffff0000")
    translucent_path = _get_colored_icon_path("check", "#80ff0000")
    transparent_path = _get_colored_icon_path("check", "transparent")

    assert opaque_path != translucent_path
    assert opaque_path != transparent_path
    assert 'opacity="' in Path(translucent_path).read_text(encoding="utf-8")
    assert 'opacity="0"' in Path(transparent_path).read_text(encoding="utf-8")
