"""Unit tests for qthemer.tokens and qthemer.theme."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError
from PySide6.QtGui import QColor

from qthemer.theme import DEFAULT_DARK_THEME, DEFAULT_LIGHT_THEME, Theme
from qthemer.tokens import DEFAULT_TRACE_COLORS, ColorTokens, PlotTokens


@pytest.fixture(scope="module")
def builtin_themes() -> dict[str, Theme]:
    """Load all bundled built-in themes once per module."""
    return Theme.get_builtin_themes()


@pytest.fixture(scope="module")
def dark_theme(builtin_themes: dict[str, Theme]) -> Theme:
    """Return the default bundled dark theme (catppuccin_mocha)."""
    return builtin_themes[DEFAULT_DARK_THEME]


@pytest.fixture(scope="module")
def light_theme(builtin_themes: dict[str, Theme]) -> Theme:
    """Return the default bundled light theme (catppuccin_latte)."""
    return builtin_themes[DEFAULT_LIGHT_THEME]


def test_get_builtin_themes_loads_all_bundled_themes(
    builtin_themes: dict[str, Theme],
) -> None:
    """Theme.get_builtin_themes() should load all bundled TOML themes."""
    expected = {
        "catppuccin_mocha",
        "catppuccin_latte",
        "dracula",
        "gruvbox_dark",
        "nord",
        "one_dark",
        "solarized_light",
        "tokyo_night",
    }
    assert expected.issubset(set(builtin_themes.keys()))
    assert builtin_themes[DEFAULT_DARK_THEME].is_dark is True
    assert builtin_themes[DEFAULT_LIGHT_THEME].is_dark is False
    assert builtin_themes["catppuccin_mocha"].palette["mauve"] == "#cba6f7"


def test_builtin_tokens_are_valid_and_immutable(
    dark_theme: Theme, light_theme: Theme
) -> None:
    """Built-in token sets should instantiate cleanly and be frozen."""
    dark_tokens = dark_theme.tokens
    light_tokens = light_theme.tokens

    assert dark_tokens.get("surface.window") == "#1e1e2e"
    assert dark_tokens.get("surface.inset") == "#181825"
    assert light_tokens.get("surface.window") == "#eff1f5"

    with pytest.raises(ValidationError):
        dark_tokens.surface = light_tokens.surface  # type: ignore[misc]

    with pytest.raises(ValidationError):
        dark_theme.name = "mutated"  # type: ignore[misc]


def test_dotted_token_and_palette_lookups(dark_theme: Theme) -> None:
    """ColorTokens.get(), Theme.get_color(), and get_qcolor() resolve tokens/palette."""
    tokens = dark_theme.tokens

    # Dotted token lookups via ColorTokens.get()
    assert tokens.get("surface.window") == "#1e1e2e"
    assert tokens.get("text.primary") == "#cdd6f4"
    assert tokens.get("accent.primary") == "#cba6f7"
    assert tokens.get("status.error") == "#f38ba8"
    assert tokens.get("plot.background") == "#181825"

    # Theme.get_color() resolves both semantic tokens and raw palette entries
    assert dark_theme.get_color("surface.window") == "#1e1e2e"
    assert dark_theme.get_color("status.critical") == dark_theme.tokens.status.critical
    assert dark_theme.get_color("mauve") == "#cba6f7"

    # Theme.get_qcolor() returns valid QColor instances
    qcolor_token = dark_theme.get_qcolor("accent.primary")
    assert isinstance(qcolor_token, QColor)
    assert qcolor_token.isValid()
    assert qcolor_token.name() == dark_theme.tokens.accent.primary

    qcolor_palette = dark_theme.get_qcolor("mauve")
    assert isinstance(qcolor_palette, QColor)
    assert qcolor_palette.name() == "#cba6f7"

    # Theme.get_trace_color() and get_trace_qcolor() wrap modulo trace palette length
    n_traces = len(dark_theme.tokens.plot.trace_colors)
    assert dark_theme.get_trace_color(0) == dark_theme.tokens.plot.trace_colors[0]
    assert (
        dark_theme.get_trace_color(n_traces + 2)
        == dark_theme.tokens.plot.trace_colors[2]
    )
    trace_qcolor = dark_theme.get_trace_qcolor(1)
    assert isinstance(trace_qcolor, QColor)
    assert trace_qcolor.isValid()
    assert trace_qcolor.name() == dark_theme.tokens.plot.trace_colors[1]


def test_token_lookup_errors(dark_theme: Theme) -> None:
    """Unknown tokens, bare names, dunders, or non-string fields raise KeyError."""
    tokens = dark_theme.tokens

    for invalid_key in (
        "window",
        "accent",
        "nonexistent_token",
        "surface.nonexistent",
        "trace_colors",
        "plot.trace_colors",
        "surface.__module__",
        "__class__.__name__",
    ):
        with pytest.raises(KeyError):
            tokens.get(invalid_key)

    with pytest.raises(KeyError, match="Unknown token or palette color"):
        dark_theme.get_color("nonexistent_token_or_palette")

    with pytest.raises(KeyError, match="Unknown token or palette color"):
        dark_theme.get_qcolor("nonexistent_token_or_palette")


def test_default_fallbacks_for_status_plot_and_surface() -> None:
    """Omitting optional status, plot, and border_focus populates defaults."""
    minimal_data = {
        "surface": {
            "window": "#1e1e2e",
            "inset": "#181825",
            "control": "#313244",
            "border": "#45475a",
        },
        "text": {
            "primary": "#cdd6f4",
            "muted": "#a6adc8",
            "disabled": "#6c7086",
        },
        "accent": {
            "primary": "#89b4fa",
            "text": "#11111b",
            "selection": "#45475a",
        },
        "status": {
            "success": "#a6e3a1",
            "warning": "#f9e2af",
            "error": "#f38ba8",
        },
    }
    tokens = ColorTokens.model_validate(minimal_data)

    # Surface default
    assert tokens.surface.border_focus == "#45475a"

    # Status fallbacks
    assert tokens.status.trace == "#6c7086"  # text.disabled
    assert tokens.status.debug == "#a6adc8"  # text.muted
    assert tokens.status.info == "#89b4fa"  # accent.primary
    assert tokens.status.critical == "#f38ba8"  # status.error

    # Plot fallbacks
    assert tokens.plot.background == "#181825"  # surface.inset
    assert tokens.plot.foreground == "#cdd6f4"  # text.primary
    assert tokens.plot.grid == "#313244"  # surface.control
    assert tokens.plot.axis == "#a6adc8"  # text.muted
    assert tokens.plot.trace_colors == DEFAULT_TRACE_COLORS
    assert tokens.trace_colors == DEFAULT_TRACE_COLORS
    assert tokens.plot.trace_color(0) == DEFAULT_TRACE_COLORS[0]
    assert (
        tokens.plot.trace_color(len(DEFAULT_TRACE_COLORS) + 1)
        == DEFAULT_TRACE_COLORS[1]
    )


def test_smart_defaults_from_minimal_toml(tmp_path: Path) -> None:
    """Minimal TOML without [tokens.plot] or optional status fields uses defaults."""
    toml_content = """
