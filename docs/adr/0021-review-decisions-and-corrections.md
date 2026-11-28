# 0021 Review decisions and design corrections

- **Status:** accepted, 2026-11-28
- **Supersedes:**
  - from ADR 0020: A1d's token storage; Q9c's channel deletion; M4b's write order, cancellation rules, and list of
    recorded actions; M4c's anchoring; and M4i's statement that password changes are the only addition to the
    ledger's scope;
  - from ADR 0016: it narrows AUTH-11 (session replacement on password change) and MSG-1 (R7a);
  - it adds MSG-13, SRV-14, ADM-15 (including ADM-15a), and AGT-20 to ADR 0016.

## Context

The pre-implementation review of specs 01–09 found about 20 blockers. Most were text fixes within decisions
already made. Three were defects in mechanisms that ADR 0020 had specified:
- the CSRF token storage;
- the ledger's crash-recovery and cancellation rule;
- the unpersisted restore mode.

The rest needed decisions. The user accepted every recommendation in the review summary. This record holds those
decisions and the corrected mechanisms.

## Decisions

### Ledger scope and restore safety

- **MSG-13 — More changes go in the ledger.** Besides message deletion, server deletion, and password changes
  (MSG-12), the ledger records each of the following, with identifiers and times only and never any content:
  - channel deletion;
  - account deletion;
  - operator deactivation and reactivation;
  - granting or revoking instance-administrator authority;
  - removing an agent from a channel (AG15, decided in this pass on the user's standing delegation, so that a
    restore cannot bring back an agent an administrator removed).

  A restore reapplies all of them, so none of these changes is undone by restoring an older backup.
- **Q9c (revised) — Deleting a channel.** Deleting a channel deletes every message in it under MSG-4, removes its
  assignments and grants, and writes one ledger entry for the channel. The reapply deletes every message in that
  channel.
