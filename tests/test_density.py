"""Unit tests for qthemer.density."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from qthemer import Density as ExportedDensity
from qthemer.density import Density, get_density_tokens


def _parse_px(value: str) -> int:
    """Parse a single pixel token string (e.g. '12px') into an integer."""
    assert value.endswith("px")
    return int(value.removesuffix("px"))


def test_density_enum_values_and_reexport() -> None:
    """Density enum should expose COMPACT, NORMAL, COMFORTABLE and be re-exported at top level."""
    assert ExportedDensity is Density
    assert list(Density) == [
        Density.COMPACT,
        Density.NORMAL,
        Density.COMFORTABLE,
    ]
    assert Density.COMPACT == "compact"
    assert Density.NORMAL == "normal"
    assert Density.COMFORTABLE == "comfortable"


def test_get_density_tokens_presets_scaling_and_spinbox_invariants() -> None:
    """get_density_tokens() should return consistent keys that scale monotonically and keep spinbox buttons non-overlapping."""
    default_tokens = get_density_tokens()
    normal_tokens = get_density_tokens(Density.NORMAL)
    compact_tokens = get_density_tokens("compact")
    comfortable_tokens = get_density_tokens("comfortable")

    assert default_tokens == normal_tokens
    assert set(compact_tokens) == set(normal_tokens) == set(comfortable_tokens)

    # Strictly increasing scaling across presets for single-pixel geometry metrics
    strictly_increasing_keys = (
        "geometry_border_radius",
        "geometry_border_radius_small",
        "geometry_padding_container",
        "geometry_row_height",
        "geometry_spacing_s",
        "geometry_spacing_m",
        "geometry_spacing_l",
        "geometry_icon_size_s",
        "geometry_icon_size_m",
        "geometry_scrollbar_width",
        "geometry_spin_button_height",
    )
    for key in strictly_increasing_keys:
        assert (
            _parse_px(compact_tokens[key])
            < _parse_px(normal_tokens[key])
            < _parse_px(comfortable_tokens[key])
        ), f"Expected {key} to increase strictly across densities"

    # Non-decreasing metrics that intentionally plateau between adjacent presets
    non_decreasing_keys = (
        "geometry_border_radius_xs",
        "geometry_control_min_height",
        "geometry_indicator_size",
        "geometry_indicator_radius",
        "geometry_scrollbar_min_length",
    )
    for key in non_decreasing_keys:
        c_val = _parse_px(compact_tokens[key])
        n_val = _parse_px(normal_tokens[key])
        f_val = _parse_px(comfortable_tokens[key])
        assert c_val <= n_val <= f_val and c_val < f_val, (
            f"Expected {key} to scale non-decreasingly across densities "
            f"(got {c_val}, {n_val}, {f_val})"
        )

    # Option A spinbox invariants: two buttons with top/bottom 2px inset fit inside (row_height + 2px border)
    # and the clamped chevron arrow always fits inside the button height.
    for density in Density:
        tokens = get_density_tokens(density)
        row_height = _parse_px(tokens["geometry_row_height"])
        spin_btn_height = _parse_px(tokens["geometry_spin_button_height"])
        spin_arrow_size = _parse_px(tokens["geometry_spin_arrow_size"])

        assert (2 + spin_btn_height + spin_btn_height + 2) <= (row_height + 2)
        assert spin_arrow_size < spin_btn_height

    # Specific Option A values verified for spinbox controls
    assert compact_tokens["geometry_spin_button_height"] == "9px"
    assert compact_tokens["geometry_spin_arrow_size"] == "8px"
    assert normal_tokens["geometry_spin_button_height"] == "11px"
    assert normal_tokens["geometry_spin_arrow_size"] == "10px"
    assert comfortable_tokens["geometry_spin_button_height"] == "13px"
    assert comfortable_tokens["geometry_spin_arrow_size"] == "10px"

    with pytest.raises(ValueError):
        get_density_tokens("extra_large")


def test_template_qss_geometry_tokens_match_density_tokens() -> None:
    """Every ${geometry_*} placeholder in template.qss should match the keys returned by get_density_tokens()."""
    template_path = (
        Path(__file__).resolve().parent.parent
        / "src"
        / "qthemer"
        / "resources"
        / "qss"
        / "template.qss"
    )
    raw_template = template_path.read_text(encoding="utf-8")
    template_geometry_keys = set(
        re.findall(r"\$\{?(geometry_[a-zA-Z0-9_]+)\}?", raw_template)
    )
    defined_geometry_keys = set(get_density_tokens(Density.NORMAL))

    assert template_geometry_keys == defined_geometry_keys
