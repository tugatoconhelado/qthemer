# qthemer

**Runtime dynamic theme manager for PySide6 applications.**

`qthemer` enables seamless, instantaneous theme switching in PySide6 applications without requiring application restarts or widget reconstruction. It combines native `QPalette` configuration, modern Qt Style Sheet (QSS) generation, and a dynamic vector SVG proxy style that recolors standard Qt icons on the fly.

---

## Key Features

- ⚡ **Zero-Restart Runtime Switching**: Switch themes instantly across the entire application or target individual widgets and sub-trees in isolation.
- 🎨 **Tiered Styling Modes (`StyleMode`)**:
  - **`FULL`**: A complete, polished design system for modern desktop applications and workbenches.
  - **`MINIMAL`**: Styles workbench chrome (dock panels, tab bars, splitters, scrollbars, group boxes, headers) while preserving native widget metrics for buttons and text inputs.
  - **`PALETTE`**: Fast, stylesheet-free theming utilizing only native `QPalette` color roles and SVG vector icon recoloring.
- 🖼️ **Dynamic Vector SVG Proxy Style (`ThemedProxyStyle`)**: Replaces standard Qt pixmaps (message boxes, navigation chevrons, title bar controls, media buttons) with crisp vector SVG icons tinted to the active theme's tokens.
- 🌓 **Automatic OS Theme Synchronization**: Seamlessly responds to operating system dark and light mode shifts (`system` theme mode) via `QStyleHints`.
- 💾 **State Persistence**: Remembers user theme choices across sessions using `QSettings`.
- 🧩 **Semantic Color Tokens**: Strongly typed [Pydantic](https://docs.pydantic.dev/) models (`surface`, `text`, `accent`, `status`, `plot`) with automatic fallback resolution.
- 📦 **8 Built-in Themes**: Catppuccin Mocha, Catppuccin Latte, Dracula, Gruvbox, Nord, OneDark, Solarized Light, and Tokyo Night.
- 🛠️ **Drop-in UI Helpers**:
  - `ThemeSelectorDialog`: Modal theme manager with live isolated widget preview, theme switcher, and custom TOML/JSON theme import.
  - `create_toggle_action`: Menu or toolbar action with auto-syncing sun/moon icons for dark/light toggling.
  - `create_dialog_action`: One-line action to launch the theme selector dialog.
- 📈 **Scientific Plot Tokens**: Pre-configured background, foreground, grid, and multi-curve trace color palettes ready for `pyqtgraph` and `matplotlib`.

---

## Installation

`qthemer` requires **Python >= 3.14** and **PySide6 >= 6.12.0**.

Install via `pip`:

```bash
pip install qthemer
```

Or using `uv`:

```bash
uv add qthemer
```

---

## Quickstart

Here is a minimal, complete application featuring dynamic theme switching:

```python
import sys
from PySide6.QtWidgets import QApplication, QMainWindow, QPushButton, QVBoxLayout, QWidget
from qthemer import ThemeManager, create_dialog_action, create_toggle_action


def main() -> None:
    app = QApplication(sys.argv)

    # 1. Initialize ThemeManager (automatically installs proxy style and themes app)
    manager = ThemeManager(initial_theme="catppuccin_mocha")

    # 2. Build your window
    window = QMainWindow()
    window.setWindowTitle("qthemer Quickstart")
    window.resize(600, 400)

    # 3. Add drop-in theme actions to menu
    view_menu = window.menuBar().addMenu("&View")
    view_menu.addAction(create_toggle_action(manager, parent=window))
    view_menu.addAction(create_dialog_action(manager, parent=window))

    # 4. Central content
    central = QWidget()
    layout = QVBoxLayout(central)

    btn_toggle = QPushButton("Toggle Dark / Light")
    btn_toggle.clicked.connect(manager.toggle_dark_light)
    layout.addWidget(btn_toggle)

    window.setCentralWidget(central)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
```

---

## Styling Architecture

Styling Qt applications is often fraught with trade-offs: pure `QPalette` cannot style dock panels or modern tab indicators, while heavy custom QSS often destroys native widget metrics (such as button padding and spinbox line-edit alignments).

`qthemer` addresses this with a coordinated three-layer architecture:

```
┌─────────────────────────────────────────────────────────┐
│                      ThemeManager                       │
└──────┬──────────────────────┬────────────────────┬──────┘
       │                      │                    │
       ▼                      ▼                    ▼
┌──────────────┐      ┌───────────────┐    ┌───────────────┐
│   QPalette   │      │ThemedProxyStyl│    │  QSS Builder  │
│  (All Roles) │      │  (Vector SVG) │    │ (StyleMode)   │
└──────────────┘      └───────────────┘    └───────────────┘
```

1. **`build_palette(tokens)`**: Sets up standard Qt color roles (`Window`, `WindowText`, `Base`, `AlternateBase`, `Button`, `Highlight`, `Link`, `PlaceholderText`, etc.) across `Active`, `Inactive`, and `Disabled` states.
2. **`ThemedProxyStyle`**: Extends Qt's `Fusion` style to intercept `standardIcon()` queries. Standard pixmaps (e.g., `SP_MessageBoxInformation`, `SP_ArrowRight`) are loaded from bundled SVGs, colored according to semantic tokens, and cached. It also polishes button tab focus policies and spinbox margins in `FULL` mode.
3. **`StyleSheetBuilder`**: Compiles stylesheet templates containing token variables (`$surface_background`, `$accent_primary`, `${icon:sun:accent_primary}`, etc.) based on the active `StyleMode`.

---

## Style Modes

`qthemer` provides three distinct styling modes via `StyleMode`:

```python
from qthemer import StyleMode

# Set during initialization
manager = ThemeManager(style_mode=StyleMode.MINIMAL)

# Or change at runtime
manager.set_style_mode(StyleMode.FULL)
```

| Mode | Identifier | Description | Best For |
| :--- | :--- | :--- | :--- |
| **`FULL`** | `"full"` | Injects a complete custom QSS stylesheet covering buttons, inputs, tabs, sliders, docks, menus, and views. | Modern standalone tools, consumer desktop applications, cohesive custom styling. |
| **`MINIMAL`** | `"minimal"` | Styles only workbench chrome (dock panels, tab bars, splitters, scrollbars, headers, tooltips, group boxes). Leaves buttons, line edits, and spinboxes to native Fusion metrics. | Complex scientific instrumentation suites, large engineering panels, CAD/data dashboards. |
| **`PALETTE`** | `"palette"` | No QSS stylesheet injected. Uses `QPalette` roles and vector SVG standard icons only. | Maximum performance, native accessibility compliance, or legacy widgets with embedded QSS. |

---

## Bundled Themes

`qthemer` ships with 8 curated dark and light themes:

| Identifier | Display Name | Dark/Light |
| :--- | :--- | :--- |
| `catppuccin_mocha` *(default dark)* | Catppuccin Mocha | Dark |
| `catppuccin_latte` *(default light)* | Catppuccin Latte | Light |
| `dracula` | Dracula | Dark |
| `gruvbox` | Gruvbox Dark | Dark |
| `nord` | Nord | Dark |
| `onedark` | One Dark | Dark |
| `solarized_light` | Solarized Light | Light |
| `tokyionight` | Tokyo Night | Dark |
| `system` *(dynamic)* | System Default | Mirrors OS appearance |

### Operating System Theme Tracking (`system`)

Setting the theme to `"system"` dynamically binds `qthemer` to the host OS color scheme:

```python
manager.set_theme("system")
```

When macOS, Windows, or Linux switches between Dark and Light appearances, `ThemeManager` catches the change via `QStyleHints.colorSchemeChanged` and re-applies the configured `dark_theme` or `light_theme`.

---

## Semantic Color Tokens

Each theme defines a structured token hierarchy with automatic fallback resolution:

```
tokens
├── surface
│   ├── background    # Main window and dock background
│   ├── base          # Inputs, canvas, tables, consoles
│   ├── alt           # Alternating rows, headers, secondary buttons
│   ├── border        # Divider lines and borders
│   └── border_focus  # Focused input border (defaults to border)
├── text
│   ├── primary       # High-contrast readable foreground text
│   ├── muted         # Secondary, placeholder, and helper text
│   └── disabled      # Disabled controls and inactive labels
├── accent
│   ├── primary       # Primary highlights, active tab lines, focused borders
│   ├── hover         # Accent hover state (defaults to primary + 15% lighter)
│   ├── text          # Text drawn on accent backgrounds
│   └── selection     # Selected list/table item background
├── status
│   ├── trace         # Fine-grained trace logs (defaults to text.disabled)
│   ├── debug         # Debug logs (defaults to text.muted)
│   ├── info          # Info notices (defaults to accent.primary)
│   ├── success       # Connected / normal / ready state
│   ├── warning       # Caution / warning state
│   ├── error         # Error / failure state
│   └── critical      # Interlock / critical trip (defaults to error)
└── plot
    ├── bg            # Scientific plot canvas background (defaults to surface.base)
    ├── fg            # Axis labels, ticks, and text (defaults to text.primary)
    ├── grid          # Coordinate grid lines (defaults to surface.alt)
    └── trace_colors  # Sequence of distinct curve colors for multi-curve plotting
```

### Accessing Tokens in Code

```python
# Hex string lookup
bg_hex = manager.theme.get_color("surface.background")      # '#1e1e2e'
accent_hex = manager.theme.tokens.accent.primary            # '#cba6f7'

# QColor lookup
qcolor = manager.theme.get_qcolor("accent.primary")
```

---

## Creating Custom Themes

Themes can be defined as **TOML** files, **JSON** files, or Python dictionaries.

### TOML Format Example

`qthemer` supports an optional `[palette]` table. You can define base colors once in `[palette]` and reference them in `[tokens]` using `$name` syntax:

```toml
# custom_theme.toml
name = "cyberpunk_dark"
display_name = "Cyberpunk Dark"
is_dark = true

[palette]
yellow = "#fcee0a"
cyan = "#00f0ff"
black = "#0d0d0d"
dark_gray = "#1a1a1a"
mid_gray = "#2d2d2d"
white = "#f0f0f0"
muted = "#7a7a7a"
red = "#ff003c"
green = "#00ff66"

[tokens.surface]
background = "$black"
base = "$dark_gray"
alt = "$mid_gray"
border = "$cyan"
border_focus = "$yellow"

[tokens.text]
primary = "$white"
muted = "$muted"
disabled = "#444444"

[tokens.accent]
primary = "$yellow"
hover = "#fff766"
text = "$black"
selection = "$mid_gray"

[tokens.status]
success = "$green"
warning = "$yellow"
error = "$red"

# [tokens.plot] is optional: it will automatically inherit from surface and text
```

### Registering Themes in Python

You can register themes from file paths, dictionaries, or `Theme` instances:

```python
# 1. From a file path (.toml or .json)
manager.register_theme("path/to/custom_theme.toml")

# 2. From a dictionary
manager.register_theme({
    "name": "simple_dark",
    "display_name": "Simple Dark",
    "is_dark": True,
    "tokens": {
        "surface": {"background": "#1e1e1e", "base": "#121212", "alt": "#252525", "border": "#333333"},
        "text": {"primary": "#ffffff", "muted": "#aaaaaa", "disabled": "#555555"},
        "accent": {"primary": "#3399ff", "text": "#ffffff", "selection": "#1a4066"},
        "status": {"success": "#00ff00", "warning": "#ffaa00", "error": "#ff0000"},
    }
})

# 3. Switch to it immediately
manager.set_theme("cyberpunk_dark")
```

---

## UI Components & Actions

`qthemer` includes pre-built PySide6 UI helpers:

### 1. Dark/Light Toggle Action (`create_toggle_action`)

Creates a `QAction` with a dynamic vector icon that shows a **sun** in dark mode (suggesting a switch to light) and a **moon** in light mode.

```python
toggle_action = create_toggle_action(
    manager,
    parent=main_window,
    text="Toggle Dark/Light",
    shortcut="Ctrl+Shift+T",
)
toolbar.addAction(toggle_action)
```

### 2. Theme Selection Dialog (`ThemeSelectorDialog` / `create_dialog_action`)

A comprehensive modal dialog that includes:
- A theme selector dropdown.
- An isolated live widget preview (`ThemePreviewWidget`) showcasing inputs, buttons, checkboxes, views, headers, and status badges.
- An **Import** button enabling users to import `.toml` and `.json` theme files at runtime.
- **Apply**, **OK**, and **Cancel** buttons.

```python
# As a QAction for menus
view_menu.addAction(create_dialog_action(manager, parent=main_window))

# Or instantiated manually
from qthemer import ThemeSelectorDialog

dialog = ThemeSelectorDialog(parent=main_window, manager=manager)
dialog.exec()
```

### 3. Binding Dynamic Icons (`bind_icon`)

Bind standard Qt pixmap icons to buttons or actions. `qthemer` automatically updates the icon color whenever the theme changes, using weak references to prevent memory leaks:

```python
from PySide6.QtWidgets import QPushButton, QStyle

info_button = QPushButton("Help")
manager.bind_icon(info_button, QStyle.StandardPixmap.SP_MessageBoxInformation)

# When the widget is closed or deleted, it unbinds automatically.
# You can also manually unbind:
manager.unbind_icon(info_button)
```

### 4. Styling Standalone Widgets (`apply_theme_to_widget`)

You can style specific windows, popups, or custom dialogs with an isolated theme without altering the rest of the application:

```python
preview_window = QWidget()
manager.apply_theme_to_widget(preview_window, "catppuccin_latte")
preview_window.show()
```

---

## Dynamic Widget Properties in QSS

`qthemer`'s stylesheet supports custom dynamic properties on standard widgets:

### Headings and Muted Labels

```python
from PySide6.QtWidgets import QLabel

# Bold accent-colored section heading
heading = QLabel("Instrument Settings")
heading.setProperty("variant", "heading")  # or heading.setProperty("heading", True)

# De-emphasized secondary text
helper = QLabel("Values are synchronized every 500ms")
helper.setProperty("variant", "muted")
```

---

## Scientific Plotting Integration

`qthemer` themes provide `tokens.plot` designed for scientific plotting libraries such as **`pyqtgraph`** and **`matplotlib`**:

### pyqtgraph Integration

```python
import pyqtgraph as pg


def apply_theme_to_plot(plot_widget: pg.PlotWidget, manager: ThemeManager) -> None:
    plot_tokens = manager.theme.tokens.plot

    # Canvas & axes
    plot_widget.setBackground(plot_tokens.bg)
    plot_widget.getAxis("bottom").setTextPen(plot_tokens.fg)
    plot_widget.getAxis("left").setTextPen(plot_tokens.fg)
    plot_widget.showGrid(x=True, y=True, alpha=0.3)

    # Plot curves using trace_colors palette
    trace_colors = plot_tokens.trace_colors  # Tuple of hex colors
    for idx, (x_data, y_data) in enumerate(data_series):
        color = trace_colors[idx % len(trace_colors)]
        plot_widget.plot(x_data, y_data, pen=pg.mkPen(color=color, width=2))


# Listen for theme changes to update plots dynamically
manager.theme_changed.connect(lambda _: apply_theme_to_plot(my_plot, manager))
```

---

## Interactive Demo

To test all themes, widget controls, style modes, and dialogs, run the interactive demo:

```bash
# Using the installed script entry point:
qthemer-demo

# Or via Python module execution:
python -m qthemer
```

---

## API Reference

### `ThemeManager`

```python
class ThemeManager(QObject):
    def __init__(
        self,
        initial_theme: str = "catppuccin_mocha",
        *,
        themes: Iterable[Theme | dict[str, Any] | str | Path] | None = None,
        light_theme: str = "catppuccin_latte",
        dark_theme: str = "catppuccin_mocha",
        settings_key: str = "theme/active_theme",
        auto_save: bool = True,
        apply_on_init: bool = True,
        style_mode: StyleMode | str = StyleMode.FULL,
        settings: QSettings | None = None,
        parent: QObject | None = None,
    ) -> None: ...
```

#### Signals
- **`theme_changed(str)`**: Emitted whenever the active theme changes, sending the new theme identifier.

#### Properties
- **`theme -> Theme`**: Currently active `Theme` instance.
- **`available_themes -> list[str]`**: List of all registered theme identifiers (including `"system"`).
- **`stylesheet -> str`**: Currently applied QSS stylesheet string.
- **`style_mode -> StyleMode`**: Currently active styling mode (`FULL`, `MINIMAL`, or `PALETTE`).

#### Core Methods
- **`set_theme(name: str, *, force: bool = False) -> bool`**: Switch active theme.
- **`toggle_dark_light() -> str`**: Toggle between configured dark and light themes. Returns active theme name.
- **`set_style_mode(mode: StyleMode | str) -> bool`**: Switch styling mode (`FULL`, `MINIMAL`, `PALETTE`).
- **`register_theme(theme, *, overwrite: bool = True) -> Theme`**: Register a theme from a file path, dict, or `Theme` object.
- **`get_theme(name: str) -> Theme`**: Look up registered `Theme` by name.
- **`apply_theme_to_widget(widget: QWidget, theme_name: str | None = None) -> None`**: Apply a theme locally to a specific widget tree.
- **`bind_icon(target: QAction | QAbstractButton, icon: QStyle.StandardPixmap) -> None`**: Auto-updating vector icon binding.
- **`unbind_icon(target: QAction | QAbstractButton) -> None`**: Unbind previously tracked icon.
- **`save_state() -> None`**: Save active theme name to `QSettings`.
- **`restore_state(default_theme: str = "catppuccin_mocha") -> str`**: Restore and apply theme from `QSettings`.
- **`detect_system_dark_mode(default: bool = True) -> bool`**: Static method checking OS dark mode preference.

---

### `Theme`

```python
class Theme(BaseModel):
    name: str
    display_name: str
    is_dark: bool
    palette: dict[str, str] = {}
    tokens: ColorTokens
```

#### Methods
- **`Theme.from_file(file: str | Path) -> Theme`**: Load from `.toml` or `.json` file.
- **`Theme.from_dict(data: dict[str, Any]) -> Theme`**: Construct from raw dictionary.
- **`Theme.get_builtin_themes() -> dict[str, Theme]`**: Return mapping of all bundled themes.
- **`to_dict() -> dict[str, Any]`**: Serialize to dictionary.
- **`get_color(token_name: str) -> str`**: Look up hex color string by token path or palette key.
- **`get_qcolor(token_name: str) -> QColor`**: Look up `QColor` by token path or palette key.

---

### UI Functions

- **`create_toggle_action(manager, parent=None, text="Toggle Dark/Light Theme", shortcut="Ctrl+Shift+T") -> QAction`**
- **`create_dialog_action(manager, parent=None, text="Select Theme...", shortcut=None) -> QAction`**
- **`ThemeSelectorDialog(parent=None, manager=None)`**

---

## License

This project is licensed under the MIT License. See `LICENSE` for details.
