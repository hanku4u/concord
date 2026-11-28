---
status: proposed
description: Defines Concord's first-release domain — instance, account, server, membership, channel, direct message, message, and ordered role — with decisions, journeys, open questions, and tests.
---

# 01 Product and domain model

## Purpose

This document defines the vocabulary and first-release behaviour of Concord's product domain, records the
decisions the user has confirmed, the journeys those decisions produce, and what remains open. It builds on
ADR 0001 (architecture), ADR 0002 (domain decisions), ADR 0003 (authentication security), ADR 0007
(highest role counts as administrator), ADR 0008 (two-role ladder, instance-administrator server status, and
private-channel grant clearing), ADR 0009 (instance-administrator server recovery), ADR 0010
(instance-administrator membership, the deletion ledger exception, and delivery-time authorization), ADR 0011
(invitation secrecy, administrator-access accountability, and safe Markdown), ADR 0012 (first-release defaults
for sessions, server authority, messaging, the API contract, and extensibility), ADR 0013 (signed-in
known-password change and administrator private-channel access), ADR 0014 (revoked-session connection closure,
trusted-proxy rate-limit sources, durable audit, digest-stored invitation codes, an independently protected and
verifiable deletion ledger, and corrected documentation contradictions), and ADR 0015 (server-administrator
appointment and demotion, operator-run instance-administrator lifecycle, the known-password change's session
effect, audit coupling, restore pre-exposure steps, the restricted Markdown subset with a delegated pinned
renderer, and delegated invitation encoding and rate-limit defaults), and contradicts none of them. Transport,
storage schema, authentication mechanics, the permission catalogue, and detailed real-time delivery mechanics
belong to later specifications listed under "Out of scope".

## Confirmed decisions

- **Instance boundary.** One deployment — an instance — holds its own accounts, servers, channels, and
  messages. It is the uniqueness scope for usernames and the namespace for identities.
- **Registration and sign-in.** Registration is refused until deployment setup has completed, and once it has,
  anyone who can reach the instance may register without an invitation, and registration creates an account.
  Deployment setup establishes the first administrator only as an explicit operator action; registration never
  grants that authority to a registrant, and the first registrant is never promoted (ADR 0003). First-release
  sign-in uses a local username and password.
- **Account membership.** An account may join multiple servers and holds at most one membership per server.
- **Usernames and display names.** A username is unique within an instance; a display name need not be.
- **Server creation.** Only instance administrators create servers. The creating administrator automatically
  becomes a member and holds the highest position, Administrator; Administrator counts as a server
  administrator (ADR 0007, ADR 0008), so the creator is an administrator from creation. Administrator's
  remaining permissions and ladder management are open (Q11).
- **Instance administration.** An instance may have multiple instance administrators; the first is established
  during deployment setup, which is an operator-run command-line action that creates the first instance
  administrator (ADR 0012). Appointment to and removal from instance-administrator authority are also
  operator-run command-line actions, not in-product operations by another administrator and not a registration
  side effect (ADR 0015). Removal is subject to the member-administrator invariant: it is refused where the
  account is a server's only administrator who is a current member, until another member administrator exists.
  The command's name, flags, prompts, credential input, packaging, re-run behaviour, account identification, and
  whether removal ends sessions are open (Q6; area 2 A10; ADR 0015).
- **Server administrator appointment and demotion.** Any member holding the Administrator position may appoint
  another server member as a server administrator, without an instance administrator, a higher role, or separate
  approval (ADR 0012). A server administrator may demote a member from Administrator to Member; demotion keeps
  the membership and is refused where it would leave no administrator who is a current member (ADR 0015). The
  operations, interfaces, acceptance and confirmation, authorization checks, audit, and the response when the
  target is not a member are open (area 3 R2).
- **First-release role ladder.** Every server's ladder has exactly two positions: Member, the lowest, and
  Administrator, the highest. Administrator counts as a server administrator and Member does not; Administrator
  includes every permission granted to Member, whether or not Member is assigned (ADR 0001, ADR 0007,
  ADR 0008). Both roles' permissions beyond the confirmed rights, ladder management, and overrides are open
  (Q11). A member other than the creator reaches Administrator by appointment from a member holding
  Administrator (ADR 0012); whether a further route conveys Administrator is open (Q11), and the appointment
  operation is area 3 R2's.
- **Server administrator invariant.** A server must never exist without at least one server administrator who
  is a current member of it; a non-member instance administrator never satisfies this requirement. The creator
  holds Administrator from creation and is a member, so creation satisfies the invariant. Leaving, removal from
  the server, role removal, or demotion is refused if it would leave zero member administrators, until another
  member administrator is appointed. Any operation that would leave zero member administrators must not
  succeed (ADR 0002, ADR 0007, ADR 0010).
- **Instance-administrator server status.** An instance administrator who holds a current membership in a server
  is a server administrator there, with the confirmed administrator powers, automatically and without a
  per-server appointment (ADR 0008, ADR 0010). Membership is a condition on the authority, not a replacement for
  it. A non-member instance administrator is not a server administrator there and gains no access to that
  server's channels, messages, history, membership, or channel grants. The status is separate authority evaluated
  beside the ladder, not the Administrator position, and an instance administrator need not hold Administrator
  (ADR 0012). Whether instance administrators hold further permissions beyond the confirmed powers is open
  (Q6, Q11).
- **Instance-administrator recovery.** An instance administrator can always restore at least one server
  administrator to a server that has none, from inside the product, without an existing server administrator or
  a per-server appointment, including in a server the acting account does not belong to (ADR 0009, ADR 0010).
  This is recovery defence in depth for a state that arises despite the invariant; it does not relax the
  invariant's refusal rule. Exercising recovery does not by itself grant server content access or membership to
  the acting account. The recovery mechanism, which account receives the restored authority, and what recovery
  leaves behind in the server are open (Q6; area 3 R2); a recovery action is audited (see "Administrator audit").
- **Server member removal.** Only server administrators may remove members from a server, without providing a
  reason, subject to the member-administrator invariant. A server administrator may remove another server
  administrator when at least one member administrator remains. Leaving is a member's own departure, not
  removal. A member instance administrator holds this authority through administrator status; a non-member
  instance administrator does not (ADR 0010). A demotion to Member is a separate confirmed action rather than
  removal (ADR 0015); whether removal depends on other role positions or hierarchy, and role removal other than
  the confirmed demotion, are open (Q11).
- **Membership departure and rejoin.** When a member leaves or is removed from a server, their existing messages
  remain. Rejoining requires a new invitation and starts with the default member role, Member; Member's
  permissions are open (Q11). Direct messages are unaffected by server membership changes.
- **Channels.** A server must contain at least one channel; creation supplies the first one, named by the
  creator. It may contain more, with no minimum of two, and every server member may create a channel in the
  first release.
- **Channel visibility.** Non-private channels are visible to all server members, and every server member can
  send messages there in the first release.
- **Private channels.** A server member may create a private channel. It is visible to its creator unless a
  server administrator revokes that access, to server members explicitly added to it, and to all server
  administrators. A member instance administrator counts as a server administrator for these rules, and a
  non-member instance administrator has no access (ADR 0010). The creator may add or remove members while they
  have access; server administrators may do so regardless. An explicit access grant held by an added member is cleared when that member leaves the server and
  rejoins, so the member must be added again (ADR 0008). Whether removal followed by rejoin clears it the same
  way, and the exact instant it is cleared, are open. A private channel's creator cannot have their access
  revoked while the creator counts as a server administrator, because every server administrator can see every
  private channel and that rule wins; a member instance administrator counts for this rule (ADR 0012,
  ADR 0013). For a creator who is not a server administrator, revocation and restoration are the confirmed
  ordinary case.
  Everyone who can see a private channel can send messages there. If the creator's access is revoked, the creator
  loses the ability to manage the channel until access is restored; a server administrator may restore it, and
  the creator then regains management. When the creator leaves the server, server administrators control the
  channel collectively; no automatic transfer to a specific individual is required. A new server administrator
  may be appointed when needed; any member holding Administrator may appoint another server member as a server
  administrator, and the operation and its interface are open (area 3 R2). What happens if the creator loses
  administrator status, and whether revocation becomes available at that instant, are open (Q10).
- **Channel deletion.** Deleting a server's last channel is refused.
- **Server membership.** Joining an existing server is invitation-only, except for the creator's automatic
  membership. An invitation is single-use and invalid at and after 24 hours from issuance.
- **Invitation issuance and secrecy.** Any server member may issue invitations in the first release; whether
  that remains the long-term policy, revocation, targeting, reissue, and the response when the account already
  holds a membership are open (Q7). An invitation code is an unguessable bearer secret generated from a
  cryptographically secure random source at high entropy and admits at most one membership; its value is not
  derivable from the server, the issuer, an account, the issue time, or any other predictable input. It is stored
  only as a digest, not verbatim, so the stored form cannot be presented as an invitation (ADR 0014). Its exact
  encoding is the implementer's choice within those properties; the numerical entropy floor and length, the
  digest algorithm, salting or peppering, and lookup form remain open (Q7; ADR 0015). An account that already
  holds a membership in the server gains no second one by presenting another code;
  the response is open (Q7). Acceptance attempts are rate limited in the first release, configurable by the
  operator, as a domain separate from registration and sign-in, with the counted source established through the
  deployment's configured trusted proxy chain; a forwarding header is honoured only when it arrives from a
  configured trusted proxy, so an untrusted request cannot choose the key (ADR 0014). The implementer chooses
  safe default thresholds, which the operator can override; the configuration keys, windows, keying beyond the
  client source, header names, the trusted-hop rule, enforcement location, and the refusal response are open
  (Q7; area 2 A8; area 6; ADR 0015). A code never
  appears in a log Concord writes, including application logs, access logs, error bodies, crash reports, metric
  labels, and audit records. An invitation may be delivered as a link carrying the code only if the invitation
  page and any redirect never send the code to another origin in a `Referer` header and the server records no
  request line, query string, or path containing it in a log; whether links are offered at all, the mechanism
  that achieves that, and other delivery channels are open (Q7). ADR 0005's exclusion of session credentials and
  handshake tickets from URLs is unchanged, and an invitation code is neither.
- **Direct messages.** Any two registered accounts may start a 1:1 direct-message conversation, whether or not
  they share a server. No user blocking exists in the first release. Instance administrators may view the current
  contents of DMs, and each such view is audited (see "Administrator audit"); whether they may do anything else
  there is open (Q6). Users are told that instance administrators can access their direct messages; where, when,
  and in what words the notice appears are open (Q6).
- **Administrator audit.** Each of these actions is audited: an instance administrator viewing the current
  contents of a direct-message conversation; an administrator viewing previous versions of a message, a server
  administrator for a server message and an instance administrator for a direct message; a server administrator
  deleting another member's server message; and an instance administrator exercising server recovery. A record
  names the acting account, the affected resource — the conversation, the message, or the server — the action,
  and the time; it identifies the access and does not copy the conversation, message, previous version, or other
  content, and it contains no credential or session value (ADR 0003, ADR 0011). Each record is durable: it
  survives a process restart and is not held only in memory, emitted as a best-effort log line, or sent only to a
  stream an operator may not have collected (ADR 0014). This records powers ADR 0002, ADR 0009, and ADR 0010
  already grant and grants none; whether administrators may delete direct messages or edit, what recovery leaves
  behind, and which account receives the restored authority remain open (Q6, Q13; area 3). Audit storage,
  retention, readers, the full field set, and whether refused attempts are recorded are open (area 2 A18;
  ADR 0014). The record is written as part of the audited action and the action fails if the record cannot be
  written; a completed audited action therefore always has its record (ADR 0015).
