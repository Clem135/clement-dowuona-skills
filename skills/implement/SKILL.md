---
name: implement
description: "Build one piece of work that a ticket or issue describes, or a settled plan that fits in this session: tdd per slice, commits, then code-review. Use when the user asks for a ticket or issue to be built. For a whole spec with several tickets, use implement-spec; for one concrete behaviour with no ticket, use tdd directly."
---

Implement the work described by the user in the spec or tickets.

If the user passes a ticket reference, fetch it (and its spec, if any) from the issue tracker and state its title before starting. If the reference is ambiguous, ask.

Call the Skill tool with "tdd" where possible, at pre-agreed seams.

Run typechecking regularly, single test files regularly, and the full test suite once at the end.

Once done, commit your work to the current branch.

Then call the Skill tool with "code-review" to review the work. Commit any fixes on top.
