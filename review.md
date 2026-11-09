# Assessment of the Current Remediation Report

## Verdict

**The API decisions are sound and most changes work as reported.** Keeping style mode as an application policy, removing deferred setters, exposing a cached applied stylesheet, and using ordinary appearance notifications simplify the integration model substantially.

There are two material implementation gaps:

1. Rendering preparation protects the visible application, but failed theme selection, active replacement, and OS changes can still publish new manager state.
2. Full-mode spinbox cleanup tracks whether a widget was modified, but does not preserve its original margins.

There is also a smaller behavioral-boundary issue: QSS import still changes the application immediately even if the selector is subsequently cancelled.

I would keep this architecture and address those focused issues, rather than reopen the entire API design.

## Scope and verification

As requested, I did not inspect or run the deferred test suite, and did not assess docstring completeness. The README was not read. Only this review file was changed; existing report/source changes were left untouched.

Verification used source inspection and bytecode-disabled, offscreen runtime probes. Manager probes used in-memory settings; the QSS-import probe used a temporary file outside the project. No implementation files or test files were created or edited.

These were focused behavioral checks, not a native-memory benchmark or comprehensive visual review.

## Report claims: disposition

| Report item | Assessment |
|---|---|
| Style mode is an application-level policy rather than a dialog preference | Implemented; a good simplification. |
| Preview uses the application's mode | Verified for a light theme under full, minimal, and palette application modes. |
| Palette and stylesheet are built before Qt application mutations | Implemented in `_apply_theme()`. |
| Invalid template replacement rolls back | Verified; subsequent theme selection succeeds. |
| Failed full-mode activation restores the previous mode | Verified. |
| Immediate public setters, no deferred flags | Implemented. |
| `stylesheet` returns the applied snapshot without rebuilding | Verified by making the builder fail if called during property access. |
| Custom template scope is full mode | Consistent with the builder's runtime behavior. |
| Mode/template setters notify consumers | Verified for mode changes; template notification is present in the successful path. |
| Injected settings are used directly | Verified. |
| Non-token attributes are rejected | Verified for `surface.__module__`; declared-field checks are present. |
| Palette/minimal avoid full-mode interaction adjustments | Verified in direct polish/unpolish probes. |
| Tagged cleanup preserves original widget configuration | Partially true: button tracking improves ownership; spinbox margins are not preserved. |
| Full template is lazy-loaded | Verified that a minimal-mode manager leaves the template unloaded. |
| Application proxy is reused | Verified across mode changes; the tracked proxy identity remains unchanged. |

## 1. Remaining state-integrity gap: preparation is still too late for manager state

**Priority: high.**

Relevant code:

- `src/qthemer/manager.py:208–226`: registration/replacement.
- `src/qthemer/manager.py:282–287`: theme selection.
- `src/qthemer/manager.py:307–316`: preparing and applying appearance.
- `src/qthemer/manager.py:460–464`: OS-driven system updates.

The new ordering in `_apply_theme()` is a real improvement: stylesheet compilation happens before `setStyle`, `setPalette`, and `setStyleSheet`. A compilation failure therefore leaves the prior Qt appearance intact.

However, several callers publish candidate state **before entering `_apply_theme()`**:

```python
self._theme = theme
self._apply_theme()
```

Registration also replaces the registry entry first; system updates publish the new system snapshot first.

If building then fails, the visible application is protected but the manager's public state is not.

### Runtime evidence

With a deliberately injected `OSError` from stylesheet building, representing an unavailable icon cache/resource:

```text
failed set_theme:
    manager theme changed: yes
    previous application stylesheet retained: yes

failed active register_theme replacement:
    registry entry changed: yes
    active theme changed: yes

failed OS dark-to-light update:
    resolved system theme changed: yes
    candidate rendering did not succeed
```

The fault was injected, rather than evidence of a filesystem problem on this machine. The resulting state divergence is directly observable in the current implementation.

There is a recovery trap too: after failed `set_theme(target)`, selecting `target` again can hit the same-name no-op, even though its appearance was never applied.

### Recommended change

Use the candidate theme as an explicit input to preparation:

1. Resolve the candidate Theme and any affected system snapshot.
2. Build the palette and stylesheet from that candidate without changing live state.
3. Commit the selected/registered objects.
4. Apply the already prepared result.
5. Persist and notify after successful application.

A small private preparation helper is sufficient. Do not reintroduce deferred setters or a transaction framework.

The existing rollback around `set_style_mode()` and `set_stylesheet()` already solves their compilation-failure cases. Extend the same invariant to theme selection, active registry replacement, and OS updates. This is not a request for rollback of every possible Qt failure: input/resource/compilation failure is the relevant boundary.

## 2. Full-mode spinbox restoration does not preserve original margins

**Priority: medium.**

**Source:** `src/qthemer/style.py:83–107`.

The new mode gate and ownership tags are useful improvements:

- Palette and minimal modes do not perform these full-mode modifications.
- A button originally using TabFocus is no longer blindly changed to StrongFocus during cleanup.

