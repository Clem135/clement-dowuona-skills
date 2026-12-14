---
name: git-workflow
description: "Perform authorized branching, staging, commits, PR creation or updates, merges, rebases, conflict resolution, pushes, and releases. Use before any commit, push, merge, rebase, tag or PR command. Use code-review for judging code."
---

# Git workflow

Read the current branch, worktree status, staged diff, upstream/remote, and repository conventions before changing Git state. Use the user's requested branch/base and established naming; never assume the remote is `origin` or the default branch is `main`.

A task's explicit Git authorization persists across its routine steps. Loading a skill does not authorize commits, publication, tagging, rebasing shared history, or destructive cleanup. Preparing a PR does not mean publishing it. Do not ask again for an already-authorized action unless a new material risk or scope choice appears.

## Branch and workspace

Use `new-feature` when workspace isolation is needed or requested and the platform has not already provided it. Preserve a worktree the platform or another task already assigned. Check local state and the relevant base before fetching/branching; refresh remote state when needed and available. Do not stash, discard, move, or include unrelated changes to manufacture a clean tree.

## Stage and commit

1. Identify the task-owned paths and inspect their diff, including new, deleted, and renamed files. Review what is already staged and preserve other work.
2. Stage explicit paths or selected hunks. Never blindly stage the whole tree with `git add -A` or `git add .`.
3. Inspect the exact staged diff for scope, generated/private files, and secrets. When files contain mixed ownership, stage only the intended hunks or use isolation; do not commit someone else's staged work.
4. Commit only within authorization, using the repository's message convention. Use `unslop` to make the explanation concise and factual. Verify the resulting commit and status.

## PR creation or update

Confirm the repository, branch, base, and destination PR. Write the PR body with the `pr` skill. None of this applies to a read-only review.

- Run applicable checks and the coordinated `code-review`; reuse valid results. Extra reviews require material risk or an explicit requirement.
- If pushing and publishing are authorized, push the intended branch and create/update the correct PR. Avoid duplicate PRs. Use a structured body or a file for multiline text, not shell interpolation of untrusted content.
- Describe the concrete problem, changed behavior, tests, and material limitations. Use existing local evidence; `evidence-driven-testing` can supply useful proof. Attaching media or commenting requires the corresponding publication authorization.
- Verify the returned PR URL and current head. A remote PR link is not proof that all checks passed.

## Conflicts and history

Understand both sides of a conflict and preserve unrelated work. Resolve within the accepted behavior, stage only the resolutions, continue the requested operation, and run affected checks. Ask only for an unresolved product/ownership decision.

For an authorized rebase or squash, identify the exact base/range and confirm which work must be retained before rewriting. Do not use a broad `reset --soft` recipe on an unknown dirty checkout. Never force-push protected/default branches. If a specifically authorized history rewrite needs a force push, use a verified expected remote head with `--force-with-lease`; stop on lease failure rather than overwriting new remote work.

## Release

A release/tag is a separate action from finishing implementation. Confirm the requested version, exact commit, destination, and required release checks. Create/push tags or publish release notes only within explicit authority. Do not add signing/certification systems or release obligations merely because a release skill was loaded.

## Completion

Report the action actually completed and its commit/PR/tag when applicable, along with checks and limitations. Do not turn an advisory bot score into permission to merge or deploy. Invoke `greploop` only for an explicitly requested Greptile optimization loop.
