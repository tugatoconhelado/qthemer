"""Unit tests for qthemer.manager.ThemeManager."""

from __future__ import annotations

import gc
import json
import weakref
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtCore import QEvent, QSettings, Qt
from PySide6.QtGui import QAction, QIcon, QPalette, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QDialogButtonBox,
    QDockWidget,
    QMainWindow,
    QPushButton,
    QStyle,
    QTreeView,
    QWidget,
)
from pytestqt.qtbot import QtBot

from qthemer.density import Density, get_density_tokens
from qthemer.manager import ThemeManager
from qthemer.style import ThemedProxyStyle
from qthemer.stylesheet import StyleMode, build_minimal_stylesheet
from qthemer.theme import DEFAULT_DARK_THEME, DEFAULT_LIGHT_THEME, Theme


@pytest.fixture
def temp_settings(tmp_path: Path) -> QSettings:
    """Provide an isolated INI-backed QSettings instance in tmp_path."""
    ini_path = tmp_path / "test_settings.ini"
    return QSettings(str(ini_path), QSettings.Format.IniFormat)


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


def test_manager_initialization_modes_and_unconditional_proxy_style(
    qapp: QApplication,
    temp_settings: QSettings,
    dark_theme: Theme,
) -> None:
    """ThemeManager handles apply_on_init, style_mode, and installs proxy style."""
    # 1. apply_on_init=False skips stylesheet on init but installs ThemedProxyStyle
    qapp.setStyleSheet("")
    manager_no_apply = ThemeManager(
        settings=temp_settings,
        apply_on_init=False,
        style_mode=StyleMode.FULL,
    )
    assert manager_no_apply.theme.name == DEFAULT_DARK_THEME
    assert manager_no_apply.stylesheet == ""
    assert qapp.styleSheet() == ""
    assert isinstance(qapp.style(), ThemedProxyStyle)
    assert qapp.style() is manager_no_apply._proxy_style

    # 2. apply_on_init=True with StyleMode.FULL
    manager_full = ThemeManager(
        settings=temp_settings,
        apply_on_init=True,
        style_mode=StyleMode.FULL,
    )
    assert manager_full.style_mode == StyleMode.FULL
    assert manager_full.theme.is_dark is True
    assert dark_theme.tokens.accent.primary in manager_full.stylesheet
    assert qapp.styleSheet() == manager_full.stylesheet
    assert isinstance(manager_full._proxy_style, ThemedProxyStyle)

    # 3. apply_on_init=True with StyleMode.MINIMAL (passed as string)
    manager_minimal = ThemeManager(
        settings=temp_settings,
        apply_on_init=True,
        style_mode="minimal",
    )
    assert manager_minimal.style_mode == StyleMode.MINIMAL
    assert manager_minimal.stylesheet == build_minimal_stylesheet(dark_theme.tokens)
    assert qapp.styleSheet() == manager_minimal.stylesheet
    assert isinstance(manager_minimal._proxy_style, ThemedProxyStyle)

    # 4. apply_on_init=True with StyleMode.PALETTE
    manager_palette = ThemeManager(
        settings=temp_settings,
        apply_on_init=True,
        style_mode=StyleMode.PALETTE,
    )
    assert manager_palette.style_mode == StyleMode.PALETTE
    assert manager_palette.stylesheet == ""
    assert qapp.styleSheet() == ""
    assert (
        qapp.palette().color(QPalette.ColorRole.Window).name()
        == dark_theme.tokens.surface.window
    )
    assert isinstance(qapp.style(), ThemedProxyStyle)
    assert qapp.style() is manager_palette._proxy_style

    # 5. Passing custom themes list at initialization
    init_custom = {
        "name": "startup_custom",
        "display_name": "Startup Custom",
        "is_dark": True,
        "tokens": dark_theme.to_dict()["tokens"],
    }
    manager_with_themes = ThemeManager(
        initial_theme="startup_custom",
        themes=[init_custom],
        settings=temp_settings,
        apply_on_init=False,
    )
    assert manager_with_themes.theme.name == "startup_custom"

    # 6. Available themes and validation errors
    assert {DEFAULT_DARK_THEME, DEFAULT_LIGHT_THEME, "system"}.issubset(
        set(manager_full.available_themes)
    )
    with pytest.raises(KeyError):
        ThemeManager(initial_theme="nonexistent", settings=temp_settings)
    with pytest.raises(KeyError):
        ThemeManager(dark_theme="nonexistent", settings=temp_settings)
    with pytest.raises(KeyError):
        ThemeManager(light_theme="nonexistent", settings=temp_settings)
    with pytest.raises(KeyError):
        ThemeManager(dark_theme="system", settings=temp_settings)
    with pytest.raises(KeyError):
        ThemeManager(light_theme="system", settings=temp_settings)
    with pytest.raises(KeyError):
        manager_full.get_theme("nonexistent")
    with pytest.raises(KeyError):
        manager_full.set_theme("nonexistent")


