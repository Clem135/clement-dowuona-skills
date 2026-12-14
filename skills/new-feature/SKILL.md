---
name: new-feature
description: "Set up an isolated git worktree for a new implementation task. Use only when the agent platform has not already given the task its own worktree or workspace, and either other work shares the checkout or the user asks for a worktree. Skip for diagnosis and small edits."
---

# Workspace setup

**First check whether this is needed.** If the platform has already placed this task in its own worktree or isolated workspace, use that and stop here: this skill has nothing to add. A continued task stays with its existing work unless the user asks to move it. A small local edit does not need a new worktree.

Use a separate worktree when concurrent agents or unrelated changes make the current checkout unsuitable, or when the user requests one. Follow the repository's branch convention and its actual default branch; never assume `origin/main`.

1. Inspect `git status --short`, `git worktree list`, the current branch and its configured upstream. Preserve both staged and unstaged work. Do not stash, reset, switch, or clean someone else's checkout to make it available.
2. Select the starting state from the user's task. An existing branch, PR, or uncommitted fix may be the intended base. If current remote state matters, fetch the relevant remote within the authorized task; offline work must disclose that its base was not refreshed.
3. Check likely file overlap with other known work. Authenticated, already-available PR listings can help, but a missing GitHub CLI or an overlapping filename is not an automatic blocker. Isolate independent work; ask only when ownership or incompatible behavior requires a decision.
4. Prefer the platform's own worktree support when it has one. Otherwise create a uniquely named worktree outside tracked source, using an established local location and the selected base. Quote paths. Never reuse another task's directory, force a branch into use, or assume uncommitted changes were copied.
5. Verify the new directory, branch, source state, runtime, and available dependencies. Worktrees normally need their own build artifacts and dependencies; install only within existing authorization and actual need. Do not copy credentials or production data to make tests work.

Ports, databases, caches, and external resources may still be shared. Confirm the intended process serves your code, use isolated test state, and avoid killing another task's server.

Use `git-workflow` for Git actions. Workspace preparation does not authorize a commit, push, PR, deployment, or destructive cleanup. Keep unfinished work. When cleanup is authorized, verify the worktree is clean and the intended work is preserved before removing it; prefer safe branch deletion and never default to `-D`.

Informed by [new-feature](https://github.com/michaelshimeles/skills/tree/main/new-feature).
