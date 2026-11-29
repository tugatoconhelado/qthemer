"""Unit tests for qthemer.icons and qthemer.style."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import QMargins, QSettings, Qt
from PySide6.QtWidgets import QApplication, QPushButton, QSpinBox, QStyle
from pytestqt.qtbot import QtBot

from qthemer import clear_icon_cache as exported_clear_icon_cache
from qthemer.icons import (
    STANDARD_ICON_MAP,
    clear_icon_cache,
    get_colored_icon_path,
)
from qthemer.manager import ThemeManager
from qthemer.style import ThemedProxyStyle
from qthemer.stylesheet import StyleMode
from qthemer.theme import DEFAULT_LIGHT_THEME


@pytest.fixture
def temp_settings(tmp_path: Path) -> QSettings:
    """Provide an isolated INI-backed QSettings instance in tmp_path."""
    return QSettings(str(tmp_path / "style_settings.ini"), QSettings.Format.IniFormat)


def test_get_colored_icon_path_tinting_and_cache(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """get_colored_icon_path() normalizes hex, tints SVGs, handles alpha, and caches."""
    monkeypatch.setattr("qthemer.icons._ICONS_CACHE_DIR", tmp_path / "icon_cache")

    # 1. Case-insensitive hex normalization and currentColor substitution
    path_upper = get_colored_icon_path("check", "#CBA6F7")
    path_lower = get_colored_icon_path("check", "#cba6f7")
    assert path_upper == path_lower
    assert path_lower.endswith("qthemer_check_cba6f7.svg")

    svg_file = Path(path_lower)
    assert svg_file.is_file()
    content = svg_file.read_text(encoding="utf-8")
    assert "#cba6f7" in content
    assert "currentColor" not in content
    assert "opacity=" not in content

    # 2. Disk cache hit does not re-read/re-write existing file
    sentinel = "<!-- cached sentinel -->"
    svg_file.write_text(content + sentinel, encoding="utf-8")
    cached_again = get_colored_icon_path("check", "#CBA6F7")
    assert Path(cached_again).read_text(encoding="utf-8").endswith(sentinel)

    # 3. Alpha channel and transparent colors use ARGB cache key and inject opacity
    opaque_path = get_colored_icon_path("check", "#ffff0000")
    translucent_path = get_colored_icon_path("check", "#80ff0000")
    transparent_path = get_colored_icon_path("check", "transparent")

    assert opaque_path != translucent_path
    assert opaque_path != transparent_path
    assert 'opacity="' in Path(translucent_path).read_text(encoding="utf-8")
    assert 'opacity="0"' in Path(transparent_path).read_text(encoding="utf-8")

    # 4. Missing template raises FileNotFoundError
    with pytest.raises(FileNotFoundError, match="SVG icon template not found"):
        get_colored_icon_path("nonexistent_icon_xyz", "#ffffff")


def test_get_colored_icon_path_external_path_and_clear_cache(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """External SVG Paths use hashed cache keys and clear_icon_cache() purges them."""
    assert exported_clear_icon_cache is clear_icon_cache

    cache_dir = tmp_path / "icon_cache"
    monkeypatch.setattr("qthemer.icons._ICONS_CACHE_DIR", cache_dir)

    # Empty / missing cache dir returns 0 safely
    assert clear_icon_cache() == 0

    svg_template = (
        '<svg viewBox="0 0 16 16"><path stroke="currentColor" d="M0 0h16"/></svg>'
    )
    dir_a = tmp_path / "set_a"
    dir_b = tmp_path / "set_b"
    dir_a.mkdir()
    dir_b.mkdir()
    icon_a = dir_a / "reload.svg"
    icon_b = dir_b / "reload.svg"
    icon_a.write_text(svg_template, encoding="utf-8")
    icon_b.write_text(svg_template.replace("M0 0h16", "M1 1h14"), encoding="utf-8")

    # Same stem in different directories must produce distinct hashed cache filenames
    cached_a = Path(get_colored_icon_path(icon_a, "#f38ba8"))
    cached_b = Path(get_colored_icon_path(icon_b, "#f38ba8"))
    assert cached_a != cached_b
    assert cached_a.name.startswith("reload_")
    assert cached_a.name.endswith("_f38ba8.svg")
    assert cached_b.name.startswith("reload_")
    assert cached_b.name.endswith("_f38ba8.svg")
    assert "#f38ba8" in cached_a.read_text(encoding="utf-8")
    assert "M1 1h14" in cached_b.read_text(encoding="utf-8")

    # Missing external Path raises FileNotFoundError
    with pytest.raises(FileNotFoundError, match="SVG icon template not found"):
        get_colored_icon_path(tmp_path / "missing_icon.svg", "#ffffff")

    # Non-SVG files in cache dir are untouched; cached SVGs are deleted and counted
    keep_file = cache_dir / "keep.txt"
    keep_file.write_text("keep", encoding="utf-8")
    deleted = clear_icon_cache()
    assert deleted == 2
    assert not cached_a.exists()
    assert not cached_b.exists()
    assert keep_file.exists()
    assert clear_icon_cache() == 0


def test_themed_proxy_style_standard_icon_and_local_override(
    qapp: QApplication,
    temp_settings: QSettings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ThemedProxyStyle.standardIcon() returns themed SVGs and supports set_theme()."""
    manager = ThemeManager(settings=temp_settings)
    proxy = ThemedProxyStyle(manager=manager)

    # Every standard Qt pixmap (except SP_CustomBase) is mapped and resolves cleanly
    expected_pixmaps = {
        getattr(QStyle.StandardPixmap, name)
        for name in dir(QStyle.StandardPixmap)
        if name.startswith("SP_") and name != "SP_CustomBase"
    }
    assert expected_pixmaps.issubset(STANDARD_ICON_MAP.keys())

    for sp in STANDARD_ICON_MAP:
        icon = proxy.standardIcon(sp)
        assert not icon.isNull()

    # Local theme override via set_theme()
    light_theme = manager.get_theme(DEFAULT_LIGHT_THEME)
    proxy.set_theme(light_theme)
    assert proxy._theme == light_theme
    assert not proxy.standardIcon(
        QStyle.StandardPixmap.SP_MessageBoxInformation
    ).isNull()

    proxy.set_theme(None)
    assert proxy._theme is None

    # Unmapped standard pixmap genuinely delegates to base Fusion style cleanly
    monkeypatch.delitem(STANDARD_ICON_MAP, QStyle.StandardPixmap.SP_DesktopIcon)
    unmapped_icon = proxy.standardIcon(QStyle.StandardPixmap.SP_DesktopIcon)
    assert not unmapped_icon.isNull()

    # Fallbacks when STANDARD_ICON_MAP entry has invalid color, missing file, or no id
    monkeypatch.setitem(
        STANDARD_ICON_MAP,
        QStyle.StandardPixmap.SP_MessageBoxInformation,
        {"id": "info", "color": "invalid.token"},
    )
    assert not proxy.standardIcon(
        QStyle.StandardPixmap.SP_MessageBoxInformation
    ).isNull()

    monkeypatch.setitem(
        STANDARD_ICON_MAP,
        QStyle.StandardPixmap.SP_MessageBoxInformation,
        {"id": "missing_svg_template_xyz"},
    )
    assert not proxy.standardIcon(
        QStyle.StandardPixmap.SP_MessageBoxInformation
    ).isNull()

    monkeypatch.setitem(
        STANDARD_ICON_MAP,
        QStyle.StandardPixmap.SP_MessageBoxInformation,
        {},
    )
    assert not proxy.standardIcon(
        QStyle.StandardPixmap.SP_MessageBoxInformation
    ).isNull()


