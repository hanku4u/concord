---
status: proposed
description: Defines Concord's confirmed first-release authorization model — one ordered role ladder per server, separate instance-administrator authority, administrator invariants, audited administrator access, and confirmed actions — and records the role catalogue, privilege management, overrides, private-channel edges, and live-connection mechanics still open.
---

# 03 Roles and permissions

## Purpose

Area 3 of the planned specification set. It defines the authorization model the accepted decisions require:
one ordered role ladder per server, the administrator invariants, the actor and resource vocabulary, and the
scope and enforcement rule for every action whose authority is decided. Every authorization policy the decisions
leave open is listed under "Open questions". Nothing here authorizes implementation (DOC-1).

Decisions are cited by their ADR 0016 IDs and not restated. Statements are either **decided** (an ADR 0016 ID or
a confirmed statement in `01-product-domain.md` or `02-authentication-and-sessions.md`), **derived** (a necessary
consequence of a decided rule, marked as such; if disputed, the cited decision governs), or **open** (an `R`
question). This document makes no policy proposals.

Message-level authorization after authentication belongs here (`02-authentication-and-sessions.md` P24).
Authentication, session validity, handshake origin, and session-revocation mechanics are area 2's.

## Governing decisions

- ARCH-2 single process; ARCH-3 PostgreSQL holds durable state; ARCH-5 one deployment, one instance; ID-1
  instance-aware identity; ID-4 one membership per server.
- AUTH-2 revocable instance-bound sessions; AUTH-12 administrator may end sessions, never reset passwords;
  AUTH-13 operator-run setup.
- WS-1, WS-2 handshake authentication by cookie; WS-8 30-second revalidation and immediate close on revocation;
  WS-9 session event versus authorization event.
- ADM-1 to ADM-13 ladder, administrator status, instance administrators, invariant, appointment, demotion,
  recovery, removal.
- SRV-1 to SRV-13 servers, channels, private channels, grants, membership, invitations.
- MSG-1 to MSG-6 edit window, previous versions, deletion, administrator deletion.
- DM-1, DM-2 direct messages and administrator access disclosure.
- RT-5 per-event delivery authorization; RT-6 lost access filters one resource; RT-7 sender must see target.
- AUD-1 to AUD-4 audited actions, fields, durability, write-with-action.
- EXT-3, EXT-5 extensions cannot bypass authorization; no backend permissions or roles from extensions.
- DOC-2 delegated engineering choices.

## Applied rules

### Server administrators and the member-administrator invariant

- **Two sources of server-administrator status** (ADM-3, ADM-6). An account is a server administrator on a server
  when it holds Administrator there, or when it holds instance-administrator authority and a current membership
  there. The sources are independent: an instance administrator needs no Administrator position, and holding or
  losing the position changes nothing about the instance-administrator source. A non-member instance
  administrator is not a server administrator and has no access to the server's channels, messages, history,
  membership, or channel grants; its only server capability is recovery (ADM-11).
- **Who satisfies the invariant** (ADM-9). A member holding Administrator and a member instance administrator
  each count as a member administrator. A non-member instance administrator never counts. The creator holds
  Administrator from creation (SRV-1), so a server satisfies the invariant from its first instant.
- **Refused operations** (ADM-9). Leaving, removal, role removal, demotion, removal of instance-administrator
  authority by the operator command (ADM-8), or any other operation that would leave no member administrator is
  refused with `ServerRequiresAdministrator`. Recovery (ADM-11) does not relax this.
- **Concurrency** (derived from ADM-9 and SRV-2). Two concurrent operations must not both succeed and leave zero
  member administrators, or zero channels. The mechanism is open for delegation (R6l).
- **Appointment and demotion** (ADM-10). Either source of server-administrator status suffices to appoint a
  member to Administrator or demote an Administrator to Member. Because Administrator is the only
  administrator-counting ladder position (ADM-2), appointment places the target at Administrator (derived).
  Demotion keeps the membership. The operations themselves are open (R2a, R2b).

### Audited administrator access and direct-message disclosure

- The audited actions in this document's scope (AUD-1): an instance administrator viewing current direct-message
  contents (DM-2); an administrator viewing previous versions — a server administrator for a server message, an
  instance administrator for a direct message (MSG-2); a server administrator deleting another member's server
  message (MSG-6); and an instance administrator recovering a server (ADM-11). Administrator actions on an
  account's credential or session are area 2's.
- Each record has the fields and exclusions of AUD-2, is durable (AUD-3), and is written as part of its action;
  if it cannot be written the action fails, reports failure, and changes no state (AUD-4). Durable state lives in
  PostgreSQL (ARCH-3).
- The audit obligation grants no authority (derived from AUD-1 and MSG-2): it gives a non-member instance
  administrator no content access and gives a non-administrator author no view of their own previous versions.
  Copying content into a record to satisfy it would violate AUD-2.
- Users are told that instance administrators can access their direct messages before an account relies on them
  for privacy (DM-2); placement and wording are R6e.

## Derived consequences

These follow necessarily from the cited decisions and are listed so enforcement rules are not mistaken for new
policy. No answer to R1–R6 may contradict one without a new decision superseding its source.

### Administrator status entails the confirmed powers

Any account counted as a server administrator, from either source, carries every ADM-4 power. A mapping that
granted the status while withholding a power would contradict ADM-4. Administrator also carries every permission
granted at Member (ADM-1, ADM-3).

### Administrator-only actions require administrator status

A position granted an action reserved to server administrators (for example, removing members, ADM-12) must
count as a server administrator. Because ADM-2 allows only Administrator to count, R1 must not grant such an
action to Member.

### First-release member rights are floors

Every server member, or every account that can see the resource, holds these regardless of position:

- create a channel, including a private one (SRV-3);
- issue an invitation (SRV-10);
- view non-private channels and send there (SRV-4);
- send in any private channel the account can see (SRV-5);
- edit and delete messages the account authored, within MSG-1.

A catalogue or override may add capabilities but may not remove one of these without a new decision. Whether they
are represented as permissions at Member or as baseline rights outside the ladder is R1b; both must give the same
outcome, and they apply to every member whatever position the member holds.

## Vocabulary

### Actors

| Term | Meaning |
| --- | --- |
| **Visitor** | A client with no valid session; not an authorization actor for server or channel actions (area 2). |
| **Account** | An authenticated local identity on one instance. Every authorization decision starts from the account the session names. |
| **Server member** | An account holding a current membership in the server. |
| **Ladder position holder** | A member at a position on the server's ladder; a higher position includes every lower position's permissions, assigned or not (ADM-1). |
| **Server administrator** | An account holding Administrator on the server, or an instance administrator with a current membership there (ADM-3, ADM-6). |
| **Instance administrator** | An account holding the deployment-wide authority (ADM-6, ADM-8); separate authority, not a ladder position. |
| **Author** | The account that created a message. |
| **Conversation participant** | One of the two accounts in a 1:1 direct-message conversation. |
| **Target** | The account a membership, role, or access action concerns; may be the actor. |