- **Messages.** Authors may edit and delete their own messages. Editing is allowed strictly before creation plus
  24 hours and retains the previous version; an edit at or after that instant is refused. The UI must not offer
  an edit affordance at or after 24 hours, and an API edit request must return an error; the transport
  representation of that error is open. Previous versions are visible only to server administrators for server
  messages and to instance administrators for DM messages; a non-administrator author cannot view their own
  previous versions. History visibility grants no other access, including current server-channel content or
  edit/delete authority. Messages may use Markdown or plain text. First-release rendering uses a restricted
  Markdown subset: ordinary formatting (emphasis and strong text), lists, blockquotes, inline and fenced code,
  and links. Raw HTML is escaped and displayed as text — never interpreted as markup and not rejected outright;
  a link becomes navigable only when its scheme is `http`, `https`, or `mailto`, and a disallowed link renders
  as inert text with no navigable target; no remote image is loaded, so image syntax never makes a reader's
  browser fetch a remote resource (ADR 0011, ADR 0012, ADR 0015). A maintained sanitizer or allowlist renderer
  enforces the policy (ADR 0011); the implementer selects it and pins its version within this policy (ADR 0015).
  The policy applies to every message body the product renders, including direct messages and previous
  versions, and holds on both the server and the client wherever rendering happens; "maintained" means the
  component receives security fixes the deployment can adopt (ADR 0011). The exact accepted syntax, how a
  disallowed link or image is displayed as text, code highlighting, message length limits, rendering location,
  and the stored form are open (Q14).
  Each administrator view of a previous version and a server administrator's deletion of another member's server
  message is audited (see "Administrator audit").
- **Message retention and deletion.** Previous versions are retained for a configurable fixed period, 90 days by
  default, and are then no longer available. Deleting a message removes its current content and all previous
  versions from the active domain store, preserving the intent to delete active content and history everywhere.
  Deleted content may remain in Concord-controlled backups until those backups expire; the default backup
  retention is 90 days, and this is the only approved exception. Whether operators may configure the backup
  period or schedule, the backup type, and how expiry is enforced remain open. On restoration, message deletions
  must be reapplied before restored data is exposed to service users. The deletion ledger is approved to live
  in a protected store outside the database being restored; it must be durable, independently protected from the
  database and its backups, and survive at least as long as any backup that could contain deleted content, and a
  restore fails closed until it is reapplied (ADR 0010, ADR 0014). Independent protection means restoring the
  database, handling its backups, or compromising either does not give write access to the ledger or the ability
  to discard it, and the protection mechanism is open (ADR 0014). Before a restore exposes data, the operator's
  procedure must establish that the ledger is intact and covers the period the restore needs and that the
  reapply completed, and must not proceed on an unestablished claim; the verification mechanism and its evidence
  are open (ADR 0014). Before exposure the restore must also enforce edit-history retention so history older
  than the configured period is not restored to visibility, invalidate every session and every outstanding
  invitation present in the restored data, and require every account to sign in again (ADR 0015). A password
  changed after the backup may have its earlier hash restored, so a superseded password can authenticate again;
  safe handling of that credential rollback remains explicitly unresolved and no reset, forced change,
  notification, or re-authentication path is approved (ADR 0015). Its storage technology, contents, reapply
  order and races, and retention enforcement, transactional event-log records, replicas, client caches, and
  purge timing remain open.
  Independently saved recipient copies are outside Concord's direct control, which does not approve any other
  retention. Server administrators may delete other members' server messages; whether other administrators may
  delete server messages, whether administrators may edit, and whether instance administrators may delete DM
  messages are open (Q6, Q13, Q16).
- **Real-time delivery.** Every real-time event is authorized against current state immediately before it is
  delivered. A lost access stops delivery for that resource's events while the connection stays open and
  unrelated direct messages continue; already-delivered content is not retracted (ADR 0010). A session that is
  revoked or ended is a separate event: every WebSocket connection authenticated by it is closed without waiting
  for the next revalidation, while a lost resource authorization still only filters that resource (ADR 0014).
  Each channel and each direct-message conversation is an ordering stream: events take the next value of an
  explicit per-stream counter, a lower value always committed before a higher one in that stream, and no order is
  claimed across streams; delivery is at-least-once, with clients deduplicating by the event's stable identifier
  and resyncing over HTTP when they cannot resume; and event rows carry identifiers and metadata, never a message
  body (ADR 0012). The mechanism that serializes the per-stream counter against concurrent appends is the
  implementer's choice within that ordering rule (ADR 0015); control-event ordering, cursor durability, replay,
  and event-log retention, slow-consumer policy, any timing bound beyond the delivery-time check, invalidation
  mechanisms, reconnect behaviour, and refusal reporting belong to area 4; the mechanism that carries a session
  revocation to a live connection, the close code, and its reporting also belong to area 4 (ADR 0014).
- **Roles.** Each server has exactly one ordered role ladder with two positions: Member, the lowest, and
  Administrator, the highest. A higher position includes every permission of the position below it, whether or
  not the lower position is assigned. Administrator counts as a server administrator and Member does not
  (ADR 0001, ADR 0007, ADR 0008).

## Domain model

### Instance

An instance is one independently operated Concord deployment. In the first release one backend process and one
PostgreSQL database serve exactly one instance. The instance is the boundary for accounts, usernames, servers,
channels, direct messages, invitations, and the event log. A later federation layer connects instances; the
first release exchanges no data between them.

An instance has an identity that qualifies every entity it owns. How that identity is established
(configured, generated, derived from a URL), its format, and whether it has a display name are open (Q1).

An instance may have multiple instance administrators. The first is established during deployment setup, an
operator-run command-line action that creates the first instance administrator, and deployment setup completes
before registration opens (ADR 0003, ADR 0012); the command's name, flags, prompts, credential input, packaging,
and re-run behaviour are open. Appointment to and removal from instance-administrator authority are also
operator-run command-line actions, subject to the member-administrator invariant on removal (ADR 0015); their
command shape and account identification are open, as is what further authority an instance administrator holds
beyond the confirmed powers (Q6; area 2 A10). Their server-administrator status is separate
authority evaluated beside the ladder, not the Administrator position (ADR 0012).

### Account, username, and display name

An account is a person's identity on an instance. Registration, once deployment setup has completed, creates
one; first-release sign-in authenticates it with a username and password. Registration never grants
instance-administrator authority, and the first account to register is not promoted (ADR 0003). An account may
belong to several servers, author messages in channels it can access, and take part in 1:1 direct messages.
Whether accounts can be deactivated or deleted, and what happens to their data, are open (Q15).

A username is an account's sign-in handle and is unique within its instance. Registration with a username
already held on that instance fails. Normalization, length, permitted characters, reserved names, and
mutability are open (Q2).

A display name is the non-unique human-facing label other users see for an account. Two accounts on one
instance may share it. Whether it is required, how it defaults, its constraints, and who may change it are open
(Q3).

### Instance-aware identity

Every reference to an account, server, channel, message, or direct-message conversation is qualified by the
instance that owns it (ADR 0001). In the first release every such entity is local. A local identifier is
therefore unique only within its instance: identifier 7 on instance A and identifier 7 on instance B denote
different entities. The representation — a composite key, an instance-qualified opaque identifier, or another
form — is open (Q4). No federation protocol or remote-identity handling is defined here.

### Server

A server is a private container with a member roster, at least one channel, and one ordered role ladder. Only an
instance administrator can create one; any other account's attempt fails. The creating administrator
automatically becomes a member and holds the highest position, Administrator; Administrator counts as a server
administrator (ADR 0007, ADR 0008), so the creator is an administrator from creation. Administrator's remaining
permissions and ladder management are open (Q11). An instance administrator who is a current member of a server
is a server administrator there, with the confirmed administrator powers, automatically and without a per-server
appointment; a non-member instance administrator is not and gains no server content access (ADR 0010). The status
is separate authority evaluated beside the ladder, not the Administrator position (ADR 0012). Whether instance
administrators hold further permissions is open (Q6, Q11). Only members can read or operate a server. Server
naming, creation limits, the first channel's visibility, and server deletion are open (Q5, Q9). A server must
contain at least one channel for its entire existence; creation supplies the first one, named by the creator,
and deleting the last channel is refused. A server must retain at least one administrator who is a current
member; a non-member instance administrator does not satisfy that and no server may rely on one (ADR 0010).

### Membership and invitation

Membership is the relationship between one account and one server. It grants access to the server and, subject
to channel visibility (Q10), its channels, plus in the first release the right to create channels there. An
account may belong to several servers but holds at most one membership per server. Membership is obtained by
accepting an invitation, apart from the creator's automatic membership at server creation; registration never
creates one. A member may leave subject to the member-administrator invariant; only server administrators may
remove members from the server, without providing a reason, subject to the same invariant. A server administrator
may remove another server administrator when at least one member administrator remains. Leaving is a member's own
departure, not removal. A member instance administrator holds the removal authority; a non-member instance
administrator does not (ADR 0010). A server administrator may demote a member from Administrator to Member,
keeping the membership (ADR 0015); whether removal depends on other role positions or hierarchy, role removal
other than the confirmed demotion, and the demotion interface are open (Q11). Leaving or removal from the
server, role removal, or demotion is refused when it would
leave zero member administrators, until another member administrator is appointed. Any other path that would
leave zero member administrators must not succeed.
Leaving or removal retains existing messages. Rejoining requires a new invitation and starts with the default
member role, Member; Member's permissions are open (Q11). Direct messages are unaffected by server membership
changes.

Except for the creator's automatic membership at server creation, a server invitation is the only way for an
account to obtain membership. It leads to one server and may be accepted once. The first successful acceptance
creates exactly one membership and consumes the invitation; any later acceptance attempt fails. An invitation
issued at time T is valid before T + 24 hours and invalid at exactly T + 24 hours and after. Any server member
may issue invitations in the first release; whether that remains the long-term policy, and delivery, revocation,
targeting, and the code's entropy floor, length, and digest design are open (Q7). Invitations gate server membership only;
registration is open and needs none. An invitation code is an unguessable bearer secret generated from a
cryptographically secure random source at high entropy; its value is not derivable from the server, the issuer,
an account, the issue time, or any other predictable input; it is stored only as a digest, never verbatim, so
the stored form cannot be presented as an invitation (ADR 0014); the implementer chooses the code's exact encoding
within those properties (ADR 0015); its numerical entropy floor, length, digest algorithm, salting or peppering,
and lookup form are open (Q7). An account that already holds a membership in the server gains no second one by
presenting another code; the response is open (Q7). Acceptance attempts are
rate limited in a domain separate from registration and sign-in, with the counted source established through the
deployment's configured trusted proxy chain so an untrusted request cannot choose the key (ADR 0011, ADR 0014;
area 2 A8). The code never appears in a log Concord writes, and a link may carry it only if the
invitation page keeps it out of `Referer` headers and the server keeps it out of request lines, query strings,
and paths in logs (ADR 0011); whether links are offered and the mechanism that achieves that are open (Q7).

