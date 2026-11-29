---
status: proposed
description: Defines Concord's first-release authorization model — one fixed two-position role ladder per server, separate instance-administrator authority, administrator invariants, recovery, private-channel rules, audited administrator access, and the scope and enforcement rule for every action — with the role and permission questions answered by ADR 0020 and ADR 0021.
---

# 03 Roles and permissions

## Purpose

Area 3 of the planned specification set. It defines the authorization model the accepted decisions require:
one ordered role ladder per server, the administrator invariants, the actor and resource vocabulary, and the
scope and enforcement rule for every action. Nothing here authorizes implementation (DOC-1).

Decisions are cited by their ADR 0016 IDs and ADR 0020 answers and not restated. Statements are either
**decided** (an ADR 0016 ID, an ADR 0020 answer, or a confirmed statement in `01-product-domain.md` or
`02-authentication-and-sessions.md`) or **derived** (a necessary consequence of a decided rule, marked as such; if
disputed, the cited decision governs). This document makes no policy proposals.

Message-level authorization after authentication belongs here (`02-authentication-and-sessions.md` P24).
Authentication, session validity, handshake origin, and session-revocation mechanics are area 2's.

## Governing decisions

- ARCH-2 single process; ARCH-3 PostgreSQL holds durable state; ARCH-5 one deployment, one instance; ID-1
  instance-aware identity; ID-4 one membership per server.
- AUTH-2 revocable instance-bound sessions; AUTH-12 administrator may end sessions, never reset passwords;
  AUTH-13 operator-run setup.
- WS-1, WS-2 handshake authentication by cookie; WS-8 30-second revalidation and immediate close on revocation;
  WS-9 session event versus authorization event.
- ADM-1 to ADM-15 ladder, administrator status, instance administrators, invariant, appointment, demotion,
  recovery and its precondition, removal.
- SRV-1 to SRV-14 servers, channels, private channels, grants, membership, invitations, departing issuers'
  invitations and the outstanding-invitation list.
- MSG-1 to MSG-6 edit window, previous versions, deletion, administrator deletion; MSG-13 ledgered channel
  deletion and agent removal from a channel (ADR 0021 AG15).
- DM-1, DM-2 direct messages and administrator access disclosure.
- RT-5 per-event delivery authorization; RT-6 lost access filters one resource; RT-7 sender must see target.
- AUD-1 to AUD-4 audited actions, fields, durability, write-with-action.
- AGT-3, AGT-9, AGT-12, AGT-17, AGT-21, AGT-22, AGT-24 agent assignment by server administrators; agents hold no
  position; reply deletion; run-record readers and their page; registered-agent list readers; acknowledgement
  fingerprints (`09-backend-agents.md` owns agents).
- EXT-3, EXT-5 extensions cannot bypass authorization; no backend permissions or roles from extensions.
- DOC-2 delegated engineering choices.
- ADR 0020 answers R1–R6 (see "Open questions"); ADR 0021 Q9c (revised) channel deletion and the ledger write
  order (all authorization and validation before the ledger append).

## Applied rules

### Server administrators and the member-administrator invariant

- **Two sources of server-administrator status** (ADM-3, ADM-6). An account is a server administrator on a server
  when it holds Administrator there, or when it holds instance-administrator authority and a current membership
  there. The sources are independent: an instance administrator needs no Administrator position, and holding or
  losing the position changes nothing about the instance-administrator source. A non-member instance
  administrator is not a server administrator and has no access to the server's channels, messages, history,
  membership, or channel grants. Its only server capability is recovery (ADM-11, ADM-14, ADM-15). Two
  instance-wide, content-free reads also reach servers it does not belong to: the audit page (ADR 0020 A18d) and
  agent run records (AGT-17). They expose identifiers and metadata only, never content, a roster, or grants.
- **Who satisfies the invariant** (ADM-9). A member holding Administrator and a member instance administrator
  each count as a member administrator. A non-member instance administrator never counts. A deactivated or
  restore-locked member administrator still counts for ADM-9 (ADM-15), so operator deactivation of a server's only
  member administrator is not refused by ADM-9; the server then needs recovery. The creator holds Administrator
  from creation (SRV-1), so a server satisfies the invariant from its first instant.
- **Refused operations** (ADM-9). Leaving, removal, demotion, removal of instance-administrator authority by the
  operator command (ADM-8), account self-deletion (ADR 0020 Q15a), or any other operation that would leave no
  member administrator is refused with `ServerRequiresAdministrator`, the single ADM-9 identifier. (An instance
  administrator's self-deletion is refused separately with `InstanceAdministratorDeletionForbidden`, owned by
  `01-product-domain.md`.) There is no role removal separate from
  demotion (ADR 0020 R2e). Recovery (ADM-11) does not relax this. Server deletion (ADR 0020 Q5c, R6n) removes the
  server, so ADM-9 and SRV-2 stop applying to it.
- **Concurrency** (derived from ADM-9, ADM-15, and SRV-2). Two concurrent operations must not both succeed and
  leave zero member administrators, or zero channels, and a recovery must not commit against a stale
  precondition. The mechanism is delegated (R6l).
- **Appointment and demotion** (ADM-10; ADR 0020 R2a, R2b, R2f). Either source of server-administrator status
  suffices to appoint a member to Administrator or demote an Administrator to Member. Appointment places the
  target at Administrator immediately, with no acceptance step; the acting administrator confirms in the
  interface; appointing a non-member is refused with `NotAMember`. A demotion is not put to the target, who
  learns of it through the membership event; the actor confirms first; membership is kept. Both are audited.
  Appointing a member who already holds Administrator, or demoting one who already holds Member, changes nothing,
  succeeds idempotently, and writes no audit record because no role changes (delegated, DOC-2). Appointing a
  member instance administrator who holds Member is a real change: they gain the position.
- **Hierarchy among administrators** (ADR 0020 R2d, R6f, R6g). Beyond ADM-9 and ADM-12 there are no restrictions:
  any server administrator may demote or remove any other, including the creator. Demoting a member instance
  administrator changes nothing about their status, which comes from instance authority; they can be removed,
  subject to ADM-9. An administrator cannot remove themselves through the removal path (they leave instead) and
  may demote themselves, subject to ADM-9.
- **Recovery** (ADM-11, ADM-14, ADM-15; ADR 0020 R2c, R2g; ADR 0021 ADM-15a). An in-product
  instance-administrator operation in three parts:
  - *Finding servers.* An administration page lists the servers that have no usable member administrator, by
    name and identifier only (R2c, ADM-15).
  - *Member list.* For one named server it lists the current members by display name and username only, with no
    content.
  - *Grant.* The actor picks one member, who receives Administrator. The picked member must be *usable*: a member
    whose account is deactivated (ADR 0020 Q15a) or restore-locked (MSG-12) cannot be granted Administrator, and
    the grant is refused with `RecoveryTargetUnusable` and changes nothing (ADM-15a). When the server has no
    members, or has members of whom none is usable, the actor may make themselves its member and Administrator
    (ADM-14; ADM-15a); a self-join is refused with `RecoveryTargetUnusable` while any member is usable. These are
    the only cases in which recovery confers membership. Afterwards only the new position, any membership the
    self-join created, and the audit record remain.

  **Precondition** (ADM-15). The server has no *usable* member administrator: no current member who counts under ADM-9
  and whose account is neither deactivated (ADR 0020 Q15a) nor restore-locked (MSG-12). The member list and the grant
  each read it from current state, and the grant re-checks it inside its own transaction together with the picked
  target's membership and usability (ADM-15a). When it does not hold, both are refused with `RecoveryNotRequired`
  (name delegated, DOC-2) and nothing changes. That refusal discloses only what the finding-servers list already
  shows, so it is not a `NotFound` case. A picked target who is no longer a member is refused with `NotAMember`. An
  account without instance-administrator authority gets `NotFound` when it is not a member of the server and
  `Forbidden` when it is (R6h). Appointment and recovery are the only routes to Administrator besides creation.

### Audited administrator access and direct-message disclosure

- The audited actions in this document's scope: an instance administrator viewing current direct-message
  contents (DM-2); an administrator viewing previous versions — a server administrator for a server message, an
  instance administrator for a direct message (MSG-2); a server administrator deleting another member's server
  message (MSG-6); an instance administrator recovering a server (ADM-11, ADM-14); and, by ADR 0020 A18a, role
  changes (R2f), member removals, private-channel access changes, channel deletions (R6o), and server deletion
  (Q5c). Administrator actions on an account's credential or session are area 2's.
- Each record has the fields and exclusions of AUD-2 and the ADR 0020 A18e field set (identifier, time, actor,
  action, target type and identifier, server where one applies, outcome). Records are durable (AUD-3), kept 1
  year by default (A18c), readable by instance administrators through a read-only page and by operators in the database, and
  reading them is not audited (A18d). Each is written as part of its action; if it cannot be written the action
  fails, reports failure, and changes no state (AUD-4). Durable state lives in PostgreSQL (ARCH-3).
- **Denied records** (ADR 0020 A18e; rule delegated, DOC-2). An authenticated request that names one of the
  audited actions above, and is refused by an authorization, invariant, or precondition check, writes exactly one
  record with outcome `denied`: the refusals `Forbidden`, `NotFound`, `NotAMember`, `MemberRemovalForbidden`,
  `ServerRequiresAdministrator`, `LastChannelDeletionForbidden`, `RecoveryNotRequired`, `RecoveryTargetUnusable`,
  and `ServerNameConfirmationMismatch`. A request refused before an action is identified (no valid session, CSRF
  failure, malformed request) writes none, and a refusal of an unaudited action writes none. One exception: a refused
  instance-administrator DM view (DM-2) names two accounts and, when refused, may have no conversation to target, so
  it writes one `denied` record per named account (one for a self-pair) (`04` stage 9). The `denied` record
  is written after the refused transaction rolls back, so the refusal still changes no other state; if it cannot
  be written the refusal is still returned and the failure is logged operationally without content. An
  idempotent no-op appointment or demotion is a success, not a refusal, and writes nothing.
- The audit obligation grants no authority (derived from AUD-1 and MSG-2): it gives a non-member instance
  administrator no content access and gives a non-administrator author no view of their own previous versions.
  Copying content into a record to satisfy it would violate AUD-2.
- An instance administrator views a DM by naming the two accounts; there is no listing or search of
  conversations (ADR 0020 R6b). The notice "Instance administrators can read direct messages. Each access is
  recorded." appears permanently in every DM conversation header and as a notice the user must acknowledge
  before sending their first DM (DM-2; ADR 0020 R6e).

## Derived consequences

These follow necessarily from the cited decisions and are listed so enforcement rules are not mistaken for new
policy.

### Administrator status entails the confirmed powers