### Resources

| Term | Meaning |
| --- | --- |
| **Instance** | The deployment boundary. Every resource and authority here is instance-qualified (ID-1). |
| **Server** | A private container with a roster, at least one channel, and one ordered ladder. |
| **Membership** | The relationship between one account and one server; at most one per pair (ID-4). |
| **Role position** | Member or Administrator (ADM-2). |
| **Channel** | A named text conversation in one server, non-private or private. |
| **Private-channel access grant** | The record letting a specific added member see and send in a private channel, separate from the creator's and administrators' access. |
| **Invitation** | A single-use, time-limited secret admitting one account to one server (SRV-11, SRV-12). |
| **Message** | A text body by one author in one channel or conversation. A **server message** is posted in a server channel; a **direct message** in a conversation. |
| **Message version history** | Previous versions of an edited message (MSG-1, MSG-2). |
| **Direct-message conversation** | A 1:1 conversation on one instance (DM-1). |
| **WebSocket connection** | An authenticated real-time connection (WS-1); every delivered event is authorized immediately before delivery (RT-5). |

### Action vocabulary

The matrix uses the verbs **create**, **view**, **send**, **edit**, **delete**, **manage** (add or remove
private-channel members), **issue**, **accept**, **appoint**, **demote**, **remove**, **leave**, **revoke**, and
**restore**. They are not permission names; names are R1's. An action absent from the matrix is not authorized
by its absence; the default is R6a.

## Authorization model

### Scope

Every decision is made within one instance, at one of five scopes:

- **Instance** — creating a server; viewing current direct-message contents.
- **Server** — viewing the server, creating a channel, issuing an invitation, appointing, demoting, removing,
  leaving, changing a position.
- **Channel** — viewing, sending, managing private-channel access, renaming, deleting.
- **Message** — editing, deleting, viewing previous versions.
- **Conversation** — reading current contents, sending, viewing previous versions.

A WebSocket connection adds no authority. It is authenticated at the handshake by the session cookie (WS-1,
WS-2); every event it carries is authorized at the resource's scope immediately before delivery (RT-5), and a
send is refused when the sender cannot see the target (RT-7). Revalidation every 30 seconds is a session safety
net, not an authorization timing bound (WS-8). A revoked or ended session's connections close immediately (WS-8);
a lost resource authorization only filters that resource (RT-6, WS-9). Remaining live-connection mechanics are R5
and `02-authentication-and-sessions.md` A23.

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
10. Resource state the decisions make part of the check: remaining channel count (SRV-2) and remaining member
    administrators (ADM-9).

### Ladder evaluation

1. A check at position `P` passes when the capability is granted at `P` or any lower position (ADM-1).
2. A lower position contributes even when nobody holds it.
3. A holder of a higher position passes every lower-position check without holding the lower position.
4. A holder of a lower position fails a check for a capability granted only higher.
5. Checks use the current position, not a historical one; a change applies to the next check.
6. Whether every member must hold a position is R1c. Whether overrides can change steps 1–5 is R3.

### Administrator status

Server-administrator status is the authority for the ADM-4 powers, from either source described under "Server
administrators and the member-administrator invariant". Further instance-administrator permissions are R6b.

### Current state and denial

- Every check reads the actor's current membership, position, and administrator status; a removed or demoted
  member fails a check their former state would have passed. Delivery follows RT-5 and RT-6; closure on session
  revocation follows WS-8.
- A denied action changes no state (`01-product-domain.md` journey 8).
- The backend decides every denial. Hiding a frontend control is not an authorization decision, and a direct
  request is refused by the same rule (EXT-3).
- Denial identifiers are confirmed only where `01-product-domain.md` names them; the rest are R6i, and transport
  is area 5's.

## Scope and enforcement matrix

"Administrator" means a server administrator from either source; a non-member instance administrator is not one,
and its only server capability is recovery. "Member" means a current server member. Rows marked open are not
permissions. Audited rows follow AUD-1 to AUD-4.

### Instance and server actions

| Action | Authority | Scope and check | Refusal | Status |
| --- | --- | --- | --- | --- |
| Create a server | Instance administrator | Instance; actor is an instance administrator of the resource's instance (ADM-7) | `ServerCreationForbidden` | Decided |
| Become a member at creation | Creating instance administrator | Server; automatic (SRV-1) | None | Decided |
| Hold Administrator at creation | The creator | Server; automatic (ADM-5) | None | Decided |
| Count as server administrator as an instance administrator | Instance administrator with a current membership | Server; membership plus instance authority, no appointment (ADM-6) | Non-member: `NotAMember` for content actions | Decided; further permissions R6b |
| Recover a server with no administrators | Any instance administrator, member or not | Server; restores at least one server administrator; grants no membership or content access; audited (ADM-11, AUD-1) | Not named | Guarantee decided; mechanism R2c |
| View or operate a server | A current member | Server; membership | `NotAMember`, including a non-member instance administrator | Decided |
| Appoint a server administrator | Any server administrator | Server; actor's status; target is a member (ADM-10) | Not named (R6i) | Authority decided; operation R2a |
| Demote Administrator to Member | Any server administrator | Server; actor's status; membership kept; a member administrator remains (ADM-10, ADM-9) | `ServerRequiresAdministrator` | Authority decided; operation R2b |
| Remove a member | Any server administrator | Server; actor's status; a member administrator remains (ADM-12) | `MemberRemovalForbidden`; `ServerRequiresAdministrator` | Decided |
| Remove another server administrator | Any server administrator | Server; a member administrator remains (ADM-12) | `ServerRequiresAdministrator` | Decided; hierarchy limits R2d |
| Leave a server | The member | Server; actor is target; a member administrator remains (ADM-9) | `ServerRequiresAdministrator` | Decided |
| Remove a position other than by demotion | Open | Server; ADM-9 applies | `ServerRequiresAdministrator` | R2e |
| Change the ladder, role names, or permissions | Open | Server | Not named | R1d |
| Read current server-channel content as an instance administrator | Member instance administrator | Server or channel; membership (ADM-6) | `NotAMember` for a non-member | Decided |
| Delete a server | Open | Server | Not named | `01-product-domain.md` Q5; R6n |

### Channel actions