### Channel

A channel is a named text conversation inside one server. A server must contain at least one channel; the first
release sets no minimum of two, and creation supplies the first channel with a name chosen by the creator. The
name's constraints and the channel's visibility are open (Q9). Deleting the last channel is refused. Every
member of the server may create a channel in the first release; an account that is not a member may not, and
that includes a non-member instance administrator, which has no server content access (ADR 0010). A
server member may create a private channel. A non-private channel is visible to all server members, and every
server member can send messages there in the first release. A private channel is visible to its creator unless a
server administrator revokes that access, to server members explicitly added to it, and to all server
administrators; a private channel's creator cannot have access revoked while the creator counts as a server
administrator, because every server administrator can see every private channel and that rule wins, and a
member instance administrator counts for this rule (ADR 0012, ADR 0013). The creator may add or remove members
while they have access; server administrators may do so regardless. An explicit access grant held by an added
member is cleared when that member leaves the server and rejoins, so the member must be added again (ADR 0008);
whether removal followed by rejoin clears it, and the exact instant it is cleared, are open. For a creator who
is not a server administrator, a server administrator may revoke and restore that access. Everyone who can see
a private channel can send messages there. If the creator's access is revoked, the creator loses the ability to
manage the channel until access is restored; a server administrator may restore it, and the creator then
regains management. When the creator leaves, server administrators control the channel collectively; no
automatic transfer to a specific individual is required. A new server administrator may be appointed when
needed; any member holding Administrator may appoint another server member as a server administrator, and the
operation and its interface are open (area 3 R2). What happens if the creator loses administrator status, and
whether revocation becomes available at that instant, are open (Q10).
Channel naming rules, ordering, first-channel visibility, and who may rename or delete a channel other than the
last are open (Q9, Q10); the last channel cannot be deleted. Channel access and permissions beyond membership
belong to the roles and permissions specification (area 3), but the first-release right of every member to create
a channel is fixed here and area 3 does not remove it.

### Role ladder

Each server has exactly one ordered ladder of roles. A role includes every permission granted to every role
below it, whether or not those lower roles are assigned to anyone; a permission check resolves against a
position on the ladder, not against independent role sets. The first-release ladder has exactly two positions:
Member, the lowest, and Administrator, the highest. Administrator counts as a server administrator; Member does
not (ADR 0007, ADR 0008). Both positions' permissions beyond the confirmed rights, ladder management, and
overrides are open (Q11). A member other than the creator reaches Administrator by appointment from a member
holding Administrator (ADR 0012); whether a further route conveys Administrator is open (Q11), and the
appointment operation is area 3 R2's.

Instance administrator is a deployment-wide authority. Appointment to and removal from it are operator-run
command-line actions, the same path that creates the first one (ADR 0012; ADR 0015); the command's shape and
account identification are open (Q6). An
instance administrator who holds a current membership in a server is a server administrator there, with the
confirmed administrator powers, automatically and without a per-server appointment; a non-member instance
administrator is not and gains no server content access (ADR 0010). The status is separate authority evaluated
beside the ladder, independent of holding the Administrator position (ADR 0012); whether instance administrators
hold further permissions beyond the confirmed powers is open (Q6, Q11).

A server administrator holds a server role that counts as administrator, or is an instance administrator who is a
current member of the server. The highest position, Administrator, always counts; Member does not (ADR 0007,
ADR 0008; ADR 0010). Any member holding Administrator may appoint another server member as a server
administrator, and a server administrator may demote a member from Administrator to Member, keeping the
membership (ADR 0012; ADR 0015); the operations, interfaces, acceptance and confirmation, authorization checks,
audit, and response when the target is not a member are open (area 3 R2). A server must never have zero member
administrators; role removal or demotion that would leave zero is refused until another member administrator is
appointed. An
instance administrator can always restore at least one server administrator to a server that has none, without
an existing server administrator or a per-server appointment; exercising recovery does not by itself grant server
content access or membership, and it does not relax the invariant (ADR 0009, ADR 0010). A recovery action is
audited without copying content (ADR 0011).

### Direct message

A direct-message conversation is a private conversation between two distinct accounts on one instance, with
exactly those two participants. Any two registered accounts may start one, whether or not they share a server.
No user blocking exists in the first release. Group conversations are not in the first release. Except for
instance-administrator access to current DM contents, its messages are available to its participants. Instance
administrators may view current DM contents, and each such view is audited without copying the messages; whether
they may do anything else is open (Q6). Previous versions are visible only to instance administrators, but that
history visibility grants no other access (Q13). Users are told that instance administrators can access their
direct messages; where, when, and in what words the notice appears are open (Q6). Whether one conversation per
account pair is reused, whether an account may message itself, and read state are open (Q12). Direct messages are
instance-local and not federated.

### Message

A message is a text body written by one account in one channel or one direct-message conversation, recorded
with the time it was written. The body may use Markdown or plain text. First-release rendering uses a restricted
Markdown subset: ordinary formatting (emphasis and strong text), lists, blockquotes, inline and fenced code,
and links. Raw HTML is escaped and displayed as text — never interpreted as markup and not rejected outright;
a link becomes navigable only when its scheme is `http`, `https`, or `mailto`, and a disallowed link renders as
inert text with no navigable target; no remote image is loaded, so image syntax never makes a reader's browser
fetch a remote resource (ADR 0011, ADR 0012, ADR 0015). A maintained sanitizer or allowlist renderer enforces
the policy (ADR 0011); the implementer selects and pins it within that policy (ADR 0015). The policy applies to
every message body the product renders, including direct messages and previous versions, and holds on both the
server and the client wherever rendering happens; "maintained" means the component receives security fixes the
deployment can adopt (ADR 0011). The exact accepted syntax, how a disallowed link or image is displayed, code
highlighting, message length limits, rendering location, and the stored form are open (Q14). A channel message
is available to accounts that can access the channel; a direct message to the conversation's participants.

An author may edit and delete their own message. Editing replaces the current text and retains the previous
version. Editing is allowed strictly before creation plus 24 hours; an edit at or after that instant is refused.
The UI must not offer an edit affordance at or after 24 hours, and an API edit request must fail with
`EditWindowExpired`; the transport representation of that error is open. Previous versions are visible only to
server administrators for server messages and to instance administrators for DM messages; a non-administrator
author cannot view their own previous versions. History visibility grants no other access, including current
server-channel content or edit/delete authority. Each administrator view of a previous version is audited
without copying the content (ADR 0011).

Previous versions are retained for a configurable fixed period, 90 days by default, and are then no longer
available. Deleting a message removes its current content and all previous versions from the active domain store,
preserving the intent to delete active content and history everywhere. Deleted content may remain in
Concord-controlled backups until those backups expire; the default backup retention is 90 days, and this is the
only approved exception. Whether operators may configure the backup period or schedule, the backup type, and how
expiry is enforced remain open. On restoration, message deletions must be reapplied before restored data is
exposed to service users. The deletion ledger is approved to live in a protected store outside the database being
restored and must be durable, independently protected from the database and its backups, and survive at least as
long as any backup that could contain deleted content; a restore fails closed until it is reapplied (ADR 0010,
ADR 0014). Independent protection means the database, its backup handling, and their compromise cannot grant
write access to the ledger or discard it (ADR 0014). Before exposure the operator's procedure must establish that
the ledger is intact and covers the needed period and that the reapply completed, and must not proceed on an
unestablished claim; the verification mechanism and evidence are open (ADR 0014). The restore must also enforce
expired edit-history retention, invalidate every session and outstanding invitation in the restored data, and
require every account to sign in again; a password changed after the backup may revert to its earlier hash, and
safe handling of that credential rollback remains unresolved (ADR 0015). Its storage technology,
contents, reapply order and races, and retention enforcement, transactional event-log records, replicas, client
caches, and purge timing remain open (Q16). Independently saved recipient copies are outside Concord's direct control, which does not approve any
other retention. Server administrators may delete other members' server messages, and each such deletion is
audited without copying the content (ADR 0011); whether other administrators may delete server messages, whether
administrators may edit, and whether instance administrators may delete DM messages are open (Q6, Q13). Whether
deletion leaves a placeholder is open (Q13). Threads, reactions, or mentions in the first release are open
(Q14). Real-time delivery, ordering, and event retention belong to area 4; delivery-time authorization is
recorded as a confirmed decision above (ADR 0010).

## Errors

These are domain failures; their transport representation and error payloads belong to area 5.

| Error | Raised when |
| --- | --- |
| `UsernameAlreadyTaken` | registration names a username already held on the instance |
| `ServerCreationForbidden` | an account without instance-administrator authority creates a server |
| `NotAMember` | an account acts on a server it does not belong to, including creating a channel there; a non-member instance administrator is refused, because instance-administrator authority alone grants no server content access (ADR 0010) |
| `InvitationExpired` | an invitation is accepted at or after its issuance time plus 24 hours |
| `InvitationAlreadyUsed` | an invitation that already produced a membership is accepted again |
| `LastChannelDeletionForbidden` | deleting a server's only remaining channel is attempted |
| `ServerRequiresAdministrator` | an operation would leave a server with zero member administrators |
| `MemberRemovalForbidden` | an account without member-removal authority attempts to remove a member |
| `EditWindowExpired` | an edit is attempted at or after 24 hours from the message's creation |

`NotAMember` covers the confirmed first-release rule that membership is what grants channel creation and server
content access. A non-member instance administrator is refused like any other non-member; recovery is a separate
capability that grants no content access by itself (ADR 0010). If Q10 permits channels restricted to some
members, a member without channel access needs a separate error; that case is not defined while the question is
open.

## First-release user journeys

1. **Register and sign in.** Once deployment setup has completed, a visitor registers a username and password
   without an invitation, receives an account, and signs in. A duplicate username is refused, and the first
   registrant receives no instance-administrator authority.
2. **Create a server.** An instance administrator creates a private server, automatically becomes a member,
   receives the highest server role, which counts as a server administrator (ADR 0007), and chooses the first
   channel's name; creation supplies that channel. The role's name and remaining permissions, the first
   channel's visibility, and naming constraints are open.
3. **Invite and join.** A server member issues an invitation; any member may do so in the first release. The
   invitation code is an unguessable single-use secret generated from a cryptographically secure random source at
   high entropy and stored only as a digest (ADR 0011, ADR 0014); acceptance attempts are rate limited in a
   domain separate from registration and sign-in, with the counted source established through the deployment's
   configured trusted proxy chain (ADR 0014); and the code never appears in a log Concord writes, while a link may
   carry it only when logs and referrers are kept clear of it (ADR 0011). A signed-in account accepts a valid,
   unused invitation and becomes a member; a second acceptance, or one at or after 24 hours, fails. The code's
   format and digest design, delivery, revocation, trusted-proxy settings, and limit settings are open (Q7;
   area 2 A8; area 6).
