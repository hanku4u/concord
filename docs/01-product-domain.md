---
status: proposed
description: Defines Concord's first-release domain — instance, account, server, membership, channel, direct message, message, and ordered role — with decisions, journeys, open questions, and tests.
---

# 01 Product and domain model

## Purpose

This document defines the vocabulary and first-release behaviour of Concord's product domain: the entities, the
journeys the approved decisions produce, the domain errors, and what remains open. Decisions are recorded in
ADR 0016 and cited here by ID; this document does not restate them and contradicts none. Nothing here authorizes
implementation (DOC-1). Transport, storage schema, authentication mechanics, the permission catalogue, and
real-time delivery mechanics belong to the later specifications listed under "Out of scope".

## Confirmed decisions

Governing decisions (ADR 0016):

- **Instance and identity:** ARCH-5 (one deployment, one instance), ID-1 (instance-aware identity), ID-2 (unique
  username, non-unique display name), ID-3 (open registration), ID-4 (many servers, one membership each).
- **Registration and sign-in:** AUTH-1 (local username and password), AUTH-13 (setup before registration; no
  promotion), AUTH-14 (separate rate-limit domains).
- **Instance administrators:** ADM-6 (separate, membership-conditioned authority), ADM-7 (only they create
  servers), ADM-8 (operator-command appointment and removal), ADM-11 (recovery).
- **Server roles and administration:** ADM-1 to ADM-3 (two-position ladder), ADM-4 (administrator powers), ADM-5
  (how positions are reached), ADM-9 (member-administrator invariant), ADM-10 (appointment and demotion), ADM-12
  (removal), ADM-13 (losing status filters events).
- **Servers, channels, invitations:** SRV-1 to SRV-11 (servers, channels, private channels, grants, membership,
  invitations), SRV-12 (CSPRNG code stored as digest), SRV-13 (code never logged; link conditions).
- **Messages:** MSG-1 (24-hour edit window), MSG-2 (previous-version visibility), MSG-6 (administrator deletion),
  MSG-10 (rendering policy).
- **Message retention and deletion:** MSG-3 (history retention, 90 days default), MSG-4 (deletion scope), MSG-5
  (backup exception, 90 days default), MSG-7 (deletion ledger), MSG-8 (restore pre-exposure steps), MSG-9
  (post-backup password rollback unresolved).
- **Direct messages:** DM-1 (any two accounts; no blocking), DM-2 (administrator view and disclosure).
- **Administrator audit:** AUD-1 (audited actions), AUD-2 (record fields; no content or secrets), AUD-3
  (durable), AUD-4 (written with the action; failure fails the action).
- **Real-time delivery:** RT-1 to RT-7 and WS-8, WS-9 (owned by area 4; summarized in "Message").

Delegated choices that touch this domain are listed under "Open questions", part 2.

## Domain model

### Instance

An instance is one independently operated Concord deployment (ARCH-5). In the first release one backend process
and one PostgreSQL database serve exactly one instance (ARCH-2, ARCH-3). The instance is the boundary for
accounts, usernames, servers, channels, direct messages, invitations, and the event log. A later federation layer
connects instances; the first release exchanges no data between them (ARCH-7).

An instance has an identity that qualifies every entity it owns; how it is established, its format, and any
display name are open (Q1).

An instance may have several instance administrators. Setup creates the first (AUTH-13); appointment and removal
are operator commands (ADM-8), with removal refused under ADM-9. Command shapes are open (Q6a, Q6b).

### Account, username, and display name

An account is a person's identity on an instance. Registration, once setup has completed, creates one;
first-release sign-in authenticates it with a username and password (AUTH-1, AUTH-13). An account may belong to
several servers (ID-4), author messages where it has access, and take part in 1:1 direct messages. Account
deactivation and deletion are open (Q15).

A username is the account's sign-in handle, unique within its instance (ID-2). Registration with a username
already held on the instance fails with `UsernameAlreadyTaken`. Username rules are open (Q2).

A display name is the non-unique label other users see; two accounts may share one. Its rules are open (Q3).

### Instance-aware identity

Every reference to an account, server, channel, message, or direct-message conversation is qualified by the
instance that owns it (ID-1). In the first release every such entity is local, so a local identifier is unique
only within its instance: identifier 7 on instance A and identifier 7 on instance B denote different entities.
The representation is Q4a; remote identities are Q4b. No federation protocol or remote-identity handling is
defined here.

### Server

A server is a private container with a member roster, at least one channel, and one ordered role ladder (SRV-1,
SRV-2, ADM-1). Only an instance administrator can create one (ADM-7); any other account's attempt fails with
`ServerCreationForbidden`. The creator becomes a member holding Administrator and names the first channel
(SRV-1, SRV-2). Only members can read or operate a server; a non-member instance administrator is refused like
any other non-member (ADM-6), apart from recovery (ADM-11). A server always retains at least one member
administrator (ADM-9). Server naming, creation limits, rename, and deletion are open (Q5); the first channel's
visibility is Q9b.

### Membership and invitation

Membership relates one account to one server (ID-4). It grants access to the server, its non-private channels,
the private channels the member may see (SRV-5), and in the first release the right to create channels (SRV-3).
It is obtained only by accepting an invitation, apart from the creator's automatic membership (SRV-10);
registration never creates one.

- **Leaving and removal.** A member may leave; only server administrators may remove members, without a reason
  (ADM-12). Both, and demotion (ADM-10), are refused with `ServerRequiresAdministrator` when they would leave no
  member administrator (ADM-9). A non-administrator's removal attempt fails with `MemberRemovalForbidden`.
  Messages are retained, rejoining needs a new invitation and starts at Member, and direct messages are
  unaffected (SRV-9). Hierarchy restrictions and other role-removal edges are open (Q11c, Q11d).
- **Invitation lifecycle.** An invitation leads to one server and may be accepted once (SRV-11). The first
  successful acceptance creates exactly one membership and consumes it; a later acceptance fails with
  `InvitationAlreadyUsed`. An invitation issued at time T is valid before T + 24 hours and fails with
  `InvitationExpired` at exactly T + 24 hours and after. An account that already holds the membership gains no
  second one; the response is open (Q7j). Any server member may issue invitations (SRV-10); long-term policy is
  Q7a.
- **Code secrecy.** The code is generated and stored under SRV-12 and kept out of logs and referrers under SRV-13.
  The encoding is delegated (part 2); the entropy floor, length, and digest design are open (Q7b, Q7c), as are
  delivery and the link mechanism (Q7d).