- **Ledger write order (replaces M4b's write-order and cancellation rules).**
  - **Within the transaction.** Every transaction that performs a ledgered action does three things in order:
    1. it takes the next ledger sequence number and records it in the database within the same transaction;
    2. it appends the entry, durably acknowledged (an fsync, or a confirmed object write);
    3. it commits.

    All authorization and validation happen before step 2, so a refused action writes no entry.
  - **Cancellation.** A cancellation entry is appended only when rollback is certain.
  - **Reconciling after a crash.** At startup, the "pending" entries are those after the highest sequence the
    database recorded as committed, and they are resolved against that record, never by checking whether the target
    still exists:
    - an entry whose sequence the database does not hold gets a cancellation;
    - an entry whose sequence it holds is committed.
  - **Late cancellations.** A cancellation is accepted only for an entry in that window, so it cannot cancel a
    committed entry later.
- **Anchoring (replaces M4c's periodic anchoring).**
  - Each ledgered transaction records the ledger's head sequence and head hash in the database. That makes every
    backup carry the exact point from which its restore must reapply.
  - `concord setup` writes a genesis anchor, so even the first backup has an anchor.
  - A restore reapplies every entry after the restored database's anchored sequence.
  - Verification checks four things:
    1. the hash chain;
    2. that the anchor appears in the chain;
    3. that every reapplied target is in its post-action state: a message has no content, an account is deleted,
       locked, or deactivated, and an authority is removed;
    4. that every pending entry has been resolved.
- **Restore-required mode is enforced at every start.** At startup the backend compares the ledger's committed tail
  with the database's anchor. It also checks a restore-in-progress flag, which is persisted both in the database
  and next to the ledger. If the ledger is ahead of the database, or the flag is set, the backend enters
  restore-required mode: it serves `503`, reports not-ready, and refuses user traffic until `concord restore`
  completes. A manual `pg_restore` is therefore gated too.

### Ledger mechanics settled in the confirmation pass

These were decided in this pass on the user's standing delegation. They govern specs 04 and 06.
- **Commit markers.** After each ledgered transaction commits, the writer appends a commit-marker entry. At most one
  entry is pending at a time: the trailing entry with neither a commit marker nor a cancellation. One exclusive OS
  lock file serializes every ledger writer, whether it is the backend, the CLI, `prune`, or `restore`.
- **Restore without the live database.** When `concord restore` cannot reach the live database, a pending entry is
  treated as committed and reapplied. That is the safe direction: content is deleted rather than revealed.
- **Pruning.** `concord ledger prune` keeps the newest entry older than the cutoff and every entry after it, so
  every anchor a retained backup could carry survives a quiet period.
- **Interrupted setup.** A setup interrupted after its genesis append but before its commit leaves no anchor in the
  database. The backend refuses to serve with `SetupRequired`, not restore-required mode. The next `concord setup`
  cancels the pending genesis entry and starts again.
- **Session replacement on password change.** A password change replaces the session row and cookie. Every WebSocket
  opened under the old row closes with a "session renewed" close code and reconnects with the new cookie. Clients
  re-read the session after the change, or after any CSRF refusal, to obtain the new token.

### Invitations

- **SRV-14 — Departing members' invitations die with their membership.** When a member leaves, is removed, or
  deletes their account, every unaccepted invitation they issued becomes invalid immediately. Server
  administrators can list the server's outstanding invitations (issuer, creation and expiry times, never the code)
  so they can revoke them.

### CSRF

- **A1d (revised) — The token is derived, not stored.**
  - **Derivation.** The CSRF token is `HMAC-SHA256(server CSRF secret, session identifier)`, which carries 256 bits.
    The secret comes from the secret channel (O2c), and the session identifier is the stored session row's id,
    never the credential.
  - **Storage and reads.** Nothing about the token is stored. Every session read returns the same token, so every
    tab works.
  - **Validation and rotation.** Validation recomputes the token and compares in constant time. A new session
    gets a new token, so the token rotates at sign-in and at password change. Rotating the server secret
    invalidates every token, and the session read issues fresh ones.
  - **Unchanged.** The `Origin` rule for registration and sign-in stays as A1d stated it.

### Agents

- **AGT-20 — Outside services are classified like providers.** The operator marks each agent service-tool
  destination as inside or external. An agent with an external model provider or an external service destination
  is an external agent: it gets the "External" badge, the provider and service names, and the first-use notice
  (AGT-13). Content sent to an external service is outside the deletion guarantee, like provider copies (MSG-11).
  Service tools call only the endpoints the operator configured, never a URL the model supplies.

### Administrators

- **ADM-15a — Recovery targets must be usable.** Recovery cannot grant Administrator to a deactivated or
  restore-locked member; it refuses with `RecoveryTargetUnusable`. When a server has members but none of them is
  usable, the acting instance administrator may make themselves member and Administrator, as ADM-14 allows for a
  server with no members. Decided in this pass on the user's standing delegation.
- **ADM-15 — Only usable administrators count for recovery.** A member administrator whose account is deactivated
  or restore-locked does not count when deciding whether a server needs recovery. ADM-9's refusal rule still counts
  every member administrator, so nothing new can remove the last one. Recovery's precondition is that the server
  has no usable member administrator. That precondition is read from current state and re-checked inside the
  recovery transaction, and recovery is refused otherwise.

### Accounts

- **R7a — Authors act only on messages they can still see.** An author who has left the server, been removed, or
  lost access to a private channel cannot edit or delete their messages there. They get `NotFound` until their
  access returns, which follows from SRV-9: messages are retained when a member leaves. This narrows MSG-1 to
  messages the author can currently see. Decided in this pass on the user's standing delegation.

- **Q15d — A DM with a deleted account is read-only.** When one participant deletes their account, the other keeps
  the conversation's history but can no longer post in it. A send is refused with `ConversationReadOnly`. Decided in
  this pass on the user's standing delegation.

### Security values

- **Re-entering the current password is rate limited.** Re-entry when changing a password or deleting an account
  counts against the sign-in limit for that username.
- **The operator's one-time password.** It carries 128 bits from a CSPRNG, is single-use, expires 24 hours after it
  is issued, and is recorded in the ledger as a password change (M4i). A reset does not reactivate a deactivated
  account.
- **Starting conversations is rate limited.** Because a peer is named by username, starting a conversation reveals
  whether a username exists. It is limited per account to 30 per hour (configurable), and the refusal is
  `rate_limited`. Decided in this pass on the user's standing delegation.
- **HSTS.** The proxy contract adds `Strict-Transport-Security: max-age=31536000` and
  `X-Content-Type-Options: nosniff`.
- **Audit records written after a backup are lost by its restore.** This is an accepted residual risk. The restore's
  audit record names the backup point and the restore time, so the missing span is visible. Audit records are not
  copied into the ledger. Decided in this pass on the user's standing delegation.
- **Accepted residual risk.** The per-username sign-in limit lets an attacker keep one username's sign-ins refused
  for as long as they keep trying. This is accepted as the cost of having no lockout (A8f).

## Consequences

- ADR 0020's A1d, Q9c, M4b, M4c, and M4i are read together with this record, and this record wins where they differ.
- Specs 01–09 are updated to these decisions and to the review's text findings, and the review is re-run.
