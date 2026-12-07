"""ThemeManager QObject for runtime theme switching and persistence.

Coordinates application-wide theme changes across PySide6 widgets, synchronizes
with operating system dark/light preferences, manages QPalette and QSS generation,
binds dynamic vector SVG icons, and handles state persistence via QSettings.
"""

from __future__ import annotations

import weakref
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from PySide6.QtCore import QEvent, QObject, QSettings, Qt, Signal, Slot
from PySide6.QtGui import QAction, QGuiApplication, QIcon, QPalette
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractItemView,
    QApplication,
    QStyle,
    QSystemTrayIcon,
    QTreeView,
    QWidget,
)

from qthemer.density import Density
from qthemer.icons import get_colored_icon_path
from qthemer.palette import build_palette
from qthemer.plots import apply_plot_theme
from qthemer.plots import sync_plot_defaults as _sync_plot_defaults
from qthemer.plots import trace_pen as _trace_pen
from qthemer.style import ThemedProxyStyle
from qthemer.stylesheet import StyleMode, StyleSheetBuilder
from qthemer.theme import DEFAULT_DARK_THEME, DEFAULT_LIGHT_THEME, Theme

IconSource = (
    QStyle.StandardPixmap | str | Path | tuple[QIcon, QIcon] | Callable[[Theme], QIcon]
)


