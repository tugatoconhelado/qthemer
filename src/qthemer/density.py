"""Density presets for widget spacing, padding, radii, and control sizing."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Density(StrEnum):
    """Enumeration of UI spacing and sizing density presets.

    The density preset controls the overall spacing, padding, and sizing of
    widgets and controls in the application. The ``COMPACT`` preset reduces
    spacing and padding for a denser layout, while the ``COMFORTABLE`` preset
    increases spacing and padding for a more relaxed layout. The ``NORMAL``
    preset provides a balanced layout suitable for most applications.
    """

    COMPACT = "compact"
    NORMAL = "normal"
    COMFORTABLE = "comfortable"


@dataclass(frozen=True, slots=True)
class _DensitySpec:
    """Internal numeric pixel specification for a density preset."""

    border_radius: int
    border_radius_small: int
    border_radius_xs: int

    padding_control_v: int
    padding_control_h: int
    padding_tight_v: int
    padding_tight_h: int
    padding_compact_v: int
    padding_compact_h: int
    padding_container: int

    control_min_height: int
    spacing_s: int
    spacing_m: int
    spacing_l: int

    indicator_size: int
    icon_size_s: int
    icon_size_m: int
    scrollbar_width: int
    scrollbar_min_length: int

    def to_qss_tokens(self) -> dict[str, str]:
        """Format pixel metrics and derived values as QSS template tokens."""
        row_height = self.control_min_height + (2 * self.padding_control_v)
        indicator_radius = (self.indicator_size + 2) // 2
        spin_btn_height = (row_height - 4) // 2
        spin_arrow_size = min(10, spin_btn_height - 1)
        return {
            "geometry_border_radius": f"{self.border_radius}px",
            "geometry_border_radius_small": f"{self.border_radius_small}px",
            "geometry_border_radius_xs": f"{self.border_radius_xs}px",
            "geometry_padding_loose": f"{self.padding_control_v}px {self.padding_control_h}px",
            "geometry_padding_loose_vertical": f"{self.padding_control_h}px {self.padding_control_v}px",
            "geometry_padding_tight": f"{self.padding_tight_v}px {self.padding_tight_h}px",
            "geometry_padding_compact": f"{self.padding_compact_v}px {self.padding_compact_h}px",
            "geometry_padding_container": f"{self.padding_container}px",
            "geometry_control_min_height": f"{self.control_min_height}px",
            "geometry_row_height": f"{row_height}px",
            "geometry_spacing_s": f"{self.spacing_s}px",
            "geometry_spacing_m": f"{self.spacing_m}px",
            "geometry_spacing_l": f"{self.spacing_l}px",
            "geometry_indicator_size": f"{self.indicator_size}px",
            "geometry_indicator_radius": f"{indicator_radius}px",
            "geometry_icon_size_s": f"{self.icon_size_s}px",
            "geometry_icon_size_m": f"{self.icon_size_m}px",
            "geometry_scrollbar_width": f"{self.scrollbar_width}px",
            "geometry_scrollbar_min_length": f"{self.scrollbar_min_length}px",
            "geometry_spin_button_height": f"{spin_btn_height}px",
            "geometry_spin_arrow_size": f"{spin_arrow_size}px",
        }


_DENSITY_PRESETS: dict[Density, _DensitySpec] = {
    Density.COMPACT: _DensitySpec(
        border_radius=6,
        border_radius_small=3,
        border_radius_xs=2,
        padding_control_v=3,
        padding_control_h=10,
        padding_tight_v=4,
        padding_tight_h=6,
        padding_compact_v=2,
        padding_compact_h=6,
        padding_container=2,
        control_min_height=16,  # row_height = 22px
        spacing_s=2,
        spacing_m=6,
        spacing_l=10,
        indicator_size=12,  # indicator_radius = 7px
        icon_size_s=10,
        icon_size_m=14,
        scrollbar_width=8,
        scrollbar_min_length=20,
    ),
    Density.NORMAL: _DensitySpec(
        border_radius=8,
        border_radius_small=4,
        border_radius_xs=3,
        padding_control_v=5,
        padding_control_h=14,
        padding_tight_v=6,
        padding_tight_h=8,
        padding_compact_v=4,
        padding_compact_h=8,
        padding_container=4,
        control_min_height=18,  # row_height = 28px
        spacing_s=4,
        spacing_m=8,
        spacing_l=12,
        indicator_size=14,  # indicator_radius = 8px
        icon_size_s=12,
        icon_size_m=16,
        scrollbar_width=10,
        scrollbar_min_length=24,
    ),
    Density.COMFORTABLE: _DensitySpec(
        border_radius=10,
        border_radius_small=5,
        border_radius_xs=4,
        padding_control_v=7,
        padding_control_h=18,
        padding_tight_v=8,
        padding_tight_h=10,
        padding_compact_v=6,
        padding_compact_h=10,
        padding_container=6,
        control_min_height=20,  # row_height = 34px
        spacing_s=6,
        spacing_m=10,
        spacing_l=16,
        indicator_size=16,  # indicator_radius = 9px
        icon_size_s=14,
        icon_size_m=18,
        scrollbar_width=12,
        scrollbar_min_length=28,
    ),
}


def get_density_tokens(density: Density | str = Density.NORMAL) -> dict[str, str]:
    """Return the QSS geometry token mapping for a given density preset."""
    resolved = Density(density)
    return _DENSITY_PRESETS[resolved].to_qss_tokens()
