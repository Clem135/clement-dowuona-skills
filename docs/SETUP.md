# agent-skills

One set of engineering skills, one rules file and one enforcement hook, shared by Claude Code, Factory Droid and Codex. Nothing in `skills/` or `RULES.md` names a platform.

## Layout

| Path | What it is |
| --- | --- |
| `skills/` | 35 skills, every one startable by the agent. 7 are Matt Pocock's, unchanged. 16 are his with only the description changed, so the agent starts them from the situation instead of waiting for you to type their name. 4 are his with local changes (`tdd`, `code-review`, `diagnosing-bugs`, `codebase-design`). 8 are local (`simplify`, `refactor`, `git-workflow`, `cargo-cult`, `unslop`, `evidence-driven-testing`, `new-feature`, `greploop`). See [UPSTREAM.md](../UPSTREAM.md). |
| `RULES.md` | The global instruction file: which skill each situation calls for (all 35), the flow the agent drives from idea to delivery, and what a request does and does not authorize. |
| `policy/enforce.py` | The hook. One script for all three tools. |
| `policy/skill-policy.json` | Its settings. Edit this to tune it. |
| `policy/tests/` | 86 tests: 82 drive the hook with each tool's event format, 4 check the skill set itself (every skill agent-startable, described with a trigger, routed in `RULES.md`, platform-neutral). |
| `install.py` | Links all of the above into the three tools, with a backup and a restore. |

## Install

The folder must live at a path without spaces, for example `~/agent-skills`.

```bash
python3 install.py
```

That prints what would change and touches nothing. To make the changes:

```bash
python3 install.py --apply
```

Per tool, the installer links every skill into the personal skills folder (`~/.claude/skills`, `~/.factory/skills`, `~/.agents/skills`), installs `RULES.md` as the global instruction file (`~/.claude/CLAUDE.md`, `~/.factory/AGENTS.md`, `~/.codex/AGENTS.md`), and wires the hook (`~/.claude/settings.json`, `~/.factory/settings.json`, `~/.codex/hooks.json`). Whatever it replaces is moved to `~/.agent-skills-backup/<timestamp>/`. Skills it retires (`debug`, `code-structure`, `before-and-after` and the three project worker stubs) go to the same backup. On Factory it unwires the ten old skill-router hooks and leaves their scripts, and the formatter hook, in place.

Codex runs a new hook only after you trust it: open Codex and run `/hooks`.

To undo an install:

```bash
python3 install.py --restore ~/.agent-skills-backup/<timestamp>
```

Because skills are links, editing a file here changes it in all three tools at once.

## What the hook enforces

It checks things a script can see for certain. It never asks the agent to declare or prove anything.

1. **A source edit needs a work skill loaded in this session.** `tdd`, `refactor`, `simplify`, `implement`, `implement-spec`, `cargo-cult`, `git-workflow` and `unslop` hold for the session. `prototype`, `wizard`, `greploop` and `evidence-driven-testing` (the method for styling and copy-only changes) hold for the turn that loaded them. Docs, config, styling, generated folders, temp folders and files outside any project are not gated. Writing to a source file through the shell (a redirect, `tee`, in-place `sed` or `perl`, `cp`, `mv`) is treated the same way.
2. **A diagnosis is not permission to fix.** In the turn `diagnosing-bugs` is loaded, existing product code accepts only edits in which every changed line carries `[DEBUG-`. Tests, new files, and the repro scripts the agent created stay free. The lock lifts when you reply, answer a question the agent put to you, or approve its plan. The fix then goes through `tdd`. Loading `diagnosing-bugs` again in a later turn starts a new round.
3. **Git commands need `git-workflow`** loaded: commit, push, merge, rebase, cherry-pick, revert, tag, and PR or release creation.
4. **A push or a new PR needs `code-review`** once product code has changed since the last review. Repairs made in the review's own turn do not re-arm it; edits in a later turn do. Test-only edits, prototype files and Greptile-loop repairs do not count.
5. **A turn that changed product code gets one reminder before it ends:** run `simplify` then `code-review` if the change is finished, or say what is left.

Two phrases in your own message lift the checks for that turn: `skip skills` (all of them) and `fix without review` (rule 2 only). The agent cannot lift them itself.

When the hook cannot tell what a command touches (a path held in a variable, a folder it cannot resolve), it lets the call through. If the hook itself fails, the call also goes through and the error is written to `errors.log` in the state folder. A broken hook never blocks work.

What it cannot see: whether the agent followed a skill once it was loaded, and whether your reply to a diagnosis was an approval. The skill text and `RULES.md` carry those.

## How it knows a skill was loaded

| Tool | Signal |
| --- | --- |
| Claude Code, Factory | The `Skill` tool call, or you typing `/name` |
| Codex | A shell read of `skills/<name>/SKILL.md` (how Codex loads a skill), or `$name` in your message |

No skill in this set is user-only. If you mark one with `disable-model-invocation: true`, it counts only when you start it yourself.

## A project's own rules and skills

The skills, rules and hook here are global: they apply in every project. A project can also carry its own rules file (`AGENTS.md`) and its own skills, and each tool looks for those in a different place. So that a project behaves the same in all three, the hook adds two things to a session's context when it starts:

- **The project's `AGENTS.md`**, for a tool that does not load it by itself. Today that is Claude Code, and only when the project has no `CLAUDE.md` of its own. Factory and Codex read `AGENTS.md` natively.
- **A list of project skills kept in another tool's folder**: name, description and the path of the `SKILL.md` to read. Claude Code hears about skills under `.factory/skills` and `.agents/skills`, Codex about `.factory/skills` and `.claude/skills`. A skill the tool already lists is not repeated, and a skill marked user-only is not offered.

Nothing is written into the project. The files are read from the project's root (the folder holding `.git`), so every checkout and worktree gets its own. A project skill is offered only inside its project and never authorizes edits by itself: the global work skills still do that. The added text is kept under `project.max_chars`; a longer rules file is cut with a pointer to the rest.

## Checking that skills are used

```bash
python3 policy/enforce.py --report
```

Prints, per tool: sessions that edited source, how many made their first edit with a work skill loaded, denials, review reminders and load counts per skill. The log and per-session state live in `~/.local/state/agent-skills/`.

## Tuning

Everything adjustable is in `policy/skill-policy.json`:

- `stop_review`: `each-turn` or `off`.
- `diagnosis.review`: `strict` or `advise`.
- `edit_skills`: which skills authorize edits, and how their edits are treated: `review` (counted for review), `this-turn` (counted, but authorizes edits only in the turn it was loaded), `scratch` (files it creates are throwaway), `no-review`, or `neutral`.
- `source_extensions`, `test_path_patterns`, `ignored_dirs`, `generated_dirs`, `ignored_name_patterns`, `scratch_dirs`: what counts as source, as a test, or as neither.
- `git_gate.commands`, `review_gate.commands`, `skip_phrases`, `diagnosis.fix_now_phrases`.
- `project`: the shared rules file name, which files mean a tool has its own project rules (`own_rules_files`), where each tool finds project skills (`skill_dirs`), and the size limit for what is added at session start (`max_chars`).

Run the tests after any change to the hook or its settings:

```bash
python3 -m unittest discover -s policy/tests
```
