"""Unit tests for qthemer.palette and qthemer.stylesheet."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtGui import QColor, QPalette

from qthemer.density import Density, get_density_tokens
from qthemer.palette import build_palette
from qthemer.stylesheet import (
    StyleMode,
    StyleSheetBuilder,
    build_minimal_stylesheet,
    parse_stylesheet,
)
from qthemer.theme import DEFAULT_DARK_THEME, DEFAULT_LIGHT_THEME, Theme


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


def test_build_palette_active_and_inactive_roles(dark_theme: Theme) -> None:
    """build_palette() maps ColorTokens to expected Active and Inactive roles."""
    tokens = dark_theme.tokens
    palette = build_palette(tokens)

    assert palette.color(
        QPalette.ColorGroup.Active, QPalette.ColorRole.Window
    ) == QColor(tokens.surface.window)
    assert palette.color(
        QPalette.ColorGroup.Active, QPalette.ColorRole.WindowText
    ) == QColor(tokens.text.primary)
    assert palette.color(QPalette.ColorGroup.Active, QPalette.ColorRole.Base) == QColor(
        tokens.surface.inset
    )
    assert palette.color(
        QPalette.ColorGroup.Active, QPalette.ColorRole.AlternateBase
    ) == QColor(tokens.surface.control)
    assert palette.color(
        QPalette.ColorGroup.Active, QPalette.ColorRole.ToolTipBase
    ) == QColor(tokens.surface.control)
    assert palette.color(
        QPalette.ColorGroup.Active, QPalette.ColorRole.ToolTipText
    ) == QColor(tokens.text.primary)
    assert palette.color(
        QPalette.ColorGroup.Active, QPalette.ColorRole.PlaceholderText
    ) == QColor(tokens.text.muted)
    assert palette.color(QPalette.ColorGroup.Active, QPalette.ColorRole.Text) == QColor(
        tokens.text.primary
    )
    assert palette.color(
        QPalette.ColorGroup.Active, QPalette.ColorRole.Button
    ) == QColor(tokens.surface.control)
    assert palette.color(
        QPalette.ColorGroup.Active, QPalette.ColorRole.ButtonText
    ) == QColor(tokens.text.primary)
    assert palette.color(
        QPalette.ColorGroup.Active, QPalette.ColorRole.BrightText
    ) == QColor(tokens.status.error)
    assert palette.color(QPalette.ColorGroup.Active, QPalette.ColorRole.Link) == QColor(
        tokens.accent.primary
    )
    assert palette.color(
        QPalette.ColorGroup.Active, QPalette.ColorRole.Accent
    ) == QColor(tokens.accent.primary)
    assert palette.color(
        QPalette.ColorGroup.Active, QPalette.ColorRole.Highlight
    ) == QColor(tokens.accent.primary)
    assert palette.color(
        QPalette.ColorGroup.Active, QPalette.ColorRole.HighlightedText
    ) == QColor(tokens.accent.text)
    assert palette.color(
        QPalette.ColorGroup.Inactive, QPalette.ColorRole.Highlight
    ) == QColor(tokens.accent.selection)
    assert palette.color(
        QPalette.ColorGroup.Inactive, QPalette.ColorRole.HighlightedText
    ) == QColor(tokens.text.primary)
    assert palette.color(QPalette.ColorGroup.Active, QPalette.ColorRole.Mid) == QColor(
        tokens.surface.border
    )


def test_build_palette_disabled_group(light_theme: Theme) -> None:
    """Disabled color group should use text.disabled and surface.window tokens."""
    tokens = light_theme.tokens
    palette = build_palette(tokens)

    assert palette.color(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText
    ) == QColor(tokens.text.disabled)
    assert palette.color(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text
    ) == QColor(tokens.text.disabled)
    assert palette.color(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText
    ) == QColor(tokens.text.disabled)
    assert palette.color(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.Base
    ) == QColor(tokens.surface.window)
    assert palette.color(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.Button
    ) == QColor(tokens.surface.window)
    assert palette.color(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.Highlight
    ) == QColor(tokens.surface.control)
    assert palette.color(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.HighlightedText
    ) == QColor(tokens.text.disabled)


def test_build_minimal_stylesheet_targets_workbench_chrome(
    dark_theme: Theme, light_theme: Theme
) -> None:
    """build_minimal_stylesheet() styles workbench chrome without basic controls."""
    qss_dark = build_minimal_stylesheet(dark_theme.tokens)
    qss_light = build_minimal_stylesheet(light_theme.tokens)

    for selector in (
        "QDockWidget::title",
        "QTabBar::tab:selected",
        "QScrollBar::handle:vertical",
        "QSplitter::handle:hover",
        "QToolTip",
        "QGroupBox",
        "QHeaderView::section",
        "QProgressBar::chunk",
        "QMenuBar",
        "QMenu::item:selected",
        'QLabel[variant="heading"]',
        'QLabel[variant="muted"]',
    ):
        assert selector in qss_dark

    assert dark_theme.tokens.accent.primary in qss_dark
    assert dark_theme.tokens.surface.control in qss_dark
    assert light_theme.tokens.accent.primary in qss_light
    assert qss_dark != qss_light

    # Minimal stylesheet leaves native buttons and line edits untouched
    assert "QPushButton" not in qss_dark
    assert "QLineEdit" not in qss_dark


def test_parse_stylesheet_interpolates_vars_modifiers_and_icons(
    dark_theme: Theme, light_theme: Theme
) -> None:
    """parse_stylesheet() interpolates tokens, pseudo-modifiers, and icons."""
    template = (
        "QWidget { "
        "background: $surface_window; "
        "color: ${text_primary}; "
        "border-radius: ${geometry_border_radius}; "
        "font-size: $font_size_m; "
        "border-color: $surface_control_hover; "
        "outline-color: ${surface_control_pressed}; "
        "image: url(${icon:check:accent_text}); "
        "}"
    )

    parsed_dark = parse_stylesheet(template, dark_theme)
    assert dark_theme.tokens.surface.window in parsed_dark
    assert dark_theme.tokens.text.primary in parsed_dark
    normal_radius = get_density_tokens(Density.NORMAL)["geometry_border_radius"]
    assert f"border-radius: {normal_radius};" in parsed_dark
    assert "font-size: 13px;" in parsed_dark

    # Dark theme _hover lightens by 118%, _pressed darkens by 120%
    expected_dark_hover = QColor(dark_theme.tokens.surface.control).lighter(118).name()
    expected_dark_pressed = QColor(dark_theme.tokens.surface.control).darker(120).name()
    assert expected_dark_hover in parsed_dark
    assert expected_dark_pressed in parsed_dark

    # Icon placeholder resolves to a real cached SVG file on disk
    expected_icon_suffix = (
        f"qthemer_check_{QColor(dark_theme.tokens.accent.text).name().lstrip('#')}.svg"
    )
    assert expected_icon_suffix in parsed_dark

    # Light theme _hover darkens by 108%, _pressed darkens by 118%
    parsed_light = parse_stylesheet(template, light_theme)
    expected_light_hover = QColor(light_theme.tokens.surface.control).darker(108).name()
    expected_light_pressed = (
        QColor(light_theme.tokens.surface.control).darker(118).name()
    )
    assert expected_light_hover in parsed_light
    assert expected_light_pressed in parsed_light

    # Unknown token raises KeyError
    with pytest.raises(KeyError, match="Unknown QSS token"):
        parse_stylesheet("QWidget { color: $unknown_token_xyz; }", dark_theme)

    with pytest.raises(KeyError, match="Unknown QSS token"):
        parse_stylesheet(
            "QWidget { image: url(${icon:check:unknown_color_xyz}); }",
            dark_theme,
        )


def test_stylesheet_builder_across_style_modes(
    dark_theme: Theme, light_theme: Theme
) -> None:
    """StyleSheetBuilder.build() should respect StyleMode.FULL, MINIMAL, and PALETTE."""
    builder_full = StyleSheetBuilder(StyleMode.FULL)
    full_qss = builder_full.build(dark_theme)
    assert "QPushButton" in full_qss
    assert "QLineEdit" in full_qss
    assert dark_theme.tokens.surface.inset in full_qss
    assert "$" not in full_qss  # All placeholders resolved

    # Custom QSS override in FULL mode
    builder_full.qss = "QPushButton { color: $accent_primary; }"
    assert (
        builder_full.build(light_theme)
        == f"QPushButton {{ color: {light_theme.tokens.accent.primary}; }}"
    )
    # Resetting custom QSS to None restores built-in template
    builder_full.qss = None
    assert "QComboBox" in builder_full.build(dark_theme)

    # MINIMAL mode
    builder_min = StyleSheetBuilder(StyleMode.MINIMAL)
    min_qss = builder_min.build(dark_theme)
    assert min_qss == build_minimal_stylesheet(dark_theme.tokens)

    # PALETTE mode
    builder_pal = StyleSheetBuilder(StyleMode.PALETTE)
    assert builder_pal.build(dark_theme) == ""

    # Invalid mode raises ValueError
    with pytest.raises(ValueError):
        StyleSheetBuilder("invalid_mode")


def test_template_qss_contains_composite_widget_lineedit_reset_rules(
    dark_theme: Theme,
) -> None:
    """template.qss must reset inner QLineEdit rules on spinboxes and comboboxes."""
    template_path = (
        Path(__file__).resolve().parent.parent
        / "src"
        / "qthemer"
        / "resources"
        / "qss"
        / "template.qss"
    )
    raw_template = template_path.read_text(encoding="utf-8")

    assert "QAbstractSpinBox QLineEdit" in raw_template
    assert "QComboBox QLineEdit" in raw_template

    builder = StyleSheetBuilder(StyleMode.FULL)
    compiled_qss = builder.build(dark_theme)
    assert "QAbstractSpinBox QLineEdit," in compiled_qss
    assert "QComboBox QLineEdit {" in compiled_qss
    assert "background-color: transparent;" in compiled_qss


@pytest.mark.parametrize("density", list(Density))
def test_stylesheet_builder_and_parse_respect_density_presets(
    dark_theme: Theme, density: Density
) -> None:
    """parse_stylesheet() and StyleSheetBuilder apply every Density preset cleanly."""
    expected_tokens = get_density_tokens(density)
    snippet = (
        "QPushButton { "
        "border-radius: ${geometry_border_radius}; "
        "padding: ${geometry_padding_loose}; "
        "min-height: ${geometry_control_min_height}; "
        "}"
    )

    parsed_snippet = parse_stylesheet(snippet, dark_theme, density=density.value)
    assert (
        f"border-radius: {expected_tokens['geometry_border_radius']};" in parsed_snippet
    )
    assert f"padding: {expected_tokens['geometry_padding_loose']};" in parsed_snippet
    assert (
        f"min-height: {expected_tokens['geometry_control_min_height']};"
        in parsed_snippet
    )

    builder = StyleSheetBuilder(StyleMode.FULL, density=density)
    full_qss = builder.build(dark_theme)
    assert "$" not in full_qss
    assert f"border-radius: {expected_tokens['geometry_border_radius']};" in full_qss
    assert f"height: {expected_tokens['geometry_spin_button_height']};" in full_qss
    assert f"min-height: {expected_tokens['geometry_row_height']};" in full_qss
    assert "QToolBar:top {" in full_qss
    assert "QToolBar:left {" in full_qss
    assert "QToolBar::handle:horizontal {" in full_qss
    assert "QToolButton#qt_toolbar_ext_button {" in full_qss
    assert "qthemer_grip_vertical_" in full_qss
    assert "qthemer_handle_pill_vertical_" in full_qss
    assert "qthemer_handle_pill_horizontal_" in full_qss
    assert (
        f"qproperty-iconSize: {expected_tokens['geometry_icon_size_s']} "
        f"{expected_tokens['geometry_icon_size_s']};" in full_qss
    )


def test_stylesheet_density_rejects_invalid_preset(dark_theme: Theme) -> None:
    """Invalid density names raise ValueError in parse_stylesheet and builder."""
    with pytest.raises(ValueError):
        parse_stylesheet(
            "QWidget { padding: ${geometry_padding_container}; }",
            dark_theme,
            density="invalid",
        )

    with pytest.raises(ValueError):
        StyleSheetBuilder(StyleMode.FULL, density="invalid")


@pytest.mark.parametrize("density", list(Density))
def test_template_qss_dock_widget_is_flush_without_child_selector(
    dark_theme: Theme, density: Density
) -> None:
    """QDockWidget::title stays flush with no QDockWidget > QWidget selector."""
    builder = StyleSheetBuilder(StyleMode.FULL, density=density)
    compiled_qss = builder.build(dark_theme)

    assert "QDockWidget > QWidget" not in compiled_qss
    assert "QDockWidget::title {" in compiled_qss

    title_block = compiled_qss.split("QDockWidget::title {", 1)[1].split("}", 1)[0]
    assert "margin-left" not in title_block
    assert "margin-right" not in title_block


@pytest.mark.parametrize("density", list(Density))
def test_template_qss_styles_exact_qframe_shapes_and_shadows(
    dark_theme: Theme, density: Density
) -> None:
    """QFrame container shapes use exact .QFrame selectors across all densities."""
    builder = StyleSheetBuilder(StyleMode.FULL, density=density)
    compiled_qss = builder.build(dark_theme)
    assert "$" not in compiled_qss

    for shape_val in ("0", "1", "2", "3", "6"):
        assert f'.QFrame[frameShape="{shape_val}"]' in compiled_qss
        # Guard against bare QFrame[frameShape=...] leaking onto subclasses
        assert f' QFrame[frameShape="{shape_val}"]' not in compiled_qss
        assert f'\nQFrame[frameShape="{shape_val}"]' not in compiled_qss

    for shape_val in ("1", "2", "3", "6"):
        assert f'.QFrame[frameShape="{shape_val}"][frameShadow="32"]' in compiled_qss
        assert f'.QFrame[frameShape="{shape_val}"][frameShadow="48"]' in compiled_qss


@pytest.mark.parametrize("density", list(Density))
def test_template_qss_narrows_container_and_toolbox_selectors(
    dark_theme: Theme, density: Density
) -> None:
    """Container and QToolBox rules must use exact/child selectors to avoid leaks."""
    builder = StyleSheetBuilder(StyleMode.FULL, density=density)
    compiled_qss = builder.build(dark_theme)

    assert "QScrollArea > QWidget > .QWidget {" in compiled_qss
    assert "QScrollArea > QWidget > QWidget" not in compiled_qss

    assert "QMdiSubWindow > .QWidget {" in compiled_qss
    assert "QMdiSubWindow > QWidget" not in compiled_qss

    assert "QToolBox > QScrollArea > QWidget > .QWidget {" in compiled_qss
    assert "QToolBox > QScrollArea > QWidget > QWidget" not in compiled_qss

    assert "QToolBox > QAbstractButton {" in compiled_qss
    assert "QToolBox QAbstractButton" not in compiled_qss
