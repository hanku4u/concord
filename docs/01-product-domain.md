---
status: proposed
description: Defines Concord's first-release domain — instance, account, server, membership, channel, direct message, message, and ordered role — with decisions, journeys, open questions, and tests.
---

# 01 Product and domain model

## Purpose

This document defines the vocabulary and first-release behaviour of Concord's product domain: the entities, the
journeys the approved decisions produce, the domain errors, and what remains open. Decisions are recorded in
ADR 0016 and cited here by ID, and answers to this document's questions are recorded in ADR 0020 and cited by
question ID (for example "ADR 0020 Q2a"); this document does not restate them and contradicts none. Nothing here
authorizes implementation (DOC-1). Transport, storage schema, authentication mechanics, the permission catalogue,
and real-time delivery mechanics belong to the later specifications listed under "Out of scope".

## Confirmed decisions

Governing decisions (ADR 0016):

- **Instance and identity:** ARCH-5 (one deployment, one instance), ID-1 (instance-aware identity), ID-2 (unique
  username, non-unique display name), ID-3 (open registration), ID-4 (many servers, one membership each).
- **Registration and sign-in:** AUTH-1 (local username and password), AUTH-13 (setup before registration; no
  promotion), AUTH-14 (separate rate-limit domains).
- **Instance administrators:** ADM-6 (separate, membership-conditioned authority), ADM-7 (only they create
  servers), ADM-8 (operator-command appointment and removal), ADM-11 (recovery), ADM-14 (what recovery grants).
- **Server roles and administration:** ADM-1 to ADM-3 (two-position ladder), ADM-4 (administrator powers), ADM-5
  (how positions are reached), ADM-9 (member-administrator invariant), ADM-10 (appointment and demotion), ADM-12
  (removal), ADM-13 (losing status filters events).
- **Servers, channels, invitations:** SRV-1 to SRV-11 (servers, channels, private channels, grants, membership,
  invitations), SRV-12 (CSPRNG code stored as digest), SRV-13 (code never logged; link conditions).
- **Messages:** MSG-1 (24-hour edit window), MSG-2 (previous-version visibility), MSG-6 (administrator deletion),
  MSG-10 (rendering policy).
- **Message retention and deletion:** MSG-3 (history retention, 90 days default), MSG-4 (deletion scope), MSG-5
  (backup exception, 90 days default), MSG-7 (deletion ledger), MSG-8 (restore pre-exposure steps), MSG-9
  (post-backup password rollback), MSG-12 (ledger records password changes; restore locks those accounts).
- **Direct messages:** DM-1 (any two accounts; no blocking), DM-2 (administrator view and disclosure).
- **Administrator audit:** AUD-1 (audited actions), AUD-2 (record fields; no content or secrets), AUD-3
  (durable), AUD-4 (written with the action; failure fails the action), AUD-5 (stored in PostgreSQL).
- **Real-time delivery:** RT-1 to RT-7 and WS-8, WS-9 (owned by area 4; summarized in "Message").
- **Agents:** AGT-3 (server administrators manage agents), AGT-9 (agent identifiers are reserved usernames),
  AGT-10 (agent tags) — owned by area 9.
- **Answers:** ADR 0020 answers every first-release question this document asked (see "Open questions").

Delegated choices that touch this domain are listed under "Open questions", parts 2 and 3.

## Domain model

### Instance

An instance is one independently operated Concord deployment (ARCH-5). In the first release one backend process
and one PostgreSQL database serve exactly one instance (ARCH-2, ARCH-3). The instance is the boundary for
accounts, usernames, servers, channels, direct messages, invitations, and the event log. A later federation layer
connects instances; the first release exchanges no data between them (ARCH-7).

An instance has an identity that qualifies every entity it owns. The operator sets it at setup as a lowercase DNS
name, normally the public host; it never changes and is never derived from a request (ADR 0020 Q1a). Its display
name is operator-configurable and defaults to the identity (ADR 0020 Q1b).

An instance may have several instance administrators. Setup, `concord setup --username <name>`, creates the first
in one transaction and refuses a re-run once complete (AUTH-13; ADR 0020 Q6a). Appointment and removal are
`concord admin grant --username <name>` and `concord admin revoke --username <name>` (ADM-8; ADR 0020 Q6b), with
removal refused under ADM-9; removal does not end the account's sessions, because authority is re-evaluated on
each check (ADR 0020 Q6c). Instance administrators have no powers beyond the confirmed ones (ADR 0020 Q6d).

### Account, username, and display name

An account is a person's identity on an instance. Registration, once setup has completed, takes a username, a
password, and an optional display name, and creates one account (AUTH-1, AUTH-13; ADR 0020 Q3a); first-release
sign-in authenticates it with a username and password. An account may belong to several servers (ID-4), author
messages where it has access, and take part in 1:1 direct messages.

- **Username.** The sign-in handle, unique within its instance (ID-2). It is case-insensitive: folded to
  lowercase before storage and comparison (ADR 0020 Q2a). It is 3–32 characters from `a–z`, `0–9`, `.`, `_`, and
  `-`, starts with a letter or digit, and never ends with `.` or `-`; a name outside that form fails with
  `UsernameInvalid` (ADR 0020 Q2b). The names `admin`, `administrator`, `root`, `system`, `concord`, `support`,
  `operator`, `everyone`, `here`, `channel`, `deleted`, and every agent identifier (AGT-9) fail with
  `UsernameReserved`. A name already held, after folding, fails with `UsernameAlreadyTaken`. A username cannot
  change and is never released for reuse (ADR 0020 Q2c, Q15c).
- **Display name.** The non-unique label other users see; two accounts may share one. It defaults to the
  username, is 1–64 code points after NFC normalization and trimming with no control or format characters
  (otherwise `DisplayNameInvalid`), and only the account itself may change it (ADR 0020 Q3a, Q3b). Wherever it
  appears, `@username` appears beside it in member lists and profiles, and on hover in
  messages (ADR 0020 Q3c).
- **Deactivation.** An operator may deactivate or reactivate an account with `concord account deactivate` or
  `reactivate`; deactivation blocks sign-in and ends every session. Both are audited (ADR 0020 Q15a).
- **Deletion.** An account may delete itself after re-entering its password; deletion fails with
  `ServerRequiresAdministrator` while it is the sole member administrator of any server (ADM-9; ADR 0020 Q15a).
  Deletion ends its memberships, keeps its messages attributed to "Deleted account", leaves its DMs to the other
  participant, removes its sessions and credentials, and clears its display name (ADR 0020 Q15b). Its username is
  never reused (ADR 0020 Q15c).

### Instance-aware identity