4. **Create a channel.** A member creates a channel, which may be private; the server then holds more than one;
   when an account that is not a member attempts to create one, it fails, and that includes a non-member
   instance administrator, which has no server content access (ADR 0010). Non-private channels are visible to all
   server members, and every server member can send messages there in the first release. A private channel is
   visible to its creator unless a server administrator revokes that access, to explicitly added members, and to
   all server administrators; a creator who counts as a server administrator cannot have access revoked while
   that status holds, and a member instance administrator counts (ADR 0012, ADR 0013). The creator (while they
   have access) and server administrators can add or remove members, and everyone who can see it can send
   messages there. For a creator who is not a server administrator, a server administrator can revoke and restore
   access; while revoked, the creator cannot manage the channel, and restoration returns management. If the
   creator leaves, server administrators control the channel collectively; no automatic transfer to a specific
   individual is required. A new server administrator may be appointed when needed; any member holding
   Administrator may appoint another server member as a server administrator, and the operation and interface are
   open (area 3 R2). What happens if the creator loses administrator status is open.
5. **Chat in a channel.** Members with access exchange messages in real time; every event is authorized against
   current state immediately before delivery (ADR 0010), events are ordered per stream by an explicit counter and
   delivered at least once, and the remaining delivery semantics belong to area 4 (ADR 0012). Messages may use
   Markdown or plain text, and rendered output uses the restricted subset — formatting, lists, blockquotes,
   inline and fenced code, and links — and escapes raw HTML as text, makes only `http`, `https`, and `mailto`
   links navigable, renders a disallowed link as inert text, and loads no remote image (ADR 0011, ADR 0012,
   ADR 0015), with the renderer selected and pinned by the implementer within that policy (ADR 0015); the exact
   syntax, rendering location, and stored form are open (Q14).
6. **Edit and delete a message.** The author edits a message strictly before 24 hours and readers see the new
   text; the previous version is retained and visible only to server administrators, not a non-administrator
   author. At and after 24 hours the UI offers no edit and API edits fail. Previous versions are retained for a
   configurable period, 90 days by default; deletion removes current content and history from the active store.
   Deleted content may remain in backups until they expire; restored data must reapply deletions before exposure,
   from a deletion ledger kept outside the restored database, and exposure fails closed until reapplication
   completes (ADR 0010). Server administrators may delete other members' server messages, and each administrator
   view of a previous version and each deletion of another member's server message is audited without copying
   content (ADR 0011); backup expiration, the ledger's contents and reapply mechanism, replicas, caches, event log,
   races, and independent saved copies are open.
7. **Direct message.** Any two registered accounts can open or reuse a 1:1 conversation, whether or not they
   share a server, and exchange messages; no third account participates. No user blocking exists. Instance
   administrators can view current DM contents and prior versions of DM messages, and each such view is audited
   without copying content; users are told that instance administrators can access their direct messages
   (ADR 0011). Other administrator powers are open. Server membership changes do not stop direct-message delivery
   (ADR 0010).
8. **Refused actions.** Non-administrator server creation, channel creation by a non-member (including a
   non-member instance administrator), duplicate registration, acceptance of an expired or consumed invitation,
   and deletion of a server's last channel are each refused without changing state.
9. **Administer the instance.** Deployment setup, an operator-run command-line action, creates the first
   instance administrator, and an instance may have several. Appointment to and removal from the authority are
   operator-run command-line actions, with removal refused where it would leave a server without a member
   administrator (ADR 0015). The command's shape, account identification, and whether removal ends sessions are
   open (ADR 0012; Q6).
10. **Administer a server.** Any member holding Administrator may appoint another server member as a server
    administrator (ADR 0012), demote a member from Administrator to Member, keeping the membership (ADR 0015),
    and remove members from the server without providing a reason; a server administrator
    may remove another server administrator when at least one member administrator remains; non-administrators
    cannot remove members, and leaving is separate from removal. A member instance administrator holds these
    powers; a non-member instance administrator does not (ADR 0010). A server never has zero member
    administrators: leaving, removal from the server, role removal, or demotion that would leave zero is refused
    until another member administrator is appointed; after that, the former sole administrator can leave.
    Role-hierarchy restrictions beyond administrator-to-administrator removal, role removal other than the
    confirmed demotion, and the demotion interface are open.
    Leaving or removal retains existing messages; rejoining requires a new invitation and starts with Member;
    direct messages are unaffected by server membership changes.
11. **Recover a server with no administrators.** An instance administrator, including one who is not a member,
    restores at least one server administrator to a server that has none, without an existing server
    administrator or a per-server appointment. Recovery does not by itself grant the acting account membership
    or server content access, and the action is audited with the actor, the server, the action, and the time,
    without copying content (ADR 0009, ADR 0010, ADR 0011). The recovery mechanism, which account receives the
    restored authority, and what recovery leaves behind are open (Q6; area 3 R2).

## Out of scope

- Authentication mechanics, session or token formats, password policy, and registration conditions beyond
  open access (area 2).
- Role catalogue, permission set, assignment rules, and overrides (area 3).
- Real-time delivery, ordering, replay, and event log retention (area 4).
- API shapes, transport status codes, error payloads, and generated frontend types (area 5).
- Packaging, configuration keys, and deployment topology (area 6).
- Frontend extensibility (area 7).
- Federation protocol, discovery, identity mapping, and trust model (area 8).
- File uploads, voice, video, horizontal scaling, runtime plugins, and GitLab SSO (ADR 0001 deferred list).

## Open questions

Only the user resolves these; this document leaves them unanswered. Q8 was resolved by the membership decisions
above and is no longer listed. Q6, Q7, Q10, Q11, Q13, and Q14 were narrowed by ADR 0007, ADR 0008, ADR 0009,
ADR 0010, ADR 0011, ADR 0012, and ADR 0013; ADR 0014 further narrowed Q7 and Q16; and ADR 0015 narrowed Q7, Q14,
and Q16 by delegating the invitation encoding and safe default rate-limit thresholds, delegating the renderer's
selection and pinning, and fixing the restore's retention and invalidation steps while leaving their mechanisms
open. Each remains open only on the points named below. The remaining question numbers are unchanged.

1. **Q1 — Instance identity.** How is it established (configured, generated, derived from a URL), what is its
   format, and does it have a display name? Implementation and later federation depend on it.
2. **Q2 — Username rules.** Is uniqueness case-sensitive, and how are usernames normalized? What length,
   characters, and reserved names apply? Can a username change, and is the old one released?
3. **Q3 — Display names.** Is one required, and does it default to the username? What constraints apply, who
   may change it, and how does the UI distinguish accounts sharing one?
4. **Q4 — Identifier representation.** What form do instance-aware identifiers take, and how are local and
   eventual remote identities distinguished?
5. **Q5 — Server creation details.** Are server names required or unique? Is creation unlimited? Can servers be
   renamed or deleted?
6. **Q6 — Instance administrators.** Deployment setup establishes the first administrator through an
   operator-run command-line action that creates that administrator (ADR 0012); the command's name, flags,
   prompts, credential input, packaging, and re-run and interrupted-run behaviour are open. An instance may have
   several; appointment to and removal from instance-administrator authority are operator-run command-line
   actions, not in-product operations by another administrator (ADR 0015), and their command's name, flags,
   prompts, credential input, packaging, account identification, re-run behaviour, and whether removal ends
   sessions are open. Instance administrators may view current DM
   contents. An instance administrator who is a current member of a server is a server administrator there,
   with the confirmed administrator powers, automatically and without a per-server appointment; a non-member
   instance administrator is not and gains no server content access (ADR 0010). The status is separate authority
   evaluated beside the ladder, not the Administrator position (ADR 0012); whether instance administrators hold
   further permissions beyond the confirmed powers is open. An instance administrator can always restore at
   least one server administrator to a server with none (ADR 0009); exercising recovery grants no server content
   access or membership by itself, and the recovery mechanism, which account receives the restored authority,
   and what recovery leaves behind are open. A recovery action is audited (ADR 0011). Where, when, and in what
   words users are told that instance administrators can access their direct messages are open (ADR 0011).
   Whether an account's loss of instance-administrator authority is refused when it is the server's only member
   administrator, or the server is otherwise kept compliant, is an open mechanism; the member-administrator
   invariant itself is confirmed (ADR 0010).
7. **Q7 — Invitation policy.** Any server member may issue invitations in the first release; does that remain
   the long-term policy? An invitation code is an unguessable bearer secret generated from a cryptographically
   secure random source at high entropy, admitting at most one membership, and stored only as a digest, never
   verbatim (ADR 0011, ADR 0014); acceptance attempts are rate limited in a domain separate from registration and
   sign-in, with the counted source established through the deployment's configured trusted proxy chain
   (ADR 0014); the code never appears in a log Concord writes; and a link may carry the code only if logs and
   referrers are kept clear of it (ADR 0011). The implementer chooses the code's exact encoding and safe default
   thresholds within those properties, subject to operator override (ADR 0015). Open: the code's numerical
   entropy floor and length; the
   digest algorithm, salting or peppering, and lookup form; whether links are offered at all, other delivery
   channels, and the mechanism that keeps the code out of logs and `Referer` headers; revocation, targeting, and
   reissue; whether a refused acceptance consumes a code; the acceptance rate-limit configuration keys, windows,
   keying beyond the client source, header names, trusted-hop rule, accepted values, and
   refusal response; whether issuance is limited; and what happens when a membership for the same account and
   server is attempted again by any route: refused, treated as already joined, or something else. (Area 2 A8 owns
   the configuration pattern; area 6 owns the trusted-proxy configuration.)
9. **Q9 — Channel basics.** What constraints apply to the creator-chosen first channel name, and are channel
   names unique and ordered? What is the first channel's visibility? Who may rename or delete a channel other
   than the last? The requirement that a server never contain zero channels is fixed; the mechanism that
   prevents two concurrent deletions from both succeeding is an implementation choice within it, not an open
   policy question (ADR 0014).
10. **Q10 — Private-channel access edges.** An explicit access grant held by an added member is cleared when
    that member leaves the server and rejoins; the member must be added again (ADR 0008). Whether removal
    followed by rejoin clears it the same way, the exact instant it is cleared, and the creator's own
    entitlement after leaving and rejoining are open. A private channel's creator cannot have access revoked
    while the creator counts as a server administrator, because the all-administrator visibility rule wins, and
    a member instance administrator counts (ADR 0012, ADR 0013). For a creator who is not a server
    administrator, revocation and restoration apply. What happens when the creator loses administrator status,
    and whether revocation becomes available at that instant, are open. If the creator leaves the server, server
    administrators control the channel collectively.
11. **Q11 — Role assignment and server administrators.** The first-release ladder is exactly two positions,
    Member (lowest) and Administrator (highest); Administrator counts as a server administrator and Member does
    not (ADR 0008). Both roles' permissions beyond the confirmed rights, ladder management, and overrides are
    open. A member other than the creator reaches Administrator by appointment from a member holding
    Administrator (ADR 0012); whether a further route conveys Administrator is open here, while the appointment
    operation, interface, acceptance, authorization check, audit, and response when the target is not a member
    are area 3 R2's. A server administrator may remove another server administrator when at least one member
    administrator remains, and may demote a member from Administrator to Member, keeping the membership,
    subject to the same invariant (ADR 0015). Must every member hold a position? Whether removal depends on other
    role positions or hierarchy, role removal other than the confirmed demotion, and the demotion interface and
    confirmation are open. What happens when a role is removed for a member other than the sole
    member administrator? An instance administrator who is a member holds the confirmed administrator powers; a
    non-member does not, and the further-permission question in Q6 remains open. An instance administrator can
    always restore at least one server administrator to a server with none (ADR 0009); exercising recovery grants
    no server content access or membership by itself, and the recovery mechanism and its conditions remain open
    (area 3 R2). (Area 3 decides the remaining role questions.)
