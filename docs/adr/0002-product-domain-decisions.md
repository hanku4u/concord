# 0002 Product domain decisions

- **Status:** superseded by 0016 (accepted 2026-11-27; kept for rationale)
- **Supersedes:** none

## Context

ADR 0001 settled the first-release architecture and left product and domain questions open: identity
uniqueness, who may create servers, how channels come into being, and the terms of server invitations. After
accepting 0001, the user approved a set of first-release domain decisions. Those decisions constrain later
specifications and the data model, so they are recorded here. This record fixes only the approved decisions,
so later specifications — starting with `01-product-domain.md` — do not reopen or contradict them. It is not a
detailed specification, and it does not decide the questions listed at the end. The user requires the full
specification set to be completed and reviewed before any implementation code; this record does not authorize
implementation.

## Decision

### Identity

- A username is unique within one instance (one deployment). An account's username is its sign-in handle.
- A display name is not required to be unique; two accounts on one instance may share one.
- An account may join multiple servers and holds at most one membership per server.
- Identities stay instance-aware as decided in ADR 0001: every account and referenced entity is identified
  together with its instance. The identifier format remains open.

### Instance administration

- An instance may have multiple instance administrators.
- The first instance administrator is established during deployment setup; how setup establishes it is open.
- How additional administrators are appointed or removed, and what administrator authority includes beyond
  server creation, remain open; removing server members requires server-administrator authority.

### Server administration

- Existing server administrators may appoint other server members as server administrators; the appointment
  mechanism is open.
- Only server administrators may remove members from a server, without providing a reason, subject to the
  zero-administrator invariant. A server administrator may remove another server administrator when at least one
  remains. Leaving is separate from removal; other role-hierarchy restrictions and role demotion are open.
- A server must never exist with zero administrators. Leaving, removal from the server, role removal, or
  demotion is refused if it would leave zero, until another administrator is appointed. Any operation that would
  leave zero must not succeed.

### Server creation and channels

- Only instance administrators create servers.
- The creating instance administrator automatically becomes a member and holds the highest position on the
  server's role ladder; the role's name, permissions, and ladder management are open.
- A server must contain at least one channel for its entire existence. The creator names the first channel, and
  creation supplies it; naming constraints and the channel's visibility are open. Deleting the last channel is
  refused.
- A server may contain more than one channel; no minimum of two applies.
- Non-private channels are visible to all server members, and every server member can send messages there in the
  first release.
- A server member may create a private channel. It is visible to its creator unless a server administrator
  revokes that access, to server members explicitly added to it, and to all server administrators. The creator
  may add or remove members while they have access; server administrators may do so regardless. A server
  administrator may revoke the creator's access and restore it; restoration returns management. Everyone who can
  see it can send messages there. If the creator's access is revoked, the creator loses the ability to manage
  the channel until access is restored. When the creator leaves, server administrators control the channel
  collectively; no automatic transfer to a specific individual is required. A new server administrator may be
  appointed when needed; who may appoint one and by what mechanism are open, as is what happens if the creator
  loses their role. Which roles count as server administrators, and whether instance administrators count, also
  remain open.
- Every member of a server may create a channel in that server in the first release; area 3 does not remove
  that right.

### Membership departure and rejoin

- Leaving or removal from a server retains existing messages.
- Rejoining requires a new invitation and starts with the default member role; the default role's name and
  permissions are open.
- Direct messages are unaffected by server membership changes.

### Invitations

- Apart from the creator's automatic membership at server creation, joining an existing server remains
  invitation-only; registration remains open and requires no invitation.
- Any server member may issue invitations in the first release; whether that remains the long-term policy is
  open.
- A server invitation is single-use: it produces at most one membership.
- A server invitation is valid before 24 hours from issuance and invalid at exactly that instant and after.

### Messages

- An author may edit and delete their own messages. Editing is allowed strictly before creation plus 24 hours and
  retains the previous version; an edit at or after that instant is refused. The UI must hide the edit affordance
  at and after 24 hours and API edits must error; the transport error representation is open.
- Previous versions are visible only to server administrators for server messages and to instance administrators
  for DM messages; a non-administrator author cannot view their own previous versions. Retention is a
  configurable fixed period, 90 days by default, after which versions are no longer available; the configuration
  key, accepted values, measurement start, and boundary treatment are open. This grants no other access, including
  current server-channel content or edit/delete authority.
- Deleting a message removes its current content and all previous versions from the active store. The everywhere
  intent is preserved for active content and history. Deleted content may remain in Concord-controlled backups;
  the default backup retention is 90 days, and this is the only approved exception. Whether operators may
  configure the backup period or schedule, the backup type, and how expiry is enforced are open. On restoration,
  message deletions must be reapplied before restored data is exposed to service users. The deletion ledger or
  reapply mechanism, replicas, client caches, transactional event-log records, purge timing, and races remain
  open; independently saved recipient copies are outside Concord's direct control, and no other exemption or
  purge guarantee is approved.
- Server administrators may delete other members' server messages; whether other administrators may delete server
  messages, whether administrators may edit, and whether instance administrators may delete DM messages are open.
- Messages may use Markdown or plain text; the supported subset, sanitization, and rendering rules are open.

### Direct messages

- Any two registered accounts may start a 1:1 conversation, whether or not they share a server. No user blocking
  exists in the first release. Instance administrators may view current DM contents; conversation reuse,
  self-messaging, read state, and other administrator powers remain open.

## Alternatives not chosen

Open server creation was not chosen; server creation is restricted to instance administrators.
Administrator-only channel creation was not chosen for the first release; every member may create a channel.
Reusable and non-expiring invitations were not chosen; an invitation admits one membership and lasts 24 hours.
This record does not state a rationale beyond the user's decision.

## Consequences

Easier:

- Username collisions are confined to one instance instead of a global namespace.
- Sign-in handles carry uniqueness, so display names can repeat.
- Server creation stays scarce, and channel creation does not wait for the role catalogue.
- An invitation cannot be reused or kept alive indefinitely.

Harder:

- Every server creation depends on instance-administrator policy, which is still undecided.
- Every new server member beyond the creator needs a fresh invitation, so invitation issuance must be practical.
- Every-member channel creation may need moderation or cleanup policy later.

Not decided by this record; do not infer them from it:

- Instance identity format and how an instance's identity is established.
- Username normalization, constraints, and mutability; display-name constraints.
- How deployment setup establishes the first instance administrator, how additional administrators are
  appointed or removed and by what mechanism, and what else administrator authority includes.
- Whether the any-member invitation policy persists; delivery, revocation, targeting, and identifier format.
- Server naming, limits, the first channel's visibility, and server deletion.
- Channel naming constraints, ordering, creator role-loss behavior, and rename/delete authority for channels
  other than the last.
- The role catalogue, the highest role's name and permissions, the default member role's name and permissions,
  which roles count as server administrators, whether instance administrators count, the mechanism for
  server-administrator appointment, role-hierarchy restrictions beyond administrator-to-administrator removal,
  role demotion, role removal for members other than the sole administrator, assignment, and overrides.
- Retention configuration key, accepted values, measurement start, and boundary treatment; backup operator
  configuration, schedule, type, and expiry enforcement; the deletion ledger or reapply mechanism; replicas,
  client caches, event-log records, purge timing, races, and independently saved recipient copies; transport
  representation of the late-edit error; current server-channel content access for instance administrators; admin
  edit authority; other administrator deletion of server messages; instance-administrator deletion of DM
  messages; Markdown subset and sanitization; and content rules.
- Direct-message conversation reuse, self-messaging, and read state.
- Account deactivation, deletion, data retention, and message handling on account deletion.