Every reference to an account, server, channel, message, or direct-message conversation is qualified by the
instance that owns it (ID-1). In the first release every such entity is local, so a local identifier is unique
only within its instance: identifier 7 on instance A and identifier 7 on instance B denote different entities.
The representation is delegated (Q4a, part 3); remote identities are deferred (Q4b). No federation protocol or
remote-identity handling is defined here.

### Server

A server is a private container with a member roster, at least one channel, and one ordered role ladder (SRV-1,
SRV-2, ADM-1). Only an instance administrator can create one, without limit (ADM-7; ADR 0020 Q5b); any other
account's attempt fails with `ServerCreationForbidden`. A server name is required, 1–100 code points, and not
unique (otherwise `ServerNameInvalid`; ADR 0020 Q5a). The creator becomes a member holding Administrator and names
the first channel, which is non-private with `general` suggested (SRV-1, SRV-2; ADR 0020 Q9b). Only members can
read or operate a server; a non-member instance administrator is refused like any other non-member (ADM-6), apart
from recovery (ADM-11, ADM-14). A server always retains at least one member administrator (ADM-9).

A server administrator may rename the server, or delete it after typing its name to confirm. Deletion deletes
every message in it under MSG-4, records the deletion in the ledger, and is audited; ADM-9 and SRV-2 stop
applying once the server no longer exists (ADR 0020 Q5c).

### Membership and invitation

Membership relates one account to one server (ID-4). It grants access to the server, its non-private channels,
the private channels the member may see (SRV-5), and in the first release the right to create channels (SRV-3).
Every member holds exactly one ladder position at all times (ADR 0020 Q11g). Membership is obtained only by
accepting an invitation, apart from the creator's automatic membership (SRV-10) and recovery of a server with no
members (ADM-14); registration never creates one.

- **Leaving and removal.** A member may leave; only server administrators may remove members, without a reason
  (ADM-12). Both, and demotion (ADM-10), are refused with `ServerRequiresAdministrator` when they would leave no
  member administrator (ADM-9). A non-administrator's removal attempt fails with `MemberRemovalForbidden`.
  Messages are retained, rejoining needs a new invitation and starts at Member, and direct messages are
  unaffected (SRV-9). Beyond ADM-9 and ADM-12 there are no restrictions among administrators, and there is no
  role removal separate from demotion (ADR 0020 Q11c, Q11d).
- **Invitation lifecycle.** An invitation leads to one server and may be accepted once (SRV-11). The first
  successful acceptance creates exactly one membership and consumes it; a later acceptance fails with
  `InvitationAlreadyUsed`, and when two race the first to commit wins (ADR 0020 Q7f). An invitation issued at
  time T is valid before T + 24 hours and fails with `InvitationExpired` at exactly T + 24 hours and after. An
  account that is already a member fails with `AlreadyMember` (ADR 0020 Q7j). A refused acceptance, for rate
  limit, expiry, or already-member, does not consume the code (ADR 0020 Q7f). Any server member may issue
  invitations, and that remains the policy (SRV-10; ADR 0020 Q7a). The issuer or any server administrator may
  revoke one, after which acceptance fails with `InvitationRevoked`; invitations are never targeted, and an
  expired one is replaced by issuing a new one (ADR 0020 Q7e).
- **Code secrecy.** The code carries 128 bits of CSPRNG entropy (ADR 0020 Q7b), with its encoding delegated
  (part 2). Only its SHA-256 digest is stored, unsalted, and acceptance looks the code up by digest (SRV-12;
  ADR 0020 Q7c). A link carries the code in the URL fragment (`#…`), which never reaches a server or `Referer`;
  the code can also be copied as a bare value, and no email or other channel exists (SRV-13; ADR 0020 Q7d).
- **Rate limits.** Acceptance is limited in its own domain, keyed by client source and by account over a
  15-minute in-memory sliding window (AUTH-14; ADR 0020 Q7g). The client source is the rightmost
  `X-Forwarded-For` address that is not in the operator's explicit trusted-proxy list of IP addresses or CIDR
  ranges, falling back to the socket peer (ADR 0020 Q7h; area 6 owns the configuration). Issuance is a further
  separate domain, 20 per account per hour, refused with `InvitationIssuanceLimitReached` (ADR 0020 Q7i).
  Acceptance thresholds are delegated (part 2); keys and identifiers are Q7k and Q7l.

### Channel

A channel is a named text conversation inside one server. A server always contains at least one; creation
supplies the first, named by the creator, and deleting the last fails with `LastChannelDeletionForbidden`
(SRV-2). Every member may create a channel, including a private one (SRV-3); a non-member, including a non-member
instance administrator, fails with `NotFound` (ADM-6; ADR 0020 R6h). Area 3 does not remove the member
channel-creation right.

A channel name is 1–80 characters from `a–z`, `0–9`, `-`, and `_` (otherwise `ChannelNameInvalid`), unique within
its server case-insensitively (otherwise `ChannelNameTaken`), and channels are listed alphabetically (ADR 0020
Q9a). A server administrator, or the creator while they still have access, may rename or delete a channel other
than the last (ADR 0020 Q9c). A channel cannot switch between private and non-private (ADR 0020 R4i).

- **Non-private channels** are visible to, and writable by, every server member (SRV-4).
- **Private channels** are visible to and writable by their creator, explicitly added members, and every server
  administrator (SRV-5). Management (adding and removing members, renaming, deleting), revocation of the creator,
  and collective control after the creator leaves follow SRV-6 and SRV-7; an added member cannot manage the
  channel (ADR 0020 R4b). A creator who counts as a server administrator, including a member instance
  administrator, cannot be revoked. A grant is cleared at the moment the member departs, by leaving or by
  removal, and a creator who departs and rejoins regains no creator entitlement (SRV-8; ADR 0020 Q10a–c). A
  creator who loses administrator status but stays a member keeps creator management while their access stands,
  and the revoke power applies to them from that moment (ADR 0020 Q10d).

### Role ladder

Each server has one ordered ladder with exactly two positions, Member and Administrator (ADM-1, ADM-2). A
permission check resolves against a position, and Administrator includes every Member permission whether or not
Member is assigned. Administrator counts as a server administrator; Member does not (ADM-3). Joiners receive
Member, the creator Administrator, and another member reaches Administrator by appointment or by recovery (ADM-5,
ADM-10, ADM-14); no other route exists (ADR 0020 Q11f).

Member holds exactly the confirmed floors. Administrator holds the ADM-4 powers plus renaming and deleting the
server and any channel and managing agents (AGT-3), and nothing else (ADR 0020 Q11a). The ladder cannot be edited
and there are no permission overrides (ADR 0020 Q11b). An appointment takes effect immediately with no
acceptance step, after the acting administrator confirms; appointing a non-member fails with `NotAMember`. A
demotion is not put to the target, who learns of it through the membership event. Both are audited (ADR 0020
Q11e).

