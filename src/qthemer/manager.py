"""ThemeManager QObject for runtime theme switching and persistence."""

from __future__ import annotations

import inspect
import weakref
from collections.abc import Callable
from pathlib import Path
from typing import Any, Iterable

from PySide6.QtCore import QEvent, QObject, QSettings, Qt, Signal, Slot
from PySide6.QtGui import QColor, QGuiApplication, QPalette
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QTreeView,
    QWidget,
)

from qthemer import detect_system_dark_mode
from qthemer.builtins import (
    DEFAULT_DARK_THEME,
    DEFAULT_LIGHT_THEME,
    get_builtin_themes,
)
from qthemer.palette import build_palette
from qthemer.style import ThemedProxyStyle
from qthemer.stylesheet import build_stylesheet
from qthemer.tokens import ColorTokens, Theme
from qthemer.utils import parse_stylesheet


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
        settings: QSettings | None = None,
        organization: str | None = None,
        application: str | None = None,
        settings_key: str = "theme/active_theme",
        auto_save: bool = True,
        apply_on_init: bool = True,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._themes: dict[str, Theme] = get_builtin_themes()
        self._custom_qss: str | None = None

        app = QApplication.instance()
        if not isinstance(app, QApplication):
            raise TypeError(
                "No QGuiApplication instance found. "
                "ThemeManager requires a running Qt application."
            )

        org = organization or (app.organizationName() if app else "") or "qthemer"
        app_name = application or (app.applicationName() if app else "") or "workbench"

        self._settings = settings or QSettings(org, app_name)
        self._settings_key = settings_key
        self._auto_save = auto_save
        self._widget_callbacks: list[Callable[[str], None]] = []

        if themes is not None:
            for item in themes:
                if isinstance(item, (str, Path)):
                    parsed = Theme.from_file(item)
                elif isinstance(item, Theme):
                    parsed = item
                elif isinstance(item, dict):
                    parsed = Theme.from_dict(item)
                else:
                    raise TypeError(
                        f"Unsupported theme type: {type(item).__name__}. "
                        "Expected Theme, dict, str, or Path."
                    )
                if parsed.name == "system":
                    raise ValueError("Theme name 'system' is reserved.")
                self._themes[parsed.name] = parsed

        if dark_theme not in self._themes or dark_theme == "system":
            raise KeyError(f"Dark theme '{dark_theme}' is not available.")
        if light_theme not in self._themes or light_theme == "system":
            raise KeyError(f"Light theme '{light_theme}' is not available.")

        self._dark_theme_name: str = dark_theme
        self._light_theme_name: str = light_theme
        self._themes["system"] = self._build_system_theme()

        if initial_theme not in self._themes:
            raise KeyError(f"Initial theme '{initial_theme}' is not available.")
        self._current_theme_name: str = initial_theme

        # Listens for OS color scheme changes
        if isinstance(app, QGuiApplication):
            app.styleHints().colorSchemeChanged.connect(
                self._on_system_color_scheme_changed
            )
            app.installEventFilter(self)

        if apply_on_init:
            self.apply_theme()

    # =========================================================================
    # Properties and token lookups
    # =========================================================================

    @property
    def current_theme_name(self) -> str:
        """Return the identifier name of the currently active theme."""
        return self._current_theme_name

    @property
    def current_theme(self) -> Theme:
        """Return the currently active ``Theme`` instance."""
        return self._themes[self._current_theme_name]

    @property
    def current_tokens(self) -> ColorTokens:
        """Return the ``ColorTokens`` of the currently active theme."""
        return self.current_theme.tokens

    @property
    def trace_colors(self) -> tuple[str, ...]:
        """Return the trace colors of the currently active theme."""
        return self.current_tokens.trace_colors

    def available_themes(self) -> dict[str, Theme]:
        """Return a copy of all registered themes keyed by theme name.

        Returns
        -------
        dict[str, Theme]
            Mapping of theme names to ``Theme`` instances.
        """
        return dict(self._themes)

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

    def get_color(self, token_name: str) -> str:
        """Return the hex color string for ``token_name`` in the active theme.

        Parameters
        ----------
        token_name : str
            Semantic token name (e.g. ``"surface.background"``, ``"accent.primary"``)
            or palette color name (e.g. ``"mauve"``).

        Returns
        -------
        str
            Hex color string.
        """
        try:
            return self.current_tokens.get(token_name)
        except KeyError:
            if token_name in self.current_theme.palette:
                return self.current_theme.palette[token_name]
            raise

    def get_qcolor(self, token_name: str) -> QColor:
        """Return a ``QColor`` for ``token_name`` in the active theme.
        Parameters
        ----------
        token_name : str
            Semantic token name (e.g. ``"surface.background"``, ``"accent.primary"``)
            or palette color name.
        Returns
        -------
        QColor
            Constructed ``QColor`` object.
        """
        return QColor(self.get_color(token_name))

    # =========================================================================
    # Theme registration and extensaility
    # =========================================================================

    def register_theme(
        self, theme: Theme | dict[str, Any], *, overwrite: bool = True
    ) -> Theme:
        """Register a custom theme from a ``Theme`` instance or dictionary.

        Parameters
        ----------
        theme : Theme | dict[str, Any]
            ``Theme`` dataclass or dictionary compatible with ``Theme.from_dict()``.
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
        parsed: Theme = theme if isinstance(theme, Theme) else Theme.from_dict(theme)

        if parsed.name == "system":
            raise ValueError("Theme name 'system' is reserved.")

        if not overwrite and parsed.name in self._themes:
            raise ValueError(f"Theme {parsed.name!r} is already registered.")

        active_sys_backing = (
            self._dark_theme_name
            if detect_system_dark_mode(default=True)
            else self._light_theme_name
        )

        if parsed.name == self._current_theme_name:
            # Updated version of current theme -> prepare, commit, reapply
            palette = build_palette(parsed.tokens)
            stylesheet = self._get_stylesheet(parsed)
            self._themes[parsed.name] = parsed
            if parsed.name in (self._dark_theme_name, self._light_theme_name):
                self._themes["system"] = self._build_system_theme()
            self._apply_prepared_theme(palette, stylesheet)
            self.theme_changed.emit(parsed.name)
        elif self._current_theme_name == "system" and parsed.name == active_sys_backing:
            # Updated version of the backing theme currently driving active "system" mode
            candidate_sys = self._build_system_theme(theme_override=parsed)
            palette = build_palette(candidate_sys.tokens)
            stylesheet = self._get_stylesheet(candidate_sys)
            self._themes[parsed.name] = parsed
            self._themes["system"] = candidate_sys
            self._apply_prepared_theme(palette, stylesheet)
            self.theme_changed.emit("system")
        else:
            self._themes[parsed.name] = parsed
            if parsed.name in (self._dark_theme_name, self._light_theme_name):
                self._themes["system"] = self._build_system_theme()

        return parsed

    def load_theme_file(self, path: str | Path, *, overwrite: bool = True) -> Theme:
        """Load a custom theme from a JSON file and register it.

        Parameters
        ----------
        path : str | Path
            Path to the JSON theme file.
        overwrite : bool, optional
            Whether to allow overwriting an existing theme with the same name,
            by default ``True``.

        Returns
        -------
        Theme
            The loaded and registered ``Theme`` instance.
        """
        theme: Theme = Theme.from_file(path)
        return self.register_theme(theme, overwrite=overwrite)

    # =========================================================================
    # Theme switching and application
    # =========================================================================

    def set_theme(self, name: str, *, force: bool = False) -> None:
        """Switch the active theme and apply it across the application.

        Parameters
        ----------
        name : str
            Registered theme name (e.g. ``"dark"``, ``"light"``, ``"system"``).
        force : bool, optional
            If ``True``, re-applies the theme even if it is already active,
            by default ``False``.

        Raises
        ------
        KeyError
            If ``name`` is not a registered theme.
        """
        if name not in self._themes:
            raise KeyError(f"Unknown theme: {name!r}")

        if not force and name == self._current_theme_name:
            return

        candidate_theme = (
            self._build_system_theme() if name == "system" else self._themes[name]
        )

        palette = build_palette(candidate_theme.tokens)
        stylesheet = self._get_stylesheet(candidate_theme)

        if name == "system":
            self._themes["system"] = candidate_theme
        self._current_theme_name = name

        self._apply_prepared_theme(palette, stylesheet)

        if self._auto_save:
            self.save_state()

        self.theme_changed.emit(name)

    def toggle_dark_light(self) -> str:
        """Toggle between ``"dark"`` and ``"light"`` themes.

        If the current theme has ``is_dark=True``, switches to ``"light"``;
        otherwise switches to ``"dark"``.

        Returns
        -------
        str
            Name of the newly activated theme.
        """
        target = (
            self._light_theme_name
            if self.current_theme.is_dark
            else self._dark_theme_name
        )
        self.set_theme(target)
        return target

    def apply_theme(self, app: QApplication | None = None) -> None:
        """Apply the current theme's Fusion style, QPalette, and QSS to ``QApplication``.

        Parameters
        ----------
        app : QApplication | None, optional
            Target ``QApplication``. If ``None``, looks up ``QApplication.instance()``.
        """
        palette: QPalette = build_palette(self.current_tokens)
        stylesheet: str = self._get_stylesheet(self.current_theme)
        self._apply_prepared_theme(palette, stylesheet, app=app)

    def apply_theme_to_widget(
        self, widget: QWidget, theme_name: str | None = None
    ) -> None:
        """Apply a theme's ``QPalette`` and QSS directly to a specific ``QWidget``.

        Parameters
        ----------
        widget : QWidget
            Target widget or window to style.
        theme_name : str | None, optional
            Theme name to apply. If ``None``, applies the currently active theme.
        """

        theme: Theme = self.get_theme(theme_name) if theme_name else self.current_theme
        palette = build_palette(theme.tokens)
        stylesheet = self._get_stylesheet(theme)

        style = widget.findChild(
            ThemedProxyStyle, options=Qt.FindChildOption.FindDirectChildrenOnly
        )
        if style is not None:
            style.set_theme(theme)

        else:
            style = ThemedProxyStyle(manager=self, theme=theme, base_style="Fusion")
            style.setParent(widget)  # Ensure style is not garbage-collected

        widget.setStyle(style)
        widget.setAutoFillBackground(True)
        widget.setStyleSheet(stylesheet)
        widget.setPalette(palette)

        for child in widget.findChildren(QWidget):
            child.setStyle(style)
            child.setPalette(palette)

            if isinstance(child, QAbstractItemView):
                child.scheduleDelayedItemsLayout()
                child.doItemsLayout()

        widget.update()

    def register_widget(
        self, widget: QWidget, callback: Callable[[Theme], Any]
    ) -> Callable[[], None]:
        """Register a custom widget callback to be invoked whenever the theme changes.

        Immediately invokes ``callback(self.current_theme)`` once upon
        registration and automatically disconnects when ``widget`` is destroyed.

        Parameters
        ----------
        widget : QWidget
            The widget whose lifecycle governs the subscription.
        callback : Callable[[Theme], Any]
            Function taking the active ``Theme`` to refresh custom colors
            (e.g. ``pyqtgraph`` or ``matplotlib`` axes/backgrounds).

        Returns
        -------
        Callable[[], None]
            Idempotent unsubscribe function to manually disconnect the callback.
        """
        # Apply immediately so a failing callback is never registered
        callback(self.current_theme)

        weak_widget: weakref.ref[QWidget] = weakref.ref(widget)
        weak_method: weakref.WeakMethod | None = (
            weakref.WeakMethod(callback) if inspect.ismethod(callback) else None
        )
        strong_cb = None if weak_method is not None else callback

        def _slot(_theme_name: str) -> None:
            if weak_method is not None:
                resolved = weak_method()
                if resolved is None:
                    _cleanup()
                    return
                resolved(self.current_theme)
            elif strong_cb is not None:
                strong_cb(self.current_theme)

        def _cleanup(_obj: object = None) -> None:
            nonlocal strong_cb
            strong_cb = None
            if _slot in self._widget_callbacks:
                self._widget_callbacks.remove(_slot)
                try:
                    self.theme_changed.disconnect(_slot)
                except RuntimeError, TypeError:
                    pass

                target_widget = weak_widget()
                if target_widget is not None:
                    try:
                        target_widget.destroyed.disconnect(_cleanup)
                    except RuntimeError, TypeError:
                        pass

        def unsubscribe() -> None:
            """Manually disconnect the callback and cleanup."""
            _cleanup()

        self._widget_callbacks.append(_slot)
        self.theme_changed.connect(_slot)
        widget.destroyed.connect(_cleanup)

        return unsubscribe

    def apply_stylesheet(self, stylesheet: str | None = None) -> None:
        """Set or reset a custom QSS template for the application.
        Parameters
        ----------
        stylesheet : str | None, optional
            QSS template string (supporting ``$token`` placeholders) to override
            the built-in stylesheet across theme changes, or ``None`` to restore
            the built-in stylesheet.
        """
        if stylesheet is None:
            compiled = build_stylesheet(self.current_tokens)
        else:
            compiled = parse_stylesheet(
                stylesheet,
                is_dark=self.current_theme.is_dark,
                tokens=self.current_theme.tokens.to_dict(),
            )
        palette = build_palette(self.current_tokens)
        self._custom_qss = stylesheet
        self._apply_prepared_theme(palette, compiled)

    def _get_stylesheet(self, theme: Theme) -> str:
        """Return the parsed custom qss template if set, else the built-in qss."""
        if self._custom_qss is not None:
            return parse_stylesheet(
                self._custom_qss,
                is_dark=theme.is_dark,
                tokens=theme.tokens.to_dict(),
            )
        return build_stylesheet(theme.tokens)

    def _apply_prepared_theme(
        self, palette: QPalette, stylesheet: str, app: QApplication | None = None
    ) -> None:
        target_app = app or QApplication.instance()
        if not isinstance(target_app, QApplication):
            return

        current_style = target_app.style()
        if not isinstance(current_style, ThemedProxyStyle):
            target_app.setStyle(ThemedProxyStyle(self, base_style="Fusion"))

        target_app.setPalette(palette)
        target_app.setStyleSheet(stylesheet)

        for widget in target_app.allWidgets():
            if isinstance(widget, QAbstractItemView):
                widget.scheduleDelayedItemsLayout()
                widget.doItemsLayout()

    def set_dark_light_themes(
        self, *, dark: str | None = None, light: str | None = None
    ) -> None:
        """Configure the registered theme names used by ``toggle_dark_light()`` and ``"system"``."""
        new_dark = self._dark_theme_name if dark is None else dark
        new_light = self._light_theme_name if light is None else light

        if new_dark not in self._themes or new_dark == "system":
            raise KeyError(f"Dark theme {new_dark!r} is not available.")

        if new_light not in self._themes or new_light == "system":
            raise KeyError(f"Light theme {new_light!r} is not available.")

        candidate_sys = self._build_system_theme(
            dark_name=new_dark, light_name=new_light
        )

        if self._current_theme_name == "system":
            palette = build_palette(candidate_sys.tokens)
            stylesheet = self._get_stylesheet(candidate_sys)
            self._dark_theme_name = new_dark
            self._light_theme_name = new_light
            self._themes["system"] = candidate_sys
            self._apply_prepared_theme(palette, stylesheet)

            if self._auto_save:
                self.save_state()
            self.theme_changed.emit("system")

        else:
            self._dark_theme_name = new_dark
            self._light_theme_name = new_light
            self._themes["system"] = candidate_sys

    def _build_system_theme(
        self,
        *,
        dark_name: str | None = None,
        light_name: str | None = None,
        theme_override: Theme | None = None,
    ) -> Theme:
        """Build the ``"system"`` theme from the configured dark/light pair."""
        is_dark = detect_system_dark_mode(default=True)
        effective_dark = dark_name or self._dark_theme_name
        effective_light = light_name or self._light_theme_name
        base_name = effective_dark if is_dark else effective_light
        base_theme = (
            theme_override
            if (theme_override is not None and theme_override.name == base_name)
            else self._themes[base_name]
        )
        return Theme(
            name="system",
            display_name="System Default",
            is_dark=base_theme.is_dark,
            palette=dict(base_theme.palette),
            tokens=base_theme.tokens,
        )

    # =========================================================================
    # Persistence
    # =========================================================================

    def save_state(self) -> None:
        """Persist the currently active theme name to ``QSettings``."""
        self._settings.setValue(self._settings_key, self._current_theme_name)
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
        candidate_sys = self._build_system_theme()
        if self._current_theme_name == "system":
            palette = build_palette(candidate_sys.tokens)
            stylesheet = self._get_stylesheet(candidate_sys)
            self._themes["system"] = candidate_sys
            self._apply_prepared_theme(palette, stylesheet)
            self.theme_changed.emit("system")
        else:
            self._themes["system"] = candidate_sys

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        """Automatically recalculate QTreeView row heights when first shown."""
        if event.type() == QEvent.Type.Show and isinstance(watched, QTreeView):
            watched.doItemsLayout()
        return super().eventFilter(watched, event)
