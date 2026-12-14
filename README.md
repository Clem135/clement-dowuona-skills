# Clement Dowuona Skills

How I set up AI coding agents to build software well, even though I'm not an engineer by training.

I didn't write these skills from scratch. Most come from people who know engineering far better than I do, and they're credited below. My work is in choosing them, reading them closely, changing what didn't work for me, and wiring them together so the agent does the right thing without me having to know the right engineering term to ask for. This repo is that setup, as I use it every day in Claude Code, Factory Droid and Codex.

## What I focus on

**Routing, so I never have to name a skill.** I describe what I want in plain words: "this button is broken", "add a login page", "is this ready?". [`RULES.md`](RULES.md) maps each situation to one skill and says what comes next. A broken button goes to diagnosis, then a review by me, then a test-first fix. A vague idea gets an interview before any code is written. As a non-engineer, this is the part that matters most: the agent brings the engineering discipline, and I bring the judgment about what I want.

**Iterating on the skills themselves.** When something goes wrong, I don't just fix the output; I ask why the agent did it and change the setup. Some examples from my last round:

- Many skills only ran when someone typed their name, like `/tdd`. I rewrote their descriptions as "Use when ..." so the agent starts them from the situation.
- Overlapping skills confused the agent, so I merged them (`debug` into `diagnosing-bugs`, `before-and-after` into `evidence-driven-testing`) and retired the old ones.
- Project-specific skills had leaked into my global set. I moved them back to their own project.
- Code review was finding "bugs" that weren't real. The review skill now needs a concrete failure scenario for every bug and verifies it against the code before reporting it.

**Checks, not just instructions.** An agent can read "write a test first" and then skip it. A hook ([`policy/enforce.py`](policy/enforce.py), 86 tests) blocks what a script can see for certain: editing code with no working method loaded, committing without the git skill, pushing without a review, or "fixing" a bug before I've seen the diagnosis.

**Guardrails on what the agent may do alone.** It picks which skill to use. Anything that leaves my machine, such as a push, a PR, a deploy or a ticket, needs my yes first.

## How a piece of work moves

```mermaid
flowchart LR
    A[Request] --> B{Size it}
    B -- small, clear --> E
    B -- open decisions --> C[grill-with-docs]
    C --> D{Big?}
    D -- more than a session --> S[to-spec → to-tickets]
    D -- fits --> E
    S --> E[Build<br/>implement / tdd / refactor]
    BUG[Something broken] --> DX[diagnosing-bugs] -- you review --> E
    E --> F[simplify] --> G[code-review] --> H[git-workflow + pr]
    H -.went badly.-> R[retro]
```

1. **Size it.** A one-line change with clear acceptance goes straight to building. I don't get interviewed over a typo.
2. **Understand.** If the request leaves real decisions open, `grill-with-docs` asks about them one at a time and records terms and decisions in `GLOSSARY.md` and ADRs. Facts go to `research`; questions best answered by running something go to `prototype`.
3. **Plan, when it is big.** More than one session of work becomes a spec (`to-spec`) and tracer-bullet tickets (`to-tickets`). If the route itself is unclear, `wayfinder` maps it first.
4. **Build.** A ticket goes through `implement`, a whole spec through `implement-spec` (parallel agents), a single behaviour change through `tdd`, red then green, one slice at a time. A bug goes through `diagnosing-bugs` first, and the agent stops and reports until I've reviewed the diagnosis.
5. **Clean up once.** When everything is green, `simplify` runs over the whole diff. Not after every passing test.
6. **Review.** `code-review` checks three axes (Correctness, Spec, Standards). Every bug finding needs a concrete failure scenario and is verified against the code. Repairs are capped at two rounds.
7. **Deliver, when asked.** `git-workflow` for commits and pushes, `pr` for the PR body, `unslop` for any prose a person will read.
8. **Look back, when it went badly.** `retro` proposes changes to checks, standards or instructions so the same mistake is less likely next time. This is how most of my iterations start.

## What a request does not authorize