A server administrator is a member holding Administrator, or an instance administrator who is a current member
(ADM-6); every such status carries the ADM-4 powers. Demoting a member instance administrator changes nothing,
because their status comes from instance authority (ADR 0020 Q11c). Instance-administrator authority is
deployment-wide, granted and removed only by operator command (ADM-8), and evaluated beside the ladder.

Recovery of a server with no administrator follows ADM-11 and ADM-14 (ADR 0020 Q6e). It lists the server's current
members by display name and username only, with no content; the acting instance administrator picks one, who
receives Administrator. When the server has no members, the acting instance administrator may make themselves
its member and Administrator, the only case in which recovery confers membership. Only the new position and the
audit record remain afterwards.

### Direct message

A direct-message conversation is a private 1:1 conversation on one instance with exactly two participant slots,
which may hold the same account: each pair of accounts, or one account with itself, has exactly one, which is
reused (ADR 0020 Q12a, Q12b).
Any two registered accounts may start one without sharing a server, and no blocking exists (DM-1). Group
conversations are not in the first release. Apart from instance-administrator access (DM-2), its messages are
available only to its participants. Previous versions of DM messages are visible only to instance administrators
(MSG-2). Each account's last-read position is tracked per channel and per conversation and never shown to others
(ADR 0020 Q12c). Direct messages are instance-local and not federated.

An instance administrator views a DM by naming the two accounts, with no listing or search, and each view is
audited; they receive no live DM events and may not delete DMs (ADR 0020 Q6d, Q13d). The notice "Instance
administrators can read direct messages. Each access is recorded." appears permanently in every DM header and as
an acknowledgement required before the account's first DM (ADR 0020 Q6f).

### Message

A message is a text body written by one account in one channel or one direct-message conversation, recorded with
the time it was written. A channel message is available to accounts that can access the channel; a direct
message to the conversation's participants.

- **Body and rendering.** Markdown or plain text, rendered under MSG-10, at most 4,000 code points (otherwise
  `MessageTooLong`; ADR 0020 Q14a). The accepted CommonMark syntax is emphasis and strong text, inline and fenced
  code, bullet and ordered lists, blockquotes, and inline links and autolinks; headings, tables, HTML, and
  reference-style links render as literal text (ADR 0020 Q14b). A disallowed link renders as its literal source;
  image syntax renders as a link labelled with the alt text when its scheme is allowed and inert otherwise, and
  nothing is fetched (ADR 0020 Q14c). There is no syntax highlighting (ADR 0020 Q14d). The frontend renders with
  the pinned renderer (part 2), and only the source text is stored (ADR 0020 Q14e, Q14f).
- **Edit and delete.** An author may edit and delete their own message (MSG-1). Editing replaces the current text
  and retains the previous version. An edit at or after creation plus 24 hours fails with `EditWindowExpired`,
  and the UI offers no edit affordance then; the transport representation is delegated (Q13a). Previous versions
  follow MSG-2 and MSG-3; deletion follows MSG-4. Only server administrators, including member instance
  administrators, may delete another member's server message (MSG-6; ADR 0020 Q13b); no administrator may edit
  another account's message (ADR 0020 Q13c). A deleted message leaves a "Message deleted" placeholder showing its
  author and time but no content (ADR 0020 Q13e). An edit and a delete of one message are serialized: if the
  delete commits first the edit fails with `NotFound`, otherwise the delete removes both versions (ADR 0020 Q16f,
  area 4 M4e).
- **Audit.** Each administrator view of DM contents or a previous version, each deletion of another member's
  server message, and each recovery is audited under AUD-1 to AUD-5. Records are kept 1 year (at least 90 days),
  read by instance administrators through a read-only page, hold the area 2 A18e field set, and refused attempts
  are recorded with outcome "denied" (ADR 0020 Q13f, owned by area 2 A18).
- **Retention.** Previous-version retention accepts 1–3,650 days; a version's age runs from the moment a newer
  version replaced it, and it expires at exactly the end of the period (MSG-3; ADR 0020 Q16b).
- **Backup and restore.** Deleted content may remain only in Concord-controlled backups (MSG-5), kept 90 days,
  configurable from 7 to 365, and deleted by the backup tooling after that; the supported minimum is a daily
  `pg_dump` in custom format (ADR 0020 Q16c, area 6 O5). The ledger is an append-only, hash-chained JSON-lines
  file outside the database and its backups, written and fsynced before each deletion commits, holding no content
  (MSG-7; ADR 0020 Q16d, area 4 M4b). A restore runs `concord restore` in restore mode, which refuses user traffic
  with `503` until it has verified the ledger, reapplied deletions, enforced retention, invalidated every session
  and invitation, locked affected accounts, and verified the result (MSG-8; ADR 0020 Q16e, area 4 M4d). Every
  account whose password changed after the backup is locked until an operator reset, so an old password never
  authenticates again (MSG-9, MSG-12; ADR 0020 Q16g). Event-log rows carry no content and expire with normal event
  retention (ADR 0020 Q16f, area 4 M4g). Independently saved recipient copies are outside Concord's control and
  approve no other retention.
- **Real-time delivery.** Events are recorded transactionally, ordered per stream, delivered at least once
  without bodies, and authorized at delivery; a lost resource authorization filters that resource only, while a
  revoked or ended session's connections close (RT-1 to RT-7, WS-8, WS-9). Mechanics belong to area 4; counter
  serialization is delegated (part 2).

The first release has no threads, reactions, or user mentions; agent tags (AGT-10) are the only tags (ADR 0020
Q14g).

## Configuration

This document names no configuration key; keys belong to areas 2 and 6 or are delegated.

| Property | Default | Accepted values | Key |
| --- | --- | --- | --- |
| Instance display name (ADR 0020 Q1b) | The instance identity | Operator-configurable | Area 6 |
| Previous-version retention period (MSG-3) | 90 days | 1–3,650 days (ADR 0020 Q16b) | Delegated (Q16a) |
| Backup retention (MSG-5) | 90 days | 7–365 days (ADR 0020 Q16c) | Area 6 |
| Invitation-acceptance rate limit (AUTH-14) | Implementer's safe default per 15-minute sliding window, keyed by client source and by account (ADR 0020 Q7g) | Operator-configurable | Delegated (Q7k) |
| Invitation-issuance limit (ADR 0020 Q7i) | 20 per account per hour | Operator-configurable | Delegated (Q7k pattern) |