- **Acceptance rate limit.** Acceptance is limited in its own domain with the source taken through the trusted
  proxy chain (AUTH-14). Default thresholds are delegated (part 2); the remaining settings are Q7g, Q7h, Q7k, and
  Q7l (area 2 A8 owns the configuration pattern, area 6 the trusted-proxy configuration).

### Channel

A channel is a named text conversation inside one server. A server always contains at least one; creation
supplies the first, named by the creator, and deleting the last fails with `LastChannelDeletionForbidden`
(SRV-2). Every member may create a channel, including a private one (SRV-3); a non-member, including a non-member
instance administrator, fails with `NotAMember` (ADM-6). Area 3 does not remove the member channel-creation right.

- **Non-private channels** are visible to, and writable by, every server member (SRV-4).
- **Private channels** are visible to and writable by their creator, explicitly added members, and every server
  administrator (SRV-5). Management, revocation of the creator, and collective control after the creator leaves
  follow SRV-6 and SRV-7; a creator who counts as a server administrator, including a member instance
  administrator, cannot be revoked. Leaving and rejoining clears an added member's grant (SRV-8). Open edges are
  Q10a to Q10d.

Channel naming, ordering, first-channel visibility, and who may rename or delete a channel other than the last are
open (Q9). Channel permissions beyond membership belong to area 3.

### Role ladder

Each server has one ordered ladder with exactly two positions, Member and Administrator (ADM-1, ADM-2). A
permission check resolves against a position, and Administrator includes every Member permission whether or not
Member is assigned. Administrator counts as a server administrator; Member does not (ADM-3). Joiners receive
Member, the creator Administrator, and another member reaches Administrator by appointment (ADM-5, ADM-10);
whether recovery or another route also confers it is Q11f.

A server administrator is a member holding Administrator, or an instance administrator who is a current member
(ADM-6); every such status carries the ADM-4 powers. Instance-administrator authority is deployment-wide,
granted and removed only by operator command (ADM-8), and evaluated beside the ladder. Permissions beyond the
confirmed rights, ladder management, overrides, and the appointment and demotion operation are open (Q6d, Q11a,
Q11b, Q11e). Recovery of a server with no administrator follows ADM-11; its mechanism is Q6e.

### Direct message

A direct-message conversation is a private 1:1 conversation on one instance with exactly two participant slots;
whether both may be the same account is open (Q12b). Any two registered accounts may start one without sharing a
server, and no blocking exists (DM-1). Group conversations are not in the first release. Apart from
instance-administrator access (DM-2), its messages are available only to its participants. Previous versions of
DM messages are visible only to instance administrators (MSG-2). Conversation reuse and read state are open
(Q12a, Q12c); further administrator powers and the notice's placement are Q6d and Q6f. Direct messages are
instance-local and not federated.

### Message

A message is a text body written by one account in one channel or one direct-message conversation, recorded with
the time it was written. A channel message is available to accounts that can access the channel; a direct
message to the conversation's participants.

- **Body and rendering.** Markdown or plain text, rendered under MSG-10. The renderer is delegated (part 2);
  syntax, display, and storage details are Q14.
- **Edit and delete.** An author may edit and delete their own message (MSG-1). Editing replaces the current text
  and retains the previous version. An edit at or after creation plus 24 hours fails with `EditWindowExpired`,
  and the UI offers no edit affordance then; the transport representation is Q13a. Previous versions follow
  MSG-2 and MSG-3; deletion follows MSG-4; a server administrator may delete another member's server message
  (MSG-6). Further administrator edit and delete powers and placeholders are Q13b to Q13e.
- **Audit.** Each administrator view of DM contents or a previous version, each deletion of another member's
  server message, and each recovery is audited under AUD-1 to AUD-4. Storage, retention, readers, field set, and
  refused-attempt recording are Q13f.
- **Backup and restore.** Deleted content may remain only in Concord-controlled backups (MSG-5). A restore must
  complete the MSG-8 steps, using the deletion ledger (MSG-7), before exposure, and fails closed otherwise.
  MSG-9's credential rollback is unresolved (Q16g). Independently saved recipient copies are outside Concord's
  control and approve no other retention. Ledger, backup, and scope details are Q16.
- **Real-time delivery.** Events are recorded transactionally, ordered per stream, delivered at least once
  without bodies, and authorized at delivery; a lost resource authorization filters that resource only, while a
  revoked or ended session's connections close (RT-1 to RT-7, WS-8, WS-9). Mechanics belong to area 4; counter
  serialization is delegated (part 2).

Threads, reactions, and mentions are open (Q14g).

## Configuration

This document names no configuration key; keys belong to areas 2 and 6.

| Property | Default | Accepted values | Key |
| --- | --- | --- | --- |
| Previous-version retention period (MSG-3) | 90 days | Open (Q16b) | Q16a |
| Backup retention (MSG-5) | 90 days | Operator configurability open (Q16c) | Open (Q16c) |
| Invitation-acceptance rate limit (AUTH-14) | Implementer's safe default | Open (Q7g, Q7l) | Q7k |

## Errors

These are domain failures; their transport representation and error payloads belong to area 5.

| Error | Raised when |
| --- | --- |
| `UsernameAlreadyTaken` | registration names a username already held on the instance |
| `ServerCreationForbidden` | an account without instance-administrator authority creates a server |
| `NotAMember` | an account acts on a server it does not belong to, including creating a channel there; a non-member instance administrator is refused too (ADM-6) |
| `InvitationExpired` | an invitation is accepted at or after its issuance time plus 24 hours |
| `InvitationAlreadyUsed` | an invitation that already produced a membership is accepted again |
| `LastChannelDeletionForbidden` | deleting a server's only remaining channel is attempted |
| `ServerRequiresAdministrator` | an operation would leave a server with zero member administrators |
| `MemberRemovalForbidden` | an account without member-removal authority attempts to remove a member |
| `EditWindowExpired` | an edit is attempted at or after 24 hours from the message's creation |

A member who cannot see a private channel needs a separate error for actions on it; that identifier is not
defined here (area 3).

## First-release user journeys

1. **Register and sign in.** Once setup has completed, a visitor registers a username and password without an
   invitation and signs in (ID-3, AUTH-13). A duplicate username is refused, and the first registrant receives no
   instance-administrator authority.
2. **Create a server.** An instance administrator creates a private server, becomes a member holding
   Administrator, and names the first channel (SRV-1, SRV-2). Administrator's remaining permissions (Q11a), the
   first channel's visibility (Q9b), and naming constraints (Q9a) are open.
3. **Invite and join.** A member issues an invitation (SRV-10); a signed-in account accepts a valid, unused one
   and becomes a member. A second acceptance, or one at or after 24 hours, fails. Code handling and limits follow
   "Membership and invitation".
