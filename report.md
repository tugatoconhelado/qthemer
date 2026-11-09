# Follow-up Remediation Report (Response to `review.md`)

## Overview

This report summarizes the targeted fixes implemented for the three remaining items identified in `review.md`.

> **Note on Tests:** Migrating `tests/` remains intentionally deferred until the implementation review is complete.

---

## Resolution of Remaining Findings

### 1. Prepare Candidate Theme Before Publishing Manager State (`review.md` §1)
- **Changes (`src/qthemer/manager.py`):**
  - Updated `ThemeManager._apply_theme(self, theme: Theme | None = None, app: QApplication | None = None)` to accept a candidate `theme` (`target_theme = theme if theme is not None else self._theme`).
  - `build_palette(target_theme.tokens)` and `self._stylesheet_builder.build(target_theme)` now execute against `target_theme` **before** committing `self._theme = target_theme` or mutating `QApplication`.
  - Updated `set_theme()` (`src/qthemer/manager.py:294–298`) to resolve the candidate `theme`, call `self._apply_theme(theme=theme)`, and only update `self._themes["system"]`, persist settings, and emit `theme_changed` after `_apply_theme()` succeeds. If compilation/rendering raises, `self._theme` and `self._themes["system"]` remain untouched, and retrying `set_theme(name)` will not hit a false same-name no-op.
  - Updated `register_theme()` (`src/qthemer/manager.py:208–239`) to save `previous_entry` and `previous_system` and roll back `self._themes` if re-applying an active or system-backing replacement fails.
  - Updated `_on_system_color_scheme_changed()` (`src/qthemer/manager.py:475–483`) to build `system_theme = self._build_system_theme()` and call `self._apply_theme(system_theme)` before committing `self._themes["system"] = system_theme`.

### 2. Preserve Pre-Existing Spinbox Margins in `ThemedProxyStyle` (`review.md` §2)
- **Changes (`src/qthemer/style.py`):**
  - Updated `ThemedProxyStyle.polish()` (`src/qthemer/style.py:90–95`) to check `target.lineEdit().textMargins().isNull()` before applying the full-mode `(6, 0, 0, 0)` text margin adjustment and tagging `_qthemer_spin_margins = True` (mirroring the `StrongFocus` check on `QAbstractButton`).
  - Any `QAbstractSpinBox` with pre-existing non-zero host margins (e.g., `(1, 2, 3, 4)`) is left untouched during `polish()` and `unpolish()`, while default `(0, 0, 0, 0)` spinboxes are adjusted in `StyleMode.FULL` and cleanly restored to `(0, 0, 0, 0)` on `unpolish()`.

### 3. `ThemeSelectorDialog` Import Boundary (`review.md` §3)
- **Decision & Changes (`src/qthemer/widgets.py`):**
  - Removed `.qss` stylesheet template importing from `ThemeSelectorDialog._on_import_clicked()` and `_open_file_dialog()` (`src/qthemer/widgets.py:238–280`), keeping custom QSS templates as an application-level developer API (`ThemeManager.set_stylesheet()`) consistent with `style_mode`.
  - The dialog's **Import** button now exclusively imports `.toml` and `.json` theme definitions via `register_theme()`, selects the imported theme in the combo box, and previews it locally in `self.preview` until the user commits the selection with **Apply** or **OK** (with in-place hot-reload only when deliberately re-importing the currently active theme identifier).
  - Reordered `setStyle()`, `setStyleSheet()`, and `setPalette()` in `ThemeManager.apply_theme_to_widget()` (`src/qthemer/manager.py:368–378`) so `setPalette()` runs after `setStyleSheet()`, preventing `QStyleSheetStyle` from resetting the preview root's `Window` background role.