def test_set_theme_updates_qapp_and_rolls_back_on_compile_failure(
    qapp: QApplication,
    qtbot: QtBot,
    temp_settings: QSettings,
    dark_theme: Theme,
    light_theme: Theme,
) -> None:
    """set_theme() updates QApplication, emits signal, and rolls back on error."""
    manager = ThemeManager(settings=temp_settings)

    with qtbot.waitSignal(manager.theme_changed, timeout=1000) as blocker:
        changed = manager.set_theme(DEFAULT_LIGHT_THEME)

    assert changed is True
    assert blocker.args == [DEFAULT_LIGHT_THEME]
    assert manager.theme.name == DEFAULT_LIGHT_THEME
    assert (
        qapp.palette().color(QPalette.ColorRole.Window).name()
        == light_theme.tokens.surface.window
    )
    assert light_theme.tokens.accent.primary in qapp.styleSheet()

    # Setting already active theme without force=True returns False
    assert manager.set_theme(DEFAULT_LIGHT_THEME) is False
    assert manager.set_theme(DEFAULT_LIGHT_THEME, force=True) is True

    # force must be keyword-only
    with pytest.raises(TypeError):
        manager.set_theme(DEFAULT_DARK_THEME, True)  # type: ignore[misc]

    # Candidate theme validation: if stylesheet compilation fails, state is rolled back
    previous_qss = qapp.styleSheet()
    previous_window_color = qapp.palette().color(QPalette.ColorRole.Window).name()
    manager._stylesheet_builder.qss = "QWidget { color: $nonexistent_token_xyz; }"

    with pytest.raises(KeyError, match="Unknown QSS token"):
        manager.set_theme(DEFAULT_DARK_THEME)

    # Active theme, palette, and stylesheet remain on DEFAULT_LIGHT_THEME
    assert manager.theme.name == DEFAULT_LIGHT_THEME
    assert qapp.styleSheet() == previous_qss
    assert (
        qapp.palette().color(QPalette.ColorRole.Window).name() == previous_window_color
    )


def test_set_style_mode_switches_and_emits_signal(
    qapp: QApplication,
    qtbot: QtBot,
    temp_settings: QSettings,
    dark_theme: Theme,
) -> None:
    """set_style_mode() updates styling, emits theme_changed, and rolls back on fail."""
    manager = ThemeManager(settings=temp_settings, style_mode=StyleMode.FULL)

    # Switch to MINIMAL
    with qtbot.waitSignal(manager.theme_changed, timeout=1000) as blocker:
        result = manager.set_style_mode(StyleMode.MINIMAL)

    assert result is True
    assert blocker.args == [DEFAULT_DARK_THEME]
    assert manager.style_mode == StyleMode.MINIMAL
    assert qapp.styleSheet() == build_minimal_stylesheet(dark_theme.tokens)

    # Calling with same mode is a no-op returning False
    assert manager.set_style_mode("minimal") is False

    # Switch to PALETTE
    with qtbot.waitSignal(manager.theme_changed, timeout=1000):
        assert manager.set_style_mode(StyleMode.PALETTE) is True
    assert manager.style_mode == StyleMode.PALETTE
    assert qapp.styleSheet() == ""

    # Rollback to PALETTE if switching to FULL fails due to invalid custom QSS
    manager._stylesheet_builder.qss = "QWidget { color: $bad_token_xyz; }"
    with pytest.raises(KeyError, match="Unknown QSS token"):
        manager.set_style_mode(StyleMode.FULL)
    assert manager.style_mode == StyleMode.PALETTE

    # Invalid mode raises ValueError
    with pytest.raises(ValueError):
        manager.set_style_mode("invalid_mode")


