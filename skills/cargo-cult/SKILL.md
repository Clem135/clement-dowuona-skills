---
name: cargo-cult
description: "Evidence-first audit of code nobody can fully explain. Use when the user asks for an audit of unfamiliar code, suspicious workarounds, or a prototype headed for production. Not as an extra pass on ordinary changes: code-review already applies this reasoning. Read-only unless fixes are authorized."
---

# Cargo-cult

Catch code that exists because it looked right somewhere else. A familiar pattern is a question, not a verdict.

This skill is for engineers reviewing code they did not fully write or understand. Stay read-only until the user asks for fixes.

## When to Use

Use this standalone workflow for an explicitly requested cargo-cult/necessity audit or a focused investigation of unsupported mechanisms. For an ordinary review, apply its proof ladder as one angle of `code-review` and consolidate findings into that review. Agent authorship and an unfamiliar handoff are context to inspect, not automatic reasons to run an additional full pass.

Do not use this as a generic style linter. Do not accuse a pattern from a regex or a hunch.

## Guardrail

Never label something cargo culting without reading its callers, tests, and nearby config.

Use this only after the evidence is strong:

> This looks copied, and nothing in the repo proves why it must exist.

For an unresolved signal:

> Cargo-cult check: explain this.

## Workflow

1. Load this skill before reviewing or editing the target. Messy wording is not a reason to skip.
2. Read repository instructions and inspect the requested diff, files, or subsystem. Do not start with a whole-repo accusation when the user asked about one change.
3. Infer delivery context: throwaway, prototype, production, or critical. Ask only if that choice changes the recommendation.
4. Hunt rituals and residue. Use the catalog below. Search comments, sleeps, suppressions, empty catches, copied wrappers, and AI-shaped leftovers.
5. For each candidate, walk the proof ladder until you have a real reason or can say none exists.
6. Classify, then report. Do not edit unless the user asked for changes.

## Proof ladder

Move down this list until the code has a real reason:

1. Requirement: name the user, product, protocol, or compatibility behavior it serves.
2. Invariant: point to the condition that must remain true.
3. Test: show a focused test that fails when the code is removed.
4. Measurement: show a trace, profile, benchmark, error rate, or query plan.
5. Upstream contract: cite current framework, platform, or provider docs.
6. History: find the incident, issue, commit, or review that introduced it.
7. Owner and expiry: for intentional debt, name who owns it and what event removes it.

These are not proof: "best practice," "the agent added it," "we always do this," "it looks safer."

## Classification

- `confirmed`: no requirement, measurement, test, platform rule, or owner explains it.
- `explain`: suspicious, but context is missing.
- `intentional debt`: understood compromise with a boundary, owner, risk, and exit condition.
- `false positive`: required or already proved by code, tests, measurement, or docs.

Call `confirmed` only when most of these are true: no named requirement, removing it would not fail a focused test, no measurement or contract supports it, the comment explains what instead of why, similar fragments were copied into unrelated paths, and nobody can state the failure it prevents.

## Context changes the bar

- Throwaway: warn only about hidden results, data loss, or a misleading experiment.
- Prototype: keep speed, but mark debt that will survive a demo or handoff.
- Production: require a test or documented contract for non-obvious workarounds.
- Critical: require runtime evidence, failure behavior, rollback thinking, and an owner.

## Signal catalog

Ask the question. Do not treat the pattern as automatically wrong.

### Timing rituals

Fixed sleeps, "settling" delays, cache-busting timestamps, retry loops without a failure model, waiting for UI state by elapsed time.

Question: what event should replace time, and where did this duration come from?

### Disabled feedback

`@ts-ignore`, `@ts-nocheck`, blanket lint suppressions, disabled TLS checks, empty catches, `except: pass`, tests marked flaky with no issue.

Question: which failure is being hidden, and why is a narrower exception impossible?

### Copied shapes

Wrappers that only forward arguments, one-caller abstractions with no policy, copied config for unused tools, duplicated shims, comments that admit nobody knows why it works.

Question: who actually consumes this, and what breaks if it is deleted behind a test?

### Speculative performance

Memoization everywhere, caches without invalidation, indexes without a query, concurrency without workload evidence, preloading no user path needs.

Question: what measurement or stated limit requires this?

### Defensive theater

Retries that repeat permanent failures, catch-all fallbacks that erase errors, validation after trusted parsing while untrusted boundaries stay open, copied security headers.

Question: which failure does this make observable and recoverable?

### AI-shaped residue

Invented APIs, stale imports, comments restating each line, needless adapters, broad `any`, fake citations, placeholders in shipped paths, a delay added so something can "settle."

Question: do the type checker, tests, and current docs still agree this is real?

## Report format

Lead with the result. Omit empty sections.

```markdown
# Cargo-cult check

Scope: [diff, files, or subsystem]
Context: [throwaway, prototype, production, critical, or unknown]

## Confirmed

- `path:line` [pattern]
  - Evidence: [what the code does and where it is used]
  - Missing reason: [requirement, measurement, or invariant that is absent]
  - Prove it: [small test, trace, profile, or docs check]
  - Next move: [delete, simplify, replace, document, or keep]

## Needs an explanation

- `path:line` [question the author should answer]

## Fine as-is

- `path:line` [why the odd-looking code is justified]
```

## Rules

- Prefer evidence over taste. Weird code can be correct. Familiar code can be nonsense.
- Do not treat generated files, vendored code, migrations, or compatibility shims as wrong until their contract is checked.
- Do not demand abstraction. Repeated simple code may be clearer than a copied pattern.
- Do not recommend performance work without a measured bottleneck or a stated limit.
- Distinguish a security defect from cargo culting. Report the concrete risk first.
- If the user also asked for a normal review, consolidate duplicate findings. Produce a separate audit report only when that distinct deliverable was requested.
- Never edit, delete, or rewrite findings unless the user asked for changes.

## If the user asked for fixes

1. Add or identify the test that captures required behavior.
2. Remove the unexplained mechanism or replace it with the real event, type, invariant, or contract.
3. Run the focused test, then the narrowest relevant lint/type/test commands.
4. Document only the non-obvious reason that remains.
5. Invoke `simplify` on the touched files.

## Completion

State the scope, counts by classification, checks run, and any paths skipped. If history, tests, docs, or runtime evidence were unavailable, say which conclusions remain provisional.
