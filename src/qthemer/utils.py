import re
import tempfile
from pathlib import Path
from typing import Any

from PySide6.QtGui import QColor

from qthemer.theme import Theme

_ICONS_SRC_DIR = Path(__file__).parent / "resources" / "icons"
_ICONS_CACHE_DIR = Path(tempfile.gettempdir()) / "qthemer_icons"

# Matches ${icon:name:color_token} (groups 1, 2), ${var_name} (group 3), or $var_name (group 4)
_TOKEN_RE = re.compile(
    r"\$\{icon:([a-zA-Z0-9_-]+):([a-zA-Z_][a-zA-Z0-9_]*)\}"
    r"|\$\{([a-zA-Z_][a-zA-Z0-9_]*)\}"
    r"|\$([a-zA-Z_][a-zA-Z0-9_]*)"
)


def _get_colored_icon_path(icon_name: str, hex_color: str) -> str:
    """Return a cached POSIX file path for ``icon_name`` colored with ``hex_color``."""
    _ICONS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    qcolor = QColor(hex_color)
    rgb_hex = qcolor.name(QColor.NameFormat.HexRgb)  # Always lowercase '#rrggbb'

    if qcolor.alpha() < 255:
        clean_key = qcolor.name(QColor.NameFormat.HexArgb).lstrip("#")
    else:
        clean_key = rgb_hex.lstrip("#")

    target_path = _ICONS_CACHE_DIR / f"{icon_name}_{clean_key}.svg"

    if not target_path.exists():
        src_path = _ICONS_SRC_DIR / f"{icon_name}.svg"

        if not src_path.is_file():
            raise FileNotFoundError(f"SVG icon template not found: {src_path}")

        svg_text = src_path.read_text(encoding="utf-8").replace("currentColor", rgb_hex)

        if qcolor.alpha() < 255:
            svg_text = svg_text.replace(
                "<svg ", f'<svg opacity="{qcolor.alphaF():.4g}" ', 1
            )

        target_path.write_text(svg_text, encoding="utf-8")

    return target_path.as_posix()


def _flatten_dict(d, separator=".", prefix=""):
    result = {}
    for key, value in d.items():
        new_key = f"{prefix}{separator}{key}" if prefix else str(key)
        if isinstance(value, dict):
            result.update(_flatten_dict(value, separator=separator, prefix=new_key))
        else:
            result[new_key] = value
    return result


def _resolve_color(name: str, tokens: dict[str, Any], is_dark: bool) -> str:
    """Resolve a color token name to a string, handling _hover and _pressed."""
    if name in tokens:
        return str(tokens[name])
    if name.endswith("_hover"):
        base_key = name.removesuffix("_hover")
        if base_key in tokens:
            color = QColor(tokens[base_key])
            return color.lighter(118).name() if is_dark else color.darker(108).name()
    if name.endswith("_pressed"):
        base_key = name.removesuffix("_pressed")
        if base_key in tokens:
            color = QColor(tokens[base_key])
            return color.darker(120).name() if is_dark else color.darker(118).name()
    raise KeyError(f"Unknown QSS token: {name!r}")


def parse_stylesheet(stylesheet: str, theme: Theme) -> str:
    """Replace ``$group_field`` tokens in a QSS template with theme colors.

    Parameters
    ----------
    stylesheet : str
        QSS string containing token placeholders (e.g. ``"{background}"``).
    theme: Theme
        Theme containing color tokens to replace in the QSS.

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

    is_dark = theme.is_dark
    tokens = theme.tokens.model_dump()

    flat_tokens: dict = _flatten_dict(tokens, separator="_")
    flat_tokens.update(geometry_tokens)

    def _replace(match: re.Match[str]) -> str:
        icon_name = match.group(1)
        icon_color_token = match.group(2)
        var_name = match.group(3) or match.group(4)

        # Dynamic colored icon ($icon:name:color_token)
        if icon_name and icon_color_token:
            hex_color = _resolve_color(icon_color_token, flat_tokens, is_dark)
            return _get_colored_icon_path(icon_name, hex_color)

        # Regular variable
        if var_name:
            return _resolve_color(var_name, flat_tokens, is_dark)

        raise KeyError(f"Invalid match in QSS: {match.group(0)!r}")

    return _TOKEN_RE.sub(_replace, stylesheet)