def test_set_density_switches_emits_signal_and_rolls_back(
    qapp: QApplication,
    qtbot: QtBot,
    temp_settings: QSettings,
) -> None:
    """Density init and set_density() update QSS, emit signal, and roll back on fail."""
    compact_tokens = get_density_tokens(Density.COMPACT)
    comfortable_tokens = get_density_tokens(Density.COMFORTABLE)

    manager = ThemeManager(settings=temp_settings, density="compact")
    assert manager.density == Density.COMPACT
    assert f"padding: {compact_tokens['geometry_padding_loose']};" in manager.stylesheet
    assert (
        f"height: {compact_tokens['geometry_spin_button_height']};" in qapp.styleSheet()
    )

    # Invalid init density raises ValueError
    with pytest.raises(ValueError):
        ThemeManager(settings=temp_settings, density="invalid_density")

    # Setting active density is a no-op returning False
    assert manager.set_density(Density.COMPACT) is False

    # Switch to COMFORTABLE via string
    with qtbot.waitSignal(manager.theme_changed, timeout=1000) as blocker:
        changed = manager.set_density("comfortable")

    assert changed is True
    assert blocker.args == [DEFAULT_DARK_THEME]
    assert manager.density == Density.COMFORTABLE
    assert (
        f"padding: {comfortable_tokens['geometry_padding_loose']};" in qapp.styleSheet()
    )
    assert (
        f"height: {comfortable_tokens['geometry_spin_button_height']};"
        in qapp.styleSheet()
    )

    # Invalid density raises ValueError without changing current density
    with pytest.raises(ValueError):
        manager.set_density("invalid_density")
    assert manager.density == Density.COMFORTABLE

    # Rollback to COMFORTABLE if stylesheet compilation fails during set_density()
    previous_qss = qapp.styleSheet()
    manager._stylesheet_builder.qss = "QWidget { color: $bad_token_xyz; }"
    with pytest.raises(KeyError, match="Unknown QSS token"):
        manager.set_density(Density.NORMAL)
    assert manager.density == Density.COMFORTABLE
    assert qapp.styleSheet() == previous_qss


