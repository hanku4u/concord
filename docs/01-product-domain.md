---
status: proposed
description: Defines Concord's first-release domain — instance, account, server, membership, channel, direct message, message, ordered role, and the agent entities — with decisions, journeys, open questions, and tests.
---

# 01 Product and domain model

## Purpose

This document defines the vocabulary and first-release behaviour of Concord's product domain: the entities, the
journeys the approved decisions produce, the domain errors, and what remains open. Decisions are recorded in
ADR 0016 and cited here by ID, answers to this document's questions are recorded in ADR 0020 and cited by question
ID (for example "ADR 0020 Q2a"), and ADR 0021's review decisions are cited by their ADR 0016 IDs or as "ADR 0021";
where ADR 0021 revises ADR 0020 (A1d, M4b, M4c), ADR 0021 wins. This document does not restate them and contradicts
none. Nothing here authorizes implementation (DOC-1). Transport, storage schema, authentication mechanics, the
permission catalogue, and real-time delivery mechanics belong to the later specifications listed under "Out of
scope".

## Confirmed decisions

Governing decisions (ADR 0016):

- **Instance and identity:** ARCH-5 (one deployment, one instance), ID-1 (instance-aware identity), ID-2 (unique
  username, non-unique display name), ID-3 (open registration), ID-4 (many servers, one membership each).
- **Registration and sign-in:** AUTH-1 (local username and password), AUTH-13 (setup before registration; no
  promotion), AUTH-14 (separate rate-limit domains).
- **Instance administrators:** ADM-6 (separate, membership-conditioned authority), ADM-7 (only they create servers),
  ADM-8 (operator-command appointment and removal), ADM-11 (recovery), ADM-14 (what recovery grants), ADM-15 (only
  usable administrators count for recovery), ADM-15a (recovery targets must be usable; ADR 0021).
- **Server roles and administration:** ADM-1 to ADM-3 (two-position ladder), ADM-4 (administrator powers), ADM-5
  (how positions are reached), ADM-9 (member-administrator invariant), ADM-10 (appointment and demotion), ADM-12
  (removal), ADM-13 (losing status filters events).
- **Servers, channels, invitations:** SRV-1 to SRV-11 (servers, channels, private channels, grants, membership,
  invitations), SRV-12 (CSPRNG code stored as digest), SRV-13 (code never logged; link conditions), SRV-14
  (departing issuers' invitations die; administrator listing).
- **Messages:** MSG-1 (24-hour edit window), MSG-2 (previous-version visibility), MSG-6 (administrator deletion),
  MSG-10 (rendering policy).
- **Message retention and deletion:** MSG-3 (history retention, 90 days default), MSG-4 (deletion scope), MSG-5
  (backup exception, 90 days default), MSG-7 (deletion ledger), MSG-8 (restore pre-exposure steps), MSG-9 (post-backup
  password rollback), MSG-12 (ledger records password changes; restore locks those accounts), MSG-13 (ledger also
  records channel and account deletion, deactivation and reactivation, instance-administrator grants and revokes, and
  removing an agent from a channel), with the ledger write order, anchoring, and restore-required mode of ADR 0021.
- **Direct messages:** DM-1 (any two accounts; no blocking), DM-2 (administrator view and disclosure).
- **Administrator audit:** AUD-1 (audited actions), AUD-2 (record fields; no content or secrets), AUD-3
  (durable), AUD-4 (written with the action; failure fails the action), AUD-5 (stored in PostgreSQL).
- **Real-time delivery:** RT-1 to RT-7 and WS-8, WS-9 (owned by area 4; summarized in "Message").
- **Agents:** AGT-3 (server administrators manage agents), AGT-9 (agent identifiers are reserved usernames),
  AGT-10 (agent tags), AGT-12 (who may delete an agent reply), AGT-23 (account deletion removes acknowledgements)
  — owned by area 9.
- **Answers:** ADR 0020 answers every first-release question this document asked (see "Open questions"), and
  ADR 0021 settles the review's decisions (MSG-13, SRV-14, ADM-15, ADM-15a, revised Q9c, and the
  conversation-start limit).

Delegated choices that touch this domain are listed under "Open questions", parts 2 and 3.

## Domain model

### Instance

An instance is one independently operated Concord deployment (ARCH-5). In the first release one backend process
and one PostgreSQL database serve exactly one instance (ARCH-2, ARCH-3). The instance is the boundary for
accounts, usernames, servers, channels, direct messages, invitations, and the event log. A later federation layer
connects instances; the first release exchanges no data between them (ARCH-7).

An instance has an identity that qualifies every entity it owns. The operator sets it at setup as a lowercase DNS
name, normally the public host; it never changes and is never derived from a request (ADR 0020 Q1a). Setup takes
it as `--instance-identity <dns-name>`, required, and refuses a value that is not a lowercase DNS name with
`InstanceIdentityInvalid` (flag and error name delegated, DOC-2). Its display name is operator-configurable and
defaults to the identity (ADR 0020 Q1b).

An instance may have several instance administrators. Setup, `concord setup --username <name> --instance-identity
<dns-name>`, creates the first in one transaction, writes the ledger's genesis anchor (ADR 0021), and refuses a
re-run once complete (AUTH-13; ADR 0020 Q6a). Appointment and removal are `concord admin grant --username <name>`
and `concord admin revoke --username <name>` (ADM-8; ADR 0020 Q6b); each is ledgered (MSG-13) and audited (ADR 0020
A18a). Removal that would leave a server without a member administrator is refused with
`ServerRequiresAdministrator`, the one identifier for every ADM-9 refusal, operator commands included; removal does
not end the account's sessions, because authority is re-evaluated on each check (ADR 0020 Q6c). Instance
administrators have no powers beyond the confirmed ones (ADR 0020 Q6d).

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
  `reactivate`; deactivation blocks sign-in and ends every session. Both are audited (ADR 0020 Q15a, A18a) and
  ledgered, so a restore reapplies them (MSG-13). A deactivated account keeps its memberships and positions and
  still counts under ADM-9's refusal rule, but not when deciding whether a server needs recovery (ADM-15).