Fixed values, not configurable: username 3–32 characters, display name 1–64 code points, server name 1–100 code
points, channel name 1–80 characters, message body at most 4,000 code points, invitation validity 24 hours, edit
window 24 hours.

## Errors

These are domain failures; their transport representation and error payloads belong to area 5.

| Error | Raised when |
| --- | --- |
| `UsernameAlreadyTaken` | registration names a username already held on the instance, after case folding |
| `UsernameInvalid` | registration names a username outside the ADR 0020 Q2b form |
| `UsernameReserved` | registration names a reserved username or an agent identifier (ADR 0020 Q2b; AGT-9) |
| `DisplayNameInvalid` | a display name breaks the ADR 0020 Q3b rules |
| `ServerCreationForbidden` | an account without instance-administrator authority creates a server |
| `ServerNameInvalid` | a server name is empty or longer than 100 code points |
| `NotFound` | the caller cannot see the resource, including a non-member acting on a server (ADR 0020 R6h; see below) |
| `NotAMember` | the target of an action is not a member of the server, such as an appointment of a non-member (ADR 0020 R2a, R6h) |
| `AlreadyMember` | an account that already holds the membership accepts an invitation to that server; the code is not consumed |
| `InvitationExpired` | an invitation is accepted at or after its issuance time plus 24 hours |
| `InvitationAlreadyUsed` | an invitation that already produced a membership is accepted again |
| `InvitationRevoked` | a revoked invitation is accepted |
| `InvitationIssuanceLimitReached` | an account exceeds the invitation-issuance limit |
| `ChannelNameInvalid` | a channel name breaks the ADR 0020 Q9a form |
| `ChannelNameTaken` | a channel name is already used in the server, case-insensitively |
| `LastChannelDeletionForbidden` | deleting a server's only remaining channel is attempted |
| `ServerRequiresAdministrator` | an operation, including account deletion, would leave a server with zero member administrators |
| `MemberRemovalForbidden` | an account without member-removal authority attempts to remove a member |
| `EditWindowExpired` | an edit is attempted at or after 24 hours from the message's creation |
| `MessageTooLong` | a message body exceeds 4,000 code points |

A caller who cannot see a resource gets `NotFound`: a non-member acting on a server, including a non-member
instance administrator and including creating a channel there, and a member acting on a private channel they
cannot see; `Forbidden` is returned only when
the caller can see it but lacks the permission (ADR 0020 R6h; area 3).

## First-release user journeys

1. **Register and sign in.** Once setup has completed, a visitor registers a username, a password, and optionally
   a display name without an invitation, and is signed in (ID-3, AUTH-13; ADR 0020 A4). A duplicate, malformed,
   or reserved username is refused, and the first registrant receives no instance-administrator authority.
2. **Create a server.** An instance administrator creates a named private server, becomes a member holding
   Administrator, and names the first channel, which is non-private (SRV-1, SRV-2; ADR 0020 Q5a, Q9b).
3. **Invite and join.** A member issues an invitation and shares its link or code (SRV-10; ADR 0020 Q7d); a
   signed-in account accepts a valid, unused, unrevoked one and becomes a member. A second acceptance, one at or
   after 24 hours, or one by an existing member fails. Code handling and limits follow "Membership and invitation".
4. **Create a channel.** A member creates a channel, which may be private; a non-member, including a non-member
   instance administrator, fails. Naming, visibility, posting, and private-channel management follow "Channel".
5. **Chat in a channel.** Members with access exchange messages in real time under the delivery rules in
   "Message"; bodies render under MSG-10.
6. **Edit and delete a message.** The author edits strictly before 24 hours and readers see the new text; the
   previous version is retained and visible only to the MSG-2 administrators. At and after 24 hours the UI
   offers no edit and API edits fail. Deletion removes current content and history from the active store and
   leaves a placeholder; backup and restore follow MSG-5 to MSG-8 and MSG-12. Administrator deletion of another
   member's server message and history views are audited.
7. **Direct message.** Any two registered accounts open their single 1:1 conversation, whether or not they share a
   server, and exchange messages; an account may also message itself, and no third account participates.
   Instance administrators can view current contents and previous versions, each view audited, and users
   acknowledge a notice of that access before their first DM (DM-2; ADR 0020 Q6f). Server membership changes do not
   stop direct-message delivery (RT-6).
8. **Refused actions.** Non-administrator server creation, channel creation by a non-member (including a
   non-member instance administrator), duplicate registration, acceptance of an expired, consumed, or revoked
   invitation, and deletion of a server's last channel are each refused without changing state.
9. **Administer the instance.** `concord setup` creates the first instance administrator, and an instance may have
   several; `concord admin grant` and `revoke` appoint and remove them, with removal refused where it would leave a
   server without a member administrator and no session ended (AUTH-13, ADM-8, ADM-9; ADR 0020 Q6a–c).
10. **Administer a server.** A server administrator appoints, demotes, and removes members under ADM-10 and
    ADM-12, and may rename or delete the server; non-administrators cannot remove members, and leaving is
    separate from removal. Any of these that would leave zero member administrators is refused; after another
    member administrator is appointed, the former sole administrator can leave. Messages are retained on leaving
    or removal, rejoining starts at Member, and direct messages are unaffected (SRV-9).
11. **Recover a server with no administrators.** An instance administrator, including a non-member, picks a
    current member to receive Administrator, or makes themselves member and Administrator of a server with no
    members; recovery grants no content access by itself and is audited (ADM-11, ADM-14, AUD-1; ADR 0020 Q6e).
12. **Delete an account.** An account deletes itself after re-entering its password, unless it is the sole member
    administrator of a server; its messages stay attributed to "Deleted account" and its username is never reused
    (ADR 0020 Q15a–c).

## Out of scope

- Authentication mechanics, session or token formats, password policy, and registration conditions beyond
  open access (area 2).
- Role catalogue, permission set, assignment rules, and overrides (area 3).
- Real-time delivery, ordering, replay, and event log retention (area 4).
- API shapes, transport status codes, error payloads, and generated frontend types (area 5).
- Packaging, configuration keys, and deployment topology (area 6).
- Frontend extensibility (area 7).
- Federation protocol, discovery, identity mapping, and trust model (area 8).
- Agents (area 9).
- File uploads, voice, video, horizontal scaling, runtime plugins, and GitLab SSO (ARCH-6, ARCH-7).

## Open questions

Q8 was resolved earlier by the membership decisions and is not listed.

### Part 1 — Needs the user