| Action | Authority | Scope and check | Refusal | Status |
| --- | --- | --- | --- | --- |
| Name the first channel | The creator | Server; part of creation (SRV-2) | None | Decided |
| Create a channel, non-private or private | Any member (SRV-3) | Server; membership | `NotAMember` | Decided |
| View a non-private channel | Any member (SRV-4) | Channel; membership | `NotAMember` | Decided |
| Send in a non-private channel | Any member (SRV-4) | Channel; membership | `NotAMember`; channel-access identifier R6i | Decided |
| Delete the last channel | No one (SRV-2) | Server; refused when one channel remains | `LastChannelDeletionForbidden` | Decided; concurrency R6l |
| Rename or delete a non-last channel | Open | Channel | Not named | `01-product-domain.md` Q9, Q10 |
| View a private channel | Creator with access; added member; any server administrator (SRV-5) | Channel; an administrator-creator keeps access by status (SRV-7) | Not named (R6i) | Decided |
| Send in a private channel | Everyone who can see it (SRV-5) | Channel; same as view | Not named | Decided |
| Add or remove a private-channel member | Creator while having access; any server administrator (SRV-6) | Channel; target is a member | Not named | Decided |
| Revoke the creator's access | Any server administrator, only while the creator is not a server administrator (SRV-7) | Channel | Not named | Decided; status-loss transition R4d |
| Restore the creator's access | Any server administrator (SRV-7) | Channel; restores management (SRV-6) | Not named | Decided |
| Manage while the creator's access is revoked | Creator refused; any server administrator may (SRV-6) | Channel | Not named | Decided |
| Manage after the creator leaves | Server administrators collectively (SRV-6) | Channel; no automatic transfer | None | Decided |
| Added member adds or removes others | Open; not granted by SRV-6 | Channel | Not named | R4b |
| Non-member instance administrator sees a private channel | No one (ADM-6) | Channel | `NotAMember` | Decided |
| Keep a grant across leave and rejoin | No one; cleared (SRV-8) | Channel | Not named | Decided; removal+rejoin and instant R4e |

### Invitations and membership actions

| Action | Authority | Scope and check | Refusal | Status |
| --- | --- | --- | --- | --- |
| Issue an invitation | Any member (SRV-10) | Server; membership; code per SRV-12, SRV-13 | `NotAMember` | Decided; encoding delegated (DOC-2); other details `01-product-domain.md` Q7 |
| Accept an invitation | Any authenticated account with a valid, unused code | Invitation; before issuance + 24 hours, unused, digest match (SRV-11, SRV-12); rate limited (AUTH-14); grants Member (ADM-5) | `InvitationExpired`; `InvitationAlreadyUsed` | Decided; not role-based; remaining settings `01-product-domain.md` Q7 |
| Rejoin after leaving or removal | New invitation; Member (SRV-9) | Server | Invitation errors | Decided |

An account already a member cannot gain a second membership (SRV-11); what that acceptance attempt returns is
`01-product-domain.md` Q7.

### Message, history, and direct-message actions

| Action | Authority | Scope and check | Refusal | Status |
| --- | --- | --- | --- | --- |
| Send a channel message | Whoever can see the channel (RT-7) | Channel; visibility | See channel rows | Decided |
| Edit one's own message before 24 hours | The author (MSG-1) | Message; authorship; age against the injected clock | `EditWindowExpired` at or after 24 hours | Decided |
| Delete one's own message | The author (MSG-1) | Message; authorship; no time limit stated | None | Decided |
| Edit another account's message | Open | Message | Not named | `01-product-domain.md` Q13 |
| Delete another member's server message | Any server administrator; audited (MSG-6) | Server message | Not named (R6i) | Decided |
| Delete another server administrator's server message | Ambiguous | Server message | Not named | R6m |
| Delete a server message as a non-member instance administrator | Refused (ADM-6) | Server message | `NotAMember` | Decided |
| Delete a direct message as an instance administrator | Open | Direct message | Not named | `01-product-domain.md` Q13 |
| View current channel messages | Whoever can see the channel | Channel; visibility | See channel rows | Decided |
| View previous versions of a server message | Any server administrator; audited (MSG-2) | Server message | Not named (R6i) | Decided |
| View previous versions of a direct message | An instance administrator; audited (MSG-2) | Direct message | Not named (R6i) | Decided |
| View one's own previous versions as a non-administrator | Refused (MSG-2) | Message | Not named | Decided |
| Use history access for current content, edit, or delete | Refused (MSG-2) | Message | Not named | Decided |
| Read a deleted message or its versions from the active store | No one (MSG-4) | Message; backups are the only exception (MSG-5) | Not named | Decided; no cache, replica, or event-log guarantee is approved |
| Start or take part in a 1:1 conversation | Any registered account (DM-1) | Conversation; participation | Not named | Decided; reuse and self-messaging `01-product-domain.md` Q12 |
| View current direct-message contents | A participant; an instance administrator, audited (DM-2) | Conversation | Not named (R6i) | Decided |
| Block another account | No one; no blocking (DM-1) | Conversation | Not applicable | Decided |

## Interactions with other documents

| Document | What this document uses | What stays there |
| --- | --- | --- |
| ADR 0016 | The decisions listed under "Governing decisions" | All decided policy; superseded ADRs 0001–0015 hold the rationale |
| `01-product-domain.md` | Vocabulary, confirmed error identifiers, journey 8; Q5, Q6, Q7, Q9, Q10, Q12, Q13, Q15, Q16 stay open there | Product questions not about authorization |
| `02-authentication-and-sessions.md` | Authenticated account; instance-scoped sessions (P17); handshake authentication; P24's split | Registration, sign-in, sessions, bootstrap and operator commands (A10, A19), session-revocation mechanics (A21, A23), audit event set beyond AUD-1 (A18) |
| `04-messaging-and-realtime.md` | The requirement that delivered events are authorized | Event log, ordering, replay, delivery guarantees, refusal transport |
| `05-api-surface-and-generated-types.md` | Confirmed domain error identifiers | Status codes, payloads, generated types, identifiers left unnamed here |
| `06-packaging-deployment-and-operations.md` | Nothing directly | Configuration surface, audit storage operations, topology |
| `07-frontend-extensibility.md` | EXT-3 | Extension points; extensions add no backend permissions or roles (EXT-5) |
| `08-federation-boundaries-and-coherence.md` | Instance-qualified authority | Cross-instance identity, trust, and authority |

## Errors

Domain-level identifiers; transport, status codes, and payloads are area 5's.

