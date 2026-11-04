from PySide6.QtWidgets import QStyle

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