Answered by ADR 0020: Q1a, Q1b, Q2a–c, Q3a–c, Q5a–c, Q6a–f, Q7a–j (Q7g with A8b, Q7h with A8c), Q9a–c, Q10a–d,
Q11a–g, Q12a–c, Q13b–e, Q13f (with A18a–e), Q14a–g, Q15a–c, Q16b–d, Q16e (with M4d), Q16f (with M4e, M4g, M3c),
Q16g. For Q16f, no database replicas exist in v1, and the frontend holds message bodies only in memory, dropping a
deleted one when its deletion event or a resync arrives.

#### Deferred until after the first release

- **Q4b — Remote identities.** How a federated identity is distinguished from a local one (area 8; ARCH-7).

### Part 2 — Delegated to the implementer (DOC-2)

- Invitation code encoding — must meet SRV-12 (CSPRNG, not derivable, digest-only storage) and carry 128 bits of
  entropy (ADR 0020 Q7b).
- Safe default thresholds for invitation acceptance — separate domain, 15-minute window keyed by client source and
  by account, trusted-proxy source, operator-overridable (AUTH-14; ADR 0020 Q7g).
- Markdown renderer and its pinned version — maintained, enforcing MSG-10 and ADR 0020 Q14b–c in the frontend.
- Per-stream counter serialization against concurrent appends — a lower value always commits before a higher one
  (RT-2).

### Part 3 — Delegated by ADR 0017

Delegated under DOC-2 (ADR 0017). Each choice must meet the constraint stated with it and is recorded with the
implementation's pinned dependencies.

- **Q4a — Identifier representation.** The form of instance-qualified local identifiers (composite key,
  instance-qualified opaque identifier, or another form), provided it meets ID-1.
- **Q7k — Rate-limit configuration keys.** Key names and accepted-value validation for invitation acceptance and
  issuance, following area 2 A8's pattern.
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
used only for the no-content-access and recovery cases. Invitations and setup completion may be constructed
through test-only fixtures where a test is not about issuance or the setup command.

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
   fails with `NotFound` and creates none (ADR 0020 R6h).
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
    Administrator-only capability, then it fails. Real permission names (ADR 0020 Q11a) are area 3's tests.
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
    committed membership for that pair. The invitation route's response is T82.
15. **T15 — Invitation is invalid after 24 hours.** Given an invitation issued at T, when it is accepted at
    T + 24:00:01, then it fails with `InvitationExpired` and creates no membership.
16. **T16 — Creation grants membership, Administrator, and a named channel.** Given an instance administrator,
    when they create server `Ops` and name the first channel `general`, then they are a member holding
    Administrator, which counts as a server administrator, and the server contains that channel, which is
    non-private (ADR 0020 Q9b). An empty server name, or one of 101 code points, fails with `ServerNameInvalid`.
17. **T17 — Last-channel deletion is refused.** Given a server with one channel, when its deletion is attempted,
    then it fails with `LastChannelDeletionForbidden` and the channel remains. The concurrency mechanism is
    delegated (Q9d).
18. **T18 — Any server member may issue an invitation.** Given an ordinary member, when they issue an invitation,
    then an invitation exists for that server and its link carries the code only in the URL fragment (ADR 0020
    Q7d). When the same member issues a 21st invitation within one hour at the default limit, it fails with
    `InvitationIssuanceLimitReached` (ADR 0020 Q7i). Revocation is T83.
19. **T19 — Multiple instance administrators.** Given an instance whose setup established its first
    administrator, when `concord admin grant --username bob` runs, then both can create servers; when
    `concord admin revoke --username bob` runs while Bob is not a sole member administrator, then Bob can no
    longer create servers, Bob's sessions remain valid, and an audit record names "operator" as the actor
    (ADR 0020 Q6b, Q6c).
20. **T20 — A member creates a private channel.** Given a member, when they create a private channel, then it
    exists and is recorded as private; visibility is T22.
21. **T21 — Deployment setup establishes an administrator.** Given a fresh instance, when
    `concord setup --username ops-admin` completes with the password from `--password-stdin`, then exactly one
    instance administrator exists and setup is marked complete; a second run is refused and changes nothing; a run
    interrupted before commit leaves no administrator and can be run again (ADR 0020 Q6a). The username chosen must
    not be reserved.
22. **T22 — Private-channel visibility.** Given a private channel, its creator, an added member, a member holding
    Administrator, and an unadded member, when visibility is checked, then the first three see it and the unadded
    member does not.
23. **T23 — Private-channel membership management.** Given a private channel and two unadded members, when its
    creator adds one and a server administrator adds the other, then both see it; when the creator removes the
    first and the administrator removes the second, then neither does. An added member who tries to add or remove
    someone is refused (ADR 0020 R4b).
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
    Administrator and another member, when the holder appoints the member and confirms, then the member counts as
    a server administrator immediately, with no acceptance step, instance administrator, higher role, or separate
    approval, and an audit record is written; appointing a non-member fails with `NotAMember` (ADR 0020 Q11e).
    *Determinable.*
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
    when the administrator appoints the member and then leaves, then the leave succeeds and the appointee remains
    an administrator (ADR 0020 Q11e). *Determinable.*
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
    one starts a 1:1 conversation, then it exists with both as participants; when either starts one again, the
    same conversation is returned; an account can open a conversation with itself (ADR 0020 Q12a, Q12b).
43. **T43 — Messages accept Markdown.** Given a conversation, when an account sends `**bold**`, a fenced code
    block, a list, a blockquote, and an inline link, then the stored body is the source text and each renders as
    formatted output, with no syntax highlighting; `# Heading`, a table, and a reference-style link render as
    literal text (ADR 0020 Q14b, Q14d, Q14f). Safety is T70, T71, and T74.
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
    transport representation is delegated (Q13a).
51. **T51 — Instance administrators view current DM contents.** Given a conversation between A and B, when an
    instance administrator requests it by naming A and B, then the messages are visible and an audit record is
    written without copying them (T66); no listing or search of conversations exists, and an attempt by the
    instance administrator to delete a DM message they did not author is refused (ADR 0020 Q6d, Q13d).
52. **T52 — Previous versions follow the retention period.** Given the default 90-day period and a version
    superseded at S, the version is available to a designated administrator just before S + 90 days and
    unavailable at exactly S + 90 days; with a configured period of 1 day, availability follows it; a configured
    0 or 3,651 days is rejected (ADR 0020 Q16b).
53. **T53 — Deletion removes current content and history from every read path.** Given an edited message, when
    its author deletes it, then neither the current content nor any previous version is available from the
    active store to the author, an ordinary member, a server administrator, or an instance administrator; a
    "Message deleted" placeholder shows the author and time and no content (ADR 0020 Q13e); its event-log rows
    carry no content (ADR 0020 Q16f). After the deletion event, a connected client no longer
    displays the body; no replica exists (ADR 0020 Q16f).