| Error | Raised when | Status |
| --- | --- | --- |
| `ServerCreationForbidden` | An account without instance-administrator authority creates a server | Confirmed (`01-product-domain.md`) |
| `NotAMember` | An account acts on a server it does not belong to, including a non-member instance administrator (ADM-6) | Confirmed (`01-product-domain.md`) |
| `MemberRemovalForbidden` | An account without removal authority removes a member | Confirmed (`01-product-domain.md`) |
| `ServerRequiresAdministrator` | An operation would leave zero member administrators | Confirmed (`01-product-domain.md`) |
| `LastChannelDeletionForbidden` | The only remaining channel is deleted | Confirmed (`01-product-domain.md`) |
| `EditWindowExpired` | An edit at or after creation + 24 hours | Confirmed (`01-product-domain.md`) |
| `InvitationExpired` | Acceptance at or after issuance + 24 hours | Confirmed (`01-product-domain.md`) |
| `InvitationAlreadyUsed` | An invitation that already produced a membership is accepted again | Confirmed (`01-product-domain.md`) |
| Private-channel access denial | An account that cannot see a private channel views, sends, or manages it | Identifier not named (R6i) |
| History access denial | An account not entitled to previous versions views them | Identifier not named (R6i) |
| Appointment denial | An account without appointment authority appoints | Identifier not named (R6i) |
| Message modification denial | A non-author edits, or a non-author non-authorized administrator deletes | Identifier not named (R6i) |
| Audit write failure | An audited action's record cannot be written; the action fails and changes no state (AUD-4) | Identifier not named (R6i; area 5) |

If Q10 permits channels restricted to some members, a member without channel access needs a separate error;
`01-product-domain.md` leaves that undefined while Q10 is open.

## Configuration

This document names no configuration key; no authorization value is operator-configurable. Everything decided
above is fixed by ADR 0016. When an answer to R1–R6 introduces a configurable value, that change names each
property, its top-level key, accepted values, and the default when missing, and checks the key against other
specs; area 6 owns the configuration surface. Until then, an implementation must not hard-code a catalogue beyond
Member and Administrator, a remaining permission, an override rule, a recovery mechanism, or a live-connection
rule beyond RT-5, RT-6, and WS-8.

## Additional dependencies

None. The repository has no dependency manifest, and this document selects no authorization library or policy
engine. A change that adds one records the exact version here and pins it once manifests exist.

## Testing

Tests use an isolated test database or an in-memory repository, create their own instance data, inject the clock
for the 24-hour edit boundary, make no network calls, use no wall-clock sleeps, and do not depend on order.
Concurrency tests run against a local, isolated PostgreSQL database; an in-memory fake may supplement but not
replace it.

Test-only fixtures:

- A ladder `Member < Administrator` with test capability tokens `cap.member` and `cap.admin`. No test asserts a
  permission beyond those tokens (R1).
- A test-designated server administrator: a member holding Administrator or a member instance administrator. A
  non-member instance administrator is used only for no-access and recovery cases.
- A setup-complete instance and instance-administrator authority, set through the harness as
  `02-authentication-and-sessions.md` does (A10 owns the command).
- An audit sink capturing one record per audited action. Field assertions may use an in-memory sink; durability
  is verified against the implementation's durable store in PostgreSQL (ARCH-3, AUD-3). Tests assert only the
  AUD-2 fields and the absence of copied content.

Each case is **determinable** or **blocked by** the named question.

1. **T1 — Ladder inheritance is monotonic.** Given `cap.member` at Member, `cap.admin` only at Administrator, and
   holders of each, when checked, both pass `cap.member` and the Member holder fails `cap.admin`; no real
   permission name is used. *Determinable* (ADM-1, ADM-2).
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
   creates a server naming the first channel, they are a member, hold Administrator, and the channel exists.
   *Determinable* (SRV-1, SRV-2, ADM-5).
7. **T7 — Administrator always counts as a server administrator.** A member holding Administrator counts for every
   ADM-4 action whether or not Member is assigned; a new server's creator makes it administered from creation.
   *Determinable* (ADM-3).
8. **T8 — Any Administrator appoints another member.** Given a non-creator Administrator and another member, when
   the Administrator appoints the member, the member holds Administrator and counts as a server administrator,
   with no higher authority involved. *Blocked by R2a* for the operation; authority and result decided (ADM-10).
9. **T9 — A non-administrator cannot appoint an administrator.** Given two ordinary members, an appointment
   attempt by one is refused and the target does not count. *Blocked by R2a* for the operation.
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
15. **T15 — The last member administrator cannot lose the position or be demoted.** Given exactly one member
    administrator, role removal and demotion both fail with `ServerRequiresAdministrator` and they remain an
    administrator. *Blocked by R2b and R2e* for the operations; the refusal is decided (ADM-9, ADM-10).
16. **T16 — Replacing the sole administrator permits departure.** Given one administrator and another member, when
    the administrator appoints the member and then leaves, the leave succeeds and the appointee remains an
    administrator. *Blocked by R2a* for the appointment operation; outcome decided (ADM-9, ADM-10).
17. **T17 — Concurrent operations cannot leave zero member administrators.** Given two member administrators on
    an isolated PostgreSQL database, when both leave concurrently, exactly one succeeds, the other fails with
    `ServerRequiresAdministrator`, and a fresh transaction reads one remaining member administrator.
    *Determinable* (ADM-9); mechanism R6l.
18. **T18 — Rejoining starts at Member.** A former member rejoining without an invitation is denied; with a new
    invitation they become a member at Member. *Determinable* (SRV-9, ADM-5).
19. **T19 — A member creates a channel and a non-member cannot.** Given a member, an ordinary non-member, and a
    non-member instance administrator, the member's private and non-private creations succeed; each non-member's
    fails with `NotAMember` and creates nothing. *Determinable* (SRV-3, ADM-6).
20. **T20 — Deleting the last channel is refused.** Given one channel, deletion fails with
    `LastChannelDeletionForbidden` and the channel remains. *Determinable* (SRV-2).
21. **T21 — Non-private channels are visible and sendable for every member.** Given a non-private channel, a
    member who is neither creator nor administrator succeeds at viewing and sending; an ordinary non-member and a
    non-member instance administrator are denied. *Determinable* (SRV-4, ADM-6).
22. **T22 — Private-channel visibility follows the confirmed set.** Given a private channel, its creator, an added
    member, and a test-designated server administrator can view it; an unadded member cannot. A member instance
    administrator counts as administrator; a non-member does not. *Determinable* (SRV-5, ADM-6).
23. **T23 — The creator and administrators manage private-channel access.** Given two unadded members, the creator
    adds one and an administrator the other, and both can see it; after the creator removes the first and the
    administrator the second, neither can. *Determinable* (SRV-6).