4. **Create a channel.** A member creates a channel, which may be private; a non-member, including a non-member
   instance administrator, fails. Visibility, posting, and private-channel management follow "Channel".
5. **Chat in a channel.** Members with access exchange messages in real time under the delivery rules in
   "Message"; bodies render under MSG-10.
6. **Edit and delete a message.** The author edits strictly before 24 hours and readers see the new text; the
   previous version is retained and visible only to the MSG-2 administrators. At and after 24 hours the UI
   offers no edit and API edits fail. Deletion removes current content and history from the active store; backup
   and restore follow MSG-5 to MSG-8. Administrator deletion of another member's server message and history
   views are audited.
7. **Direct message.** Any two registered accounts open a 1:1 conversation, whether or not they share a server,
   and exchange messages; no third account participates (reuse is Q12a). Instance administrators can view current
   contents and previous versions, each view audited, and users are told of that access (DM-2). Server membership
   changes do not stop direct-message delivery (RT-6).
8. **Refused actions.** Non-administrator server creation, channel creation by a non-member (including a
   non-member instance administrator), duplicate registration, acceptance of an expired or consumed invitation,
   and deletion of a server's last channel are each refused without changing state.
9. **Administer the instance.** Setup creates the first instance administrator, and an instance may have several;
   appointment and removal are operator commands, with removal refused where it would leave a server without a
   member administrator (AUTH-13, ADM-8, ADM-9). Command shapes and session effects are open (Q6a to Q6c).
10. **Administer a server.** A server administrator appoints, demotes, and removes members under ADM-10 and
    ADM-12; non-administrators cannot remove members, and leaving is separate from removal. Any of these that
    would leave zero member administrators is refused; after another member administrator is appointed, the
    former sole administrator can leave. Messages are retained on leaving or removal, rejoining starts at Member,
    and direct messages are unaffected (SRV-9).
11. **Recover a server with no administrators.** An instance administrator, including a non-member, restores at
    least one server administrator without an existing one or a per-server appointment; recovery grants no
    membership or content access and is audited (ADM-11, AUD-1). The mechanism is open (Q6e; area 3 R2).

## Out of scope

- Authentication mechanics, session or token formats, password policy, and registration conditions beyond
  open access (area 2).
- Role catalogue, permission set, assignment rules, and overrides (area 3).
- Real-time delivery, ordering, replay, and event log retention (area 4).
- API shapes, transport status codes, error payloads, and generated frontend types (area 5).
- Packaging, configuration keys, and deployment topology (area 6).
- Frontend extensibility (area 7).
- Federation protocol, discovery, identity mapping, and trust model (area 8).
- File uploads, voice, video, horizontal scaling, runtime plugins, and GitLab SSO (ARCH-6, ARCH-7).

## Open questions

Only the user resolves these. Q8 was resolved earlier by the membership decisions and is not listed.

### Part 1 — Needs the user

- **Q1a — Instance identity.** How is the instance identity established (configured, generated, derived from the
  public URL), and what is its format?
- **Q1b — Instance display name.** Does an instance have a human-facing display name?
- **Q2a — Username case and normalization.** Is username uniqueness case-sensitive, and what normalization
  (case folding, Unicode normalization) applies?
- **Q2b — Username format.** What length, permitted characters, and reserved names apply to usernames?
- **Q2c — Username mutability.** Can a username change, and is the old one released for reuse?
- **Q3a — Display-name default.** Is a display name required, and does it default to the username?
- **Q3b — Display-name rules.** What constraints apply to display names, and who may change one?
- **Q3c — Shared display names in the UI.** How does the UI distinguish accounts sharing a display name?
- **Q4b — Remote identities.** How will an eventual remote (federated) identity be distinguished from a local
  one? (May be deferred to area 8.)
- **Q5a — Server names.** Is a server name required, and must it be unique on the instance?
- **Q5b — Server creation limits.** Is server creation by instance administrators unlimited?
- **Q5c — Server rename and deletion.** Can a server be renamed or deleted, and by whom?
- **Q6a — Setup command.** What are the deployment-setup command's name, flags, prompts, credential input,
  packaging, and re-run and interrupted-run behaviour?
- **Q6b — Instance-administrator appointment and removal command.** What are that command's name, flags, prompts,
  credential input, packaging, re-run behaviour, and how does it identify the target account?
- **Q6c — Session effect of authority removal.** Does removing instance-administrator authority end that
  account's sessions?
- **Q6d — Further instance-administrator powers.** Beyond the confirmed powers, what may instance administrators
  do, including any direct-message action other than viewing current contents and previous versions?
- **Q6e — Server recovery mechanism.** How does recovery work, which account receives the restored
  server-administrator status, and what does recovery leave behind in the server? (Shared with area 3 R2.)
- **Q6f — DM-access notice.** Where, when, and in what words are users told that instance administrators can
  access their direct messages?
- **Q7a — Long-term invitation policy.** Does "any server member may issue invitations" remain the policy after
  the first release?
- **Q7b — Invitation entropy floor.** What numerical entropy floor and code length apply to invitation codes?
- **Q7c — Invitation digest design.** Which digest algorithm, salting or peppering, and accept-side lookup form
  are used for stored invitation codes?
- **Q7d — Invitation delivery.** Are invitation links offered at all, what other delivery channels exist, and by
  what mechanism does a link meet SRV-13's log and `Referer` conditions?
- **Q7e — Invitation revocation and targeting.** Can an invitation be revoked, targeted to a specific account, or
  reissued?
- **Q7f — Refused acceptance and consumption.** Does a refused acceptance attempt (wrong account, rate-limited,
  concurrent loser) consume the code?
- **Q7g — Acceptance rate-limit windows and keying.** What windows apply to invitation-acceptance limits, and is
  the limit keyed on anything beyond the client source (for example the code or the account)? (Shared with
  area 2 A8.)
- **Q7h — Trusted-proxy configuration.** Which forwarding header names are read and what trusted-hop rule selects
  the client source? (Owned by area 6.)
- **Q7i — Issuance limits.** Is invitation issuance itself rate limited or capped?
- **Q7j — Already-member response.** When a membership for the same account and server is attempted again by any
  route, is it refused, treated as already joined, or something else?
- **Q9a — Channel names.** What constraints apply to channel names, including the creator-chosen first channel
  name; are names unique within a server; how are channels ordered?
- **Q9b — First-channel visibility.** Is the first channel non-private, private, or the creator's choice?
- **Q9c — Channel rename and deletion.** Who may rename a channel, or delete one other than the last?
- **Q10a — Grant after removal and rejoin.** Does removal followed by rejoin clear an explicit private-channel
  grant the same way leaving and rejoining does?