def test_register_theme_sources_and_rollback_on_failure(
    qapp: QApplication,
    qtbot: QtBot,
    tmp_path: Path,
    temp_settings: QSettings,
    dark_theme: Theme,
    light_theme: Theme,
) -> None:
    """register_theme() accepts dict, Theme, .json, .toml and rolls back on failure."""
    manager = ThemeManager(settings=temp_settings)

    # 1. From dictionary
    custom_dict: dict[str, Any] = {
        "name": "custom_dict_theme",
        "display_name": "Custom Dict Theme",
        "is_dark": True,
        "tokens": dark_theme.to_dict()["tokens"],
    }
    reg_dict = manager.register_theme(custom_dict, overwrite=False)
    assert reg_dict.name == "custom_dict_theme"
    assert "custom_dict_theme" in manager.available_themes

    with pytest.raises(ValueError, match="already registered"):
        manager.register_theme(custom_dict, overwrite=False)

    # 2. From Theme object
    theme_obj = Theme.from_dict(
        {
            **custom_dict,
            "name": "custom_obj_theme",
            "display_name": "Custom Obj Theme",
        }
    )
    reg_obj = manager.register_theme(theme_obj)
    assert reg_obj == theme_obj
    assert "custom_obj_theme" in manager.available_themes

    # 3. From .json file path
    json_path = tmp_path / "custom_json.json"
    json_dict = {
        **custom_dict,
        "name": "custom_json",
        "display_name": "Custom JSON",
    }
    json_path.write_text(json.dumps(json_dict), encoding="utf-8")
    reg_json = manager.register_theme(json_path)
    assert reg_json.name == "custom_json"
    assert "custom_json" in manager.available_themes

    # 4. From .toml file path
    toml_src = (
        Path(__file__).resolve().parent.parent
        / "src"
        / "qthemer"
        / "resources"
        / "themes"
        / "nord.toml"
    )
    toml_copy = tmp_path / "custom_toml.toml"
    toml_copy.write_text(
        toml_src.read_text(encoding="utf-8").replace(
            'name = "nord"', 'name = "custom_toml"'
        ),
        encoding="utf-8",
    )
    reg_toml = manager.register_theme(str(toml_copy))
    assert reg_toml.name == "custom_toml"
    assert "custom_toml" in manager.available_themes

    # 5. Rejects reserved 'system' name and unsupported types
    with pytest.raises(ValueError, match="reserved"):
        manager.register_theme({**custom_dict, "name": "system"})
    with pytest.raises(TypeError, match="Unsupported theme type"):
        manager.register_theme(12345)  # type: ignore[arg-type]

    # 6. Replacing active theme updates QApplication and emits theme_changed
    updated_active = {
        "name": DEFAULT_DARK_THEME,
        "display_name": "Updated Mocha",
        "is_dark": False,
        "tokens": light_theme.to_dict()["tokens"],
    }
    with qtbot.waitSignal(manager.theme_changed, timeout=1000) as blocker:
        manager.register_theme(updated_active, overwrite=True)

    assert blocker.args == [DEFAULT_DARK_THEME]
    assert manager.theme.display_name == "Updated Mocha"
    assert (
        qapp.palette().color(QPalette.ColorRole.Window).name()
        == light_theme.tokens.surface.window
    )

    # 7. State rollback when replacing active theme fails to compile stylesheet
    manager._stylesheet_builder.qss = "QWidget { color: $broken_token_xyz; }"
    failing_replacement = {
        "name": DEFAULT_DARK_THEME,
        "display_name": "Should Roll Back",
        "is_dark": True,
        "tokens": dark_theme.to_dict()["tokens"],
    }
    with pytest.raises(KeyError, match="Unknown QSS token"):
        manager.register_theme(failing_replacement, overwrite=True)

    # Registry entry and active theme must remain "Updated Mocha"
    assert manager.get_theme(DEFAULT_DARK_THEME).display_name == "Updated Mocha"
    assert manager.theme.display_name == "Updated Mocha"