12. **Q12 — Direct-message rules.** Any two registered accounts may start a 1:1 conversation; no user blocking
    exists in the first release. Is one conversation reused per account pair? May an account message itself? Is
    read state tracked?
13. **Q13 — Edit and deletion authority.** Editing is allowed strictly before creation plus 24 hours; an edit at
    or after that instant is refused. The UI hides the edit affordance at and after 24 hours and API edits error;
    what is the error's transport representation? Previous versions are visible only to server administrators
    for server messages and to instance administrators for DMs; a non-administrator author cannot view their own
    previous versions. Server administrators may delete other members' server messages. Each administrator view
    of a previous version and each such deletion is audited with the actor, the message, the action, and the
    time, and without copying the content (ADR 0011); each record is durable and survives a process restart
    (ADR 0014), is written as part of the audited action, and the action fails if the record cannot be written
    (ADR 0015); audit storage, retention, readers, the full field set, and whether refused attempts are recorded
    are open (area 2 A18; ADR 0014). May other
    administrators delete server messages, may administrators edit, and may instance administrators delete DM
    messages? Does deletion leave a placeholder? (Retention and deletion scope are Q16.)
14. **Q14 — Message content and Markdown.** First-release rendering uses a restricted Markdown subset: ordinary
    formatting (emphasis and strong text), lists, blockquotes, inline and fenced code, and links. Raw HTML is
    escaped and displayed as text, never interpreted as markup and not rejected outright; a link becomes
    navigable only when its scheme is `http`, `https`, or `mailto`, and a disallowed link renders as inert text;
    no remote image is loaded (ADR 0011, ADR 0012, ADR 0015), enforced by a maintained sanitizer or allowlist
    renderer (ADR 0011). The implementer selects and pins the renderer within that policy (ADR 0015). Open:
    message length limits; the exact accepted syntax within the subset; how a disallowed link or image is
    displayed as text; code highlighting; whether rendering happens on the server or the client; the stored form
    of a message body; and whether threads, reactions, or mentions are in the first release.
15. **Q15 — Account lifecycle.** Can an account be deactivated or deleted? What happens to its memberships,
    messages, and direct messages, and can its username be reused?
16. **Q16 — Retention configuration and deletion scope.** Which configuration key and accepted values set the
    fixed history-retention period, from what instant is it measured, and how is the exact period boundary
    treated? Deleting removes active content and history; deleted content may remain in Concord-controlled
    backups, whose default retention is 90 days, the only approved exception; restored data must have deletions
    reapplied before exposure. The deletion ledger is approved to live in a protected store outside the database
    being restored, must be independently protected from the database and its backups, and must survive at least
    as long as any backup that could contain deleted content; a restore fails closed until it is reapplied
    (ADR 0010, ADR 0014). Independent protection means the database, its backup handling, and their compromise
    cannot grant write access to the ledger or discard it, and the protection mechanism is open. Before exposure
    the operator's procedure must establish that the ledger is intact and covers the period the restore needs
    and that the reapply completed, and must not proceed on an unestablished claim (ADR 0014); the verification
    mechanism and its evidence are open. Before exposure the restore must also enforce expired edit-history
    retention, invalidate every session and outstanding invitation in the restored data, and require every
    account to sign in again; a password changed after the backup may revert to its earlier hash, and safe
    handling of that credential rollback remains unresolved (ADR 0015). The ledger's storage technology,
    contents, reapply order and races, and
    retention enforcement remain open, as do the backup period or schedule, the backup type, how expiry is
    enforced, and when backups are discarded. What happens to transactional event-log records, replicas, client
    caches, purge timing, races with edits or history access, and independently saved recipient copies remains
    open. No other exemption is approved; no purge guarantee is claimed.

## Testing

These tests run against an isolated test database or in-memory repository, create their own instance data, and
inject the clock used for invitation expiry. They make no external network calls, use no wall-clock sleeps, and
do not depend on test order. T14 must run against a local, isolated PostgreSQL database; an enforcing in-memory
fake may supplement that test but does not replace it. Tests that need administrator authority may use a member
holding Administrator, which counts as a server administrator (ADR 0008), or a member instance administrator,
which counts by ADR 0010. A non-member instance administrator never counts and is used only for the confirmed
no-content-access and recovery cases. Instance-administrator server status is separate authority beside the
ladder, not the Administrator position, and its further permissions remain open (ADR 0012; Q6, Q11).
Invitations are constructed through test-only fixtures; this does not
decide how they are issued (Q7). Tests that need a setup-complete instance record deployment setup as complete
through a test-only fixture; the command shape remains open (Q6, area 2 A10).

1. **T1 — Duplicate username is refused.** Given an instance with account `alice`, when a second registration
   uses `alice`, then it fails with `UsernameAlreadyTaken` and the account count is unchanged.
2. **T2 — Duplicate display name is allowed.** Given an account with display name `Alice`, when a second
   account registers with the same display name, then it succeeds and both accounts exist.
3. **T3 — Registration needs no invitation.** Given an instance that has completed deployment setup and has no
   invitations, when a visitor registers, then an account is created.
4. **T4 — Server creation authority.** Given administrator account A and non-administrator account N, when N
   creates a server, then it fails with `ServerCreationForbidden` and no server exists; when A creates one, the
   server exists.
5. **T5 — A server holds multiple channels.** Given a server with one channel and a member, when the member
   creates another channel, then both channels exist in that server.
6. **T6 — Only members create channels.** Given a member, a non-member who is not an instance administrator, and a
   non-member instance administrator, when the member creates a channel it succeeds; when each non-member does,
   it fails with `NotAMember` and creates none (ADR 0010).
7. **T7 — An invitation is single-use.** Given an unused invitation, when A accepts it, A joins and it is
   consumed; when B accepts it, it fails with `InvitationAlreadyUsed` and B does not join.
8. **T8 — Invitation is invalid at 24 hours.** Given two invitations both issued at T, when the first is
   accepted at T + 23:59:59, then it creates a membership; when the second is accepted at exactly T + 24:00:00,
   then it fails with `InvitationExpired` and creates no membership.
9. **T9 — Direct messages have two participants.** Given accounts A, B, and C and a conversation between A and
   B, when A writes a message, then B reads it there and C cannot access the conversation.
10. **T10 — Administrator inherits every permission granted to Member.** Given a server's two-position ladder,
    Member (lowest) and Administrator (highest), and two test-defined capabilities, one granted at Member and
    one granted only at Administrator, when a member holding Administrator is checked for the Member
    capability, then it passes, and when a member holding Member is checked for the Administrator-only
    capability, then it fails (ADR 0001, ADR 0008). No real permission name is asserted; the catalogue remains
    open (Q11).
11. **T11 — Identity is instance-qualified.** Given instances A and B each holding an account with local
    identifier 7, when a reference qualified with B is resolved in A, then it does not resolve to A's account 7.
12. **T12 — The author edits and deletes their message.** Given an author and a reader, when the author edits a
    message, then the reader sees the new text; when the author deletes it, then it no longer appears in normal
    reads.
13. **T13 — An account joins multiple servers.** Given an account and two servers, when the account accepts an
    invitation to each, then it is a member of both.
14. **T14 — At most one membership per server.** Given an account that already holds a membership in a server,
    when a second membership for that pair is written through the persistence layer against a local, isolated
    PostgreSQL test database and the resulting uniqueness failure is handled, then a fresh transaction reads
    the committed membership count for that pair as exactly one. An enforcing in-memory fake may supplement
    this test but must not replace it. The error or response for any attempted route remains open (Q7).
15. **T15 — Invitation is invalid after 24 hours.** Given an invitation issued at T, when it is accepted at T +
    24:00:01, then it fails with `InvitationExpired` and creates no membership.
16. **T16 — Creation grants membership, Administrator, and a named channel.** Given an instance administrator,
    when they create a server and choose the first channel's name, then they are a member, hold Administrator,
    and the server contains that channel; Administrator counts as a server administrator (ADR 0008), and
    Administrator's remaining permissions and the channel's visibility remain open (Q9, Q11).
17. **T17 — Last-channel deletion is refused.** Given a server with one channel, when deletion of that channel
    is attempted, then it fails with `LastChannelDeletionForbidden` and the server still contains the channel;
    the mechanism that prevents two concurrent last-channel deletions from both succeeding is an implementation
    choice within the invariant (ADR 0014).
18. **T18 — Any server member may issue an invitation.** Given an ordinary server member, when they issue an
    invitation for the server, then an invitation exists for that server; delivery and revocation remain open
    (Q7).
19. **T19 — Multiple instance administrators.** Given an instance whose deployment setup established its first
    administrator, when a second account is given administrator authority by the test fixture, then both
    accounts can create servers; the operator appointment command's shape and account identification
    remain open (ADR 0015; Q6; area 2 A10).
20. **T20 — A member creates a private channel.** Given a server member, when they create a private channel,
    then the channel exists and is recorded as private; visibility is covered by T22.
21. **T21 — Deployment setup establishes an administrator.** Given a fresh instance, when the operator-run
    deployment setup command completes, then at least one instance administrator exists; the command's name,
    flags, prompts, and credential input remain open (ADR 0012; Q6).
22. **T22 — Private-channel visibility.** Given a private channel, its creator, an added server member, a
    server administrator (a member holding Administrator, which counts by ADR 0008), and an unadded server
    member, when visibility is checked, then the creator, added member, and administrator can see it and the
    unadded member cannot; other role details remain open (Q10, Q11).
23. **T23 — Private-channel membership management.** Given a private channel and two unadded server members,
    when its creator adds one and a server administrator adds the other, then both can see it; when the creator
    removes the first and the server administrator removes the second, then neither can see it.
24. **T24 — Everyone who can see a private channel can send.** Given a private channel, its creator, an added
    server member, a test-designated server administrator, and an unadded server member, when each sends a
    message, then the creator, added member, and administrator succeed and the unadded member is denied.
25. **T25 — Non-private channels are visible to all server members.** Given a non-private channel and a server
    member who is neither its creator nor a server administrator, when visibility is checked, then the member can
    see it.
26. **T26 — A server administrator can revoke a non-administrator creator's access.** Given a private channel
    whose creator is not a server administrator, when a server administrator removes the creator's access, then
    the creator can no longer see, send, or add or remove members, and the server administrator still can. A
    server administrator can restore access (T29). A creator who counts as a server administrator — by the
    Administrator position or as a member instance administrator — cannot have access revoked while that status
    holds, because every server administrator sees every private channel (ADR 0012, ADR 0013; T73).
27. **T27 — Server administrators control collectively if the creator leaves.** Given a private channel whose
    creator is no longer a server member (test fixture), when two server administrators independently add or
    remove members, then both can do so and both see the channel; no automatic transfer to a specific individual
    is required.