- **Q10b — Grant-clearing instant.** At exactly what instant is a grant cleared — on departure or on rejoin?
- **Q10c — Creator after leaving and rejoining.** What is a private channel's creator entitled to after leaving
  the server and rejoining?
- **Q10d — Creator losing administrator status.** What happens to a private-channel creator who loses
  server-administrator status, and does the revoke power become available at that instant?
- **Q11a — Role permissions.** What do Member and Administrator grant beyond the confirmed rights?
- **Q11b — Ladder management and overrides.** How is the ladder managed beyond appointment and demotion, and can
  permissions be overridden per channel or member?
- **Q11c — Role-hierarchy restrictions.** Are there restrictions on who may remove or act on whom beyond
  administrator-to-administrator removal?
- **Q11d — Other role-removal edges.** Beyond demotion, what role-removal operations exist and what happens when a
  role is removed from a member who is not the sole member administrator?
- **Q11e — Appointment and demotion operation.** What are the operation and interface, must the target accept,
  is there a confirmation step, what authorization checks and audit apply, and what is returned when the target is
  not a member? (Owned by area 3 R2.)
- **Q11f — Other routes to Administrator.** Besides appointment, may server recovery (ADM-11) or any other route
  give a member the Administrator position? (Owned by area 3 R2g.)
- **Q11g — Positionless members.** Must every member always hold a ladder position? (Owned by area 3 R1c.)
- **Q12a — Conversation reuse.** Is one direct-message conversation reused per account pair?
- **Q12b — Self-messaging.** May an account open a direct-message conversation with itself?
- **Q12c — Read state.** Is direct-message read state tracked?
- **Q13b — Other administrator deletion of server messages.** May any administrator other than a server
  administrator acting under MSG-6 delete server messages?
- **Q13c — Administrator edit.** May any administrator edit another account's message?
- **Q13d — DM deletion by instance administrators.** May instance administrators delete direct messages?
- **Q13e — Deletion placeholder.** Does a deleted message leave a visible placeholder?
- **Q13f — Audit retention and readers.** Audit records are stored in PostgreSQL (AUD-5). How long are they kept,
  who may read them, what is the full field set, and are refused attempts recorded? (Owned by area 2 A18.)
- **Q14a — Message length.** What is the maximum message body length?
- **Q14b — Accepted Markdown syntax.** Which exact syntax within the MSG-10 subset is accepted (for example setext
  headings, nested lists, autolinks)?
- **Q14c — Disallowed link and image display.** How are a disallowed link and image syntax displayed: alt text, a
  plain link as text, or nothing?
- **Q14d — Code highlighting.** Are fenced code blocks syntax-highlighted?
- **Q14e — Rendering location.** Is a body rendered on the server, on the client, or both?
- **Q14f — Stored body form.** Is the body stored as source only, or also as rendered output?
- **Q14g — Threads, reactions, mentions.** Are threads, reactions, or mentions in the first release?
- **Q15a — Account deactivation and deletion.** Can an account be deactivated or deleted, and by whom?
- **Q15b — Data on account deletion.** What happens to a deleted account's memberships, messages, and direct
  messages?
- **Q15c — Username reuse after deletion.** Can a deleted account's username be reused?
- **Q16b — History-retention values and boundary.** What retention periods are accepted, from what instant is a
  previous version's age measured (its creation or its supersession), and how is the exact boundary treated?
- **Q16c — Backup configuration.** May operators configure the backup retention period or schedule, what backup
  type is used, how is expiry enforced, and when are backups discarded?
- **Q16d — Deletion ledger design.** What storage technology and protection mechanism hold the ledger, what does it
  contain, how is its retention enforced, in what order and with what race handling is it reapplied, and what
  verification mechanism and evidence establish integrity, coverage, and completion?
- **Q16e — Restore mechanism.** By what mechanism does a restore enforce expired edit-history retention and
  invalidate sessions and outstanding invitations before exposure?
- **Q16f — Deletion scope beyond the active store.** What happens to deleted content in transactional event-log
  records, replicas, and client caches; what is the purge timing; how are races with edits or history access
  handled? No purge guarantee is currently claimed.
- **Q16g — Post-backup password rollback.** How should a restore safely handle a password changed after the
  backup, whose earlier hash comes back (MSG-9)?

### Part 2 — Delegated to the implementer (DOC-2)

- Invitation code encoding — must meet SRV-12 (CSPRNG, high entropy, not derivable, digest-only storage) and the
  entropy floor once Q7b is answered.
- Safe default rate-limit thresholds for invitation acceptance — separate domain, trusted-proxy source,
  operator-overridable (AUTH-14).
- Markdown renderer or sanitizer and its pinned version — maintained, enforcing MSG-10 everywhere a body renders.
- Per-stream counter serialization against concurrent appends — a lower value always commits before a higher one
  (RT-2).

### Part 3 — Delegated by ADR 0017

Delegated under DOC-2 (ADR 0017). Each choice must meet the constraint stated with it and is recorded with the
implementation's pinned dependencies.

- **Q4a — Identifier representation.** The form of instance-qualified local identifiers (composite key,
  instance-qualified opaque identifier, or another form), provided it meets ID-1.
- **Q7k — Acceptance rate-limit configuration keys.** Key names and accepted-value validation, following area 2
  A8's pattern.
- **Q7l — Acceptance refusal identifiers.** Error identifiers for a rate-limited acceptance and for the loser of a
  concurrent acceptance, within area 5's error conventions.
- **Q9d — Concurrent last-channel deletion.** The mechanism that stops two concurrent deletions from both
  succeeding, provided SRV-2 always holds.
- **Q13a — Late-edit error transport.** The transport representation of `EditWindowExpired`, within area 5's
  error envelope.
- **Q16a — History-retention configuration key.** The key name for the MSG-3 retention period.

Answered by ADR 0016: Q6 removal of authority from a sole member administrator (ADM-8, ADM-9: refused); Q11
recovery's content-access effect (ADM-11);
Q13 history retention duration (MSG-3).

## Testing

These tests run against an isolated test database or in-memory repository, create their own instance data, and
inject the clock used for invitation and edit expiry. They make no external network calls, use no wall-clock
sleeps, and do not depend on test order. T14 and T79 must run against a local, isolated PostgreSQL database; an
enforcing in-memory fake may supplement them but does not replace them. Tests needing administrator authority use
a member holding Administrator or a member instance administrator (ADM-6); a non-member instance administrator is
used only for the no-content-access and recovery cases. Invitations and setup completion are constructed through
test-only fixtures; this does not decide issuance (Q7) or the setup command (Q6a).