Any account counted as a server administrator, from either source, carries every ADM-4 power and the further
Administrator grants of ADR 0020 R1a: renaming and deleting the server (Q5c), renaming and deleting any channel
(Q9c), and managing agents (AGT-3). The decided reads that go with these are listing the server's outstanding
invitations (SRV-14) and reading the agent run records for the server's channels (AGT-17). Administrator also
carries every permission granted at Member (ADM-1, ADM-3).
Instance administrators have no further powers in servers (ADR 0020 R6b).

### Administrator-only actions require administrator status

A position granted an action reserved to server administrators (for example, removing members, ADM-12) must
count as a server administrator. Because ADM-2 allows only Administrator to count, Member holds no such action.

### First-release member rights are floors

Member holds exactly these floors and nothing else (ADR 0020 R1a). Every server member, or every account that can
see the resource, holds them:

- create a channel, including a private one (SRV-3);
- issue an invitation (SRV-10);
- view non-private channels and send there (SRV-4);
- send in any private channel the account can see (SRV-5);
- edit and delete messages the account authored, within MSG-1, only while the account can still see them; an author
  who has left, was removed, or lost private-channel access gets `NotFound` (ADR 0021 R7a).

A channel's creator, whatever their position, may also rename or delete it while they still have access (ADR 0020
Q9c). Every member holds exactly one position at all times (ADR 0020 R1c). The ladder cannot be edited and there are
no permission overrides in the first release (ADR 0020 R1d, R3a). The four membership floors are capabilities
granted at Member; sending in a visible private channel and acting on one's own messages are visibility and
authorship checks (R1b, closed at stage 1).

## Vocabulary

### Actors

| Term | Meaning |
| --- | --- |
| **Visitor** | A client with no valid session; not an authorization actor for server or channel actions (area 2). |
| **Account** | An authenticated local identity on one instance. Every authorization decision starts from the account the session names. |
| **Server member** | An account holding a current membership in the server. |
| **Ladder position holder** | A member at a position on the server's ladder; a higher position includes every lower position's permissions, assigned or not (ADM-1). Every member holds exactly one (ADR 0020 R1c). |
| **Server administrator** | An account holding Administrator on the server, or an instance administrator with a current membership there (ADM-3, ADM-6). |
| **Instance administrator** | An account holding the deployment-wide authority (ADM-6, ADM-8); separate authority, not a ladder position. |
| **Author** | The account that created a message. |
| **Conversation participant** | One of the two accounts in a 1:1 direct-message conversation. |
| **Target** | The account a membership, role, or access action concerns; may be the actor. |

An agent is not an actor here: it holds no membership or position (AGT-9) and acts with the tagging user's
visibility (`09-backend-agents.md`).

### Resources

| Term | Meaning |
| --- | --- |
| **Instance** | The deployment boundary. Every resource and authority here is instance-qualified (ID-1). |
| **Server** | A private container with a roster, at least one channel, and one ordered ladder. |
| **Membership** | The relationship between one account and one server; at most one per pair (ID-4). |
| **Role position** | Member or Administrator (ADM-2). |
| **Channel** | A named text conversation in one server, non-private or private; privacy cannot change after creation (ADR 0020 R4i). |
| **Private-channel access grant** | The record letting a specific added member see and send in a private channel, separate from the creator's and administrators' access. |
| **Invitation** | A single-use, time-limited secret admitting one account to one server (SRV-11, SRV-12). |
| **Message** | A text body by one author in one channel or conversation. A **server message** is posted in a server channel; a **direct message** in a conversation. |
| **Message version history** | Previous versions of an edited message (MSG-1, MSG-2). |
| **Direct-message conversation** | A 1:1 conversation on one instance (DM-1). |
| **WebSocket connection** | An authenticated real-time connection (WS-1); every delivered event is authorized immediately before delivery (RT-5). |

### Action vocabulary

The matrix uses the verbs **create**, **view**, **send**, **edit**, **delete**, **rename**, **manage** (add or
remove private-channel members, rename, delete; ADR 0020 R4g), **issue**, **accept**, **revoke**, **appoint**,
**demote**, **remove**, **leave**, **recover**, **restore**, **list**, and **acknowledge**. They are not permission
names. An action absent from this matrix, and from the matrices of the documents that own account, session, and
agent actions (`02-authentication-and-sessions.md`, `09-backend-agents.md`), is denied (ADR 0020 R6a).

## Authorization model

### Scope

Every decision is made within one instance, at one of five scopes:

- **Instance** — creating a server; viewing current direct-message contents; listing servers that need
  recovery; reading the audit page and every agent run record; listing one's own conversations; acknowledging
  the DM-access notice.
- **Server** — viewing, renaming, or deleting the server, creating a channel, issuing, listing, or revoking
  invitations, appointing, demoting, removing, leaving, recovering, reading the server's run records.
- **Channel** — viewing, sending, managing private-channel access, renaming, deleting, assigning agents.
- **Message** — editing, deleting, viewing previous versions.
- **Conversation** — reading current contents, sending, viewing previous versions.

A WebSocket connection adds no authority. It is authenticated at the handshake by the session cookie (WS-1,
WS-2); authorization is checked at subscription and reconnect (ADR 0020 M5a), every event it carries is authorized
at the resource's scope immediately before delivery (RT-5), and a send is refused when the sender cannot see the
target (RT-7). There is no timing bound beyond the delivery check (ADR 0020 M5b). Revalidation every 30 seconds is
a session safety net, not an authorization timing bound (WS-8). A revoked or ended session's connections close
immediately (WS-8); a session that merely expires is closed by the revalidation that detects it, within 30
seconds, with the same close code (ADR 0020 R5d). A lost resource authorization only filters that resource, and
the client receives a `stream_ended` frame naming the stream with no reason (RT-6, WS-9; ADR 0020 M5c).

### Decision inputs

A check evaluates at least:

1. The authenticated account the session names (AUTH-2).
2. The account's instance and the resource's instance; a session from one instance authenticates nothing on
   another (AUTH-2; `02-authentication-and-sessions.md` P17).
3. Whether the account holds a current membership, where membership is required.
4. The account's current ladder position, where a ladder permission applies.
5. Whether the account counts as a server administrator, evaluating both sources including the membership
   condition (ADM-3, ADM-6).
6. Whether the account is an instance administrator, where instance authority is required.
7. For a private channel: creator with access, explicitly added member, or server administrator (SRV-5).
8. For a message: authorship, and for an edit, age against the 24-hour boundary (MSG-1).
9. For a direct message: whether the account is a participant.
10. Resource state the decisions make part of the check: remaining channel count (SRV-2), remaining member
    administrators (ADM-9), and, for recovery, whether any member administrator is usable (ADM-15).
11. Account state where a decision uses it: deactivation (ADR 0020 Q15a) and restore lock (MSG-12) for ADM-15,
    and DM-access notice acknowledgement for a DM send (ADR 0020 R6e).

Every input is read from current state; authorization results are never cached (ADR 0020 R6j).

### Ladder evaluation

1. A check at position `P` passes when the capability is granted at `P` or any lower position (ADM-1).
2. A lower position contributes even when nobody holds it.
3. A holder of a higher position passes every lower-position check without holding the lower position.
4. A holder of a lower position fails a check for a capability granted only higher.
5. Checks use the current position, not a historical one; a change applies to the next check.
6. Every member holds exactly one position (ADR 0020 R1c), and no override changes steps 1–5 (ADR 0020 R3a).

### Administrator status

Server-administrator status is the authority for the ADM-4 powers and the ADR 0020 R1a grants, from either source
described under "Server administrators and the member-administrator invariant". Instance administrators hold no
further permissions (ADR 0020 R6b).

### Current state and denial

- Authorization denies by default (ADR 0020 R6a). Every check reads the actor's current membership, position, and
  administrator status; a removed or demoted member fails a check their former state would have passed. Delivery
  follows RT-5 and RT-6; closure on session revocation follows WS-8.
- A denied action changes no state (`01-product-domain.md` journey 8).
- The backend decides every denial. Hiding a frontend control is not an authorization decision, and a direct
  request is refused by the same rule (EXT-3).
- Disclosure (ADR 0020 R6h): a caller who cannot see a resource gets `NotFound`; `Forbidden` is returned only when
  the caller can see the resource but lacks the permission. Confirmed domain identifiers in
  `01-product-domain.md` keep their meaning; transport is area 5's.

## Scope and enforcement matrix

"Administrator" means a server administrator from either source; a non-member instance administrator is not one,
and its only server capability is recovery, beside the content-free audit-page and run-record reads. "Member"
means a current server member. Audited rows follow AUD-1 to AUD-4 and ADR 0020 A18a, and their refusals write a
`denied` record under "Denied records". A ledgered action (server or channel deletion, MSG-12, MSG-13) completes
every check here before its ledger entry is appended, so a refused one writes no ledger entry (ADR 0021).

### Instance and server actions

