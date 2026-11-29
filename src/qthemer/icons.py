"""SVG icon recoloring and standard Qt pixmap mapping.

Provides utilities to generate and cache recolored SVG icons at runtime by
substituting SVG fill colors, alongside a mapping between Qt standard pixmaps
and themed SVG templates.
"""

from __future__ import annotations

import hashlib
import tempfile
from pathlib import Path

from PySide6.QtGui import QColor
from PySide6.QtWidgets import QStyle

_ICONS_SRC_DIR = Path(__file__).parent / "resources" / "icons"
_ICONS_CACHE_DIR = Path(tempfile.gettempdir()) / "qthemer_icons"


def clear_icon_cache() -> int:
    """Remove all cached recolored SVGs from disk.

    Returns
    -------
    int
        The number of cached SVG files deleted.
    """
    count = 0
    if _ICONS_CACHE_DIR.is_dir():
        for file in _ICONS_CACHE_DIR.glob("*.svg"):
            try:
                file.unlink()
                count += 1
            except OSError:
                pass
    return count


def get_colored_icon_path(icon: str | Path, hex_color: str) -> str:
    """Generate or retrieve a cached SVG icon recolored with the specified color.

    Replaces occurrences of ``"currentColor"`` in the SVG template file with
    the provided RGB hex value, injects an SVG opacity attribute if alpha
    transparency is present, and caches the result on disk in a temporary directory.

    Parameters
    ----------
    icon : str or pathlib.Path
        Name of a bundled SVG icon template (without ``.svg`` extension) located in
        the library's resources directory, or a ``pathlib.Path`` pointing to an
        external SVG file on disk.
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
        If no SVG template matching ``icon`` exists.

    Notes
    -----
    The generated icon is cached in a per-user temporary directory
    (``<tempdir>/qthemer_icons/``) to eliminate redundant disk writes and
    renderings.

    To prevent cache collisions between different files sharing the same name:
    - Bundled icons are prefixed with ``qthemer_<name>_<color>.svg``.
    - External ``Path`` objects incorporate an 8-character SHA-256 hash of their
      resolved absolute path (``<stem>_<path_hash>_<color>.svg``).

    Repeated calls with identical icons and colors return the cached path
    immediately without re-reading or re-writing to disk.

    Examples
    --------
    >>> # Bundled template
    >>> path = get_colored_icon_path("sun", "#f9e2af")
    >>> path.endswith(".svg")
    True
    >>> # External custom file
    >>> from pathlib import Path
    >>> custom_path = get_colored_icon_path(Path("assets/laser.svg"), "#f38ba8")
    >>> "laser_" in custom_path
    True
    """
    _ICONS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    qcolor = QColor(hex_color)
    rgb_hex = qcolor.name(QColor.NameFormat.HexRgb)  # Always lowercase '#rrggbb'

    clean_key = (
        qcolor.name(QColor.NameFormat.HexArgb).lstrip("#")
        if qcolor.alpha() < 255
        else rgb_hex.lstrip("#")
    )

    # 1. Resolve source path and target cache name
    if isinstance(icon, Path):
        src_path = icon.resolve()

        # Hash the absolute path so /my/app/icons/reload.svg has a unique key
        path_hash = hashlib.sha256(str(src_path).encode("utf-8")).hexdigest()[:8]
        target_name = f"{src_path.stem}_{path_hash}_{clean_key}.svg"
    else:
        src_path = _ICONS_SRC_DIR / f"{icon}.svg"
        target_name = f"qthemer_{icon}_{clean_key}.svg"

    target_path = _ICONS_CACHE_DIR / target_name

    # 2. Render and cache if not already done
    if not target_path.exists():
        if not src_path.is_file():
            raise FileNotFoundError(f"SVG icon template not found: {src_path}")
        svg_text: str = src_path.read_text(encoding="utf-8").replace(
            "currentColor", rgb_hex
        )
        if qcolor.alpha() < 255:
            svg_text = svg_text.replace(
                "<svg ", f'<svg opacity="{qcolor.alphaF():.4g}" ', 1
            )

        target_path.write_text(svg_text, encoding="utf-8")

    return target_path.as_posix()