1. **T1 — Duplicate username is refused.** Given account `alice`, when a second registration uses `alice`, then
   it fails with `UsernameAlreadyTaken` and the account count is unchanged.
2. **T2 — Duplicate display name is allowed.** Given an account with display name `Alice`, when a second account
   registers with it, then it succeeds and both accounts exist.
3. **T3 — Registration needs no invitation.** Given a setup-complete instance with no invitations, when a visitor
   registers, then an account is created.
4. **T4 — Server creation authority.** Given instance administrator A and non-administrator N, when N creates a
   server, then it fails with `ServerCreationForbidden` and no server exists; when A creates one, it exists.
5. **T5 — A server holds multiple channels.** Given a server with one channel and a member, when the member
   creates another channel, then both exist in that server.
6. **T6 — Only members create channels.** Given a member, a non-member who is not an instance administrator, and a
   non-member instance administrator, when the member creates a channel it succeeds; when each non-member does, it
   fails with `NotAMember` and creates none.
7. **T7 — An invitation is single-use.** Given an unused invitation, when A accepts it, A joins and it is
   consumed; when B accepts it, it fails with `InvitationAlreadyUsed` and B does not join.
8. **T8 — Invitation is invalid at 24 hours.** Given two invitations issued at T, when the first is accepted at
   T + 23:59:59, then it creates a membership; when the second is accepted at exactly T + 24:00:00, then it fails
   with `InvitationExpired` and creates no membership.
9. **T9 — Direct messages have two participants.** Given accounts A, B, and C and a conversation between A and B,
   when A writes a message, then B reads it and C cannot access the conversation.
10. **T10 — Administrator inherits every Member permission.** Given the two-position ladder and two test-defined
    capabilities, one granted at Member and one only at Administrator, when a member holding Administrator is
    checked for the Member capability, then it passes; when a member holding Member is checked for the
    Administrator-only capability, then it fails. No real permission name is asserted (Q11a).
11. **T11 — Identity is instance-qualified.** Given instances A and B each holding an account with local
    identifier 7, when a reference qualified with B is resolved in A, then it does not resolve to A's account 7.
12. **T12 — The author edits and deletes their message.** Given an author and a reader, when the author edits a
    message, then the reader sees the new text; when the author deletes it, then it no longer appears in normal
    reads.
13. **T13 — An account joins multiple servers.** Given an account and two servers, when it accepts an invitation
    to each, then it is a member of both.
14. **T14 — At most one membership per server.** Given an account that already holds a membership in a server,
    when a second membership for that pair is written through the persistence layer against a local, isolated
    PostgreSQL database and the uniqueness failure is handled, then a fresh transaction reads exactly one
    committed membership for that pair. The response for any route is open (Q7j).
15. **T15 — Invitation is invalid after 24 hours.** Given an invitation issued at T, when it is accepted at
    T + 24:00:01, then it fails with `InvitationExpired` and creates no membership.
16. **T16 — Creation grants membership, Administrator, and a named channel.** Given an instance administrator,
    when they create a server and name the first channel, then they are a member holding Administrator, which
    counts as a server administrator, and the server contains that channel; its visibility is open (Q9b).
17. **T17 — Last-channel deletion is refused.** Given a server with one channel, when its deletion is attempted,
    then it fails with `LastChannelDeletionForbidden` and the channel remains. Concurrent deletion is Q9d.
18. **T18 — Any server member may issue an invitation.** Given an ordinary member, when they issue an invitation,
    then an invitation exists for that server; delivery and revocation are open (Q7d, Q7e).
19. **T19 — Multiple instance administrators.** Given an instance whose setup established its first
    administrator, when a fixture grants a second account the authority, then both can create servers; the
    appointment command is open (Q6b).
20. **T20 — A member creates a private channel.** Given a member, when they create a private channel, then it
    exists and is recorded as private; visibility is T22.
21. **T21 — Deployment setup establishes an administrator.** Given a fresh instance, when the operator setup
    command completes, then at least one instance administrator exists; the command shape is open (Q6a).
22. **T22 — Private-channel visibility.** Given a private channel, its creator, an added member, a member holding
    Administrator, and an unadded member, when visibility is checked, then the first three see it and the unadded
    member does not.
23. **T23 — Private-channel membership management.** Given a private channel and two unadded members, when its
    creator adds one and a server administrator adds the other, then both see it; when the creator removes the
    first and the administrator removes the second, then neither does.
24. **T24 — Everyone who can see a private channel can send.** Given a private channel, its creator, an added
    member, a server administrator, and an unadded member, when each sends a message, then the first three
    succeed and the unadded member is denied.
25. **T25 — Non-private channels are visible to all members.** Given a non-private channel and a member who is
    neither its creator nor an administrator, when visibility is checked, then the member sees it.
26. **T26 — A server administrator revokes a non-administrator creator's access.** Given a private channel whose
    creator is not a server administrator, when a server administrator revokes the creator's access, then the
    creator can no longer see, send, or manage members, and the administrator still can. Restoration is T29; a
    creator who is a server administrator is T73.
27. **T27 — Administrators control collectively after the creator leaves.** Given a private channel whose
    creator is no longer a member (fixture), when two server administrators independently add or remove
    members, then both can and both see the channel; no automatic transfer occurs.
28. **T28 — Every member can send in non-private channels.** Given a non-private channel, a member, a non-member,
    and a non-member instance administrator, when each sends, then the member succeeds and both others are
    denied.
29. **T29 — A server administrator restores a non-administrator creator's access.** Given a revoked
    non-administrator creator, when a server administrator restores access, then the creator can see, send, and
    manage the channel again.
30. **T30 — A member holding Administrator appoints another server administrator.** Given a member holding
    Administrator and another member, when the holder appoints the member through area 3 R2's operation, then
    the member counts as a server administrator, with no instance administrator, higher role, or separate
    approval required. *Blocked by Q11e (area 3 R2) for the operation; the authority is confirmed.*
31. **T31 — The last member administrator cannot leave.** Given a server with exactly one member administrator,
    when that administrator attempts to leave, then it fails with `ServerRequiresAdministrator` and they remain a
    member and administrator. A non-member instance administrator elsewhere never counts.
32. **T32 — The last member administrator cannot be removed.** Given a server with exactly one member
    administrator, when their removal is attempted, then it fails with `ServerRequiresAdministrator` and they
    remain a member and administrator.
33. **T33 — The last member administrator cannot lose the role or be demoted.** Given a server with exactly one
    member administrator, when role removal or demotion is attempted, then both fail with
    `ServerRequiresAdministrator` and they remain a member and administrator.