| Action | Authority | Scope and check | Refusal | Status |
| --- | --- | --- | --- | --- |
| Create a server | Instance administrator | Instance; actor is an instance administrator of the resource's instance (ADM-7); unlimited (ADR 0020 Q5b) | `ServerCreationForbidden` | Decided |
| Become a member at creation | Creating instance administrator | Server; automatic (SRV-1) | None | Decided |
| Hold Administrator at creation | The creator | Server; automatic (ADM-5) | None | Decided |
| Count as server administrator as an instance administrator | Instance administrator with a current membership | Server; membership plus instance authority, no appointment (ADM-6); no further powers (ADR 0020 R6b) | Non-member: `NotFound` for content actions (R6h) | Decided |
| List servers that need recovery | Any instance administrator, member or not | Instance; servers with no usable member administrator, by name and identifier only (ADR 0020 R2c; ADM-15) | `Forbidden` for an account without instance-administrator authority | Decided |
| List a server's members for recovery | Any instance administrator, member or not | Server; precondition ADM-15 read from current state; display names and usernames only, no content (ADR 0020 R2c) | `RecoveryNotRequired` when a usable member administrator exists; non-instance-administrator: `NotFound` (non-member) or `Forbidden` (member) (R6h) | Decided; name delegated (DOC-2) |
| Recover a server with no usable administrators | Any instance administrator, member or not | Server; precondition ADM-15 re-checked in the recovery transaction with the target's membership and usability; a usable picked member gets Administrator, or the actor becomes member and Administrator when there are no members or none is usable; audited (ADM-11, ADM-14, ADM-15; ADR 0020 R2c; ADR 0021 ADM-15a) | `RecoveryNotRequired`; `RecoveryTargetUnusable` for a deactivated or restore-locked target, or a self-join while a usable member exists (ADM-15a); `NotAMember` for a target who is no longer a member; non-instance-administrator: `NotFound` (non-member) or `Forbidden` (member) (R6h) | Decided; `RecoveryNotRequired` name delegated (DOC-2), `RecoveryTargetUnusable` named by ADR 0021 |
| Read the audit page | Any instance administrator, member or not (ADR 0020 A18d) | Instance; content-free records; reading is not audited | `Forbidden` | Decided |
| View or operate a server | A current member | Server; membership | `NotFound`, including for a non-member instance administrator (ADR 0020 R6h) | Decided |
| Appoint a server administrator | Any server administrator | Server; actor's status; target is a member; immediate, no acceptance; actor confirms; audited; a target already at Administrator is an idempotent no-op with no record (ADM-10; ADR 0020 R2a, R2f) | `Forbidden`; `NotAMember` for a non-member target | Decided |
| Demote Administrator to Member | Any server administrator, including self | Server; actor's status; membership kept; target not consulted; actor confirms; a member administrator remains; audited (ADM-10, ADM-9; ADR 0020 R2b, R2f, R6g) | `Forbidden`; `ServerRequiresAdministrator` | Decided |
| Remove a member | Any server administrator | Server; actor's status; not self (ADR 0020 R6f); a member administrator remains; audited (ADM-12; ADR 0020 R6o) | `MemberRemovalForbidden`; `ServerRequiresAdministrator` | Decided |
| Remove another server administrator | Any server administrator, including of the creator | Server; a member administrator remains (ADM-12; ADR 0020 R2d) | `ServerRequiresAdministrator` | Decided |
| Leave a server | The member | Server; actor is target; a member administrator remains (ADM-9) | `ServerRequiresAdministrator` | Decided |
| Remove a position other than by demotion | No one; no such operation (ADR 0020 R2e) | Server | Not applicable | Decided |
| Change the ladder, role names, or permissions | No one (ADR 0020 R1d) | Server | Not applicable | Decided |
| Set a permission override | No one; overrides do not exist (ADR 0020 R3a) | Not applicable | Not applicable | Decided |
| Read current server-channel content as an instance administrator | Member instance administrator | Server or channel; membership (ADM-6) | `NotFound` for a non-member (R6h) | Decided |
| Rename the server | Any server administrator (ADR 0020 Q5c, R1a) | Server; name 1–100 code points (Q5a) | `Forbidden` | Decided |
| Delete a server | Any server administrator (ADR 0020 Q5c, R6n) | Server; the request carries the typed server name and the backend compares it exactly with the current name (backend check, delegated, DOC-2); deletes every message under MSG-4 with a ledger entry appended after every check; audited | `Forbidden`; `ServerNameConfirmationMismatch` (name delegated, DOC-2) | Decided |

### Channel actions

| Action | Authority | Scope and check | Refusal | Status |
| --- | --- | --- | --- | --- |
| Name the first channel | The creator | Server; part of creation; non-private, suggested `general` (SRV-2; ADR 0020 Q9b) | None | Decided |
| Create a channel, non-private or private | Any member (SRV-3) | Server; membership | `NotFound` (non-member; R6h) | Decided |
| View a non-private channel | Any member (SRV-4) | Channel; membership | `NotFound` (non-member; R6h) | Decided |
| Send in a non-private channel | Any member (SRV-4) | Channel; membership | `NotFound` (non-member; R6h) | Decided |
| Delete the last channel | No one (SRV-2) | Server; refused when one channel remains | `LastChannelDeletionForbidden` | Decided; concurrency R6l |
| Rename or delete a non-last channel | Any server administrator; the creator while having access (ADR 0020 Q9c, R4g) | Channel; deletion deletes every message in it under MSG-4, removes its agent assignments and private-channel grants, and writes one ledger entry for the channel after every check (ADR 0021 Q9c; MSG-13); deletion audited (ADR 0020 R6o) | `Forbidden`; `NotFound` if not visible; `LastChannelDeletionForbidden` | Decided |
| Change a channel between private and non-private | No one (ADR 0020 R4i) | Channel | Not applicable | Decided |
| View a private channel | Creator with access; added member; any server administrator (SRV-5) | Channel; an administrator-creator keeps access by status (SRV-7) | `NotFound` (ADR 0020 R6h) | Decided |
| Send in a private channel | Everyone who can see it (SRV-5) | Channel; same as view | `NotFound` | Decided |
| See private-channel history on being added | An added member sees the full current history (ADR 0020 R4f) | Channel | None | Decided |
| Add or remove a private-channel member | Creator while having access; any server administrator (SRV-6) | Channel; target is a member; audited (ADR 0020 R6o) | `Forbidden`; `NotAMember` for a non-member target (R6h) | Decided |
| Read a private channel's access list (grantees, creator, creator-access state) | Creator while having access; any server administrator of its server; no one else (UI-2) | Channel; private channels only; a read, not audited; built at `10` stage 5 (`readChannelAccess`) | `NotFound` if the channel is not visible to the caller; `Forbidden` if it is (R6h) | Decided (ADR 0024) |
| Revoke the creator's access | Any server administrator, only while the creator is not a server administrator (SRV-7) | Channel; applies from the instant the creator loses administrator status (ADR 0020 R4d); earlier messages stay (R4j); audited (R6o). An attempt while the creator counts as a server administrator, from either source, is refused, not a silent no-op, and writes a `denied` record | `Forbidden` | Decided; refusal form derived (SRV-7, R6h, A18e) |
| Restore the creator's access | Any server administrator (SRV-7) | Channel; restores management (SRV-6); audited (R6o) | `Forbidden` | Decided |
| Manage while the creator's access is revoked | Creator refused; any server administrator may (SRV-6) | Channel | `NotFound` for the revoked creator | Decided |
| Manage after the creator leaves or is removed | Server administrators collectively (SRV-6; ADR 0020 R4h) | Channel; no automatic transfer | None | Decided |
| Manage after the creator loses administrator status | The creator keeps creator management while access stands (ADR 0020 R4d) | Channel | None | Decided |
| Added member adds or removes others | No one (ADR 0020 R4b) | Channel | `Forbidden` | Decided |
| Non-member instance administrator sees a private channel | No one (ADM-6) | Channel | `NotFound` (non-member; R6h) | Decided |
| Keep a grant across departure and rejoin | No one; cleared at the moment of leaving or removal; a returning creator regains no creator entitlement (SRV-8; ADR 0020 R4e) | Channel | `NotFound` | Decided |
| List the registered agents | Any server administrator of any server; any instance administrator, member or not (AGT-21) | Instance; the agent details of `09` P16, in the `05` agent-list row's form; never a credential | `Forbidden` for any other account | Decided |
| List a channel's agents | Whoever can see the channel (AGT-13; `09` P16) | Channel; the assigned agents with their `09` P16 details | `NotFound` if the channel is not visible (R6h) | Decided |
| Add or remove an agent in a channel | Any server administrator; not in DMs (AGT-3; ADR 0020 R1a) | Channel, private included; removal is ledgered (one content-free entry appended after every check), so a restore cannot bring the agent back (MSG-13; ADR 0021 AG15) | `AgentAssignmentForbidden` (`09-backend-agents.md`) | Decided |

### Invitations and membership actions

| Action | Authority | Scope and check | Refusal | Status |
| --- | --- | --- | --- | --- |
| Issue an invitation | Any member (SRV-10; ADR 0020 Q7a) | Server; membership; code per SRV-12, SRV-13 and ADR 0020 Q7b–d; 20 per account per hour (Q7i) | `NotFound` (non-member; R6h); over the limit, the issuance rate-limit refusal owned by `01` Q7l and `02` A8g | Decided |
| List the server's outstanding invitations | Any server administrator (SRV-14) | Server; unaccepted, unexpired, unrevoked invitations with issuer and creation and expiry times; never the code or its digest | `Forbidden` (member); `NotFound` (non-member, including a non-member instance administrator; R6h) | Decided |
| Revoke an invitation | The issuer while a member; any server administrator (ADR 0020 Q7e) | Invitation | `Forbidden` | Decided |
| Keep an issued invitation valid after the issuer departs | No one; every unaccepted invitation the issuer issued in that server becomes invalid in the same transaction as their leaving, removal, or account deletion (SRV-14) | Invitation | Acceptance refused as an invalid invitation (identifier owned by `01` Q7l) | Decided |
| Accept an invitation | Any authenticated account with a valid, unused code | Invitation; before issuance + 24 hours, unused, digest match (SRV-11, SRV-12); rate limited (AUTH-14; ADR 0020 A8b); grants Member (ADM-5); a refused acceptance does not consume the code (Q7f) | `InvitationExpired`; `InvitationAlreadyUsed`; `AlreadyMember` | Decided; not role-based |
| Rejoin after leaving or removal | New invitation; Member (SRV-9) | Server | Invitation errors | Decided |

An account already a member cannot gain a second membership (SRV-11); the attempt is refused with `AlreadyMember`
and the code is not consumed (ADR 0020 Q7j).

### Message, history, and direct-message actions

| Action | Authority | Scope and check | Refusal | Status |
| --- | --- | --- | --- | --- |
| Send a channel message | Whoever can see the channel (RT-7); a message tagging an assigned external agent also needs the author's current acknowledgement of its notice (`09` P16) | Channel; visibility; the `09` P16 gate inside the write transaction | See channel rows; `AgentDisclosureNotAcknowledged` when the gate fails, with nothing written | Decided |
| Edit one's own message before 24 hours | The author (MSG-1) | Message; authorship; age against the injected clock | `EditWindowExpired` at or after 24 hours | Decided |
| Delete one's own message | The author (MSG-1) | Message; authorship; no time limit (MSG-1 bounds only edits); not audited | `NotFound` if the message is not visible | Decided; an author who can no longer see the message gets `NotFound` (ADR 0021 R7a) |
| Edit another account's message | No one, administrators included (ADR 0020 Q13c) | Message | `Forbidden` | Decided |
| Delete another member's server message | Any server administrator, including a member instance administrator; audited (MSG-6; ADR 0020 R6m) | Server message; covers another administrator's messages | `Forbidden` | Decided |
| Delete an agent reply | Any server administrator; the tagging user (AGT-12) | Server message; an administrator's deletion is audited as MSG-6 (`09-backend-agents.md` P13); the tagging user's follows `02` A18a | `Forbidden` | Decided |
| Delete a server message as a non-member instance administrator | Refused (ADM-6; ADR 0020 R6m) | Server message | `NotFound` (non-member; R6h) | Decided |
| Delete a direct message as an instance administrator | No one (ADR 0020 Q13d) | Direct message | `Forbidden` | Decided |
| View current channel messages | Whoever can see the channel | Channel; visibility | See channel rows | Decided |
| View previous versions of a server message | Any server administrator; audited (MSG-2) | Server message | `Forbidden` (a member); `NotFound` otherwise (R6h) | Decided |
| View previous versions of a direct message | An instance administrator; audited (MSG-2) | Direct message | `Forbidden` (a participant); `NotFound` otherwise (R6h) | Decided |
| View one's own previous versions as a non-administrator | Refused (MSG-2) | Message | `Forbidden` | Decided |
| Use history access for current content, edit, or delete | Refused (MSG-2) | Message | `Forbidden` | Decided |
| Read a deleted message or its versions from the active store | No one (MSG-4) | Message; backups are the only exception (MSG-5); a content-free placeholder shows author and time (ADR 0020 Q13e) | `NotFound` | Decided; no cache, replica, or event-log guarantee is approved |
| Start or take part in a 1:1 conversation | Any registered account (DM-1) | Conversation; one per pair, reused; self-messaging allowed (ADR 0020 Q12a, Q12b) | `NotFound` | Decided |
| List one's own conversations | The account itself (ADR 0020 Q12a) | Instance; only conversations it participates in, with the other participant and last activity; no administrator listing (R6b) | None; another account's list is not addressable | Decided |
| Acknowledge an external agent's first-use notice | The account itself (AGT-13, AGT-24) | Instance; records the acknowledgement only when its fingerprint matches the agent's current external set (`09` P16) | `AgentNotFound`; `AgentDisclosureChanged` on a stale fingerprint, with nothing recorded | Decided |
| Acknowledge the DM-access notice | The account itself (ADR 0020 R6e) | Instance; records the acknowledgement once; repeating it changes nothing | None | Decided |
| Send a direct message | A participant who has acknowledged the notice (DM-1; ADR 0020 R6e) | Conversation; participation and acknowledgement | `NotFound` (non-participant); `DirectMessageNoticeNotAcknowledged` before acknowledgement (name delegated, DOC-2) | Decided |
| View current direct-message contents | A participant; an instance administrator naming both accounts, audited, over HTTP only (DM-2; ADR 0020 R6b, M5d) | Conversation | `NotFound` | Decided |
| Block another account | No one; no blocking (DM-1) | Conversation | Not applicable | Decided |

