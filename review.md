# Verification of API & Lifecycle Remediation

Date: 2026-11-06

## Verdict

**The earlier review was substantially taken into consideration, but “All Review Findings Remediated” is not yet supported by the implementation.** Several important fixes are correctly implemented and tested. Others address only part of the original finding, and a few fixes introduce or expose edge-case regressions.

This is not a recommendation to redesign the package again. Finish the invariants around immutable themes, system-theme updates, and host-widget state restoration; explicitly defer the broader API decisions instead of describing them as completed.

Only this review file was changed. The README was not read. Existing changes to `report.md` and `roadmap.md` were left untouched.

## Validation performed

- Read the updated `report.md`, current implementation, relevant tests, and roadmap.
- Ran the suite with bytecode writing and pytest's project cache disabled:

  ```sh
  PYTHONDONTWRITEBYTECODE=1 QT_QPA_PLATFORM=offscreen python3 -m pytest -q -p no:cacheprovider
  ```

  **Result: 38 passed in 1.66s.** The report's 37-test count is slightly out of date; its claim that the suite passes is supported.
- Ran focused, non-persistent Python probes for omitted palettes, native Pydantic serialization/deep copying, polish/unpolish restoration, color normalization, failed pair updates, system-theme replacement, and unsubscribe retention.
- Used in-memory settings and fault injection for manager probes. No implementation or test files were created or edited. Runtime-generated test data used temporary locations.
- No rendered accessibility review, large-dataset benchmark, or native-memory profiling was performed. Passing the suite is not proof of all lifecycle or performance properties.

Line references below refer to the implementation as inspected for this verification.

## Original findings: status matrix

| Original finding | Status | Verification |
|---|---|---|
| 1. Active replacement and reserved `system` | Mostly resolved | Direct replacement reapplies and notifies; user registration of `system` is rejected. Replacing the backing theme of active system mode is still stale. `overwrite=True` and lack of registry notifications remain design decisions. |
| 2. Validate before committing state | Partially resolved | `set_theme`, direct active replacement, and template updates prepare before committing. OS-change and pair-update paths do not consistently follow that rule. |
| 3. Startup and constructor themes | Resolved for normal QWidget applications | Custom definitions/paths can be supplied at construction; missing application raises. The guard should require `QApplication`, not merely a non-None application instance. |
| 4. Host-owned persistence | Mostly resolved | Host identifiers are preferred, and restore fallback is validated upfront. Shared fallback identifiers remain when host identity is absent; save/restore asymmetry and sync-error policy are unchanged. |
| 5. Persistent template reset and styling contract | Partially resolved | `apply_stylesheet(None)` resets correctly. Host-QSS layering is absent; explicit styling modes are deferred in the roadmap. The setter's persistent nature is now documented. |
| 6. Public events and signatures | Partially resolved | `force` is keyword-only; the report correctly states the string payload. Template changes still have no appearance notification. |
| 7 / A. Local styling and style ownership | Ownership fix resolved; API semantics still open | One parent-owned local proxy is reused, and redundant refresh was removed. Snapshot/follow/clear semantics and dynamically added descendants remain unspecified. |
| 8. Shared manager for selector | Behavior resolved | Missing manager is rejected. Constructor signature, docstring, and dead fallback expression still describe/retain the old optional behavior. |
| 9. Configurable dark/light pair | Implemented, with correctness gaps | Custom pairs drive toggling and system selection. Partial failed updates and backing-theme replacement need fixes. |
| 10. Theme immutability and resolved-snapshot contract | Partially resolved, with regressions | Explicit palettes are immutable. Omitted palettes are not. Native Pydantic serialization/deep copying breaks with mapping proxies. Authoring-versus-runtime export semantics are still not explicit in the model docs. |
| 11. Reference errors and falsy-input defaults | Original cases resolved | Undefined references use `ValidationError` for dictionary input with omitted/empty/populated palettes; explicit invalid optional values are no longer silently replaced. |
| 12. Lookup and public-surface ambiguity | Partially resolved | Internal dialog setup methods are private. Token/palette lookup conflation, Python-versus-QSS token spelling, and duplicate system-theme entry points remain. |
| B. Subscription retention and unsubscribe | Substantially resolved | Python bound methods are weakly held; initial failure leaves no subscription; unsubscribe is idempotent. Strong closures remain intentionally retained, and retaining an unsubscribed handle still retains captured data. |
| C. Cache normalization and bounded storage | Partially resolved | RGB spelling is canonicalized, but alpha is lost. No cache versioning, pruning, or bounded-storage policy was added. |
| D. Styling should preserve host behavior | Not fully resolved | `unpolish` exists, but restores hardcoded defaults rather than original settings. Interaction changes remain in `polish`. |
| E. Lifetime and performance validation | Improved, incomplete | Regression tests pass. No scale benchmark or native lifetime/memory measurement establishes the broader performance claims. |