34. **T34 — Replacing the sole administrator permits departure.** Given one administrator and another member,
    when the administrator appoints the member through area 3 R2's operation and then leaves, then the leave
    succeeds and the appointee remains an administrator. *Blocked by Q11e (area 3 R2) for the appointment; the
    departure outcome is confirmed.*
35. **T35 — A server administrator removes a member without a reason.** Given a server administrator and an
    ordinary member, when the administrator removes the member without a reason, then the member no longer
    belongs to the server.
36. **T36 — A non-administrator cannot remove a member.** Given two ordinary members, when one attempts to remove
    the other, then it fails with `MemberRemovalForbidden` and both remain.
37. **T37 — A server administrator removes another administrator.** Given two server administrators, when one
    removes the other, then the removed one no longer belongs and the actor remains.
38. **T38 — Leaving retains messages.** Given a member with channel messages, when they leave, then their messages
    remain.
39. **T39 — Removal retains messages.** Given a server administrator and a member with channel messages, when the
    administrator removes the member, then the messages remain.
40. **T40 — Rejoining requires a new invitation and Member.** Given a former member, when they attempt to rejoin
    without an invitation, then they are denied; when they accept a new one, then they are a member holding
    Member.
41. **T41 — Direct messages are unaffected by server membership.** Given two accounts with a conversation, when
    one leaves or is removed from a server, then the conversation and its messages remain accessible to both.
42. **T42 — Any two registered users can start a direct message.** Given two accounts with no shared server, when
    one starts a 1:1 conversation, then it exists with both as participants; reuse, self-messaging, and read
    state are open (Q12).
43. **T43 — Messages accept Markdown.** Given a conversation, when an account sends a message containing Markdown,
    then the body retains that content and renders under MSG-10 (T70, T71, T74); syntax, display, rendering
    location, and stored form are open (Q14b, Q14c, Q14e, Q14f).
44. **T44 — Editing retains the previous version.** Given an authored message, when the author edits it, then
    the previous version is retained; its visibility is T46 and T47, its retention T52.
45. **T45 — Edits are refused at and after 24 hours.** Given a message created at T, when it is edited at
    T + 23:59:59, then the edit succeeds; at exactly T + 24:00:00 or at T + 24:00:01, it fails with
    `EditWindowExpired`.
46. **T46 — Only server administrators see previous versions of server messages.** Given an edited channel
    message, when a server administrator views its history, then the previous version is visible; when a
    non-administrator author or an ordinary member attempts it, then it is not.
47. **T47 — Only instance administrators see previous versions of DM messages.** Given an edited direct message,
    when an instance administrator views its history, then the previous version is visible; when a server
    administrator who is not an instance administrator, a non-administrator author, or an ordinary member
    attempts it, then it is not.
48. **T48 — No user blocking exists.** Given two registered users, when one attempts to prevent the other from
    starting a direct message, then no blocking facility exists and the conversation can be started.
49. **T49 — UI hides edit at and after 24 hours.** Given a message, when rendered before T + 24:00:00, then the
    edit affordance is shown; at exactly T + 24:00:00 and after, it is not. (Component test, injected clock.)
50. **T50 — API rejects edits at and after 24 hours.** Given a message, when an edit request is made at
    T + 23:59:59, then it succeeds; at exactly T + 24:00:00 and after, it fails with `EditWindowExpired`; the
    transport representation is Q13a.
51. **T51 — Instance administrators view current DM contents.** Given a conversation, when an instance
    administrator requests its current contents, then the messages are visible and an audit record is written
    without copying them (T66); other powers are open (Q6d).
52. **T52 — Previous versions follow the retention period.** Given the default retention, a previous version
    younger than 90 days is available to a designated administrator and one older than 90 days is not; with a
    different configured period, availability follows it. Key, accepted values, measurement start, and boundary
    are open (Q16a, Q16b).
53. **T53 — Deletion removes current content and history from every read path.** Given an edited message, when
    its author deletes it, then neither the current content nor any previous version is available from the
    active store to the author, an ordinary member, a server administrator, or an instance administrator; no
    cache, replica, or event-log guarantee is asserted (Q16f).
54. **T54 — A server administrator deletes another member's message.** Given a server administrator and another
    member's channel message, when the administrator deletes it, then its content and history are unavailable in
    the active store and an audit record is written without content (T68); other powers are open (Q13b, Q13c).
55. **T55 — Restored backups reapply deletions before exposure.** Given a Concord-controlled backup containing a
    deleted message and its previous versions, when it is restored, then users cannot access that content before
    or after the deletion ledger is reapplied. The ledger is read from a protected store outside the restored
    database, and restoring the database or handling its backups gives no write access to it or ability to
    discard it. Exposure waits until integrity, coverage, and reapply completion are established; an
    unavailable, incomplete, unverifiable, or unestablished ledger refuses exposure (MSG-7, MSG-8). Ledger
    contents, reapply order, protection, verification, and evidence are open (Q16d).
56. **T56 — Default backup retention is 90 days.** Given the default configuration, when the backup retention
    period is read, then it is 90 days; configurability, schedule, type, expiry enforcement, and restore mechanics
    are open (Q16c). (Configuration test.)
57. **T57 — Registration is refused before setup completes.** Given a fresh instance whose setup has not
    completed, when a visitor registers, then it is refused and no account is created; once setup is recorded
    complete, registration creates an account.
58. **T58 — The first registrant is never promoted.** Given a setup-complete instance, when the first ordinary
    account registers, then it holds no instance-administrator authority and cannot create a server; a second
    registration is treated identically.
59. **T59 — The ladder has exactly Member and Administrator.** Given a server, when its ladder is inspected, then
    it has exactly Member (lowest) and Administrator (highest); Administrator counts as a server administrator and
    Member does not.
60. **T60 — Instance-administrator server status follows membership.** Given an instance administrator who is a
    member and holds no appointment, when administrator status is checked, then they count as a server
    administrator with the ADM-4 powers. Given a non-member instance administrator, when the same check or any
    content action is attempted, then they do not count and are refused with `NotAMember`; recovery grants
    neither membership nor content access. Further permissions are open (Q6d). *Determinable.*
61. **T61 — Leaving and rejoining clears a private-channel grant.** Given an added member with an explicit grant,
    when the member leaves and rejoins with a new invitation, then the grant is cleared and the member cannot see
    or send until the creator (while they have access) or a server administrator adds them again. Removal and
    rejoin, and the exact instant, are open (Q10a, Q10b).