class ThemeManager(QObject):
    """Runtime theme manager for PySide6 applications.

    Coordinates dynamic theme switching across an active ``QApplication``,
    generating matching ``QPalette`` color roles, compiling Qt Style Sheets
    (QSS), replacing standard Qt icons with themed vector SVGs via a proxy
    style, listening for host operating system dark/light mode changes, and
    persisting theme selection via ``QSettings``.

    Parameters
    ----------
    initial_theme : str, default=DEFAULT_DARK_THEME
        Identifier of the theme to activate upon initialization.
    themes : Iterable[Theme | dict[str, Any] | str | Path] or None, default=None
        Optional collection of custom themes to register during setup. Each item
        may be a ``Theme`` instance, a dictionary matching the theme schema,
        or a file path to a ``.toml`` or ``.json`` theme file.
    light_theme : str, default=DEFAULT_LIGHT_THEME
        Identifier of the designated light theme, used by ``toggle_dark_light()``
        and the automatic ``"system"`` theme mapping.
    dark_theme : str, default=DEFAULT_DARK_THEME
        Identifier of the designated dark theme, used by ``toggle_dark_light()``
        and the automatic ``"system"`` theme mapping.
    settings_key : str, default="theme/active_theme"
        Key path used when saving and restoring theme preference in ``QSettings``.
    auto_save : bool, default=True
        Whether to automatically call ``save_state()`` when ``set_theme()`` is
        invoked.
    apply_on_init : bool, default=True
        Whether to immediately apply the initial theme to ``QApplication``
        during construction.
    style_mode : StyleMode or str, default=StyleMode.FULL
        Styling level to configure on the internal ``StyleSheetBuilder``
        (``"full"``, ``"minimal"``, or ``"palette"``).
    density : Density or str, default=Density.NORMAL
        UI density preset applied to the QSS stylesheet.
    sync_plot_defaults : bool, default=False
        If ``True``, automatically updates global defaults for already-imported
        plotting libraries (``pyqtgraph.setConfigOptions`` / ``matplotlib.rcParams``)
        whenever a theme is applied.
    settings : PySide6.QtCore.QSettings or None, default=None
        Custom ``QSettings`` instance for persistence. If ``None``, defaults
        to a standard application-level ``QSettings()``.
    parent : PySide6.QtCore.QObject or None, default=None
        Parent ``QObject`` ownership.

    Attributes
    ----------
    theme_changed : PySide6.QtCore.Signal
        Qt signal emitted when the active theme is changed, sending the theme
        identifier as a string argument.
    theme : Theme
        Currently active ``Theme`` instance.
    available_themes : list[str]
        List of all currently registered theme identifiers (including ``"system"``).
    stylesheet : str
        Currently applied QSS stylesheet string.
    style_mode : StyleMode
        Currently configured stylesheet rendering mode.
    density : Density
        Currently configured UI density preset.

    Raises
    ------
    TypeError
        If no running ``QApplication`` instance is detected.
    KeyError
        If ``dark_theme``, ``light_theme``, or ``initial_theme`` is not registered
        or if ``"system"`` is passed as the base dark/light theme.

    Notes
    -----
    The manager automatically installs a ``ThemedProxyStyle`` wrapping Qt's
    ``Fusion`` style onto the running ``QApplication``. It also registers an
    event filter on the application to ensure clean widget polish and tree view
    layout recalculation.

    Examples
    --------
    >>> import sys
    >>> from PySide6.QtWidgets import QApplication
    >>> from qthemer import ThemeManager
    >>> app = QApplication.instance() or QApplication(sys.argv)
    >>> manager = ThemeManager(initial_theme="catppuccin_mocha")
    >>> manager.theme.name
    'catppuccin_mocha'
    >>> manager.set_theme("catppuccin_latte")
    True
    """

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
        density: Density | str = Density.NORMAL,
        sync_plot_defaults: bool = False,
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

        self._stylesheet_builder = StyleSheetBuilder(
            style_mode=style_mode, density=density
        )

        self._settings = QSettings() if settings is None else settings
        self._settings_key = settings_key
        self._auto_save = auto_save
        self._sync_plot_defaults = sync_plot_defaults
        self._repolishing: bool = False
        self._bound_icons: weakref.WeakKeyDictionary[
            QAction | QAbstractButton | QSystemTrayIcon,
            IconSource | tuple[QIcon, QIcon] | tuple[IconSource, str],
        ] = weakref.WeakKeyDictionary()
        self._bound_plots: weakref.WeakKeyDictionary[Any, dict[str, Any]] = (
            weakref.WeakKeyDictionary()
        )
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

        # Install proxy style only after _theme is initialized so existing
        # widgets receiving StyleChange can safely query standardIcon().
        self._proxy_style = ThemedProxyStyle(self, base_style="Fusion")
        app.setStyle(self._proxy_style)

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
        """Theme : Currently active ``Theme`` instance."""
        return self._theme

    @property
    def available_themes(self) -> list[str]:
        """list[str] : All registered theme identifiers (including ``"system"``)."""
        return list(self._themes.keys())

    @property
    def stylesheet(self) -> str:
        """Currently applied QSS stylesheet string."""
        return self._applied_stylesheet

    @property
    def style_mode(self) -> StyleMode:
        """StyleMode : Active QSS mode (``FULL``, ``MINIMAL``, or ``PALETTE``)."""
        return self._stylesheet_builder.style_mode

    @property
    def density(self) -> Density:
        """Density : Active UI density preset (``COMPACT``, ``NORMAL``, etc.)."""
        return self._stylesheet_builder.density

    def set_style_mode(self, mode: StyleMode | str) -> bool:
        """Change the QSS styling mode for the application and re-apply styling.

        Parameters
        ----------
        mode : StyleMode or str
            New styling mode to apply (``"full"``, ``"minimal"``, or ``"palette"``).

        Returns
        -------
        bool
            ``True`` if the style mode was changed and applied; ``False`` if
            ``mode`` is already the active style mode.

        Raises
        ------
        ValueError
            If ``mode`` is not a valid ``StyleMode`` value.

        Examples
        --------
        >>> manager.set_style_mode(StyleMode.MINIMAL)
        True
        >>> manager.set_style_mode(StyleMode.MINIMAL)
        False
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

    def set_density(self, density: Density | str) -> bool:
        """Change the UI density preset for the application and re-apply styling.

        Parameters
        ----------
        density : Density or str
            New density preset (``"compact"``, ``"normal"``, or ``"comfortable"``).

        Returns
        -------
        bool
            ``True`` if the density preset was changed and applied; ``False`` if
            ``density`` is already active.

        Raises
        ------
        ValueError
            If ``density`` is not a valid ``Density`` value.
        """
        resolved = Density(density) if isinstance(density, str) else density
        if resolved == self._stylesheet_builder.density:
            return False
        previous_density = self._stylesheet_builder.density
        self._stylesheet_builder.density = resolved
        try:
            self._apply_theme()
        except Exception:
            self._stylesheet_builder.density = previous_density
            raise
        self.theme_changed.emit(self.theme.name)
        return True

    # =========================================================================
    # Theme registration and fetching
    # =========================================================================

    def register_theme(
        self,
        theme: Theme | dict[str, Any] | str | Path,
        *,
        overwrite: bool = True,
    ) -> Theme:
        """Register a custom theme from an object, dictionary, or file path.

        If the registered theme matches the currently active theme (or updates
        the backing theme for ``"system"`` mode), the application is
        immediately re-styled.

        Parameters
        ----------
        theme : Theme or dict[str, Any] or str or pathlib.Path
            ``Theme`` instance, raw dictionary conforming to the theme schema,
            or path to a ``.toml`` or ``.json`` theme file.
        overwrite : bool, default=True
            If ``False``, raises ``ValueError`` when a theme with the same name
            has already been registered.

        Returns
        -------
        Theme
            The validated and registered ``Theme`` instance.

        Raises
        ------
        TypeError
            If ``theme`` is not a ``Theme``, dictionary, string, or ``Path``.
        ValueError
            If ``theme.name`` is ``"system"`` (reserved keyword), or if
            ``overwrite`` is ``False`` and the theme name already exists.

        Examples
        --------
        >>> my_theme = manager.register_theme({
        ...     "name": "dark_slate",
        ...     "display_name": "Dark Slate",
        ...     "is_dark": True,
        ...     "tokens": {
        ...         "surface": {
        ...             "window": "#1e222a",
        ...             "inset": "#1b1f27",
        ...             "control": "#282c34",
        ...             "border": "#3b4048",
        ...         },
        ...         "text": {
        ...             "primary": "#abb2bf",
        ...             "muted": "#5c6370",
        ...             "disabled": "#4b5263",
        ...         },
        ...         "accent": {
        ...             "primary": "#61afef",
        ...             "text": "#ffffff",
        ...             "selection": "#3e4451",
        ...         },
        ...         "status": {
        ...             "success": "#98c379",
        ...             "warning": "#e5c07b",
        ...             "error": "#e06c75",
        ...         },
        ...     },
        ... })
        >>> "dark_slate" in manager.available_themes
        True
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
        """Retrieve a registered ``Theme`` instance by name.

        Parameters
        ----------
        name : str
            Theme identifier (e.g. ``"catppuccin_mocha"``, ``"system"``).

        Returns
        -------
        Theme
            Matching ``Theme`` instance.

        Raises
        ------
        KeyError
            If ``name`` is not registered in the manager.
        """
        if name not in self._themes:
            raise KeyError(f"Unknown theme: {name!r}")
        return self._themes[name]

    # =========================================================================
    # Theme switching and application
    # =========================================================================

    def set_theme(self, name: str, *, force: bool = False) -> bool:
        """Switch the active theme and apply it across the application.

        Updates ``QApplication`` palette and stylesheet, re-renders all bound
        icons, emits ``theme_changed``, and optionally saves the preference to
        ``QSettings`` if ``auto_save`` is enabled.

        Parameters
        ----------
        name : str
            Registered theme identifier (e.g. ``"catppuccin_mocha"``, ``"system"``).
        force : bool, default=False
            If ``True``, re-applies the theme even if it is already active.

        Returns
        -------
        bool
            ``True`` if the theme was applied, ``False`` if ``name`` was already
            active and ``force`` was ``False``.

        Raises
        ------
        KeyError
            If ``name`` is not a registered theme.

        Examples
        --------
        >>> manager.set_theme("catppuccin_latte")
        True
        >>> manager.set_theme("catppuccin_latte")
        False
        >>> manager.set_theme("catppuccin_latte", force=True)
        True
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
        self,
        theme: Theme | None = None,
        app: QApplication | None = None,
    ) -> None:
        """Apply a theme's palette, proxy style, and stylesheet to ``QApplication``.

        Parameters
        ----------
        theme : Theme or None, default=None
            Theme to apply. If ``None``, uses ``self._theme``.
        app : PySide6.QtWidgets.QApplication or None, default=None
            Target ``QApplication`` instance. If ``None``, uses
            ``QApplication.instance()``.

        Notes
        -----
        This internal method executes the full application re-skin pipeline:
        1. Generates ``QPalette`` via ``build_palette()``.
        2. Compiles QSS via ``StyleSheetBuilder.build()``.
        3. Updates cached theme reference ``self._theme``.
        4. Re-renders all bound icons via ``_refresh_bound_icons()``.
        5. Calls ``QApplication.setPalette()`` and ``QApplication.setStyleSheet()``.
        6. Schedules delayed layout for all item views to recalculate heights.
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

        if self._sync_plot_defaults:
            _sync_plot_defaults(self._theme)
        self._refresh_bound_plots()

        for widget in target_app.allWidgets():
            if isinstance(widget, QAbstractItemView):
                widget.scheduleDelayedItemsLayout()
                widget.doItemsLayout()

    def apply_theme_to_widget(
        self,
        widget: QWidget,
        theme_name: str | None = None,
    ) -> None:
        """Apply a theme's palette, proxy style, and QSS locally to a specific widget.

        Styles a standalone widget or sub-tree (such as a preview window or
        dialog) without affecting the global ``QApplication`` theme.

        Parameters
        ----------
        widget : PySide6.QtWidgets.QWidget
            Target widget or window to style locally.
        theme_name : str or None, default=None
            Theme identifier to apply. If ``None``, applies the manager's
            currently active theme.

        Notes
        -----
        Installs an isolated ``ThemedProxyStyle`` child on ``widget`` to ensure
        standard icons queried by children use the target theme rather than the
        global application theme. Also propagates the ``QPalette`` to all child
        widgets and enables ``autoFillBackground``.

        Examples
        --------
        >>> preview_widget = QWidget()
        >>> manager.apply_theme_to_widget(preview_widget, "catppuccin_latte")
        """
        theme: Theme = self.get_theme(theme_name) if theme_name else self.theme
        palette = build_palette(theme.tokens)
        stylesheet = self._stylesheet_builder.build(theme)

        style = widget.findChild(
            ThemedProxyStyle, options=Qt.FindChildOption.FindDirectChildrenOnly
        )
        children = widget.findChildren(QWidget)
        if style is not None:
            style.set_theme(theme)

        else:
            style = ThemedProxyStyle(manager=self, theme=theme, base_style="Fusion")
            style.setParent(widget)  # Ensure style is not garbage-collected

            widget.setStyleSheet("")
            widget.setStyle(style)
            for child in children:
                child.setStyle(style)

        widget.setStyleSheet(stylesheet)
        widget.setAutoFillBackground(True)
        widget.setPalette(palette)
        for child in children:
            child.setPalette(palette)

        for child in widget.findChildren(QAbstractItemView):
            child.scheduleDelayedItemsLayout()
            child.doItemsLayout()

        widget.update()

    def set_stylesheet(self, stylesheet: str | None = None) -> None:
        """Set or reset a custom QSS template for the application.

        Parameters
        ----------
        stylesheet : str or None, default=None
            Custom QSS template string containing ``$token`` placeholders to
            override the built-in stylesheet across future theme changes, or
            ``None`` to restore the default bundled template. Only utilized when
            ``style_mode`` is ``StyleMode.FULL``.

        Raises
        ------
        Exception
            If parsing or applying the new stylesheet fails, restoring the
            previous stylesheet template automatically.

        Examples
        --------
        >>> manager.set_stylesheet("QWidget { font-size: $font_size_m; }")
        >>> manager.set_stylesheet(None)  # Revert to built-in template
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
        """Construct the dynamic ``"system"`` theme mapping from OS preferences.

        Returns
        -------
        Theme
            A ``Theme`` instance named ``"system"`` whose tokens and palette
            mirror either ``dark_theme`` or ``light_theme`` depending on the
            host OS appearance.
        """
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
        """Toggle between the configured dark and light themes.

        If the currently active theme has ``is_dark=True``, switches to
        ``light_theme``; otherwise switches to ``dark_theme``.

        Returns
        -------
        str
            The identifier of the newly activated theme.

        Examples
        --------
        >>> manager.set_theme("catppuccin_mocha")  # Dark theme
        True
        >>> manager.toggle_dark_light()
        'catppuccin_latte'
        >>> manager.toggle_dark_light()
        'catppuccin_mocha'
        """
        target = self._light_theme_name if self.theme.is_dark else self._dark_theme_name
        self.set_theme(target)
        return target

    # =========================================================================
    # Persistence
    # =========================================================================

    def save_state(self) -> None:
        """Persist the currently active theme identifier to ``QSettings``.

        Writes the active theme's name under ``settings_key`` and flushes the
        settings store to disk.
        """
        self._settings.setValue(self._settings_key, self.theme.name)
        self._settings.sync()

    def restore_state(self, default_theme: str = DEFAULT_DARK_THEME) -> str:
        """Restore and apply the saved theme identifier from ``QSettings``.

        If no valid setting exists or if the saved identifier is not among the
        registered themes, falls back to ``default_theme``.

        Parameters
        ----------
        default_theme : str, default=DEFAULT_DARK_THEME
            Fallback theme identifier if no preference is saved in ``QSettings``
            or the saved theme is unrecognized.

        Returns
        -------
        str
            The identifier of the restored and applied theme.

        Raises
        ------
        KeyError
            If ``default_theme`` is not among the registered themes.

        Examples
        --------
        >>> restored = manager.restore_state()
        >>> restored in manager.available_themes
        True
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
        """Slot invoked when host OS switches between dark and light appearance.

        Re-evaluates the ``"system"`` theme and updates the application if the
        active theme is ``"system"``.

        Parameters
        ----------
        _scheme : object, default=None
            Qt color scheme change payload (unused).
        """
        system_theme = self._build_system_theme()
        if self.theme.name == "system":
            self._apply_theme(system_theme)
            self._themes["system"] = system_theme
            self.theme_changed.emit("system")
        else:
            self._themes["system"] = system_theme

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        """Filter ``QApplication`` events for repolishing and tree view layouts.

        - Catches ``DynamicPropertyChange`` on widgets to re-polish them when
          custom QSS properties change (ignoring internal ``_qthemer_`` flags).
        - Catches ``Show`` events on ``QTreeView`` to enforce item layout height
          calculation.

        Parameters
        ----------
        watched : PySide6.QtCore.QObject
            The Qt object that received the event.
        event : PySide6.QtCore.QEvent
            The event being delivered.

        Returns
        -------
        bool
            Returns the result of ``super().eventFilter(watched, event)``.
        """
        if (
            event.type() == QEvent.Type.DynamicPropertyChange
            and isinstance(watched, QWidget)
            and not self._repolishing
        ):
            prop_name = bytes(event.propertyName())  # type: ignore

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

        Queries ``QGuiApplication.styleHints().colorScheme()``.

        Parameters
        ----------
        default : bool, default=True
            Fallback value returned if no ``QGuiApplication`` is available or
            if the OS reports an unknown color scheme.

        Returns
        -------
        bool
            ``True`` if the OS color scheme is dark, ``False`` if light.

        Examples
        --------
        >>> isinstance(ThemeManager.detect_system_dark_mode(), bool)
        True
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

    def get_icon(
        self,
        source: IconSource,
        *,
        color: str = "text.primary",
    ) -> QIcon:
        """Resolve and return a ``QIcon`` for an icon source using the active theme.

        Renders a native vector ``QIcon`` matching the current theme's palette.
        Supports standard Qt pixmaps, bundled SVG names, custom file paths,
        dark/light pairs, and factory callables.

        Parameters
        ----------
        source : IconSource
            Standard Qt pixmap enum (``QStyle.StandardPixmap``), external SVG
            file path (``pathlib.Path``), bundled icon template name (``str``),
            explicit ``(dark_icon, light_icon)`` tuple pair, or factory callable
            accepting a ``Theme`` and returning a ``QIcon``.
        color : str, default="text.primary"
            Semantic color token used when tinting SVG templates (e.g.
            ``"text.primary"``, ``"accent.primary"``, ``"status.error"``).
            Ignored if ``source`` is a ``StandardPixmap``, tuple pair, or callable.

        Returns
        -------
        PySide6.QtGui.QIcon
            The resolved vector icon object ready for use with widgets or
            ``QApplication.setWindowIcon()``.

        Examples
        --------
        >>> # Get a themed icon for an external SVG
        >>> icon = manager.get_icon(Path("assets/laser.svg"), color="status.error")
        >>> app.setWindowIcon(icon)
        >>> # Get a standard Qt pixmap icon
        >>> info_icon = manager.get_icon(QStyle.StandardPixmap.SP_MessageBoxInformation)
        """
        spec = (source, color) if isinstance(source, (str, Path)) else source
        return self._resolve_icon(spec)

    def bind_icon(
        self,
        target: QAction | QAbstractButton | QSystemTrayIcon,
        source: IconSource | None = None,
        *,
        color: str = "text.primary",
        dark: QIcon | None = None,
        light: QIcon | None = None,
    ) -> None:
        """Bind an icon to a button, action, or system tray icon for auto-updating.

        Sets the target's icon immediately and automatically updates it whenever
        the active theme changes (including dark/light toggle and OS color scheme
        switches).

        Uses a weak-reference dictionary so destroyed widgets, actions, or tray
        icons are cleaned up automatically without leaking memory or dangling signals.

        Parameters
        ----------
        target : QAction or QAbstractButton or QSystemTrayIcon
            UI control receiving the icon.
        source : IconSource or None, default=None
            Icon specification to bind:
            - ``QStyle.StandardPixmap``: Standard Qt system icon.
            - ``pathlib.Path``: External SVG file on disk (recolored via ``color``).
            - ``str``: Name of a bundled SVG template (recolored via ``color``).
            - ``Callable[[Theme], QIcon]``: Custom icon factory.
            - ``tuple[QIcon, QIcon]``: Explicit dark and light icon pair.
        color : str, default="text.primary"
            Semantic color token used when tinting SVG templates.
        dark : PySide6.QtGui.QIcon or None, optional
            Icon to display when the active theme is dark (used together with
            ``light``).
        light : PySide6.QtGui.QIcon or None, optional
            Icon to display when the active theme is light (used together with
            ``dark``).

        Raises
        ------
        ValueError
            If neither ``source`` nor both ``dark`` and ``light`` icons are provided.

        Notes
        -----
        The bound icon is stored in a ``weakref.WeakKeyDictionary``. When the
        target object is garbage collected by Python or destroyed by Qt, it is
        automatically removed from tracking.

        Examples
        --------
        >>> from PySide6.QtWidgets import QPushButton, QStyle, QSystemTrayIcon
        >>> from pathlib import Path
        >>>
        >>> # Standard Qt system pixmap
        >>> button = QPushButton("Info")
        >>> manager.bind_icon(button, QStyle.StandardPixmap.SP_MessageBoxInformation)
        >>>
        >>> # External custom SVG path with status color
        >>> laser_btn = QPushButton("Laser")
        >>> manager.bind_icon(laser_btn, Path("icons/laser.svg"), color="status.error")
        >>>
        >>> # System Tray Icon (tracks OS dark/light menu bars)
        >>> tray = QSystemTrayIcon()
        >>> manager.bind_icon(tray, Path("icons/tray.svg"))
        """
        if dark is not None and light is not None:
            spec = (dark, light)

        elif source is not None:
            spec: IconSource | tuple[IconSource, str] = (
                (source, color) if isinstance(source, (str, Path)) else source
            )
        else:
            raise ValueError(
                "Must provide either 'source' or both 'dark' and 'light' icons."
            )

        self._bound_icons[target] = spec
        target.setIcon(self._resolve_icon(spec))

    def unbind_icon(
        self,
        target: QAction | QAbstractButton | QSystemTrayIcon,
    ) -> None:
        """Unbind a previously registered icon target from auto-updating.

        Parameters
        ----------
        target : QAction or QAbstractButton or QSystemTrayIcon
            Target previously passed to ``bind_icon()``.

        Examples
        --------
        >>> manager.unbind_icon(button)
        >>> manager.unbind_icon(tray)
        """
        self._bound_icons.pop(target, None)

    def _refresh_bound_icons(self) -> None:
        """Re-render all active bound icons with the newly applied theme.

        Iterates over registered targets, applying fresh icons from the proxy
        style and safely discarding any underlying C++ objects that were deleted
        by Qt.
        """
        for target, spec in list(self._bound_icons.items()):
            try:
                target.setIcon(self._resolve_icon(spec))
            except RuntimeError:
                # Underlying C++ object was deleted by Qt
                self._bound_icons.pop(target, None)

    def _resolve_icon(self, spec: Any) -> QIcon:
        """Resolve an icon specification against the currently active theme.

        Parameters
        ----------
        spec : Any
            Specification tuple, callable, ``StandardPixmap``, or
            ``(dark, light)`` pair.

        Returns
        -------
        PySide6.QtGui.QIcon
            Constructed vector ``QIcon`` matching the theme.
        """
        # 1. Custom callable factory: lambda theme: QIcon(...)
        if callable(spec):
            return spec(self.theme)

        # 2. Dark / Light QIcon pair
        if isinstance(spec, tuple) and len(spec) == 2 and isinstance(spec[0], QIcon):
            dark_icon, light_icon = spec
            return dark_icon if self.theme.is_dark else light_icon

        # 3. SVG name or file path with a color token: ("sun", "accent.primary")
        if isinstance(spec, tuple) and len(spec) == 2:
            icon_name_or_path, color_token = spec
            hex_color = self.theme.get_color(color_token)
            # Both bundled names AND external Paths go through the vector cache!
            cached_path = get_colored_icon_path(icon_name_or_path, hex_color)
            return QIcon(cached_path)

        # 4. QStyle.StandardPixmap enum
        if isinstance(spec, QStyle.StandardPixmap):
            return self._proxy_style.standardIcon(spec)

        return QIcon()

    # =========================================================================
    # Plot binding & global plot defaults
    # =========================================================================

    def bind_plot(
        self,
        target: Any,
        *,
        recolor_traces: bool = False,
        **options: Any,
    ) -> None:
        """Bind a PyQtGraph, Matplotlib, or custom-adapted plot for auto-retheming.

        Immediately applies the active theme to ``target`` and automatically
        re-applies it on every subsequent theme change (including dark/light
        toggles and OS color scheme switches).

        Uses a weak-reference dictionary so closed or deleted plots are cleaned
        up automatically without leaking memory.

        Parameters
        ----------
        target : Any
            Live plot target such as a ``pyqtgraph.PlotWidget``,
            ``pyqtgraph.GraphicsLayoutWidget``, ``pyqtgraph.PlotItem``,
            ``FigureCanvasQTAgg``, ``matplotlib.figure.Figure``,
            ``matplotlib.axes.Axes``, ``NavigationToolbar2QT``, or any object
            handled by a registered :class:`~qthemer.plots.PlotAdapter`.
        recolor_traces : bool, default=False
            Whether to update existing curve/line colors to follow
            ``theme.tokens.plot.trace_colors`` when themes switch.
        **options : Any
            Additional backend-specific keyword arguments forwarded to the
            matching plot adapter (e.g., ``match_window_bg=False`` for Matplotlib).

        Raises
        ------
        TypeError
            If no plot adapter recognizes ``target``.

        Examples
        --------
        >>> manager.bind_plot(plot_widget)
        >>> manager.bind_plot(mpl_canvas, recolor_traces=True)
        """
        opts: dict[str, Any] = {"recolor_traces": recolor_traces, **options}
        apply_plot_theme(target, self.theme, **opts)
        self._bound_plots[target] = opts

    def unbind_plot(self, target: Any) -> None:
        """Unbind a previously bound plot target from automatic theme updates.

        Parameters
        ----------
        target : Any
            Plot object previously passed to :meth:`bind_plot`.
        """
        self._bound_plots.pop(target, None)

    def trace_pen(self, target: int | Any, **pen_kwargs: Any) -> Any:
        """Construct a PyQtGraph ``QPen`` from the active theme's trace palette.

        Convenience wrapper around :func:`qthemer.plots.pyqtgraph.trace_pen`
        using ``self.theme``.

        Parameters
        ----------
        target : int or pyqtgraph.PlotWidget or pyqtgraph.PlotItem
            Zero-based series index (wrapping modulo palette length), or a
            ``PlotWidget`` / ``PlotItem`` whose existing curve count selects
            the next trace color automatically.
        **pen_kwargs : Any
            Additional keyword arguments forwarded to ``pyqtgraph.mkPen``
            (e.g., ``width=2``, ``style=Qt.PenStyle.DashLine``).

        Returns
        -------
        PySide6.QtGui.QPen
            Configured pen ready to pass to ``plot(..., pen=...)``.
        """
        return _trace_pen(self.theme, target, **pen_kwargs)

    def sync_plot_defaults(
        self,
        *,
        pyqtgraph: bool | None = None,
        matplotlib: bool | None = None,
        antialias: bool | None = None,
        match_window_bg: bool = True,
        theme_savefig: bool = False,
    ) -> None:
        """Synchronize global PyQtGraph and Matplotlib defaults with the active theme.

        By default (``None``), only libraries already imported in the current
        process are updated. Pass ``True`` to explicitly import and configure a
        library, or ``False`` to skip it.

        Parameters
        ----------
        pyqtgraph : bool or None, default=None
            Whether to configure ``pyqtgraph.setConfigOptions``.
        matplotlib : bool or None, default=None
            Whether to update ``matplotlib.rcParams``.
        antialias : bool or None, default=None
            Passed to :func:`qthemer.plots.pyqtgraph.configure_pyqtgraph`.
        match_window_bg : bool, default=True
            Passed to Matplotlib ``rcParams`` generation.
        theme_savefig : bool, default=False
            Passed to Matplotlib ``rcParams`` generation.
        """
        _sync_plot_defaults(
            self.theme,
            pyqtgraph=pyqtgraph,
            matplotlib=matplotlib,
            antialias=antialias,
            match_window_bg=match_window_bg,
            theme_savefig=theme_savefig,
        )

    def _refresh_bound_plots(self) -> None:
        """Re-apply the active theme to all bound plots, dropping deleted Qt objects."""
        for target, opts in list(self._bound_plots.items()):
            try:
                apply_plot_theme(target, self.theme, **opts)
            except RuntimeError:
                # Underlying C++ Qt widget was deleted
                self._bound_plots.pop(target, None)
