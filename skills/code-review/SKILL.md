---
name: code-review
description: "Three-axis review of a change (Correctness, Spec, Standards), every bug finding verified against the code, then triaged by severity. Use when a change is finished, before it is pushed or opened as a PR, and whenever the user asks for a review of a branch, PR, diff or work in progress."
---

# Code Review

One review of the changes since a fixed point, along three axes that are judged separately:

- **Correctness**: does the change do the right thing on every path, and safely?
- **Spec**: does it implement what the originating issue or spec asked for, and nothing else?
- **Standards**: does it follow this repo's documented standards and sound design?

A change can pass one axis and fail another, so each axis gets its own reviewer and its own section of the report. Reviewers report findings. They do not edit the author's work.

## 1. Pin the scope

- **Fixed point.** If the user named one (a commit, branch, tag, `HEAD~5`), use it. Otherwise use the merge-base with the branch this work will merge into, and say which you used. Never assume the remote is `origin` or the default branch is `main`. Confirm it resolves (`git rev-parse <fixed-point>`).
- **The diff.** `git diff --merge-base <fixed-point>` plus the untracked files (`git ls-files --others --exclude-standard`), so staged, unstaged, deleted and renamed files are all in. List the commits with `git log <fixed-point>..HEAD --oneline`. A bad ref or an empty diff stops the review here, not inside three reviewers.
- **Ownership.** Separate the task's changes from unrelated work in the tree. State the revision under review and whether uncommitted changes are included. A clean commit does not describe a dirty working tree.
- **Checks.** Collect the results of checks already run on this exact state. Run the relevant ones that are missing once, here, so the reviewers reuse them instead of each rerunning the suite.

## 2. Gather the sources

**Spec source**, in this order:

1. Issue references in the commit messages (`#123`, `Closes #45`, GitLab `!67`), fetched the way `docs/agents/issue-tracker.md` describes when the repo has it.
2. A path the user passed.
3. A spec file under `docs/`, `specs/`, or `.scratch/` matching the branch name or feature.
4. The request as stated in this conversation.
5. If nothing is found, ask the user where the spec is. If they say there isn't one, the Spec reviewer is skipped and the report says "no spec available".

**Standards sources**: every file in the repo that documents how code should be written. `CODING_STANDARDS.md`, `CONTRIBUTING.md` and the repo's agent instruction file must be on the list when they exist. On top of whatever the repo documents, the Standards axis always carries the **smell baseline** below: a fixed set of Fowler code smells (_Refactoring_, ch.3) that applies even when a repo documents nothing. Two rules bind it:

- **The repo overrides.** A documented repo standard always wins; where it endorses something the baseline would flag, suppress the smell.
- **Always a judgement call.** Each smell is a labelled heuristic ("possible Feature Envy"), never a hard violation. Skip anything tooling already enforces.

Each smell reads *what it is* → *how to fix*; match it against the diff:

- **Mysterious Name**: a function, variable, or type whose name doesn't reveal what it does or holds. → rename it; if no honest name comes, the design's murky.
- **Duplicated Code**: the same logic shape appears in more than one hunk or file in the change. → extract the shared shape, call it from both.
- **Feature Envy**: a method that reaches into another object's data more than its own. → move the method onto the data it envies.
- **Data Clumps**: the same few fields or params keep travelling together (a type wanting to be born). → bundle them into one type, pass that.
- **Primitive Obsession**: a primitive or string standing in for a domain concept that deserves its own type. → give the concept its own small type.
- **Repeated Switches**: the same `switch`/`if`-cascade on the same type recurs across the change. → replace with polymorphism, or one map both sites share.
- **Shotgun Surgery**: one logical change forces scattered edits across many files in the diff. → gather what changes together into one module.
- **Divergent Change**: one file or module is edited for several unrelated reasons. → split so each module changes for one reason.
- **Speculative Generality**: abstraction, parameters, or hooks added for needs the spec doesn't have. → delete it; inline back until a real need shows.
- **Message Chains**: long `a.b().c().d()` navigation the caller shouldn't depend on. → hide the walk behind one method on the first object.
- **Middle Man**: a class or function that mostly just delegates onward. → cut it, call the real target direct.
- **Refused Bequest**: a subclass or implementer that ignores or overrides most of what it inherits. → drop the inheritance, use composition.

## 3. Run the three reviewers independently

Give each axis its own reviewer with a fresh context: parallel sub-agents where the platform has them, otherwise three separate passes that each start again from the diff. Every reviewer gets both diff commands, the commit list, the check results, and its own brief below. Paste the brief in full, because a sub-agent has no other access to it. Each reviewer returns findings only, most severe first, with no praise and no summary of the diff.

**Correctness brief**