### Agent run-record reads

| Action | Authority | Scope and check | Refusal | Status |
| --- | --- | --- | --- | --- |
| Read every agent run record | Any instance administrator, member or not (AGT-17) | Instance; content-free AGT-17 fields only; the narrow metadata exception for a non-member instance administrator, granting no content, roster, or grant access | None for an instance administrator | Decided |
| Read a server's agent run records | Any server administrator of that server (AGT-17) | Server; records for that server's channels, private ones included | `Forbidden` (member); `NotFound` (non-member; R6h) | Decided |

Both reads back the read-only run-record page (AGT-22): an instance administrator sees every server's records and a
server administrator sees those of the servers they administer; the page grants nothing beyond AGT-17.

## Interactions with other documents

| Document | What this document uses | What stays there |
| --- | --- | --- |
| ADR 0016 | The decisions listed under "Governing decisions" | All decided policy; superseded ADRs 0001–0015 hold the rationale |
| ADR 0020 | Answers to R1–R6 and the related `01` Q5, Q6, Q7, Q9, Q10, Q12, Q13, Q15 answers cited above | All answers; authorization rules are applied here |
| ADR 0021 | ADM-15, ADM-15a, SRV-14, MSG-13 (including AG15 agent removal), Q9c (revised), the ledger write order | The ledger mechanism, anchoring, restore-required mode |
| `01-product-domain.md` | Vocabulary, confirmed error identifiers, journey 8, deactivation (Q15a) | Product rules not about authorization (naming, lifecycle, retention), invitation error identifiers (Q7l) |
| `02-authentication-and-sessions.md` | Authenticated account; instance-scoped sessions (P17); handshake authentication; P24's split | Registration, sign-in, sessions, bootstrap and operator commands (A10, A19), session-revocation mechanics (A21, A23), audit event set and retention (A18) |
| `04-messaging-and-realtime.md` | The requirement that delivered events are authorized | Event log, ordering, replay, delivery guarantees, `stream_ended` transport, ledger reapply of channel deletion |
| `05-api-surface-and-generated-types.md` | Confirmed domain error identifiers | Status codes, payloads, generated types, mapping of `NotFound` and `Forbidden` and of the identifiers this document names (R6i) |
| `06-packaging-deployment-and-operations.md` | Nothing directly | Configuration surface, audit storage operations, topology |
| `07-frontend-extensibility.md` | EXT-3 | Extension points; extensions add no backend permissions or roles (EXT-5) |
| `08-federation-boundaries-and-coherence.md` | Instance-qualified authority | Cross-instance identity, trust, and authority |
| `09-backend-agents.md` | AGT-3, AGT-12, AGT-17, AGT-21, AGT-22, AGT-24 assignment, reply-deletion, run-record read and page, registered-agent list, and acknowledgement authority; the P16 send gate | Agent definition, runs, visibility, record contents and retention |

## Errors

Domain-level identifiers; transport, status codes, and payloads are area 5's.

| Error | Raised when | Status |
| --- | --- | --- |
| `ServerCreationForbidden` | An account without instance-administrator authority creates a server | Confirmed (`01-product-domain.md`) |
| `NotAMember` | An appointment, demotion, private-channel add or remove, recovery grant, or other action names a target who is not a member (ADR 0020 R2a). A non-member actor gets `NotFound` instead (R6h) | Confirmed (`01-product-domain.md`; ADR 0020 R2a) |
| `RecoveryNotRequired` | A recovery member list or grant names a server that has a usable member administrator (ADM-15), including when one appeared after the list was read | Owned by `01-product-domain.md` (name delegated there, DOC-2) |
| `RecoveryTargetUnusable` | A recovery grant picks a deactivated or restore-locked member, or the actor self-joins while a usable member exists (ADM-15a), including when the target's state changed after the list was read | Owned by `01-product-domain.md` (ADR 0021 ADM-15a) |
| `ServerNameConfirmationMismatch` | A server deletion's typed name does not equal the current server name | Owned by `01-product-domain.md` (name delegated there, DOC-2) |
| `DirectMessageNoticeNotAcknowledged` | A DM send by an account that has not acknowledged the DM-access notice | Name delegated (DOC-2); transport area 5's |
| `AlreadyMember` | An account that is already a member accepts an invitation; the code is not consumed | Decided (ADR 0020 Q7j) |
| `MemberRemovalForbidden` | An account without removal authority removes a member, or an administrator targets themselves through removal (ADR 0020 R6f) | Confirmed (`01-product-domain.md`) |
| `ServerRequiresAdministrator` | An operation would leave zero member administrators | Confirmed (`01-product-domain.md`) |
| `LastChannelDeletionForbidden` | The only remaining channel is deleted | Confirmed (`01-product-domain.md`) |
| `EditWindowExpired` | An edit at or after creation + 24 hours | Confirmed (`01-product-domain.md`) |
| `InvitationExpired` | Acceptance at or after issuance + 24 hours | Confirmed (`01-product-domain.md`) |
| `InvitationAlreadyUsed` | An invitation that already produced a membership is accepted again | Confirmed (`01-product-domain.md`) |
| `NotFound` | The caller cannot see the resource: a private channel it lacks access to, a deleted message, a conversation it is not party to | Decided (ADR 0020 R6h) |
| `Forbidden` | The caller can see the resource but lacks the permission: appointment, demotion, history access, message modification, channel rename or delete, private-channel management, revoking an administrator-creator's access, server rename or delete, listing invitations, reading a server's run records, the audit page, recovery by a member without instance authority | Decided (ADR 0020 R6h) |
| `AgentAssignmentForbidden` | A non-administrator adds or removes an agent | Owned by `09-backend-agents.md` (AGT-3) |
| `AgentDisclosureNotAcknowledged` | A channel send tags an assigned external agent whose current notice its author has not acknowledged; nothing is written | Owned by `09-backend-agents.md` (P16); transport area 5's |
| `AgentDisclosureChanged` | An acknowledgement's fingerprint is not the agent's current external set; nothing is recorded | Owned by `09-backend-agents.md` (AGT-24; P16); transport area 5's |
| `AuditWriteFailed` | An audited action's record cannot be written; the action fails and changes no state (AUD-4) | Name delegated (DOC-2, R6i); transport area 5's |

## Configuration

This document names no configuration key; no authorization rule is operator-configurable (ADR 0020 R1d, R3a).
Values that bear on this document and are owned elsewhere:

| Value | Default | Owner |
| --- | --- | --- |
| Audit record retention | 1 year, at least 90 days (ADR 0020 A18c) | `02`, `06` |
| Invitation issuance limit | 20 per account per hour (ADR 0020 Q7i) | `01` |
| Invitation acceptance limit window | 15 minutes, by client source and by account (ADR 0020 A8b) | `02` |

An implementation must not add a catalogue beyond Member and Administrator, a permission beyond R1a, an override,
or a live-connection rule beyond RT-5, RT-6, WS-8, and ADR 0020 M5a–M5c.

## Additional dependencies

None. The repository has no dependency manifest, and this document selects no authorization library or policy
engine. A change that adds one records the exact version here and pins it once manifests exist.

## Testing

Tests use an isolated test database or an in-memory repository, create their own instance data, inject the clock
for the 24-hour edit boundary, make no network calls, use no wall-clock sleeps, and do not depend on order.
Concurrency tests run against a local, isolated PostgreSQL database; an in-memory fake may supplement but not
replace it.

Test-only fixtures:

- A ladder `Member < Administrator` with test capability tokens `cap.member` and `cap.admin`, used for the
  evaluator tests T1–T4; other tests use the decided permissions.
- A test-designated server administrator: a member holding Administrator or a member instance administrator. A
  non-member instance administrator is used only for no-access and recovery cases.
- A setup-complete instance and instance-administrator authority, set through the harness as
  `02-authentication-and-sessions.md` does (A10 owns the command).
- An audit sink capturing one record per audited action. Field assertions may use an in-memory sink; durability
  is verified against the implementation's durable store in PostgreSQL (ARCH-3, AUD-3). Tests assert the AUD-2
  and ADR 0020 A18e fields and the absence of copied content.
- A ledger storage adapter (append-only, in a temporary directory) that records appended entries, so tests can
  assert that a deletion appended exactly one entry and a refused action appended none (ADR 0021).
- Deactivated and restore-locked accounts, set through the harness as `01-product-domain.md` and
  `02-authentication-and-sessions.md` set them (ADR 0020 Q15a; MSG-12).
- A pause hook inside the recovery transaction, after its precondition read and before commit, so race tests
  interleave deterministically on the isolated PostgreSQL database.

Each case is **determinable**.

1. **T1 — Ladder inheritance is monotonic.** Given `cap.member` at Member, `cap.admin` only at Administrator, and
   holders of each, when checked, both pass `cap.member` and the Member holder fails `cap.admin`.
   *Determinable* (ADM-1, ADM-2).
2. **T2 — An unassigned lower position still contributes.** Given nobody holds Member and `cap.member` is granted
   only there, an Administrator holder passes `cap.member`. *Determinable* (ADM-1).
