I’ll review the API from an application developer’s perspective: setup, custom themes, persistence, previews, widget integration, and cleanup. I’ll check the current code rather than assume the report covers everything, and separate confirmed issues from design suggestions and memory/performance risks that need measurement.

The current code has a few API mismatches worth addressing before you stabilize it: startup and restoration take several steps, custom QSS is a persistent override with no reset method, replacing an active theme can leave the manager’s state out of sync with the UI, and widget-local styling has no clear “follow” or “clear” contract. The report also says `theme_changed` emits a `Theme`, but the current implementation and test still use a string identifier.

# API review

**My main recommendation is to stabilize the package’s lifecycle and state contracts before adding more convenience methods.** The individual operations are understandable, but application developers currently need to know several implementation details to combine them safely.

The biggest questions are:

- When does configuration become applied state?
- Who owns the manager, styles, and subscriptions?
- Is a locally applied theme a snapshot or a live binding?
- Is `Theme` an editable definition or a resolved runtime value?
- Which operations change the registry, current selection, appearance, and persistence?

Those boundaries matter more than whether a particular method is named `load_theme()` or `load_theme_file()`.

I reviewed the current implementation and tests, not just the report. This is a static review: I couldn’t execute tests or measure memory. I also couldn’t populate `review.md` because the available file tools are read-only, so the review is here.

## Executive summary

| Priority | Finding | Classification |
|---|---|---|
| High | Replacing the active registered theme can leave state and appearance inconsistent | Confirmed |
| High | Failed theme/template application can leave partially committed manager state | Confirmed failure paths |
| High | Widget-local styles lack an explicit ownership/replacement policy | Confirmed ownership gap; leak unproven |
| High | Callback registration can retain widgets and has no unsubscribe mechanism | Confirmed retention |
| Medium | Startup, custom-theme registration, and restoration require a fragile sequence | API design |
| Medium | QSS override is persistent, destructive, and has no reset operation | Confirmed/API design |
| Medium | Widget-local styling has no clear snapshot, follow, or clear contract | API design |
| Medium | A dialog can silently create another globally active manager | Confirmed/API design |
| Medium | System mode and dark/light toggling are tied to bundled Catppuccin themes | API limitation |
| Medium | Theme-authoring errors and serialization semantics need clarification | Confirmed/API design |

The report describes meaningful improvements, but it overstates a few current contracts. For example, **`theme_changed` still emits a string**, not a `Theme`, and some truthiness-based defaults remain.

---

## 1. Registration and active-theme replacement need a stronger contract

**`qthemer/src/qthemer/manager.py:168–196, 221–252`**

Currently:

1. `register_theme()` defaults to `overwrite=True`.
2. Replacing the active theme changes what `current_theme` returns immediately.
3. Nothing reapplies the theme or emits a signal.
4. Calling `set_theme()` with that same name does nothing unless `force=True`.

This creates an especially surprising interaction:

```python
manager.register_theme(updated_theme)
manager.set_theme(updated_theme.name)
```

If that name was already active, the second line is a no-op. The manager can return new colors while the application still displays old colors.

### Recommendation

Choose and enforce one policy:

- **Recommended:** replacing an active theme applies the replacement and notifies consumers.
- Alternatively, reject active replacement unless explicitly requested.
- Or track the applied theme/version separately so same-name replacement is detected.

I would also default to **`overwrite=False`**. Accidental collisions should not silently replace bundled themes.

Reserve `"system"` explicitly: users can currently register that name, but selecting it can replace their registration with `get_system_theme()`.

A `themes_changed` registry signal would let selectors update automatically. This is registry synchronization, not the deferred dialog file-loading feature.

---

## 2. Theme transitions should validate before committing state

**`qthemer/src/qthemer/manager.py:243–252, 283–292, 367–385`**

`set_theme()` changes `_current_theme_name` before stylesheet compilation and application succeed.

Similarly, `apply_stylesheet()` stores `_custom_qss` before attempting to compile/apply it.

For example, a template containing an unknown placeholder can raise during parsing, leaving:

- A newly selected theme name.
- An old visible palette/stylesheet.
- A stored invalid template that breaks subsequent applications.
- No completed-transition signal.

### Recommendation

Use a prepare/commit boundary:

1. Resolve the candidate theme.
2. Build its palette and compile its stylesheet.
3. Apply the prepared result.
4. Commit manager state.
5. Persist and notify.

Qt application itself is not perfectly transactional, but validation failures should not corrupt the manager’s selected configuration.

For persistence failures, I would **not** roll back a successfully displayed theme. Treat “theme applied” and “preference saved” as distinct outcomes.

---

## 3. Make startup order an intentional part of the API

**`qthemer/src/qthemer/manager.py:38–71, 279–281, 397–418`**

The constructor currently:

- Loads bundled themes.
- Creates settings.
- Connects OS notifications if an application exists.
- Installs a global event filter.
- Usually applies a theme immediately.
- Does **not** restore the saved selection.

It also only accepts an initial theme already present in the bundled registry. A user cannot naturally construct it with their custom theme selected.

### A reasonable current usage sequence

For an application with a custom theme, the safe pattern is approximately:

