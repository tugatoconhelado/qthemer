# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-11-29

### Added
- **Core Theme Engine (`ThemeManager`)**: Zero-restart runtime theme switching across PySide6 applications and isolated widget subtrees, OS dark/light mode tracking (`"system"` theme), and `QSettings` persistence.
- **Pydantic Token Schema (`Theme`, `ColorTokens`)**: Immutable semantic color tokens (`surface`, `text`, `accent`, `status`, `plot`) with automatic fallback inheritance and `$palette` reference resolution from `.toml`, `.json`, or Python dicts.
- **Tiered Styling (`StyleMode`, `Density`)**: `FULL`, `MINIMAL`, and `PALETTE` styling modes paired with `COMPACT`, `NORMAL`, and `COMFORTABLE` UI density presets.
- **Dynamic Vector Icons (`ThemedProxyStyle`)**: Runtime SVG recoloring and disk caching for standard Qt pixmaps, bundled icon names, external SVG `Path`s, `(dark, light)` pairs, and callable factories via `get_icon()`, `bind_icon()`, and `clear_icon_cache()`.
- **8 Built-in Themes**: Catppuccin Mocha, Catppuccin Latte, Dracula, Gruvbox Dark, Nord, One Dark, Solarized Light, and Tokyo Night.
- **Drop-in UI Helpers**: `ThemeSelectorDialog`, `ThemePreviewWidget`, `StandardPixmapGallery`, `create_toggle_action()`, and `create_dialog_action()`.
- **Optional Scientific Plot Theming**: Lazy-imported `PyQtGraphAdapter` and `MatplotlibAdapter`, `apply_plot_theme()`, `ThemeManager.bind_plot()`, `sync_plot_defaults()`, `trace_pen()`, and extensible `PlotAdapter` registry.
- **Interactive Workbench Demo (`qthemer-demo`)**: Pure-Python demonstration application with live theme, style mode, and density controls plus a dockable theme inspector.

[0.1.0]: https://github.com/tugatoconhelado/qthemer/releases/tag/0.1.0