3. **T3 — A check resolves by position, not by an assigned set.** Given a member assigned only Administrator, both
   Member and Administrator capabilities pass. *Determinable* (ADM-1).
4. **T4 — A higher-only capability is denied below it.** Given `cap.admin` only at Administrator, a Member holder
   and a non-member both fail. *Determinable* (ADM-1).
5. **T5 — Server creation requires instance-administrator authority.** Given instance administrator A and ordinary
   account N, N's creation fails with `ServerCreationForbidden` and no server exists; A's succeeds.
   *Determinable* (ADM-7).
6. **T6 — Creation grants membership, Administrator, and a named first channel.** When an instance administrator
   creates a server naming the first channel, they are a member, hold Administrator, and the channel exists and is
   non-private. *Determinable* (SRV-1, SRV-2, ADM-5; ADR 0020 Q9b).
7. **T7 — Administrator always counts as a server administrator.** A member holding Administrator counts for every
   ADM-4 action whether or not Member is assigned; a new server's creator makes it administered from creation.
   *Determinable* (ADM-3).
8. **T8 — Any Administrator appoints another member.** Given a non-creator Administrator and another member, when
   the Administrator appoints the member, the member holds Administrator and counts as a server administrator at
   once, with no acceptance step and no higher authority, and one audit record (actor, target, appoint, time,
   server, outcome) is written. Appointing a non-member fails with `NotAMember`. Appointing the same member again,
   and demoting a member who holds Member, each succeed, change nothing, and write no record. *Determinable*
   (ADM-10; ADR 0020 R2a, R2f).
9. **T9 — A non-administrator cannot appoint an administrator.** Given two ordinary members, an appointment
   attempt by one fails with `Forbidden`, the target does not count, and a `denied` audit record is written.
   *Determinable* (ADM-10; ADR 0020 R6h, A18e).
10. **T10 — An administrator removes an ordinary member without a reason.** When a server administrator removes a
    member supplying no reason, the member no longer belongs. *Determinable* (ADM-12).
11. **T11 — A non-administrator cannot remove a member.** One ordinary member removing another fails with
    `MemberRemovalForbidden`; both remain. *Determinable* (ADM-12).
12. **T12 — An administrator removes another administrator while one remains.** Given two server administrators,
    when one removes the other, the removed one no longer belongs and the actor remains. *Determinable* (ADM-12).
13. **T13 — The last member administrator cannot leave.** Given exactly one member administrator, a leave attempt
    fails with `ServerRequiresAdministrator` and they remain; a non-member instance administrator never counts.
    *Determinable* (ADM-9).
14. **T14 — The last member administrator cannot be removed.** Given exactly one member administrator, removal
    fails with `ServerRequiresAdministrator` and they remain. *Determinable* (ADM-9).
15. **T15 — The last member administrator cannot be demoted.** Given exactly one member administrator, demotion,
    including self-demotion, fails with `ServerRequiresAdministrator` and they remain an administrator; no
    separate role-removal operation exists. *Determinable* (ADM-9, ADM-10; ADR 0020 R2e, R6g).
16. **T16 — Replacing the sole administrator permits departure.** Given one administrator and another member, when
    the administrator appoints the member and then leaves, the leave succeeds and the appointee remains an
    administrator. *Determinable* (ADM-9, ADM-10; ADR 0020 R2a).
17. **T17 — Concurrent operations cannot leave zero member administrators.** Given two member administrators A
    and B on an isolated PostgreSQL database, each of these pairs runs concurrently from a fresh fixture: both
    leave; A leaves while B demotes themselves; A removes B while B leaves; A and B demote each other; A deletes
    their account while B leaves; and, with B a member instance administrator without Administrator, the operator
    removes B's instance authority while A leaves. In every pair exactly one operation succeeds, the other fails
    with `ServerRequiresAdministrator`, and a fresh transaction reads one remaining member administrator.
    *Determinable* (ADM-9; ADR 0020 Q15a); mechanism R6l.
18. **T18 — Rejoining starts at Member.** A former member rejoining without an invitation is denied; with a new
    invitation they become a member at Member. *Determinable* (SRV-9, ADM-5).
19. **T19 — A member creates a channel and a non-member cannot.** Given a member, an ordinary non-member, and a
    non-member instance administrator, the member's private and non-private creations succeed; each non-member's
    fails with `NotFound` (R6h) and creates nothing. *Determinable* (SRV-3, ADM-6).
20. **T20 — Deleting the last channel is refused.** Given one channel, deletion fails with
    `LastChannelDeletionForbidden` and the channel remains. *Determinable* (SRV-2).
21. **T21 — Non-private channels are visible and sendable for every member.** Given a non-private channel, a
    member who is neither creator nor administrator succeeds at viewing and sending; an ordinary non-member and a
    non-member instance administrator are denied. *Determinable* (SRV-4, ADM-6).
22. **T22 — Private-channel visibility follows the confirmed set.** Given a private channel, its creator, an added
    member, and a test-designated server administrator can view it; an unadded member gets `NotFound`. A member
    instance administrator counts as administrator; a non-member does not. *Determinable* (SRV-5, ADM-6;
    ADR 0020 R6h).
23. **T23 — The creator and administrators manage private-channel access.** Given two unadded members, the creator
    adds one and an administrator the other, and both can see it, including messages sent before they were added;
    after the creator removes the first and the administrator the second, neither can. An added member's attempt
    to add a third member fails with `Forbidden`, and adding an account that is not a server member fails with
    `NotAMember`; each refusal writes one `denied` record and grants nothing. Each change writes one audit record.
    *Determinable* (SRV-6; ADR 0020 R4b, R4f, R6h, R6o, A18e).
24. **T24 — Revocation applies only to a creator who is not a server administrator.** Given a private channel
    whose creator holds neither source, when an administrator revokes the creator's access, the creator cannot
    view, send, or manage while the administrator can, and the creator's earlier messages remain; after
    restoration the creator can again. Given a second channel whose creator holds Administrator, and a third whose
    creator is a member instance administrator without Administrator, a revoke attempt by any server administrator
    fails with `Forbidden`, writes one `denied` record, and the creator keeps view, send, and management access.
    *Determinable* (SRV-6, SRV-7; ADR 0020 R4j, R6h, A18e).
25. **T25 — Everyone who can see a private channel can send.** The creator, an added member, and a
    test-designated administrator each send successfully; an unadded member is denied. *Determinable* (SRV-5).
26. **T26 — Administrators control a private channel collectively after the creator leaves or is removed.** Given
    the creator left (and, in a second case, was removed), two administrators independently add or remove members,
    both succeed and both can see it; no transfer is required. *Determinable* (SRV-6; ADR 0020 R4h).
27. **T27 — Any member issues an invitation and a non-member cannot.** A member's issue succeeds; an ordinary
    non-member and a non-member instance administrator are denied with `NotFound` (R6h). *Determinable* (SRV-10,
    ADM-6).
28. **T28 — The author edits and deletes within the confirmed rules.** With an injected clock, an edit at
    `T+23:59:59` succeeds and keeps the previous version; an edit at exactly `T+24:00:00` or later fails with
    `EditWindowExpired`; the author's delete removes the message from the active store. *Determinable* (MSG-1,
    MSG-4).
29. **T29 — Only authors edit, and administrators delete other members' server messages.** Given an ordinary
    author, another ordinary member, and a test-designated ladder Administrator, the other member's delete is
    refused and the administrator's removes it from the active store; an edit by the other member and by the
    administrator each fails with `Forbidden` and the message is unchanged. *Determinable* (MSG-1, MSG-6;
    ADR 0020 Q13c).
30. **T30 — Previous versions follow the confirmed administrator rules.** For an edited server message, a
    test-designated server administrator sees the previous version; a non-administrator author and an ordinary
    member do not. For an edited direct message, an instance administrator sees it; a server administrator who is
    not an instance administrator, the non-administrator author, and a non-participant do not. *Determinable*
    (MSG-2).
31. **T31 — Direct messages are limited to participants and visible to instance administrators.** Given a
    conversation between A and B and a third account C, B reads A's message, C gets `NotFound`, and an instance
    administrator naming A and B can view current contents. When A leaves or is removed from a server, the
    conversation remains accessible to A and B. An instance administrator's delete of a DM is refused.
    *Determinable* (DM-1, DM-2, SRV-9; ADR 0020 R6b, Q13d).
32. **T32 — Authority does not cross an instance boundary.** Given two backend instances started by the harness
    with distinct instance identifiers and separate isolated databases, when an instance administrator of A
    sends a request naming a server identifier taken from B, the request is refused with `NotFound`, B's state
    is unchanged, and a session cookie issued by A does not
    authenticate on B. *Determinable* (ID-1, AUTH-2).
33. **T33 — A denial changes no state.** A non-member and a non-member instance administrator each attempt a
    server-scoped action; each is refused and server, membership, channel, and message counts are unchanged.
    *Determinable* (`01-product-domain.md` journey 8; ADM-6).
34. **T34 — A hidden client control is not an authorization decision.** An action the frontend would not offer,
    requested directly, is refused by the same server-side rule. *Determinable* (EXT-3).
35. **T35 — Membership loss applies to the next HTTP request.** A member removed while holding a valid session is
    refused on the next HTTP request for the server's content; the session remains valid for other actions until
    revoked under `02-authentication-and-sessions.md` A21. *Determinable* (ADM-12; ADR 0020 R6j).
36. **T36 — A role or administrator-status change stops affected delivery.** Given an open connection and a
    member whose position or administrator status changes, the next event for a resource the new state forbids
    is not delivered, the client receives `stream_ended` for that stream with no reason, the connection stays
    open, and unaffected streams continue. *Determinable* (RT-5, RT-6, ADM-13; ADR 0020 M5b, M5c).
37. **T37 — A private-channel access revocation stops that channel's delivery.** Given a connection receiving a
    private channel's events, after the account's access is revoked no further event for that channel is
    delivered, the connection stays open, and unrelated streams continue. *Determinable* (RT-6).
38. **T38 — A membership removal stops server-scoped delivery and keeps direct messages.** After a connected
    member is removed, server-scoped events stop, the connection stays open, and direct-message events continue.
    *Determinable* (RT-6, SRV-9).
39. **T39 — An action outside the matrix is denied.** A request for an action no decision grants (for example,
    an ordinary member renaming the server) is refused and changes no state. *Determinable* (ADR 0020 R6a).
40. **T40 — No override mechanism exists.** No operation accepts a permission override or ladder edit; a request
    to set one is refused, and every check resolves from the position and the decided rules alone. *Determinable*
    (ADR 0020 R1d, R3a).
41. **T41 — The ladder has exactly Member and Administrator.** A server's ladder has exactly Member (lowest) and
    Administrator (highest); Administrator counts and Member does not; every member holds exactly one position.
    *Determinable* (ADM-2, ADM-3; ADR 0020 R1c).
