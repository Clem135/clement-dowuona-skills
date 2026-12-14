# Provider details

Use only the configured provider and authenticated CLI already available. Missing tooling is a reported prerequisite, not permission to install it. Resolve repository/project identifiers from the actual target; do not interpolate arbitrary review text into shell commands. Use structured arguments or a temporary body file for multi-line comments.

## GitHub

- Identify the target with `gh pr view <number> --repo <owner/repo> --json number,url,headRefName,headRefOid,baseRefName`. Confirm fork/remote ownership before pushing.
- Read check runs at `repos/{owner}/{repo}/commits/{sha}/check-runs`, following pagination. Filter by the verified app identity and exact `head_sha`; select the relevant newest run/attempt, not every similarly named check concatenated together. Record run ID, start/completion time, status, and conclusion.
- Read all pages of `repos/{owner}/{repo}/pulls/{number}/reviews` and `repos/{owner}/{repo}/issues/{number}/comments`. PR reviews expose `commit_id`; edited issue summaries expose `updated_at` but may not identify a revision. Correlate summaries with their review/run before using a score. A score pasted into the PR description is not by itself a verified bot review.
- Query GraphQL `reviewThreads` with `pageInfo { hasNextPage endCursor }`, `id`, `isResolved`, `isOutdated`, and comments including author, body, path, and commit. Fetch enough comments/pages to understand the whole discussion; do not discard applicable concerns simply because a thread is outdated.
- Resolve only selected authorized thread IDs with `resolveReviewThread`. Re-query to confirm the requested changes succeeded. Do not bulk-resolve every unresolved thread returned.
- Check the actual required CI statuses with the repository's configured rules and `gh pr checks`; pending or failing required checks prevent a ready claim. An expected CLI nonzero exit for pending/failing checks must be interpreted from the returned status, not ignored.

An authorized trigger can be posted with a body file:

```sh
gh pr comment <number> --repo <owner/repo> --body-file <trigger-file>
```

The file contains the verified trigger text. Capture the resulting comment identifier/time for freshness; a successful post is not a completed review.

## GitLab

- Identify the exact project and MR with `glab mr view <iid> --output json`; inspect `sha`, source branch/project, and target branch. Do not assume a self-hosted GitLab URL contains “gitlab.”
- Read the MR's pipelines and select a relevant pipeline with this exact SHA. Read its jobs and identify the configured Greptile job. Another running job does not establish that Greptile is reviewing.
- Read all pages of MR notes and discussions. Verify the bot identity. Use discussion/note resolution state and applicable position/commit metadata; earlier unresolved defects may remain relevant after lines move.
- A successful pipeline alone does not establish a fresh 5/5 score. Correlate the bot's score-bearing note/review to the current revision and invocation. Apply the same waiting/freshness rules as GitHub.
- Post a trigger or resolve an addressed discussion only within authorization. Use the installed CLI/API's supported structured/body-file interface. Verify the resulting state; do not copy a GitHub command into a GitLab workflow.

## Perforce

- Select the explicitly identified client and changelist; use `p4 describe -S -s <CL>` to inspect the actual shelf. Do not equate the changelist number with immutable reviewed content: re-shelving can replace it.
- Record the shelf version exposed by the configured review service, or a stable identity of the shelved file revisions and content digests. Compare it before accepting review results and before re-shelving.
- Use the existing Greptile/Swarm integration to retrieve review identity, version, score, discussions, and resolution state. Follow its actual supported API; do not invent an endpoint or treat a CL-description score as fresh without version correlation.
- Re-shelve only the intended files in the user's authorized changelist. Do not submit, revert, or overwrite another user's shelf. If the integration cannot establish which shelf version it reviewed, report that limitation and stop short of acceptance.

## Small review checklist

Before the first write, verify the correct target and authorization. Before accepting a review, verify provider identity, current revision, fresh attempt, and actionable findings. Before reporting ready, verify required checks and re-read the final remote revision. These checks belong in the existing workflow record, not a separate approval packet.