For spinboxes, however, `_qthemer_spin_margins` stores only `True`:

```python
target.lineEdit().setTextMargins(6, 0, 0, 0)
target.setProperty("_qthemer_spin_margins", True)
```

Cleanup resets margins to `(0, 0, 0, 0)`, not their previous values.

### Runtime evidence

Starting with a TabFocus button and spinbox margins `(1, 2, 3, 4)`:

| Mode | Button after polish/unpolish | Spinbox margins after polish/unpolish |
|---|---|---|
| full | TabFocus | `(0, 0, 0, 0)` |
| minimal | TabFocus | `(1, 2, 3, 4)` |
| palette | TabFocus | `(1, 2, 3, 4)` |

Therefore the report is correct about limiting changes to full mode, but overstates preservation of pre-existing host configuration.

### Recommended change

Save the original `QMargins` or a four-value tuple, once before the first modification, and restore that value on unpolish. Repeated polish calls must not overwrite the original with qthemer's already-adjusted margins. Clear the saved value after restoring.

Alternatively, remove the text-margin mutation if QSS spacing provides the desired result. The remaining focus-policy adjustment is an intentional full-mode interaction choice; it should not be confused with merely changing colors.

## 3. The selector is theme-only in selection, but not in import side effects

**Priority: medium; behavior policy to resolve.**

**Source:** `src/qthemer/widgets.py:249–256`.

Removing the style-mode combo fixes the specific cross-mode preview problem. The dialog still accepts QSS import and immediately calls:

```python
self._manager.set_stylesheet(qss_content)
```

That applies a global template before Apply/OK. Rejecting the dialog does not undo it.

### Runtime evidence

Importing a valid temporary QSS file and then rejecting the dialog left:

```text
global stylesheet changed: yes
active theme identifier unchanged: yes
```

Likewise, importing a replacement of the currently active theme can immediately reapply through `register_theme()`.

This is not a missing file-loader feature. It is the lifecycle semantics of the existing import action.

### Recommended decision

Choose one explicit policy:

- Stage imported appearance changes until Apply/OK; or
- Treat Import as an independent immediate command and make that distinction clear in the interaction; or
- Keep application-template import outside the theme-selection dialog, consistent with style mode being application policy.

Registry installation itself need not be rolled back merely because selection is cancelled. Distinguish adding an available theme from applying new appearance. Do not promise that Cancel leaves appearance untouched while import has already committed it.

## What I would keep

### Application-owned style mode

This is a sensible reduction in scope. The dialog need not let users reconfigure the whole rendering strategy. Theme-only persistence now matches the theme choice exposed by the selector; there is no need to persist style mode just to satisfy the previous design.

In focused probes, a light preview input had the expected `#ffffff` base in all three corresponding application modes. That verifies the previously failing simple preview case. It is not a guarantee for every external stylesheet or custom-painted widget.

### Immediate setters and cached applied output

Removing public deferred flags avoids a substantial class of pending-state ambiguity. Returning `_applied_stylesheet` also makes reading the property predictable and side-effect free.

Retain the distinction between the applied snapshot and a template being stored but unused in non-full modes. Activating full mode is where a dormant custom template must compile; rollback of that activation now works.

### A single appearance notification

Using `theme_changed(str)` for theme, template, and mode application is workable even when the identifier is unchanged. Consumers can read `manager.theme` and `manager.style_mode` after the event.

There is no need to add several signals merely because the name is broad. Registry additions without application still do not trigger an automatic selector refresh, but that can remain a consciously manual operation for this pass.

### Settings injection, lazy loading, and public exports

These are useful improvements without appreciable API complexity:

- Explicit settings injection supports host-specific backends without bringing back separate organization/application parameters.
- Palette/minimal construction no longer depends on reading the unused full template.
- Exporting `StyleMode` and `ThemeSelectorDialog` supports the intended public integration surface.

### Proxy reuse

Tracking the actual application proxy addresses replacement churn caused by Qt stylesheet wrappers. Ordinary switching reused the same proxy in the probe.

The manager should be treated as the application style owner during that lifetime. Replacing `QApplication`'s style externally is a separate ownership scenario; no such replacement/lifetime stress check was performed here.

## Performance and memory scope

Nothing in these changes demonstrates a new large retained object or native-memory leak. The cached applied stylesheet is one bounded string, and lazy template loading/proxy reuse remove unnecessary work.

Global item-view relayouts, the Python event filter, icon filesystem costs, and disk-cache maintenance remain profiling topics. I did not benchmark them in this pass and would not expand this report into another architecture review without measurements.

## Recommended next step

1. Prepare candidate themes before publishing them in selection/replacement/OS paths.
2. Save actual original spinbox margins instead of a boolean marker.
3. Choose the import-versus-Cancel behavior explicitly.

**Bottom line:** most of the report is supported by the implementation. Keep the simplified design. The remaining work is a small set of state and interaction boundaries—not another broad API redesign.