STANDARD_ICON_MAP: dict[QStyle.StandardPixmap, dict[str, str]] = {
    # Title bar, dock and tab controls
    QStyle.StandardPixmap.SP_TitleBarCloseButton: {"id": "x"},
    QStyle.StandardPixmap.SP_TitleBarNormalButton: {"id": "float"},
    QStyle.StandardPixmap.SP_TitleBarMinButton: {"id": "minus"},
    QStyle.StandardPixmap.SP_TitleBarMenuButton: {"id": "menu"},
    QStyle.StandardPixmap.SP_TitleBarMaxButton: {"id": "square"},
    QStyle.StandardPixmap.SP_TitleBarShadeButton: {"id": "panel_top_close"},
    QStyle.StandardPixmap.SP_TitleBarUnshadeButton: {"id": "panel_top_open"},
    QStyle.StandardPixmap.SP_TitleBarContextHelpButton: {"id": "question_mark"},
    QStyle.StandardPixmap.SP_DockWidgetCloseButton: {"id": "x"},
    QStyle.StandardPixmap.SP_TabCloseButton: {"id": "x"},
    QStyle.StandardPixmap.SP_TabScrollLeftButton: {"id": "chevron_left"},
    QStyle.StandardPixmap.SP_TabScrollRightButton: {"id": "chevron_right"},
    QStyle.StandardPixmap.SP_TabScrollUpButton: {"id": "chevron_up"},
    QStyle.StandardPixmap.SP_TabScrollDownButton: {"id": "chevron_down"},
    QStyle.StandardPixmap.SP_MessageBoxInformation: {"id": "info"},
    QStyle.StandardPixmap.SP_MessageBoxWarning: {
        "id": "warning",
        "color": "status.warning",
    },
    QStyle.StandardPixmap.SP_MessageBoxCritical: {
        "id": "critical",
        "color": "status.error",
    },
    QStyle.StandardPixmap.SP_MessageBoxQuestion: {"id": "question"},
    # Navigation, Arrows and toolbars
    QStyle.StandardPixmap.SP_ArrowLeft: {"id": "chevron_left"},
    QStyle.StandardPixmap.SP_ArrowRight: {"id": "chevron_right"},
    QStyle.StandardPixmap.SP_ArrowUp: {"id": "chevron_up"},
    QStyle.StandardPixmap.SP_ArrowDown: {"id": "chevron_down"},
    QStyle.StandardPixmap.SP_ArrowBack: {"id": "arrow_left"},
    QStyle.StandardPixmap.SP_ArrowForward: {"id": "arrow_right"},
    QStyle.StandardPixmap.SP_CommandLink: {"id": "chevron_right"},
    QStyle.StandardPixmap.SP_ToolBarHorizontalExtensionButton: {"id": "chevrons_right"},
    QStyle.StandardPixmap.SP_ToolBarVerticalExtensionButton: {"id": "chevrons_down"},
    QStyle.StandardPixmap.SP_BrowserReload: {"id": "refresh_cw"},
    QStyle.StandardPixmap.SP_BrowserStop: {"id": "x"},
    # Media Controls
    QStyle.StandardPixmap.SP_MediaPlay: {"id": "play"},
    QStyle.StandardPixmap.SP_MediaStop: {"id": "square"},
    QStyle.StandardPixmap.SP_MediaPause: {"id": "pause"},
    QStyle.StandardPixmap.SP_MediaSkipForward: {"id": "skip_forward"},
    QStyle.StandardPixmap.SP_MediaSkipBackward: {"id": "skip_back"},
    QStyle.StandardPixmap.SP_MediaSeekForward: {"id": "fast_forward"},
    QStyle.StandardPixmap.SP_MediaSeekBackward: {"id": "rewind"},
    QStyle.StandardPixmap.SP_MediaVolume: {"id": "volume_2"},
    QStyle.StandardPixmap.SP_MediaVolumeMuted: {"id": "volume_x"},
    # Dialog buttons
    QStyle.StandardPixmap.SP_DialogOkButton: {"id": "check"},
    QStyle.StandardPixmap.SP_DialogApplyButton: {"id": "check_check"},
    QStyle.StandardPixmap.SP_DialogYesButton: {"id": "check"},
    QStyle.StandardPixmap.SP_DialogNoButton: {"id": "x"},
    QStyle.StandardPixmap.SP_DialogYesToAllButton: {"id": "check_check"},
    QStyle.StandardPixmap.SP_DialogNoToAllButton: {"id": "ban"},
    QStyle.StandardPixmap.SP_DialogCancelButton: {"id": "x"},
    QStyle.StandardPixmap.SP_DialogCloseButton: {"id": "x"},
    QStyle.StandardPixmap.SP_DialogDiscardButton: {"id": "trash"},
    QStyle.StandardPixmap.SP_DialogResetButton: {"id": "rotate_ccw"},
    QStyle.StandardPixmap.SP_RestoreDefaultsButton: {"id": "rotate_ccw_clock"},
    QStyle.StandardPixmap.SP_DialogHelpButton: {"id": "question_mark"},
    QStyle.StandardPixmap.SP_DialogOpenButton: {"id": "folder_open"},
    QStyle.StandardPixmap.SP_DialogSaveButton: {"id": "save"},
    QStyle.StandardPixmap.SP_DialogSaveAllButton: {"id": "save_all"},
    QStyle.StandardPixmap.SP_DialogAbortButton: {"id": "octagon_x"},
    QStyle.StandardPixmap.SP_DialogRetryButton: {"id": "rotate_cw"},
    QStyle.StandardPixmap.SP_DialogIgnoreButton: {"id": "circle_minus"},
    # Systems and drives
    QStyle.StandardPixmap.SP_DesktopIcon: {"id": "monitor"},
    QStyle.StandardPixmap.SP_TrashIcon: {"id": "trash"},
    QStyle.StandardPixmap.SP_ComputerIcon: {"id": "laptop"},
    QStyle.StandardPixmap.SP_DriveFDIcon: {"id": "save"},
    QStyle.StandardPixmap.SP_DriveHDIcon: {"id": "hard_drive"},
    QStyle.StandardPixmap.SP_DriveCDIcon: {"id": "disc"},
    QStyle.StandardPixmap.SP_DriveDVDIcon: {"id": "disc_2"},
    QStyle.StandardPixmap.SP_DriveNetIcon: {"id": "server"},
    # Folders and files
    QStyle.StandardPixmap.SP_DirIcon: {"id": "folder"},
    QStyle.StandardPixmap.SP_DirOpenIcon: {"id": "folder_open"},
    QStyle.StandardPixmap.SP_DirClosedIcon: {"id": "folder"},
    QStyle.StandardPixmap.SP_DirLinkIcon: {"id": "folder_symlink"},
    QStyle.StandardPixmap.SP_DirLinkOpenIcon: {"id": "folder_symlink"},
    QStyle.StandardPixmap.SP_DirHomeIcon: {"id": "house"},
    QStyle.StandardPixmap.SP_FileIcon: {"id": "file"},
    QStyle.StandardPixmap.SP_FileLinkIcon: {"id": "file_symlink"},
    # # File dialog controls
    QStyle.StandardPixmap.SP_FileDialogNewFolder: {"id": "folder_plus"},
    QStyle.StandardPixmap.SP_FileDialogToParent: {"id": "folder_up"},
    QStyle.StandardPixmap.SP_FileDialogBack: {"id": "arrow_left"},
    QStyle.StandardPixmap.SP_FileDialogStart: {"id": "arrow_left_to_line"},
    QStyle.StandardPixmap.SP_FileDialogEnd: {"id": "arrow_right_to_line"},
    QStyle.StandardPixmap.SP_FileDialogListView: {"id": "list"},
    QStyle.StandardPixmap.SP_FileDialogDetailedView: {"id": "layout_list"},
    QStyle.StandardPixmap.SP_FileDialogContentsView: {"id": "layout_grid"},
    QStyle.StandardPixmap.SP_FileDialogInfoView: {"id": "info"},
    # Miscellaneous
    QStyle.StandardPixmap.SP_LineEditClearButton: {
        "id": "x",
        "color": "text.muted",
    },
    QStyle.StandardPixmap.SP_VistaShield: {"id": "shield_exclamation_point"},
}
