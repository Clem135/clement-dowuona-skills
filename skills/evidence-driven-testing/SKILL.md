---
name: evidence-driven-testing
description: "Gather proportionate, reproducible evidence that a behaviour works, using the tools already available and keeping artifacts local. Use for a requested behaviour check, proof of a bug fix, a UI acceptance check, a before/after visual comparison, evidence for a PR, and as the working method for a styling, layout or copy-only change."
---

# Evidence for behavior

Start from the accepted behavior and the available test environment. Capture enough evidence to support each important claim, while reusing valid checks already run for the task. This complements `tdd` and the repository's checks; it does not add a new acceptance gate or certification system.

## Choose the smallest useful evidence

- **Logic or API change**: a focused test, a reproducible input/output pair, or a measured result through the real affected boundary. Identify mocked providers and unavailable integrations.
- **Bug fix**: preserve a genuine reproduction before the fix when available, then verify the same behavior after it. Never recreate a fake failing baseline merely to fill a comparison.
- **UI change**: exercise the changed behavior and record screenshots of the relevant states. For a visible change, make it a before/after comparison (below).
- **Timing, playback, animation, or multi-step behavior**: use an existing recording tool when motion is needed to assess the claim. A video is optional otherwise.

## Use the environment you actually have

When the check needs interaction, use the platform's own tools: browser control for web content, desktop control for window chrome and OS dialogs, terminal control for terminal interfaces. If those are unavailable, use a browser or test harness the repository already has installed, or report the interaction as unverified. Do not assume another agent's tool names exist.

Check the app, build, branch and server process under test. Use an isolated profile, database and test account where needed. Keep existing production services and user work intact. Do not load private media, caches, secrets, or credentialed external integrations merely to gather proof.

Capture only the relevant app or area. Avoid unrelated windows, personal messages, secret values, and sensitive logs.

## Before and after

Compare the same view under the same conditions: viewport, scale, theme, route, test data, and interaction state. Say which revision or build each image represents.

1. Identify the visual claim and a valid baseline. Capture the baseline before editing when you can, or reuse a trustworthy existing one. If there is none, deliver an after-only image and say so. Never fabricate a before state, and never reset a dirty checkout to capture one.
2. Capture the same area at the relevant desktop and mobile sizes. Exercise interactive states when they are part of the change. An image proves appearance at the captured state, not the correctness of interactions nobody tested.
3. Inspect both images for legibility, comparability, secrets, unrelated windows, and differences caused by data or environment rather than by the change.
4. Deliver a compact comparison with local artifact links and one sentence describing the actual change. Label any condition that differs instead of implying the two are identical.

| Before | After |
| --- | --- |
| Local baseline image and revision | Local updated image and revision |

## When the change itself is visual or copy-only

A styling, layout, label or copy change has no logic to drive with a new test, so this skill is its working method:

1. Capture the before state first.
2. Update any existing test that asserts the old text or layout, then make the change.
3. Run the related tests and capture the after state under the same conditions.

If the change turns out to alter logic (a condition, a calculation, what gets saved or sent), stop and take it through `tdd`.

## Record and deliver

For each checked behavior, record: expected result, actual result, the command or interaction, the observed exit status, the environment and revision, and the local artifact if there is one. Use the task's existing QA report or PR record rather than creating duplicate packets; the `pr` skill's Evidence section is where this lands in a pull request. Mark each result as passed, failed, blocked, or not run. Do not label dry runs, fixtures, screenshots of static markup, or a server merely starting as successful end-to-end execution.

Use recording and screenshot tools that are already available. Do not install a recorder, an upload CLI, or a browser package implicitly, and never assume `npx` resolves to something local. If a capability is missing, use a valid smaller form of proof or name the precise gap. Never claim coverage from tools you did not have.

## Publishing

Evidence stays local by default. A PR link alone does not authorize uploading media, posting comments, or editing the PR. Do not upload to public image hosts. When posting is authorized, use that approved destination, check the exact files and their visibility first, and confirm the post succeeded. With no approved upload route, hand over the local files and a ready-to-use comparison.

## Stop when the claim is supported

Once the relevant evidence and applicable checks are complete, report them. Do not repeat unchanged tests, demand a screenshot for a non-visual change, or broaden a focused check into release testing without a requirement.

Informed by [evidence-driven-testing](https://github.com/michaelshimeles/skills/tree/main/evidence-driven-testing) and [before-and-after](https://github.com/michaelshimeles/skills/tree/main/before-and-after). No upstream recorder or upload script is vendored or required.