```python
app = QApplication(sys.argv)

manager = ThemeManager(
    settings=app_settings,
    apply_on_init=False,
    parent=app,
)

theme = manager.load_theme_file(theme_path)
manager.restore_state(default_theme=theme.name)

window = MainWindow(manager)
window.show()
```

This sequence should be your canonical integration example.

### Important edge case

Creating the manager before `QApplication` silently skips application and OS-signal hookup. Later calling `set_theme()` with the already-selected name also does nothing.

**Recommendation:** either require `QApplication` to exist and fail clearly, or explicitly support deferred attachment. Avoid an accidental half-initialized state.

You don’t need a large builder framework. A documented two-phase setup is fine; alternatively, constructor-supplied themes could make the common path simpler.

---

## 4. Persistence defaults should belong to the host application

**`qthemer/src/qthemer/manager.py:42–55, 392–418`**

The default namespace is still:

```python
QSettings("qthemer", "workbench")
```

Unrelated applications using defaults therefore share a theme preference namespace.

Other surprises:

- Saving is automatic, but restoring is manual.
- Restoration forces application and emits even if already active.
- A restored custom theme must already have been registered.
- Only the theme identifier is persisted—not its definition or source.
- `sync()` is called for every save, without checking its status.

### Recommendation

Prefer:

- An explicitly supplied host `QSettings`; or
- The host application’s configured organization/application identity.

Make persistence optional and document that it stores **selection only**.

Also validate the restoration fallback explicitly. An unavailable default currently reaches a later `KeyError`; an immediate, descriptive error is better.

I would avoid adding automatic custom-file discovery to this layer unless that becomes a deliberate package responsibility.

---

## 5. `apply_stylesheet()` is really a persistent template setter

**`qthemer/src/qthemer/manager.py:367–386`**

The name suggests a one-time operation. In reality it changes how all future themes are rendered.

It also:

- Replaces the default stylesheet rather than augmenting it.
- Has no supported reset operation.
- Replaces the application’s stylesheet.
- Accepts a template language, not merely ordinary QSS.
- Does not emit an appearance notification after reapplication.

Passing `""` is not equivalent to returning to the built-in stylesheet.

### Recommendation

Make its semantics explicit, for example:

```python
manager.set_stylesheet_template(template)
manager.set_stylesheet_template(None)  # restore default
```

These are proposed names, not current methods.

Separate two use cases:

1. **Replace the theme renderer/template.**
2. **Add application-specific rules after generated theme rules.**

Those are materially different operations.

Your planned styling modes are a good direction, but distinguish them from the Qt base style:

- Styling mode: palette/minimal/styled.
- Base style: Fusion or an explicitly supported alternative.
- Application overrides: host-owned QSS.

If Fusion is required, document that plainly rather than implying preservation of native appearance.

---

## 6. Clarify the public event contract

**`qthemer/src/qthemer/manager.py:36, 252, 332–365, 425–430`**

Current behavior:

| Operation | Applies appearance | Emits `theme_changed` |
|---|---:|---:|
| Change to another theme | Yes | Yes, string |
| Select same theme | No | No |
| Force selection | Yes | Yes |
| `apply_theme()` | Yes | No |
| Change stylesheet template | Yes | No |
| OS change while following system | Yes | Yes, `"system"` |

Meanwhile, `register_widget()` translates the string signal into a callback receiving `Theme`.

Neither a string signal nor a `Theme` signal is inherently wrong. The issue is defining what it means:

- Selection changed?
- Resolved colors changed?
- Any appearance changed?
- A reapplication finished?

### Recommendation

Choose one canonical subscription contract and document its timing.

A `Theme` payload is useful for custom widgets because it provides a resolved snapshot. If you keep strings, the callback adapter is reasonable—but it should not be described elsewhere as a `Theme` signal.

If stylesheet-only changes need notifications, either use a separate appearance event or explicitly include them in the existing contract.

Also make `force` keyword-only; `set_theme(name, True)` hides meaningful behavior.

---

## 7. Widget-local styling needs “snapshot / follow / clear” semantics

**`qthemer/src/qthemer/manager.py:299–330`**

The current method is a one-time subtree operation. It explicitly changes:

- The root’s style, palette, stylesheet, and auto-fill setting.
- Existing descendants’ styles and palettes.

It does not establish a live binding to future global changes. It also provides no way to clear the local override or restore prior application-owned configuration.

Later-created children do not automatically receive the explicit proxy-style assignment performed by the descendant loop.

### Recommendation

Decide whether this is:

- A preview implementation detail; or
- A supported general-purpose local-theming API.

If it is primarily for previews, keep the public promise narrow.

If public local theming is a feature, define:

- Is the result frozen to the chosen theme?
- Can it follow the manager?
- How is it removed?
- What happens to newly added/reparented children?
- Which application-defined widget overrides are preserved?

Avoid a method that appears lightweight but leaves permanent, difficult-to-remove overrides throughout a subtree.

---

## 8. Require the dialog to share the application manager

**`qthemer/src/qthemer/widgets.py:113–115`**

`ThemeSelectorDialog(manager=None)` silently creates a `ThemeManager()` that applies globally.