## Confirmed remaining defects and regressions

### 1. High: omitted palettes are still mutable

**Source:** `src/qthemer/tokens.py:391–403`
**Evidence:** runtime reproduction.

The palette field uses a normal dictionary default factory. Pydantic does not validate defaults here, so the `after` field validator that installs `MappingProxyType` is skipped when `palette` is omitted.

```python
theme = Theme(
    name="custom",
    display_name="Custom",
    is_dark=True,
    tokens=DARK_TOKENS,
)
theme.palette["invalid"] = "not-a-color"  # Currently succeeds.
```

The new immutability test only checks `DARK_THEME`, whose palette is explicitly supplied. Therefore the report's unconditional immutability claim is incorrect.

**Recommendation:** validate the default or supply an immutable default through a supported field representation. Cover omitted, explicitly empty, and populated palettes. Ensure all construction paths produce the same public representation.

### 2. Medium: the mapping-proxy fix breaks inherited Pydantic operations

**Source:** `src/qthemer/tokens.py:399–403, 426–440`
**Evidence:** runtime reproduction on the installed environment.

For a theme with an explicit palette:

| Operation | Current result |
|---|---|
| `theme.to_dict()` | Works via the custom conversion |
| `theme.model_dump_json()` | `PydanticSerializationError` |
| `theme.model_dump(mode="json")` | `PydanticSerializationError` |
| `theme.model_copy(deep=True)` | `TypeError: cannot pickle 'mappingproxy' object` |
| Plain `model_dump()` | Can warn and retain a non-plain mapping proxy |

The custom JSON round-trip test only exercises `to_dict()`, so it misses these failures.

**Recommendation:** use an immutable representation with serialization/copy support, or implement the corresponding support explicitly. A field serializer can address export but does not by itself solve deep copying. If only custom export is supported, document that limitation rather than leaving the normal BaseModel API unexpectedly broken.

### 3. High: replacing a system backing theme does not refresh active system mode

**Source:** `src/qthemer/manager.py:240–248, 523–534`
**Evidence:** runtime reproduction with OS dark-mode detection fixed to a deterministic value.

When `current_theme_name == "system"`, replacing the configured dark theme enters the ordinary non-active registration branch. The concrete theme changes, but the generated system snapshot and visible application remain unchanged.

Observed:

```text
registered dark accent: #123456
resolved system accent: #cba6f7
```

The direct-active replacement test does not cover this dependency.

**Recommendation:** account for the selected system snapshot's dependency on its configured backing theme. Prepare the replacement and resulting system snapshot before publishing either, then apply/notify once if the effective theme changed. Do not needlessly apply when only the currently unused side of the pair changes.

Also consider freshness of the system entry used for previews: OS-change handling currently refreshes it only while system mode is active.

### 4. High: system and pair updates bypass the new state-safety boundary

**Source:** `src/qthemer/manager.py:503–521, 575–580`
**Evidence:** runtime reproduction, including an injected stylesheet-compilation failure.

There are two distinct cases:

1. `set_dark_light_themes(dark="dracula", light="missing")` raises for the light theme **after changing the dark selection**. A failed multi-field operation leaves partial configuration behind.
2. The OS-change handler assigns the new `self._themes["system"]` before calling `apply_theme()`. If preparation fails, `current_theme` exposes new colors while the application retains its previous appearance. The pair setter also publishes a new system snapshot before its forced transition is prepared.