24. **T24 — Revocation applies only to a creator who is not a server administrator.** Given a private channel
    whose creator holds neither source, when an administrator revokes the creator's access, the creator cannot
    view, send, or manage while the administrator can; after restoration the creator can again. Given a second
    channel whose creator holds Administrator, and a third whose creator is a member instance administrator
    without Administrator, a revoke attempt by any server administrator takes no effect and the creator keeps
    view, send, and management access; how the refusal is represented is area 5's. *Determinable* (SRV-6,
    SRV-7); status-loss transition R4d.
25. **T25 — Everyone who can see a private channel can send.** The creator, an added member, and a
    test-designated administrator each send successfully; an unadded member is denied. *Determinable* (SRV-5).
26. **T26 — Administrators control a private channel collectively after the creator leaves.** Given the creator is
    no longer a member, two administrators independently add or remove members, both succeed and both can see it;
    no transfer is required. *Determinable* (SRV-6).
27. **T27 — Any member issues an invitation and a non-member cannot.** A member's issue succeeds; an ordinary
    non-member and a non-member instance administrator are denied with `NotAMember`. *Determinable* (SRV-10,
    ADM-6).
28. **T28 — The author edits and deletes within the confirmed rules.** With an injected clock, an edit at
    `T+23:59:59` succeeds and keeps the previous version; an edit at exactly `T+24:00:00` or later fails with
    `EditWindowExpired`; the author's delete removes the message from the active store. *Determinable* (MSG-1,
    MSG-4).
29. **T29 — A non-author ordinary member cannot delete a message, and an administrator can delete another
    member's server message.** Given an ordinary author, another ordinary member, and a test-designated ladder
    Administrator, the other member's delete is refused and the administrator's removes it from the active store.
    *Determinable* (MSG-1, MSG-6) for those cases; the non-author edit half is *blocked by*
    `01-product-domain.md` Q13.
30. **T30 — Previous versions follow the confirmed administrator rules.** For an edited server message, a
    test-designated server administrator sees the previous version; a non-administrator author and an ordinary
    member do not. For an edited direct message, an instance administrator sees it; a server administrator who is
    not an instance administrator, the non-administrator author, and a non-participant do not. *Determinable*
    (MSG-2).
31. **T31 — Direct messages are limited to participants and visible to instance administrators.** Given a
    conversation between A and B and a third account C, B reads A's message, C cannot access the conversation, and
    an instance administrator can view current contents. When A leaves or is removed from a server, the
    conversation remains accessible to A and B. *Determinable* (DM-1, DM-2, SRV-9); reuse and self-messaging Q12.
32. **T32 — Authority does not cross an instance boundary.** An instance administrator of instance A using that
    authority against a server on instance B is refused, and a session issued by A does not authenticate on B.
    *Determinable* (ID-1, AUTH-2).
33. **T33 — A denial changes no state.** A non-member and a non-member instance administrator each attempt a
    server-scoped action; each is refused and server, membership, channel, and message counts are unchanged.
    *Determinable* (`01-product-domain.md` journey 8; ADM-6).
34. **T34 — A hidden client control is not an authorization decision.** An action the frontend would not offer,
    requested directly, is refused by the same server-side rule. *Determinable* (EXT-3).
35. **T35 — Membership loss applies to the next HTTP request.** A member removed while holding a valid session is
    refused on the next HTTP request for the server's content; the session remains valid for other actions until
    revoked under `02-authentication-and-sessions.md` A21. *Determinable* (ADM-12).
36. **T36 — A role or administrator-status change stops affected delivery.** Given an open connection and a
    member whose position or administrator status changes, the next event for a resource the new state forbids
    is not delivered, the connection stays open, and unaffected streams continue. *Determinable* (RT-5, RT-6,
    ADM-13); R5 owns any timing bound and reporting.
37. **T37 — A private-channel access revocation stops that channel's delivery.** Given a connection receiving a
    private channel's events, after the account's access is revoked no further event for that channel is
    delivered, the connection stays open, and unrelated streams continue. *Determinable* (RT-6).
38. **T38 — A membership removal stops server-scoped delivery and keeps direct messages.** After a connected
    member is removed, server-scoped events stop, the connection stays open, and direct-message events continue.
    *Determinable* (RT-6, SRV-9).
39. **T39 — An action outside the matrix follows the chosen default.** An action no decision mentions has the
    outcome R6a settles. *Blocked by R6a.*
40. **T40 — An override follows the chosen override model.** Given a position-granted capability and a denying
    override under the R3 model, the result matches that model and no first-release floor is silently removed.
    *Blocked by R3.*
41. **T41 — The ladder has exactly Member and Administrator.** A server's ladder has exactly Member (lowest) and
    Administrator (highest); Administrator counts and Member does not. *Determinable* (ADM-2, ADM-3).
42. **T42 — Instance-administrator server status follows membership and is separate authority.** A member
    instance administrator with no appointment counts as a server administrator with the ADM-4 powers whether or
    not they hold Administrator; a non-member instance administrator does not count and is refused with
    `NotAMember` for content actions, while recovery stays a separate capability granting neither membership nor
    access. *Determinable* (ADM-6, ADM-11).
43. **T43 — Leaving and rejoining clears a private-channel grant.** Given an added member with a grant, after they
    leave and rejoin with a new invitation the grant is cleared and they cannot see or send until the creator with
    access or an administrator adds them again. *Determinable* (SRV-8); removal+rejoin and instant R4e.
44. **T44 — An instance administrator can recover a server with no administrators.** Given a fixture server with
    no server administrators, when an instance administrator, including a non-member, invokes recovery, at least
    one server administrator is restored, ADM-4 powers can be exercised there again, the server ends with at least
    one member administrator, the actor gains no membership or content access by recovery itself, and the audit
    sink records actor, server, action, and time. *Blocked by R2c* for the operation; outcome and audit decided
    (ADM-11, AUD-1).
45. **T45 — Recovery does not relax the member-administrator invariant.** Given exactly one member administrator,
    leaving, removal, role removal, or demotion that would leave none is refused with
    `ServerRequiresAdministrator` although recovery exists. *Determinable* for the refusal (ADM-9, ADM-11).
46. **T46 — Deleted messages and versions are unavailable from the active store.** Given a deleted message with a
    previous version, the author, an ordinary member, a ladder Administrator, and an instance administrator each
    see neither current content nor versions from the active store. *Determinable* (MSG-4, MSG-5).
47. **T47 — Concurrent last-channel deletions cannot leave zero channels.** Given exactly two channels on an
    isolated PostgreSQL database, two concurrent deletions leave at least one channel and at least one fails with
    `LastChannelDeletionForbidden`. *Determinable* (SRV-2); mechanism R6l.
48. **T48 — An instance administrator's direct-message access is audited.** When a non-participant instance
    administrator views a conversation's current contents, the read succeeds and exactly one record names the
    administrator, the conversation, the view action, and the time, with no conversation text; a participant's
    read writes no such record. *Determinable* (DM-2, AUD-1, AUD-2); refused-attempt recording R6d.
