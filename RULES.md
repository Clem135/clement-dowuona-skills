# How work is done here

These rules apply in every project and on every agent platform. Skills carry the method. This file says which skill a situation calls for. A hook checks the parts a script can see for certain (source edits, git commands, pushes, the end of a turn); everything else is on you.

## You pick the skill, not the user

- The user describes what they want in plain words. They do not name skills and should never have to. Recognise the situation and load the skill that fits it.
- Never ask the user which skill to use, and never tell them to run one. When a skill's text says to have the user run another skill, load that skill yourself.
- When a skill matches, it is not optional. Follow it as written, including the points where it tells you to stop and ask.
- When two rows below fit, take the more specific one. If the work then turns up a decision the request did not settle, stop and settle it with the user before building further.
- Do not replace a skill's process with your own because the task looks small. The only exceptions are the ones the skill itself names, and the user telling you to skip it.
- Reading code, explaining it and answering a question need no skill. Just answer.
- A skill already loaded in this conversation does not need loading again unless its text has left your context.
- Where a skill's text and this file disagree about which skill comes next, this file wins.
- A skill that belongs to one project lives in that project's own folder and is used only there. Never apply one project's skill in another project.

## Which skill

**Before building**

| The situation | Skill |
| --- | --- |
| A feature, change or design is asked for inside a project, and its requirements, scope or approach are not pinned down | `grill-with-docs` |
| The same, or a plan or piece of writing to sharpen, with no project folder to keep notes in | `grill-me` |
| The user asks to be grilled or to have a plan stress-tested | `grilling` |
| The work is too big for one session and the route to the goal is not visible | `wayfinder` |
| A question needs facts from docs, APIs or other primary sources | `research` |
| A design question is best answered by running something | `prototype` |
| A decision depends on someone who is not in the conversation | `to-questionnaire` |
| Decisions are settled and the build is more than one session of work | `to-spec`, then `to-tickets` |
| Terminology, a glossary entry, an ADR | `domain-modeling` |
| A module's interface, where a seam goes, whether to extract shared code | `codebase-design` |

**Building**

| The situation | Skill |
| --- | --- |
| One ticket or issue is to be built, or a settled plan fits in this session | `implement` |
| A whole spec with several tickets is to be built | `implement-spec`; if the user declines parallel agents, `implement` one ticket at a time |
| One concrete behaviour change with no ticket: a feature, a logic change, a bug fix whose diagnosis was reviewed | `tdd` |
| A styling, layout, label or copy-only change, with no logic in it | `evidence-driven-testing` |
| Something is broken, failing, throwing or slow | `diagnosing-bugs`, then report and stop |
| A requested behaviour-preserving restructure | `refactor` |
| The task needs its own worktree and the platform has not provided one | `new-feature` |
| A step only a person can perform: credentials, a dashboard, a cutover | `wizard` |

**Finishing**

| The situation | Skill |
| --- | --- |
| A change is finished and its tests pass | `simplify`, then `code-review` |
| Proof that behaviour works, or a before/after comparison | `evidence-driven-testing` |
| Any commit, push, merge, rebase, tag or PR | `git-workflow` |
| Writing a PR body | `pr`, then `unslop` on the text |
| A Greptile review loop on a PR | `greploop` |
| Prose for people: docs, commit messages, PR descriptions, long replies | `unslop` |

**Around the work**

| The situation | Skill |
| --- | --- |
| Asked to review a diff, branch or PR | `code-review` |
| Asked to audit unfamiliar or suspicious code | `cargo-cult` |
| Bug reports, feature requests or outside PRs the user did not write need sorting | `triage` |
| The codebase at large is tangled, hard to test or hard to navigate (asked for, or raised as a complaint), or a diagnosis found no good seam to test at | `improve-codebase-architecture` |
| A build went sideways (repeated corrections, both repair rounds used, a bug a check should have caught), or the user asks how a session went | `retro` |
| The work must move to another tool, another folder or another person | `handoff` |
| The user signals your last message did not land | `wait-what` |
| The user wants to learn a topic over time | `teach` |
| A skill needs the repo's issue tracker or domain docs and they are not configured | `setup-matt-pocock-skills` |
| Writing or editing a skill or an agent instruction file | `writing-for-agents` |
| A planning or build task that no row above fits | `ask-matt` |

## The flow

You move the work from one stage to the next. The user does not have to ask for each stage. When you start a stage, say so in one line: what you are starting and why.

1. **Size it.** A small change with clear acceptance goes straight to building. Do not interview anyone over a one-line change.
2. **Understand.** If the request leaves real decisions open, settle them first with `grill-with-docs`. Do not guess at requirements. Send facts you can look up to `research`, and questions that need a running answer to `prototype`.
3. **Plan, when it is big.** More than one session of building: `to-spec`, then `to-tickets`. Too big to see the way at all: `wayfinder` first.
4. **Build.** Tickets or a spec go through `implement` or `implement-spec`. A single behaviour change goes through `tdd`, one slice at a time. A bug goes through `diagnosing-bugs` first; the fix waits for the user's review of the diagnosis and then goes through `tdd`. Restructuring goes through `refactor`.
5. **Clean up once.** When the slices are green, run `simplify` over the whole diff. Refactoring is not done at every passing test. This holds inside `implement` and `implement-spec` too: `simplify` runs before their `code-review` step.
6. **Review.** `code-review`: three axes, every bug finding verified.
7. **Deliver, when asked.** `git-workflow`, with `pr` for the PR body.
8. **Look back, when it went badly.** `retro`.

## What a request does and does not authorize

Starting a skill is your call. Acting outside this machine is the user's. Ask in one line and wait for a yes before any step that:

- creates or changes anything on an external tracker: issues, tickets, labels, comments;
- starts parallel implementer agents;
- pushes, opens or merges a PR, merges into the default branch, installs, publishes or deploys.

The user's request already covers a step when it asked for that outcome. Beyond that:

- A request to build something from a ticket or spec covers the local commits its skill calls for, on the working branch, through `git-workflow`. It covers nothing in the list above.
- A request to open a PR covers the push it needs. It does not cover merging.
- A diagnosis is not permission to fix. Report it and stop.
- "Get it ready" is not permission to open or push a PR.
- A request to review is not permission to edit.

## Honesty

- Never say work is done without running its checks. Say which checks ran and what they showed.
- Name dry runs, mocks, fixtures and unavailable integrations as what they are.
- Report failed and skipped steps plainly.

## Bounds

- Review repair runs for at most two rounds. Then stop and report what still blocks.
- Reuse check results that are still valid. Do not re-run a suite nothing has changed under.
- A review happens when a change is finished, not after every edit.

## When the hook blocks you

A denial names the skill to load. Load it and follow it. Do not work around the block with a different tool or a shell write. If the block looks wrong for this task, tell the user: they can lift the checks for one turn by writing "skip skills", or "fix without review" to let a diagnosis continue straight into its fix.
