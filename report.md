# Architecture & Code Review Remediation Report

**Date:** November 2026
**Status:** High-Priority Tasks Remediated • Test Suite Passing (25/25)
**Target:** `qthemer` (PySide6 Semantic Theme Engine)

---

## Executive Summary

Following an in-depth external code review focusing on correctness, accessibility, performance, and API design, we conducted a systematic audit and remediation of the `qthemer` codebase.

- **Test Suite Health:** Expanded and updated from 20 to 25 automated unit and GUI integration tests (`pytest`, `pytest-qt`). All 25 tests pass in ~1.6s with zero warnings.
- **Theme Format Standardized:** Migrated all 8 bundled TOML themes to unambiguous `$`-prefixed palette references.
- **API Hardened:** Enforced strict Pydantic model introspection, eliminated ambiguous token aliases, and plugged state-leakage vulnerabilities.

---

## Itemized Findings & Remediation Status

### 1. Transition Correctness & Signal Dispatch
- **Finding:** `ThemeManager.set_theme()` called `apply_theme()` (which emitted `theme_changed`) and then emitted the same signal again, causing double redraws in plotting integrations, duplicate widget refreshes, and inconsistent transition state.
- **Status:** **SOLVED**
- **Resolution:** Consolidated signal emission into a single authoritative dispatch point. Theme changes now trigger exactly one `theme_changed(Theme)` signal per transition.

---

### 2. Preview Isolation & Local Styling Leakage
- **Finding:** `apply_theme_to_widget()` passed the selected preview theme into `_get_stylesheet()`, but `_get_stylesheet()` fell back to the active application theme's tokens when custom QSS was present. Additionally, previewing a theme globally set `app.setStyle("Fusion")`, mutating application-wide state.
- **Status:** **SOLVED**
- **Resolution:**
  - Refactored `_get_stylesheet(theme: Theme)` to accept the target `Theme` explicitly.
  - Removed global `app.setStyle()` calls from local preview paths.
  - Scoped standard icon resolution to the target preview context rather than the global manager.

---

### 3. Semantic QSS Mutations Overriding Widget Behavior
- **Finding:** `template.qss` used destructive property rules such as `qproperty-prefix: "  "` on `QSpinBox` / `QDoubleSpinBox` (which wiped out semantic prefixes like currency symbols `$` or units) and `qproperty-showGrid: false` on `QTableView`.
- **Status:** **SOLVED**
- **Resolution:** Removed all disruptive `qproperty-*` rules from `template.qss`. Replaced them with pure CSS spacing (`padding`, `margin`, `border`) that leaves widget data and semantics untouched.

---

### 4. Widget Lifetimes & Event Cleanup (Memory Leaks)
- **Finding:**
  - `create_dialog_action()` spawned `ThemeSelectorDialog` instances that were never destroyed on close.
  - `ThemeDemo._show_context_menu()` created dynamic `QMenu` instances without scheduling deletion, leaking menus in the event loop.
- **Status:** **SOLVED**
- **Resolution:**
  - Added `setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)` and explicit rejection/closing cleanup handlers in `widgets.py`.
  - Wrapped `menu.exec()` in `try ... finally: menu.deleteLater()` in `demo.py`.
  - Added regression tests in `tests/test_widgets.py` verifying deferred cleanup.

---

### 5. Visual Artifacts & Custom Widget Focus States
- **Finding:**
  - `QRadioButton` focus styling overrode the 3px circular checked border, causing checked radio buttons to revert to squares or lose their indicator dot on focus.
  - Native focus rectangles (`PE_FrameFocusRect`) drew dotted gray boxes around checkboxes, radio buttons, and tab labels.
- **Status:** **SOLVED**
- **Resolution:**
  - Implemented custom SVG circle rendering (`circle.svg`) for checked radio indicators.
  - Scoped radio focus styling strictly to `QRadioButton::indicator:unchecked:focus`.
  - Added `outline: none;` across `QCheckBox`, `QRadioButton`, and `QTabBar::tab`.

---

### 6. Contrast & Indicator Foreground / Background Pairings
- **Finding:**
  - In light themes (e.g. *Catppuccin Latte*), `QMenu::indicator:checked` resolved `${icon:check:accent_text}` as white on a white menu background, making checkmarks invisible.
  - `QProgressBar` text contrast was inconsistent across filled chunks and backgrounds.
- **Status:** **SOLVED**
- **Resolution:**
  - Updated `QMenu::indicator:checked` to use `${icon:check:text_primary}` with explicit `:selected` and `:disabled` rules.
  - Styled `QProgressBar` with high-contrast text and added a `variant="thin"` / `setTextVisible(False)` option for compact layouts.