49. **T49 — Viewing previous versions is audited under the confirmed administrator rules.** A test-designated
    server administrator viewing an edited server message's versions writes one record (administrator, message,
    view action, time, no copied version); an instance administrator viewing a direct message's versions writes
    the same shape; a refused non-administrator request changes no state. *Determinable* (MSG-2, AUD-1);
    refused-attempt recording R6d.
50. **T50 — Deleting another member's server message is audited.** An administrator's deletion of another member's
    message writes one record (administrator, message, delete action, time, no body); the author deleting their
    own writes none. *Determinable* (MSG-6, AUD-1).
51. **T51 — Audit records copy no content and no credential.** For each audited action, the record contains no
    message body, previous version, conversation text, password, password hash, session credential or digest,
    handshake ticket, or invitation code. *Determinable* (AUD-2); full field set R6d.
52. **T52 — The direct-message access notice states the confirmed power.** An authenticated account that can open
    a conversation finds a notice that instance administrators can access direct messages before relying on them
    for privacy. *Blocked by R6e* for placement, timing, and wording; obligation decided (DM-2).
53. **T53 — A member instance administrator appoints without the Administrator position.** A member instance
    administrator without Administrator appoints another member, who then counts as a server administrator.
    *Blocked by R2a* for the operation; authority decided (ADM-10).
54. **T54 — Holding the Administrator position changes nothing about instance authority.** When the fixture grants
    a member instance administrator Administrator and later removes it, administrator status and every ADM-4 power
    are unchanged at each step. *Determinable* (ADM-6); positions set through the fixture.
55. **T55 — Creator non-revocability covers both administrator sources.** Given private channels whose creators
    hold only Administrator, only member instance-administrator authority, and both, a revoke attempt takes no
    effect and each keeps visibility, send, and management; a creator with neither is revoked as in T24.
    *Determinable* (SRV-7).
56. **T56 — Audit records survive a restart of the audit store.** Given an isolated database, perform each audited
    action, close and reopen the store; each record is still present with actor, affected resource, action, and
    time and no copied content; a buffer that loses records fails. *Determinable* (AUD-3; storage in PostgreSQL
    per ARCH-3).
57. **T57 — Revoking a session closes its connection without waiting for revalidation.** Given an open
    connection, an injected clock before the next 30-second revalidation, and a session that is revoked or ended,
    the connection closes and every stream ends without advancing the clock, a delivery attempt, or a client
    message. For a lost resource authorization (T36–T38) the connection stays open. *Determinable* (WS-8, WS-9);
    close code and expired-only case R5c, R5d.
58. **T58 — A server administrator demotes an administrator to Member while another member administrator
    remains.** Given two member administrators, one demotes the other: the target keeps membership, holds Member,
    and no longer counts; the actor remains. Demoting the only member administrator fails with
    `ServerRequiresAdministrator` and the position is unchanged. *Blocked by R2b* for the operation; authority,
    result, and bound decided (ADM-9, ADM-10).
59. **T59 — An audited action fails when its record cannot be written.** With the audit store made to refuse a
    write, each audited action fails, reports failure, and changes no state; when the store accepts, the action
    succeeds with exactly one record. *Determinable* (AUD-4).

## Acceptance criteria

- [ ] Each server has one ladder with exactly Member (lowest) and Administrator (highest); a higher position
  includes every lower permission, assigned or not (ADM-1, ADM-2).
- [ ] A check resolves against the member's current position, not a set of independently assigned roles.
- [ ] The creating instance administrator becomes a member, holds Administrator, and names the first channel.
- [ ] Administrator counts as a server administrator and Member does not (ADM-3).
- [ ] A new server has a member administrator from creation.
- [ ] A member instance administrator is a server administrator with the ADM-4 powers without appointment; a
  non-member instance administrator is not and has no server content access; holding Administrator changes
  nothing about that status (ADM-6).
- [ ] An instance administrator can restore at least one server administrator to a server with none, including
  as a non-member; recovery grants no membership or content access and does not relax ADM-9 (ADM-11).
- [ ] Only instance administrators create servers; others get `ServerCreationForbidden`.
- [ ] Any server administrator, from either source, can appoint another member to Administrator (ADM-10); the
  operation's interface and acceptance remain R2a.
- [ ] A server administrator can demote Administrator to Member, keeping membership; a demotion leaving no member
  administrator is refused with `ServerRequiresAdministrator` (ADM-10); the operation remains R2b.
- [ ] Only server administrators remove members, without a reason; others get `MemberRemovalForbidden`; a member
  instance administrator holds the power and a non-member does not.
- [ ] A server administrator can remove another while a member administrator remains.
- [ ] No operation leaves zero member administrators, including under concurrent attempts; a non-member instance
  administrator never satisfies the requirement (ADM-9).
- [ ] Leaving or removal retains messages; rejoining needs a new invitation and starts at Member (SRV-9).
- [ ] Every member can create a channel, including private; a non-member, including a non-member instance
  administrator, gets `NotAMember`.
- [ ] A server always has at least one channel; deleting the last gets `LastChannelDeletionForbidden`, including
  under concurrent deletions (SRV-2).
- [ ] Non-private channels are visible and sendable for all members (SRV-4).
- [ ] A private channel is visible to its creator, added members, and all server administrators including a member
  instance administrator; a non-member instance administrator has none (SRV-5).
- [ ] A creator who counts as a server administrator, from either source, cannot have access revoked (SRV-7); the
  status-loss transition remains R4d.
- [ ] An added member's grant is cleared on leave and rejoin (SRV-8); removal+rejoin and the instant remain R4e.
- [ ] A server administrator can revoke and restore a non-administrator creator's access; while revoked the
  creator cannot manage, and restoration returns management.
- [ ] The creator manages access while having it, and server administrators manage it regardless.
- [ ] Everyone who can see a private channel can send there.
- [ ] After the creator leaves, server administrators control the channel collectively, with no transfer.
- [ ] Any member can issue an invitation; codes follow SRV-11 to SRV-13 and acceptance follows AUTH-14; the
  encoding and default thresholds are the implementer's (DOC-2); the remaining settings stay `01-product-domain.md`
  Q7.
- [ ] An author can edit strictly before 24 hours and delete their own message; a later edit gets
  `EditWindowExpired` and the UI hides the control.
- [ ] Editing retains the previous version.
- [ ] Previous versions are visible only per MSG-2; a non-administrator author cannot view their own; history
  access grants no other access.
