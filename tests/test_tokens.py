"""Unit tests for qthemer.tokens and qthemer.builtins."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError
from PySide6.QtGui import QColor

from qthemer.builtins import (
    DARK_THEME,
    DARK_TOKENS,
    LIGHT_THEME,
    LIGHT_TOKENS,
    get_builtin_themes,
    get_system_theme,
)
from qthemer.tokens import ColorTokens, Theme


def test_builtin_tokens_are_valid_and_immutable() -> None:
    """Built-in token sets should instantiate cleanly and be frozen."""
    assert DARK_TOKENS.get("surface.background") == "#1e1e2e"
    assert DARK_TOKENS.get("surface.base") == "#181825"
    assert LIGHT_TOKENS.get("surface.background") == "#eff1f5"

    qcolor = DARK_TOKENS.get_qcolor("accent.primary")
    assert isinstance(qcolor, QColor)
    assert qcolor.isValid()

    with pytest.raises(ValidationError):
        DARK_TOKENS.surface = LIGHT_TOKENS.surface  # type: ignore[misc]


def test_token_lookup_errors() -> None:
    """Looking up unknown tokens, un-aliased bare names, or trace_colors via get() should raise KeyError."""
    with pytest.raises(KeyError):
        DARK_TOKENS.get("background")

    with pytest.raises(KeyError):
        DARK_TOKENS.get("accent")

    with pytest.raises(KeyError):
        DARK_TOKENS.get("nonexistent_token")

    with pytest.raises(KeyError):
        DARK_TOKENS.get("surface.nonexistent")

    with pytest.raises(KeyError):
        DARK_TOKENS.get("trace_colors")

    with pytest.raises(KeyError):
        DARK_TOKENS.get("plot.trace_colors")


def test_invalid_color_raises_validation_error() -> None:
    """Invalid hex strings or empty trace_colors should raise ValidationError."""
    raw = DARK_TOKENS.to_dict()
    raw["accent"]["primary"] = "not_a_valid_color_123"
    with pytest.raises(ValidationError):
        ColorTokens.from_dict(raw)

    raw_empty_traces = DARK_TOKENS.to_dict()
    raw_empty_traces["plot"]["trace_colors"] = []
    with pytest.raises(ValidationError):
        ColorTokens.from_dict(raw_empty_traces)


def test_tokens_dict_roundtrip_and_unknown_fields() -> None:
    """ColorTokens should round-trip through dict and reject unknown fields."""
    data = DARK_TOKENS.to_dict()
    assert isinstance(data["plot"]["trace_colors"], list)

    restored = ColorTokens.from_dict(data)
    assert restored == DARK_TOKENS
    assert isinstance(restored.trace_colors, tuple)

    data["extra_field"] = "#ffffff"
    with pytest.raises(ValidationError):
        ColorTokens.from_dict(data)


def test_smart_defaults_from_minimal_toml(tmp_path: Path) -> None:
    """Omitting [tokens.plot] and accent.hover in TOML should use smart defaults."""
    toml_content = """
name = "minimal_dark"
display_name = "Minimal Dark"
is_dark = true

[tokens.surface]
background = "#1e1e2e"
base = "#181825"
alt = "#313244"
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
    # Smart defaults populated from surface and text:
    assert loaded.tokens.plot.bg == "#181825"
    assert loaded.tokens.plot.fg == "#cdd6f4"
    assert loaded.tokens.plot.grid == "#313244"
    assert QColor.isValidColorName(loaded.tokens.accent.hover)


def test_theme_json_roundtrip(tmp_path: Path) -> None:
    """Theme should serialize to JSON and load back identically."""
    json_file = tmp_path / "custom_theme.json"
    payload = DARK_THEME.to_dict()
    payload["name"] = "custom_dark"
    payload["display_name"] = "Custom Dark"
    json_file.write_text(json.dumps(payload), encoding="utf-8")

    loaded = Theme.from_file(json_file)
    assert loaded.name == "custom_dark"
    assert loaded.display_name == "Custom Dark"
    assert loaded.is_dark is True
    assert loaded.tokens == DARK_TOKENS


def test_theme_validation_and_file_errors(tmp_path: Path) -> None:
    """Theme should validate empty names and missing/invalid files."""
    with pytest.raises(ValidationError):
        Theme(name="   ", display_name="Valid", is_dark=True, tokens=DARK_TOKENS)

    with pytest.raises(FileNotFoundError):
        Theme.from_file(tmp_path / "missing.toml")

    bad_ext = tmp_path / "theme.yaml"
    bad_ext.write_text("name: test", encoding="utf-8")
    with pytest.raises(ValueError, match="Unsupported theme file extension"):
        Theme.from_file(bad_ext)

    bad_json = tmp_path / "list.json"
    bad_json.write_text("[1, 2, 3]", encoding="utf-8")
    with pytest.raises(TypeError, match="Expected JSON object"):
        Theme.from_json_file(bad_json)


def test_builtin_themes_registry() -> None:
    """get_builtin_themes() should load all bundled TOML themes plus system."""
    themes = get_builtin_themes()
    expected = {
        "catppuccin_mocha",
        "catppuccin_latte",
        "dracula",
        "gruvbox_dark",
        "nord",
        "one_dark",
        "solarized_light",
        "tokyo_night",
        "system",
    }
    assert expected.issubset(set(themes.keys()))
    assert themes["catppuccin_mocha"] == DARK_THEME
    assert themes["catppuccin_latte"] == LIGHT_THEME
    assert themes["catppuccin_mocha"].palette["mauve"] == "#cba6f7"
    sys_theme = get_system_theme(default_dark=False)
    assert sys_theme.name == "system"


def test_token_lookup_rejects_dunder_and_non_fields() -> None:
    """ColorTokens.get() must reject dunder attributes and non-declared fields."""
    with pytest.raises(KeyError):
        DARK_TOKENS.get("surface.__module__")

    with pytest.raises(KeyError):
        DARK_TOKENS.get("__class__.__name__")


def test_theme_to_dict_palette_is_defensive_copy() -> None:
    """Mutating the palette returned by to_dict() must not alter the theme."""
    payload = DARK_THEME.to_dict()
    payload["palette"]["injected_key"] = "#ffffff"
    assert "injected_key" not in DARK_THEME.palette


def test_undefined_palette_ref_raises_validation_error() -> None:
    """Undefined $palette references should raise ValidationError whether palette is empty or not."""
    base = DARK_THEME.to_dict()
    base["tokens"]["surface"]["background"] = "$missing_color"

    # Non-empty palette
    with pytest.raises(ValidationError, match="Undefined palette reference"):
        Theme.from_dict(base)

    # Empty / omitted palette
    base["palette"] = {}
    with pytest.raises(ValidationError, match="Undefined palette reference"):
        Theme.from_dict(base)


def test_explicit_invalid_optional_fields_not_masked_by_defaults() -> None:
    """Explicitly passing empty/invalid border_focus or plot=None should fail validation."""
    raw = DARK_TOKENS.to_dict()
    raw["surface"]["border_focus"] = ""
    with pytest.raises(ValidationError):
        ColorTokens.from_dict(raw)

    raw2 = DARK_TOKENS.to_dict()
    raw2["plot"] = None
    with pytest.raises(ValidationError):
        ColorTokens.from_dict(raw2)


def test_theme_palette_is_immutable() -> None:
    """Mutating Theme.palette directly should raise TypeError."""
    with pytest.raises(TypeError):
        DARK_THEME.palette["mauve"] = "#000000"  # type: ignore[index]
