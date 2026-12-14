---
name: refactor
description: "Perform an explicitly requested behavior-preserving extraction, rename, or reorganization. Use simplify for routine cleanup of a finished change; do not turn investigation into a rewrite."
---

# Refactor: Preserve Behavior

## Scope and baseline

- Identify the requested transformation, the task-owned files, callers, and behavior that must stay stable. Preserve unrelated edits.
- Read existing tests and run the relevant baseline. Add characterization coverage where the affected behavior lacks a meaningful check; do not add tests merely to mirror the transformation.
- Briefly state the approach and proceed within the authorized scope. Ask only when a material behavior or scope choice is unresolved.

## Transform and verify

1. Make one useful, bounded transformation at a time.
2. Run focused/related tests after each transformation. Broaden testing when shared boundaries, failures, or changed dependencies justify it; do not rerun the entire suite after every local edit.
3. If a transformation breaks behavior, diagnose it and fix or undo only your own change. Do not rewrite assertions solely to bless a regression.
4. For shared extraction, use `codebase-design` as the single source of design guidance. Its default is three independent occurrences before extracting, with exceptions for an existing shared module that already fits, or duplication where a fix in one copy must be made in every copy.
5. When the whole transformation is done and its tests pass, run `simplify` once over the full diff, then `code-review`. Do not review after each transformation.

Run the applicable delivery checks once the final changes are ready, reusing valid results and rerunning only what subsequent relevant changes invalidate. Report the preserved behavior, useful structural improvement, and checks performed.

Do not commit, push, install dependencies, or publish merely because this skill was invoked. Follow authorization already given. If the requested change needs different observable behavior, make that scope explicit and use `tdd` for the authorized behavior change.
