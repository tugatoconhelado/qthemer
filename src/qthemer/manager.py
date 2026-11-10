"""ThemeManager QObject for runtime theme switching and persistence."""

from __future__ import annotations

import weakref
from collections.abc import Iterable
from pathlib import Path
from typing import Any, ClassVar

from PySide6.QtCore import QEvent, QObject, QSettings, Qt, Signal, Slot
from PySide6.QtGui import QAction, QGuiApplication, QPalette
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractItemView,
    QApplication,
    QStyle,
    QTreeView,
    QWidget,
)

from qthemer.palette import build_palette
from qthemer.style import ThemedProxyStyle
from qthemer.stylesheet import StyleMode, StyleSheetBuilder
from qthemer.theme import DEFAULT_DARK_THEME, DEFAULT_LIGHT_THEME, Theme


class ThemeManager(QObject):
    """Runtime theme manager for PySide6 applications."""

    theme_changed = Signal(str)

    def __init__(
        self,
        initial_theme: str = DEFAULT_DARK_THEME,
        *,
        themes: Iterable[Theme | dict[str, Any] | str | Path] | None = None,
        light_theme: str = DEFAULT_LIGHT_THEME,
        dark_theme: str = DEFAULT_DARK_THEME,
        settings_key: str = "theme/active_theme",
        auto_save: bool = True,
        apply_on_init: bool = True,
        style_mode: StyleMode | str = StyleMode.FULL,
        settings: QSettings | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._themes: dict[str, Theme] = Theme.get_builtin_themes()

        app = QApplication.instance()
        if not isinstance(app, QApplication):
            raise TypeError(
                "No QGuiApplication instance found. "
                "ThemeManager requires a running Qt application."
            )

        self._stylesheet_builder = StyleSheetBuilder(style_mode=style_mode)

        self._settings = QSettings() if settings is None else settings
        self._settings_key = settings_key
        self._auto_save = auto_save
        self._repolishing: bool = False
        self._bound_icons: weakref.WeakKeyDictionary[
            QAction | QAbstractButton, QStyle.StandardPixmap
        ] = weakref.WeakKeyDictionary()
        self._proxy_style = ThemedProxyStyle(self, base_style="Fusion")
        app.setStyle(self._proxy_style)

        self._applied_stylesheet: str = ""

        if themes is not None:
            for item in themes:
                self.register_theme(item)

        if dark_theme not in self._themes or dark_theme == "system":
            raise KeyError(f"Dark theme '{dark_theme}' is not available.")
        if light_theme not in self._themes or light_theme == "system":
            raise KeyError(f"Light theme '{light_theme}' is not available.")

        self._dark_theme_name: str = dark_theme
        self._light_theme_name: str = light_theme
        self._themes["system"] = self._build_system_theme()

        if initial_theme not in self._themes:
            raise KeyError(f"Initial theme '{initial_theme}' is not available.")

        self._theme: Theme = self._themes[initial_theme]

        # Listens for OS color scheme changes
        if isinstance(app, QGuiApplication):
            app.styleHints().colorSchemeChanged.connect(
                self._on_system_color_scheme_changed
            )
            app.installEventFilter(self)

        if apply_on_init:
            self._apply_theme()

    # =========================================================================
    # Properties and token lookups
    # =========================================================================

    @property
    def theme(self) -> Theme:
        """Return the currently active ``Theme`` instance."""
        return self._theme

    @property
    def available_themes(self) -> list[str]:
        """Return a copy of all registered themes keyed by theme name.

        Returns
        -------
        list[str]
            List of registered theme names.
        """
        return list(self._themes.keys())

    @property
    def stylesheet(self) -> str:
        """Return the currently applied QSS template string."""
        return self._applied_stylesheet

    @property
    def style_mode(self) -> StyleMode:
        """Return the current QSS template mode.

        Returns
        -------
        StyleMode
            Current QSS template mode, one of ``"full"``, ``"minimal"``, or ``"palette"``.
        """
        return self._stylesheet_builder.style_mode

    def set_style_mode(self, mode: StyleMode | str) -> bool:
        """Set the QSS template mode for the application.

        Parameters
        ----------
        mode : StyleMode | str
            QSS template mode. One of ``"full"``, ``"minimal"``, or ``"palette"``.

        Returns
        -------
        bool
            ``True`` if the style mode was changed, ``False`` if no change was made.

        """
        resolved = StyleMode(mode) if isinstance(mode, str) else mode
        if resolved == self._stylesheet_builder.style_mode:
            return False

        previous_mode = self._stylesheet_builder.style_mode
        self._stylesheet_builder.style_mode = resolved
        try:
            self._apply_theme()
        except Exception:
            self._stylesheet_builder.style_mode = previous_mode
            raise

        self.theme_changed.emit(self.theme.name)
        return True

    # =========================================================================
    # Theme registration and fetchin g
    # =========================================================================

    def register_theme(
        self,
        theme: Theme | dict[str, Any] | str | Path,
        *,
        overwrite: bool = True,
    ) -> Theme:
        """Register a custom theme from a ``Theme`` instance or dictionary.

        Parameters
        ----------
        theme : Theme | dict[str, Any] | str | Path
            ``Theme`` dataclass or dictionary compatible with
            ``Theme.from_dict()`` or a path to a ``.toml`` or ``.json`` theme file.

        overwrite : bool, optional
            If ``False``, raises ``ValueError`` when a theme with the same name
            is already registered, by default ``True``.

        Returns
        -------
        Theme
            The registered ``Theme`` instance.
        Raises
        ------
        ValueError
            If ``overwrite`` is ``False`` and the theme name already exists.
        """
        if isinstance(theme, (str, Path)):
            parsed = Theme.from_file(theme)
        elif isinstance(theme, Theme):
            parsed = theme
        elif isinstance(theme, dict):
            parsed = Theme.from_dict(theme)
        else:
            raise TypeError(
                f"Unsupported theme type: {type(theme).__name__}. "
                "Expected Theme, dict, str, or Path."
            )

        if parsed.name == "system":
            raise ValueError("Theme name 'system' is reserved.")
        if not overwrite and parsed.name in self._themes:
            raise ValueError(f"Theme {parsed.name!r} is already registered.")

        previous_entry = self._themes.get(parsed.name)
        previous_system = self._themes.get("system")
        self._themes[parsed.name] = parsed

        if not hasattr(self, "_theme"):
            return parsed

        if parsed.name in (self._dark_theme_name, self._light_theme_name):
            self._themes["system"] = self._build_system_theme()

        active_sys_backing = (
            self._dark_theme_name
            if self.detect_system_dark_mode(default=True)
            else self._light_theme_name
        )
        if parsed.name == self.theme.name or (
            self.theme.name == "system" and parsed.name == active_sys_backing
        ):
            try:
                self._apply_theme(theme=self._themes[self._theme.name])

            except Exception:
                if previous_entry is None:
                    self._themes.pop(parsed.name, None)
                else:
                    self._themes[parsed.name] = previous_entry
                if previous_system is not None:
                    self._themes["system"] = previous_system
                raise

            self.theme_changed.emit(self.theme.name)
        return parsed

    def get_theme(self, name: str) -> Theme:
        """Retrieve a registered ``Theme`` by name.

        Parameters
        ----------
        name : str
            Registered theme identifier.

        Returns
        -------
        Theme:
            Matching ``Theme`` instance.

        Raises
        ------
        KeyError
            If ``name`` is not registered.
        """
        if name not in self._themes:
            raise KeyError(f"Unknown theme: {name!r}")
        return self._themes[name]

    # =========================================================================
    # Theme switching and application
    # =========================================================================

    def set_theme(self, name: str, *, force: bool = False) -> bool:
        """Switch the active theme and apply it across the application.

        Parameters
        ----------
        name : str
            Registered theme name (e.g. ``"dark"``, ``"light"``, ``"system"``).
        force : bool, optional
            If ``True``, re-applies the theme even if it is already active,
            by default ``False``.

        Returns
        -------
        bool
            ``True`` if the theme was changed and applied, ``False`` if no change.

        Raises
        ------
        KeyError
            If ``name`` is not a registered theme.
        """
        if name not in self._themes:
            raise KeyError(f"Unknown theme: {name!r}")

        if not force and name == self.theme.name:
            return False

        theme = self._build_system_theme() if name == "system" else self._themes[name]
        self._apply_theme(theme=theme)

        if name == "system":
            self._themes["system"] = theme

        if self._auto_save:
            self.save_state()
        self.theme_changed.emit(name)

        return True

    def _apply_theme(
        self, theme: Theme | None = None, app: QApplication | None = None
    ) -> None:
        """Apply the current theme's Fusion style, QPalette, and QSS to ``QApplication``.

        Parameters
        ----------
        app : QApplication | None, optional
            Target ``QApplication``. If ``None``, looks up ``QApplication.instance()``.
        """
        target_theme = theme if theme is not None else self._theme
        target_app = app or QApplication.instance()
        if not isinstance(target_app, QApplication):
            self._theme = target_theme
            return

        palette: QPalette = build_palette(target_theme.tokens)
        stylesheet: str = self._stylesheet_builder.build(target_theme)

        self._theme = target_theme

        self._refresh_bound_icons()

        target_app.setPalette(palette)
        target_app.setStyleSheet(stylesheet)
        self._applied_stylesheet = stylesheet

        for widget in target_app.allWidgets():
            if isinstance(widget, QAbstractItemView):
                widget.scheduleDelayedItemsLayout()
                widget.doItemsLayout()

    def apply_theme_to_widget(
        self,
        widget: QWidget,
        theme_name: str | None = None,
    ) -> None:
        """Apply a theme's ``QPalette`` and QSS directly to a specific ``QWidget``.

        Parameters
        ----------
        widget : QWidget
            Target widget or window to style.
        theme_name : str | None, optional
            Theme name to apply. If ``None``, applies the currently active theme.
        """
        theme: Theme = self.get_theme(theme_name) if theme_name else self.theme
        palette = build_palette(theme.tokens)
        stylesheet = self._stylesheet_builder.build(theme)

        style = widget.findChild(
            ThemedProxyStyle, options=Qt.FindChildOption.FindDirectChildrenOnly
        )
        if style is not None:
            style.set_theme(theme)

        else:
            style = ThemedProxyStyle(manager=self, theme=theme, base_style="Fusion")
            style.setParent(widget)  # Ensure style is not garbage-collected

        widget.setStyleSheet("")
        widget.setStyle(style)
        for child in widget.findChildren(QWidget):
            child.setStyle(style)

        widget.setStyleSheet(stylesheet)
        widget.setAutoFillBackground(True)
        widget.setPalette(palette)
        for child in widget.findChildren(QWidget):
            child.setPalette(palette)

        for child in widget.findChildren(QAbstractItemView):
            child.scheduleDelayedItemsLayout()
            child.doItemsLayout()

        widget.update()

    def set_stylesheet(self, stylesheet: str | None = None) -> None:
        """Set or reset a custom QSS template for the application.

        Parameters
        ----------
        stylesheet : str | None, optional
            QSS template string (supporting ``$token`` placeholders) to override
            the built-in stylesheet across theme changes, or ``None`` to restore
            the built-in stylesheet. Only used if ``style_mode`` is ``"full"``.
            By default, ``None``.
        """
        previous_qss = self._stylesheet_builder._qss
        self._stylesheet_builder.qss = stylesheet

        try:
            self._apply_theme()

        except Exception:
            self._stylesheet_builder.qss = previous_qss
            raise

        self.theme_changed.emit(self.theme.name)

    def _build_system_theme(self) -> Theme:
        """Build the ``"system"`` theme from the configured dark/light pair."""
        is_dark = self.detect_system_dark_mode(default=True)
        base_name = self._dark_theme_name if is_dark else self._light_theme_name
        base_theme = self._themes[base_name]
        return Theme(
            name="system",
            display_name="System Default",
            is_dark=base_theme.is_dark,
            palette=dict(base_theme.palette),
            tokens=base_theme.tokens,
        )

    def toggle_dark_light(self) -> str:
        """Toggle between ``"dark"`` and ``"light"`` themes.

        If the current theme has ``is_dark=True``, switches to ``"light"``;
        otherwise switches to ``"dark"``.

        Returns
        -------
        str
            Name of the newly activated theme.
        """
        target = self._light_theme_name if self.theme.is_dark else self._dark_theme_name
        self.set_theme(target)
        return target

    # =========================================================================
    # Persistence
    # =========================================================================

    def save_state(self) -> None:
        """Persist the currently active theme name to ``QSettings``."""
        self._settings.setValue(self._settings_key, self.theme.name)
        self._settings.sync()

    def restore_state(self, default_theme: str = DEFAULT_DARK_THEME) -> str:
        """Restore and apply the saved theme from ``QSettings``.

        If no saved theme exists or the saved theme is not registered,
        falls back to ``default_theme``.

        Parameters
        ----------
        default_theme : str, optional
            Fallback theme name if ``QSettings`` has no valid entry,
            by default ``"dark"``.
        Returns
        -------
        str
            The name of the restored and activated theme.
        """
        if default_theme not in self._themes:
            raise KeyError(f"Default theme {default_theme!r} is not available.")
        saved = self._settings.value(self._settings_key, default_theme)
        theme_name = str(saved) if isinstance(saved, str) else default_theme
        if theme_name not in self._themes:
            theme_name = default_theme
        self.set_theme(theme_name, force=True)
        return theme_name

    # =========================================================================
    # Internal slots
    # =========================================================================

    @Slot(object)
    def _on_system_color_scheme_changed(self, _scheme: object = None) -> None:
        """Re-apply ``"system"`` theme if the host OS switches dark/light mode."""
        system_theme = self._build_system_theme()
        if self.theme.name == "system":
            self._apply_theme(system_theme)
            self._themes["system"] = system_theme
            self.theme_changed.emit("system")
        else:
            self._themes["system"] = system_theme

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        """Automatically recalculate QTreeView row heights when first shown."""

        if (
            event.type() == QEvent.Type.DynamicPropertyChange
            and isinstance(watched, QWidget)
            and not self._repolishing
        ):
            prop_name = bytes(event.propertyName())

            # Ignore internal qthemer state properties to avoid re-triggering
            if not prop_name.startswith(b"_qthemer_"):
                self._repolishing = True
                try:
                    watched.style().unpolish(watched)
                    watched.style().polish(watched)
                finally:
                    self._repolishing = False

        if event.type() == QEvent.Type.Show and isinstance(watched, QTreeView):
            watched.doItemsLayout()

        return super().eventFilter(watched, event)

    @staticmethod
    def detect_system_dark_mode(default: bool = True) -> bool:
        """Detect whether the host OS prefers a dark color scheme.

        Parameters
        ----------
        default : bool, optional
            Fallback value when no ``QGuiApplication`` is running or the OS
            reports an unknown color scheme, by default ``True``.

        Returns
        -------
        bool
            ``True`` if the OS color scheme is dark, ``False`` if light.
        """
        app = QGuiApplication.instance()
        if not isinstance(app, QGuiApplication):
            return default
        scheme = app.styleHints().colorScheme()
        if scheme == Qt.ColorScheme.Dark:
            return True
        if scheme == Qt.ColorScheme.Light:
            return False
        return default

    def bind_icon(
        self,
        target: QAction | QAbstractButton,
        icon: QStyle.StandardPixmap,
    ) -> None:
        """Bind a standard Qt pixmap icon to a target, updating automatically on theme changes.
        Uses weak references so closing or deleting the widget cleanly unregisters it
        without memory leaks or dangling signals.
        """
        self._bound_icons[target] = icon
        target.setIcon(self._proxy_style.standardIcon(icon))

    def unbind_icon(self, target: QAction | QAbstractButton) -> None:
        """Unbind a previously registered icon target."""
        self._bound_icons.pop(target, None)

    def _refresh_bound_icons(self) -> None:
        """Re-render all active bound icons with the newly applied theme."""
        for target, pixmap in list(self._bound_icons.items()):
            try:
                target.setIcon(self._proxy_style.standardIcon(pixmap))
            except RuntimeError:
                # Underlying C++ object was deleted by Qt
                self._bound_icons.pop(target, None)
