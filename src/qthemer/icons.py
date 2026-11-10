"""SVG icon recoloring and standard Qt pixmap mapping.

Provides utilities to generate and cache recolored SVG icons at runtime by
substituting SVG fill colors, alongside a mapping between Qt standard pixmaps
and themed SVG templates.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

from PySide6.QtGui import QColor
from PySide6.QtWidgets import QStyle

_ICONS_SRC_DIR = Path(__file__).parent / "resources" / "icons"
_ICONS_CACHE_DIR = Path(tempfile.gettempdir()) / "qthemer_icons"


def get_colored_icon_path(icon_name: str, hex_color: str) -> str:
    """Generate or retrieve a cached SVG icon recolored with the specified color.

    Replaces occurrences of ``"currentColor"`` in the SVG template file with
    the provided RGB hex value, injects an SVG opacity attribute if alpha
    transparency is present, and caches the result on disk in a temporary directory.

    Parameters
    ----------
    icon_name : str
        Name of the base SVG icon template (without the ``.svg`` extension)
        located in the library's ``resources/icons`` directory.
    hex_color : str
        Hex color string (e.g., ``"#cdd6f4"``, ``"#ff0000"``, or an ARGB string)
        to apply to the icon strokes/fills.

    Returns
    -------
    str
        Absolute POSIX file path to the recolored SVG file in the temporary
        cache directory.

    Raises
    ------
    FileNotFoundError
        If no SVG template matching ``<icon_name>.svg`` exists in the source
        icons directory.

    Notes
    -----
    The generated icon is cached in a per-user temporary directory
    (``<tempdir>/qthemer_icons/``) using a cache key of the form
    ``<icon_name>_<hex_key>.svg``. Repeated calls with identical icon names
    and colors return the cached path immediately without re-reading or
    re-writing to disk.

    Examples
    --------
    >>> path = get_colored_icon_path("sun", "#f9e2af")
    >>> path.endswith("sun_f9e2af.svg")
    True
    """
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


STANDARD_ICON_MAP: dict[QStyle.StandardPixmap, dict[str, str]] = {
    QStyle.StandardPixmap.SP_MessageBoxInformation: {
        "id": "info",
    },
    QStyle.StandardPixmap.SP_MessageBoxWarning: {
        "id": "warning",
        "color": "status.warning",
    },
    QStyle.StandardPixmap.SP_MessageBoxCritical: {
        "id": "critical",
        "color": "status.error",
    },
    QStyle.StandardPixmap.SP_MessageBoxQuestion: {
        "id": "question",
        "color": "text.primary",
    },
    # Bonus: Title bar icons for QMdiSubWindow!
    QStyle.StandardPixmap.SP_TitleBarCloseButton: {
        "id": "close",
        "color": "text.primary",
    },
    QStyle.StandardPixmap.SP_TitleBarNormalButton: {
        "id": "float",
        "color": "text.primary",
    },
    QStyle.StandardPixmap.SP_TitleBarMinButton: {
        "id": "minus",
        "color": "text.primary",
    },
    QStyle.StandardPixmap.SP_ArrowLeft: {
        "id": "chevron_left",
        "color": "text.primary",
    },
    QStyle.StandardPixmap.SP_ArrowRight: {
        "id": "chevron_right",
        "color": "text.primary",
    },
    QStyle.StandardPixmap.SP_ArrowUp: {
        "id": "chevron_up",
        "color": "text.primary",
    },
    QStyle.StandardPixmap.SP_ArrowDown: {
        "id": "chevron_down",
        "color": "text.primary",
    },
    QStyle.StandardPixmap.SP_MediaPlay: {
        "id": "play",
        "color": "status.success",
    },
    QStyle.StandardPixmap.SP_MediaStop: {
        "id": "stop",
        "color": "status.error",
    },
}