The agent decides which skill to start. Anything that leaves the machine is mine to decide. It asks first before it pushes, opens or merges a PR, touches an issue tracker, starts parallel agents, installs, publishes or deploys. A diagnosis is not permission to fix. A request to review is not permission to edit. Full list in [`RULES.md`](RULES.md#what-a-request-does-and-does-not-authorize).

## The skills

35 in all. Where each comes from is in [UPSTREAM.md](UPSTREAM.md).

**Before building**

| Skill | Use it when |
| --- | --- |
| [`grill-with-docs`](skills/grill-with-docs/SKILL.md) | A feature or change has open decisions. Interviews you and writes the glossary and ADRs. |
| [`grill-me`](skills/grill-me/SKILL.md) | The same interview with no project folder to save notes in. |
| [`grilling`](skills/grilling/SKILL.md) | You want a plan stress-tested. |
| [`wayfinder`](skills/wayfinder/SKILL.md) | The work is too big for one session and the way is not visible yet. |
| [`research`](skills/research/SKILL.md) | A question needs facts from docs, APIs or other primary sources. |
| [`prototype`](skills/prototype/SKILL.md) | A design question is best answered by running something throwaway. |
| [`to-questionnaire`](skills/to-questionnaire/SKILL.md) | A decision depends on someone who is not in the conversation. |
| [`to-spec`](skills/to-spec/SKILL.md) | Decisions are settled and the build is more than one session. |
| [`to-tickets`](skills/to-tickets/SKILL.md) | A spec needs breaking into tickets that declare what blocks them. |
| [`domain-modeling`](skills/domain-modeling/SKILL.md) | Terminology, glossary entries, ADRs. |
| [`codebase-design`](skills/codebase-design/SKILL.md) | A module's interface, where a seam goes, whether to extract shared code. |

**Building**

| Skill | Use it when |
| --- | --- |
| [`implement`](skills/implement/SKILL.md) | One ticket, or a settled plan that fits in this session. |
| [`implement-spec`](skills/implement-spec/SKILL.md) | A whole spec, built by parallel agents onto one branch. |
| [`tdd`](skills/tdd/SKILL.md) | One concrete behaviour change: a feature, a logic change, a reviewed bug fix. |
| [`evidence-driven-testing`](skills/evidence-driven-testing/SKILL.md) | A styling, layout or copy-only change, or proof that something works. |
| [`diagnosing-bugs`](skills/diagnosing-bugs/SKILL.md) | Something is broken, failing or slow. Ends with a diagnosis for you to review. |
| [`refactor`](skills/refactor/SKILL.md) | A requested behaviour-preserving restructure. |
| [`new-feature`](skills/new-feature/SKILL.md) | The task needs its own git worktree. |
| [`wizard`](skills/wizard/SKILL.md) | A step only a person can do: credentials, a dashboard, a cutover. |

**Finishing**

| Skill | Use it when |
| --- | --- |
| [`simplify`](skills/simplify/SKILL.md) | A change is finished and green. Runs once, before review. |
| [`code-review`](skills/code-review/SKILL.md) | A change is finished, or you ask for a review. |
| [`git-workflow`](skills/git-workflow/SKILL.md) | Any commit, push, merge, rebase, tag or PR. |
| [`pr`](skills/pr/SKILL.md) | Writing a PR body. |
| [`greploop`](skills/greploop/SKILL.md) | A Greptile review-and-repair loop on a PR. |
| [`unslop`](skills/unslop/SKILL.md) | Prose for people: docs, commit messages, PR descriptions. |

**Around the work**

| Skill | Use it when |
| --- | --- |
| [`cargo-cult`](skills/cargo-cult/SKILL.md) | Auditing code nobody can fully explain. |
| [`triage`](skills/triage/SKILL.md) | Sorting incoming issues and outside PRs. |
| [`improve-codebase-architecture`](skills/improve-codebase-architecture/SKILL.md) | The codebase at large is tangled or hard to test. |
| [`retro`](skills/retro/SKILL.md) | A session went sideways, or you ask how it went. |
| [`handoff`](skills/handoff/SKILL.md) | Work has to move to another tool, folder or person. |
| [`wait-what`](skills/wait-what/SKILL.md) | The agent's last message did not land. |
| [`teach`](skills/teach/SKILL.md) | You want to learn a topic over several sessions. |
| [`setup-matt-pocock-skills`](skills/setup-matt-pocock-skills/SKILL.md) | A repo's issue tracker and domain docs are not configured yet. |
| [`writing-for-agents`](skills/writing-for-agents/SKILL.md) | Writing or editing a skill or an agent instruction file. |
| [`ask-matt`](skills/ask-matt/SKILL.md) | A planning or build task no other row fits. |

## What the hook checks

- A source edit needs a work skill (`tdd`, `implement`, `refactor` and so on) loaded in the session.
- While `diagnosing-bugs` is running, product code accepts only temporary `[DEBUG-` lines until you have replied to the diagnosis.
- Git commands need `git-workflow` loaded.
- A push or new PR needs a `code-review` after the last product-code change.
- A turn that changed product code gets one reminder to run `simplify` and `code-review`, or to say what is left.

Writing `skip skills` in your own message lifts the checks for that turn. If the hook can't tell what a command touches, or fails itself, it lets the call through: a broken hook never blocks work. It can't see whether the agent followed a skill once loaded; the skill text and `RULES.md` carry that.

## Install

```bash
python3 install.py          # shows what would change
python3 install.py --apply  # links skills, RULES.md and the hook into all three tools
```

The folder must live at a path without spaces. Install, restore, tuning and the usage report are covered in [docs/SETUP.md](docs/SETUP.md).

## Credits

27 of the 35 skills come from [Matt Pocock's skills](https://github.com/mattpocock/skills) (MIT): 7 unchanged, 16 with rewritten descriptions so the agent can start them itself, and 4 adapted (`tdd`, `code-review`, `diagnosing-bugs`, `codebase-design`). The other 8 were put together for this setup with AI help, drawing on the sources below. `greploop` is adapted from [Greptile's skills](https://github.com/greptileai/skills) (MIT). Part of `pr` comes from [humanlayer](https://github.com/humanlayer/humanlayer) (Apache-2.0). `unslop`, `new-feature` and `evidence-driven-testing` were informed by [michaelshimeles/skills](https://github.com/michaelshimeles/skills). Licences are in [`upstream/`](upstream/) and [`skills/greploop/LICENSE`](skills/greploop/LICENSE); the full breakdown is in [UPSTREAM.md](UPSTREAM.md).

This repo is under the [MIT licence](LICENSE). Upstream licences still apply to the parts they cover.