28. **T28 — Every server member can send in non-private channels.** Given a non-private channel, a server
    member, and a non-server-member, when each sends a message, then the member succeeds and the non-member is
    denied. A non-member instance administrator is denied too, because instance-administrator authority alone
    grants no server content access (ADR 0010).
29. **T29 — A server administrator restores a non-administrator creator's access.** Given a private channel whose
    creator is not a server administrator and whose access a server administrator revoked, when a server
    administrator restores access, then the creator can see, send, and manage the channel again. For a creator
    who counts as a server administrator, access cannot be revoked, so there is nothing to restore while that
    status holds (ADR 0012, ADR 0013; T73).
30. **T30 — A member holding Administrator appoints another server administrator.** Given a server with a member
    holding Administrator and another server member, when the Administrator holder appoints the member through
    the operation R2 defines in area 3, then the member counts as a server administrator; the operation and its
    interface remain open, and no instance administrator, higher role, or separate approval is required
    (ADR 0012). Administrator always counts as a server administrator and Member does not (ADR 0008). *Blocked
    by area 3 R2 for the operation; the authority is confirmed.*
31. **T31 — The last member administrator cannot leave.** Given a server with exactly one member administrator
    and no other administrator, when that administrator attempts to leave, then it fails with
    `ServerRequiresAdministrator` and they remain a member and administrator. A non-member instance administrator
    elsewhere never counts toward this requirement (ADR 0010).
32. **T32 — The last member administrator cannot be removed from the server.** Given a server with exactly one
    member administrator and no other administrator, when removal from the server is attempted, then it fails
    with `ServerRequiresAdministrator` and they remain a member and administrator.
33. **T33 — The last member administrator cannot lose the role or be demoted.** Given a server with exactly one
    member administrator and no other administrator, when role removal or demotion is attempted, then both fail
    with `ServerRequiresAdministrator` and they remain a member and administrator. A non-member instance
    administrator never satisfies the requirement (ADR 0010).
34. **T34 — Replacing the sole administrator permits departure.** Given a server with one administrator and
    another server member, when the Administrator holder appoints the member through the operation R2 defines in
    area 3 and then leaves, then the leave succeeds and the appointed member remains an administrator.
    *Blocked by area 3 R2 for the appointment operation; the departure outcome is confirmed.*
35. **T35 — A server administrator can remove a member without a reason.** Given a server with a server
    administrator and an ordinary server member, when the administrator removes the ordinary member without
    providing a reason, then the member no longer belongs to the server.
36. **T36 — A non-administrator cannot remove a member.** Given two ordinary server members, when one attempts
    to remove the other, then it fails with `MemberRemovalForbidden` and both remain members.
37. **T37 — A server administrator can remove another administrator.** Given a server with two server
    administrators, when one removes the other from the server, then the removed administrator no longer belongs
    to the server and the acting administrator remains.
38. **T38 — Leaving retains messages.** Given a server member with messages in a channel, when the member leaves
    the server, then their messages remain in the channel.
39. **T39 — Removal retains messages.** Given a server administrator, a member with messages in a channel, when
    the administrator removes the member, then their messages remain in the channel.
40. **T40 — Rejoining requires a new invitation and Member.** Given a former server member, when they attempt to
    rejoin without an invitation, then they are denied; when they accept a new invitation, then they are a
    member holding Member.
41. **T41 — Direct messages are unaffected by server membership.** Given two accounts with a direct-message
    conversation, when one leaves or is removed from a server, then the conversation and its messages remain
    accessible to both.
42. **T42 — Any two registered users can start a direct message.** Given two registered accounts with no shared
    server, when one starts a 1:1 conversation, then the conversation exists and both are participants; no
    blocking prevents it, and reuse, self-messaging, and read state remain open (Q12).
43. **T43 — Messages accept Markdown.** Given a conversation, when an account sends a message containing
    Markdown, then the message body retains that content; rendering uses the restricted subset of formatting,
    lists, blockquotes, inline and fenced code, and links, escapes raw HTML and displays it as text, makes only
    `http`, `https`, and `mailto` links navigable, renders a disallowed link inert, loads no
    remote image, and uses a maintained sanitizer or allowlist renderer (ADR 0011,
    ADR 0012, ADR 0015; T70, T71, T74), while the exact accepted syntax, disallowed-link and image display,
    rendering location, and stored form remain open (Q14).
44. **T44 — Editing retains the previous version.** Given an authored message, when the author edits it, then
    the previous version is retained (ADR 0002). Previous versions are visible only to server administrators for
    server messages and to instance administrators for direct messages, and a non-administrator author cannot
    view their own previous versions (T46, T47); retention duration remains open (Q13).
45. **T45 — Edits are refused at and after 24 hours.** Given an authored message, when it is edited at
    T+23:59:59, then the edit succeeds; when it is edited at exactly T+24:00:00 or at T+24:00:01, then it fails
    with `EditWindowExpired`.
46. **T46 — Only server administrators see prior versions of server messages.** Given an edited channel
    message, when a server administrator views its history, then the previous version is visible; when a
    non-administrator author or an ordinary member attempts to view it, then it is not visible. Retention
    duration remains open (Q13).
47. **T47 — Only instance administrators see prior versions of DM messages.** Given an edited direct message,
    when an instance administrator views its history, then the previous version is visible; when a server
    administrator who is not an instance administrator, a non-administrator author, or an ordinary member
    attempts to view it, then it is not visible. Retention duration remains open (Q13).
48. **T48 — No user blocking exists.** Given two registered users, when one attempts to prevent the other from
    starting a direct message, then no blocking facility exists and the conversation can be started.
49. **T49 — UI hides edit at and after 24 hours.** Given a message, when it is rendered before T+24:00:00 then
    the edit affordance is shown; at exactly T+24:00:00 and after, it is not shown. (Component test with an
    injected clock.)
50. **T50 — API rejects edits at and after 24 hours.** Given a message, when an edit request is made at
    T+23:59:59 then it succeeds; at exactly T+24:00:00 and after, it fails with `EditWindowExpired`; the transport
    error representation remains open.
51. **T51 — Instance administrators view current DM contents.** Given a direct-message conversation, when an
    instance administrator requests its current contents, then the messages are visible and an audit record is
    written without copying them (T66); other administrator powers remain open (Q6).
52. **T52 — Previous versions follow the retention period.** Given the default retention, a previous version
    younger than 90 days is available to a designated administrator and one older than 90 days is not; with a
    different configured period, availability follows it. The configuration key, allowed values, measurement
    start, and exact boundary remain open (Q16).
53. **T53 — Deletion removes current content and history from every read path.** Given an edited message, when
    its author deletes it, then neither the current content nor any previous version is available from the
    active store to the author, an ordinary member, a server administrator, or an instance administrator;
    backups remain the only approved exception, and no cache, replica, or event-log guarantee is approved
    (Q16).
54. **T54 — A server administrator deletes another member's message.** Given a server administrator and another
    member's channel message, when the administrator deletes it, then the current content and its history are
    unavailable in the active store and an audit record is written without copying content (T68); other
    administrator deletion and edit powers remain open (Q13).
55. **T55 — Restored backups reapply deletions before exposure.** Given a Concord-controlled backup containing a
    deleted message and its previous versions, when the backup is restored, then service users cannot access that
    content until message deletions are reapplied, and they cannot access it after reapplication either. The
    deletion ledger must be available from a protected store outside the restored database and must have
    survived at least as long as the backup. The ledger must be independently protected, so restoring the
    database or handling its backups cannot grant write access to it or discard it, and exposure must wait until
    the operator's procedure establishes that the ledger is intact and covers the needed period and that the
    reapply completed, proceeding on no unestablished claim; an unavailable, incomplete, unverifiable, or
    unestablished ledger refuses exposure (ADR 0010, ADR 0014). The ledger's contents, reapply order, protection
    mechanism, verification scheme, and evidence format remain open (Q16; ADR 0014).
56. **T56 — Default backup retention is 90 days.** Given the default configuration, when the backup retention
    period is read, then it is 90 days; operator configurability, backup schedule and type, expiry enforcement,
    and restoration mechanics remain open (Q16). (Configuration test.)
57. **T57 — Registration is refused before deployment setup completes.** Given a fresh instance whose deployment
    setup has not completed, when a visitor registers, then it is refused and no account is created; when setup
    is recorded as complete, a registration then creates an account. The setup is an operator-run CLI action
    whose command shape remains open (ADR 0012; Q6).
58. **T58 — The first registrant is never promoted.** Given a setup-complete instance with its administrator,
    when the first ordinary account registers, then it holds no instance-administrator authority and cannot
    create a server; a second registration is treated identically (ADR 0003).
59. **T59 — The ladder has exactly Member and Administrator.** Given a server, when its ladder is inspected,
    then it has exactly two positions, Member (lowest) and Administrator (highest); Administrator counts as a
    server administrator and Member does not (ADR 0008).
60. **T60 — Instance-administrator server status follows membership.** Given an instance administrator who is a
    member of a server and holds no per-server appointment, when administrator status is checked, then they
    count as a server administrator there with the confirmed powers (ADR 0010). Given another instance
    administrator who is not a member, when the same check or any server content action is attempted, then they
    do not count and are refused with `NotAMember`; recovery remains a separate capability that grants neither
    membership nor content access. The status is separate authority beside the ladder, independent of the
    Administrator position (ADR 0012); whether further permissions exist remains open (Q6, Q11).
    *Determinable.*
61. **T61 — Leaving and rejoining clears a private-channel grant.** Given a private channel and an added member
    with an explicit access grant, when the member leaves the server and rejoins with a new invitation, then the
    grant is cleared and the member cannot see or send until the creator while they have access, or a server
    administrator, adds them again (ADR 0008). Whether removal followed by rejoin clears it, and the exact
    instant it is cleared, remain open.
62. **T62 — An instance administrator can recover a server with no administrators.** Given a server with no
    server administrators (test fixture), when an instance administrator—including one who is not a
    member—invokes the recovery operation the specification defines, then at least one server administrator is
    restored and the confirmed administrator powers can be exercised there again (ADR 0009, ADR 0010).
    Exercising recovery does not by itself make the acting account a member or grant it server content access,
    and the recovered server must end with at least one administrator who is a member, with the action audited
    without copying content (T69). The recovery mechanism, which account receives the restored authority, and
    what recovery leaves behind remain open (Q6; area 3 R2).
    *Blocked by Q6 and area 3 R2 for the operation; the outcome is confirmed.*
63. **T63 — Recovery does not relax the member-administrator invariant.** Given a server with exactly one member
    administrator, when leaving, removal from the server, role removal, or demotion would leave zero member
    administrators, then it is refused with `ServerRequiresAdministrator` even though recovery exists (ADR 0002,
    ADR 0009, ADR 0010). A non-member instance administrator never satisfies the invariant, so no counting
    branch is open.
64. **T64 — An invitation code never appears in a log or a referrer.** Given an invitation whose code the test
    knows, when it is issued, accepted, refused, and presented after expiry, and when it is delivered as a link
    if links are offered at all, then no application log, access log, error body, crash report, metric label, or
    audit record contains the code or a reversible form of it, and no cross-origin request made by the invitation
    page carries it in a `Referer` header. Invitations are constructed through test-only fixtures (Q7). *Blocked
    by Q7* only for whether links are offered and for the mechanism that keeps logs and referrers clear; the
    property is confirmed (ADR 0011).