42. **T42 — Instance-administrator server status follows membership and is separate authority.** A member
    instance administrator with no appointment counts as a server administrator with the ADM-4 powers whether or
    not they hold Administrator; a non-member instance administrator does not count and is refused with
    `NotFound` (R6h) for content actions, while recovery stays a separate capability. *Determinable* (ADM-6, ADM-11).
43. **T43 — Departure clears a private-channel grant.** Given an added member with a grant, once they leave (and,
    in a second case, are removed) the grant is cleared at that moment; after rejoining with a new invitation they
    cannot see or send until the creator with access or an administrator adds them again. A creator who departs
    and rejoins likewise has no creator entitlement and must be added. *Determinable* (SRV-8; ADR 0020 R4e).
44. **T44 — An instance administrator can recover a server with no administrators.** Given a fixture server with
    no server administrators and members M1, M2, a non-member instance administrator invokes recovery, sees only
    the members' display names and usernames, and picks M1; M1 holds Administrator, the actor gains no membership
    or content access, and one audit record names actor, server, recovery, and time. Given a fixture server with no
    members, the actor makes themselves member and Administrator, and that is audited. Given a server whose only
    member administrator is deactivated (and, in a second case, restore-locked), the server appears in the
    finding-servers list and recovery succeeds the same way. *Determinable* (ADM-11, ADM-14, ADM-15, AUD-1;
    ADR 0020 R2c).
45. **T45 — Recovery does not relax the member-administrator invariant.** Given exactly one member administrator,
    leaving, removal, or demotion that would leave none is refused with `ServerRequiresAdministrator` although
    recovery exists. *Determinable* (ADM-9, ADM-11).
46. **T46 — Deleted messages and versions are unavailable from the active store.** Given a deleted message with a
    previous version, the author, an ordinary member, a ladder Administrator, and an instance administrator each
    see neither current content nor versions from the active store, only the content-free placeholder.
    *Determinable* (MSG-4, MSG-5; ADR 0020 Q13e).
47. **T47 — Concurrent last-channel deletions cannot leave zero channels.** Given exactly two channels on an
    isolated PostgreSQL database, two concurrent deletions leave at least one channel and at least one fails with
    `LastChannelDeletionForbidden`. *Determinable* (SRV-2); mechanism R6l.
48. **T48 — An instance administrator's direct-message access is audited.** When a non-participant instance
    administrator views a conversation's current contents, the read succeeds and exactly one record names the
    administrator, the conversation, the view action, and the time, with no conversation text; a participant's
    read writes no such record. *Determinable* (DM-2, AUD-1, AUD-2).
49. **T49 — Viewing previous versions is audited under the confirmed administrator rules.** A test-designated
    server administrator viewing an edited server message's versions writes one record (administrator, message,
    view action, time, no copied version); an instance administrator viewing a direct message's versions writes
    the same shape; a refused non-administrator request changes no state. *Determinable* (MSG-2, AUD-1).
50. **T50 — Deleting another member's server message is audited.** An administrator's deletion of another member's
    message writes one record (administrator, message, delete action, time, no body); the author deleting their
    own writes none. *Determinable* (MSG-6, AUD-1).
51. **T51 — Audit records carry the decided fields and no content or credential.** For each audited action, the
    record holds identifier, time, actor, action, target type and identifier, server where applicable, and outcome,
    and contains no message body, previous version, conversation text, password, password hash, session credential
    or digest, handshake ticket, or invitation code. *Determinable* (AUD-2; ADR 0020 A18e).
52. **T52 — The direct-message access notice states the confirmed power.** An account opening any conversation
    sees "Instance administrators can read direct messages. Each access is recorded." in its header, and cannot
    send a first DM until it has acknowledged the notice. *Determinable* (DM-2; ADR 0020 R6e).
53. **T53 — A member instance administrator appoints without the Administrator position.** A member instance
    administrator without Administrator appoints another member, who then counts as a server administrator.
    *Determinable* (ADM-10; ADR 0020 R2a).
54. **T54 — Holding the Administrator position changes nothing about instance authority.** When the fixture grants
    a member instance administrator Administrator and later demotes them, administrator status and every ADM-4 power
    are unchanged at each step. *Determinable* (ADM-6; ADR 0020 R2d).
55. **T55 — Creator non-revocability covers both administrator sources.** Given private channels whose creators
    hold only Administrator, only member instance-administrator authority, and both, a revoke attempt
    fails with `Forbidden` and writes one `denied` record, and each keeps visibility, send, and management; a
    creator with neither is revoked as in T24. *Determinable* (SRV-7; ADR 0020 R6h, A18e).
56. **T56 — Audit records survive a restart of the audit store.** Given an isolated database, perform each audited
    action, close and reopen the store; each record is still present with actor, affected resource, action, and
    time and no copied content; a buffer that loses records fails. *Determinable* (AUD-3; storage in PostgreSQL
    per ARCH-3).
57. **T57 — Revoking a session closes its connection without waiting for revalidation.** Given an open
    connection, an injected clock before the next 30-second revalidation, and a session that is revoked or ended,
    the connection closes and every stream ends without advancing the clock, a delivery attempt, or a client
    message. A session that only reaches its deadline is closed by the next revalidation, within 30 seconds, with
    the same close code. For a lost resource authorization (T36–T38) the connection stays open. *Determinable*
    (WS-8, WS-9; ADR 0020 R5d); close code R5c.
58. **T58 — A server administrator demotes an administrator to Member while another member administrator
    remains.** Given two member administrators, one demotes the other after confirming: the target is not asked,
    keeps membership, holds Member, and no longer counts; the actor remains; one audit record is written.
    Demoting the only member administrator fails with `ServerRequiresAdministrator` and the position is unchanged.
    An administrator removing themselves through the removal path fails with `MemberRemovalForbidden`.
    *Determinable* (ADM-9, ADM-10; ADR 0020 R2b, R2f, R6f).
59. **T59 — An audited action fails when its record cannot be written.** With the audit store made to refuse a
    write, each audited action fails, reports failure, and changes no state; when the store accepts, the action
    succeeds with exactly one record. *Determinable* (AUD-4).
60. **T60 — Server rename and deletion are administrator-only.** An ordinary member's rename or delete of the
    server fails with `Forbidden`. A server administrator renames it; a delete whose typed name is missing or
    differs from the current name fails with `ServerNameConfirmationMismatch`; with the exact name, the server and
    every message in it are gone from the active store, the ledger adapter holds exactly one new entry, and one
    audit record is written. Each refusal appends no ledger entry, changes no state, and writes one `denied`
    record. *Determinable* (ADR 0020 Q5c, R1a, R6n, A18e; ADR 0021 ledger write order).
61. **T61 — Channel rename and deletion follow creator access and administrator status.** Given a non-last
    channel, an ordinary member who did not create it fails with `Forbidden`; its creator with access renames and
    deletes it; a creator whose private-channel access is revoked cannot; a server administrator can. Each deletion
    writes one audit record. Given a private channel with messages (one with a previous version), an added
    member's grant, and an assigned agent, its deletion leaves no message content or version in the active store,
    no grant, and no assignment, and the ledger adapter holds exactly one entry naming the channel and no content;
    a refused deletion, including the last channel's, appends none. *Determinable* (ADR 0020 Q9c, R4g, R6o;
    ADR 0021 Q9c; MSG-4, MSG-13).
62. **T62 — Disclosure distinguishes invisible from forbidden.** An unadded member requesting a private channel's
    rename, and a non-participant requesting a conversation, each get `NotFound` with no hint the resource exists;
    an ordinary member requesting the previous versions of an edited message in a non-private channel gets
    `Forbidden`. *Determinable*
    (ADR 0020 R6h).
63. **T63 — A creator who loses administrator status becomes revocable.** Given a private channel whose creator
    holds Administrator, after the creator is demoted they keep creator management while their access stands, and
    from that moment a server administrator can revoke their access. *Determinable* (SRV-7; ADR 0020 R4d).
64. **T64 — Recovery is refused while a usable member administrator exists.** Given a server with one usable
    member administrator and other members, a non-member instance administrator's member-list request and grant
    each fail with `RecoveryNotRequired`; no roster is returned, no position changes, and each writes one `denied`
    record. An ordinary member without instance authority gets `Forbidden`, and an ordinary non-member gets
    `NotFound`, for both. *Determinable* (ADM-11, ADM-15; ADR 0020 R2c, R6h, A18e).
65. **T65 — Only usable administrators count for recovery, and every member administrator counts for ADM-9.**
    Given a server with a usable member administrator A and a deactivated member administrator D, A leaves
    successfully because D counts for ADM-9; the server then appears in the finding-servers list, and recovery
    succeeds. Deactivating a server's only member administrator through the harness is not refused by ADM-9.
    *Determinable* (ADM-9, ADM-15; ADR 0020 Q15a).
66. **T66 — Recovery re-checks its precondition against concurrent changes.** On an isolated PostgreSQL database,
    given a server whose only member administrator D is deactivated and members M1 and M2, each interleaving uses
    the pause hook after the recovery grant's precondition read:
    - *Recovery against appointment.* While instance administrator X's grant to M1 is paused, D is reactivated and
      D appoints M2, both committing; X's grant then fails with `RecoveryNotRequired`, M1 holds Member, M2 holds
      Administrator, and one `denied` record names X. In the reverse order X's grant commits first, the
      reactivation and D's appointment then succeed, and M1 and M2 both hold Administrator.
    - *Recovery against operator grant.* While X's grant is paused, the operator grants instance authority to M2;
      X's grant then fails with `RecoveryNotRequired`.
    - *Recovery against recovery.* Two instance administrators X and Y grant M1 and M2 concurrently; exactly one
      succeeds, the other fails with `RecoveryNotRequired`, and one success and one `denied` record are written.
    - *Target departs.* While X's grant to M1 is paused, M1 leaves; X's grant fails with `NotAMember`.
    *Determinable* (ADM-15; ADR 0020 R2c); mechanism R6l.
67. **T67 — The finding-servers list is limited and instance-administrator-only.** Given servers with a usable
    member administrator, with none, with only a deactivated one, and with no members, an instance administrator's
    list holds exactly the last three, each with name and identifier only; an ordinary account gets `Forbidden`.
    *Determinable* (ADR 0020 R2c; ADM-15).
68. **T68 — Departing issuers' invitations die, and administrators list outstanding invitations.** Given member I
    with two unaccepted invitations and one accepted, when I leaves (and, in further cases, is removed, or deletes
    their account), both unaccepted invitations are refused on acceptance in the next request and are absent from
    the list; the accepted membership is unaffected. A server administrator's list shows each outstanding
    invitation's issuer, creation time, and expiry time and contains no code or digest; an ordinary member gets
    `Forbidden` and a non-member instance administrator `NotFound`. *Determinable* (SRV-14; ADR 0020 R6h).