54. **T54 — A server administrator deletes another member's message.** Given a server administrator and another
    member's channel message, when the administrator deletes it, then its content and history are unavailable in
    the active store and an audit record is written without content (T68); a non-member instance administrator's
    attempt is refused, and an attempt by any administrator to edit the message is refused (ADR 0020 Q13b, Q13c).
55. **T55 — Restored backups reapply deletions before exposure.** Given a Concord-controlled backup containing a
    deleted message and its previous versions, when it is restored, then users cannot access that content before
    or after the deletion ledger is reapplied. The ledger is read from a protected store outside the restored
    database, and restoring the database or handling its backups gives no write access to it or ability to
    discard it. Exposure waits until the hash chain is unbroken, the ledger reaches past the backup point, and no
    named target remains; an unavailable, broken, or short ledger refuses exposure and restore mode keeps
    refusing user traffic with `503` (MSG-7, MSG-8; ADR 0020 Q16d, area 4 M4b, M4c).
56. **T56 — Default backup retention is 90 days.** Given the default configuration, when the backup retention
    period is read, then it is 90 days; a configured 7 or 365 is accepted and 6 or 366 is rejected (ADR 0020
    Q16c). (Configuration test.)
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
    content action is attempted, then they do not count and are refused with `NotFound` (ADR 0020 R6h);
    recovery grants no content access. *Determinable.*
61. **T61 — Departure clears a private-channel grant.** Given two added members with explicit grants, when one
    leaves and the other is removed, then each grant is cleared at that moment, and after rejoining with a new
    invitation neither can see or send until the creator (while they have access) or a server administrator adds
    them again. A creator who leaves and rejoins cannot manage the channel unless added like anyone else
    (ADR 0020 Q10a–c).
62. **T62 — An instance administrator recovers a server with no administrators.** Given a server with members but
    no server administrators (fixture), when an instance administrator, including a non-member, invokes recovery,
    then it lists the members by display name and username only, the picked member receives Administrator and can
    exercise the ADM-4 powers, the actor gains no membership or content access, and the action is audited (T69).
    Given a server with no members, when an instance administrator recovers it by choosing themselves, then they
    become its member holding Administrator (ADM-14; ADR 0020 Q6e). *Determinable.*
63. **T63 — Recovery does not relax the invariant.** Given a server with exactly one member administrator, when
    leaving, removal, role removal, or demotion would leave zero, then it is refused with
    `ServerRequiresAdministrator` even though recovery exists. A non-member instance administrator never counts.
64. **T64 — An invitation code never appears in a log or a referrer.** Given an invitation whose code the test
    knows, when it is issued, accepted, refused, and presented after expiry, and delivered as a link with the code
    in the URL fragment, then no application log, access log, error body, crash report, metric label, or audit
    record contains the code or a reversible form of it, no request the page sends to a server carries it, and no
    cross-origin request from the invitation page carries it in `Referer` (SRV-13; ADR 0020 Q7d). *Determinable.*
65. **T65 — Invitation acceptance uses a separate rate-limit domain.** Given test-supplied registration, sign-in,
    and acceptance limits over the default windows (1 hour, 15 minutes, 15 minutes), when the acceptance limit for
    one account is exhausted, then that account's next acceptance is refused and the code is not consumed, while
    registration, sign-in, and another account's acceptance from a different source still succeed; when either of
    the other domains is exhausted, acceptance still succeeds within its own budget; once the 15-minute window
    slides past the earliest attempt, acceptance succeeds again (AUTH-14; ADR 0020 Q7f, Q7g). The source rule is
    T76. *Determinable.*
66. **T66 — Instance-administrator DM access is audited.** Given a conversation, when an instance administrator
    views its current contents, then an audit record holds an identifier, the time, the actor, the action, the
    target type and identifier, and the outcome, and contains no message content, credential, or session value
    (ADR 0020 Q13f, area 2 A18e). *Determinable.*
67. **T67 — Administrator access to previous versions is audited.** Given an edited server message and an edited
    direct message, when a server administrator views the first's previous version and an instance administrator
    the second's, then each produces a record naming the actor, the message, the action, the time, and, for the
    server message, the server, without the previous version; an ordinary member's refused attempt produces a
    record with outcome "denied" (ADR 0020 Q13f). *Determinable.*
68. **T68 — Deletion of another member's server message is audited.** Given a server administrator and another
    member's message, when the administrator deletes it, then the deletion succeeds and a record names the actor,
    the message, the server, the action, and the time, without content. *Determinable.*
69. **T69 — Server recovery is audited.** Given a server with no administrators, when an instance administrator
    restores one, then a record names the actor, the server, the action, the time, and the outcome, without
    channel or message content (ADR 0020 Q6e, Q13f). *Determinable.*
70. **T70 — Raw HTML is escaped and displayed as text.** Given raw HTML, including a script element and an
    event-handler attribute, in a channel message, a direct message, and a previous version, when each is
    rendered in the frontend, then nothing authored in the body is interpreted as markup and the body appears as
    escaped text, not rejected (ADR 0020 Q14e). *Determinable.*
71. **T71 — Only `http`, `https`, and `mailto` links become navigable.** Given links with those schemes and a
    disallowed one such as `javascript:`, `data:`, or `vbscript:`, when rendered, then only the three approved
    schemes produce navigable links, and each disallowed link appears as its literal source text (ADR 0020 Q14c).
    *Determinable.*
72. **T72 — Users are told instance administrators can access DMs.** Given an account that has never sent a DM,
    when it tries to send its first, then it must first acknowledge the notice "Instance administrators can read
    direct messages. Each access is recorded.", and every DM conversation header shows that notice (ADR 0020 Q6f).
    *Determinable.*
73. **T73 — A creator who counts as a server administrator cannot be revoked.** Given one private channel whose
    creator holds Administrator and another whose creator is a member instance administrator, when a server
    administrator attempts to revoke either creator's access, then the attempt is refused or has no effect and
    each creator can still see and manage the channel. When the first creator is then demoted to Member, they
    still manage the channel, and a subsequent revocation of their access succeeds (ADR 0020 Q10d).
74. **T74 — Markdown image syntax loads no remote image.** Given image syntax pointing at a remote `https` URL and
    another pointing at a `javascript:` URL, when rendered, then no request is made to either, the first renders as
    a link labelled with its alt text, and the second renders inert (ADR 0020 Q14c). *Determinable.*
