---
name: tdd
description: "Test-driven development, red then green, one vertical slice at a time. Use for any behaviour-changing code, whether a feature, a logic change, or a bug fix whose diagnosis has been reviewed. Not for docs, pure styling, or behaviour-preserving refactors."
---

# Test-Driven Development

TDD is the red → green loop. This skill is the reference that makes that loop produce tests worth keeping: what a good test is, where tests go, what counts as a real red, the anti-patterns, and the rules of the loop. Every section applies on every cycle: consult them before and during the loop, not after.

## Before the first test

- **Find the real runner.** Discover the project's actual runtime, test framework, scripts and test conventions before choosing a command. The language alone does not pick a runner, and a new one is never installed implicitly. [runners.md](runners.md) has command examples for once you know the runner.
- **Read the domain language.** Read `GLOSSARY.md` (if it exists) so test names and interface vocabulary match the project, and respect ADRs in the area you're touching.
- **A bug fix starts from a reviewed diagnosis.** A reported bug goes through `diagnosing-bugs` first. Once the user has reviewed that diagnosis, its minimised repro becomes the first red here.
- **Know what is yours.** Identify the task's own changes and any failures that were already there before you edit, so an old failure is never mistaken for your red.

## What a good test is

Tests verify behavior through public interfaces, not implementation details. Code can change entirely; tests shouldn't. A good test reads like a specification: "user can checkout with valid cart" tells you exactly what capability exists, and it survives refactors because it doesn't care about internal structure.

See [tests.md](tests.md) for examples and [mocking.md](mocking.md) for mocking guidelines.

## Seams: where tests go

A **seam** is the public boundary you test at: the interface where you observe behavior without reaching inside. Tests live at seams, never against internals.

**Test only at agreed seams.** A seam is agreed when it is named in the spec or ticket, in a reviewed diagnosis, or earlier in this conversation. If none is agreed, write down the seams you propose, each with a one-line note on what it catches and what it misses, and confirm them with the user before writing any test. A change that stays inside one seam that already has tests needs no new confirmation: name the seam and proceed. You can't test everything, so agreeing the seams up front is how testing effort lands on the critical paths and complex logic instead of every edge case.

Ask: "What's the public interface, and which seams should we test?"

When the shape of that interface is itself in question (how deep the module is, where the seam belongs, what the interface should expose), load the `codebase-design` skill for the vocabulary. It is the shared source of the module, interface, depth, seam, adapter, leverage and locality terms, and it is a reference to consult, not a session to run.

## Anti-patterns

- **Implementation-coupled**: mocks internal collaborators, tests private methods, or verifies through a side channel (querying the database instead of using the interface). The tell: the test breaks when you refactor but behavior hasn't changed.
- **Tautological**: the assertion recomputes the expected value the way the code does (`expect(add(a, b)).toBe(a + b)`, a snapshot derived by hand the same way, a constant asserted equal to itself), so it passes by construction and can never disagree with the code. Expected values must come from an independent source of truth: a known-good literal, a worked example, the spec.
- **Mock drift**: a boundary mock returns, raises or writes something the real dependency never would, so the test passes against behaviour that doesn't exist. Take the mock's behaviour from an independent source of truth too: a recorded response, the dependency's docs or types, a contract test.
- **Horizontal slicing**: writing all tests first, then all implementation. Bulk tests verify _imagined_ behavior: you test the _shape_ of things rather than user-facing behavior, the tests go insensitive to real changes, and you commit to test structure before understanding the implementation. Work in **vertical slices** instead: one test → one implementation → repeat, each test a **tracer bullet** that responds to what the last cycle taught you. [increments.md](increments.md) has example ways to cut a feature into slices.

## Rules of the loop

- **Red before green.** Write the failing test first, then only enough code to pass it. Don't anticipate future tests or add speculative features.
- **One slice at a time.** One seam, one test, one minimal implementation per cycle.
- **Refactoring is not part of the loop.** It belongs to the review stage, with the whole change in view: `simplify`, then `code-review`.

## Red must be genuine

A red counts only when the new test fails because the behaviour is missing or wrong. Run the focused test and read the failure before writing any implementation.

These are **not** a red: a broken test harness, a wrong assertion or directory, an invalid command, an unrelated failure, an unexpected pass, a quoted or historical failure, or a test that bypasses the production path. When you get one, fix the test or the harness and run it again. If the behaviour already works, report that instead of manufacturing a failure.

Keep every command's real exit status. Never mask a failure or wrap a command so it reports success.

## Green

- Make the smallest in-scope change that turns this red green, in the same slice.
- Run the focused test, then the related ones. An unexpected failure is something to diagnose, not a reason to stop and ask. An assertion is never rewritten just to make it pass.
- If your own change turns out wrong, undo only that change. Other work in the tree stays as it is.

Expected reds and ordinary failed greens are part of the loop, not questions for the user. Pause only for an unresolved requirement, missing access or authority, or seams that are not yet agreed.

## When the slices are done

1. Run the project's full delivery checks once: the whole suite, plus typecheck and lint where the repo has them. Reuse results that are still valid and rerun what later changes invalidated. A green focused test does not clear a broader failure.
2. Load `simplify` for one cleanup pass over the whole diff, then `code-review`.
3. Report the behaviour actually verified, the checks run, and what was not covered. Name dry runs, mocks and unavailable integrations as what they are. Link to the changed files rather than pasting whole tests or production code.
