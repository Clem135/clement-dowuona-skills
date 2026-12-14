# Where each skill comes from

## mattpocock/skills

Source: https://github.com/mattpocock/skills (MIT, see `upstream/LICENSE-mattpocock-skills`).
Pinned commit: the hash in `upstream/mattpocock-skills.commit`, plugin version 1.3.2, taken 2026-12-13.

The skills are copied into this folder instead of installed as his plugin, for two reasons. His orchestrating skills (`implement`, `implement-spec`) call `tdd` and `code-review` by name, so the merged versions here are the ones they reach. And a plugin updates itself, which would overwrite the local changes below.

**Unchanged (7):** `domain-modeling`, `grilling`, `pr`, `prototype`, `research`, `wizard`, `writing-for-agents`.

**Description only (16):** `ask-matt`, `grill-me`, `grill-with-docs`, `handoff`, `implement`, `implement-spec`, `improve-codebase-architecture`, `retro`, `setup-matt-pocock-skills`, `teach`, `to-questionnaire`, `to-spec`, `to-tickets`, `triage`, `wait-what`, `wayfinder`. Upstream marks these user-invoked: only a person typing the name can start them. Here the `disable-model-invocation` flag is removed, the Codex card's `allow_implicit_invocation: false` is removed, and each description is rewritten as a trigger ("Use when ...") taken from the situations upstream's own `ask-matt` router gives for that skill. The bodies are byte-for-byte upstream's.

**Changed (4):**

| Skill | Kept from upstream | Added locally |
| --- | --- | --- |
| `tdd` | What a good test is, seams, the four anti-patterns, the loop rules, `tests.md`, `mocking.md`. Refactoring stays out of the loop. | Find the real runner first. The list of what does not count as a red. Smallest in-scope green; never rewrite an assertion to pass. Full checks once at the end, then `simplify` and `code-review`. Honest reporting. A bug fix starts from a reviewed diagnosis. A change inside one already-tested seam needs no new seam confirmation. `increments.md` and `runners.md`. |
| `code-review` | The Spec and Standards axes, the Fowler smell baseline, independent reviewers, axes reported separately. | A third axis, Correctness, where every finding needs a concrete failure scenario. A verification pass that confirms or drops each Correctness finding. Scope rules covering staged, unstaged, untracked and deleted files. P1 to P4 severity, origin, and blocking rules. Reviewers report and do not edit. Repair bounded at two rounds. |
| `diagnosing-bugs` | Phases 1 to 6 as written. | A checkpoint after Phase 4: report the diagnosis and stop until the user has reviewed it. Phase 5 runs through `tdd`. A check that the failure is the product's own. |
| `codebase-design` | Everything. | The rule of three occurrences before extracting, with its two exceptions. `SHARED-MECHANICS.md`, which carries the substance of the retired `code-structure` skill. |

### Taking a newer upstream version

1. Clone the repo at the new commit and diff its `skills/` against this folder.
2. Copy the 7 unchanged skills across. For the 16 description-only skills, copy the new body and keep the local frontmatter and Codex card.
3. For the 4 changed skills, apply the upstream diff by hand and keep the local additions in the table above.
4. Update `upstream/mattpocock-skills.commit` and run `python3 -m unittest discover -s policy/tests`.

## Local skills

| Skill | Origin |
| --- | --- |
| `simplify` | Local. Merges the earlier local version with the reuse, quality and efficiency lenses, and runs once per finished change. |
| `refactor`, `git-workflow`, `cargo-cult` | Local. |
| `unslop`, `new-feature` | Local, informed by [michaelshimeles/skills](https://github.com/michaelshimeles/skills). |
| `evidence-driven-testing` | Local, informed by the same repo. Now includes the retired `before-and-after`. |
| `pr` (Summary section only) | From [humanlayer's `show-me`](https://github.com/humanlayer/humanlayer) (Apache-2.0, see `upstream/LICENSE-humanlayer`). Details in `skills/pr/CREDITS.md`. |
| `greploop` | Adapted from [Greptile's greploop](https://github.com/greptileai/skills). Its licence is in `skills/greploop/LICENSE`. |

## Retired

| Skill | Replaced by |
| --- | --- |
| `debug` | `diagnosing-bugs` |
| `code-structure` | `codebase-design` and its `SHARED-MECHANICS.md` |
| `before-and-after` | `evidence-driven-testing` |
| `frontend-worker`, `fullstack-worker`, `infra-worker` | Nothing global. These belong to one project and stay in that project's own skills folder. |