75. **T75 — An invitation code is stored only as a digest.** Given a fixture invitation whose code the test knows,
    when the stored record is read, then it contains neither the code nor a reversible form but does contain the
    SHA-256 of the code, and acceptance with the code succeeds while a different code fails (ADR 0020 Q7c).
    *Determinable.*
76. **T76 — The rate-limit source is established through the trusted proxy chain.** Given test configuration with
    trusted proxy `10.0.0.5`, when two requests from that peer carry `X-Forwarded-For` values ending in different
    untrusted client addresses, then each counts against the rightmost untrusted address; when a request from an
    untrusted peer carries `X-Forwarded-For`, or the header is missing, malformed, or all-trusted, then the socket
    peer address is the key, so an untrusted requester cannot mint a fresh key per attempt (ADR 0020 Q7h, area 2
    A8c). The proxy chain is simulated; no real network is used. *Determinable.*
77. **T77 — Audit records survive a process restart.** Given each audited action — instance-administrator DM
    view, administrator previous-version view, deletion of another member's server message, and server recovery —
    when the action completes and the process restarts against the same isolated PostgreSQL test store, then each
    record is still readable. An action whose record cannot be written fails and changes no state (AUD-4, AUD-5).
    *Determinable.*
78. **T78 — Restore completes its corrections before exposure.** Given a backup containing an expired previous
    version, a session, an outstanding invitation, and an account whose password changed after the backup point,
    when it is restored and the exposure gate is evaluated, then none of that history is visible, every restored
    session and invitation is invalid, every account must sign in again, the changed-password account's sign-in is
    refused until an operator reset with either password, and exposure is refused until the deletion and retention
    corrections are verified (MSG-8, MSG-12; ADR 0020 Q16e, Q16g). *Determinable.*
79. **T79 — Concurrent invitation acceptance admits one membership.** Given one unused invitation and two
    accounts accepting it concurrently against a local, isolated PostgreSQL database, when both run, then exactly
    one membership is created, the first to commit wins, the other attempt is refused and changes no state, and a
    fresh transaction reads exactly one membership (ADR 0020 Q7f). *Determinable;* the refusal identifier is
    delegated (Q7l).
80. **T80 — A server administrator demotes an administrator to Member.** Given two member administrators, when
    one demotes the other and confirms, then the target keeps the membership, holds Member, no longer counts as a
    server administrator, is not asked to accept, and an audit record is written; the actor remains one. When the
    only member administrator would be demoted, the attempt fails with `ServerRequiresAdministrator` and the
    position is unchanged. Demoting a member instance administrator leaves them a server administrator
    (ADR 0020 Q11c, Q11e). *Determinable.*
81. **T81 — Username and display-name rules.** Given account `alice`, when registrations use `Alice`, `ab`, a
    33-character name, `bob.`, `-bob`, `admin`, and `bob`, then `Alice` fails with `UsernameAlreadyTaken`, `ab`,
    the 33-character name, `bob.`, and `-bob` fail with `UsernameInvalid`, `admin` fails with `UsernameReserved`,
    and `bob` succeeds with display name `bob`. A display name of 65 code points, or one that is only whitespace,
    fails with `DisplayNameInvalid`; another account cannot change Bob's display name, and Bob cannot change
    `bob` (ADR 0020 Q2a–c, Q3a, Q3b).
82. **T82 — An existing member's acceptance is refused without consuming the code.** Given a member M of server
    S and an unused invitation to S, when M accepts it, then it fails with `AlreadyMember`, M still holds one
    membership, and a non-member then accepts the same invitation successfully (ADR 0020 Q7f, Q7j).
83. **T83 — Invitation revocation.** Given an invitation issued by member I, when another ordinary member tries to
    revoke it, then the attempt is refused; when I revokes it, a later acceptance fails with `InvitationRevoked`;
    a second invitation is revoked by a server administrator with the same result (ADR 0020 Q7e).
84. **T84 — Server rename and deletion.** Given a server with channel messages, when an ordinary member tries to
    rename or delete it, then both are refused; when a server administrator renames it, the new name is shown;
    when they delete it without typing the matching name, nothing changes; when they type the name, the server,
    its channels, and its messages are gone from the active store, a ledger entry and an audit record exist, and
    no `ServerRequiresAdministrator` or `LastChannelDeletionForbidden` refusal arises (ADR 0020 Q5c).
85. **T85 — Channel naming and management.** Given a server with channel `general`, when a member creates
    `General`, `dev ops`, an 81-character name, and `dev-ops`, then `General` fails with `ChannelNameTaken`, the
    next two fail with `ChannelNameInvalid`, `dev-ops` succeeds, and channels are listed `dev-ops`, `general`.
    The creator of `dev-ops` and a server administrator may each rename it; an ordinary member who did not create
    it is refused; a private channel cannot be changed to non-private (ADR 0020 Q9a, Q9c, R4i).
86. **T86 — Account deletion.** Given account D, the sole member administrator of server S, when D deletes itself
    with the correct password, then it fails with `ServerRequiresAdministrator`; after another member is
    appointed, deletion succeeds: D's memberships and sessions end, D's channel messages remain attributed to
    "Deleted account", D's DM partner still reads the conversation, and a new registration of D's username fails
    (ADR 0020 Q15a–c). A wrong password refuses deletion.
87. **T87 — Message length limit.** Given a channel, when a member sends a body of 4,000 code points, then it
    succeeds; a body of 4,001 code points fails with `MessageTooLong` and nothing is stored (ADR 0020 Q14a).

## Acceptance criteria

- [ ] Registration is refused until setup completes and open afterwards; the first registrant is never promoted.
- [ ] Usernames are case-insensitive, 3–32 characters in the ADR 0020 Q2b form, never reserved, immutable, and
  never reused; registration with a username already held fails and creates no account.
- [ ] Two accounts on one instance can hold the same display name; a display name defaults to the username.
- [ ] An account can belong to multiple servers and holds at most one membership per server, including under a
  concurrent second write.
- [ ] An instance administrator who creates a server becomes a member holding Administrator and names the first,
  non-private channel; an account without instance-administrator authority cannot create a server.
- [ ] A server administrator can rename a server and delete it after typing its name; deletion removes its
  messages under MSG-4 and is audited.
- [ ] Every server's ladder has exactly Member and Administrator; Administrator counts as a server administrator,
  Member does not, and a higher position holds every permission of a lower one.
- [ ] A member instance administrator is a server administrator with the ADM-4 powers without appointment; a
  non-member instance administrator is not and gains no server content access.
- [ ] An instance administrator, including a non-member, can restore a server administrator to a server with none
  by picking a member, or by joining a server with no members; recovery grants no content access, does not relax
  the invariant, and is audited.