name = "minimal_dark"
display_name = "Minimal Dark"
is_dark = true

[tokens.surface]
window = "#1e1e2e"
inset = "#181825"
control = "#313244"
border = "#45475a"

[tokens.text]
primary = "#cdd6f4"
muted = "#a6adc8"
disabled = "#6c7086"

[tokens.accent]
primary = "#89b4fa"
text = "#11111b"
selection = "#45475a"

[tokens.status]
success = "#a6e3a1"
warning = "#f9e2af"
error = "#f38ba8"
"""
    toml_file = tmp_path / "minimal.toml"
    toml_file.write_text(toml_content.strip(), encoding="utf-8")

    loaded = Theme.from_file(toml_file)
    assert loaded.name == "minimal_dark"
    assert loaded.tokens.plot.background == "#181825"
    assert loaded.tokens.plot.foreground == "#cdd6f4"
    assert loaded.tokens.plot.grid == "#313244"
    assert loaded.tokens.plot.axis == "#a6adc8"
    assert loaded.tokens.status.trace == "#6c7086"
    assert loaded.tokens.status.debug == "#a6adc8"
    assert loaded.tokens.status.info == "#89b4fa"
    assert loaded.tokens.status.critical == "#f38ba8"


def test_theme_serialization_and_deserialization(
    tmp_path: Path, dark_theme: Theme
) -> None:
    """Theme should round-trip through to_dict/from_dict and JSON/TOML files."""
    # Dict round-trip
    payload = dark_theme.to_dict()
    assert isinstance(payload["tokens"]["plot"]["trace_colors"], list)
    restored_from_dict = Theme.from_dict(payload)
    assert restored_from_dict == dark_theme
    assert isinstance(restored_from_dict.tokens.trace_colors, tuple)

    # Mutating to_dict() output does not mutate original Theme
    payload["palette"]["injected_key"] = "#ffffff"
    assert "injected_key" not in dark_theme.palette

    # JSON file round-trip
    json_file = tmp_path / "custom_theme.json"
    json_payload = dark_theme.to_dict()
    json_payload["name"] = "custom_dark"
    json_payload["display_name"] = "Custom Dark"
    json_file.write_text(json.dumps(json_payload), encoding="utf-8")

    loaded_json = Theme.from_file(json_file)
    assert loaded_json.name == "custom_dark"
    assert loaded_json.display_name == "Custom Dark"
    assert loaded_json.is_dark is True
    assert loaded_json.tokens == dark_theme.tokens


def test_palette_reference_resolution_and_errors(dark_theme: Theme) -> None:
    """Theme.from_dict() resolves $palette refs and fails on undefined references."""
    base = dark_theme.to_dict()
    base["palette"] = {"brand_bg": "#121314", "brand_trace": "#abcdef"}
    base["tokens"]["surface"]["window"] = "$brand_bg"
    base["tokens"]["plot"]["trace_colors"] = ["$brand_trace", "#112233"]

    resolved = Theme.from_dict(base)
    assert resolved.tokens.surface.window == "#121314"
    assert resolved.tokens.plot.trace_colors == ("#abcdef", "#112233")

    # Undefined reference with non-empty palette
    base["tokens"]["surface"]["window"] = "$missing_color"
    with pytest.raises(ValidationError, match="Undefined palette reference"):
        Theme.from_dict(base)

    # Undefined reference with empty palette
    base["palette"] = {}
    with pytest.raises(ValidationError, match="Undefined palette reference"):
        Theme.from_dict(base)


def test_invalid_color_and_unknown_fields_raise_validation_error(
    dark_theme: Theme,
) -> None:
    """Invalid colors, empty trace_colors, or extra fields raise ValidationError."""
    raw = dark_theme.to_dict()["tokens"]
    raw["accent"]["primary"] = "not_a_valid_color_123"
    with pytest.raises(ValidationError):
        ColorTokens.model_validate(raw)

    raw_empty_traces = dark_theme.to_dict()["tokens"]
    raw_empty_traces["plot"]["trace_colors"] = []
    with pytest.raises(ValidationError):
        ColorTokens.model_validate(raw_empty_traces)

    raw_extra = dark_theme.to_dict()["tokens"]
    raw_extra["extra_field"] = "#ffffff"
    with pytest.raises(ValidationError):
        ColorTokens.model_validate(raw_extra)

    raw_extra_accent = dark_theme.to_dict()["tokens"]
    raw_extra_accent["accent"]["hover"] = "#ffffff"
    with pytest.raises(ValidationError):
        ColorTokens.model_validate(raw_extra_accent)

    # Explicitly invalid optional fields should not be masked by defaults
    raw_bad_focus = dark_theme.to_dict()["tokens"]
    raw_bad_focus["surface"]["border_focus"] = ""
    with pytest.raises(ValidationError):
        ColorTokens.model_validate(raw_bad_focus)

    raw_bad_axis = dark_theme.to_dict()["tokens"]
    raw_bad_axis["plot"]["axis"] = ""
    with pytest.raises(ValidationError):
        ColorTokens.model_validate(raw_bad_axis)

    standalone_plot = PlotTokens(
        background="#111111", foreground="#eeeeee", grid="#222222"
    )
    assert standalone_plot.axis == "#eeeeee"

    raw_null_plot = dark_theme.to_dict()["tokens"]
    raw_null_plot["plot"] = None
    with pytest.raises(ValidationError):
        ColorTokens.model_validate(raw_null_plot)


def test_theme_validation_and_file_errors(tmp_path: Path, dark_theme: Theme) -> None:
    """Theme should validate empty names and missing or unsupported files."""
    with pytest.raises(ValidationError):
        Theme(
            name="   ",
            display_name="Valid",
            is_dark=True,
            tokens=dark_theme.tokens,
        )

    with pytest.raises(FileNotFoundError):
        Theme.from_file(tmp_path / "missing.toml")

    bad_ext = tmp_path / "theme.yaml"
    bad_ext.write_text("name: test", encoding="utf-8")
    with pytest.raises(ValueError, match="Unsupported theme file extension"):
        Theme.from_file(bad_ext)