Opening a dialog can therefore reset application appearance before the user presses Apply or OK. It can also introduce another manager, registry, settings instance, and OS event subscription.

### Recommendation

Require a manager for the application-integrated dialog.

If a standalone convenience is useful, expose it explicitly as a separate convenience entry point. Constructing a settings dialog should not implicitly create another global theme controller.

Similarly, document **one manager per application** as the normal architecture. Multiple managers currently compete over the same application palette and stylesheet.

The action-created dialog’s `deleteLater()` cleanup is a good improvement; I do not see a basis to repeat the previous claim that this path necessarily retains all old dialogs.

---

## 9. Dark/light and system selection should support custom themes

**`qthemer/src/qthemer/manager.py:254–269`**
**`qthemer/src/qthemer/builtins.py:46–68`**

Both toggling and system mode select the bundled Catppuccin pair.

For a package centered on custom colorschemes, this is a significant limitation: an application using custom branded themes loses that branding when the user chooses system mode or toggles.

### Recommendation

Allow the host to configure its preferred dark/light pair. Reuse that pair for both toggle and system resolution.

Conceptually:

```text
user preference: system
resolved theme: brand_dark or brand_light
```

Keep those concepts distinguishable. The current `"system"` object is a generated snapshot placed in the same registry as concrete themes.

You can retain `"system"` as the user-facing choice without forcing it to masquerade as an independently authored colorscheme internally.

---

## 10. Define `Theme` as a resolved snapshot—or preserve authoring definitions separately

**`qthemer/src/qthemer/tokens.py:57–78, 393–440`**

Loading resolves palette references into literal colors. Serialization then exports those resolved literals.

Consequently, changing the exported palette and reloading does not recolor tokens that originally referenced it: the references have disappeared.

This is perfectly reasonable for a **runtime snapshot**, but not for an editable source representation.

### Recommendation

For now, the simpler contract is:

> `Theme` is a validated, resolved runtime snapshot. Exporting it does not preserve the original TOML’s reference structure.

Only introduce a separate authored-definition model if editing/exporting source themes becomes a genuine requirement.

Also, immutability remains incomplete: `Theme.palette` is still a mutable dictionary. The defensive `to_dict()` copy fixes serialization leakage, not direct mutation.

Make the palette genuinely immutable or stop describing the whole object as immutable.

---

## 11. Make authoring errors predictable and actionable

**`qthemer/src/qthemer/tokens.py:57–69, 107–116, 252, 403–416`**

Two remaining issues:

- Undefined references can raise raw `KeyError` with a nonempty palette, but become `ValidationError` with an empty/omitted palette.
- `surface.border_focus` and `plot` still use truthiness-based defaulting that can conceal invalid supplied values.

### Recommendation

Provide a consistent contract:

- Missing file: `FileNotFoundError`.
- Invalid theme definition: structured validation failure.
- Unknown registered theme: lookup error.
- Malformed QSS template: a clearly identified template error.

There is no need to wrap every exception into one generic package exception. Preserve useful structure and add file/token-path context.

For user-authored TOML, “which file, which field, what was wrong?” is part of the API experience.

Be cautious about advertising `model_json_schema()` as the authoring schema: required fields and pre-validation defaults currently do not fully align.

---

## 12. Reduce ambiguity—not every convenience method

There are several overlapping routes, but I would not remove them indiscriminately.

### Overlap worth keeping

- `Theme.from_file()` versus `manager.load_theme_file()`: parsing a value versus parsing **and registering** it.
- Typed access versus string lookup: editor-friendly code versus dynamic integrations.
- Returning string colors versus `QColor`: useful for different consumers.

### Overlap worth clarifying

**`qthemer/src/qthemer/manager.py:129–162`**

`manager.get_color()` accepts semantic token paths **and** arbitrary palette names, while `ColorTokens.get()` accepts only token paths.

That makes “color lookup” mean different things depending on the object.

Prefer an explicit distinction between semantic tokens and palette entries. Applications should generally depend on `status.warning`, not a bundled scheme’s `"yellow"` or `"mauve"`.

There are also three naming forms to learn:

- Python: `surface.background`
- QSS: `${surface_background}`
- TOML palette references: `$brand`

The TOML reference syntax has a different purpose, so it is fine. Python/QSS semantic paths would benefit from a shared canonical spelling or very clear documentation.

Finally, mark which public-looking methods are actual extension hooks. `init_ui()` and `init_preview()` currently look subclassable; if they are implementation details, underscore them before users build against them.

---

# Memory and performance

## A. Highest concern: widget-local style ownership

**`qthemer/src/qthemer/manager.py:312–324`**

Each preview application creates a new `ThemedProxyStyle`, assigns it to multiple widgets, and gives it neither an explicit QObject parent nor a retained owner attribute.

**`QWidget.setStyle()` does not transfer ownership.** This differs from `QApplication.setStyle()`.

This is a confirmed ownership gap—not proof of a measured leak. Depending on binding retention, it can create either retention or premature-destruction problems.

### Recommendation

Maintain one explicitly owned style per preview root and update/reuse it.

If replacing it, detach all consumers before disposing of the old owned style. Simply parenting every new style without retiring previous ones would itself retain historical styles.