65. **T65 — Invitation acceptance uses a separate rate-limit domain.** Given test-supplied registration, sign-in,
    and invitation-acceptance limits, when the invitation-acceptance limit is exhausted, then acceptance is
    refused while registration and an existing account's sign-in still succeed; when either of those limits is
    exhausted, invitation acceptance still succeeds within its own budget. The counted source is established
    through the deployment's configured trusted proxy chain (T76; ADR 0014). *Blocked by Q7, area 2 A8, and
    area 6* for the keying beyond the client source, header names, trusted-hop rule, configuration keys, windows,
    and refusal response, while the safe default thresholds are the implementer's within the fixed properties
    (ADR 0015); the separate-domain structure and the source rule are confirmed (ADR 0011, ADR 0014).
66. **T66 — Instance-administrator access to DM contents is audited.** Given a direct-message conversation, when
    an instance administrator views its current contents, then an audit record names the acting account, the
    conversation, the action, and the time, and contains no message content, credential, or session value.
    *Determinable* at the record-content level; audit storage, retention, readers, and the full field set remain
    open (area 2 A18).
67. **T67 — Administrator access to previous versions is audited.** Given an edited server message and an edited
    direct message, when a server administrator views the server message's previous version and an instance
    administrator views the direct message's previous version, then each produces an audit record naming the
    actor, the message, the action, and the time, without copying the previous version. *Determinable* at the
    record-content level; storage, retention, readers, and the full field set remain open (area 2 A18).
68. **T68 — Deletion of another member's server message is audited.** Given a server administrator and another
    member's channel message, when the administrator deletes it, then the deletion succeeds and an audit record
    names the actor, the message, the action, and the time, and contains no message content. *Determinable* at
    the record-content level; storage, retention, readers, and the full field set remain open (area 2 A18).
69. **T69 — Server recovery is audited.** Given a server with no administrators, when an instance administrator
    restores at least one server administrator, then an audit record names the actor, the server, the action,
    and the time, and contains no channel or message content. *Determinable* at the record-content level; the
    recovery mechanism, storage, retention, readers, and the full field set remain open (Q6; area 3 R2;
    area 2 A18).
70. **T70 — Raw HTML is escaped and displayed as text.** Given raw HTML, including a script element and an element
    carrying an event-handler attribute, in a channel message, a direct message, and a previous version, when
    each body is rendered, then no element or script authored in the body is interpreted as markup, and the body
    appears as escaped text rather than being rejected (ADR 0012). *Determinable*; the rendering location is
    open.
71. **T71 — Only `http`, `https`, and `mailto` links become navigable.** Given a message body containing links
    whose schemes include `http`, `https`, `mailto`, and a disallowed scheme such as `javascript:`, `data:`, or
    `vbscript:`, when the body is rendered, then only the approved three schemes produce a navigable link and
    the output contains no navigable link to a disallowed scheme; how a disallowed link is displayed remains open
    (Q14). *Determinable* for the allowlist; the disallowed-link display is open.
72. **T72 — Users are told instance administrators can access direct messages.** Given an account that has not
    yet relied on direct messages for privacy, when its first direct-message surface is reached, then a notice
    stating that instance administrators can access direct messages is available before it sends or receives a
    direct message; where, when, and in what words the notice appears remain open (Q6). *Determinable* at the
    property level.
73. **T73 — A creator who counts as a server administrator cannot have private-channel access revoked.** Given a
    private channel whose creator holds Administrator, and another private channel whose creator is a member
    instance administrator, when a server administrator attempts to revoke either creator's access, then the
    attempt is refused or has no effect and each creator can still see and manage the channel (ADR 0012,
    ADR 0013). What happens when the creator loses administrator status remains open (Q10).
74. **T74 — Markdown image syntax loads no remote image.** Given a message body containing Markdown image syntax
    pointing at a remote URL, when the body is rendered, then no request is made to that URL and no remote image
    is loaded; whether the syntax renders as its alt text, a plain link, or nothing remains open (Q14; ADR 0012).
    *Determinable*; the rendering location is open.
75. **T75 — An invitation code is stored only as a digest.** Given an invitation constructed through a test-only
    fixture whose plaintext code the test knows, when the stored invitation record is read, then it does not
    contain the code or a reversible form of it, and acceptance with the presented code succeeds while
    acceptance with a different code fails. The implementer chooses the code's exact encoding within those
    properties (ADR 0015); the numerical entropy floor, length, digest algorithm, salting or peppering, and lookup
    form remain open (ADR 0014; Q7). *Determinable* for digest storage; the
    digest design is open.
76. **T76 — The rate-limit source is established through the trusted proxy chain.** Given a deployment configured
    with a trusted proxy, when two requests arrive through it carrying forwarding data for different client
    sources, then each is counted against its own client source; when a request carries forwarding data that
    cannot be attributed to a configured trusted proxy, then that data does not establish the key, so an
    untrusted requester cannot mint a fresh key per attempt. The header names, trusted-hop rule, configuration
    keys, windows, keying beyond the client source, and enforcement location remain open, while the safe default
    thresholds are the implementer's within the fixed properties (ADR 0015; Q7; area 2 A8; area 6). The trusted
    proxy chain is simulated with test configuration and no real network is used.
    *Determinable* for the trust boundary; the settings and configuration are open.
77. **T77 — Audit records survive a process restart.** Given each action the document requires to be audited — an
    instance administrator viewing DM contents, an administrator viewing a previous version, a server
    administrator deleting another member's server message, and server recovery — when the action completes and
    the process is restarted against the same isolated test store, then each audit record is still readable and
    was not held only in memory or emitted only as a best-effort log line. The record is written as part of the
    action, and an action whose record cannot be written fails and changes no state (ADR 0015). Storage
    technology, retention, readers, the full field set, and refused-attempt recording remain open
    (ADR 0014; area 2 A18). *Determinable* for durability and the failed-write rule; the storage is open.
78. **T78 — Restore completes its corrections before exposure.** Given a backup containing an expired previous
    version, a session, and an outstanding invitation, when it is restored and the quarantine gate is evaluated,
    then none of that history is visible, every restored session and invitation is invalid, every account must
    sign in again, and exposure is refused until the deletion and retention corrections are verified (ADR 0015).
    A password changed after the backup may have reverted to its earlier hash; no approved recovery path exists
    for that, so the test records the limitation rather than asserting a remedy (ADR 0015). *Determinable* for
    the corrections; the invalidation and retention mechanisms and the credential rollback's handling are open.
79. **T79 — Concurrent invitation acceptance admits one membership.** Given one unused invitation and two
    accounts accepting it concurrently against a local, isolated PostgreSQL database, when both attempts run,
    then exactly one membership is created, the other attempt is refused and changes no state, and a fresh
    transaction reads exactly one membership for that server. The refusal's identifier, the code's consumption
    rule, and the response remain Q7's; the single-use rule is confirmed (ADR 0002; ADR 0014). *Determinable* for
    the single membership and unchanged state; the response is open.
80. **T80 — A server administrator demotes an administrator to Member.** Given a server with two member
    administrators, when one demotes the other through the operation area 3 R2 defines, then the target keeps
    the membership, holds Member rather than Administrator, and no longer counts as a server administrator; the
    acting administrator remains. Given a server whose only member administrator would be demoted, the attempt
    fails with `ServerRequiresAdministrator` and the position is unchanged. *Blocked by area 3 R2 for the
    operation;* the authority, result, and invariant bound are confirmed by ADR 0015.

## Acceptance criteria

- [ ] Registration is refused until deployment setup completes and open afterwards; the first registrant is
  never promoted to instance administrator.
- [ ] Registration with a username already held on the instance fails and creates no account.
- [ ] Two accounts on one instance can hold the same display name.
- [ ] An account can belong to multiple servers and holds at most one membership per server.
- [ ] An instance administrator who creates a server automatically becomes a member, holds Administrator, and
  names the first channel.
- [ ] Every server's ladder has exactly two positions, Member (lowest) and Administrator (highest);
  Administrator counts as a server administrator and Member does not (ADR 0008).
- [ ] An instance administrator who is a current member of a server is a server administrator there, with the
  confirmed administrator powers, automatically and without a per-server appointment; a non-member instance
  administrator is not and gains no server content access (ADR 0010). The status is separate authority beside
  the ladder, independent of the Administrator position (ADR 0012); whether further permissions exist remains
  open (Q6, Q11).
- [ ] An instance administrator can restore at least one server administrator to a server with none, from
  inside the product, without an existing server administrator or a per-server appointment; recovery does not by
  itself grant server content access or membership, and it does not relax the member-administrator invariant
  (ADR 0009, ADR 0010). A recovery action is audited with the actor, the server, the action, and the time,
  without copying content (ADR 0011).
- [ ] An instance can have multiple administrators, with the first created during deployment setup by an
  operator-run command-line action; further appointment and removal are operator-run command-line actions
  subject to the member-administrator invariant (ADR 0012; ADR 0015). The command's shape and account
  identification remain open (Q6; area 2 A10).
- [ ] Any server member can issue an invitation in the first release.
- [ ] An invitation code is an unguessable single-use bearer secret generated from a cryptographically secure
  random source at high entropy, admitting at most one membership, and is stored only as a digest, never
  verbatim, so the stored form cannot be presented as an invitation (ADR 0011, ADR 0014).
- [ ] A server member can create a private channel.
- [ ] Non-private channels are visible to all server members, and every server member can send messages there
  in the first release.
- [ ] A private channel is visible to its creator unless a server administrator revokes that access, to
  explicitly added server members, and to all server administrators; a creator who counts as a server
  administrator cannot have access revoked while that status holds, and a member instance administrator counts
  (ADR 0012, ADR 0013).
- [ ] An explicit private-channel access grant is cleared when the added member leaves the server and rejoins;
  the member must be added again (ADR 0008). Whether removal followed by rejoin clears it, and the exact
  instant, remain open.
- [ ] For a creator who is not a server administrator, a server administrator can revoke and restore that
  creator's access; while the creator counts as a server administrator, the revoke power does not apply (ADR
  0012, ADR 0013). What happens when the creator loses administrator status remains open (Q10).
- [ ] A server administrator can restore a revoked non-administrator creator's access, and the creator then
  regains management.
- [ ] Any member holding Administrator can appoint another server member as a server administrator, without an
  instance administrator, higher role, or separate approval, and a server administrator can demote a member from
  Administrator to Member while keeping the membership (ADR 0012; ADR 0015); the operations and interfaces
  remain open (area 3 R2).
- [ ] A demotion that would leave no member administrator is refused with `ServerRequiresAdministrator` and the
  position is unchanged.
- [ ] Only server administrators can remove server members, subject to the member-administrator invariant; a
  member instance administrator holds the authority and a non-member instance administrator does not (ADR 0010).
- [ ] A server administrator can remove an ordinary member without providing a reason; a non-member instance
  administrator cannot (ADR 0010).
- [ ] A server administrator can remove another server administrator when at least one member administrator
  remains; a non-member instance administrator never counts (ADR 0010).