- [ ] Each administrator view of previous versions is audited per AUD-2 with no copied version.
- [ ] A server administrator, including a member instance administrator, can delete another member's server
  message, audited per AUD-2; a non-member instance administrator cannot.
- [ ] A deleted message exposes neither content nor versions from the active store to any actor; backups are the
  only exception, and no cache, replica, or event-log guarantee is approved.
- [ ] Any two accounts can start a 1:1 conversation; no blocking; a third account cannot access it; an instance
  administrator can view current contents, each view audited per AUD-2.
- [ ] Each recovery is audited per AUD-2 and confers no membership or content access.
- [ ] Each audited action produces a durable record, written as part of the action; the action fails if the record
  cannot be written (AUD-3, AUD-4).
- [ ] Audit records contain none of the AUD-2 exclusions and no copied content.
- [ ] Users are told instance administrators can access direct messages before relying on them (DM-2); placement
  and wording remain R6e.
- [ ] Audit retention, readers, full field set, and refused-attempt recording are not fixed before R6d is
  answered.
- [ ] Server membership changes do not affect direct messages.
- [ ] Every decision is instance-scoped; authority from one instance does not apply to another.
- [ ] A denied action changes no state.
- [ ] A client affordance is not an authorization decision; a direct request is refused by the same rule.
- [ ] Every delivered event is authorized against current state before delivery; a role change, removal, or access
  revocation stops that resource's delivery while the connection and unrelated streams continue (RT-5, RT-6); the
  handshake presents the session cookie (WS-2); revalidation runs at least every 30 seconds and a revoked or ended
  session's connections close immediately (WS-8). Remaining mechanics stay R5.
- [ ] No permission name, remaining role detail, override rule, or configuration key is fixed before its R
  question is answered; the rules in "Governing decisions" are fixed, and the concurrency mechanism is the
  implementer's within ADM-9 and SRV-2.

## Out of scope

- Authentication, registration, sign-in, sessions, handshake presentation, origin configuration, and
  session-revocation mechanics (`02-authentication-and-sessions.md` A1, A21, A22, A23). The closure rule (WS-8) is
  applied above; its propagation, close code, and expired-only case stay with area 2 and area 4.
- Real-time delivery semantics, event log, ordering, replay, and guarantees (area 4).
- API shapes, status codes, error payloads, and generated types (area 5).
- Packaging, configuration keys, defaults, audit storage operations, retention, readers, and topology (area 6).
- Frontend extension points (area 7); extensions add no backend permissions or roles (EXT-5).
- Federation protocol, discovery, identity mapping, and cross-instance authority (area 8).
- Channel naming, ordering, first-channel visibility, and non-last rename or delete (`01-product-domain.md` Q9,
  Q10).
- Invitation entropy floor, length, digest algorithm, delivery, link mechanism, revocation, targeting, and
  acceptance rate-limit settings (`01-product-domain.md` Q7).
- Account lifecycle, deactivation, and deletion (`01-product-domain.md` Q15).
- Markdown rendering (MSG-10; `01-product-domain.md` Q14; area 4 M6).
- Retention, backup, ledger, and deletion-reapply mechanics (`01-product-domain.md` Q16; area 6); no role
  consequence is added here.
- Server naming, creation limits, and server deletion (`01-product-domain.md` Q5).

## Open questions

Only the user resolves these. The `R` prefix is local and independent of `01-product-domain.md`'s `Q` and
`02-authentication-and-sessions.md`'s `A` numbers. Sub-IDs (R2a …) split the six groups other documents cite as
R1–R6. This document stays `proposed` while any remains.

Answered by ADR 0016 and removed: R1 whether extensions add permissions (EXT-5); R1 adding a third position
(ADM-2); R3 whether overrides may remove a first-release floor, grant an administrator-only power to a
non-administrator, or affect the invariant (ADM-4, ADM-9, derived floors); R4 widening private-channel
visibility beyond the set (SRV-5), removing a server administrator from a private channel (SRV-5, SRV-7),
further instance-administrator private-channel visibility (ADM-6), added members seeing previous versions
(MSG-2); R5 retraction of delivered events (RT-6), whether a lost authorization closes the connection (WS-9),
withholding events after demotion or a ladder change (RT-5, RT-6, ADM-13), send-time authorization (RT-7); R6 the
invariant when the sole member administrator loses instance authority (ADM-8, ADM-9), every-member rights for a
member without a position (SRV-3, SRV-4, SRV-10), audit storage technology (AUD-5).

### Needs the user

**R1 — Role catalogue**

- **R1a** What permissions do Member and Administrator grant beyond the decided member floors and ADM-4 powers?
- **R1c** Must every member hold a ladder position, or may a member hold none (keeping the floors)?
- **R1d** Can a server's ladder be edited — renaming positions or changing a position's permissions — and if so,
  by whom and with what effect on current holders?

**R2 — Privilege management**

- **R2a** Appointment operation: is it immediate or must the target accept; is there a confirmation step; what
  is returned when the target is not a member?
- **R2b** Demotion operation: is the target consulted or notified; is there a confirmation step; how is a refusal
  reported?
- **R2c** Recovery mechanism (ADM-11): which account receives the restored administrator status (the actor, a
  chosen member, or another rule), how it reaches a server the actor does not belong to, and what recovery leaves
  behind.
- **R2d** Do hierarchy restrictions apply between server administrators beyond ADM-9 and ADM-12 (for example,
  may a ladder Administrator demote or remove the creator or a member instance administrator)?
- **R2e** Is there a role-removal operation distinct from demotion, and what happens to a member whose position
  is removed (falls to Member, loses membership, other)?
- **R2f** Are appointment, demotion, and other role changes audited (AUD-1 does not cover them), and with which
  fields?
- **R2g** Besides appointment by a server administrator (ADM-10), may recovery (ADM-11) or any other route give a
  member the Administrator position?

**R3 — Overrides**

- **R3a** Do permission overrides exist in the first release (yes or no)?
- **R3b** If yes: what they attach to (member, channel, server), whether they grant, deny, or both, precedence
  against the ladder and private-channel grants, who sets them, whether they expire, whether they are audited, and
  whether they survive leave and rejoin.

**R4 — Private-channel interactions**

- **R4b** May an explicitly added member add or remove other members of a private channel?
- **R4d** When a private channel's creator loses server-administrator status (demotion or loss of instance
  authority) while remaining a member, does revocation become available at that instant, and what happens to the
  creator's management? This also covers `01-product-domain.md` Q10's creator role-loss item.
- **R4e** Does removal followed by rejoin clear an added member's grant as leaving does (SRV-8); at which instant
  is a grant cleared (on departure or on rejoin); does the creator's own entitlement reattach after the creator
  leaves and rejoins?