`refresh_themes()` also previews twice, causing unnecessary style creation and subtree work (`widgets.py:233–240, 272–278`).

## B. Callback registration can retain widgets

**`qthemer/src/qthemer/manager.py:332–365`**

The retention chain is:

```text
manager → registered slot → callback → bound widget
```

For `widget.refresh_theme`, the bound callback retains the widget. Cleanup waits for `widget.destroyed`, but dropping Python references may not destroy a parentless widget because the callback itself keeps it alive.

Explicit native destruction can clean this up; not every registration leaks.

### Recommendation

- Return an unsubscribe handle.
- Make disconnection idempotent.
- Consider weak bound-method support.
- Document that arbitrary closures may retain captured objects.
- Define duplicate-registration behavior.
- Roll back registration if the immediate callback raises.

Removing the callback list alone would not solve signal-held callable retention.

## C. I did not find a suspiciously large in-memory data structure

The core retained data is theme models, dictionaries, strings, and callbacks—not large preloaded image arrays.

The more plausible problems are **lifetime and repeated GUI work**, not the size of individual variables.

The icon cache is a different concern:

- Generated SVG files accumulate on **disk** by icon/color combination.
- There is no size bound or versioning.
- Reusing the same combinations reuses files.
- New `QIcon` construction is allocation churn, not evidence of an accumulating Python collection.

Canonicalize color keys and define cache cleanup/versioning before adding more caching.

## D. Avoid behavior changes hidden inside styling

**`qthemer/src/qthemer/style.py:73–84`**

`polish()` changes button focus policy and spinbox text margins. These are application integration side effects, not just colors.

There is no corresponding restoration in `unpolish()`.

Even if visually intentional, the API should not silently change application-owned interaction behavior. In particular, replacing `StrongFocus` with `TabFocus` changes click-focus behavior.

## E. Measure native lifetime, not just Python memory

For validation, I would prioritize:

1. Repeated preview switching: bounded live proxy count.
2. Repeated dialog opening/closing: bounded dialog and preview count.
3. Bound-method subscriptions: destruction, unsubscribe, and callback failure.
4. Active-theme replacement: manager colors match applied colors.
5. Invalid template application: previous valid state remains usable.
6. Large item views: switching latency and unnecessary layout work.

`tracemalloc` alone will not account for all Qt native allocations. Conversely, RSS staying above its initial value is not sufficient evidence of a leak.

---

## Recommended direction

I would keep the existing architecture and make these contracts explicit:

1. **One application-lifetime manager.**
2. **One documented setup sequence**, registering custom themes before restoration.
3. **Resolved, immutable `Theme` values.**
4. **Safe registration/replacement semantics.**
5. **Validated state transitions before commitment.**
6. **Explicit template replacement/reset and host-QSS layering.**
7. **Clearly owned previews and explicitly disposable subscriptions.**
8. **Customizable system/toggle theme pairs.**

**The package does not need a dramatically bigger API. It needs fewer implicit behaviors.** A developer should be able to integrate it without understanding Qt style ownership, hidden persistent template state, registry replacement edge cases, or which operations happen to emit notifications.


---

Analyzed review.md:L1-529
Ran list project files
Analyzed manager.py:L1-436
Analyzed tokens.py:L1-527
Analyzed widgets.py:L1-289
Analyzed builtins.py:L1-81
Analyzed style.py:L1-84
Analyzed stylesheet.py:L1-213
Analyzed utils.py:L1-135
Analyzed __init__.py:L1-42
Analyzed report.md:L1-142
Analyzed roadmap.md:L1-6
Analyzed test_manager.py:L1-152
Analyzed test_tokens.py:L1-194
Analyzed test_widgets.py:L1-160
Analyzed main.py:L1-210