- [ ] An instance can have multiple administrators; `concord setup` creates the first, and `concord admin grant`
  and `revoke` appoint and remove them subject to ADM-9.
- [ ] Any server member can issue an invitation, up to 20 per hour by default; the issuer or a server
  administrator can revoke one.
- [ ] An invitation code carries 128 bits of CSPRNG entropy and is stored only as its SHA-256 digest.
- [ ] One invitation produces at most one membership, including under concurrent acceptance; a second acceptance
  is refused and changes no state; an existing member's acceptance fails with `AlreadyMember` without consuming
  the code.
- [ ] An invitation is accepted before 24 hours from issuance and refused at or after 24 hours.
- [ ] Invitation acceptance is rate limited in its own configurable domain, keyed by client source and account,
  with the source taken through the trusted proxy chain, so an untrusted request cannot choose the key.
- [ ] An invitation code never appears in a log Concord writes, and a link carries it only in the URL fragment.
- [ ] A member can create a channel, including a private one; a non-member, including a non-member instance
  administrator, cannot. A server always has at least one channel, and deleting the last is refused.
- [ ] Channel names follow ADR 0020 Q9a and are unique per server; channels are listed alphabetically.
- [ ] Non-private channels are visible to and writable by every member.
- [ ] A private channel is visible to and writable by its creator unless revoked, explicitly added members, and
  every server administrator.
- [ ] The creator (while they have access) and server administrators can add and remove private-channel members.
- [ ] A server administrator can revoke and restore a non-administrator creator's access; a revoked creator
  cannot manage the channel and regains management on restoration; a creator who counts as a server
  administrator cannot be revoked, and becomes revocable on losing that status.
- [ ] When the creator leaves, server administrators control the channel collectively with no automatic
  transfer.
- [ ] An explicit private-channel grant is cleared when the added member leaves or is removed.
- [ ] A server administrator can appoint another member as a server administrator immediately without
  acceptance, and can demote an Administrator to Member while keeping the membership; both are audited.
- [ ] Only server administrators can remove members, without a reason, including another administrator while one
  member administrator remains; a non-administrator's attempt is refused, and a non-member instance administrator
  cannot remove.
- [ ] A server never exists with zero member administrators: leaving, removal, role removal, demotion, or account
  deletion that would cause it is refused with `ServerRequiresAdministrator`; after another member administrator
  is appointed, the former sole administrator can leave.
- [ ] Existing messages remain after a member leaves or is removed; rejoining needs a new invitation and starts at
  Member; direct messages are unaffected by membership changes.
- [ ] Any two registered users can start a 1:1 direct-message conversation without sharing a server; each pair has
  one reused conversation, it has exactly two participant slots (which may hold the same account, for
  self-messaging) and no third account can access it; no user
  blocking exists.
- [ ] Message bodies of at most 4,000 code points accept Markdown or plain text and render under MSG-10 and
  ADR 0020 Q14b–c with a pinned maintained renderer.
- [ ] An author can edit and delete their own message; edits are visible, previous versions retained, and
  deletions leave only a content-free placeholder.
- [ ] An edit strictly before 24 hours succeeds; at and after 24 hours the UI offers no edit affordance and the
  API refuses with `EditWindowExpired`.
- [ ] Previous versions are visible only to server administrators for server messages and to instance
  administrators for direct messages; a non-administrator author cannot view them.
- [ ] Previous versions are retained for a configurable period, 90 days by default, measured from supersession,
  and are then unavailable.
- [ ] Deletion removes current content and all previous versions from every actor's active-store read path;
  Concord-controlled backups (90 days default) are the only approved exception.
- [ ] A restore does not expose data until the MSG-8 steps complete, and an unavailable, broken, or short ledger
  refuses exposure; accounts whose password changed after the backup are locked until an operator reset.
- [ ] Instance administrators can view current DM contents by naming the two accounts, and users acknowledge a
  notice that they can.
- [ ] Each audited action produces a durable record with the ADR 0020 Q13f fields, without content or secrets;
  the action fails if its record cannot be written.
- [ ] A revoked or ended session's open WebSocket connections close without waiting for revalidation, while a
  lost resource authorization stops only that resource's delivery (WS-8, WS-9; mechanics area 4).
- [ ] An instance-qualified reference never resolves to a local entity with the same identifier.

## Dev plan

Stages 1–6 cover the domain layer only. Integration with storage, authentication, roles, API, and real-time
delivery follows areas 2–5.

1. Define the domain entities and instance-qualified identity: instance, account, server, membership,
   invitation, channel, role ladder, direct-message conversation, and message (T11).
2. Enforce registration, username and display-name rules and uniqueness, account deletion, multiple memberships
   with at most one per server, and the member-administrator invariant on leaving, removal, role removal,
   demotion, and account deletion (ADM-9). Implement removal by server administrators without a reason, demotion
   to Member, and recovery with its audit record (ADM-10 to ADM-12, ADM-14, AUD-1). Retain messages on departure,
   require a new invitation and Member to rejoin, and leave direct messages unaffected (T1–T3, T13, T14, T31–T33,
   T35–T41, T62, T63, T69, T80, T81, T86).
3. Enforce administrator-only server creation, server naming, rename, and deletion, multiple instance
   administrators, setup before registration with no promotion, creator membership and Administrator with a named
   non-private first channel, the two-position ladder, membership-conditioned instance-administrator status, the
   at-least-one-channel invariant, member channel creation and naming, and the non-private and private channel
   visibility, posting, management, revocation, and grant-clearing rules (SRV-1 to SRV-8; T4–T6, T16, T17,
   T19–T29, T57–T61, T73, T84, T85).
4. Enforce single-use, revocable invitations valid before issuance plus 24 hours with an injected clock, issuance
   by any member within the issuance limit, CSPRNG codes stored only as digests, code secrecy in logs and
   referrers, the already-member refusal, and a separate acceptance rate-limit domain keyed through the trusted
   proxy chain (SRV-10 to SRV-13, AUTH-14; T7, T8, T15, T18, T64, T65, T75, T76, T79, T82, T83).
5. Enforce the 24-hour author edit window in the UI and API, the message length limit, previous-version
   retention and visibility, deletion scope and placeholder, administrator deletion, audit durability and
   coupling, the backup exception and restore gate, the DM disclosure, MSG-10 rendering with a pinned renderer,
   and 1:1 direct messages with no blocking (MSG-1 to MSG-10, MSG-12, DM-1, DM-2, AUD-1 to AUD-5; T9, T12,
   T42–T56, T66–T68, T70–T72, T74, T77, T78, T87).
6. Enforce role inheritance across Member and Administrator (T10, T59), and server-administrator appointment
   with confirmation and audit (T30, T34).
