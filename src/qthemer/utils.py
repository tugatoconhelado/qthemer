from pathlib import Path


def _flatten_dict(d, separator=".", prefix=""):
    result = {}
    for key, value in d.items():
        new_key = f"{prefix}{separator}{key}" if prefix else str(key)
        if isinstance(value, dict):
            result.update(_flatten_dict(value, separator=separator, prefix=new_key))
        else:
            result[new_key] = value
    return result


import re

from PySide6.QtGui import QColor

# Matches both ${var_name} and $var_name
_TOKEN_RE = re.compile(r"\$\{([a-zA-Z_][a-zA-Z0-9_]*)\}|\$([a-zA-Z_][a-zA-Z0-9_]*)")


def _apply_modifier(hex_color: str, modifier: str | None, *, is_dark: bool) -> str:
    """Apply an optional hover/pressed/lighter/darker modifier to a hex color."""
    if modifier is None or not QColor.isValidColorName(hex_color):
        return hex_color
    color = QColor(hex_color)
    if modifier == "hover":
        return color.lighter(118).name() if is_dark else color.darker(108).name()
    if modifier == "pressed":
        return color.darker(120).name() if is_dark else color.darker(118).name()
    if modifier.startswith("lighter_"):
        pct = int(modifier.split("_")[1])
        return color.lighter(100 + pct).name()
    if modifier.startswith("darker_"):
        pct = int(modifier.split("_")[1])
        return color.darker(100 + pct).name()
    return hex_color


def parse_stylesheet(stylesheet: str, is_dark: bool, tokens) -> str:
    """Replace ``$group_field`` tokens in a QSS template with theme colors.

    Parameters
    ----------
    stylesheet : str
        QSS string containing token placeholders (e.g. ``"{background}"``).

    Returns
    -------
    str
        QSS string with tokens replaced by actual color values.
    """
    geometry_tokens = {
        "geometry_border_radius": "8px",
        "geometry_border_radius_small": "4px",
        "geometry_padding_loose": "5px 14px",
        "geometry_padding_tight": "6px 8px",
        "geometry_margin_top": "10px",
        "geometry_margin_bottom": "10px",
        "geometry_margin_left": "2px",
        "geometry_margin_right": "2px",
        "font_size_xs": "11px",  # Status bar, tiny badges, axis/unit hints
        "font_size_s": "12px",  # Subheadings, muted helper text, table headers
        "font_size_m": "13px",  # Default for everything (buttons, inputs, labels, tables)
        "font_size_l": "15px",  # QGroupBox titles, section headers
        "font_size_xl": "18px",  # Top-level dialog or panel titles
        "font_size_xxl": "24px",  # Big live sensor readouts (e.g. "532.04 nm", "12.4 mW")
        "icons_dir": (Path(__file__).parent / "resources" / "icons").as_posix(),
    }

    tokens: dict = _flatten_dict(tokens, separator="_")
    tokens.update(geometry_tokens)

    def _replace(match: re.Match[str]) -> str:
        name = match.group(1) or match.group(2)

        # Normal token (e.g. "surface_base" or "accent_primary")
        if name in tokens:
            return str(tokens[name])

        # Ends with "_hover" (e.g. "accent_primary_hover")
        if name.endswith("_hover"):
            base_key = name.removesuffix("_hover")
            if base_key in tokens:
                color = QColor(tokens[base_key])
                return (
                    color.lighter(118).name() if is_dark else color.darker(108).name()
                )

        # Ends with "_pressed" (e.g. "accent_primary_pressed")
        if name.endswith("_pressed"):
            base_key = name.removesuffix("_pressed")
            if base_key in tokens:
                color = QColor(tokens[base_key])
                return color.darker(120).name() if is_dark else color.darker(118).name()

        # Unknown variable -> fail fast with a clear error message!
        raise KeyError(f"Unknown QSS token: {name!r}")

    return _TOKEN_RE.sub(_replace, stylesheet)