62. **T62 — An instance administrator recovers a server with no administrators.** Given a server with no server
    administrators (fixture), when an instance administrator, including a non-member, invokes recovery, then at
    least one server administrator who is a member is restored and the ADM-4 powers can be exercised there; the
    actor gains no membership or content access, and the action is audited (T69). *Blocked by Q6e (with area 3
    R2) for the operation; the outcome is confirmed.*
63. **T63 — Recovery does not relax the invariant.** Given a server with exactly one member administrator, when
    leaving, removal, role removal, or demotion would leave zero, then it is refused with
    `ServerRequiresAdministrator` even though recovery exists. A non-member instance administrator never counts.
64. **T64 — An invitation code never appears in a log or a referrer.** Given an invitation whose code the test
    knows, when it is issued, accepted, refused, and presented after expiry, and delivered as a link if links are
    offered, then no application log, access log, error body, crash report, metric label, or audit record
    contains the code or a reversible form of it, and no cross-origin request from the invitation page carries it
    in `Referer`. *Blocked by Q7d* only for whether links are offered and the mechanism; the property is
    confirmed (SRV-13).
65. **T65 — Invitation acceptance uses a separate rate-limit domain.** Given test-supplied registration, sign-in,
    and acceptance limits, when the acceptance limit is exhausted, then acceptance is refused while registration
    and sign-in still succeed; when either of those is exhausted, acceptance still succeeds within its own
    budget. The source rule is T76. *Blocked by Q7g and Q7h* for keying, header names, hop rule, and
    windows (configuration keys are delegated, Q7k); the separate-domain structure is confirmed (AUTH-14).
66. **T66 — Instance-administrator DM access is audited.** Given a conversation, when an instance administrator
    views its current contents, then an audit record names the actor, the conversation, the action, and the time,
    and contains no message content, credential, or session value. *Determinable* at the record-content level;
    storage and the rest are Q13f.
67. **T67 — Administrator access to previous versions is audited.** Given an edited server message and an edited
    direct message, when a server administrator views the first's previous version and an instance administrator
    the second's, then each produces a record naming the actor, the message, the action, and the time, without
    the previous version. *Determinable* at the record-content level (Q13f).
68. **T68 — Deletion of another member's server message is audited.** Given a server administrator and another
    member's message, when the administrator deletes it, then the deletion succeeds and a record names the actor,
    the message, the action, and the time, without content. *Determinable* at the record-content level (Q13f).
69. **T69 — Server recovery is audited.** Given a server with no administrators, when an instance administrator
    restores one, then a record names the actor, the server, the action, and the time, without channel or message
    content. *Determinable* at the record-content level; the mechanism is Q6e and storage Q13f.
70. **T70 — Raw HTML is escaped and displayed as text.** Given raw HTML, including a script element and an
    event-handler attribute, in a channel message, a direct message, and a previous version, when each is
    rendered, then nothing authored in the body is interpreted as markup and the body appears as escaped text,
    not rejected. *Determinable*; rendering location is Q14e.
71. **T71 — Only `http`, `https`, and `mailto` links become navigable.** Given links with those schemes and a
    disallowed one such as `javascript:`, `data:`, or `vbscript:`, when rendered, then only the three approved
    schemes produce navigable links. *Determinable* for the allowlist; disallowed-link display is Q14c.
72. **T72 — Users are told instance administrators can access DMs.** Given an account that has not yet relied on
    direct messages, when its first DM surface is reached, then a notice that instance administrators can access
    direct messages is available before it sends or receives one. *Determinable* at the property level;
    placement and wording are Q6f.
73. **T73 — A creator who counts as a server administrator cannot be revoked.** Given one private channel whose
    creator holds Administrator and another whose creator is a member instance administrator, when a server
    administrator attempts to revoke either creator's access, then the attempt is refused or has no effect and
    each creator can still see and manage the channel. Loss of administrator status is Q10d.
74. **T74 — Markdown image syntax loads no remote image.** Given image syntax pointing at a remote URL, when
    rendered, then no request is made to that URL and no remote image loads. *Determinable*; display is Q14c and
    location Q14e.
75. **T75 — An invitation code is stored only as a digest.** Given a fixture invitation whose code the test knows,
    when the stored record is read, then it contains neither the code nor a reversible form, and acceptance with
    the code succeeds while a different code fails. *Determinable* for digest storage; the digest design is Q7c.
76. **T76 — The rate-limit source is established through the trusted proxy chain.** Given test configuration with
    a trusted proxy, when two requests through it carry forwarding data for different client sources, then each
    counts against its own source; when forwarding data cannot be attributed to a configured trusted proxy, then
    it does not establish the key, so an untrusted requester cannot mint a fresh key per attempt. The proxy chain
    is simulated; no real network is used. *Determinable* for the trust boundary; header names, hop rule, and
    settings are Q7g, Q7h, and Q7k.
77. **T77 — Audit records survive a process restart.** Given each audited action — instance-administrator DM
    view, administrator previous-version view, deletion of another member's server message, and server recovery —
    when the action completes and the process restarts against the same isolated test store, then each record is
    still readable. An action whose record cannot be written fails and changes no state (AUD-4).
    *Determinable* for durability and the failed-write rule; storage is Q13f.
78. **T78 — Restore completes its corrections before exposure.** Given a backup containing an expired previous
    version, a session, and an outstanding invitation, when it is restored and the exposure gate is evaluated,
    then none of that history is visible, every restored session and invitation is invalid, every account must
    sign in again, and exposure is refused until the deletion and retention corrections are verified (MSG-8). A
    password changed after the backup may have reverted; the test records that limitation and asserts no remedy
    (MSG-9). *Determinable* for the corrections; the mechanisms are Q16e and the rollback Q16g.
79. **T79 — Concurrent invitation acceptance admits one membership.** Given one unused invitation and two
    accounts accepting it concurrently against a local, isolated PostgreSQL database, when both run, then exactly
    one membership is created, the other attempt is refused and changes no state, and a fresh transaction reads
    exactly one membership. *Determinable* for the single membership and unchanged state; the refusal identifier
    is Q7l and consumption Q7f.
80. **T80 — A server administrator demotes an administrator to Member.** Given two member administrators, when
    one demotes the other through area 3 R2's operation, then the target keeps the membership, holds Member, and
    no longer counts as a server administrator, and the actor remains one. When the only member administrator
    would be demoted, the attempt fails with `ServerRequiresAdministrator` and the position is unchanged.
    *Blocked by Q11e (area 3 R2) for the operation;* the authority, result, and bound are confirmed (ADM-10).

## Acceptance criteria

- [ ] Registration is refused until setup completes and open afterwards; the first registrant is never promoted.
- [ ] Registration with a username already held on the instance fails and creates no account.
- [ ] Two accounts on one instance can hold the same display name.
- [ ] An account can belong to multiple servers and holds at most one membership per server, including under a
  concurrent second write.
