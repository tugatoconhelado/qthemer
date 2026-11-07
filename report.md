# API & Lifecycle Review Remediation Report

**Date:** November 2026
**Status:** Core Lifecycle & Safety Defects Remediated • Explicit Design Decisions & Roadmap Deferrals Documented • Test Suite Passing (39/39)
**Target:** `qthemer` (PySide6 Semantic Theme Engine)
**Reference:** [review.md](./review.md), [roadmap.md](./roadmap.md)

---

## Executive Summary

Following the initial API review and the subsequent verification pass in `review.md`, we remediated the state-integrity, lifecycle, validation, and memory-ownership defects across `manager.py`, `tokens.py`, `widgets.py`, `style.py`, and `utils.py`, and explicitly separated completed bug fixes from intentional design choices and deferred roadmap features.

Key outcomes:
- **Consistent Prepare-Before-Commit Boundaries:** `set_theme()`, `register_theme()` (both direct active replacement and active `"system"` backing-theme replacement), `set_dark_light_themes()`, `_on_system_color_scheme_changed()`, and `apply_stylesheet()` validate inputs and compile palettes/stylesheets before mutating manager state.
- **Explicit Memory & Subscription Lifecycle:** Widget-local previews reuse a single parent-owned `ThemedProxyStyle` per root widget, and `register_widget()` weakly references bound widget methods, avoids capturing `widget` in nested closures, and clears strong callback references immediately upon `unsubscribe()`.
- **Predictable Token Validation & Native Pydantic Compatibility:** Undefined `$palette` references consistently raise Pydantic `ValidationError`s whether `[palette]` is populated, empty, or omitted; truthiness-based default masking has been replaced with explicit key-presence checks; and `Theme` preserves full native Pydantic serialization (`model_dump_json()`, `model_copy(deep=True)`) alongside a defensive `palette` copy in `to_dict()`.
- **Alpha-Preserving SVG Icon Cache:** `_get_colored_icon_path()` normalizes hex colors to lowercase `#rrggbb`, preserves alpha channels in cache filenames (`#aarrggbb`) when `alpha < 255`, and renders SVG `opacity` attributes for translucent/transparent icon colors.
- **Expanded Test Suite:** 39 unit and GUI integration tests pass across `tests/test_manager.py` (17), `tests/test_tokens.py` (11), `tests/test_widgets.py` (8), and `tests/test_palette_qss.py` (3).

---

## 1. Remediated Implementation Findings

### 1.1 Registration, Reserved `"system"`, and Active Backing-Theme Replacement (`review.md` §1 & Follow-up §3)
- **What was fixed (`src/qthemer/manager.py`):**
  - Reserved `"system"` in `ThemeManager.__init__()` and `ThemeManager.register_theme()`, raising `ValueError("Theme name 'system' is reserved.")`.
  - When `register_theme()` replaces the currently active theme (`parsed.name == self._current_theme_name`), it compiles the new palette and stylesheet first, commits the updated theme, applies it to `QApplication`, and emits `theme_changed(parsed.name)`.
  - When `self._current_theme_name == "system"` and `register_theme()` replaces the configured dark or light backing theme currently driving `"system"` mode, it builds the updated `"system"` snapshot (`_build_system_theme(theme_override=parsed)`), prepares the palette and stylesheet before mutating `_themes`, applies the new appearance, and emits `theme_changed("system")`.
- **Intentional design choice:** `register_theme(..., overwrite=True)` remains the default to support iterative theme reloading without boilerplate; callers wanting strict collision checks can pass `overwrite=False`.

---

### 1.2 Prepare-Before-Commit State Transitions (`review.md` §2 & Follow-up §4)
- **What was fixed (`src/qthemer/manager.py`):**
  - Introduced `_apply_prepared_theme(palette, stylesheet, app=...)` so `set_theme()`, `register_theme()`, `apply_stylesheet()`, `set_dark_light_themes()`, and `_on_system_color_scheme_changed()` all compile candidate palettes and QSS templates before committing state changes.
  - `set_dark_light_themes(dark=..., light=...)` validates both `dark` and `light` candidate names upfront before mutating either `_dark_theme_name` or `_light_theme_name`, preventing partial updates when one argument is invalid.

---

### 1.3 Startup Requirements, Constructor Themes & Host Persistence (`review.md` §3 & §4)
- **What was fixed (`src/qthemer/manager.py`):**
  - `ThemeManager.__init__()` checks `isinstance(QApplication.instance(), QApplication)` upfront and raises `TypeError` if no Qt Widgets application is running.
  - Added `themes: Iterable[Theme | dict[str, Any] | str | Path] | None = None` to `ThemeManager.__init__()` so custom themes can be registered and selected at construction time in one step.
  - `organization` and `application` now default to `None` and resolve from `app.organizationName()` and `app.applicationName()` when configured on the host `QApplication`, falling back to `"qthemer"` / `"workbench"` only when host application identity is unset.
  - `restore_state(default_theme)` validates `default_theme in self._themes` upfront so invalid fallback names fail immediately even when a saved setting exists.

---

### 1.4 Custom Stylesheet Template Reset & Dialog Import Safety (`review.md` §5 & §8)
- **What was fixed (`src/qthemer/manager.py`, `src/qthemer/widgets.py`):**
  - `apply_stylesheet(stylesheet: str | None = None)` accepts `None` to clear `_custom_qss` and restore the built-in `build_stylesheet()` output.
  - `ThemeSelectorDialog.__init__()` requires a valid `ThemeManager` instance (raising `ValueError` if `manager is None`), assigns `self._manager = manager` directly, and uses private `_init_ui()` / `_init_preview()` setup methods.
  - `ThemeSelectorDialog._on_import_qss()` safely returns when the file dialog is cancelled (`file_path is None`), removes debug `print()` output, and refreshes the preview widget.

