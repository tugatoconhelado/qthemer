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