- [ ] An instance administrator who creates a server becomes a member holding Administrator and names the first
  channel; an account without instance-administrator authority cannot create a server.
- [ ] Every server's ladder has exactly Member and Administrator; Administrator counts as a server administrator,
  Member does not, and a higher position holds every permission of a lower one.
- [ ] A member instance administrator is a server administrator with the ADM-4 powers without appointment; a
  non-member instance administrator is not and gains no server content access.
- [ ] An instance administrator, including a non-member, can restore at least one server administrator to a
  server with none; recovery grants no membership or content access, does not relax the invariant, and is
  audited.
- [ ] An instance can have multiple administrators; setup creates the first, and further appointment and removal
  are operator commands subject to ADM-9.
- [ ] Any server member can issue an invitation.
- [ ] An invitation code meets SRV-12 and is stored only as a digest, so the stored form cannot be presented.
- [ ] One invitation produces at most one membership, including under concurrent acceptance; a second acceptance
  is refused and changes no state.
- [ ] An invitation is accepted before 24 hours from issuance and refused at or after 24 hours.
- [ ] Invitation acceptance is rate limited in its own configurable domain with the source taken through the
  trusted proxy chain, so an untrusted request cannot choose the key.
- [ ] An invitation code never appears in a log Concord writes, and a link carries it only under SRV-13's
  conditions.
- [ ] A member can create a channel, including a private one; a non-member, including a non-member instance
  administrator, cannot. A server always has at least one channel, and deleting the last is refused.
- [ ] Non-private channels are visible to and writable by every member.
- [ ] A private channel is visible to and writable by its creator unless revoked, explicitly added members, and
  every server administrator.
- [ ] The creator (while they have access) and server administrators can add and remove private-channel members.
- [ ] A server administrator can revoke and restore a non-administrator creator's access; a revoked creator
  cannot manage the channel and regains management on restoration; a creator who counts as a server
  administrator cannot be revoked.
- [ ] When the creator leaves, server administrators control the channel collectively with no automatic
  transfer.
- [ ] An explicit private-channel grant is cleared when the added member leaves and rejoins.
- [ ] A server administrator can appoint another member as a server administrator without further approval, and
  can demote an Administrator to Member while keeping the membership.
- [ ] Only server administrators can remove members, without a reason, including another administrator while one
  member administrator remains; a non-administrator's attempt is refused, and a non-member instance administrator
  cannot remove.
- [ ] A server never exists with zero member administrators: leaving, removal, role removal, or demotion that
  would cause it is refused with `ServerRequiresAdministrator`; after another member administrator is appointed,
  the former sole administrator can leave.
- [ ] Existing messages remain after a member leaves or is removed; rejoining needs a new invitation and starts at
  Member; direct messages are unaffected by membership changes.
- [ ] Any two registered users can start a 1:1 direct-message conversation without sharing a server; it has
  exactly two participants and no third account can access it; no user blocking exists.
- [ ] Message bodies accept Markdown or plain text and render under MSG-10 with a pinned maintained renderer.
- [ ] An author can edit and delete their own message; edits are visible, previous versions retained, and
  deletions absent from reads.
- [ ] An edit strictly before 24 hours succeeds; at and after 24 hours the UI offers no edit affordance and the
  API refuses with `EditWindowExpired`.
- [ ] Previous versions are visible only to server administrators for server messages and to instance
  administrators for direct messages; a non-administrator author cannot view them.
- [ ] Previous versions are retained for a configurable period, 90 days by default, and are then unavailable.
- [ ] Deletion removes current content and all previous versions from every actor's active-store read path;
  Concord-controlled backups (90 days default) are the only approved exception.
- [ ] A restore does not expose data until the MSG-8 steps complete, and an unavailable, incomplete,
  unverifiable, or unestablished ledger refuses exposure.
- [ ] Instance administrators can view current DM contents, and users are told that they can.
- [ ] Each AUD-1 action produces a durable record naming the actor, the affected resource, the action, and the
  time, without content or secrets; the action fails if its record cannot be written.
- [ ] A revoked or ended session's open WebSocket connections close without waiting for revalidation, while a
  lost resource authorization stops only that resource's delivery (WS-8, WS-9; mechanics area 4).
- [ ] An instance-qualified reference never resolves to a local entity with the same identifier.

## Dev plan

Stages 1–6 cover the domain layer only and stay provisional until the open questions are resolved. Integration
with storage, authentication, roles, API, and real-time delivery follows areas 2–5.

1. Define the domain entities and instance-qualified identity: instance, account, server, membership,
   invitation, channel, role ladder, direct-message conversation, and message (T11).
2. Enforce registration and username uniqueness, multiple memberships with at most one per server, and the
   member-administrator invariant on leaving, removal, role removal, and demotion (ADM-9). Implement removal by
   server administrators without a reason, demotion to Member, and recovery with its audit record (ADM-10 to
   ADM-12, AUD-1). Retain messages on departure, require a new invitation and Member to rejoin, and leave direct
   messages unaffected (T1–T3, T13, T14, T31–T33, T35–T41, T62, T63, T69, T80).
3. Enforce administrator-only server creation, multiple instance administrators, setup before registration with
   no promotion, creator membership and Administrator with a named first channel, the two-position ladder,
   membership-conditioned instance-administrator status, the at-least-one-channel invariant, member channel
   creation, and the non-private and private channel visibility, posting, management, revocation, and
   grant-clearing rules (SRV-1 to SRV-8; T4–T6, T16, T17, T19–T29, T57–T61, T73).
4. Enforce single-use invitations valid before issuance plus 24 hours with an injected clock, issuance by any
   member, CSPRNG codes stored only as digests, code secrecy in logs and referrers, and a separate acceptance
   rate-limit domain keyed through the trusted proxy chain (SRV-10 to SRV-13, AUTH-14; T7, T8, T15, T18,
   T64, T65, T75, T76, T79).
5. Enforce the 24-hour author edit window in the UI and API, previous-version retention and visibility, deletion
   scope, administrator deletion, audit durability and coupling, the backup exception and restore gate, the DM
   disclosure, MSG-10 rendering with a pinned renderer, and 1:1 direct messages with no blocking (MSG-1 to
   MSG-10, DM-1, DM-2, AUD-1 to AUD-4; T9, T12, T42–T56, T66–T68, T70–T72, T74, T77, T78).
6. Enforce role inheritance across Member and Administrator (T10, T59), and server-administrator appointment once
   area 3 R2 settles the operation (Q11e; T30, T34).