69. **T69 — Run-record reads follow AGT-17.** Given run records for two servers, a non-member instance
    administrator reads every record and receives only the AGT-17 fields, and the same account still gets
    `NotFound` for either server's channels, messages, and roster; a server administrator reads only their own
    server's records, private channels included; an ordinary member gets `Forbidden`. *Determinable* (AGT-17,
    ADM-6).
70. **T70 — The audit page is instance-administrator-only.** An instance administrator, member of no server, reads
    records for every server; an ordinary account gets `Forbidden`; neither read writes an audit record.
    *Determinable* (ADR 0020 A18d).
71. **T71 — Own conversation list and the notice gate.** Given accounts A, B, C with conversations A–B and B–C, A's
    list holds only A–B with B and its last activity; no request lets A or an instance administrator list B–C. A
    DM send by A before acknowledging fails with `DirectMessageNoticeNotAcknowledged` and stores nothing; after A
    acknowledges (twice, the second changing nothing) the send succeeds. *Determinable* (ADR 0020 Q12a, R6b, R6e).
72. **T72 — Denied records follow the defined rule.** A member's refused server deletion writes one `denied`
    record; a refused unaudited action (an ordinary member's server rename) writes none; a server-deletion request
    with an invalid CSRF token writes none; an idempotent no-op appointment writes none. With the audit store
    refusing writes, a refused audited action is still refused and changes no state. *Determinable* (ADR 0020
    A18e; AUD-4).
73. **T73 — Recovery targets must be usable.** On an isolated PostgreSQL database, given server S with no usable
    member administrator and members U (usable), D (deactivated), and L (restore-locked), when instance
    administrator X picks D, and then L, each fails with `RecoveryTargetUnusable`, no position or membership
    changes, and each writes one `denied` record; when X tries to self-join S, it fails with
    `RecoveryTargetUnusable` because U is usable; when X picks U, U holds Administrator. Given server S2 whose every
    member is deactivated or restore-locked, a non-member X makes themselves member and Administrator of S2, gains
    no content access beyond that membership, and one audit record is written. With the pause hook after the
    grant's precondition read, U is deactivated while X's grant to U is paused; the grant then fails with
    `RecoveryTargetUnusable`. *Determinable* (ADM-14, ADM-15a; ADR 0020 R2c, A18e).
74. **T74 — Removing an agent from a channel is ledgered.** Against an isolated PostgreSQL database and a
    simulated ledger store, when a server administrator removes an assigned agent from a channel, then one
    content-free ledger entry is appended before commit; when an ordinary member's removal is refused with
    `AgentAssignmentForbidden`, no entry is appended and the assignment remains (MSG-13; ADR 0021 AG15; reapply is
    tested in `04` and `06`). *Determinable.*
75. **T75 — Only administrators list the registered agents.** Given a member holding Administrator on one server,
    an instance administrator who is a member of no server, and an account that administers no server, when each
    lists the registered agents, then the first two receive the list with no credential and the third is refused
    with `Forbidden`. A member who can see a private channel lists its agents, and a member without access gets
    `NotFound`. The send gate and acknowledgement rows are tested in `09` T19. *Determinable* (AGT-21; `09` P16).

## Acceptance criteria

- [ ] Each server has one fixed ladder with exactly Member (lowest) and Administrator (highest); a higher position
  includes every lower permission, assigned or not; every member holds exactly one position; no override or ladder
  edit exists (ADM-1, ADM-2; ADR 0020 R1c, R1d, R3a).
- [ ] A check resolves against the member's current position, not a set of independently assigned roles, and is
  never cached (ADR 0020 R6j).
- [ ] Member holds exactly the floors; Administrator holds ADM-4 plus server and channel rename and delete and
  agent management (ADR 0020 R1a).
- [ ] The creating instance administrator becomes a member, holds Administrator, and names the first channel.
- [ ] Administrator counts as a server administrator and Member does not (ADM-3).
- [ ] A new server has a member administrator from creation.
- [ ] A member instance administrator is a server administrator with the ADM-4 powers without appointment; a
  non-member instance administrator is not and has no server content access; holding Administrator changes
  nothing about that status (ADM-6).
- [ ] An instance administrator can recover a server with none by picking a listed usable member, or by joining as
  member and Administrator when the server has no members or none is usable; a deactivated or restore-locked pick
  fails with `RecoveryTargetUnusable`; recovery otherwise grants no membership or content access and does not relax
  ADM-9 (ADM-11, ADM-14, ADM-15a; T73).
- [ ] Recovery's member list and grant are available only while the server has no usable member administrator,
  re-checked inside the grant's transaction, and are otherwise refused with `RecoveryNotRequired`; a deactivated or
  restore-locked administrator does not count for recovery and still counts for ADM-9 (ADM-15); the
  finding-servers list shows exactly those servers by name and identifier (T64–T67).
- [ ] Only instance administrators create servers; others get `ServerCreationForbidden`.
- [ ] Any server administrator, from either source, can appoint another member to Administrator immediately after
  confirming; a non-member target gets `NotAMember` (ADM-10; ADR 0020 R2a).
- [ ] A server administrator can demote Administrator to Member, including themselves, keeping membership; a
  demotion leaving no member administrator is refused with `ServerRequiresAdministrator` (ADM-10; ADR 0020 R2b,
  R6g).
- [ ] Only server administrators remove members, without a reason, and not themselves; others get
  `MemberRemovalForbidden`; a member instance administrator holds the power and a non-member does not.
- [ ] A server administrator can remove or demote another, including the creator, while a member administrator
  remains (ADR 0020 R2d).
- [ ] No operation leaves zero member administrators, including under concurrent attempts; a non-member instance
  administrator never satisfies the requirement (ADM-9).
- [ ] Leaving or removal retains messages; rejoining needs a new invitation and starts at Member (SRV-9).
- [ ] Every member can create a channel, including private; a non-member, including a non-member instance
  administrator, gets `NotFound` (R6h).
- [ ] A server always has at least one channel; deleting the last gets `LastChannelDeletionForbidden`, including
  under concurrent deletions (SRV-2).
- [ ] A server administrator, or a channel's creator while having access, can rename or delete a non-last channel;
  a server administrator can rename the server or delete it after typing its name, checked by the backend
  (ADR 0020 Q5c, Q9c).
- [ ] Deleting a channel deletes its messages under MSG-4, removes its grants and agent assignments, and appends
  one content-free ledger entry; a refused server or channel deletion appends none (ADR 0021 Q9c; MSG-13).
- [ ] Non-private channels are visible and sendable for all members (SRV-4).
- [ ] A private channel is visible to its creator, added members, and all server administrators including a member
  instance administrator; a non-member instance administrator has none; privacy cannot change (SRV-5; ADR 0020
  R4i).
- [ ] A creator who counts as a server administrator, from either source, cannot have access revoked, and an
  attempt is refused with `Forbidden` and recorded as `denied` (SRV-7); on
  losing the status the creator keeps management while access stands and becomes revocable (ADR 0020 R4d).
- [ ] An added member's grant is cleared at the moment of leaving or removal, and a returning creator regains no
  entitlement (SRV-8; ADR 0020 R4e).
- [ ] A server administrator can revoke and restore a non-administrator creator's access; while revoked the
  creator cannot manage, and restoration returns management; earlier messages stay (ADR 0020 R4j).
- [ ] The creator manages access while having it, server administrators manage it regardless, and an added member
  cannot (ADR 0020 R4b); an added member sees the full history (R4f); adding or removing a non-member target
  gets `NotAMember`.
- [ ] Everyone who can see a private channel can send there.
- [ ] After the creator leaves or is removed, server administrators control the channel collectively, with no
  transfer (ADR 0020 R4h).
- [ ] Any member can issue an invitation; the issuer or a server administrator can revoke one; codes follow
  SRV-11 to SRV-13 and ADR 0020 Q7; an existing member's acceptance gets `AlreadyMember` without consuming the
  code.
- [ ] A departing issuer's unaccepted invitations become invalid with the departure, and server administrators
  list outstanding invitations without codes (SRV-14).
- [ ] Instance administrators read every agent run record and the audit page, content-free, member or not; a
  server administrator reads that server's run records; others are refused (AGT-17; ADR 0020 A18d).
- [ ] Each account lists only its own conversations, and a DM send before the notice is acknowledged is refused
  with `DirectMessageNoticeNotAcknowledged` (ADR 0020 Q12a, R6e).
- [ ] An author can edit strictly before 24 hours and delete their own message; a later edit gets
  `EditWindowExpired` and the UI hides the control; no one else may edit it (ADR 0020 Q13c).
- [ ] Editing retains the previous version.
- [ ] Previous versions are visible only per MSG-2; a non-administrator author cannot view their own; history
  access grants no other access.
- [ ] Each administrator view of previous versions is audited per AUD-2 with no copied version.
- [ ] A server administrator, including a member instance administrator, can delete another member's server
  message, another administrator's included, audited per AUD-2; a non-member instance administrator cannot; no
  instance administrator deletes DMs (ADR 0020 R6m, Q13d).
- [ ] A deleted message exposes neither content nor versions from the active store to any actor; backups are the
  only exception, and no cache, replica, or event-log guarantee is approved.
- [ ] Any two accounts can start a 1:1 conversation; no blocking; a third account gets `NotFound`; an instance
  administrator can view current contents by naming both accounts, each view audited per AUD-2.
- [ ] Each recovery, role change, member removal, private-channel access change, channel deletion, and server
  deletion is audited (ADR 0020 A18a).
- [ ] Each audited action produces a durable record with the A18e fields, written as part of the action; the
  action fails if the record cannot be written; refused attempts are recorded as `denied` under the "Denied
  records" rule (AUD-3, AUD-4; T72).
- [ ] Audit records contain none of the AUD-2 exclusions and no copied content.
- [ ] The DM access notice appears in every conversation header and must be acknowledged before a first DM
  (DM-2; ADR 0020 R6e).
- [ ] Server membership changes do not affect direct messages.
- [ ] Every decision is instance-scoped; authority from one instance does not apply to another.
- [ ] Authorization denies by default; a denied action changes no state; an invisible resource gets `NotFound`
  and a visible but forbidden one `Forbidden` (ADR 0020 R6a, R6h).
- [ ] A client affordance is not an authorization decision; a direct request is refused by the same rule.
- [ ] Every delivered event is authorized against current state before delivery, and subscription and reconnect
  are also checked; a role change, removal, or access revocation stops that resource's delivery with
  `stream_ended` while the connection and unrelated streams continue (RT-5, RT-6; ADR 0020 M5a, M5c); the
  handshake presents the session cookie (WS-2); revalidation runs at least every 30 seconds, a revoked or ended
  session's connections close immediately, and an expired one's within 30 seconds (WS-8; ADR 0020 R5d).

## Out of scope

- Authentication, registration, sign-in, sessions, handshake presentation, origin configuration, and
  session-revocation mechanics (`02-authentication-and-sessions.md` A1, A21, A22, A23). The closure rule (WS-8) is
  applied above; its propagation and close code stay with area 2 and area 4.
- Real-time delivery semantics, event log, ordering, replay, and guarantees (area 4).
- API shapes, status codes, error payloads, and generated types (area 5).
- Packaging, configuration keys, audit storage operations, and topology (area 6).
- Frontend extension points (area 7); extensions add no backend permissions or roles (EXT-5).
- Agent definition, runs, and visibility (`09-backend-agents.md`); only assignment and reply-deletion authority
  are applied here.
- Federation protocol, discovery, identity mapping, and cross-instance authority (area 8).
- Channel and server naming rules and ordering (ADR 0020 Q5a, Q9a; `01-product-domain.md`).
- Invitation code format, digest, delivery, and rate limits (ADR 0020 Q7b–d, Q7i, A8b; `01`, `02`).
- Account lifecycle, deactivation, and deletion (ADR 0020 Q15; `01-product-domain.md`); only their effect on
  ADM-9, ADM-15, and SRV-14 is applied here.
- Markdown rendering (MSG-10; ADR 0020 M6a–g; area 4).
- Retention, backup, ledger, and deletion-reapply mechanics (ADR 0020 M4, O5, Q16; ADR 0021; areas 4 and 6);
  only the check-before-append order and the server and channel deletion entries are applied here.

## Open questions

The `R` prefix is local and independent of `01-product-domain.md`'s `Q` and `02-authentication-and-sessions.md`'s
`A` numbers. Sub-IDs (R2a …) split the six groups other documents cite as R1–R6.

Answered by ADR 0016 and removed: R1 whether extensions add permissions (EXT-5); R1 adding a third position
(ADM-2); R3 whether overrides may remove a first-release floor, grant an administrator-only power to a
non-administrator, or affect the invariant (ADM-4, ADM-9, derived floors); R4 widening private-channel
visibility beyond the set (SRV-5), removing a server administrator from a private channel (SRV-5, SRV-7),
further instance-administrator private-channel visibility (ADM-6), added members seeing previous versions
(MSG-2); R5 retraction of delivered events (RT-6), whether a lost authorization closes the connection (WS-9),
withholding events after demotion or a ladder change (RT-5, RT-6, ADM-13), send-time authorization (RT-7); R6 the
invariant when the sole member administrator loses instance authority (ADM-8, ADM-9), every-member rights for a
member without a position (SRV-3, SRV-4, SRV-10), audit storage technology (AUD-5).

Answered by ADR 0020: R1a, R1c, R1d, R2a–g, R3a, R3b (does not arise, because R3a removes overrides), R4b,
R4d–j, R5a (as M5a), R5b (as M5b), R5d (as A23a / R5d), R6a, R6b, R6d (as A18a, A18c–e), R6e, R6f, R6g, R6h, R6j,
R6m, R6n, R6o. Answered by ADR 0021: the recovery precondition (ADM-15), outstanding-invitation listing and
departure invalidation (SRV-14), and channel deletion's effect on messages and the ledger (Q9c revised, MSG-13).

### Needs the user

None. ADR 0021 answered R7a: an author acts only on messages they can still see.

### Delegated to the implementer (DOC-2)

None of this document's questions is on DOC-2's explicit list. The invitation code's encoding (SRV-12) and the
acceptance rate-limit default thresholds (AUTH-14), which this document references, are delegated under DOC-2 and
specified in their owning documents.

### Delegated by ADR 0017

Delegated under DOC-2 (ADR 0017). Each choice must meet the constraint stated with it and is recorded with the
implementation's pinned dependencies.

- **R1b** — closed at stage 1: the four membership floors (viewing and sending in non-private channels, creating a
  channel, issuing an invitation) are capabilities granted at Member in `concord.authz.ladder.GRANTS`, so
  Administrator inherits them. Sending in a visible private channel (SRV-5) and editing or deleting one's own
  message (MSG-1) are visibility and authorship checks outside the ladder.
- **R5c** The mechanism by which a revocation reaches an open connection in the single process (ARCH-2), how the
  30-second revalidation is scheduled, and the WebSocket close code and reason for a revoked session, within WS-8
  (shared with `02-authentication-and-sessions.md` A23).
- **R5e** The message shape and identifier used to report a refused send (area 5), without disclosing anything
  R6h withholds; a lost subscription is reported by `stream_ended` (ADR 0020 M5c).
- **R6i** Chosen here: `AuditWriteFailed` for an audit write failure and `DirectMessageNoticeNotAcknowledged` for
  the refusal this document adds. `RecoveryNotRequired`, `RecoveryTargetUnusable`, and
  `ServerNameConfirmationMismatch` are `01-product-domain.md`'s, cited here. The other denials use `NotFound` or
  `Forbidden` (ADR 0020 R6h). Transport stays area 5's.
- **R6p** Chosen here: the "Denied records" rule (which refusals write a `denied` record, and how one is written
  after the refused transaction rolls back), the idempotent no-op appointment and demotion, and the backend check
  of the typed server name.
- **R6k** — closed at stage 1: one PostgreSQL transaction. The record is written inside the action's transaction,
  and a failed write aborts the action with `AuditWriteFailed` (`concord.audit.record`).
- **R6l** The concurrency mechanism (serialization, locking, or another means) that keeps ADM-9 and SRV-2 true
  when operations race; one that let both succeed would violate the requirement.

## Dev plan

Stages are provisional. Implementation starts only when the user asks, and this document becomes `active` only
through the documented process.

1. Ladder model, evaluator, and audit writer: Member and Administrator, monotonic inheritance, unassigned lower
   positions, position-based checks, one position per member, no overrides, deny by default (ADM-1, ADM-2;
   ADR 0020 R1, R3, R6a); the durable A18e audit writer coupled to its action (AUD-3, AUD-4; R6k) and the
   "Denied records" rule (R6p), so every later stage writes its audited actions' records, `denied` included, as
   it adds them (T51, T56, T59, T72). **Completed 2026-11-28.** The ladder evaluator, the decided capability
   table, both administrator sources, the `audit_records` table (append-only for the runtime role), and the
   writer are built. T1 to T4 run in full. T51, T56, T59, and T72 run at the writer: free text cannot reach a
   record, records survive reopening the store, a failed write aborts its transaction even if the caller catches
   the error, and a denied write failure is logged, not raised. Each audited action's own cases run in the stage
   that adds the action.
2. Membership and server administration: creation grants membership and Administrator; both sources of administrator
   status (ADM-6); server creation by instance administrators only; appointment and demotion with confirmation and
   idempotent no-ops (R2a, R2b); removal without a reason, not of oneself; administrator-to-administrator removal;
   ADM-9 for leave, removal, demotion, self-deletion, and authority removal, under concurrency (R6l); recovery with
   the finding-servers list, the ADM-15 precondition re-checked in the grant transaction, `RecoveryNotRequired`,
   `RecoveryTargetUnusable`, and member pick or self-join for an empty server or one with no usable member (ADM-11,
   ADM-14, ADM-15, ADM-15a; T73); server rename and deletion with the backend name check and check-before-ledger
   order (Q5c; ADR 0021); rejoin at Member. Server creation, rename, and deletion were built at `01` stage 3 (its
   completion note records the choices); appointment, demotion, removal, leaving, ADM-9 under concurrency, and
   recovery were built at `01` stage 4, with their denied records; still to come here is server deletion's message
   removal (`04`).
3. Channel authorization: at least one channel and last-channel refusal under concurrency; creation by every member;
   non-private visibility and posting; channel rename and deletion with message deletion, grant and assignment
   removal, and one ledger entry (Q9c; ADR 0021 Q9c; MSG-13); private-channel visibility, management with
   `NotAMember` for non-member targets, revoke and restore, administrator-creator non-revocability refused with
   `Forbidden` (SRV-7) and the status-loss transition (R4d), collective control after creator departure, grant
   clearing at departure (SRV-8, R4e); agent assignment and ledgered agent removal (AGT-3; MSG-13; T74); the
   registered-agent list readers (AGT-21; T75); denial without state change. The channel rules, private-channel
   access, and creator access, with their denied records, were built at `01` stage 3 (its completion note records
   the choices); still to come here are channel deletion's message removal (`04`) and agent assignment and removal
   and the registered-agent list (`09` stage 3; T74, T75).
4. Invitation authority and membership entry: any member issues; issuer or administrator revokes; administrators
   list outstanding invitations; a departing issuer's unaccepted invitations are invalidated with the departure
   (SRV-14); non-members are refused; `AlreadyMember`; acceptance mechanics are area 2's and
   `01-product-domain.md`'s; entry and rejoin at Member. **Completed 2026-11-29**, built at `01` stage 5 (its
   completion note records the choices).