---

### 7. Disabled State Specificity
- **Finding:**
  - In `template.qss`, `QLabel[variant=...]` rules appeared after `QLabel:disabled`, allowing semantic label variants to override disabled text colors.
  - `stylesheet.py` used `QLabel[disabled="true"]` (a dynamic property selector) rather than Qt's native `:disabled` pseudo-class.
- **Status:** **SOLVED**
- **Resolution:**
  - Moved `QLabel:disabled` after all variant rules in `template.qss` to guarantee disabled specificity.
  - Replaced property selectors with native `:disabled` pseudo-states.

---

### 8. Strict Palette References (`$`) & Disambiguation
- **Finding:** Bare strings in `[tokens]` matching palette keys (e.g. `error = "red"`) were ambiguous: it was impossible to distinguish whether `"red"` meant the palette variable or the CSS literal color `"red"`.
- **Status:** **SOLVED**
- **Resolution:**
  - Updated `_resolve_refs()` in `tokens.py` to strictly require the `$` prefix (`error = "$red"`).
  - Updated all 8 bundled theme files (`catppuccin_latte`, `catppuccin_mocha`, `dracula`, `gruvbox`, `nord`, `onedark`, `solarized_light`, `tokyionight`).
  - Added validation tests ensuring un-prefixed non-color strings are rejected.

---

### 9. Token Model Hardening & Immutability
- **Finding:**
  - `Theme.to_dict()` returned `self.palette` directly; callers modifying the returned dictionary mutated the frozen theme's internal state.
  - `ColorTokens.get()` used `hasattr()` and `getattr()`, allowing non-token introspection like `tokens.get("surface.__module__")`.
  - Truthiness checks (`if not data.get("hover")`) silently replaced valid falsy input.
  - Pydantic v2.11 emitted deprecation warnings when accessing `model_fields` on instances.
- **Status:** **SOLVED**
- **Resolution:**
  - `Theme.to_dict()` now returns a defensive copy: `"palette": dict(self.palette)`.
  - `ColorTokens.get()` validates field names strictly against `type(self).model_fields` and `type(group).model_fields`.
  - Replaced truthiness checks with explicit key presence checks (`"hover" not in data`).
  - Deprecated and removed legacy `_TOKEN_ALIASES`, standardizing lookups strictly on dotted paths (`surface.background`, `accent.primary`).

---

## Deferred & Future Tasks (Roadmap)

### 1. Typography & Density Configuration Layer
- **Status:** **PARTIALLY ADDRESSED / DEFERRED**
- **What was done:** Removed `font-size: ${font_size_m}` on body controls in `template.qss` so widgets inherit host application font preferences; preserved heading scale tokens.
- **Why deferred:** A full separation into independent TOML layers (`[typography]`, `[density]`) and dynamic RTL icon mirroring requires significant schema expansion and should be designed as a dedicated feature.

### 2. Styling-Mode Contract (Minimal vs Fully Styled)
- **Status:** **DEFERRED TO ROADMAP**
- **Finding:** `ThemeManager()` uses minimal `build_stylesheet()`, whereas `main.py` explicitly loads the comprehensive `template.qss`.
- **Planned Solution:** Introduce an explicit mode switch in `ThemeManager(mode="styled" | "minimal" | "palette")` so consumers can deliberately select their desired level of styling without implicit differences.

### 3. Performance Profiling & Layout Debouncing
- **Status:** **DEFERRED TO PERFORMANCE SPRINT**
- **Finding:** `scheduleDelayedItemsLayout()` + `doItemsLayout()` called synchronously across all `QAbstractItemView` widgets during theme application.
- **Planned Solution:** Benchmark theme switching with large datasets (10,000+ row tables and nested trees) before altering layout dispatch. Keep theme application strictly on the GUI thread.

---

## Next Steps Alignment

| Step | Focus | Status |
| :--- | :--- | :--- |
| **1. Transition Correctness** | Single signal dispatch, isolated previews, bounded dialog lifetime | **Complete** |
| **2. Clean Styling Contracts** | Remove semantic QSS mutations, plan explicit `mode` API | **In Progress** |
| **3. Accessibility & Contrast** | Focus outlines, disabled compound states, Latte checkmarks | **Complete** |
| **4. Regression & Benchmarks** | Added 5 new regression tests (25 total); prepare scale benchmarks | **Ready for Benchmarking** |