Observed after an injected compilation failure:

```text
manager background: #123456
visible background: #1e1e2e
```

The report accurately describes improved preparation for the three named methods, but the overall claim of transactional transitions is broader than the implementation supports. Compilation safety also does not imply full rollback for arbitrary Qt application errors.

**Recommendation:** validate both candidate pair members first, build/compile the candidate system snapshot without mutating live configuration, then commit/apply through the same transition path. The OS handler should reuse that path rather than manually publishing state first.

### 5. Medium: `unpolish()` changes legitimate host settings instead of restoring them

**Source:** `src/qthemer/style.py:77–101`
**Evidence:** runtime reproduction.

The report calls this restoration, but the implementation guesses the original values:

- A button originally configured with `TabFocus` becomes `StrongFocus` after polish/unpolish.
- Spinbox margins originally `(1, 2, 3, 4)` become `(0, 0, 0, 0)`.

Adding an inverse-looking function is not sufficient: only buttons that qthemer actually changed should be restored, and original values must be preserved. Repeated polish calls must not overwrite the saved original with an already-modified value.

**Recommendation:** preferably avoid changing focus behavior for a colorscheme. If these modifications are retained, preserve original per-widget state, restore only changes owned by the style, and consider application changes made while the style is installed. Add tests with preconfigured TabFocus and nonzero margins.

### 6. Medium: RGB normalization loses transparency and creates incorrect cache aliases

**Source:** `src/qthemer/utils.py:19–35`
**Evidence:** runtime color-normalization probe plus inspection of filename/SVG generation.

Default `QColor.name()` drops alpha:

```text
#80ff0000 -> #ff0000
#ffff0000 -> #ff0000
transparent -> #000000
opaque black -> #000000
```

Both the cache key and generated SVG replacement use this alpha-free value. Transparent icons can become opaque; distinct requested colors share a file.

**Recommendation:** preserve alpha in cache identity and render it using SVG-compatible color/opacity encoding. Qt's ARGB hex spelling should not simply be assumed to have the same meaning in SVG. Alternatively, explicitly reject alpha-bearing icon colors if unsupported.

Cache normalization fixes duplicate RGB spellings; it does not fix stale assets across package versions or unbounded growth by distinct colors.

### 7. Lower priority: retained unsubscribe handles retain captured data after disconnecting

**Source:** `src/qthemer/manager.py:412–451`
**Evidence:** weak-reference and garbage-collection probe.

The bound-method fix works for the common Python widget-method case and is a genuine improvement. Ordinary callbacks/closures are still strongly held, which is reasonable while subscribed.

However, the unsubscribe closure retains `_cleanup`, which retains `_slot`, which retains `strong_cb`. Calling unsubscribe disconnects the callback but does not clear those references. A caller storing disposed handles can retain large callback captures until the handles themselves are dropped.

Observed: a captured payload remained alive after `unsubscribe()`, then was released after deleting the unsubscribe handle.

**Recommendation:** clear the subscription's strong callback reference during disposal. Document that arbitrary closures can retain widgets while subscribed. This is bounded retention associated with retained handles, not evidence that all subscriptions leak indefinitely.

## API decisions still open, rather than implementation defects

These were part of the previous review and were not all addressed by the remediation. Some are sensible deferrals.

### Styling modes and application-QSS composition

`apply_stylesheet(None)` is a useful, correctly implemented reset. Its docstring now explains persistent template replacement, so renaming it is not mandatory. However:

- No separate host-QSS append/override layer exists.
- A normal manager still differs from the full-template demo setup.
- Explicit modes are correctly listed as future work in `roadmap.md`.

Mark this as partial/deferred, not fully remediated.

### Registry and appearance notifications

`theme_changed(str)` and keyword-only `force` now match the report. Nevertheless:

- No registry-change event updates open selectors after theme additions.
- Template replacement/reset applies appearance without a notification.
- The import handler manually refreshes its own preview, but programmatic callers and other previews do not receive an appearance event.

Choose a deliberate signal contract. Not every operation must emit `theme_changed`, but integrations need to know which event to subscribe to.

### Local styling semantics

