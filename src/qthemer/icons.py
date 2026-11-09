from __future__ import annotations

import tempfile
from pathlib import Path

from PySide6.QtGui import QColor
from PySide6.QtWidgets import QStyle

_ICONS_SRC_DIR = Path(__file__).parent / "resources" / "icons"
_ICONS_CACHE_DIR = Path(tempfile.gettempdir()) / "qthemer_icons"


def get_colored_icon_path(icon_name: str, hex_color: str) -> str:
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
