# Shared Mechanics

How to pull repeated operational code out of several callers without hiding the decisions that belong to them. Uses the vocabulary in [SKILL.md](SKILL.md): **module**, **interface**, **seam**, **leverage**, **locality**.

## The split

Every flow mixes two kinds of code:

- **Policy**: what this product flow means. Business rules, state transitions, authorization and ownership checks, how a failure is classified, what the user is told, whether to retry.
- **Mechanics**: how to do an operation reliably. Provider and SDK calls, command execution, health and readiness checks, parsing and formatting.

Policy stays with the caller that owns the flow. Mechanics that several callers repeat move into one shared module. The payoff is **locality**: a bug fixed in the mechanics is fixed for every flow, instead of in one path and not the others.

## When to extract

Follow the three-occurrences rule in [SKILL.md](SKILL.md). Write the flow in the caller first, where its behaviour is easy to read. Extract only the chunks that are repeated *and* are not policy. Logic that is specific to one flow, or used by one caller, stays where it is.

## Shape of the shared module

Design it as composable capability blocks, not one "do everything" entry point:

```
createManagedSandbox(...)
prepareRepo(...)
detectPackageManager(...)
installDependencies(...)
runBuildCommand(...)
```

Each block:

- takes everything it needs as **explicit parameters**, with no hidden state;
- returns a **structured result** (for example `{ ready, previewUrl, proxyPort }`) so each caller can choose strict or relaxed handling;
- makes failure explicit instead of swallowing it;
- never changes state the caller owns, and never hides a transaction boundary.

## Migrating

1. Extract one block.
2. Replace one caller and verify it.
3. Replace the remaining callers.
4. Run typecheck, lint and the tests for every flow that now uses the block.

Do not refactor every caller at once.

## What goes wrong

| Anti-pattern | Problem |
| --- | --- |
| God module | One huge function hides all control flow |
| Leaky module | It hides ownership, or changes caller-owned state unexpectedly |
| Inconsistent interface | Each function uses different argument styles and error semantics |
| Over-abstraction | Extracting logic that has one caller |

## Example

```typescript
// email.ts: shared mechanics
export async function sendWelcomeEmail(params: { to: string; name: string }) {
  const html = `<h1>Welcome ${params.name}</h1>`;
  await emailProvider.send(params.to, "Welcome", html);
}

// userSignup.ts: policy (owns WHEN to send)
if (user.marketingOptIn) {
  await sendWelcomeEmail({ to: user.email, name: user.name });
}

// adminInvite.ts: a different rule, the same mechanics
await sendWelcomeEmail({ to: invitee.email, name: invitee.name });
```