def test_themed_proxy_style_polish_and_unpolish_spinbox_margins(
    qapp: QApplication, qtbot: QtBot, temp_settings: QSettings
) -> None:
    """ThemedProxyStyle.polish() adjusts null spinbox margins and restores them."""
    manager = ThemeManager(settings=temp_settings, style_mode=StyleMode.FULL)
    proxy = manager._proxy_style

    # 1. Spinbox with null margins gets 6px left margin in FULL mode and restores to 0
    spin_default = QSpinBox()
    qtbot.addWidget(spin_default)
    proxy.unpolish(spin_default)
    spin_default.lineEdit().setTextMargins(0, 0, 0, 0)
    spin_default.setProperty("_qthemer_spin_margins", None)

    assert spin_default.lineEdit().textMargins().isNull()
    proxy.polish(spin_default)
    assert spin_default.lineEdit().textMargins() == QMargins(6, 0, 0, 0)
    assert spin_default.property("_qthemer_spin_margins") is True

    proxy.unpolish(spin_default)
    assert spin_default.lineEdit().textMargins() == QMargins(0, 0, 0, 0)
    assert spin_default.property("_qthemer_spin_margins") is None

    # 2. Spinbox with non-null margins is preserved during polish() and unpolish()
    spin_custom = QSpinBox()
    qtbot.addWidget(spin_custom)
    proxy.unpolish(spin_custom)
    spin_custom.setProperty("_qthemer_spin_margins", None)
    custom_margins = QMargins(12, 3, 8, 3)
    spin_custom.lineEdit().setTextMargins(custom_margins)

    proxy.polish(spin_custom)
    assert spin_custom.lineEdit().textMargins() == custom_margins
    assert spin_custom.property("_qthemer_spin_margins") is None

    proxy.unpolish(spin_custom)
    assert spin_custom.lineEdit().textMargins() == custom_margins