- **Deletion.** An account may delete itself after re-entering its password; a wrong password fails with
  `CurrentPasswordIncorrect` (area 2's identifier), and each re-entry counts against the sign-in limit for that username
  (ADR 0021). Deletion fails with `ServerRequiresAdministrator` while the account is the sole member administrator of
  any server (ADM-9; ADR 0020 Q15a), and with `InstanceAdministratorDeletionForbidden` (name delegated, DOC-2) while it
  holds instance-administrator authority, because that authority is removed only by operator command (ADM-8); the
  operator revokes it first. Deletion ends its memberships, invalidates every unaccepted invitation it issued (SRV-14),
  keeps its messages attributed to "Deleted account", leaves its DMs to the other participant, removes its sessions,
  credentials, and agent-notice acknowledgements, and clears its display name (ADR 0020 Q15b; AGT-23). It is ledgered,
  so a restore reapplies it (MSG-13). Its username is never reused (ADR 0020 Q15c). A deleted account is no longer a
  registered account, so starting a new conversation with it fails with `NotFound` (DM-1); the existing conversation
  becomes read-only: the other participant keeps its history, and a send is refused with `ConversationReadOnly` (ADR
  0021 Q15d).

### Instance-aware identity

Every reference to an account, server, channel, message, or direct-message conversation is qualified by the instance
that owns it (ID-1). In the first release every such entity is local, so a local identifier is unique only within
its instance: identifier 7 on instance A and identifier 7 on instance B denote different entities. The
representation is 22 base64url characters over 128 random bits (Q4a, chosen at `03` stage 1); remote identities are
deferred (Q4b). No federation protocol or remote-identity handling is defined here.

### Server

A server is a private container with a member roster, at least one channel, and one ordered role ladder (SRV-1,
SRV-2, ADM-1). Only an instance administrator can create one, without limit (ADM-7; ADR 0020 Q5b); any other
account's attempt fails with `ServerCreationForbidden`. A server name is required, 1–100 code points, and not unique
(otherwise `ServerNameInvalid`; ADR 0020 Q5a); it is counted after NFC normalization and trimming, and control and
format characters are refused, as for display names (delegated, DOC-2, following Q3b). The creator becomes a member
holding Administrator and names the first channel, which is non-private with `general` suggested (SRV-1, SRV-2;
ADR 0020 Q9b). Only members can read or operate a server; a non-member instance administrator is refused like any
other non-member (ADM-6), apart from recovery (ADM-11, ADM-14). A server always retains at least one member
administrator (ADM-9).

A server administrator may rename the server, or delete it after typing its name to confirm; any other member
fails with `Forbidden`, and a typed name that does not equal the current name, compared after the same
normalization, fails with `ServerNameConfirmationMismatch` and changes nothing (name delegated, DOC-2). Deletion
deletes every message in it under MSG-4, records the deletion in the ledger, and is audited; ADM-9 and SRV-2 stop
applying once the server no longer exists (ADR 0020 Q5c, A18a).

### Membership and invitation

Membership relates one account to one server (ID-4). It grants access to the server, its non-private channels,
the private channels the member may see (SRV-5), and in the first release the right to create channels (SRV-3).
Every member holds exactly one ladder position at all times (ADR 0020 Q11g). Membership is obtained only by
accepting an invitation, apart from the creator's automatic membership (SRV-10) and recovery of a server with no
members (ADM-14); registration never creates one.

- **Leaving and removal.** A member may leave; only server administrators may remove members, without a reason
  (ADM-12). Both, and demotion (ADM-10), are refused with `ServerRequiresAdministrator` when they would leave no
  member administrator (ADM-9). A non-administrator's removal attempt fails with `MemberRemovalForbidden`,
  as does an administrator's attempt to remove themselves, since leaving is how they exit (ADR 0020 R6f); an
  administrator may demote themselves, subject to ADM-9 (ADR 0020 R6g). Removals, appointments, and demotions are
  audited (ADR 0020 A18a). Leaving or removal invalidates every unaccepted invitation the departing member issued
  (SRV-14). Messages are retained, rejoining needs a new invitation and starts at Member, and direct messages are
  unaffected (SRV-9). Beyond ADM-9 and ADM-12 there are no restrictions among administrators, and there is no
  role removal separate from demotion (ADR 0020 Q11c, Q11d).
- **Invitation lifecycle.** An invitation leads to one server and may be accepted once (SRV-11). The first
  successful acceptance creates exactly one membership and consumes it; a later acceptance fails with
  `InvitationAlreadyUsed`, and when two race the first to commit wins (ADR 0020 Q7f). An invitation issued at
  time T is valid before T + 24 hours and fails with `InvitationExpired` at exactly T + 24 hours and after. An
  account that is already a member fails with `AlreadyMember` (ADR 0020 Q7j). A refused acceptance, for rate
  limit, expiry, or already-member, does not consume the code (ADR 0020 Q7f). Any server member may issue
  invitations, and that remains the policy (SRV-10; ADR 0020 Q7a). The issuer or any server administrator may
  revoke one, after which acceptance fails with `InvitationRevoked`; any other member fails with `Forbidden`.
  Invitations are never targeted, and an expired one is replaced by issuing a new one (ADR 0020 Q7e). When the
  issuer leaves, is removed, or deletes their account, every unaccepted invitation they issued becomes invalid in
  the same transaction, and a later acceptance fails with `InvitationRevoked` (SRV-14; reuse of that identifier
  delegated, DOC-2). A code that matches no stored digest, including a malformed one, fails with
  `InvitationNotFound` (name delegated, DOC-2) and counts against the acceptance limit like any other attempt.
- **Listing.** A server administrator can list the server's outstanding invitations — unaccepted, unrevoked, and
  unexpired — showing each one's issuer and its creation and expiry times, never the code or its digest, and can
  revoke any of them from the list (SRV-14). Any other member fails with `Forbidden`; a non-member gets `NotFound`.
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
than the last (ADR 0020 Q9c); any other member who can see it fails with `Forbidden`. Deleting a channel deletes
every message in it under MSG-4, removes its agent assignments and private-channel grants, writes one ledger entry
for the channel, whose reapply deletes every message in it, and is audited (ADR 0021 Q9c; MSG-13; ADR 0020
A18a). A channel cannot switch between private and non-private, and no operation changes it (ADR 0020 R4i).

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
acceptance step, after the acting administrator confirms; appointing a non-member fails with `NotAMember`, and
appointing a member who already holds Administrator succeeds without change and writes no audit record (delegated,
DOC-2). A non-administrator's appointment or demotion attempt fails with `Forbidden`. A demotion is not put to the
target, who learns of it through the membership event. Both are audited (ADR 0020
Q11e).

A server administrator is a member holding Administrator, or an instance administrator who is a current member
(ADM-6); every such status carries the ADM-4 powers. Demoting a member instance administrator changes nothing,
because their status comes from instance authority (ADR 0020 Q11c). Instance-administrator authority is
deployment-wide, granted and removed only by operator command (ADM-8), and evaluated beside the ladder.

Recovery of a server with no administrator follows ADM-11, ADM-14, and ADM-15 (ADR 0020 Q6e). Its precondition is
that the server has no usable member administrator: a member administrator whose account is deactivated or
restore-locked does not count, so a server whose only administrator is deactivated or locked can be recovered
(ADM-15). The precondition is read from current state and re-checked inside the recovery transaction; when a usable
member administrator exists, recovery fails with `RecoveryNotRequired` (name delegated, DOC-2) and changes nothing.
ADM-9's refusal rule still counts every member administrator, deactivated or locked included. It lists the server's
current members by display name and username only, with no content; the acting instance administrator picks one, who
receives Administrator. The picked member must be usable: recovery cannot grant Administrator to a deactivated or
restore-locked member, and such a pick fails with `RecoveryTargetUnusable` and changes nothing (ADR 0021 ADM-15a);
the usability check is re-read inside the recovery transaction with the precondition. When the server has no members,
or has members of whom none is usable, the acting instance administrator may make themselves its member and
Administrator (ADM-14; ADR 0021 ADM-15a), and a self-join while any member is usable fails with
`RecoveryTargetUnusable`; these are the only cases in which recovery confers membership. Only the new
position, any membership it created, and the audit record remain afterwards.

### Direct message

A direct-message conversation is a private 1:1 conversation on one instance with exactly two participant slots,
which may hold the same account: each pair of accounts, or one account with itself, has exactly one, which is
reused (ADR 0020 Q12a, Q12b).
Any two registered accounts may start one without sharing a server, and no blocking exists (DM-1). Because the
peer is named by username, starting a conversation reveals whether that username exists, so starting is rate
limited per account to 30 per hour by default (operator-configurable; area 6 owns the key) and a refused start is
`rate_limited` and creates nothing. Every start counts, including a repeat start that returns the existing
conversation; reading a conversation by its identifier is not a start (ADR 0021; area 5 owns the operations). Group
conversations are not in the first release. Apart from instance-administrator access (DM-2), its messages are
available only to its participants. Previous versions of DM messages are visible only to instance administrators
(MSG-2). Each account's last-read position is tracked per channel and per conversation and never shown to others
(ADR 0020 Q12c). Direct messages are instance-local and not federated.

An instance administrator views a DM by naming the two accounts, with no listing or search, and each view is
audited; they receive no live DM events and may not delete DMs (ADR 0020 Q6d, Q13d). The notice "Instance
administrators can read direct messages. Each access is recorded." appears permanently in every DM header and as
an acknowledgement required before the account's first DM (ADR 0020 Q6f).

### Message

A message is a text body written by one account in one channel or one direct-message conversation, recorded with the
time it was written; an agent reply is a channel message written by an agent instead (see "Agents"). A channel message
is available to accounts that can access the channel; a direct message to the conversation's participants.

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
  administrators, may delete another member's server message (MSG-6; ADR 0020 Q13b), with one exception: the
  tagging user may also delete an agent's reply to their message (AGT-12, owned by area 9); any other attempt fails
  with `Forbidden`; no administrator may edit
  another account's message (ADR 0020 Q13c). A deleted message leaves a "Message deleted" placeholder showing its
  author and time but no content (ADR 0020 Q13e). An edit and a delete of one message are serialized: if the
  delete commits first the edit fails with `NotFound`, otherwise the delete removes both versions (ADR 0020 M4e).
  Message identifiers are never reused.
- **Audit.** Each administrator view of DM contents or a previous version, each deletion of another member's server
  message, and each recovery is audited under AUD-1 to AUD-5. ADR 0020 A18a adds the other audited actions this
  document names: role changes, member removals, private-channel access changes, channel and server deletion,
  instance-administrator grants and revokes, deactivation and reactivation, and every restore. Records are kept 1
  year (at least 90 days), read by instance administrators through a read-only page, hold the A18e field set, and
  refused attempts are recorded with outcome "denied" (ADR 0020 A18a–e, owned by area 2).
- **Retention.** Previous-version retention accepts 1–3,650 days; a version's age runs from the moment a newer
  version replaced it, and it expires at exactly the end of the period (MSG-3; ADR 0020 Q16b).
- **Backup and restore.** Deleted content may remain only in Concord-controlled backups (MSG-5), kept 90 days,
  configurable from 7 to 365, and deleted by the backup tooling after that; the supported minimum is a daily
  `pg_dump` in custom format (ADR 0020 Q16c, O5a, O5f). The ledger is an append-only, hash-chained JSON-lines
  store outside the database and its backups, holding identifiers and times and never content (MSG-7; ADR 0020
  Q16d, M4b). It records message, channel, server, and account deletion, password changes, deactivation and
  reactivation, instance-administrator grants and revokes, and removing an agent from a channel (MSG-12, MSG-13;
  ADR 0021 AG15). Each ledgered transaction, after
  all authorization and validation, records its ledger sequence and the ledger head in the database, appends the
  entry with a durable acknowledgement, and then commits; a refused action writes no entry, and crash
  reconciliation resolves pending entries against the database's recorded sequence, never by whether the target
  exists (ADR 0021; area 4/6). Every backup therefore carries its anchor, and `concord setup` writes a genesis
  anchor. A restore runs `concord restore`, which refuses user traffic with `503` until it has verified the ledger,
  reapplied every entry after the restored anchor, enforced retention, invalidated every session and invitation,
  locked affected accounts, and verified the result, including that every reapplied target is in its post-action
  state (MSG-8; ADR 0020 M4d; ADR 0021). At every start the backend enters the same restore-required mode when the
  ledger's committed tail is ahead of the database's anchor or a restore-in-progress flag is set, so a manual
  `pg_restore` is gated too (ADR 0021). Every account whose password changed after the backup is locked until an
  operator reset with a single-use one-time password, so an old password never authenticates again; a reset does
  not reactivate a deactivated account (MSG-9, MSG-12; ADR 0020 Q16g; ADR 0021). Event-log rows carry no content
  and expire with normal event retention (ADR 0020 M4g). Independently saved recipient copies, and content sent to
  an external agent's provider or service, are outside Concord's control and approve no other retention (MSG-5,
  MSG-11, AGT-20).
- **Real-time delivery.** Events are recorded transactionally, ordered per stream, delivered at least once
  without bodies, and authorized at delivery; a lost resource authorization filters that resource only, while a
  revoked or ended session's connections close (RT-1 to RT-7, WS-8, WS-9). Mechanics belong to area 4; counter
  serialization is delegated (part 2).

The first release has no threads, reactions, or user mentions; agent tags (AGT-10) are the only tags (ADR 0020
Q14g).

### Agents

Area 9 owns agent behaviour; this section names the entities agents add to the domain, and `09` states their
rules. None of them is an account, and none confers membership, a ladder position, or access to a channel.

- **Agent.** A PydanticAI agent in the backend build, registered through the versioned agent interface and
  validated at startup (AGT-1, AGT-2, AGT-8; `09` P1, P2). It is a separate kind of participant, not an account
  (AGT-9; `09` P3): it has an identifier, a display name, a description, a model provider, and service
  destinations, and it is external when its provider or any destination is outside the deployment (AGT-13, AGT-20).
  It belongs to the instance, and references to it are instance-qualified (ID-1; FDN-20).
- **Agent identifier.** The persisted record of an identifier ever registered, reserved against usernames
  (`UsernameReserved`, AGT-9); its lifecycle is `09` P20 and P21.
- **Channel assignment.** Relates one agent to one channel of a server, never a direct message (AGT-3). Who adds
  and removes one, and when it is removed, are `09` P4 and P21; its removal is ledgered (MSG-13; ADR 0021 AG15).
- **Disclosure acknowledgement.** Relates one account to one external agent and the external set it covered
  (AGT-13, AGT-20, AGT-24; `09` P16). Deleting the account deletes it (AGT-23).
- **Run record.** One durable, content-free record per run, and one per tool call within it, kept for the
  run-record retention period and keeping its identifiers after the referenced account or channel is deleted
  (AGT-17; `09` P17). A run starts from the run request written with the tagging message (`09` P7).

An agent reply is a channel message whose author is an agent and which links to the tagging message (`09` P11);
its deletion follows "Edit and delete" above (AGT-12), and it is never edited.

## Configuration

This document names no configuration key; keys belong to areas 2 and 6 or are delegated.

| Property | Default | Accepted values | Key |
| --- | --- | --- | --- |
| Instance display name (ADR 0020 Q1b) | The instance identity | Operator-configurable | Area 6 |
| Previous-version retention period (MSG-3) | 90 days | 1–3,650 days (ADR 0020 Q16b) | Delegated (Q16a) |
| Backup retention (MSG-5) | 90 days | 7–365 days (ADR 0020 Q16c) | Area 6 |
| Invitation-acceptance rate limit (AUTH-14) | Implementer's safe default per 15-minute sliding window, keyed by client source and by account (ADR 0020 Q7g) | Operator-configurable | Delegated (Q7k) |
| Invitation-issuance limit (ADR 0020 Q7i) | 20 per account per hour | Operator-configurable | Delegated (Q7k pattern) |
| Conversation-start limit (ADR 0021) | 30 per account per hour | Operator-configurable | Area 6 |

Fixed values, not configurable: username 3–32 characters, display name 1–64 code points, server name 1–100 code
points, channel name 1–80 characters, message body at most 4,000 code points, invitation validity 24 hours, edit
window 24 hours.

## Errors

These are domain failures; their transport representation and error payloads belong to area 5. This document owns
each identifier below unless the row names another area; in particular it owns `ServerRequiresAdministrator`,
`RecoveryNotRequired`, `RecoveryTargetUnusable`, and `ServerNameConfirmationMismatch`, which areas 3 and 5 cite.

| Error | Raised when |
| --- | --- |
| `UsernameAlreadyTaken` | registration names a username already held on the instance, after case folding |
| `UsernameInvalid` | registration names a username outside the ADR 0020 Q2b form |
| `UsernameReserved` | registration names a reserved username or an agent identifier (ADR 0020 Q2b; AGT-9) |
| `DisplayNameInvalid` | a display name breaks the ADR 0020 Q3b rules |
| `ServerCreationForbidden` | an account without instance-administrator authority creates a server |
| `ServerNameInvalid` | a server name is empty or longer than 100 code points after normalization, or holds a control or format character |
| `ServerNameConfirmationMismatch` | a server deletion's typed name does not equal the server's name (name delegated, DOC-2) |
| `InstanceIdentityInvalid` | `concord setup` receives an instance identity that is missing or not a lowercase DNS name (name delegated, DOC-2) |
| `NotFound` | the caller cannot see the resource, including a non-member acting on a server (ADR 0020 R6h; see below) |
| `ConversationReadOnly` | a participant sends in a DM whose other participant deleted their account (ADR 0021 Q15d) |
| `Forbidden` | the caller can see the resource but lacks the permission: appointment, demotion, history access, editing another's message, deleting another's message or a DM, channel or server rename or delete, private-channel management, invitation revocation or listing (ADR 0020 R6h) |
| `NotAMember` | the target of an action is not a member of the server, such as an appointment of a non-member (ADR 0020 R2a, R6h) |
| `AlreadyMember` | an account that already holds the membership accepts an invitation to that server; the code is not consumed |
| `InvitationExpired` | an invitation is accepted at or after its issuance time plus 24 hours |
| `InvitationAlreadyUsed` | an invitation that already produced a membership is accepted again |
| `InvitationRevoked` | a revoked invitation, or one invalidated by its issuer's departure (SRV-14), is accepted |
| `InvitationNotFound` | a presented code matches no stored digest, including a malformed code (name delegated, DOC-2) |
| `InvitationIssuanceLimitReached` | an account exceeds the invitation-issuance limit |
| `ChannelNameInvalid` | a channel name breaks the ADR 0020 Q9a form |
| `ChannelNameTaken` | a channel name is already used in the server, case-insensitively |
| `LastChannelDeletionForbidden` | deleting a server's only remaining channel is attempted |
| `ServerRequiresAdministrator` | any operation would leave a server with zero member administrators: leaving, removal, demotion, account deletion, or `concord admin revoke` — the one identifier for every ADM-9 refusal |
| `InstanceAdministratorDeletionForbidden` | an account holding instance-administrator authority deletes itself (ADM-8; name delegated, DOC-2) |
| `CurrentPasswordIncorrect` | account deletion presents the wrong current password (area 2's identifier) |
| `RecoveryNotRequired` | recovery is invoked on a server that has a usable member administrator (ADM-15; name delegated, DOC-2) |
| `RecoveryTargetUnusable` | recovery picks a member whose account is deactivated or restore-locked, or the actor self-joins while a usable member exists (ADR 0021 ADM-15a) |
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
   after 24 hours, or one by an existing member fails. A server administrator lists outstanding invitations and
   revokes any; a departing member's unaccepted invitations die with their membership (SRV-14). Code handling and
   limits follow "Membership and invitation".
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
    members or none usable; recovery grants no content access by itself and is audited. A server whose only member
    administrators are deactivated or restore-locked can be recovered; one with a usable member administrator
    cannot, and a deactivated or restore-locked member cannot be picked (ADM-11, ADM-14, ADM-15, ADM-15a, AUD-1;
    ADR 0020 Q6e; ADR 0021).
12. **Delete an account.** An account deletes itself after re-entering its password, unless it is the sole member
    administrator of a server or holds instance-administrator authority; its messages stay attributed to "Deleted
    account", its unaccepted invitations die, the deletion is ledgered, and its username is never reused (ADR 0020
    Q15a–c; SRV-14; MSG-13).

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
deleted one when its deletion event or a resync arrives. ADR 0021 settles the review's decisions for this
document: SRV-14, MSG-13 (including agent removal from a channel), ADM-15, ADM-15a, the revised Q9c, and the
conversation-start limit (30 per account per hour).

Q15d is answered by ADR 0021: the conversation becomes read-only.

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
- Choices made in this document under DOC-2, each recorded with the implementation: the `--instance-identity`
  setup flag and `InstanceIdentityInvalid`; server-name normalization (NFC, trim, no control or format characters);
  the error names `ServerNameConfirmationMismatch`, `InvitationNotFound`, `InstanceAdministratorDeletionForbidden`,
  and `RecoveryNotRequired`; reuse of `InvitationRevoked` for SRV-14 invalidation; and appointment of an existing
  Administrator as a no-op without an audit record.

### Part 3 — Delegated by ADR 0017

Delegated under DOC-2 (ADR 0017). Each choice must meet the constraint stated with it and is recorded with the
implementation's pinned dependencies.

- **Q4a — closed at `03` stage 1:** an identifier is 22 base64url characters over 128 random bits
  (`concord.ids`), never sequential, with the instance implied by the deployment and recorded separately (ID-1).
- **Q7k — closed at stage 5:** `rate_limits.invitation_acceptance_per_source`, `…_per_account`, and
  `invitation_issuance_per_account`, each a positive integer (`06` "Configuration").
- **Q7l — closed at stage 5:** a rate-limited acceptance is the generic `RateLimited` (`rate_limited`). The loser of
  a concurrent acceptance is not delegated: it fails with `InvitationAlreadyUsed` (ADR 0020 Q7f).
- **Q9d — closed at stage 3:** a lock on the server row before the at-least-one-channel count.
- **Q13a — closed at `04` stage 1:** `EditWindowExpired` is category `conflict` (409) under `05` S2b.
- **Q16a — History-retention configuration key.** The key name for the MSG-3 retention period.

Three questions from this document's earliest draft, numbered before the current Q-IDs, were answered by ADR 0016:
removal of authority from a sole member administrator (refused; ADM-8, ADM-9), recovery's content-access effect
(none; ADM-11), and the history retention duration (90 days default; MSG-3).

## Testing

These tests run against an isolated test database or in-memory repository, create their own instance data, and
inject one clock used for every time-dependent rule: invitation expiry, the edit window, previous-version retention,
rate-limit and issuance windows, and audit and ledger timestamps. They make no external network calls, use no
wall-clock sleeps, and do not depend on test order. T14, T32, T77, T79, T88, T93, T96, and every test asserting that
a refused action changed no state or that an audit or ledger write is coupled to its action must run against a
local, isolated PostgreSQL database; an enforcing in-memory fake may supplement them but does not replace them. The
ledger is exercised through its storage adapter: a simulated append-only or write-once store that refuses
truncation, rewrite, and deletion and can be made to fail an append, so no test needs a real file attribute or
object store. Tests needing administrator authority use a member holding Administrator or a member instance
administrator (ADM-6); a non-member instance administrator is used only for the no-content-access and recovery
cases. Invitations and setup completion may be constructed through test-only fixtures where a test is not about
issuance or the setup command.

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
   when A writes a message, then B reads it and C's read fails with `NotFound`.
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
    non-private (ADR 0020 Q9b). An empty or whitespace-only server name, one of 101 code points after trimming, or
    one holding a control character fails with `ServerNameInvalid`; `  Ops  ` is stored as `Ops`.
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
    longer create servers, Bob's sessions remain valid, an audit record names "operator" as the actor, and one
    ledger entry exists for each of the grant and the revoke (MSG-13). When Bob is a server's sole member
    administrator, `revoke` fails with `ServerRequiresAdministrator`, Bob keeps the authority, and no ledger entry
    is written (ADM-9; ADR 0020 Q6b, Q6c).
20. **T20 — A member creates a private channel.** Given a member, when they create a private channel, then it
    exists and is recorded as private; visibility is T22.
21. **T21 — Deployment setup establishes an administrator.** Given a fresh instance, when
    `concord setup --username ops-admin --instance-identity chat.example.test` completes with the password from
    `--password-stdin`, then exactly one instance administrator exists, the instance identity reads
    `chat.example.test`, the ledger holds a genesis anchor, and setup is marked complete; with the identity
    missing, `Chat.Example.Test`, or `chat example`, setup fails with `InstanceIdentityInvalid` and creates
    nothing; a second run is refused and changes nothing; a run
    interrupted before commit leaves no administrator and can be run again (ADR 0020 Q6a). The username chosen must
    not be reserved.
22. **T22 — Private-channel visibility.** Given a private channel, its creator, an added member, a member holding
    Administrator, and an unadded member, when visibility is checked, then the first three see it and the unadded
    member does not.
23. **T23 — Private-channel membership management.** Given a private channel and two unadded members, when its
    creator adds one and a server administrator adds the other, then both see it; when the creator removes the
    first and the administrator removes the second, then neither does. An added member who tries to add or remove
    someone fails with `Forbidden` (ADR 0020 R4b).
24. **T24 — Everyone who can see a private channel can send.** Given a private channel, its creator, an added
    member, a server administrator, and an unadded member, when each sends a message, then the first three
    succeed and the unadded member fails with `NotFound`, since they cannot see it.
25. **T25 — Non-private channels are visible to all members.** Given a non-private channel and a member who is
    neither its creator nor an administrator, when visibility is checked, then the member sees it.
26. **T26 — A server administrator revokes a non-administrator creator's access.** Given a private channel whose
    creator is not a server administrator, when a server administrator revokes the creator's access, then the
    creator's reads, sends, and member changes fail with `NotFound`, and the administrator still can. Restoration is
    T29; a creator who is a server administrator is T73.
27. **T27 — Administrators control collectively after the creator leaves.** Given a private channel whose
    creator is no longer a member (fixture), when two server administrators independently add or remove
    members, then both can and both see the channel; no automatic transfer occurs.
28. **T28 — Every member can send in non-private channels.** Given a non-private channel, a member, a non-member,
    and a non-member instance administrator, when each sends, then the member succeeds and both others fail with
    `NotFound` (ADR 0020 R6h).
29. **T29 — A server administrator restores a non-administrator creator's access.** Given a revoked
    non-administrator creator, when a server administrator restores access, then the creator can see, send, and
    manage the channel again.
30. **T30 — A member holding Administrator appoints another server administrator.** Given a member holding
    Administrator and another member, when the holder appoints the member and confirms, then the member counts as
    a server administrator immediately, with no acceptance step, instance administrator, higher role, or separate
    approval, and an audit record is written; appointing a non-member fails with `NotAMember` (ADR 0020 Q11e);
    appointing the new administrator again succeeds with no change and no further audit record; an ordinary
    member's appointment attempt fails with `Forbidden`. *Determinable.*
31. **T31 — The last member administrator cannot leave.** Given a server with exactly one member administrator,
    when that administrator attempts to leave, then it fails with `ServerRequiresAdministrator` and they remain a
    member and administrator. A non-member instance administrator elsewhere never counts.
32. **T32 — The last member administrator cannot be removed.** Given a server with exactly one member
    administrator A and an ordinary member, when A removes themselves through the removal path or the member
    removes A, then each fails with `MemberRemovalForbidden` (ADR 0020 R6f, ADM-12) and A remains a member and
    administrator. Given two member administrators who remove each other concurrently against a local, isolated
    PostgreSQL database, then at most one removal commits and a fresh transaction reads at least one member
    administrator (ADM-9; mechanism delegated, DOC-2).
33. **T33 — The last member administrator cannot be demoted.** Given a server with exactly one member
    administrator, when they demote themselves (ADR 0020 R6g), then it fails with `ServerRequiresAdministrator`
    and they remain a member and administrator; no role removal separate from demotion exists (ADR 0020 Q11d).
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
    without an invitation, then no operation admits them and their reads of the server fail with `NotFound`; when
    they accept a new one, then they are a member holding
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
    non-administrator author or an ordinary member attempts it, then it fails with `Forbidden`.
47. **T47 — Only instance administrators see previous versions of DM messages.** Given an edited direct message,
    when an instance administrator views its history, then the previous version is visible; when its
    non-administrator author attempts it, then it fails with `Forbidden`; when a server administrator who is not
    an instance administrator, or an ordinary member, neither a participant, attempts it, then it fails with
    `NotFound`.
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
    instance administrator to delete a DM message they did not author fails with `Forbidden` (ADR 0020 Q6d,
    Q13d).
52. **T52 — Previous versions follow the retention period.** Given the default 90-day period and a version
    superseded at S, the version is available to a designated administrator just before S + 90 days and
    unavailable at exactly S + 90 days; with a configured period of 1 day, availability follows it; a configured
    0 or 3,651 days is rejected (ADR 0020 Q16b).
53. **T53 — Deletion removes current content and history from every read path.** Given an edited message, when
    its author deletes it, then neither the current content nor any previous version is available from the
    active store to the author, an ordinary member, a server administrator, or an instance administrator; a
    "Message deleted" placeholder shows the author and time and no content (ADR 0020 Q13e); its event-log rows
    carry no content (ADR 0020 M4g). After the deletion event, a connected client no longer
    displays the body; no replica exists (ADR 0020 Q16f).
54. **T54 — A server administrator deletes another member's message.** Given a server administrator and another
    member's channel message, when the administrator deletes it, then its content and history are unavailable in
    the active store and an audit record is written without content (T68); a non-member instance administrator's
    attempt fails with `NotFound`, and an attempt by any administrator to edit the message fails with `Forbidden`
    (ADR 0020 Q13b, Q13c, R6h).
55. **T55 — Restored backups reapply ledgered actions before exposure.** Given a simulated append-only ledger
    store and a Concord-controlled backup taken before a message, a channel, and an account were deleted and
    another account was deactivated, when the backup is restored, then users cannot reach any of that content or
    any of those accounts before or after the reapply: every entry after the restored database's anchor is
    reapplied, the deleted message and every message in the deleted channel have no content, the deleted account
    is deleted, and the deactivated account is deactivated (MSG-7, MSG-8, MSG-13; ADR 0021). The restore process
    holds no truncate, rewrite, or delete capability on the store. Exposure waits until the hash chain is
    unbroken, the anchor appears in it, every reapplied target is in its post-action state, and every pending
    entry is resolved; an unavailable, broken, or short ledger refuses exposure and restore mode keeps refusing
    user traffic with `503` (ADR 0020 M4d; ADR 0021).
56. **T56 — Default backup retention is 90 days.** Given the default configuration, when the backup retention
    period is read, then it is 90 days; a configured 7 or 365 is accepted and 6 or 366 is rejected (ADR 0020
    Q16c). (Configuration test.)
57. **T57 — Registration is refused before setup completes.** Given a fresh instance whose setup has not completed,
    when a visitor registers, then it fails with `SetupRequired` (area 2) and no account is created; once setup is
    recorded complete, registration creates an account.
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
    leaving, self-demotion, account deletion, or `concord admin revoke` would leave zero, then each fails with
    `ServerRequiresAdministrator` even though recovery exists; this holds when that administrator is deactivated or
    restore-locked (ADM-15). A non-member instance administrator never counts.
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
    (ADR 0020 A18a–e). *Determinable.*
67. **T67 — Administrator access to previous versions is audited.** Given an edited server message and an edited
    direct message, when a server administrator views the first's previous version and an instance administrator
    the second's, then each produces a record naming the actor, the message, the action, the time, and, for the
    server message, the server, without the previous version; an ordinary member's refused attempt produces a
    record with outcome "denied" (ADR 0020 A18a–e). *Determinable.*
68. **T68 — Deletion of another member's server message is audited.** Given a server administrator and another
    member's message, when the administrator deletes it, then the deletion succeeds and a record names the actor,
    the message, the server, the action, and the time, without content. *Determinable.*
69. **T69 — Server recovery is audited.** Given a server with no administrators, when an instance administrator
    restores one, then a record names the actor, the server, the action, the time, and the outcome, without
    channel or message content (ADR 0020 Q6e, A18a–e). *Determinable.*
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
    administrator attempts to revoke either creator's access, then each attempt fails with `Forbidden`, changes no
    state, and each creator can still see and manage the channel. When the first creator is then demoted to Member,
    they still manage the channel, and a subsequent revocation of their access succeeds (ADR 0020 Q10d).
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
    session and invitation is invalid, every account must sign in again, the changed-password account's sign-in
    fails with `InvalidCredentials` (area 2) with either password until an operator reset, and exposure is refused
    until the deletion and retention corrections are verified (MSG-8, MSG-12; ADR 0020 M4d, Q16g). *Determinable.*
79. **T79 — Concurrent invitation acceptance admits one membership.** Given one unused invitation and two
    accounts accepting it concurrently against a local, isolated PostgreSQL database, when both run, then exactly
    one membership is created, the first to commit wins, the other attempt is refused and changes no state, and a
    fresh transaction reads exactly one membership; the losing attempt fails with `InvitationAlreadyUsed` (ADR 0020
    Q7f). *Determinable.*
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
    revoke it, then the attempt fails with `Forbidden`; when I revokes it, a later acceptance fails with
    `InvitationRevoked`; a second invitation is revoked by a server administrator with the same result (ADR 0020
    Q7e).
84. **T84 — Server rename and deletion.** Given a server with channel messages, when an ordinary member tries to
    rename or delete it, then both fail with `Forbidden`; when a server administrator renames it, the new name is
    shown; when they delete it typing a different name, it fails with `ServerNameConfirmationMismatch` and nothing
    changes; when they type the name, differing only by surrounding whitespace, the server,
    its channels, and its messages are gone from the active store, a ledger entry and an audit record exist, and
    no `ServerRequiresAdministrator` or `LastChannelDeletionForbidden` refusal arises (ADR 0020 Q5c).
85. **T85 — Channel naming and management.** Given a server with channel `general`, when a member creates
    `General`, `dev ops`, an 81-character name, and `dev-ops`, then `General` fails with `ChannelNameTaken`, the
    next two fail with `ChannelNameInvalid`, `dev-ops` succeeds, and channels are listed `dev-ops`, `general`.
    The creator of `dev-ops` and a server administrator may each rename it; an ordinary member who did not create
    it fails with `Forbidden`; no operation changes a private channel to non-private (ADR 0020 Q9a, Q9c, R4i).
    Deletion of `dev-ops` is T90.
86. **T86 — Account deletion.** Given account D, the sole member administrator of server S, when D deletes itself
    with the correct password, then it fails with `ServerRequiresAdministrator`; after another member is
    appointed, deletion succeeds: D's memberships and sessions end, D's channel messages remain attributed to
    "Deleted account", D's DM partner still reads the conversation, and a new registration of D's username fails
    (ADR 0020 Q15a–c). A wrong password fails with `CurrentPasswordIncorrect`, changes nothing, and counts one
    attempt against the sign-in limit for D's username (ADR 0021). Ledger and invitation effects are T91 and T88.
87. **T87 — Message length limit.** Given a channel, when a member sends a body of 4,000 code points, then it
    succeeds; a body of 4,001 code points fails with `MessageTooLong` and nothing is stored (ADR 0020 Q14a).
88. **T88 — A departing issuer's invitations die with the membership.** Against a local, isolated PostgreSQL
    database, given members I1, I2, and I3 of server S, each holding one unaccepted invitation and I3 also one
    already accepted, when I1 leaves, an administrator removes I2, and I3 deletes their account, then in the same
    transaction as each departure every unaccepted invitation that member issued becomes invalid, a later
    acceptance of each fails with `InvitationRevoked` and creates no membership, the accepted invitation's
    membership is unaffected, and another member's invitation to S still admits a new member (SRV-14).
    *Determinable.*
89. **T89 — Server administrators list outstanding invitations.** Given server S with one unaccepted invitation,
    one accepted, one revoked, and one past its expiry on the injected clock, when a server administrator lists
    S's invitations, then exactly the unaccepted one appears with its issuer and its creation and expiry times, and
    the response holds neither its code nor its digest; revoking it from the list makes acceptance fail with
    `InvitationRevoked`. An ordinary member's listing fails with `Forbidden`, and a non-member's, including a
    non-member instance administrator's, fails with `NotFound` (SRV-14; ADR 0020 R6h). *Determinable.*
90. **T90 — Channel deletion removes its messages, grants, and assignments.** Given a non-last private channel
    with an edited message, an added member's grant, and an agent assignment, when its creator with access, or a
    server administrator, deletes it, then no message or previous version of it is available from the active
    store, the grant and assignment are gone, exactly one ledger entry names the channel, and one audit record is
    written without content; an ordinary member who can see a non-private channel fails with `Forbidden` deleting
    it, and nothing changes (ADR 0021 Q9c; MSG-13; ADR 0020 A18a). *Determinable.*
91. **T91 — Account deletion and deactivation are ledgered; an instance administrator cannot delete themselves.**
    Given ordinary account D and instance administrator X, when the operator deactivates and reactivates D, then
    one ledger entry exists for each; when D deletes itself, one ledger entry names D, and starting a new
    conversation with D fails with `NotFound`. When X deletes itself with the correct password, it fails with
    `InstanceAdministratorDeletionForbidden`, X keeps the account and authority, and no ledger entry is written;
    after `concord admin revoke --username x`, X's deletion succeeds (ADM-8, MSG-13; ADR 0020 Q15a). *Determinable.*
92. **T92 — Deleting an agent reply.** Given an agent reply to member T's tagging message in a non-private
    channel, when another ordinary member deletes it, then it fails with `Forbidden`; when T deletes it, it is
    deleted under MSG-4; a server administrator may delete another reply the same way (AGT-12; area 9 owns the
    agent tests). *Determinable.*
93. **T93 — Recovery counts only usable administrators.** Against a local, isolated PostgreSQL database, given
    server S whose only member administrator A is deactivated, when an instance administrator invokes recovery,
    then it succeeds and the picked member receives Administrator; given the same with A restore-locked, the same
    holds. Given server S2 with a usable member administrator, recovery fails with `RecoveryNotRequired` and
    changes nothing. When A's reactivation commits after the recovery's precondition was first read but before its
    transaction commits, the in-transaction re-check refuses it with `RecoveryNotRequired` (ADM-15). *Determinable.*
94. **T94 — An unknown or malformed code is refused and limited.** Given test-supplied acceptance limits, when an
    account presents a well-formed code with no stored digest and then a malformed code, then each fails with
    `InvitationNotFound`, creates no membership, and counts one attempt against the account's and the source's
    acceptance budgets, so the limit's next attempt is refused (SRV-12; AUTH-14; ADR 0020 Q7g). *Determinable.*
95. **T95 — A start ahead of its ledger enters restore-required mode.** Given a simulated ledger store whose
    committed tail is beyond the database's anchored sequence, as after a manual `pg_restore`, or a set
    restore-in-progress flag, when the backend starts, then every user HTTP and WebSocket request gets `503` and
    readiness reports not-ready until `concord restore` completes (ADR 0021). *Determinable.*
96. **T96 — Ledgered actions write the entry before commit, and refusals write none.** Against a local, isolated
    PostgreSQL database and a simulated ledger store, when a message deletion commits, then the database records
    its ledger sequence and head and the entry was durably acknowledged before commit; when a deletion is refused
    for authorization or validation, then no entry is written; when the store fails the append, the action fails
    and its transaction rolls back with no change (ADR 0021). *Determinable.*
97. **T97 — A DM with a deleted account is read-only.** Given accounts A and B with a conversation, when B
    deletes their account, A still reads the history and A's send fails with `ConversationReadOnly`; no message
    or event is written. *Determinable* (ADR 0021 Q15d).
98. **T98 — Recovery refuses an unusable target and allows self-join when none is usable.** Against a local, isolated
    PostgreSQL database, given server S with no usable member administrator and members U (usable) and D
    (deactivated), when an instance administrator picks D, then it fails with `RecoveryTargetUnusable` and nothing
    changes; when they pick U, U receives Administrator. Given server S3 whose every member is deactivated or
    restore-locked, when a non-member instance administrator recovers it by choosing themselves, then they become its
    member holding Administrator and the action is audited; given S, the same self-join fails with
    `RecoveryTargetUnusable` because U is usable. When D is picked after D's reactivation commits, the pick succeeds;
    when U is deactivated after the pick was first read but before its transaction commits, the in-transaction
    re-check refuses it with `RecoveryTargetUnusable` (ADR 0021 ADM-15a). *Determinable.*
99. **T99 — Starting conversations is rate limited.** Given an injected clock and a test-supplied limit of 3 per
    account per hour, when account A starts conversations with three distinct usernames, then each succeeds; the
    fourth, naming either an existing or a non-existent username, is refused with `rate_limited` and creates nothing,
    so the refusal does not reveal whether the username exists; a repeat start with an existing peer is refused the
    same way, while reading an existing conversation by its identifier still succeeds; another account's starts are
    unaffected; and after the clock advances one hour A can start again (ADR 0021). *Determinable.*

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
  by picking a usable member, or by joining a server with no members or none usable; picking a deactivated or
  restore-locked member fails with `RecoveryTargetUnusable`; recovery grants no content access, does not relax the
  invariant, and is audited (ADR 0021 ADM-15a).
- [ ] An instance can have multiple administrators; `concord setup` creates the first, and `concord admin grant`
  and `revoke` appoint and remove them subject to ADM-9.
- [ ] Any server member can issue an invitation, up to 20 per hour by default; the issuer or a server
  administrator can revoke one.
- [ ] A member's leaving, removal, or account deletion invalidates every unaccepted invitation they issued; server
  administrators can list outstanding invitations without codes and revoke them (SRV-14).
- [ ] An unknown or malformed code fails with `InvitationNotFound` and counts against the acceptance limit.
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
- [ ] A server never exists with zero member administrators: leaving, removal, demotion, account deletion, or
  `concord admin revoke` that would cause it is refused with `ServerRequiresAdministrator`, the one identifier for
  every ADM-9 refusal; after another member administrator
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
- [ ] Channel deletion removes every message in the channel, its grants, and its agent assignments, and is
  ledgered and audited; channel, server, and account deletion, deactivation and reactivation,
  instance-administrator grants and revokes, and removing an agent from a channel are each ledgered and reapplied
  by a restore (MSG-13).
- [ ] A ledgered action records its sequence in its transaction, appends durably before commit, and writes no
  entry when refused; a backend whose ledger is ahead of its database, or whose restore flag is set, starts in
  restore-required mode (ADR 0021).
- [ ] An account holding instance-administrator authority cannot delete itself; the operator revokes the authority
  first.
- [ ] Recovery is available exactly when a server has no usable member administrator; a deactivated or
  restore-locked administrator does not count for it but does count for ADM-9 (ADM-15).
- [ ] A restore does not expose data until the MSG-8 steps complete, and an unavailable, broken, or short ledger
  refuses exposure; accounts whose password changed after the backup are locked until an operator reset.
- [ ] Instance administrators can view current DM contents by naming the two accounts, and users acknowledge a
  notice that they can.
- [ ] Starting a conversation is limited to 30 per account per hour by default, refused with `rate_limited`
  whether or not the named username exists (ADR 0021).
- [ ] Each audited action produces a durable record with the ADR 0020 A18e fields, without content or secrets;
  the action fails if its record cannot be written.
- [ ] A revoked or ended session's open WebSocket connections close without waiting for revalidation, while a
  lost resource authorization stops only that resource's delivery (WS-8, WS-9; mechanics area 4).
- [ ] An instance-qualified reference never resolves to a local entity with the same identifier.

## Dev plan

Each stage implements domain rules with their storage in PostgreSQL and passes its tests before the next starts.
Tests that need another area's surface run when that area lands and are listed with it: the CLI tests (T19, T21,
T91's operator steps) with area 6's operator commands, the restore tests (T55, T78, T95) with area 6's restore,
the rendering and UI tests (T43, T49, T70–T72, T74) with the frontend (`10`), the rate-limit source test (T76) with
area 2's limiter, and T92 with area 9. The agent entities are built in `09` stages 2, 3, and 7 and tested there
(`09` T1, T2, T19, T20, T23, T24).

1. Define the domain entities and instance-qualified identity, the two-position ladder, and role inheritance:
   instance, account, server, membership, invitation, channel, role ladder, direct-message conversation, and message
   (ID-1, ADM-1 to ADM-3; T10, T11, T59). **Completed 2026-11-28.** Migration 0007 adds servers (with their instance
   and name length), memberships (one per account and server, exactly one position), channels (name form and
   per-server uniqueness, the creator of any channel, and a private creator's revoked access), private-channel
   grants, and invitations (SHA-256 code digest only, accepted or revoked but not both, a fixed 24-hour lifetime).
   Grants and the creator entitlement are tied to the member's membership by foreign keys, so ending a membership
   clears them in the same statement and a creator who rejoins regains nothing (SRV-8; Q10a–c); no operation changes
   the private flag (R4i). The instance and account came with `02` stage 1. Every lookup qualifies by instance, so a
   reference qualified with another instance resolves to nothing. The direct-message conversation and message
   entities are `04` stage 1's, with the event model they belong to. Delegated choices (DOC-2): positions are stored
   as `member` and `administrator`; SRV-14's departure invalidation sets the invitation's revocation time, so a
   rejoining issuer brings no code back.
2. Enforce setup before registration with the instance identity, registration with username and display-name rules,
   and no promotion (AUTH-13; T1–T3, T21, T57, T58, T81). **Completed 2026-11-28.** Setup and registration were
   built by `02` stages 1 and 3 and are tested there; this stage adds `PATCH /api/v1/account`, the account's own
   display-name change, where an empty value restores the username default and no operation takes another account,
   and tests T2, T58's authority half, and T81. Still to come: T58's server-creation refusal is stage 3's.
3. Enforce administrator-only server creation, naming, rename, and deletion; creator membership and Administrator
   with a named non-private first channel; membership-conditioned instance-administrator status; channel creation,
   naming, deletion with its grants and assignments, and the at-least-one-channel invariant; and private-channel
   visibility, posting, management, revocation, and grant clearing (ADM-6, ADM-7, SRV-1 to SRV-8; T4–T6, T16, T17,
   T20, T22–T29, T60, T61, T73, T84, T85, T90). **Completed 2026-11-28.** `POST`, `GET /api/v1/servers`, `GET`,
   `PATCH`, `DELETE /api/v1/servers/{server}`, `POST`, `GET /api/v1/servers/{server}/channels`, `GET`, `PATCH`,
   `DELETE /api/v1/channels/{channel}`, `POST`, `DELETE /api/v1/channels/{channel}/access/{account}`, and `POST`,
   `DELETE /api/v1/channels/{channel}/creator-access`, all checked by one access module
   (`backend/src/concord/access.py`). Server and channel deletion finish every check, then commit through the ledger
   writer with their entry and audit record (ADR 0021). Delegated choices (DOC-2): Q9d's concurrency is a lock on
   the server row before the at-least-one-channel count; the server deletion's typed name travels in the request
   body as `confirm_name`; managing access, or the creator's access, on a non-private channel, or on one whose
   creator has departed, is `NotFound`; a grant already held, a removal of none, and a revocation already in force
   change nothing and are not audited; a private-channel access change, including a creator's revocation or
   restoration, is audited as one action with the affected account as its target and the server, so the record does
   not name the channel or the direction; the creator is not a grant target, since a creator's access is the
   revocation flag alone; every refused audited action (`Forbidden`, `NotFound`, `NotAMember`,
   `LastChannelDeletionForbidden`, `ServerNameConfirmationMismatch`) writes one "denied" record after its rollback
   (`03` R6p); the memberships each decision rests on are read under row locks (R6l). Still to come: T24's and T28's
   sends are `04`'s, tested here through the check the send uses; T61's leave, removal, and rejoin are stages 4 and
   5; T84's and T90's message removal and T90's agent assignment join with `04` and `09`.
4. Enforce memberships with at most one per server, appointment, demotion, removal, leaving, the
   member-administrator invariant with its single refusal identifier, recovery under ADM-15 and ADM-15a, account
   deletion and deactivation including the instance-administrator refusal, and multiple instance administrators
   (ADM-8 to ADM-12, ADM-14, ADM-15; T13, T14, T19, T30–T41, T62, T63, T69, T80, T86, T91, T93, T98). This stage
   also replaces `servers_left_without_administrator` in `backend/src/concord/operator.py`, which `02` stage 7 left
   finding no servers, so `concord admin revoke` is refused under ADM-9 against real memberships, tested with a sole
   member administrator and under concurrency (R6l), including a revoke racing the last member administrator's
   departure. **Completed 2026-11-29.** `DELETE /api/v1/servers/{server}/membership` (leave), `DELETE
   /api/v1/servers/{server}/members/{account}` (removal), `POST /api/v1/servers/{server}/administrators`
   (appointment), `DELETE /api/v1/servers/{server}/administrators/{account}` (demotion), `GET
   /api/v1/admin/servers-needing-recovery`, `GET /api/v1/servers/{server}/recovery/members`, `POST
   /api/v1/servers/{server}/recovery`, `DELETE /api/v1/account` (account deletion), and `concord account
   deactivate|reactivate`; `concord admin revoke`'s ADM-9 check now reads real memberships
   (`backend/src/concord/memberships.py`). ADM-9 counts every member administrator, deactivated and restore-locked
   included, and recovery's precondition and pick count only usable ones (ADM-15, ADM-15a). Leaving and account
   deletion are not audited, because ADR 0020 A18a lists neither; removal, appointment, demotion, recovery,
   deactivation, and reactivation are. Delegated choices (DOC-2): ADM-9's concurrency is a lock on the server row
   taken before the count, with an account's servers locked in identifier order, under one lock order everywhere
   (server rows, then channel, then memberships, then account rows); account deletion re-verifies the password under
   the account lock if it changed meanwhile; a no-op appointment, demotion, deactivation, or reactivation changes
   nothing and writes nothing; recovery takes the picked account in the body, and the actor's own identifier is the
   self-join; account deletion keeps the row with its username, clears the display name, ends memberships, sessions,
   and credentials, clears the cookie, and is refused for an instance administrator before ADM-9 is checked. Still
   to come: T13's and T40's invitations are stage 5; T38, T39, and T41's messages and DMs, and T86's "Deleted
   account" attribution and read-only DMs, are `04`'s; T91's conversation start is `04`'s; the agent
   acknowledgements removed at deletion (AGT-23) are `09`'s.
5. Enforce single-use, revocable invitations with an injected clock, issuance within its limit, CSPRNG codes stored
   only as digests, code secrecy, the already-member and unknown-code refusals, departure invalidation and the
   administrator listing, and the separate acceptance rate-limit domain (SRV-10 to SRV-14, AUTH-14; T7, T8, T15,
   T18, T64, T65, T75, T76, T79, T82, T83, T88, T89, T94). **Completed 2026-11-29.** `POST`, `GET
   /api/v1/servers/{server}/invitations`, `DELETE /api/v1/invitations/{invitation}`, and `POST
   /api/v1/invitation-acceptances` with the code in the body. Acceptance counts against its limits first, so every
   attempt counts, an unknown or malformed code included; it reads the invitation under the server lock and locks
   its row, so of two racing acceptances the first to commit wins, and a refusal consumes nothing. Delegated choices
   (DOC-2): D4's encoding is 16 CSPRNG bytes in base64url without padding (22 characters); the link is the
   deployment's approved origin, `/join`, and the code after `#`; the issuance response carries `no-store`; the
   refusal order is `AlreadyMember`, `InvitationRevoked` (including SRV-14 invalidation), `InvitationAlreadyUsed`,
   then `InvitationExpired`; revoking an invitation already revoked or accepted changes nothing; issuance,
   revocation, and acceptance are not audited (ADR 0020 A18a lists none) but are logged without the code (`06` P34);
   the link uses the deployment's one approved origin (OPS-2), the lexicographically smallest if several are
   configured, and is relative if none is; a body that is not one string `code` is a malformed request, refused
   before the limit, not a malformed code; the accepting account must still be usable under its own lock; Q7k and
   Q7l are closed below. Still to come: T64's browser-side clauses (the page's requests and `Referer`) are the
   frontend's (`10` T21); the membership events these actions emit are `04`'s.
6. Enforce the edit window, the message length limit, previous-version retention and visibility, deletion scope and
   placeholder, administrator and agent-reply deletion, audit durability and coupling, the DM disclosure, MSG-10
   rendering, and 1:1 direct messages with no blocking, the conversation-start limit, and read-only conversations
   with a deleted account (MSG-1 to MSG-6, MSG-10, DM-1, DM-2, AUD-1 to AUD-5, AGT-12; T9, T12, T42–T54, T66–T68,
   T70–T72, T74, T77, T87, T92, T97, T99). Progress: the 24-hour edit window, the 4,000-code-point limit,
   previous-version rows, the "Deleted account" attribution, conversation start with its limit, one conversation per
   pair including a self-conversation, the DM-access notice gate, and read-only DMs (T97) are built with `04` stages
   1 and 2; deletion and the server-message previous-version read are built with `04` stage 6; MSG-3 retention with
   `04` stage 5; the instance administrator's DM view and DM version reads with `04` stage 9. Still to come: MSG-10
   rendering (`04` stage 8) and agent-reply deletion (AGT-12, `09`).
7. Wire every ledgered action through the ledger adapter in the ADR 0021 write order, and the backup exception,
   restore gate, and restore-required start (MSG-5, MSG-7 to MSG-9, MSG-12, MSG-13; T55, T56, T78, T95, T96).
8. Record every DOC-2 choice this document makes (Open questions, part 2) and those of part 3 with the
   implementation's pinned dependencies, before the stage that first relies on each.