def test_bind_and_unbind_icon_weakref_and_refresh(
    qapp: QApplication,
    qtbot: QtBot,
    temp_settings: QSettings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """bind_icon() and unbind_icon() track targets weakly and refresh on apply."""
    manager = ThemeManager(settings=temp_settings)

    button = QPushButton("Play")
    qtbot.addWidget(button)
    action = QAction("Stop")

    manager.bind_icon(button, QStyle.StandardPixmap.SP_MediaPlay)
    manager.bind_icon(action, QStyle.StandardPixmap.SP_MediaStop)

    assert button in manager._bound_icons
    assert action in manager._bound_icons
    assert not button.icon().isNull()
    assert not action.icon().isNull()

    # Spy on setIcon calls during theme switch
    set_icon_calls: list[str] = []
    orig_button_set_icon = button.setIcon
    monkeypatch.setattr(
        button,
        "setIcon",
        lambda icon: (
            set_icon_calls.append("button"),
            orig_button_set_icon(icon),
        ),
    )

    manager.set_theme(DEFAULT_LIGHT_THEME)
    assert "button" in set_icon_calls

    # unbind_icon stops tracking and is idempotent
    manager.unbind_icon(button)
    manager.unbind_icon(button)
    assert button not in manager._bound_icons

    set_icon_calls.clear()
    manager.set_theme(DEFAULT_DARK_THEME)
    assert set_icon_calls == []

    # WeakKeyDictionary automatically removes garbage-collected targets
    ephemeral_action = QAction("Ephemeral")
    action_ref = weakref.ref(ephemeral_action)
    manager.bind_icon(ephemeral_action, QStyle.StandardPixmap.SP_MessageBoxInformation)
    assert len(manager._bound_icons) == 2  # action + ephemeral_action

    del ephemeral_action
    gc.collect()
    assert action_ref() is None
    assert len(manager._bound_icons) == 1

    # C++ deleted object raising RuntimeError during icon refresh is dropped safely
    def raise_runtime_error(_icon: Any) -> None:
        raise RuntimeError("Internal C++ object already deleted")

    monkeypatch.setattr(action, "setIcon", raise_runtime_error)
    manager.set_theme(DEFAULT_LIGHT_THEME)
    assert action not in manager._bound_icons


def test_get_icon_and_bind_icon_sources(
    qapp: QApplication,
    qtbot: QtBot,
    tmp_path: Path,
    temp_settings: QSettings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """get_icon() and bind_icon() support all IconSource forms and factories."""
    monkeypatch.setattr("qthemer.icons._ICONS_CACHE_DIR", tmp_path / "icon_cache")

    manager = ThemeManager(settings=temp_settings)

    custom_svg = tmp_path / "custom_sensor.svg"
    custom_svg.write_text(
        '<svg viewBox="0 0 16 16">'
        '<circle cx="8" cy="8" r="6" fill="currentColor"/></svg>',
        encoding="utf-8",
    )

    dark_pix = QPixmap(8, 8)
    dark_pix.fill(Qt.GlobalColor.black)
    light_pix = QPixmap(8, 8)
    light_pix.fill(Qt.GlobalColor.white)
    dark_icon = QIcon(dark_pix)
    light_icon = QIcon(light_pix)

    # 1. get_icon() across all supported IconSource forms
    assert not manager.get_icon(QStyle.StandardPixmap.SP_MediaPlay).isNull()
    assert not manager.get_icon("sun", color="accent.primary").isNull()
    assert not manager.get_icon(custom_svg, color="status.error").isNull()
    assert manager.get_icon((dark_icon, light_icon)) is dark_icon

    factory_seen: list[str] = []

    def icon_factory(theme: Theme) -> QIcon:
        factory_seen.append(theme.name)
        return dark_icon if theme.is_dark else light_icon

    assert manager.get_icon(icon_factory) is dark_icon
    assert factory_seen == [DEFAULT_DARK_THEME]

    # 2. bind_icon() with bundled name, Path, dark/light kwargs, and callable factory
    btn_bundled = QPushButton("Bundled")
    btn_path = QPushButton("External")
    btn_pair = QPushButton("Pair")
    btn_factory = QPushButton("Factory")
    for w in (btn_bundled, btn_path, btn_pair, btn_factory):
        qtbot.addWidget(w)

    manager.bind_icon(btn_bundled, "palette", color="accent.primary")
    manager.bind_icon(btn_path, custom_svg, color="status.error")
    manager.bind_icon(btn_pair, dark=dark_icon, light=light_icon)
    manager.bind_icon(btn_factory, icon_factory)

    assert not btn_bundled.icon().isNull()
    assert not btn_path.icon().isNull()
    assert btn_pair.icon().cacheKey() == dark_icon.cacheKey()
    assert btn_factory.icon().cacheKey() == dark_icon.cacheKey()
    assert factory_seen == [DEFAULT_DARK_THEME, DEFAULT_DARK_THEME]

    # Switching to light theme updates all bound icon sources
    manager.set_theme(DEFAULT_LIGHT_THEME)
    assert btn_pair.icon().cacheKey() == light_icon.cacheKey()
    assert btn_factory.icon().cacheKey() == light_icon.cacheKey()
    assert factory_seen[-1] == DEFAULT_LIGHT_THEME
    assert manager.get_icon((dark_icon, light_icon)) is light_icon

    # 3. Validation & fallback for invalid specs
    with pytest.raises(
        ValueError,
        match="Must provide either 'source' or both 'dark' and 'light'",
    ):
        manager.bind_icon(btn_bundled)
    with pytest.raises(
        ValueError,
        match="Must provide either 'source' or both 'dark' and 'light'",
    ):
        manager.bind_icon(btn_bundled, dark=dark_icon)

    assert manager._resolve_icon(object()).isNull()


def test_event_filter_dynamic_property_repolish_and_treeview_layout(
    qapp: QApplication,
    qtbot: QtBot,
    temp_settings: QSettings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """eventFilter() repolishes widgets on DynamicPropertyChange with re-entry guard."""
    manager = ThemeManager(settings=temp_settings)
    btn = QPushButton("Danger")
    qtbot.addWidget(btn)

    events_seen: list[tuple[str, bool]] = []
    style = btn.style()
    orig_unpolish = style.unpolish
    orig_polish = style.polish

    def spy_unpolish(target: Any) -> None:
        if target is btn:
            events_seen.append(("unpolish", manager._repolishing))
        orig_unpolish(target)

    def spy_polish(target: Any) -> None:
        if target is btn:
            events_seen.append(("polish", manager._repolishing))
        orig_polish(target)

    monkeypatch.setattr(style, "unpolish", spy_unpolish)
    monkeypatch.setattr(style, "polish", spy_polish)

    # Changing a user dynamic property triggers unpolish + polish with guard active
    btn.setProperty("variant", "danger")
    assert ("unpolish", True) in events_seen
    assert ("polish", True) in events_seen
    assert manager._repolishing is False

    # Internal _qthemer_* properties are ignored and do not trigger repolish
    events_seen.clear()
    btn.setProperty("_qthemer_custom_internal", True)
    assert events_seen == []

    # QEvent.Type.Show on a QTreeView triggers doItemsLayout()
    tree = QTreeView()
    qtbot.addWidget(tree)
    layout_called = False

    def spy_do_items_layout() -> None:
        nonlocal layout_called
        layout_called = True

    monkeypatch.setattr(tree, "doItemsLayout", spy_do_items_layout)
    manager.eventFilter(tree, QEvent(QEvent.Type.Show))
    assert layout_called is True


def test_toggle_dark_light(qapp: QApplication, temp_settings: QSettings) -> None:
    """toggle_dark_light() alternates between configured dark and light themes."""
    manager = ThemeManager(
        initial_theme="dracula",
        dark_theme="dracula",
        light_theme="solarized_light",
        settings=temp_settings,
    )

    assert manager.toggle_dark_light() == "solarized_light"
    assert manager.theme.name == "solarized_light"

    assert manager.toggle_dark_light() == "dracula"
    assert manager.theme.name == "dracula"


def test_detect_system_dark_mode_and_os_scheme_change(
    qapp: QApplication,
    qtbot: QtBot,
    temp_settings: QSettings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """detect_system_dark_mode() queries colorScheme() and tracks OS scheme changes."""
    hints = qapp.styleHints()

    monkeypatch.setattr(hints, "colorScheme", lambda: Qt.ColorScheme.Dark)
    assert ThemeManager.detect_system_dark_mode(default=False) is True

    monkeypatch.setattr(hints, "colorScheme", lambda: Qt.ColorScheme.Light)
    assert ThemeManager.detect_system_dark_mode(default=True) is False

    monkeypatch.setattr(hints, "colorScheme", lambda: Qt.ColorScheme.Unknown)
    assert ThemeManager.detect_system_dark_mode(default=True) is True
    assert ThemeManager.detect_system_dark_mode(default=False) is False

    # When active theme is "system", OS scheme change updates theme and emits signal
    monkeypatch.setattr(hints, "colorScheme", lambda: Qt.ColorScheme.Dark)
    manager = ThemeManager(
        initial_theme="system",
        dark_theme="dracula",
        light_theme="solarized_light",
        settings=temp_settings,
    )
    assert manager.theme.name == "system"
    assert manager.theme.is_dark is True

    monkeypatch.setattr(hints, "colorScheme", lambda: Qt.ColorScheme.Light)
    with qtbot.waitSignal(manager.theme_changed, timeout=1000) as blocker:
        manager._on_system_color_scheme_changed()

    assert blocker.args == ["system"]
    assert manager.theme.is_dark is False
    assert manager.theme.tokens == manager.get_theme("solarized_light").tokens

    # Switching away/back to "system", plus OS change while another theme is active
    manager.set_theme("dracula")
    monkeypatch.setattr(hints, "colorScheme", lambda: Qt.ColorScheme.Dark)
    manager._on_system_color_scheme_changed()
    assert manager.get_theme("system").is_dark is True
    assert manager.set_theme("system") is True

    # Fallback when no QGuiApplication is running
    monkeypatch.setattr("qthemer.manager.QGuiApplication.instance", lambda: None)
    assert ThemeManager.detect_system_dark_mode(default=False) is False
    monkeypatch.setattr("qthemer.manager.QApplication.instance", lambda: None)
    with pytest.raises(TypeError, match="No QGuiApplication instance found"):
        ThemeManager(settings=temp_settings)


def test_save_and_restore_state_via_qsettings(
    qapp: QApplication, temp_settings: QSettings
) -> None:
    """save_state() and restore_state() persist and recover selection via QSettings."""
    manager1 = ThemeManager(settings=temp_settings)
    manager1.set_theme(DEFAULT_LIGHT_THEME)

    manager2 = ThemeManager(settings=temp_settings, apply_on_init=False)
    restored = manager2.restore_state()
    assert restored == DEFAULT_LIGHT_THEME
    assert manager2.theme.name == DEFAULT_LIGHT_THEME

    # Unrecognized saved theme falls back to default_theme
    temp_settings.setValue("theme/active_theme", "deleted_theme")
    fallback = manager2.restore_state(default_theme="nord")
    assert fallback == "nord"
    assert manager2.theme.name == "nord"

    # Invalid default_theme raises KeyError
    with pytest.raises(KeyError, match="Default theme"):
        manager2.restore_state(default_theme="nonexistent_fallback")


def test_apply_theme_to_widget_and_set_stylesheet(
    qapp: QApplication,
    qtbot: QtBot,
    temp_settings: QSettings,
    dark_theme: Theme,
    light_theme: Theme,
) -> None:
    """apply_theme_to_widget() isolates styling; set_stylesheet() overrides/resets."""
    manager = ThemeManager(settings=temp_settings)
    widget = QWidget()
    _child = QWidget(widget)
    qtbot.addWidget(widget)

    manager.apply_theme_to_widget(widget, DEFAULT_LIGHT_THEME)
    gc.collect()

    assert (
        widget.palette().color(QPalette.ColorRole.Window).name()
        == light_theme.tokens.surface.window
    )
    first_style = widget.findChild(
        ThemedProxyStyle, options=Qt.FindChildOption.FindDirectChildrenOnly
    )
    assert isinstance(first_style, ThemedProxyStyle)
    assert first_style._theme == light_theme

    # Second call reuses the same widget-owned ThemedProxyStyle instance
    manager.apply_theme_to_widget(widget, DEFAULT_DARK_THEME)
    assert (
        widget.findChild(
            ThemedProxyStyle, options=Qt.FindChildOption.FindDirectChildrenOnly
        )
        is first_style
    )
    assert first_style._theme == dark_theme

    # set_stylesheet() applies custom template and rolls back on invalid QSS
    builtin_qss = qapp.styleSheet()
    manager.set_stylesheet("QPushButton { color: $accent_primary; }")
    assert (
        qapp.styleSheet()
        == f"QPushButton {{ color: {dark_theme.tokens.accent.primary}; }}"
    )

    with pytest.raises(KeyError, match="Unknown QSS token"):
        manager.set_stylesheet("QWidget { color: $nonexistent_token_xyz; }")
    assert (
        qapp.styleSheet()
        == f"QPushButton {{ color: {dark_theme.tokens.accent.primary}; }}"
    )

    # Reset back to built-in template
    manager.set_stylesheet(None)
    assert qapp.styleSheet() == builtin_qss


def test_manager_init_with_existing_widgets_and_validation_error(
    qapp: QApplication,
    qtbot: QtBot,
    temp_settings: QSettings,
) -> None:
    """ThemeManager initializes cleanly with live widgets and preserves style on err."""
    qapp.setStyleSheet("")
    win = QMainWindow()
    dock = QDockWidget("Panel", win)
    buttons = QDialogButtonBox(
        QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
        win,
    )
    dock.setWidget(buttons)
    win.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, dock)
    qtbot.addWidget(win)
    win.show()
    qtbot.waitExposed(win)

    # Initializing ThemeManager while dock/dialog-button widgets exist must not raise
    manager = ThemeManager(settings=temp_settings, apply_on_init=False)
    assert manager.theme.name == DEFAULT_DARK_THEME
    assert qapp.style() is manager._proxy_style

    # A failed ThemeManager construction must not replace QApplication's active style
    style_before = qapp.style()
    with pytest.raises(KeyError):
        ThemeManager(initial_theme="nonexistent", settings=temp_settings)
    assert qapp.style() is style_before