> Hunt for defects this change introduces or exposes. Read the callers, tests and nearby config of everything changed, not just the hunks. Cover:
>
> - intended behaviour on the main path, edge cases and error paths;
> - input boundaries, authentication and ownership checks, sensitive data, injection;
> - data integrity: transactions, partial writes, migrations, idempotency;
> - async ordering, races, retries, resource cleanup, unbounded growth, startup and hot paths;
> - the tests themselves: do they exercise the changed behaviour through a public seam, or are they tautological, built on a mock the real dependency would never match, or coupled to implementation?
> - unexplained mechanisms (fixed sleeps, suppressions, empty catches, copied wrappers, caches with no invalidation). For each, look for the requirement, invariant, test, measurement, upstream contract or history that explains it, and report it only when none does. Agent authorship alone is not evidence of a defect.
>
> Every finding must state a **concrete failure scenario**: the specific input or state, and the wrong output, crash, leak or data loss it produces, with `path:line`. No scenario, no finding. Style preferences are not findings. Mark each finding as introduced by this change, pre-existing, or origin unknown.

**Spec brief** (include the path or fetched contents of the spec)

> Report: (a) requirements the spec asked for that are missing or partial; (b) behaviour in the diff that wasn't asked for (scope creep); (c) requirements that look implemented but where the implementation looks wrong. Quote the spec line for each finding.

**Standards brief** (include the list of standards-source files and the smell baseline above, pasted in full)

> Report, per file or hunk: (a) every place the diff violates a documented standard, citing the file and the rule; (b) any baseline smell, named, with the hunk quoted; (c) new code that duplicates a helper or module the repo already has, naming the existing one; (d) demonstrated unnecessary work such as redundant computation, N+1 queries or hot-path bloat, with its concrete cost. Distinguish hard violations from judgement calls: a documented-standard breach can be hard, a baseline smell is always a judgement call, and a documented repo standard overrides the baseline. Skip anything tooling enforces.

## 4. Verify every Correctness finding

Before anything is reported, each Correctness finding is challenged by a verifier that did not write it: a fresh sub-agent where available, otherwise a deliberate second pass. The verifier tries to refute the scenario. It traces the path in the code, checks whether a guard, test or caller already prevents it, and runs a focused test or command when that is cheap.

- **Confirmed**: reproduced, or traced end to end.
- **Plausible**: could not be refuted, could not be reproduced.
- **Refuted**: dropped, with the reason kept as one line.

Only confirmed and plausible findings go forward.

## 5. Triage

Give every surviving finding, on every axis, a severity:

- **P1**: a security hole, data loss or corruption, or a crash or wrong result on a main path.
- **P2**: wrong behaviour on an edge or error path, a spec requirement that is missing or wrongly implemented, a hard violation of a documented standard, or a measured performance regression.
- **P3**: a judgement-call smell, small duplication, unclear naming, a missing test on a low-risk path.
- **P4**: cosmetic.

Then decide what blocks:

- A P1 introduced by this change always blocks.
- A P2 introduced by this change blocks when it concerns correctness, security, data integrity or the spec. A P2 about standards or performance may be deferred only with its evidence and a stated, bounded disposition.
- P3 and P4 go to the backlog by default. They are fixed now only if they block an acceptance criterion or the user promotes them.
- Pre-existing findings unrelated to this change go to the backlog. A genuine pre-existing P1 is escalated to the user instead.
- A finding of unknown origin must be attributed before the change is accepted.

Keep one finding per underlying defect, even when two reviewers found it.

## 6. Report

```markdown
# Code review

Scope: <fixed point>..<revision>, uncommitted changes included: <yes/no>
Checks: <what ran and the result>
Verdict: <BLOCKED | PASS WITH FOLLOW-UPS | PASS> (blocking: <n> correctness, <n> spec, <n> standards)

## Correctness
- [P1 · confirmed · introduced · blocks] `path:line` <finding>
  Scenario: <input or state> → <wrong result>

## Spec
- [P2 · blocks] <finding>, quoting the spec line

## Standards
- [P3 · judgement call] `path:line` possible <smell>: <hunk>

## Backlog and pre-existing
## Refuted
```

Keep the three axes under their own headings and do **not** merge or rerank findings across them: the separation is what stops one axis from masking another. Omit empty sections. Say plainly when an axis was skipped and why.

## 7. Repair, only when authorized

A request to review does not authorize edits. Repair is authorized when the user asked for review-and-fix, or when this review is the closing step of an implementation the user asked for.

1. Triage first, then fix every blocking finding in one bounded round. A behaviour defect goes through `tdd`, with the finding's scenario as the red. A standards or smell fix goes through `simplify` or `refactor`.
2. Verify the repaired findings and the paths they touched. Do not restart the whole review unless the repair changed the scope or moved a seam.
3. The limit is that first round plus one more. After that, stop and report what still blocks and the decision that is needed, without claiming the work is complete. Renaming the work does not reset the count.

Never fix a P3 while a blocking finding is still open.
