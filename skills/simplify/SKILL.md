---
name: simplify
description: "Clean up a finished change for reuse, clarity and efficiency without changing behaviour, then re-run its tests. Use once when the work is functionally complete and green, before code-review, or when the user asks to simplify or tidy code. Skip for docs-only changes."
---

# Simplify

One cleanup pass over the whole change, with the full diff in view. Quality only: it never changes what the code does, and it does not hunt for bugs. A behaviour defect you notice here goes to `diagnosing-bugs` or `tdd`, never into a silent cleanup.

## When

- After the last slice is green and before `code-review`. Not after every passing test: refactoring is not part of the `tdd` loop.
- After a `refactor`, a `cargo-cult` fix, or a review repair, on the files those touched.
- Whenever the user asks for cleanup of code they point at.

## 1. Find the change

Use the task's own diff since the point the work started from: committed, staged, unstaged and untracked files, including new ones. Leave out unrelated work in the tree and changes that were already cleaned up. Recency in the conversation is not ownership. If the change touched no code, say so and stop rather than hunting for unrelated cleanup.

## 2. Review it through three lenses

Review an ordinary diff yourself. For a large one, the three lenses may run as parallel sub-agents where the platform has them.

**Reuse**

- Search the codebase for existing utilities and helpers that could replace newly written code.
- Flag any new function that duplicates existing functionality, and any inline logic an existing utility already covers.
- Follow `codebase-design` for when to extract: three independent occurrences by default. Never create an abstraction just to shorten the diff.

**Quality**

- Redundant state, parameter sprawl, copy-paste with slight variation.
- Leaky abstractions and stringly-typed code.
- Pass-through wrappers: apply the deletion test. If deleting the wrapper makes complexity vanish, it was not earning its keep.
- Parameters, options or hooks added for needs nobody has yet.
- Nested ternaries, dense one-liners, needless nesting.
- Names that don't say what the thing is. Use the project's `GLOSSARY.md` terms where it has them.
- Comments that restate the code instead of explaining why.

**Efficiency**

- Unnecessary work, redundant computation, N+1 patterns.
- Hot-path bloat and recurring no-op updates.
- Leaks and unbounded data structures.

Raise an efficiency point only with its concrete cost. No speculative optimisation.

## 3. Fix what is worth fixing

1. **Preserve behaviour.** Change how the code does it, never what it does. Every feature, output and error stays as it was.
2. **Apply the project's standards.** Read the repo's own standards files and linter config and follow its module system, naming, typing and error-handling conventions.
3. **Prefer clarity to brevity.** Explicit code beats compact code. Use if/else or a switch over nested ternaries.
4. **Keep the balance.** Do not merge too many concerns into one function, remove an abstraction that is doing real work, or replace readable code with something clever.
5. **Stay in scope.** Refine only code this change touched.

A false positive, or a finding not worth the churn, gets a one-line note and you move on.

## 4. Prove nothing changed

Re-run the focused and related tests for the change. If a test had to be edited for the cleanup to pass, the cleanup changed behaviour: undo it.

Finish with a short summary of what was fixed, or a statement that the code was already clean.
