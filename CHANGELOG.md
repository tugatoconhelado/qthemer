# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.2.3] - 2026-12-07

### Changed
- **`QFrame` Styling & Fused `QDockWidget` Cards (`StyleMode.FULL`)**: Added exact-class `.QFrame` rules in `template.qss` for `NoFrame`, `Box`, `Panel`, `WinPanel`, and `StyledPanel` across `Plain`, `Raised`, `Sunken`, and `:disabled` states without leaking onto `QFrame` subclasses. Rounded `QDockWidget::title` top corners, fused direct `QDockWidget > .QFrame` bordered cards seamlessly below the title bar, and added consistent bottom spacing for all direct `QDockWidget > .QFrame` containers (#20).
- **Demo Workbench & Preview (`qthemer-demo`, `ThemePreviewWidget`)**: Added live style repolishing when switching `QFrame.Shadow` in `ThemePreviewWidget`, expanded `QToolBox` with interactive controls and a direct `QPlainTextEdit` page, and added a tabified `Activity Log` dock alongside `Theme Inspector` (#20, #27).

### Fixed
- **Narrowed Container & `QToolBox` QSS Selectors**: Replaced broad `QScrollArea > QWidget > QWidget`, `QMdiSubWindow > QWidget`, and `QToolBox > QScrollArea > QWidget > QWidget` selectors with exact-class `.QWidget` so direct child editors/views retain their `surface_inset` fill, and narrowed `QToolBox QAbstractButton` to `QToolBox > QAbstractButton` so buttons inside `QToolBox` pages keep their natural height (#27).
- **Tabified `QDockWidget` `QTabBar` Spacing**: Matched top and bottom margins on `QMainWindow > QTabBar` and its tabs so the `surface_control` pill background no longer stretches into the bottom margin or touches the status bar (#27).

## [0.2.2] - 2026-12-07

### Fixed
- **Flush `QDockWidget` Alignment (`StyleMode.FULL`)**: Removed horizontal outer
margins and card corner radii on `QDockWidget::title` and dropped the `QDockWidget
> QWidget` selector in `template.qss` so plain `QWidget`s, custom `QWidget`
subclasses (e.g., `RichJupyterWidget`, `LogViewerWidget`), `QFrame` containers,
direct editors/views, and widgets with local stylesheets align cleanly with the
dock title bar across all densities. Flushed `QMainWindow > QTabBar` side margins
for tabified docks (#19).
- **`ThemeManager` Initialization Order**: Moved `ThemedProxyStyle` creation and
`QApplication.setStyle()` after theme validation and `self._theme` assignment so
instantiating `ThemeManager` while widgets already exist no longer raises
`AttributeError` in `standardIcon()`, and failed initializations leave
`QApplication.style()` untouched (#21).

### Changed
- **Faster Theme Preview Re-theming**: `ThemeManager.apply_theme_to_widget()` now
reuses an already-attached `ThemedProxyStyle` without redundantly clearing
stylesheets and re-running per-child `setStyle()` loops (~5× faster preview
switches), and `ThemeSelectorDialog._on_import_clicked()` avoids double-rendering
the preview on import (#22).
- **Demo Workbench (`qthemer-demo`)**: Added a **Frames & Dividers** showcase (all
`QFrame.Shape` values + interactive `QFrame.Shadow` selector) to
`ThemePreviewWidget`'s Structure tab and framed the Theme Inspector dock body in a
`QFrame`.


## [0.2.1] - 2026-11-29

### Changed
- Refined README and API docstring wording for general-purpose clarity.

## [0.2.0] - 2026-11-29

### Changed
- **BREAKING — Semantic Color Token Schema**:
  - `tokens.surface`: renamed `background` → `window`, `base` → `inset`, and `alt` → `control` (QSS variables updated to `$surface_window`, `$surface_inset`, and `$surface_control`).
  - `tokens.accent`: removed unused `hover` field and default validator (QSS hover states continue using `${accent_primary_hover}`).
  - `tokens.plot`: renamed `bg` → `background` and `fg` → `foreground` (with fallbacks updated to `surface.inset` and `surface.control`).
- **QToolBar & Layout Polish**:
  - Switched `QToolBar` to flat edge-to-edge bands with single inner dividers (`:top`, `:bottom`, `:left`, `:right`) matching `QMenuBar` and `QStatusBar`.
  - Replaced unthemed `QToolBar::handle` dots with bundled Lucide `grip_vertical` / `grip_horizontal` vector icons.
  - Replaced full-length `QMainWindow::separator` and `QSplitter::handle` bars with slim `3×28px` centered pill handles (`surface_border` at rest, `accent_primary` on hover/press) inside a matching `5px` track.
  - Updated `catppuccin_latte` surface colors to use official Catppuccin Latte palette tokens.

### Added
- **`ThemeSelectorDialog` & `create_dialog_action()`**: Added optional `import_dir` and `copy_imported` parameters for custom user theme directories and persistent theme imports (defaulting the file picker to `Path.home()` instead of `site-packages`).
- **Plotting Ergonomics**: Added `ThemeManager.trace_pen(target, **pen_kwargs)` convenience method and optional `antialias: bool | None = None` on `configure_pyqtgraph()` and `sync_plot_defaults()`.
- **Demo Workbench (`qthemer-demo`)**: Added a dedicated **Tabs** showcase page displaying side-by-side Standard and Closable nested `QTabWidget` stacks (`North → South → West → East`) with live `Document mode` and `Movable tabs` toggles, and enabled bottom docking on the Theme Inspector dock.

### Fixed
- **Graceful Theme Import Errors**: `ThemeSelectorDialog._on_import_clicked()` now catches invalid TOML/JSON, schema validation errors, reserved `"system"` names, and I/O errors with a `QMessageBox.warning` instead of raising unhandled exceptions.
- **QToolBar Overflow Button (`qt_toolbar_ext_button`)**: Added dedicated QSS rules and `ThemedProxyStyle.pixelMetric()` sizing (`PM_ToolBarExtensionExtent = 22`) so the overflow chevron stays crisp and unclipped across all density presets.
- **Closable `QTabBar` Sizing**: Tuned `QTabBar::close-button` and `PM_TabCloseIndicatorWidth/Height = 12` so closable tabs match the exact slim height of non-closable tabs across all density presets, with tighter close-side padding.

## [0.1.0] - 2026-11-29

### Added
- **Core Theme Engine (`ThemeManager`)**: Zero-restart runtime theme switching across PySide6 applications and isolated widget subtrees, OS dark/light mode tracking (`"system"` theme), and `QSettings` persistence.
- **Pydantic Token Schema (`Theme`, `ColorTokens`)**: Immutable semantic color tokens (`surface`, `text`, `accent`, `status`, `plot`) with automatic fallback inheritance and `$palette` reference resolution from `.toml`, `.json`, or Python dicts.
- **Tiered Styling (`StyleMode`, `Density`)**: `FULL`, `MINIMAL`, and `PALETTE` styling modes paired with `COMPACT`, `NORMAL`, and `COMFORTABLE` UI density presets.
- **Dynamic Vector Icons (`ThemedProxyStyle`)**: Runtime SVG recoloring and disk caching for standard Qt pixmaps, bundled icon names, external SVG `Path`s, `(dark, light)` pairs, and callable factories via `get_icon()`, `bind_icon()`, and `clear_icon_cache()`.
- **8 Built-in Themes**: Catppuccin Mocha, Catppuccin Latte, Dracula, Gruvbox Dark, Nord, One Dark, Solarized Light, and Tokyo Night.
- **Drop-in UI Helpers**: `ThemeSelectorDialog`, `ThemePreviewWidget`, `StandardPixmapGallery`, `create_toggle_action()`, and `create_dialog_action()`.
- **Optional Plot Theming**: Lazy-imported `PyQtGraphAdapter` and `MatplotlibAdapter`, `apply_plot_theme()`, `ThemeManager.bind_plot()`, `sync_plot_defaults()`, `trace_pen()`, and extensible `PlotAdapter` registry.
- **Interactive Workbench Demo (`qthemer-demo`)**: Pure-Python demonstration application with live theme, style mode, and density controls plus a dockable theme inspector.

[0.2.3]: https://github.com/tugatoconhelado/qthemer/compare/0.2.2...0.2.3
[0.2.2]: https://github.com/tugatoconhelado/qthemer/compare/0.2.1...0.2.2
[0.2.1]: https://github.com/tugatoconhelado/qthemer/compare/0.2.0...0.2.1
[0.2.0]: https://github.com/tugatoconhelado/qthemer/compare/0.1.0...0.2.0
[0.1.0]: https://github.com/tugatoconhelado/qthemer/releases/tag/0.1.0
