# Remediation Report (Response to `review.md`)

## Overview

This report summarizes the architectural and behavioral changes implemented in response to the findings in `review.md`.

> **Note on Tests:** Migrating the `tests/` suite is intentionally deferred until the API and behavioral boundaries are finalized so test maintenance does not slow down design iterations.

---

## Resolution of Priority Findings

### 1. Preview Isolation Across Style Modes (`review.md` §1, §6)
- **Decision:** Made `style_mode` (`StyleMode`: `"full"`, `"minimal"`, `"palette"`) an application-level policy managed on `ThemeManager` rather than a user-selectable combo box inside `ThemeSelectorDialog`.
- **Changes:**
  - Removed `_style_combo` and style-mode selection from `ThemeSelectorDialog` (`src/qthemer/widgets.py`) and removed the `style_mode` override parameter from `ThemeManager.apply_theme_to_widget()` (`src/qthemer/manager.py`).
  - `ThemeSelectorDialog` now strictly previews and applies themes under the application's active `style_mode`, eliminating the Qt QSS cascade mismatch where `QApplication.styleSheet()` bled into `"palette"` or `"minimal"` subtree previews.
  - Because the dialog only configures the active theme, `save_state()` / `restore_state()` persisting the theme identifier now matches the UI surface presented by the dialog.

### 2. State Integrity & Rollback on Failed Application (`review.md` §2)
- **Changes:**
  - In `ThemeManager._apply_theme()`, both `palette = build_palette(self.theme.tokens)` and `stylesheet = self._stylesheet_builder.build(self.theme)` are evaluated **before** touching `target_app.setStyle()`, `target_app.setPalette()`, or `target_app.setStyleSheet()`.
  - `ThemeManager.set_stylesheet()` and `ThemeManager.set_style_mode()` now wrap `self._apply_theme()` in a `try / except` block that restores `_stylesheet_builder._qss` or `_stylesheet_builder.style_mode` if stylesheet compilation fails (e.g., an invalid `$token` placeholder or switching from `"palette"` to `"full"` with an invalid custom template).

### 3. Immediate vs. Deferred Setter Contract (`review.md` §3)
- **Decision:** Adopted the immediate-application contract across all public mutators.
- **Changes:**
  - Removed `apply: bool` from `set_style_mode()` and `set_stylesheet()`, and removed `reapply: bool` from `register_theme()`.
  - Public mutators (`set_theme()`, `set_style_mode()`, `set_stylesheet()`, and `register_theme()` when replacing the active or system-backing theme after initialization) always apply immediately, preventing configured state and applied state from diverging.
  - `ThemeManager.stylesheet` now returns `self._applied_stylesheet` (the last applied QSS string snapshot) rather than re-running `StyleSheetBuilder.build()` on property read.

### 4. Custom Template Scope & Documentation (`review.md` §4)
- **Changes:**
  - Documented in `ThemeManager.set_stylesheet()` and `StyleSheetBuilder` that custom QSS templates override the built-in template specifically when `style_mode` is `StyleMode.FULL`.

### 5. Consistent Notifications (`review.md` §5)
- **Changes:**
  - `set_style_mode()` and `set_stylesheet()` now emit `theme_changed(self.theme.name)` upon successful application so connected widgets and open `ThemeSelectorDialog` instances stay synchronized across all appearance changes.

### 6. `QSettings` Injection (`review.md` §6)
- **Changes:**
  - Added an optional `settings: QSettings | None = None` keyword argument to `ThemeManager.__init__()` (`self._settings = QSettings() if settings is None else settings`), allowing host applications and isolated test fixtures to inject custom `QSettings` instances without relying solely on global Qt organization/application state.

### 7. Token Lookup Validation (`review.md` §7)
- **Changes:**
  - Tightened `ColorTokens.get()` (`src/qthemer/tokens.py`) to validate `group_name in type(self).model_fields` and `token_name in type(group).model_fields` before calling `getattr()`, rejecting non-token attributes such as `surface.__doc__` or `surface.__module__` with a `KeyError`.
  - Updated `ThemeDemo.update_status_colors()` (`src/qthemer/demo.py`) and `ThemeSelectorDialog.preview_selected_theme()` (`src/qthemer/widgets.py`) to pass `Theme` and use `theme.get_qcolor()`.

### 8. `ThemedProxyStyle` Polish/Unpolish Isolation (`review.md` §8)
- **Changes:**
  - Gated the `QAbstractButton` (`StrongFocus` -> `TabFocus`) and `QAbstractSpinBox` (`setTextMargins(6, 0, 0, 0)`) adjustments in `ThemedProxyStyle.polish()` (`src/qthemer/style.py`) behind `self._manager.style_mode == StyleMode.FULL`, so `"palette"` and `"minimal"` modes preserve native Fusion spinbox margins and button focus policies.
  - Tagged modified widgets with dynamic properties (`_qthemer_tab_focus` and `_qthemer_spin_margins`) during `polish()` so `unpolish()` only reverts widgets that `ThemedProxyStyle` actually modified, preserving any pre-existing host widget configuration.

---

## Performance & Public Surface Improvements

- **Introduced `StyleMode(StrEnum)`:** Exported `StyleMode` (`FULL`, `MINIMAL`, `PALETTE`) and `ThemeSelectorDialog` from `qthemer.__init__` for typed configuration.
- **Lazy QSS Template Loading:** `StyleSheetBuilder` (`src/qthemer/stylesheet.py`) now initializes `self._qss = None` and lazily reads `resources/qss/template.qss` only when `StyleMode.FULL` accesses the `.qss` property, avoiding disk I/O in `"palette"` and `"minimal"` modes.
- **Single Application Proxy Style Instance:** `ThemeManager` now tracks `self._proxy_style: ThemedProxyStyle | None = None` instead of checking `isinstance(target_app.style(), ThemedProxyStyle)` (which returned `False` whenever Qt wrapped the style in `QStyleSheetStyle`), preventing proxy style recreation on every theme switch.
