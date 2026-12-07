# AGENTS.md - qthemer

`qthemer` is a runtime dynamic PySide6 theme manager for custom apps.

## Critical Rules

1. **ALWAYS read the actual file from disk before editing.** The git committed state is irrelevant; the user often has uncommitted changes. Trust `read_file`, not `git`.
2. **Do not edit, create, or delete files unless explicitly asked** (e.g., when only asked to explain, review, or plan).
3. **Do not run state-changing `git` or `gh` commands** (`git add`, `git commit`, `git push`, `gh pr create`). Draft Conventional Commit messages (subject + body) when asked so the user can run them manually.


## Quick Commands

### Test, Lint & Format
- **Test**: `QT_QPA_PLATFORM=offscreen uv run pytest` 
- **Lint**: `uv run ruff check src/ tests/`
- **Type-check**: `uv run ty check`
- **Format**: `uv run ruff format src/ tests/`
- **Config**: `pyproject.toml` — line length 88, NumPy docstring convention, preserve quote style

### CLI & Package
- **Demo**: `uv run qthemer-demo` (`src/qthemer/__main__.py`)
- **Install dev**: `uv sync` *(or `uv pip install -e ".[dev]"`)* — dev extras: `pytest`, `ruff`, `ty`
- **Package manager**: `uv` (`uv.lock`)

---

## Guidelines

Behavioral guidelines to reduce common LLM coding mistakes. Merge with project-specific instructions as needed.

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

## 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

## 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

## 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

## 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

---

**These guidelines are working if:** fewer unnecessary changes in diffs, fewer rewrites due to overcomplication, and clarifying questions come before implementation rather than after mistakes.

