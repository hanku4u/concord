# 0027 Resolving an account by exact username

- **Status:** accepted, 2026-11-29
- **Supersedes:** nothing. Adds UI-7 to ADR 0016, and approves the operation `05` proposed as "Resolve a peer
  account for a direct message".

## Context

`10` stage 7's instance-administration pages let an administrator name accounts by username (ADR 0020 A19a for
ending an account's sessions; R6b and DM-2 for viewing a DM by naming its two accounts), but the backend operations
behind them take opaque account identifiers. `05` proposed a supporting operation that resolves one exact username
to its account, marked "not an approved endpoint". On 2026-11-29 the user was offered (a) approving it as `05`
describes, (b) the same lookup for instance administrators only, or (c) changing the administration operations to
take usernames, and chose (a).

## Decision

- **UI-7 — An account can be resolved by its exact username.** Any signed-in account may resolve one username,
  matched exactly after Q2a's case folding, with no prefix, partial, or bulk lookup, to that account's opaque
  identifier, display name, and `@username`; it returns no content and no authority. An unknown or deleted account
  gets `NotFound`. Each resolution counts against the conversation-start limit (30 per account per hour,
  configurable; ADR 0021), so it is no faster a way to enumerate accounts than starting conversations.

## Consequences

- `05`'s row loses "proposed; not an approved endpoint" and names the built operation; its T64 already counts
  resolutions against the limit.
- `10` P20's account-sessions and DM pages resolve usernames through it.
- The next decision record is 0028.