I read through [review.md](file:///Users/nicky/code/personal/qthemer/review.md), [report.md](file:///Users/nicky/code/personal/qthemer/report.md), and the entire codebase under `src/qthemer/` and `tests/`.

**Bottom line:** This is an unusually high-quality, accurate engineering review. Every factual claim it makes about the code and the discrepancies with [report.md](file:///Users/nicky/code/personal/qthemer/report.md) checks out against the source lines. However, **you should not implement the fixes in the exact 1 → 12 numbering order**—some high-numbered items and memory/widget bugs (especially in [widgets.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/widgets.py) and section A/B) are much higher priority in practice than a few of the early theoretical state-edge cases.

Below is the point-by-point verification against your code, where I agree or have a contrasting take, followed by a recommended implementation priority order.

---

## Part 1: Code Verification & Engineering Assessment

### Discrepancies with `report.md` (Verified)
The reviewer caught two places where [report.md](file:///Users/nicky/code/personal/qthemer/report.md) claims something that doesn't match the code:
1. **`theme_changed` payload:** [report.md](file:///Users/nicky/code/personal/qthemer/report.md#L24) says *"Theme changes now trigger exactly one `theme_changed(Theme)` signal"*, but [`ThemeManager.theme_changed`](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L36) is still `Signal(str)` and emits `name` at [manager.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L252).
2. **Truthiness checks:** [report.md](file:///Users/nicky/code/personal/qthemer/report.md#L105-L111) claims truthiness checks were replaced with explicit key presence checks, which was done for [`AccentTokens._default_hover`](file:///Users/nicky/code/personal/qthemer/src/qthemer/tokens.py#L165), but **not** for [`SurfaceTokens._default_border_focus`](file:///Users/nicky/code/personal/qthemer/src/qthemer/tokens.py#L112) (`not data.get("border_focus")`) or [`ColorTokens._populate_plot_defaults`](file:///Users/nicky/code/personal/qthemer/src/qthemer/tokens.py#L252) (`data.get("plot") or {}`).

---

### Point-by-Point Review (1–12 & A–E)

#### 1. Registration and active-theme replacement ([manager.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L168-L252))
- **Code check:** Confirmed. [`register_theme()`](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L168-L196) defaults to `overwrite=True` and mutates `self._themes[parsed.name] = parsed` silently. Because [`set_theme()`](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L240-L241) checks `if not force and name == self._current_theme_name: return`, registering an updated version of the currently active theme and calling `set_theme(name)` is a no-op on the UI while [`current_theme`](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L83-L85) returns the new object. Also, `"system"` is overwritten in `self._themes["system"]` whenever [`set_theme("system")`](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L243-L244) is called.
- **Verdict:** **Agree.** If `register_theme()` overwrites the currently active theme, it should automatically re-apply and emit (or `set_theme` should compare theme object identity/equality, not just the string name). Reserving `"system"` so users cannot register a custom theme named `"system"` is also a clean guard.
- **Contrast:** The reviewer suggests changing `overwrite=True` to `overwrite=False` by default. Be careful: if users are iterating on a theme file or reloading via the UI, `overwrite=False` forces extra boilerplate. Keeping `overwrite=True` (or only protecting built-ins unless `overwrite=True`) is fine as long as overwriting the *active* theme triggers a refresh.

#### 2. Validate before committing state in transitions ([manager.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L243-L252), [manager.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L367-L386))
- **Code check:** Confirmed. In [`set_theme()`](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L246-L247), `self._current_theme_name = name` happens *before* `self.apply_theme()`. Even worse, in [`apply_stylesheet()`](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L375-L376), `self._custom_qss = stylesheet` is set *before* `self.apply_theme()` calls [`parse_stylesheet()`](file:///Users/nicky/code/personal/qthemer/src/qthemer/utils.py#L85). If the custom QSS has a typo like `$invalid_token`, `parse_stylesheet()` raises `KeyError`, leaving `self._custom_qss` permanently poisoned so every subsequent `set_theme()` call will also crash.
- **Verdict:** **Strongly Agree.** Building the palette and compiling the stylesheet *before* mutating `self._current_theme_name` or `self._custom_qss` is a 5-line change that completely eliminates poisoned state.

#### 3. Startup order & `QApplication` lifecycle ([manager.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L38-L72))
- **Code check:** Confirmed. [`ThemeManager.__init__`](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L58-L60) requires `initial_theme` to be in `get_builtin_themes()`. To use a custom theme at startup without flashing the default dark theme first, the caller has to pass `apply_on_init=False`, register the custom theme, and then call `restore_state()` or `set_theme(..., force=True)`. Also, if `ThemeManager()` is instantiated before `QApplication`, [`QGuiApplication.instance()`](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L63-L68) is `None`, so the OS color-scheme listener and event filter are silently never connected.
- **Verdict:** **Agree.** Accepting an optional `themes: Iterable[Theme | Path | dict]` in `__init__` (or allowing `initial_theme: str | Theme`) makes startup much cleaner.

#### 4. Persistence defaults belong to the host application ([manager.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L42-L55), [manager.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L392-L418))
- **Code check:** Confirmed. [`ThemeManager.__init__`](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L43-L53) defaults to `organization="qthemer"`, `application="workbench"`. Any two PySide6 apps on the same machine using `ThemeManager()` without arguments will overwrite each other's saved theme in the OS registry/plist/INI. Also, in [`restore_state()`](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L413-L414), if no key is saved in `QSettings`, `self._settings.value(self._settings_key, default_theme)` returns `default_theme`, and if `default_theme` isn't registered, line 417 raises an raw `KeyError` inside `set_theme()`.
- **Verdict:** **Strongly Agree.** If `QCoreApplication.organizationName()` and `applicationName()` are set on the Qt app, `QSettings()` (no args) uses them automatically; otherwise persistence should either be opt-in or use the host app's identity.

#### 5. `apply_stylesheet()` is a persistent template setter + `main.py` vs default QSS mismatch ([manager.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L367-L386))
- **Code check:** Confirmed. [`apply_stylesheet(stylesheet: str)`](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L367) does not even accept `None` in its type signature to reset back to [`build_stylesheet()`](file:///Users/nicky/code/personal/qthemer/src/qthemer/stylesheet.py#L8). Furthermore, notice how [main.py](file:///Users/nicky/code/personal/qthemer/main.py#L197-L204) manually reads `src/qthemer/themes/qss/template.qss` and calls `manager.apply_stylesheet(...)`, whereas a user who just creates `ThemeManager()` gets the much smaller `build_stylesheet()` from [stylesheet.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/stylesheet.py#L8)!
  - **Extra bug I found while checking [`ThemeSelectorDialog`](file:///Users/nicky/code/personal/qthemer/src/qthemer/widgets.py#L247-L255):** Look at [`_on_import_qss()`](file:///Users/nicky/code/personal/qthemer/src/qthemer/widgets.py#L247-L255) in `widgets.py`:
    1. If the user cancels the `QFileDialog`, `file_path` is `None`, and `open(str(file_path), "r")` tries to open a file literally named `"None"` and crashes with `FileNotFoundError`!
    2. It leaves a stray `print(file_path)` on line 250.
    3. Clicking "Import QSS" immediately mutates the global `self._manager.apply_stylesheet(qss_content)` even before the user clicks Apply/OK in the dialog, and there are two dead buttons (`import_theme_button` and `preview_theme_button` on lines 176–182) that aren't connected to anything!
- **Verdict:** **Strongly Agree**, and the dialog's QSS/theme import buttons need immediate attention alongside this.

#### 6. Public event contract ([manager.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L36), [manager.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L252), [manager.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L332-L365))
- **Code check:** Confirmed. `theme_changed` emits `str`, while [`register_widget`](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L332-L365) passes `Theme` to its callback. Calling [`apply_stylesheet()`](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L367) changes the appearance of the app without emitting any signal or refreshing preview widgets.
- **Verdict:** **Agree.** Keeping `theme_changed = Signal(str)` (or `Signal(Theme)`) is fine as long as the docs/report match reality, and making `force` keyword-only (`def set_theme(self, name: str, *, force: bool = False)`) is good Python API hygiene.

#### 7 & A. Widget-local styling semantics and `ThemedProxyStyle` ownership ([manager.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L299-L330))
- **Code check:** Confirmed, and this is a classic Qt pitfall. In [`apply_theme_to_widget()`](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L315-L324):
  ```python
  style = ThemedProxyStyle(manager=self, theme=theme, base_style="Fusion")
  widget.setStyle(style)
  ...
  for child in widget.findChildren(QWidget):
      child.setStyle(style)
  ```
  Unlike `QApplication.setStyle()`, `QWidget.setStyle()` **does not** take ownership of the `QStyle` C++ object, and `style` has no `QObject` parent and no Python attribute reference on `widget` after `apply_theme_to_widget` returns! In PySide6/Shiboken, once the local variable `style` goes out of scope at line 331 (or when garbage collection runs), either the C++ `QProxyStyle` can be destroyed while widgets still point to it (dangling C++ pointer crash), or if parented naively on every preview change, old `ThemedProxyStyle` objects accumulate on the preview widget.
  Also confirmed: [`ThemeSelectorDialog.refresh_themes()`](file:///Users/nicky/code/personal/qthemer/src/qthemer/widgets.py#L233-L240) calls `self._sync_from_manager()` (which calls `self.preview_selected_theme()` at line 278) and then immediately calls `self.preview_selected_theme()` *again* at line 240.
- **Verdict:** **Strongly Agree (Critical).** Keep a single owned `ThemedProxyStyle` on the preview widget (or parent the new style to `widget`, assign it to `widget._qthemer_style`, and `deleteLater()` the old one *after* reassigning all child widget styles).

#### 8. `ThemeSelectorDialog(manager=None)` creates a competing global manager ([widgets.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/widgets.py#L113-L115))
- **Code check:** Confirmed. `self._manager = manager or ThemeManager()` at [widgets.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/widgets.py#L115) runs `ThemeManager(apply_on_init=True)` with default `"catppuccin_mocha"`, immediately overwriting the entire `QApplication`'s palette, stylesheet, and event filter if someone instantiates `ThemeSelectorDialog(parent)` and forgets `manager=...`.
- **Verdict:** **Strongly Agree.** Make `manager: ThemeManager` a required parameter of [`ThemeSelectorDialog.__init__`](file:///Users/nicky/code/personal/qthemer/src/qthemer/widgets.py#L113).

#### 9. Dark/light toggle and `"system"` hardcode Catppuccin ([manager.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L254-L269), [builtins.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/builtins.py#L46-L68))
- **Code check:** Confirmed. [`toggle_dark_light()`](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L265-L267) always switches between `DEFAULT_LIGHT_THEME` (`"catppuccin_latte"`) and `DEFAULT_DARK_THEME` (`"catppuccin_mocha"`), and [`get_system_theme()`](file:///Users/nicky/code/personal/qthemer/src/qthemer/builtins.py#L61) always clones `DARK_THEME` or `LIGHT_THEME`.
- **Verdict:** **Agree.** Allowing `dark_theme: str = DEFAULT_DARK_THEME` and `light_theme: str = DEFAULT_LIGHT_THEME` on `ThemeManager.__init__` is very easy and makes both `toggle_dark_light()` and `"system"` work with custom themes.

#### 10. `Theme` as a resolved runtime snapshot & `palette` mutability ([tokens.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/tokens.py#L393-L440))
- **Code check:** Confirmed. Even though `Theme` has `model_config = ConfigDict(frozen=True)`, Pydantic's `frozen=True` only prevents rebinding `theme.palette = ...`; it does not prevent `theme.palette["mauve"] = "#000000"`, which mutates `DARK_THEME.palette` in-place! And yes, `_resolve_palette_references` resolves `$key` before construction, so `to_dict()` outputs hex literals rather than `$key`.
- **Verdict:** **Agree.** Documenting `Theme` as a resolved runtime snapshot (until you build Roadmap item #1 "Programmatically editing themes") and wrapping `palette` in `types.MappingProxyType` (or leaving it as a documented caveat) makes total sense.

#### 11. Authoring errors and validation consistency ([tokens.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/tokens.py#L57-L69), [tokens.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/tokens.py#L107-L116), [tokens.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/tokens.py#L252), [tokens.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/tokens.py#L403-L416))
- **Code check:** Confirmed! Look at [`Theme._resolve_palette_references`](file:///Users/nicky/code/personal/qthemer/src/qthemer/tokens.py#L410-L415):
  ```python
  if isinstance(palette_raw, dict) and palette_raw and isinstance(tokens_raw, dict):
      return {**data, "tokens": _resolve_refs(tokens_raw, palette_raw)}
  ```
  - If `palette` has at least one entry and a token uses `"$missing"`, [`_resolve_refs`](file:///Users/nicky/code/personal/qthemer/src/qthemer/tokens.py#L64) raises a raw `KeyError` (not a Pydantic `ValidationError`, because `KeyError` inside a `mode="before"` validator is not caught by Pydantic—only `ValueError`, `TypeError`, or `AssertionError` are converted into `ValidationError`!).
  - If `palette` is empty `{}` or omitted, `and palette_raw` is `False`, so `_resolve_refs` is skipped entirely and `"$missing"` fails later in `_validate_qt_color` with `ValidationError("Invalid color value: '$missing'")` instead of telling the user it's an undefined palette reference!
  - And in [`SurfaceTokens._default_border_focus`](file:///Users/nicky/code/personal/qthemer/src/qthemer/tokens.py#L112), passing `border_focus=""` (an invalid empty color) is silently overwritten by `data["border"]` because `not data.get("border_focus")` is `True` for `""`.
- **Verdict:** **Strongly Agree.** Changing `raise KeyError(...)` to `raise ValueError(...)` in `_resolve_refs`, removing `and palette_raw` so `$refs` are always checked even when `palette` is empty, and checking `"border_focus" not in data` fixes all of these cleanly.

#### 12. Reduce ambiguity (`get_color` vs `ColorTokens.get`, private UI methods)
- **Code check:** Confirmed. [`ThemeManager.get_color()`](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L143-L148) falls back to `self.current_theme.palette[token_name]`, which works for Catppuccin (`"mauve"`), but fails when the user switches to a theme whose `[palette]` uses different key names (or no palette at all).
- **Verdict:** **Mostly Agree.** Encouraging semantic tokens (`surface.background`) over raw palette keys is right, though keeping a separate `get_palette_color()` or keeping the fallback for convenience isn't harmful if documented.

#### B. Callback registration widget retention ([manager.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L332-L365))
- **Code check:** Confirmed. In [`register_widget(widget, callback)`](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L349-L365), `_slot` closes over `callback` and is appended to `self._widget_callbacks`.
  1. If `callback` is a bound method of `widget` (e.g. `manager.register_widget(plot_widget, plot_widget.update_theme)`), `self._widget_callbacks` holds a strong reference to `_slot` → `callback` → `plot_widget`, preventing Python's refcount from ever collecting `plot_widget` unless its C++ side is explicitly destroyed via parent teardown or `deleteLater()`.
  2. If `callback(self.current_theme)` on line 365 raises an exception during `register_widget()`, `_slot` is already registered in `self._widget_callbacks` and connected to `self.theme_changed`!
  3. There is no `unregister_widget` or returned unsubscribe callable.
- **Verdict:** **Strongly Agree.**

#### C & D. Icon disk cache ([utils.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/utils.py#L19-L36)) and `polish()` side effects ([style.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/style.py#L73-L84))
- **Code check:** Confirmed.
  - [`_get_colored_icon_path()`](file:///Users/nicky/code/personal/qthemer/src/qthemer/utils.py#L19-L36) writes SVGs to `/tmp/qthemer_icons/{icon_name}_{clean_hex}.svg`. Notice that if a template SVG changes in a new version of `qthemer`, `/tmp/qthemer_icons/` still serves the stale cached file if it exists (`if not target_path.exists():`). Also, `clean_hex` isn't lowercased/normalized (`#AABBCC` vs `#aabbcc`).
  - [`ThemedProxyStyle.polish()`](file:///Users/nicky/code/personal/qthemer/src/qthemer/style.py#L78-L84) mutates every `QAbstractButton` with `StrongFocus` into `TabFocus` and modifies `QAbstractSpinBox.lineEdit().setTextMargins(6, 0, 0, 0)` with no `unpolish()`.
- **Verdict:** **Agree.**

---

## Part 2: How Should You Prioritize These? (Recommended Order)

The numbering in [review.md](file:///Users/nicky/code/personal/qthemer/review.md) (`1` through `12`, then `A` through `E`) is grouped **by topic** (State → Lifecycle → Styling → Dialogs → Tokens → Memory/Performance), **not by implementation urgency or dependency order**.

If I were tackling this as the lead engineer on `qthemer`, I would re-order the work into **4 logical phases** from highest-risk/lowest-effort bugs to broader API design changes:

### Phase 1: Crash Risks, Memory/Object Ownership & Broken UI Controls (Do First)
These are actual runtime bugs, Qt C++ lifetime hazards, or broken dialog interactions:
1. **Fix `ThemeSelectorDialog` broken buttons & QSS import crash** ([widgets.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/widgets.py#L113-L115), [widgets.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/widgets.py#L176-L186), [widgets.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/widgets.py#L233-L255)) — *(Review #8 & #5/A)*
   - Require `manager` in `ThemeSelectorDialog` (or don't let `None` silently overwrite global app state).
   - Fix `_on_import_qss()` when the user cancels the file dialog (`if file_path is None: return`), remove `print(file_path)`, and wire up or remove the dead `import_theme_button` / `preview_theme_button`.
   - Remove the duplicate `self.preview_selected_theme()` call in `refresh_themes()`.
2. **Fix `ThemedProxyStyle` lifetime in `apply_theme_to_widget()`** ([manager.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L299-L330)) — *(Review #A)*
   - Keep an explicit reference/parent for the widget-local `ThemedProxyStyle` on the root preview widget and reuse/replace it safely so C++ `QStyle` pointers are neither garbage-collected prematurely nor leaked on every combo-box change.
3. **Validate before committing state in `set_theme()` and `apply_stylesheet()`** ([manager.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L221-L252), [manager.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L367-L386)) — *(Review #2)*
   - Compile the stylesheet and build the palette *before* mutating `self._current_theme_name` or `self._custom_qss`.
4. **Fix `register_widget()` callback retention & failure order** ([manager.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L332-L365)) — *(Review #B)*
   - Call `callback(self.current_theme)` before appending/connecting (or roll back on exception), return an unsubscribe function, and avoid strong-reference cycles on bound widget methods (e.g., using `weakref.WeakMethod` when `callback` is a bound method).

### Phase 2: Data Model & Registry Correctness (Quick, Contained Fixes)
These have clear unit test boundaries and prevent subtle bugs when loading/switching themes:
5. **Fix token validation edge cases** ([tokens.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/tokens.py#L57-L69), [tokens.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/tokens.py#L107-L116), [tokens.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/tokens.py#L252), [tokens.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/tokens.py#L403-L416)) — *(Review #11 & #10)*
   - In `_resolve_refs()`, raise `ValueError` instead of `KeyError` so Pydantic consistently wraps it in `ValidationError`, and run `_resolve_refs()` even when `palette` is empty.
   - Replace `not data.get("border_focus")` with `"border_focus" not in data`, and fix `data.get("plot") or {}` when an invalid non-empty/empty dict is passed.
   - Make `Theme.palette` immutable (or enforce read-only access).
6. **Active-theme replacement & `"system"` reservation** ([manager.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L168-L252)) — *(Review #1)*
   - Disallow registering a custom theme named `"system"`.
   - If `register_theme()` overwrites `self._current_theme_name`, automatically re-apply the theme and emit `theme_changed`.

### Phase 3: Core API Ergonomics & Host App Integration
Once the bugs and state invariants are solid, refine the developer-facing API:
7. **Stylesheet template reset & styling mode contract** ([manager.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L367-L386)) — *(Review #5)*
   - Allow resetting `_custom_qss` (`apply_stylesheet(None)` or `set_stylesheet_template(None)`), and unify the story between `build_stylesheet()` and `template.qss` (which aligns directly with Roadmap item #2).
8. **Configurable dark/light pair for `toggle_dark_light()` and `"system"`** ([manager.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L254-L269), [builtins.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/builtins.py#L46-L68)) — *(Review #9)*
   - Let `ThemeManager` configure `dark_theme` and `light_theme` names instead of hardcoding Catppuccin Mocha/Latte.
9. **Startup order & `QSettings` defaults** ([manager.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L38-L72), [manager.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L392-L418)) — *(Review #3 & #4)*
   - Allow passing custom themes into `ThemeManager.__init__` and use host `QApplication` organization/app names (or opt-in persistence) instead of hardcoding `("qthemer", "workbench")`.
   - Validate `default_theme` explicitly in `restore_state()`.

### Phase 4: Polish, Documentation & Lower-Priority Refinements
10. **Signal & lookup contract cleanup** ([manager.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L36), [manager.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/manager.py#L129-L149)) — *(Review #6 & #12)*
    - Make `force` keyword-only on `set_theme()`, underscore internal dialog setup helpers (`_init_ui`, `_init_preview`), and align `report.md` / docstrings on `theme_changed(str)`.
11. **Style `polish()` side effects & SVG icon cache key normalization** ([style.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/style.py#L73-L84), [utils.py](file:///Users/nicky/code/personal/qthemer/src/qthemer/utils.py#L19-L36)) — *(Review #C, #D, #7)*
    - Normalize hex strings in `_get_colored_icon_path()`, review whether `polish()` should alter button `focusPolicy`, and document `apply_theme_to_widget()` as a one-shot preview/snapshot helper unless you specifically want to build full subtree theme tracking.