---

### 1.5 Widget-Local Proxy Style Ownership & Subscription Cleanup (`review.md` §7, §A, §B & Follow-up §7)
- **What was fixed (`src/qthemer/manager.py`, `src/qthemer/style.py`, `src/qthemer/widgets.py`):**
  - Added `ThemedProxyStyle.set_theme(theme)` and updated `apply_theme_to_widget()` to reuse an existing direct child `ThemedProxyStyle` (`widget.findChild(ThemedProxyStyle, options=Qt.FindChildOption.FindDirectChildrenOnly)`) or parent a single new instance (`style.setParent(widget)`), avoiding both premature Python GC and repeated proxy allocations.
  - Removed the duplicate `preview_selected_theme()` call in `ThemeSelectorDialog.refresh_themes()`.
  - `register_widget()` invokes `callback(self.current_theme)` before connecting signals, uses `weakref.ref(widget)` and `weakref.WeakMethod(callback)` without capturing `widget` or bound methods in nested closures, returns an idempotent `unsubscribe() -> None` handle, and clears `nonlocal strong_cb = None` on disposal so retained `unsubscribe` handles do not keep closure payloads alive.

---

### 1.6 Token Validation, Palette References & Native Pydantic Operations (`review.md` §10, §11 & Follow-up §1, §2)
- **What was fixed (`src/qthemer/tokens.py`):**
  - `_resolve_refs()` raises `ValueError` (wrapped by Pydantic into `ValidationError`), and `Theme._resolve_palette_references()` runs even when `palette` is `{}` or omitted (`data.get("palette", {})`).
  - Replaced truthiness checks with explicit key-presence checks in `SurfaceTokens._default_border_focus` (`"border_focus" not in data`) and `ColorTokens._populate_plot_defaults` (`data.get("plot", {})`).
- **Intentional design choice on `Theme.palette`:**
  - `Theme` uses Pydantic's `ConfigDict(frozen=True)` (attribute-level immutability) and returns a defensive copy (`dict(self.palette)`) in `to_dict()`, while keeping `palette: dict[str, ColorStr]` as a standard `dict` so native Pydantic operations (`model_dump()`, `model_dump(mode="json")`, `model_dump_json()`, and `model_copy(deep=True)`) work without serialization or pickling errors.
  - `Theme` is a resolved runtime snapshot: `$palette` references are resolved during validation, and exporting a `Theme` outputs resolved color literals.

---

### 1.7 Alpha-Aware SVG Icon Cache (`review.md` §C & Follow-up §6)
- **What was fixed (`src/qthemer/utils.py`):**
  - `_get_colored_icon_path()` normalizes opaque colors via `QColor.NameFormat.HexRgb` (`#rrggbb`) and includes the alpha channel in the cache filename via `QColor.NameFormat.HexArgb` (`#aarrggbb`) whenever `qcolor.alpha() < 255`.
  - When `qcolor.alpha() < 255`, the generated SVG uses `rgb_hex` for `currentColor` and injects `opacity="{qcolor.alphaF():.4g}"` on the root `<svg>` element so transparent and translucent colors remain distinct and render with proper opacity.

---

## 2. Documented Design Trade-offs & Deferred Roadmap Items

The following items from `review.md` are intentional design boundaries or features scheduled in [roadmap.md](./roadmap.md) rather than defects in the current implementation:

1. **`ThemedProxyStyle.polish()` / `unpolish()` Behavior (`review.md` §D & Follow-up §5):**
   - `polish()` sets `TabFocus` on `StrongFocus` buttons and `(6, 0, 0, 0)` text margins on `QAbstractSpinBox` line edits, and `unpolish()` resets those to `StrongFocus` and `(0, 0, 0, 0)`. By design, `qthemer` does not attach per-widget QObject dynamic properties to every button and spinbox in the application to snapshot prior widget-level overrides.
2. **Styling Modes & Host-QSS Layering (`review.md` §5, [roadmap.md](./roadmap.md) #2):**
   - Selecting between `"styled"` (full QSS template), `"minimal"` (`QPalette` + lightweight workbench QSS), and `"palette"` (`QPalette` only), as well as separate host-application QSS append layers, is tracked as Roadmap Item #2.
3. **Programmatic Theme Authoring Model (`review.md` §10, [roadmap.md](./roadmap.md) #1):**
   - Preserving un-resolved `$palette` variable references for round-trip theme editing is tracked as Roadmap Item #1; `Theme` at runtime represents a resolved color snapshot.
4. **Scope of `apply_theme_to_widget()` (`review.md` §7):**
   - `apply_theme_to_widget()` is a one-shot snapshot helper designed for isolated preview subtrees (such as `ThemeSelectorDialog`'s embedded `ThemeDemo`), not a live-bound sub-controller with automatic child-addition tracking or local-override rollback.
5. **Signal & Lookup Surface (`review.md` §6 & §12):**
   - `theme_changed = Signal(str)` emits when the active theme selection or resolved active theme changes (`set_theme`, active `register_theme` replacement, OS color-scheme updates in `"system"` mode, and active `"system"` pair updates).
   - `ThemeManager.get_color()` supports both semantic token paths (`"surface.background"`) and current theme palette keys as a convenience, while `ColorTokens.get()` strictly resolves semantic token paths.
