# qthemer

Here is the proposed architecture, package layout, and step-by-step development
roadmap for **`qthemer`**.

---

## 1. Package File & Directory Layout

Your repository is already initialized with a `src/` layout using `uv_build`
([pyproject.toml](file:///Users/nicky/code/personal/qthemer/pyproject.toml)).
Extending
[`src/qthemer/`](file:///Users/nicky/code/personal/qthemer/src/qthemer/__init__.py)
with a clean separation of data models, styling engine, persistence, and UI
controls gives us:

```text
qthemer/
├── pyproject.toml
├── README.md
├── src/
│   └── qthemer/
│       ├── __init__.py          # Public API exports (ThemeManager, ColorTokens, Theme, UI widgets)
│       ├── py.typed             # PEP 561 marker (already present)
│       ├── tokens.py            # ColorTokens & Theme dataclasses + JSON/dict serialization
│       ├── builtins.py          # Built-in themes: Modern Dark, Clean Light, System Default
│       ├── palette.py           # Translates ColorTokens -> QPalette (Active, Inactive, Disabled)
│       ├── stylesheet.py        # Generates targeted QSS from ColorTokens (docks, tabs, scrollbars, etc.)
│       ├── manager.py           # Core ThemeManager QObject (signals, registry, QSettings, widget hooks)
│       └── widgets.py           # ThemeSelectionWidget, ThemeMenu, and quick-toggle QAction
└── tests/
    ├── conftest.py              # Shared pytest-qt fixtures & isolated QSettings fixture
    ├── test_tokens.py           # Unit tests for token validation, dict/JSON loading, QColor conversion
    ├── test_palette_qss.py      # Tests for QPalette role mapping and QSS template interpolation
    ├── test_manager.py          # Tests for runtime switching, theme_changed signal, and persistence
    └── test_widgets.py          # pytest-qt tests for combo box, menu action group, and shortcut toggle
```

---

## 2. Core Architectural Design

```mermaid
flowchart LR
    subgraph Data["1. Theme Definition (tokens.py / builtins.py)"]
        T["Theme + ColorTokens\n(Immutable Dataclass)"]
        JSON["Custom JSON / Dict"] --> T
    end

    subgraph Engine["2. Styling Engine (manager.py)"]
        TM["ThemeManager (QObject)"]
        PAL["palette.py\nbuild_palette(tokens)"]
        QSS["stylesheet.py\nbuild_stylesheet(tokens)"]
        SET["QSettings\nPersistence"]
    end

    subgraph Targets["3. Application & Workbench Consumers"]
        QAPP["QApplication\nFusion Style + QPalette + QSS"]
        SIG["theme_changed Signal(str)"]
        SCI["Scientific Widgets\n(pyqtgraph, matplotlib, console)"]
        UI["UI Controls (widgets.py)\nThemeMenu / ThemeSelectionWidget"]
    end

    T --> TM
    TM --> PAL --> QAPP
    TM --> QSS --> QAPP
    TM <--> SET
    TM --> SIG --> SCI
    UI <--> TM
```

### How We Balance `Fusion` + `QPalette` + Targeted QSS + Color Tokens

A common pitfall in Qt theming is writing a 2,000-line global QSS file that overrides every widget class. That breaks native `Fusion` animations, causes high-DPI sizing glitches in scientific dock layouts, and makes `QPalette` lookups unreliable.

Instead, `qthemer` uses a **3-layer hybrid architecture**:

#### Layer 1: Semantic `ColorTokens` (Single Source of Truth)

Every `Theme` holds an immutable `ColorTokens` dataclass of hex strings (`#RRGGBB`), grouped into:
- **Surfaces**: `background` (window), `surface` (base/inputs/plots), `surface_alt` (alternating rows/headers), `border`.
- **Typography**: `text`, `text_muted`, `text_disabled`.
- **Interactive / Accent**: `accent`, `accent_hover`, `accent_text`, `selection`.
- **Semantic Status**: `success`, `warning`, `error` (useful for instrument interlocks and log viewers).
- **Scientific Plot / Canvas Palette**: `plot_bg`, `plot_fg`, `plot_grid`, and `trace_colors: tuple[str, ...]` so `pyqtgraph`, `matplotlib`, or custom `QPainter` camera overlays can pull synchronized colors via `manager.get_color("plot_bg")` or `manager.get_qcolor("accent")`.

#### Layer 2: `Fusion` Style + Full `QPalette` Mapping

When `ThemeManager.apply_theme()` runs:
1. It ensures `QApplication.setStyle("Fusion")` is active (consistent cross-platform rendering on macOS, Linux, and Windows).
2. `build_palette(tokens)` constructs a `QPalette` populating `Active`, `Inactive`, and `Disabled` color groups across all standard roles (`Window`, `WindowText`, `Base`, `AlternateBase`, `Text`, `Button`, `ButtonText`, `BrightText`, `Highlight`, `HighlightedText`, `ToolTipBase`, `ToolTipText`, `PlaceholderText`, `Link`, and 3D bevel roles `Light`, `Mid`, `Dark`).
3. This handles **85% of standard Qt widgets** natively with zero CSS overhead.

#### Layer 3: Targeted Micro-QSS for Workbench Polish
`Fusion` alone leaves `QDockWidget` title bars, `QTabBar`, `QSplitter` handles, and `QScrollBar` looking slightly dated
- `build_stylesheet(tokens)` generates a **minimal, targeted QSS string** using token interpolation solely for:
  - `QDockWidget` & `QTabWidget::pane` / `QTabBar::tab` (clean borders and active tab indicator).
  - `QSplitter::handle` (subtle divider lines between console/plots/camera views).
  - `QScrollBar:vertical` / `QScrollBar:horizontal` (slim modern scrollbars).
  - `QToolTip` (crisp 1px border matching the theme).
- For **per-widget theme application** (`apply_theme_to_widget(widget)`), `ThemeManager` sets the widget's local `QPalette` and local QSS, and calls `style().unpolish(widget)` / `style().polish(widget)` + `widget.update()` so changes take effect immediately at runtime.

#### Layer 4: Reactive Hooks for Custom & Third-Party Widgets
- **Signal**: `theme_changed = Signal(str)` emits the active theme name whenever a theme changes.
- **Callback / Decorator Hook**: `manager.register_widget(widget, callback)` connects `theme_changed` to a custom callback (e.g., `plot_widget.setBackground(manager.get_color("plot_bg"))`), automatically invokes it once upon registration, and disconnects cleanly when the widget is destroyed (`widget.destroyed`) to prevent memory leaks.

---

## 3. Step-by-Step Development Roadmap

We will build and verify `qthemer` in **5 incremental phases**, testing each layer with `pytest` and `pytest-qt` before moving to the next:

1. **Phase 1 — Project Dependencies & Data Models (`tokens.py` & `builtins.py`)**
   - Configure `pyproject.toml` with `PySide6`, `pytest`, and `pytest-qt`.
   - Implement `ColorTokens` and `Theme` dataclasses with hex color validation, `to_dict()` / `from_dict()`, and JSON loader helpers.
   - Define the built-in themes: **`dark`** (Catppuccin Mocha inspired), **`light`** (Catppuccin Latte / Clean Slate inspired), and **`system`** (detects OS color scheme via `QGuiApplication.styleHints().colorScheme()` with fallback).
   - *Verify*: Run `tests/test_tokens.py`.

2. **Phase 2 — Palette & Stylesheet Generators (`palette.py` & `stylesheet.py`)**
   - Implement `build_palette(tokens: ColorTokens) -> QPalette` covering `Active`, `Inactive`, and `Disabled` states.
   - Implement `build_stylesheet(tokens: ColorTokens) -> str` for docks, tabs, splitters, scrollbars, and tooltips.
   - *Verify*: Run `tests/test_palette_qss.py`.

3. **Phase 3 — Core `ThemeManager` & Persistence (`manager.py`)**
   - Implement `ThemeManager(QObject)` with theme registry (`register_theme`, `load_theme_file`), runtime switching (`set_theme`, `toggle_dark_light`), token lookup (`get_color`, `get_qcolor`), `QSettings` persistence (`save_state`, `restore_state`), and `register_widget` / `apply_theme_to_widget`.
   - *Verify*: Run `tests/test_manager.py`.

4. **Phase 4 — UI Controls (`widgets.py`) & Public Exports (`__init__.py`)**
   - Implement `ThemeSelectionWidget(QWidget)` (synchronized `QComboBox`), `ThemeMenu(QMenu)` with exclusive `QActionGroup`, and `create_toggle_action(parent, shortcut="Ctrl+Shift+T")`.
   - Export the clean public API in `src/qthemer/__init__.py`.
   - *Verify*: Run `tests/test_widgets.py`.

5. **Phase 5 — Interactive Workbench Demo (Optional Verification Script)**
   - A small self-contained demo script or test fixture showing a `QMainWindow` with dockable mock plot/console/log widgets toggling themes live.

---

## Ready for Phase 1?

Before we write `tokens.py`, let's configure [pyproject.toml](file:///Users/nicky/code/personal/qthemer/pyproject.toml) so `PySide6`, `pytest`, and `pytest-qt` are installed in your environment.

> [!NOTE]
> Your `.python-version` is currently set to `3.14`. Double-check if `PySide6` wheels are available for Python 3.14 on your machine; if `uv sync` reports no matching `PySide6` wheel for 3.14, pinning `.python-version` and `requires-python` to `>=3.12` or `>=3.13` is recommended.

### Proposed changes to `pyproject.toml`:

```toml
[project]
name = "qthemer"
version = "0.1.0"
description = "Runtime dynamic PySide6 theme manager for modular scientific workbenches."
readme = "README.md"
authors = [
    { name = "Nicolás Vera Castillo", email = "nicolas.vera@uc.cl" }
]
requires-python = ">=3.12"
dependencies = [
    "PySide6>=6.6.0",
]

[dependency-groups]
dev = [
    "pytest>=8.0.0",
    "pytest-qt>=4.4.0",
]

[tool.pytest.ini_options]
testpaths = ["tests"]
qt_api = "pyside6"

[build-system]
requires = ["uv_build>=0.11.8,<0.12.0"]
build-backend = "uv_build"
```

Let me know if you'd like any adjustments to the directory structure or token design—or go ahead and update `pyproject.toml` (and run `uv sync`), and we'll jump straight into **Phase 1 (`tokens.py` & `builtins.py`)**!