- **R4f** Does a newly added member see private-channel messages sent before they were added?
- **R4g** What does "manage" cover beyond adding and removing members — renaming, deleting, changing privacy,
  ordering (`01-product-domain.md` Q9, Q10)?
- **R4h** When the creator is removed rather than leaving, do server administrators take collective control as
  for leaving?
- **R4i** Can a private channel be converted to non-private or the reverse, and by whom?
- **R4j** Does revoking a creator's access affect the creator's earlier messages in the channel (they are
  otherwise retained)?

**R5 — Permission revocation on live WebSockets**

- **R5b** Does any timing bound apply to authorization changes beyond the per-event delivery check (RT-6 sets
  none), and if so, what bound?
- **R5d** Does a session that only reached its absolute or idle deadline have its connection closed, or its next
  exchange refused, or receive-only treatment (WS-8 leaves this case separate; `02-authentication-and-sessions.md`
  A23 owns the answer)?

**R6 — Constraints, defaults, and enforcement edges**

- **R6a** Is authorization deny-by-default for actions no decision mentions? Needed before any route outside the
  matrix is exposed.
- **R6b** Which further permissions, if any, do instance administrators hold in servers where they are members,
  beyond ADM-4 (`01-product-domain.md` Q6)?
- **R6d** Audit records for the AUD-1 actions: retention period, who may read them, the full field set beyond
  AUD-2, and whether refused attempts are recorded.
- **R6e** Direct-message access notice (DM-2): where and when it is shown, its exact wording, and whether it also
  covers other administrator powers.
- **R6f** May an administrator remove themselves through the removal path, as distinct from leaving?
- **R6g** May a server administrator demote themselves (subject to ADM-9)?
- **R6h** Does a denial reveal whether the server, channel, message, or account exists?
- **R6j** May authorization results be cached, and if so, with what maximum staleness? (RT-5 requires current
  state at delivery regardless.)
- **R6m** In "whether other administrators may delete server messages", which administrators are meant —
  instance administrators, another server administrator's messages, or another category (`01-product-domain.md`
  Q13)?
- **R6n** Does server deletion exist, and how does it relate to ADM-9 and SRV-2 (`01-product-domain.md` Q5)?
- **R6o** Are private-channel access changes and member removals audited beyond AUD-1
  (`02-authentication-and-sessions.md` A18)?

### Delegated to the implementer (DOC-2)

None of this document's questions is on DOC-2's explicit list. The invitation code's encoding (SRV-12) and the
acceptance rate-limit default thresholds (AUTH-14), which this document references, are delegated under DOC-2 and
specified in their owning documents.

### Delegated by ADR 0017

Delegated under DOC-2 (ADR 0017). Each choice must meet the constraint stated with it and is recorded with the
implementation's pinned dependencies.

- **R1b** Whether the member floors are stored as permissions at Member or as baseline rights outside the ladder;
  either must produce the same outcome for every member.
- **R5a** Whether authorization is additionally checked at subscription or handshake, beside the mandatory RT-5
  delivery check and RT-7 send check; an added check may only refuse more.
- **R5c** The mechanism by which a revocation reaches an open connection in the single process (ARCH-2), how the
  30-second revalidation is scheduled, and the WebSocket close code and reason for a revoked session, within WS-8
  (shared with `02-authentication-and-sessions.md` A23).
- **R5e** The message shape and identifier used to report a refused send or lost subscription to the client
  (area 5), without disclosing anything R6h withholds.
- **R6i** Domain error identifiers for the unnamed denials (private-channel access, history access, appointment,
  message modification) and for an audit write failure.
- **R6k** The atomic coupling of an audit record with its action within AUD-4 (for example, one PostgreSQL
  transaction).
- **R6l** The concurrency mechanism (serialization, locking, or another means) that keeps ADM-9 and SRV-2 true
  when operations race; one that let both succeed would violate the requirement.

## Dev plan

Stages are provisional. R1 gates the catalogue and any check naming a role; R2 gates appointment, demotion,
role removal, and recovery operations; R3 gates overrides; R4 gates private-channel edges; R5 gates remaining
live-connection mechanics; R6 gates the default for unmentioned actions, audit retention and readers, and the
cross-cutting edges. The delegated and proposed-for-delegation items are not policy gates once confirmed.
Implementation starts only when the user asks, and this document cannot become `active` until every open question
is answered.

1. Ladder model and evaluator: Member and Administrator, monotonic inheritance, unassigned lower positions,
   position-based checks, test capability tokens (ADM-1, ADM-2).
2. Membership and server administration: creation grants membership and Administrator; both sources of
   administrator status (ADM-6); server creation by instance administrators only; removal without a reason;
   administrator-to-administrator removal; ADM-9 for leave, removal, role removal, and demotion, under
   concurrency (R6l); the recovery guarantee with its audit (ADM-11, AUD-1); rejoin at Member. Appointment,
   demotion, and recovery operations wait for R2a, R2b, R2c.
3. Channel authorization: at least one channel and last-channel refusal under concurrency; creation by every
   member; non-private visibility and posting; private-channel visibility, management, revoke and restore,
   administrator-creator non-revocability (SRV-7), collective control after creator departure, grant clearing on
   leave and rejoin (SRV-8); denial without state change. Creator status-loss waits for R4d.
4. Invitation authority and membership entry: any member issues; non-members are refused; codes per SRV-12;
   acceptance mechanics are area 2's and `01-product-domain.md` Q7's; entry and rejoin at Member.
5. Message and history authorization: author edit and delete within MSG-1; administrator deletion of another
   member's server message; previous-version visibility; the non-administrator author's exclusion; direct-message
   participation and instance-administrator viewing. Audit for these is stage 8's. Administrator edit, other
   administrator deletion, and direct-message deletion wait for Q13 and R6m.
6. Enforcement surfaces: HTTP authorizes against current state; instance scoping; denials change no state; client
   affordances are not authorization; per-event delivery authorization and one-resource filtering (RT-5, RT-6);
   cookie-authenticated handshake, 30-second revalidation, and immediate close on revocation (WS-2, WS-8). Close
   code and propagation follow R5c and A23.
7. Catalogue and privilege integration: once R1–R6 are answered, fill in remaining permissions, ladder management,
   the appointment, demotion, and recovery operations, overrides, further instance-administrator permissions,
   private-channel details, the default for unmentioned actions, configuration keys, and remaining live-connection
   mechanics, without removing a member floor.
8. Administrator audit records and the direct-message access notice: durable records written with each AUD-1
   action in this document's scope, failing the action when the record cannot be written (AUD-3, AUD-4); the
   notice (DM-2). Retention, readers, field set, refused attempts (R6d), and notice placement and wording (R6e)
   must be answered before this stage completes.