- [ ] Any two registered users can start a 1:1 direct-message conversation without sharing a server.
- [ ] Messages can use Markdown or plain text. First-release rendering uses the restricted subset of formatting,
  lists, blockquotes, inline and fenced code, and links; raw HTML is escaped and displayed as text; only `http`,
  `https`, and `mailto` links become navigable and a disallowed link is inert; no remote image is loaded; a
  maintained sanitizer or allowlist renderer selected and pinned by the implementer enforces the policy (ADR 0011,
  ADR 0012, ADR 0015); the exact syntax, disallowed-link and image display, rendering location, and stored form
  remain open (Q14).
- [ ] Editing a message retains its previous version.
- [ ] An edit strictly before 24 hours succeeds; an edit at or after 24 hours is refused.
- [ ] At and after 24 hours the UI offers no edit affordance and API edits fail; the transport error
  representation remains open.
- [ ] Previous versions are visible only to server administrators for server messages and to instance
  administrators for direct messages; a non-administrator author cannot view their own previous versions.
- [ ] Instance administrators can view the current contents of direct messages, and each such view is audited
  with the actor, the conversation, the action, and the time, without copying the messages (ADR 0011).
- [ ] Users are told that instance administrators can access their direct messages; where, when, and in what
  words the notice appears remain open (Q6).
- [ ] Previous versions are retained for a configurable fixed period, 90 days by default, and are then no
  longer available.
- [ ] Deleting a message removes its current content and all previous versions from the active store for every
  actor's read path; backups remain the only approved exception, and no cache, replica, or event-log guarantee
  is approved.
- [ ] Deleted content may remain in Concord-controlled backups, whose default retention is 90 days, as the only
  approved exception.
- [ ] Restored backups do not expose deleted content before message deletions are reapplied; the ledger is kept
  in a protected store outside the restored database, is independently protected from the database and its
  backups, and survives at least as long as any backup that could contain deleted content; before exposure the
  operator's procedure must establish that the ledger is intact and covers the needed period and that the
  reapply completed; an unavailable, incomplete, unverifiable, or unestablished ledger refuses exposure
  (ADR 0010, ADR 0014). Before exposure the restore also enforces expired edit-history retention, invalidates
  every session and outstanding invitation in the restored data, and requires every account to sign in again
  (ADR 0015); a password changed after the backup may revert to its earlier hash, and safe handling of that
  credential rollback remains unresolved (ADR 0015).
- [ ] A server administrator can delete another member's server message, and the deletion is audited with the
  actor, the message, the action, and the time, without copying content (ADR 0011).
- [ ] Administrator access to DM contents and previous versions, deletion of another member's server message,
  and server recovery are audited with the actor, the affected resource, the action, and the time; each record
  is durable across a process restart and is not held only in memory or a best-effort log line, the record is
  written as part of the audited action and the action fails if the record cannot be written, and the records
  do not copy content or carry a credential or session value (ADR 0011, ADR 0014, ADR 0015); audit storage,
  retention, readers, the full field set, and refused-attempt recording remain open
  (area 2 A18; ADR 0014).
- [ ] No user blocking exists in the first release.
- [ ] Existing messages remain after a member leaves or is removed from a server.
- [ ] Rejoining requires a new invitation and starts with Member.
- [ ] Direct messages are unaffected by server membership changes.
- [ ] A revoked or ended session's every open WebSocket connection is closed without waiting for the next
  revalidation, while a lost resource authorization only stops delivery for that resource and leaves the
  connection and its unrelated streams open (ADR 0010, ADR 0014); the propagation mechanism, close code, and
  reporting remain open (area 4).
- [ ] A non-administrator's attempt to remove a member is refused.
- [ ] A server never exists with zero member administrators, and no non-member instance administrator satisfies
  that requirement.
- [ ] Leaving, removal from the server, role removal, or demotion is refused when it would leave zero member
  administrators, until another member administrator is appointed (ADR 0010).
- [ ] After another member administrator is appointed, the former sole administrator can leave.
- [ ] A revoked private-channel creator loses the ability to manage the channel while access is revoked.
- [ ] When the creator leaves, server administrators control the channel collectively, with no automatic
  transfer to a specific individual required.
- [ ] Everyone who can see a private channel can send messages there: the creator unless access was revoked,
  explicitly added server members, and all server administrators.
- [ ] The channel creator (while they have access) and server administrators can add and remove private-channel
  members.
- [ ] An account without instance-administrator authority cannot create a server; an administrator can.
- [ ] A server contains at least one channel from creation and may contain more, with no minimum of two;
  deleting its last channel is refused. Every member can create a channel, and a non-member—including a
  non-member instance administrator—cannot (ADR 0010).
- [ ] One invitation produces at most one membership, including under concurrent acceptance; a second acceptance
  of that invitation is refused and changes no state.
- [ ] An invitation is accepted before 24 hours from issuance and refused at or after 24 hours.
- [ ] Invitation acceptance attempts are rate limited in a configurable domain separate from registration and
  sign-in, with the counted source established through the deployment's configured trusted proxy chain so an
  untrusted request cannot choose the key; the implementer chooses safe default thresholds subject to operator
  override, while configuration keys, windows, keying beyond the client source, header names, the trusted-hop
  rule, and the refusal response remain open (Q7; area 2 A8; area 6; ADR 0014; ADR 0015).
- [ ] An invitation code never appears in a log Concord writes, including application logs, access logs, error
  bodies, crash reports, metric labels, and audit records; a link may carry it only if the invitation page keeps
  it out of `Referer` headers and the server keeps it out of logged request lines, query strings, and paths
  (ADR 0011). Whether links are offered and the mechanism remain open (Q7).
- [ ] A 1:1 direct-message conversation has exactly two participants and no third account can access it.
- [ ] A member at a higher ladder position holds every permission granted at a lower position.
- [ ] An instance-qualified reference never resolves to a local entity with the same identifier.
- [ ] An author can edit and delete their own message; edits are visible, deletions absent from reads.

## Dev plan

Stages 1–6 cover the domain layer only. They remain provisional until the open questions above are resolved.
Integration with storage, authentication, roles, API, and real-time delivery follows areas 2–5 and is
provisional; it is not committed by this plan. Implementation starts only when the user asks for it.

1. Define the domain entities and instance-qualified identity: instance, account, server, membership,
   invitation, channel, role ladder, direct-message conversation, and message.
2. Enforce registration and username uniqueness, allow an account to join multiple servers with at most one
   membership per server, and prevent any operation—leaving, removal, role removal, or demotion—that would leave
   a server with no member administrator, until another member administrator is appointed. A non-member instance
   administrator never satisfies the invariant (ADR 0010), so the refusal tests are not gated on a counting
   branch. Allow only server administrators to remove members without requiring a reason, including another
   administrator when at least one member administrator remains, with leaving kept separate from removal;
   implement the confirmed demotion from Administrator to Member, keeping membership, while other role-hierarchy
   and role-removal questions remain open (ADR 0015). Add the ADR 0009 recovery guarantee: an instance
   administrator, including a non-member, can restore at least one server administrator to a server with none,
   without relaxing the refusal rule and without gaining membership or content access by doing so (ADR 0010).
   Record each recovery action for audit with the actor, the server, the action, and the time, without copying
   content (ADR 0011).
   Retain existing messages when a member leaves or is removed, require a new invitation and Member to rejoin, and
   leave direct messages unaffected by server membership changes.
3. Enforce administrator-only server creation with multiple instance administrators and an operator-run CLI
   deployment setup that creates the first (command shape open, Q6; area 2 A10), with registration refused until
   setup completes and no first registrant promoted. Enforce automatic creator membership, Administrator, a
   creator-chosen first channel name, and at least one channel at creation. Enforce the two-position ladder,
   Member and Administrator, with Administrator counting as a server administrator and Member not (ADR 0008); an
   instance administrator who is a member counts there with the confirmed powers as separate authority beside
   the ladder, while a non-member does not and has no server content access (ADR 0010, ADR 0012). Further
   instance-administrator permissions remain open. Refuse deletion of the last channel and keep the
   at-least-one-channel invariant.
   Keep every member's first-release channel-creation right. Enforce non-private channel visibility and posting
   for all server members, private-channel visibility and posting for the creator (revocable by a server
   administrator only while the creator is not a server administrator), explicitly added members, and server
   administrators, add/remove authority for the creator
   while they have access and for server administrators regardless, collective server-administrator control after
   creator departure, loss of creator management while access is revoked with restoration by a server
   administrator, and clearing an explicit private-channel access grant when an added member leaves and rejoins
   (ADR 0008, ADR 0012, ADR 0013). What happens when a creator loses administrator status stays open, as does
   concurrent last-channel deletion (Q9, Q10). Other role details and the appointment operation remain open
   (Q10; area 3 R2).
4. Enforce single-use invitations that are valid before issuance plus 24 hours and invalid at exactly that
   instant and after, using an injected clock, and any server member's ability to issue them. Generate each code
   from a cryptographically secure random source at high entropy as an unguessable bearer secret and store only a
   digest, never the code (the implementer chooses the exact encoding within those properties, ADR 0015;
   numerical entropy floor, length, digest algorithm, salting or peppering, and lookup form open, Q7; ADR 0014);
   keep the code out of every log Concord writes and, where links are offered, out of `Referer` headers as well
   (ADR 0011); and limit acceptance attempts in a configurable domain separate from registration and sign-in,
   with the counted source established through the deployment's configured trusted proxy chain (header names,
   trusted-hop rule, configuration keys, windows, keying beyond the client source, and refusal response open,
   while the safe default thresholds are the implementer's within the fixed properties, ADR 0015; Q7; area 2 A8;
   area 6; ADR 0014).
5. Enforce author edit and delete strictly before 24 hours, with the UI hiding edit and the API rejecting at and
   after; retain previous versions for the configurable period (90 days by default), visible only to the
   designated administrators with a non-administrator author denied; remove current content and history from the
   active store on deletion; allow deleted content to remain in backups with a default retention of 90 days and
   require restored data to reapply deletions before exposure, with the ledger kept in a protected store outside
   the restored database, independently protected from the database and its backups, and exposure failing closed
   until the ledger's integrity and coverage and the reapply's completion are established (ADR 0010, ADR 0014);
   allow server administrators to delete other members' server messages; audit administrator views of previous
   versions and deletion of another member's server message without copying content (ADR 0011), as durable
   records that survive a restart (ADR 0014); disclose to users that instance administrators can access direct
   messages (ADR 0011); support Markdown or plain-text bodies with first-release rendering that uses a restricted
   subset, escapes and displays raw HTML as text, allows only `http`, `https`, and `mailto` links, loads no remote
   image, and uses a maintained sanitizer or allowlist renderer the implementer selects and pins within that
   policy (subset, disallowed-link display, image-syntax display, and rendering location open, Q14; ADR 0012;
   ADR 0015); and support no user blocking and 1:1 direct messages between any two registered users. Retention
   configuration, the ledger's contents, reapply mechanism, protection mechanism, and verification, backup
   configuration/type/expiry enforcement, replica/cache/event-log scope, further instance-administrator
   permissions, admin edit, DM administrator deletion, the Markdown subset, and reuse remain open.
6. Enforce role inheritance across the two first-release positions, Member and Administrator, with Administrator
   counting as a server administrator and Member not (ADR 0008); enforce server-administrator appointment by any
   member holding Administrator (ADR 0012) once area 3 R2 settles the operation.