5. Message and history authorization: author-only edit and delete within MSG-1 (ADR 0021 R7a: only while visible);
   administrator deletion of any other member's server message; agent reply deletion (AGT-12); previous-version
   visibility; the non-administrator author's exclusion; direct-message participation, the own-conversation list,
   the notice acknowledgement and send gate, and instance-administrator viewing by naming both accounts, with no DM
   deletion. Progress: author-only edit within the window while the message is visible (R7a), sending only where the
   caller can see the container, and the DM-access notice acknowledgement with its send gate (R6e) are built with
   `04` stages 1 and 2; author and administrator deletion and the server-message previous-version read are built
   with `04` stage 6's deletion; the instance administrator's DM view and DM version reads are built with `04` stage
   9. Still to come: agent reply deletion (AGT-12, with `09`).
6. Enforcement surfaces: HTTP authorizes against current state with no cache; instance scoping; `NotFound` versus
   `Forbidden` (R6h); client affordances are not authorization; subscription, reconnect, and per-event delivery
   authorization with `stream_ended` filtering (RT-5, RT-6; M5a, M5c); cookie-authenticated handshake, 30-second
   revalidation, immediate close on revocation, and close on expiry within 30 seconds (WS-2, WS-8; R5d). Close
   code and propagation follow R5c and A23.
7. Catalogue and privilege integration: check that Member holds only the floors and Administrator only the ADM-4
   powers and ADR 0020 R1a grants, that instance administrators hold nothing further beyond the audit-page and
   run-record reads (R6b; A18d; AGT-17), and that no ladder edit or override route exists (R1d, R3a), without
   removing a member floor.
8. Administrator read surfaces and the direct-message notice: the read-only audit page (A18d; its UI is `10`'s,
   P20), run-record reads (AGT-17; records are `09`'s), and the notice in each conversation header (DM-2;
   R6e).
   Progress (2026-11-29): the audit read (`listAuditRecords`, instance administrators only, not itself audited) and
   its page are built with `10` stage 7, and the DM-header notice with `10` stage 6. Still to come: run-record reads
   (AGT-17, with `09`).