The main ownership issue is fixed: an owned proxy is reused, and the new test verifies identity, parentage, and bounded proxy count across two applications.

The original API questions remain:

- Is this explicitly a one-shot snapshot?
- How does a caller clear the local overrides?
- What happens to new or reparented children?
- How are pre-existing local palettes/stylesheets preserved?

A narrow documented preview helper is acceptable; implementing a general live-subtree system is not required just to close the ownership issue.

### Persistence and startup

Using host organization/application names is a substantial improvement. The fallback can still share the old library namespace when host identity is absent. That should be intentional and documented, or persistence should require identity/explicit settings.

Startup correctly rejects a missing app, but the check is only `app is None` (`manager.py:60–65`). A `QGuiApplication` without Widgets is accepted while `_apply_prepared_theme` silently returns unless it finds `QApplication` (`manager.py:487–489`). For a PySide6 Widgets package, requiring the actual supported application class is clearer.

Automatic saving versus explicit restoration, and synchronous settings-flush/error policy, remain unchanged. They are not necessarily bugs, but need a documented canonical lifecycle.

### Public-surface cleanup

- Dialog setup helpers were correctly made private.
- The dialog now rejects `manager=None`, but its signature/docstring still advertise optional creation, and `self._manager = manager or ThemeManager()` remains (`widgets.py:105–120`). Use a required manager parameter and direct assignment when cleaning this up.
- `get_color()` still mixes semantic token lookup and arbitrary scheme palette keys (`manager.py:171–190`). This can remain a convenience if explicit, but semantic lookup should be the recommended portable path.
- Exported `get_system_theme()` still generates the fixed bundled pair, while the manager resolves a configurable pair (`builtins.py:46–68` versus `manager.py:523–534`). Document the distinction or consolidate the public story.
- Theme exports still flatten references; the model docs do not clearly distinguish resolved snapshots from editable authoring definitions.
- Keeping `overwrite=True` is a defensible design choice, especially for reload workflows. It is not a defect solely because the previous review preferred the safer default; document collision behavior instead of claiming this recommendation was implemented.

## Memory/performance assessment

There is still no evidence of a giant hidden in-memory structure or a demonstrated unbounded native-memory leak. The local proxy reuse and weak bound-method subscription changes address the main earlier risks.

Remaining known costs are unchanged:

- Application-wide widget traversal and synchronous item-view layouts on each global application (`manager.py:498–501`).
- A Python application-wide event filter for tree Show events (`manager.py:105–110, 582–586`).
- Application-proxy detection based on `app.style()` identity/type despite possible Qt stylesheet wrapping (`manager.py:491–493`). This can cause replacement churn; Qt-owned replacement is not by itself evidence of accumulating leaked styles.
- Synchronous icon filesystem checks and an unversioned/unbounded disk cache.
- Strong retention by arbitrary subscribed closures and by retained disposed handles, as explained above.

These should remain profiling targets. A quick passing suite is not a theme-switch scalability benchmark.

## Recommended next pass

1. **Close integrity defects:** freeze omitted palettes and make system dependency/pair/OS transitions consistent with the preparation boundary.
2. **Fix remediation regressions:** original-state restoration, alpha-aware icon generation, and native serialization/copy behavior.
3. **Tighten lifecycle documentation:** required manager, actual QApplication requirement, resolved Theme semantics, strong-closure behavior, and local snapshot scope.
4. **List deliberate deferrals explicitly:** styling modes, host-QSS layering, registry/appearance events, and cache/scale profiling.
5. **Add tests for the actual gaps**, not just the happy paths:
   - Omitted, empty, and populated palette immutability.
   - Native JSON serialization and deep copy.
   - Replacing a configured backing theme while system is active.
   - Invalid second member in a pair update; assert neither member changed.
   - OS/pair compilation failure; assert published theme and visible colors remain consistent.
   - Preconfigured focus policies and margins across repeated polish/unpolish.
   - Transparent versus opaque cache identity and generated SVG opacity.
   - Disposal of callback captures while the unsubscribe handle remains stored.

**Bottom line:** meaningful progress and a passing suite, but the right status is “major fixes implemented; verification found remaining edge cases and deferred API contracts,” not “all findings remediated.”