def test_themed_proxy_style_polish_and_unpolish_button_focus_and_style_mode(
    qapp: QApplication, qtbot: QtBot, temp_settings: QSettings
) -> None:
    """ThemedProxyStyle.polish() adjusts StrongFocus buttons only in FULL mode."""
    manager = ThemeManager(settings=temp_settings, style_mode=StyleMode.FULL)
    proxy = manager._proxy_style

    btn = QPushButton("Action")
    qtbot.addWidget(btn)
    proxy.unpolish(btn)
    btn.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    btn.setProperty("_qthemer_tab_focus", None)

    proxy.polish(btn)
    assert btn.focusPolicy() == Qt.FocusPolicy.TabFocus
    assert btn.property("_qthemer_tab_focus") is True

    proxy.unpolish(btn)
    assert btn.focusPolicy() == Qt.FocusPolicy.StrongFocus
    assert btn.property("_qthemer_tab_focus") is None

    # Non-StrongFocus button is not modified
    btn_nofocus = QPushButton("NoFocus")
    qtbot.addWidget(btn_nofocus)
    proxy.unpolish(btn_nofocus)
    btn_nofocus.setProperty("_qthemer_tab_focus", None)
    btn_nofocus.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    proxy.polish(btn_nofocus)
    assert btn_nofocus.focusPolicy() == Qt.FocusPolicy.NoFocus
    assert btn_nofocus.property("_qthemer_tab_focus") is None

    # In StyleMode.FULL, toolbar extension and dock separator extents are widened
    assert proxy.pixelMetric(QStyle.PixelMetric.PM_ToolBarExtensionExtent) == 22
    assert proxy.pixelMetric(QStyle.PixelMetric.PM_DockWidgetSeparatorExtent) == 5
    assert proxy.pixelMetric(QStyle.PixelMetric.PM_TabCloseIndicatorWidth) == 12
    assert proxy.pixelMetric(QStyle.PixelMetric.PM_TabCloseIndicatorHeight) == 12

    # In StyleMode.MINIMAL, polish() leaves button focus and spinbox margins untouched
    manager.set_style_mode(StyleMode.MINIMAL)
    assert proxy.pixelMetric(QStyle.PixelMetric.PM_ToolBarExtensionExtent) < 22
    assert proxy.pixelMetric(
        QStyle.PixelMetric.PM_DockWidgetSeparatorExtent
    ) == proxy.baseStyle().pixelMetric(QStyle.PixelMetric.PM_DockWidgetSeparatorExtent)
    btn_min = QPushButton("Minimal")
    qtbot.addWidget(btn_min)
    btn_min.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    btn_min.setProperty("_qthemer_tab_focus", None)

    proxy.polish(btn_min)
    assert btn_min.focusPolicy() == Qt.FocusPolicy.StrongFocus
    assert btn_min.property("_qthemer_tab_focus") is None
