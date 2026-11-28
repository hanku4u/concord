---
status: proposed
description: Defines the proposed first-release HTTP and WebSocket contract surface — the confirmed action inventory with each action's authorization and dependencies, the error, input, pagination, versioning, privacy, and deletion conventions, and the OpenAPI-to-TypeScript workflow — within the decisions ADR 0016 records.
---

# 05 API surface and generated frontend types

## Purpose

This document covers area 5 of the planned specification set. It lists the user actions the confirmed decisions
require and the authorization each one depends on. It separates the HTTP request/response surface from the
WebSocket real-time surface, and records the contract conventions the frontend and backend must agree on: errors,
input handling, pagination, versioning, generated TypeScript, privacy, and deletion. It builds on ADR 0016 and the
proposed `01` to `04`, and contradicts none of them. It authorizes no implementation (DOC-1).

The decisions fix *what* actions exist and *who* may perform them. They fix no endpoint, method, relative path,
payload field, status code, WebSocket frame, generator, or package version.

Each statement is one of these kinds:

- **Confirmed**: cites an ADR 0016 ID or another spec.
- **Proposed**: marked `P<n>`. It is not settled policy, and no implementation may cite it as approved.
- **Open**: marked `S<n>`, listed under "Open questions".
- **Delegated**: marked `D<n>`. It is the implementer's choice under DOC-2.

`Q<n>`, `A<n>`, `R<n>`, and `M<n>` are the open questions of `01`, `02`, `03`, and `04`.

Three distinctions run through the whole document:

- A confirmed **action** is not a confirmed **endpoint**. The call shapes in the inventory are illustrative.
- A confirmed **domain error identifier** is not a confirmed **HTTP status code**. The transport mapping is `S2`.
- **Generated TypeScript types** describe the HTTP schema only. They are not the WebSocket protocol, and they are
  not an authorization check.

## Confirmed requirements

Governing decisions: ARCH-1 to ARCH-4, ID-1 to ID-3, AUTH-1 to AUTH-14, WS-1 to WS-9, ADM-1 to ADM-13, SRV-1 to
SRV-13, MSG-1 to MSG-10, DM-1, DM-2, RT-1 to RT-7, AUD-1 to AUD-4, API-1 to API-3, OPS-1 to OPS-3, EXT-1 to EXT-5,
DOC-1 to DOC-3. The subsections below name the IDs each part of the contract leans on, and record what this area
adds or leaves open.

### Transport, schema, and packaging

- Governing decisions: ARCH-2 (single process), ARCH-3 (PostgreSQL plus the ledger exception), ARCH-4 (HTTP plus
  WebSocket), RT-1 (transactional event log), API-1 (generated, committed TypeScript), API-2 (`/api/v1`, additive
  only), API-3 (cursor pagination), OPS-1 (separate packages), and OPS-2 (single-origin TLS proxy).
- Because the packages are separate, a deployment may run frontend and backend builds that were not produced
  together. Additive compatibility makes that safe within one contract version, and only within it.
- Still open: the output location, any recorded schema version or hash, and whether WebSocket frames get their own
  generated schema (S4); version retirement (S1); list order, page size, and invalid-cursor handling (S3); and the
  proxy details (S6; area 6). The generator is D1 and the cursor encoding is D2.

### Authentication and the WebSocket handshake

- Governing decisions: AUTH-2 to AUTH-14 (sessions, cookie, CSRF, passwords, setup, rate limits) and WS-1 to WS-9
  (handshake, origin, revalidation, and closure).
- Still open in `02`:
  - A1: the literal cookie name, its expiry, and the CSRF token's mechanics.
  - A8: rate-limit windows, keys, the trusted-hop rule, and the refusal.
  - A15: the password-change operation.
  - A22: origin keys and comparison.
  - A23: the expiry-only connection case, the close code, and propagation.

### Authorization

- Governing decisions: ID-1 (instance scoping), ADM-1 to ADM-13, SRV-5 to SRV-8, and RT-5 to RT-7. The enforcement
  detail for instance scoping is proposed in `02` P17.
- Authorization reads the actor's current membership, ladder position, and administrator status. A removed,
  demoted, or revoked account fails a check its former state would have passed (`03`, "Current state and
  denial").
- The backend decides every denial. Showing or hiding a control in the frontend decides nothing, and a direct
  request is refused by the same rule. A denied action changes no state (`01` journey 8; `03`).
- A WebSocket connection adds no authority of its own (`03`, "Authorization model"; RT-5).
- The contract exposes no in-product appointment or removal of instance administrators (ADM-8).
- Still open:
  - R2: the appointment and demotion interfaces, acceptance, confirmation, audit, and the non-member-target
    response.
  - R1 and R6: further instance-administrator permissions.
  - Q10 and R4: the creator's transition when it loses administrator status.

### Invitation secrecy

- Governing decisions: SRV-10 to SRV-13 and AUTH-14 (a separate acceptance domain).
- Where an illustrative shape below carries an invitation code, it carries it in a request body, never in a path,
  query string, or other logged location.
- Still open in `01` Q7 (encoding is D4):
  - the entropy floor, length, and digest algorithm;
  - salting or peppering, and the lookup form;
  - delivery and the link mechanism;
  - the wire representation;
  - revocation and targeting;
  - the response to an account that is already a member.
- Acceptance-limit settings are A8's, with safe defaults under D5. Area 6 owns how the proxy's access logs are
  configured.

### Administrator access, audit, and disclosure

- Governing decisions: AUD-1 to AUD-4, DM-2, AUTH-12, and ADM-11.
- The contract exposes no operation that reads or edits audit records.
- Still open:
  - `02` A18 and area 6 `O7`: audit retention, readers, the full field set, and whether refused attempts
    are recorded.
  - `03` R6: the direct-message notice's placement, timing, and wording.

### Messages, privacy, and deletion

- Governing decisions: MSG-1 to MSG-10, DM-1, DM-2, RT-2 to RT-4, SRV-4, SRV-5, and SRV-9.
- An edit at or after the 24-hour boundary is refused with the domain error `EditWindowExpired` (`01`).
- Still open:
  - `04` M1: how a rolled-back counter allocation is represented, and where control events are ordered.
    Serialization is D6.
  - `04` M2 and M3: cursor durability, the replay/live handoff, slow-consumer policy, backlog, retention, and the
    replay refusal.
  - `04` M4: the ledger's contents, technology, verification, and reapply procedure.
  - `01` Q14 and `04` M6: the exact Markdown syntax, display details, rendering location, stored form, and body
    limits. The renderer is D3.
  - `01` Q6, Q12, and Q13: further administrator powers.

## Scope

In scope:

- the semantic operations, with their authorization inputs and dependencies;
- the boundary between HTTP and WebSocket;
- the request and response conventions;
- the error model and its transport mapping;
- input handling and opaque identifiers;
- pagination and ordering;
- HTTP and WebSocket versioning;
- the OpenAPI-to-TypeScript workflow and the WebSocket frame-schema boundary;
- the privacy, deletion, and restore constraints every response and event must respect.

Open here rather than out of scope: S1 to S6.

Out of scope:

- registration and sign-in mechanics beyond their contract surface (area 2);
- the permission catalogue (area 3);
- control-event ordering, event retention, slow-consumer policy, and the ledger's contents and procedure (area 4);
- setup, instance-administrator operator commands, packaging, configuration keys, backup tooling, and the proxy
  configuration (area 6);
- frontend extension points (area 7);
- federation (area 8);
- the later work in ARCH-6 and ARCH-7.

## Terms

| Term | Meaning |
| --- | --- |
| **Operation** | A semantic action the product must expose, such as "create a channel". It is confirmed only where areas 1 to 4 confirm its authority. |
| **HTTP operation** | A proposed mapping of an operation to an HTTP method and relative path under `/api/v1` (API-2). No method or relative path is approved. |
| **WebSocket frame** | A proposed message shape exchanged after an authenticated handshake. No frame or field name is approved. |
| **Contract** | The HTTP operations, request and response schemas, error shapes, and WebSocket frames the frontend and backend agree on. |
| **OpenAPI schema** | The machine-readable HTTP schema FastAPI emits. It is the source for generated types (API-1). |
| **Generated type** | A TypeScript type or client produced from the OpenAPI schema. It is a build artifact, not a runtime authority. |
| **Error category** | A transport classification such as unauthenticated or conflict. It does not replace a confirmed domain identifier. |
| **Cursor** | An opaque position in a list or stream (API-3). The encoding is D2; order, size, direction, and invalid-cursor handling are S3. It is proposed that a message cursor carries area 4's `(stream, sequence)` position. |
| **Resync** | Fetching current state over HTTP after replay is unavailable or a cursor is unusable (RT-3). |
| **Deletion ledger** | The external, independently protected record a restore reapplies (MSG-7, MSG-8). Its contents and procedure are `04` M4's. |

## Contract boundaries

### HTTP carries request and response

Every operation in the inventory is an HTTP operation unless it is a real-time subscription or delivery (ARCH-4).

**P1 — HTTP writes and reads; WebSockets deliver events.** This document follows area 4's P13: message sends,
edits, and deletes are HTTP requests, and the WebSocket carries committed server-to-client events. It is not a
second write path. P1 depends on `04` M2. If the user chooses a WebSocket write path, that path needs its own
refusal, idempotency, authorization, and ordering rules, which this contract does not define.

### WebSockets carry real-time chat updates

The WebSocket surface is for subscriptions, replay, and server-to-client events. Its handshake, origin check,
revalidation, and closure rules are WS-1 to WS-9. Because the cookie is `SameSite=Lax`, a browser does not attach
it to a cross-site handshake, so that handshake also lacks a credential. The origin check stays the authoritative
gate (WS-7).

`02` A23 still owns:

- what happens to the connection of a session that only expired;
- the close code and reason text;
- how the closure reaches a live connection;
- how a client tells the closure from a network failure.

`02` A22 still owns the origin keys, permitted schemes and ports, comparison rule, and malformed-origin reporting.

### Neither carries operator or out-of-band actions

None of these is a user-facing contract operation:

- deployment setup (AUTH-13; `02` A10);
- appointment to and removal from instance-administrator authority (ADM-8);
- backup and restore (MSG-8; area 6);
- direct database access;
- setting, resetting, or recovering another account's password (AUTH-12);
- account deletion (`01` Q15).

No endpoint reads a backup or triggers a restore, and the contract exposes no public setup endpoint. An instance
administrator ending another account's session is an in-product action (AUTH-12) and is inventoried below.

### The boundary is not a security boundary by itself

None of these grants an action: a generated client that contains an operation, a TypeScript type with an
administrative field, or a frontend control that offers the action. The backend refuses a direct request by the
same server-side rule (`03`, "Current state and denial").

The backend exposes no extension surface that could add an operation, route, permission, role, or event type
(EXT-5). The frontend extension API v1 has the floor EXT-2 sets, and an extension cannot bypass the protections in
EXT-3. The manifest format, the navigation point's contract, and any further points are area 7's.

## Confirmed action inventory

The tables list actions whose authority areas 1 to 4 confirm. The **Proposed call shape** column is illustrative,
under `P2`, and is not an approved endpoint. A row marked **blocked** has confirmed authority but cannot be
exposed until the named question is answered. A row marked **supporting** is a proposed convenience read: it adds
no authority beyond the confirmed read it supports. The subscribe and replay rows are transport for confirmed read
visibility, not separate permissions. No user action is invented for frontend convenience.

Columns:

- **Action**: the semantic operation.
- **Actor and check**: who may perform it and what the backend evaluates.
- **Proposed call shape**: an illustrative HTTP method and resource, or a WebSocket subscription. It is not
  approved.
- **Confirmed refusals**: the domain identifiers areas 1 to 4 already name.
- **Dependencies**: the open questions that gate or shape the operation.

### Session, registration, and identity

| Action | Actor and check | Proposed call shape | Confirmed refusals | Dependencies |
| --- | --- | --- | --- | --- |
| Register | A visitor, only after setup completes. Creates one account and no membership (AUTH-13). | `POST /…/registrations` | `UsernameAlreadyTaken` | A2, A3, A4, A7, Q2, Q3. **Blocked by A3/A4** for the request and response, and by A2/A7 for the conditions and credential storage |
| Sign in | A visitor with a local username and password. Creates a server-side session. | `POST /…/sessions` | `InvalidCredentials` (proposed name; A5 decides disclosure) | A5, A7, A8, Q2. **Blocked by A5** for the response and **A8** for throttling |
| Sign out | A session holder. Ends the session used for the request; a repeat is harmless (`02` P14). | `DELETE /…/session` | None named | A6 (scope), A21 (revocation latency) |
| End another account's session | An instance administrator. Audited without any session value, and never touches the password (AUTH-12). | `DELETE /…/accounts/{account}/sessions` (illustrative) | None named | A19 (which sessions, interface), A18 (audit fields). **Blocked by A19** for the interface |
| Change a known password | A signed-in account that knows its current password. Carries the synchronizer token. Session effect per AUTH-11. | `POST /…/account/password` (illustrative) | None named | A15 (operation, confirmation or re-authentication, audit, validation, concurrent sessions, errors). **Blocked by A15** |
| Read the current account | **Supporting.** A session holder. Returns the account the session names. | `GET /…/session` | None named | A11, Q3, Q4. **Blocked by A11** for the session-error response |
| Read the instance's public setup state | **Supporting.** A visitor. Reports whether registration is open, without disclosing instance identity beyond Q1. | `GET /…/instance` | None named | A10, A2, Q1 |

The frontend needs the current-account read before it can render. That read creates no authority and returns no
session material. The setup-state read is not the setup action: it only reports whether setup has completed.
Whether it is a separate read or folded into the registration response is a contract detail. The call shape for
the known-password change is illustrative, and its details are A15's.

### Servers, channels, and members

| Action | Actor and check | Proposed call shape | Confirmed refusals | Dependencies |
| --- | --- | --- | --- | --- |
| Create a server | An instance administrator on the resource's instance (ADM-7, SRV-1, SRV-2). | `POST /…/servers` | `ServerCreationForbidden` | Q5, Q9; `01` T16 |
| List servers the account can see | **Supporting.** A current member. Returns the account's servers; a non-member instance administrator sees none. | `GET /…/servers` | None named | R1, R6 |
| Read a server and its roster | **Supporting for the roster.** A current member. A non-member instance administrator is refused. | `GET /…/servers/{server}` | `NotAMember` | R1, R6 |
| Create a channel, private or non-private | Any current member (SRV-3). A non-member instance administrator is refused. | `POST /…/servers/{server}/channels` | `NotAMember` | Q9, R1, R4, R6 |
| Read a non-private channel | Any current member (SRV-4). A non-member instance administrator is refused. | `GET /…/channels/{channel}` | `NotAMember` | R1, R6 |
| Read a private channel | The audience in SRV-5, including a member instance administrator. SRV-7 limits revocation. | `GET /…/channels/{channel}` | Not named | R4, R6, Q10 |
| Manage private-channel access (add or remove a member) | Per SRV-6. A non-member instance administrator cannot. | `POST`/`DELETE /…/channels/{channel}/access/{account}` | Not named | R4, R6 |
| Revoke or restore the creator's access | A server administrator, subject to SRV-7. | `POST`/`DELETE /…/channels/{channel}/creator-access` | Not named | R4, Q10 |
| Leave a server | The member themselves. Refused under ADM-9. | `DELETE /…/servers/{server}/membership` | `ServerRequiresAdministrator` | Concurrency mechanism within the invariant (DOC-2) |
| Remove a member | A server administrator, with no reason required (ADM-12). Refused under ADM-9. | `DELETE /…/servers/{server}/members/{account}` | `MemberRemovalForbidden`; `ServerRequiresAdministrator` | Concurrency mechanism (DOC-2) |
| Appoint a server administrator | Any server administrator (ADM-10). The target is a current member. | `POST /…/servers/{server}/administrators` | Not named (non-member target open) | R2 (operation, interface, acceptance, audit, non-member response). **Blocked by R2** for the mechanism |
| Demote a server administrator to Member | Any server administrator (ADM-10). Refused under ADM-9. | `DELETE /…/servers/{server}/administrators/{account}` (illustrative) | `ServerRequiresAdministrator` | R2 (operation, interface, confirmation, audit); concurrency mechanism (DOC-2). **Blocked by R2** for the mechanism |
| Recover a server with no administrators | An instance administrator, member or not (ADM-11). Grants no membership or content access. Audited. | `POST /…/servers/{server}/recovery` | Not named | R2, R6, A18. **Blocked by R2/R6** for the mechanism |
| Identify a server that needs recovery | **Supporting, proposed; not an approved endpoint.** An instance administrator. Resolves a reference without granting membership, channel, message, or history access. Whether it lists, searches, or requires an identifier is open. | `GET /…/servers/needing-recovery` (illustrative) | None named | R2, R6. No disclosure rule is approved |
| Delete the last channel | No one (SRV-2). | `DELETE /…/channels/{channel}` | `LastChannelDeletionForbidden` | Q9; concurrency mechanism (DOC-2) |

ADM-9 refusals apply wherever an operation would leave no member administrator. How concurrent attempts are kept
from both succeeding is an implementation choice within the invariant. The contract must not expose a broader role
change or role-removal operation because the invariant appears here; those edges are R2's.

The product has no confirmed way for a non-member instance administrator to learn which server needs recovery. The
"Identify" row is an open convenience read, and the recovery power must not be read as approving a directory of
servers.

### Invitations and membership entry

| Action | Actor and check | Proposed call shape | Confirmed refusals | Dependencies |
| --- | --- | --- | --- | --- |
| Issue an invitation | Any current server member (SRV-10). A non-member instance administrator is refused. | `POST /…/servers/{server}/invitations` | `NotAMember` | Q7 (entropy, digest, delivery, link, revocation, targeting); R1, R6; encoding is D4 |
| Accept an invitation | Any authenticated account holding a valid, unused code, verified against the stored digest (SRV-11, SRV-12). Rate limited in its own domain (AUTH-14). | `POST /…/invitation-acceptances`, with the code in the request body (illustrative) | `InvitationExpired`; `InvitationAlreadyUsed` | Q7 (digest design, already-member response); A8 (windows, keying, keys, refusal); defaults are D5 |
| Rejoin after leaving or removal | A new valid invitation. The account starts at Member (SRV-9). | Same as acceptance | Invitation errors | Q7; A8; R1 |

The wire representation of the code is Q7's: an opaque field, or a link that embeds it. This document must not
fix it. The illustrative acceptance call carries the code in the body because a path or query string is exactly
what a proxy logs (SRV-13). The response for an account that is already a member is open (Q7), and the contract
must not guess "already joined" or "refused".

### Messages, history, and direct messages

| Action | Actor and check | Proposed call shape | Confirmed refusals | Dependencies |
| --- | --- | --- | --- | --- |
| Read current channel messages | Whoever can see the channel | `GET /…/channels/{channel}/messages` | Not named | M1 (control events), M2/M3, Q16 |
| Send a channel message | Whoever can see the channel. Authorized before any write or event (RT-7). | `POST /…/channels/{channel}/messages` | Not named | Q14, M6, M4 (tombstones), `04` P13 |
| Edit one's own message | The author, before 24 hours (MSG-1) | `PATCH /…/messages/{message}` | `EditWindowExpired` | Q13, Q14; S2 for transport |
| Delete one's own message | The author. No time limit is stated. | `DELETE /…/messages/{message}` | None named | Q13, Q16, M4 |
| Delete another member's server message | A server administrator, including a member instance administrator (MSG-6). A non-member instance administrator is refused. Audited. | `DELETE /…/messages/{message}` | Not named | Q13, R6, A18 |
| View previous versions of a server message | A server administrator, including a member instance administrator (MSG-2). Audited. | `GET /…/messages/{message}/versions` | Not named | Q13, Q16, R6, A18 |
| Start or read a 1:1 conversation | Any registered account (DM-1). Exactly two participants. | `POST /…/conversations`; `GET /…/conversations/{conversation}` | Not named | Q12 (reuse, self-messaging), Q6, R6 |
| Resolve a peer account for a direct message | **Supporting, proposed; not an approved endpoint.** Any registered account. Returns no conversation content and grants no authority. | `GET /…/accounts/{account}` (illustrative) | None named | Q1 to Q4, Q6, Q12, R6 |
| Read current direct-message contents | A participant, or an instance administrator (DM-2). How an administrator selects a conversation is open. An administrator view is audited. | `GET /…/conversations/{conversation}/messages` | Not named | Q6, R6, A18 |
| Send a direct message | A participant | `POST /…/conversations/{conversation}/messages` | Not named | Q12, Q14, M6 |
| View previous versions of a direct message | An instance administrator only (MSG-2). Audited. | `GET /…/direct-messages/{message}/versions` | Not named | Q13, Q16, A18 |
| Subscribe to channel events | Whoever can see the channel. Each event is authorized at delivery (RT-5). | WebSocket subscribe | Not named | R5, M5, `02` A22, A23 |
| Subscribe to conversation events | A participant. Whether an instance administrator receives live DM events is open. | WebSocket subscribe | Not named | Q6, R5, M5, `02` A22, A23 |
| Replay from a cursor | Whoever may see the stream. The cursor must be within retention, and resync uses the HTTP reads (RT-3). | WebSocket replay, or subscribe with a cursor | `ReplayUnavailable` (proposed identifier) | M2, M3 |

`EditWindowExpired` is a confirmed domain error. Its status and body are S2's. A refused send, edit, or delete
changes no state and writes no event (`04`, "Errors"). Event payloads carry no body (RT-4), so a client fetches
missed content over HTTP.

These pairs share one proposed operation, with different authorization rather than two routes:

- deleting one's own message, and an administrator deleting another member's server message;
- reading a channel as a member, and reading it as an administrator.

An audited action's record is not part of the HTTP or WebSocket response (AUD-1, AUD-2). The direct-message notice
is a product surface, not a contract operation.

The confirmed instance-administrator powers in this inventory are:

- creating a server;
- the conversation read;
- ending a session;
- server-administrator status where the administrator is a member;
- recovery.

The contract must not expose a general "read any server" operation, any in-product appointment or removal of
instance administrators, or any password set, reset, or recovery.

Starting a direct-message conversation is confirmed, but how an account names its peer is not. The contract must
not expose or imply an account directory, a username search, or a conversation listing. It may carry an opaque
peer reference the user already knows. Two more needs are open and are not approved endpoints:

- how an instance administrator discovers which conversations exist, which is a disclosure decision (Q6);
- how a participant gets its own conversation list. If specified, that list exposes nothing beyond the
  participant's confirmed visibility.

## Actions with no first-release contract

These actions are absent from the contract on purpose. An implementation must not add one because a screen would
find it convenient.

| Action | Why it has no contract | Source |
| --- | --- | --- |
| Delete or rename a server | Not decided | `01` Q5 |
| Rename or delete a channel other than the last | Not decided | `01` Q9, Q10 |
| Edit the role ladder, names, or permissions | Not decided | `03` R1, R2 |
| Override a permission | Not decided | `03` R3 |
| Change a position other than by appointment or demotion, or remove a position | Not decided | `03` R2; ADM-10 |
| Appoint or remove an instance administrator in-product | Operator command only | ADM-8; `02` A10; area 6 |
| Edit another account's message | Not decided | `01` Q13 |
| Delete a direct message as an instance administrator | Not decided | `01` Q13 |
| Block another account | No blocking exists | DM-1 |
| Create a group conversation | Direct messages are 1:1 | DM-1 |
| Threads, reactions, mentions | Not decided | `01` Q14; `04` |
| Presence, typing, read receipts, search, notifications, push | Not specified | `04`, "Out of scope" |
| Upload a file; voice or video | Deferred; out of scope | ARCH-6 |
| Deactivate or delete an account | Not decided | `01` Q15 |
| Self-service reset or recovery | None exists; the known-password change is separate | AUTH-10, AUTH-11 |
| Reset another account's credential | Never granted | AUTH-12; `02` A19 |
| Read, export, or edit audit records or authentication logs | No audit-read authority; records are written, not exposed | AUD-1 to AUD-4; `02` A18; area 6 `O7` |
| Deployment setup over HTTP | Operator action | AUTH-13; `02` A10 |
| Read a backup or trigger a restore | Operator procedure under MSG-8 | MSG-8; `04` M4; area 6 |
| Federation discovery or cross-instance delivery | Later work | ARCH-7; area 8 |

## Proposed request and response conventions

These conventions make the contract usable without deciding open product questions. S1 to S6 may replace them.

### Resources, methods, and operation identifiers

**P2 — Resource-oriented HTTP with stable operation identifiers.**

- Collections are plural nouns.
- An item is addressed by an opaque identifier.
- Each method matches its effect.
- Every operation carries an explicit, stable `operationId`, so generated method names survive route
  reorganization.

Relative paths are illustrative and sit under `/api/v1`. Whether the WebSocket endpoint is versioned is S1's.

**P3 — Opaque identifiers on the wire.** The client treats every server, channel, message, conversation, account,
and invitation identifier as an opaque string. It never parses or constructs one, or infers an instance from one.
The wire form of an instance-qualified identifier is Q4's. The contract may treat the instance as implied by the
session and deployment, but must not bake in a local numeric identifier that a later federation would break
(ID-1).

**P4 — JSON request and response bodies over UTF-8.** No binary uploads exist. The exact media type and any
content negotiation are proposal details.

### Input handling

**P5 — The server derives authority-bearing fields.** The client never supplies any of these:

- the acting account, the instance, or the actor's role or administrator status;
- a message author;
- a creation or edit timestamp;
- a stream sequence or an event identifier;
- a deletion state or a history-retention state.

The backend derives each from the session, the resource, and the injected clock. A request that includes one is
rejected under P6.

**P6 — Request models reject unknown fields.** A write request carrying an undefined field is refused with a
validation error. Response consumers ignore unknown fields, so an additive backend change does not break an older
frontend (API-2). The exact request models wait on registration inputs (A3, Q2, Q3), server and channel naming
(Q5, Q9), message content (Q14), and invitation representation (Q7). The contract must not invent a required field
before those answers.

**P7 — Validation failures never change state and never echo secrets.** Each of these produces a validation error
and no state change: a malformed body, an unknown field, an out-of-range value, or an invalid identifier. No error,
log, or response ever contains a password, a session credential, a digest, or a password hash (`02` P2, P5, P35;
AUTH-4).

**P8 — State-changing requests carry the synchronizer token (AUTH-8).** Safe reads do not require it. A1 decides
the token's mechanics: its name, its carrier, how the page obtains it, binding, rotation, lifetime, which requests
need it, and the error when it is missing or invalid. The contract exposes whatever issuance read A1 requires.

**P9 — The first release defines no client-supplied idempotency key.** A client must not automatically retry a
write whose outcome it did not observe, because a retry may create a duplicate. This is a recorded limitation, not
a claim that duplicates are prevented. Later idempotency keys are not decided here.

### State, conflicts, and concurrency

A write responds with the resulting resource or a minimal acknowledgement. The exact body is a per-operation
proposal.

The confirmed invariants produce these conflicts:

| Refused request | Identifier |
| --- | --- |
| Leaving, removal, or demotion that would leave no member administrator (ADM-9) | `ServerRequiresAdministrator` |
| Deleting the last channel | `LastChannelDeletionForbidden` |
| Accepting an invitation twice | `InvitationAlreadyUsed` |
| Editing at or after 24 hours | `EditWindowExpired` |

Role-removal edges beyond demotion remain undecided. How concurrent attempts are serialized is an implementation
choice within each invariant (DOC-2). The contract promises only two things: a successful operation never leaves
the forbidden state, and a refused operation changes no state. It does not promise that two concurrent operations
both fail cleanly, or that one always wins.

## Error model

### Envelope

**P10 — One error envelope for HTTP responses and WebSocket refusals.**

| Field | Purpose |
| --- | --- |
| `category` | A stable transport category from the table below. Clients branch on it. |
| `domain_error` | The confirmed domain identifier, present only where an area names one. |
| `message` | A human-readable sentence. Clients do not parse it. |
| `details` | Optional structured context, such as the failing field. It never contains a secret. |
| `request_id` | An opaque correlation identifier. It is not an authorization value. |

The names are proposals. S2 decides the final envelope, and whether a refused handshake uses it. A refused
handshake happens before any frame exists.

### Categories

| Category | Meaning | Typical cause |
| --- | --- | --- |
| `unauthenticated` | No usable session, or an expired or revoked one | Missing cookie, sign-out, revocation. A11 decides whether the causes stay distinguishable |
| `forbidden` | A valid session whose account may not act | Non-member, non-administrator, non-participant, missing private-channel access |
| `not_found` | Absent, or deliberately not disclosed | R6 decides whether absence and denial are distinguishable |
| `conflict` | Conflicts with current state or an invariant | `ServerRequiresAdministrator`, `LastChannelDeletionForbidden`, `InvitationAlreadyUsed`, `InvitationExpired` |
| `validation_failed` | Malformed, or violates a confirmed input rule | Unknown field, bad identifier, invalid body |
| `rate_limited` | A registration, sign-in, or invitation-acceptance limit was reached (AUTH-14) | A8 and Q7 decide the header, hop, configuration, value, response, and retry guidance |
| `replay_unavailable` | A WebSocket cursor is outside retention or otherwise unusable | Proposed `ReplayUnavailable`. M2 and M3 decide the trigger |
| `internal` | A server failure with no safe detail | Database or event-log failure. No stack trace is returned |
| `handshake_refused` | A handshake refused before the upgrade | Missing or invalid session, unapproved origin, missing or malformed `Origin`. S5 decides the wire form |

### Confirmed and proposed domain identifiers

| Domain identifier | Confirmed source | Proposed category |
| --- | --- | --- |
| `UsernameAlreadyTaken` | `01` | `conflict` |
| `ServerCreationForbidden` | `01` | `forbidden` |
| `NotAMember` | `01` | `forbidden` |
| `MemberRemovalForbidden` | `01` | `forbidden` |
| `ServerRequiresAdministrator` | `01` | `conflict` |
| `LastChannelDeletionForbidden` | `01` | `conflict` |
| `EditWindowExpired` | `01` | `conflict` |
| `InvitationExpired` | `01` | `conflict` |
| `InvitationAlreadyUsed` | `01` | `conflict` |
| `InvalidCredentials` | Proposed in `02`; A5 decides disclosure | `unauthenticated` or `validation_failed` (S2) |
| `SessionRequired` | Proposed in `02`; A11 decides disclosure | `unauthenticated` |
| `SessionExpired` | Proposed in `02`; A11 decides disclosure | `unauthenticated` |
| `SessionRevoked` | Proposed in `02`; A11 decides disclosure | `unauthenticated` |
| `SetupAlreadyCompleted` | Proposed in `02`, only if A10 chooses refusal | `conflict` |
| `ReplayUnavailable` | Proposed in `04`; M2 and M3 decide the trigger | `replay_unavailable` |

Some denials have no name, and they get no invented identifier:

- in `03`: private-channel access, history access, appointment, message modification, channel access, and
  conversation access;
- in `04`: backlog overflow and Markdown rejection.

They use a category only. Naming one would settle an open question about the denial's identity or disclosure.

### Disclosure

Whether a denial reveals that a resource exists is `03` R6's. If R6 chooses non-disclosure, the contract may
return a single observable response for both `forbidden` and `not_found`, and keep the domain identifier in the
server log only. That substitution is a transport decision under S2.

### Handshake refusals

A refused handshake happens before the upgrade (WS-1). It is an HTTP-shaped response or a transport-level
rejection, not an application frame. S5 owns its form and whether it distinguishes the causes. Whatever S5
chooses, the refusal must never:

- become a post-handshake authentication challenge;
- include the session credential;
- accept a first message as authentication.

## Pagination and list ordering

**P11 — Cursor pagination, no offset windows.** The client sends back the cursor to continue (API-3). The server
chooses the page size: a client may ask for a smaller page but never an unbounded one. S3 decides the default and
cap, and whether they are configurable. The contract must not hard-code an unlimited page.

**P12 — Stable ordering within a list.**

- Message history uses the per-stream order (RT-2), never arrival order, a timestamp, an identity value, or a
  global sequence. Serialization is D6. Rolled-back allocations and control-event placement are M1's.
- Lists with no confirmed order (servers, members, invitations) use a stable tie-break, such as creation order
  plus identifier, so paging neither duplicates nor skips an item while the list changes. The exact order is S3's.

The contract should support both directions for message history, older messages before a cursor and newer ones
after it, rather than making the client reverse a page. S3 decides whether both are exposed and which is the
default.

A cursor that points at a deleted message is skipped. The response never resurrects the message or discloses its
content.

A cursor that is outside retention or cannot be resolved is refused, never silently restarted, because a silent
restart would let a client believe its history has no gaps:

- For message streams, the proposed refusal is `ReplayUnavailable` and the client resyncs over HTTP (RT-3; area 4
  P9). M2 and M3 decide the identifier and trigger.
- For other lists, an invalid cursor is a validation failure and the client re-fetches the first page.

S3 decides the details.

## Versioning and compatibility

HTTP versioning is API-2. `04`'s P2 proposes an `event_version` on event payloads. That versions the event schema,
not the HTTP contract.

**P13 — The additive compatibility rule.** It applies to every change within `/api/v1`.

- Compatible changes: adding an optional response field, a new operation, a new optional request field, or a new
  event type.
- Incompatible changes, which need a new contract version:
  - removing or renaming a response field;
  - changing a field's type or meaning;
  - making an optional request field required;
  - changing a success status;
  - changing the error category for the same condition.

These are open: deprecation, retirement, whether the WebSocket endpoint is versioned, how the real-time protocol
negotiates a version, and skew handling beyond the additive rule (S1, S5).

**P14 — The CI drift check is a build-time artifact check, not a runtime schema match.** It proves the committed
output is current (API-1). It is not a compatibility test between a frontend build and a running backend. The
contract defines no runtime rejection of a client by exact schema hash or version. Additive changes are the
compatibility guarantee. S4 decides whether the output records a schema version or hash, and whether the backend
reports one for diagnosis.

**P15 — WebSocket protocol versioning is separate from HTTP versioning.** A connection carries a protocol version
in a proposed server `hello` frame or an equivalent handshake-time signal, and each event carries its own
`event_version`. A change to the HTTP path or error envelope must not silently change the event schema, and an
event schema change must not need a new HTTP path. S5 owns negotiation. M2 owns whether an unknown type or a
higher `event_version` is ignorable.

A generated client is a build artifact of one schema, not a promise that the server still serves exactly that
schema. The backend does not reject a client for a schema mismatch.

## OpenAPI and generated TypeScript workflow

API-1 fixes the source, the committed deterministic output, and the CI drift check. The generator, its version,
and its command are D1. The output location and any schema version or hash record are S4's.

**P16 — The backend emits a deterministic schema artifact.** The backend build produces the OpenAPI document
without a live database or network access. Operation identifiers, schema keys, and enum order are deterministic,
so the same source produces the same bytes. The artifact is versioned with the backend package or stored in the
repository, so the frontend can generate types without starting a server. The command is D1's; the location is
S4's.

**P17 — TypeScript is generated into a dedicated output, committed, and never edited by hand.** The output holds
the request and response types and the request functions. A proposed header names the generator and its version
and, if S4 chooses, the source schema version and hash. The frontend imports from that output. Hand-written
interfaces that duplicate the schema are a defect.

**P18 — CI regenerates and compares.** The check fails and names the files that drift. It also validates that the
schema is a valid OpenAPI document and that every operation has a stable `operationId`. It is not a compatibility
check (P14).

**P19 — The generated client is thin and does not read the session cookie.** It carries transport concerns only:

- the base URL;
- the fetch credentials mode needed to attach the `HttpOnly` cookie;
- the synchronizer token's carrier, as A1 defines it;
- JSON serialization;
- error-envelope decoding;
- pagination cursors.

The browser owns the cookie, and the client never reads, stores, or re-sends its value. Product rules stay in the
backend and appear in the UI only as affordances.

**P20 — OpenAPI documents HTTP; it does not model the WebSocket protocol.** A handshake entry in the OpenAPI
document is documentation, not a generated operation. WebSocket frames need their own schema and version. S4
decides whether that schema is generated and checked. Treating an OpenAPI-generated type as a WebSocket frame type
is a contract error, even when the field names match.

### What is generated and what is not

| Generated from OpenAPI | Not generated from OpenAPI |
| --- | --- |
| Path, query, header, and body types | WebSocket frame types |
| Response body types per status | Client-side state and cache shapes |
| Operation identifiers and method names | UI view models and display formatting |
| The error envelope and its categories | The domain rules behind an error |
| The security scheme for the session cookie | The cookie's literal name and expiry (A1) |
| Pagination cursor and page types | The server's page-size policy (S3, area 6) |

The security scheme's name is a label, not the cookie's wire name. The other cookie attributes are fixed (AUTH-7).
Until A1 sets the literal name, the schema marks operations as session-required without naming a cookie, or uses a
placeholder that changes with A1. A client that sets or reads the cookie by a name chosen early would break later.

### Generator choice

**P21 — No generator is selected in this document.** The candidates are a types-only generator, a generated fetch
client, and a full client generator. The choice depends on whether the frontend needs a typed fetch wrapper, a
framework-specific client, or only types, and on how each handles the S2 envelope and the A1 security scheme. It
is made under D1. No dependency is pinned, because the repository has no manifest.

### Delegated choices

These are the DOC-2 choices this area uses. None needs a user answer; each is recorded with the implementation's
pinned dependencies.

| # | Delegated choice | Constraint the choice must satisfy | Source |
| --- | --- | --- | --- |
| D1 | The OpenAPI-to-TypeScript generator, its exact version, and the command | The OpenAPI schema is the source; the output is committed, deterministic, and not hand-edited; CI regenerates it and fails on drift; tests stay hermetic | API-1; DOC-2 |
| D2 | The cursor's encoding and the details of its opacity | A cursor marks a position in a defined order and is never an offset | API-3; DOC-2 |
| D3 | The maintained Markdown sanitizer or allowlist renderer and its exact version | It meets every MSG-10 rule | MSG-10; DOC-2 |
| D4 | The invitation code's encoding | It meets SRV-12 and SRV-13 | SRV-12; DOC-2 |
| D5 | Safe default thresholds for the three rate-limit domains | Each domain stays separate and operator-configurable, counts a trusted-proxy-established source, and defaults to a limit that is neither unlimited nor effectively unenforced | AUTH-14; DOC-2 |
| D6 | How the per-stream counter is serialized against concurrent appends | It meets the RT-2 ordering rule | RT-2; DOC-2 |

The pure mechanism choices in S1 to S6 listed under "Open questions" are delegated by ADR 0017. Two kinds of item
are never delegated: the invitation entropy floor and digest algorithm, and the trusted-proxy hop rule.

## WebSocket contract

The security boundary is the handshake, and every payload is an event the backend has authorized. All frames below
are proposals.

### Handshake

A client opens the endpoint from an approved origin. WS-1, WS-2, and WS-5 govern the handshake, and AUTH-5 keeps
every credential out of the URL. The endpoint's relative path is a proposal. The server must not accept a
connection and then wait for an authenticating first frame.

**P22 — The handshake uses the session cookie (WS-2).** The browser attaches the cookie automatically, so the
contract needs no client-side credential handling. The contract does not move the credential to a header, a
subprotocol, or the URL to work around `SameSite=Lax`. If a later release changes the handshake credential, the
endpoint and connection code change, and the no-URL rule (AUTH-5) still applies.

**P23 — A refused handshake is reported before the upgrade.** The refusal is an HTTP-shaped response or a
transport-level rejection, with the `handshake_refused` category. It is never a post-upgrade error frame or a
prompt to authenticate. S5 decides whether it distinguishes a missing session, an invalid or revoked session, an
unapproved origin, and a malformed `Origin`, and A11 may collapse the session causes.

### Connection and subscription

**P24 — A server `hello` frame opens the protocol.** It carries the protocol version, a connection identifier,
and, proposed for diagnosis, the server's schema version. It carries no credential and no authority. The client
then sends `subscribe` frames naming streams and, where it has one, the last cursor per stream.

**P25 — Delivery is authorized against current state per event (RT-5, RT-6).** A subscription to a stream the
account cannot see is refused or omitted. Whether the client receives a refusal or only an empty subscription is a
disclosure decision (R6) the contract does not make in advance. Session revalidation and closure follow WS-8 and
WS-9, and neither check replaces the other. A23 owns the expiry-only case, the close code, and propagation. R5 and
M5 own any further checkpoints and refusal reporting.

**P26 — The event envelope mirrors area 4's proposed fields.**

| Field | Meaning |
| --- | --- |
| `event_id` | Globally unique, stable identifier for deduplication. Not an ordering value. |
| `instance_id` | The deployment the event belongs to. |
| `stream_kind` | `channel` or `conversation`. Control kinds are M5's. |
| `stream_id` | The channel or conversation identifier. |
| `stream_sequence` | The per-stream counter value (RT-2). |
| `event_type` | A logical name such as `message.created`, `message.edited`, or `message.deleted`. |
| `event_version` | The payload schema version. |
| `occurred_at` | Server time for display and diagnosis. Not an ordering value. |
| `actor_account_id` | The account whose action produced the event, where there is one. |
| `subject` | The identifiers the event concerns. |
| `payload` | Event-specific metadata. Never a message body or a secret (RT-4). |

Area 4 owns the logical fields; this document proposes their wire spelling. The payload never carries a password,
session credential, session digest, or message body. Whether a content-free tombstone exists is M4's.

**P27 — Duplicates are expected; clients deduplicate by `event_id` (RT-3).** The client keeps one rendered result
per `event_id`. Exactly-once delivery is not promised.

**P28 — Replay uses the per-stream position, and resync uses HTTP.** A client that has seen events through
sequence `s` asks for the events after `s`. The client cannot resume when its cursor is older than retention, the
stream is gone, or the backlog is too large. The server then refuses with `ReplayUnavailable` (proposed), and the
client resyncs over HTTP and subscribes from the current end. M2 and M3 own the identifier, the trigger, the
handoff, and the slow-consumer policy. The handoff may duplicate at the boundary, and the contract claims no
gap-free handoff.

**P29 — Unknown event types and higher event versions are ignorable without losing the stream.** API-2 allows new
event types. The contract should not require a client to close the connection when it sees an unknown type. The
handling rule is M2's and S5's.

**P30 — Backpressure is surfaced according to M2's chosen policy.** Area 4's per-connection queue is bounded (P7).
M2 chooses what happens when it fills: disconnect and require resync, drop with a stale cursor, or block. The
contract carries whatever client-visible signal that policy needs: a resync-required notice, a stale-cursor notice,
a close, or nothing if M2 chooses to block. It must never silently discard an authorized event without that
treatment. S5 decides the exact frame or close code.

### What the WebSocket does not carry

Under P1 and `04` P13, the WebSocket is not a write path. It carries no credential in its URL. It is not an
authentication step and not a backup or restore action, and it has no authority of its own. A lost resource
authorization filters that resource's events, and a revoked or ended session closes the connection (WS-8, WS-9,
RT-6). This document promises no other timing bound, invalidation mechanism, reconnect rule, refusal shape,
retraction, or gap-free handoff; those belong to R5, M5, and M2. A send refused because of a lost permission is
still refused before any write (`04` P12b).

## Privacy, deletion, and restore boundaries

### Every read is authorized

Every protected read is authorized at the scope of the resource it returns. The public setup-state read is the one
exception: it is unauthenticated, and returns no resource content, session material, or authority. A protected
response omits any field the caller may not see, and never returns it for the frontend to hide. A generated type
may include an administrative field, but the server never populates it for an unauthorized caller. Whether an
unauthorized read returns `forbidden` or `not_found` is R6's.

### Private channels and direct messages

Private-channel content goes only to the SRV-5 audience, and SRV-7 limits revocation. The contract must not
expose:

- a revocation route that succeeds against a creator who counts as a server administrator;
- a general server-content route for a non-member instance administrator (ADM-6).

The creator's status-loss transition is Q10's and R4's.

Direct-message contents go to the two participants and, under DM-2, to an instance administrator. A third account
is refused. Previous versions of a direct message are for instance administrators only (MSG-2). A participant, and
a server administrator who is not an instance administrator, are refused. Each administrator access is audited
(AUD-1, AUD-2). Whether instance administrators receive live DM events is open (Q6), so the contract does not
promise them a subscription.

### History

Reading previous versions is an operation separate from reading current content. This document proposes that
separation so an ordinary message read cannot expose versions to a non-administrator by accident. A history
response grants no other access (MSG-2). Whether it returns a list of versions or a single version is a proposal
detail.

### Deleted content

A deleted message is absent from every current-content read, history read, list page, and, under area 4's P11,
event payload (MSG-4). The contract exposes no endpoint that reads deleted content or a backup, and no tombstone
body.

A repeated delete is proposed to be idempotent in effect. The message stays absent, and the response reveals no
more about whether it existed than R6 permits. Whether a placeholder is shown is Q13's, and a placeholder would be
a presentation choice, not a returned body. An author deleting their own message is not an administrator action
and is not audited under AUD-1.

Backups may hold deleted content (MSG-5). No API route reads a backup or triggers a restore, and the restore gate
is MSG-7 to MSG-9. No restore procedure may be described as satisfying the deletion requirement until `04` M4
specifies the ledger's contents, technology, verification mechanism and evidence, and reapply procedure.

No cache, replica, event-log, or client-copy guarantee is approved. This contract does not retract
already-delivered events (RT-6). A deleted message's event metadata may remain in a client's local state, and the
client must remove the body from its view.

### Secrets and audit

The contract never returns any of these in a body, header, URL, or error:

- a password or password hash;
- a session credential or session digest;
- a server-only secret.

No handshake ticket exists (WS-2). An invitation code never appears in an error body, a log Concord writes, an
audit record, a path, or a query string (SRV-13). The response shape that carries a newly issued code, and any link
that embeds one, are Q7's. The synchronizer token is not a session credential or a server-only secret.

Audit records follow AUD-1 to AUD-4, and the contract exposes no read, export, or edit of audit or authentication
logs. These are `02` A18's and area 6 `O7`'s:

- the event set beyond AUD-1;
- storage, retention, and readers;
- the full field set;
- whether refused attempts are recorded.

## Configuration

This document names no configuration key. Each configurable value is fixed elsewhere, owned by another area, or
open:

| Value | Status | Owner |
| --- | --- | --- |
| The `/api/v1` prefix and the additive rule | Fixed by API-2 | — |
| Version retirement | Open | S1 |
| Page-size default and cap | Open | S3; area 6 if configurable |
| WebSocket version negotiation | Open | S5 |
| Session lifetimes and cookie attributes | Fixed and not configurable (AUTH-6, AUTH-7, AUTH-16) | — |
| The literal cookie name, its expiry, and the token mechanics | Open | `02` A1 |
| The approved origin | One explicit entry (OPS-2) | Keys, schemes, ports, and comparison: `02` A22; area 6 |
| Rate-limit windows, keying, keys, refusal, and trusted-proxy headers and hop rule | Open; default thresholds are D5 (AUTH-14) | `02` A8; `01` Q7 |
| Audit retention, readers, and field set (storage is PostgreSQL, AUD-5) | Open | `02` A18; area 6 `O7` |
| Previous-version and backup retention keys | Open | Q16 (MSG-3 and MSG-5 set the 90-day defaults) |
| Event-log retention | Open | M3 |
| Proxy product, certificates, timeouts, loopback, CSP, and health checks | Open | Area 6; S6 records the dependency |

The contract must not hard-code an unlimited page, or a threshold that stands in for a default no one has chosen.
When a value is answered, the change names each property, its top-level key, the accepted values, and the default
used when the value is missing, and checks the key against other specs. Naming a key before its policy exists would
freeze a decision nobody made.

## Additional dependencies

None. The repository has no dependency manifest. This document selects no OpenAPI generator, schema validator,
TypeScript client library, WebSocket library, Markdown renderer, or test framework. FastAPI and Vue are not new
dependencies (OPS-1). When D1 selects the generator, D3 selects the renderer, or S5 chooses a WebSocket schema
tool, that change records each dependency here with an exact version and adds the pin once manifests exist. No
pin, lockfile, or suite result is claimed.

## Dependencies on other documents and open questions

| Document | What this document uses | What stays there |
| --- | --- | --- |
| ADR 0016 | The decisions listed under "Confirmed requirements" | Nothing open. Open items are in `docs/open-decisions.md` |
| `01-product-domain.md` | Confirmed actions, vocabulary, named errors, Q1 to Q16 | Username and naming rules, invitation format (Q7), DM reuse, edit authority, retention, Markdown subset details, account lifecycle |
| `02-authentication-and-sessions.md` | Registration, sign-in, sign-out, password change, session errors, bootstrap, rate limits, audit content | A1 to A15 and A18 to A24 |
| `03-roles-and-permissions.md` | The action matrix, current-state checks, denial rules, R5, R6 | Role catalogue, appointment and demotion interfaces (R2), overrides, private-channel details, role-removal edges, notice wording |
| `04-messaging-and-realtime.md` | Message lifecycle, events, ordering, replay, retention, deletion, delivery | M1 to M6 |
| Area 6 | Configuration keys, packaging, setup command, TLS and proxy, backup tooling, audit storage, proxy access logs | The contract names none of those keys |
| Area 7 | The frontend extension API v1 (EXT-2, EXT-3) | Manifest format, navigation contract, extension-point catalogue |
| Area 8 | Instance-qualified identifiers and cross-instance trust | Federation protocol and discovery |

The contract cannot be completed without answers to the questions below. The inventory can be reviewed and
accepted before they arrive, but implementation of each affected operation stays blocked as the inventory notes.

- From `02`:
  - A1: cookie and CSRF mechanics.
  - A3, A4, and A5: the registration request and response, and sign-in disclosure.
  - A8: limits and trusted-proxy settings.
  - A11: session-error disclosure.
  - A15: the password-change operation.
  - A18: audit storage and fields.
  - A19: which sessions an administrator may end.
  - A22: origin configuration.
  - A23: closure propagation and the expiry-only case.
- From `01`: the input questions Q2, Q3, Q5, Q7, Q9, Q12, Q13, Q14, and Q16.
- From `03` and `04`: R1 to R6 and M1 to M6.
- This document's S1 to S6.

## Testing

Hermeticity applies to every test:

- No external network access, no wall-clock sleeps, and no dependence on test order.
- HTTP tests use the application's in-process transport. WebSocket tests use the in-process client and an injected
  clock.
- Database cases use an isolated test database.
- Generated-code tests run in a temporary directory outside the repository.
- No test writes to a real user's configuration or data directory, calls a package registry, or starts a broker.
- Fixtures for accounts and administrators are test-only and decide no open question.

A test that depends on an unanswered question is marked **blocked by** that question. The rest are
**determinable**. Contract tests do not assert a method, relative path, or field name S1 to S6 have not settled.
They may assert the `/api/v1` prefix. Where a proposal is the subject, the test uses the proposed shape and changes
with the answer.

1. **T1 — The OpenAPI schema is generated deterministically and offline.** Given the backend and no database or
   network, when the artifact is generated twice from the same source, then the two documents are byte-identical.
   They contain every operation the inventory treats as exposed: not blocked, and not under "Actions with no
   first-release contract". A blocked operation, such as Register under A3/A4 or Sign in under A5, is omitted until
   it is unblocked. *Determinable* for determinism and the unblocked set (P16). The location is S4's.
2. **T2 — Every exposed operation with a confirmed success path has a stable identifier and documented responses.**
   Given the artifact, then each such operation has a unique, non-empty `operationId`, at least one success
   response, and the error envelope schema. No operation has an untyped response. A refusal-only case, such as
   last-channel deletion, is tested by its refusal. *Determinable* (P2, P10, P18).
3. **T3 — Generated TypeScript compiles from the schema artifact.** Given the artifact, when the D1 generator runs
   in a temporary directory, then the output type-checks against the frontend's settings and exports request and
   response types for each operation. *Determinable once D1 is chosen*. The location is S4's.
4. **T4 — CI rejects stale generated output.** Given a schema change and unchanged committed output, when the check
   runs, then it fails and names the differing files. With regenerated files, it passes. *Determinable once D1 is
   chosen* (API-1; P18).
5. **T5 — No hand-maintained duplicate request or response types exist.** Given the frontend source, then the only
   definitions of wire shapes are the generated output, plus domain and view types that do not mirror the schema.
   Until A3, A4, and A5 settle, the test asserts only that no hand-written registration or sign-in model exists.
   *Determinable* for the generated-output rule (API-1; P17).
6. **T6 — Every protected operation refuses an unauthenticated request and changes no state.** Given each
   session-requiring operation, when it is called with no cookie, an expired session, and a revoked session, then
   each is refused and no row, event, or membership changes. *Determinable* for the outcome (AUTH-2). *Blocked by
   A11* for the response shape and whether the causes are distinguishable.
7. **T7 — A session from one instance does not authenticate on another.** Given two isolated instances in one
   harness, when instance A's session is presented to B, then B treats the request as unauthenticated and returns
   nothing from A. *Determinable* (AUTH-2; ID-1; `02` P17).
8. **T8 — Authority-bearing request fields are rejected, not trusted.** Given a create-message request with
   `author`, `instance`, `role`, `created_at`, or `stream_sequence`, then it is refused with `validation_failed` and
   no message or event is written. The same request without them succeeds. *Determinable* (P5, P6).
9. **T9 — Unknown request fields are rejected.** Given a request with an undefined field, then it is refused with
   `validation_failed` and no state changes. An unknown response field from a newer backend does not break an older
   client's parsing. *Determinable* (P6).
10. **T10 — A denial changes no state and carries the confirmed identifier where one exists.** Given a non-member
    calling a server-scoped operation, then the response carries `NotAMember`. Given a non-administrator removing a
    member, then it carries `MemberRemovalForbidden`, or the generic category where R6 requires non-disclosure. In
    both cases, server, membership, channel, message, and event counts are unchanged. *Determinable* for the state
    rule; R6 for the disclosure shape.
11. **T11 — An unnamed denial does not invent a domain identifier.** Given denials of private-channel access,
    history access, appointment, and message modification, then each response carries a category and no
    `domain_error` that no spec names. *Determinable* (P10; `03` R6; `04` Errors).
12. **T12 — Error responses contain no secrets or internal detail.** Given a failed sign-in, a validation failure, a
    denial, and a forced internal failure, then no response or log contains the password, its hash, the session
    credential or its digest, a stack trace, or a database error string. The `request_id` correlates to the server
    log without exposing it. *Determinable* (`02` P2, P5, P35; AUTH-4; P10).
13. **T13 — A denial does not disclose resource existence beyond what R6 settles.** Given a server, channel,
    message, or conversation the account cannot see, then the status and body follow R6's rule, and that rule
    applies the same way whether or not the resource exists. *Blocked by R6.*
14. **T14 — State-changing requests require the synchronizer token A1's mechanics define.** Given a cookie session
    and a state-changing request without the token, then it is refused and no state changes. With the token, it
    succeeds. The cookie stays `HttpOnly` throughout. *Blocked by A1* for the name, carrier, and validation
    (AUTH-8).
15. **T15 — Rate-limit refusal follows A8 and counts a trusted-proxy-established source.** Setup: test-supplied
    registration and sign-in limits, and a configured trusted proxy. When each limit is exhausted, the response
    matches A8's refusal, the other domain still works, and the refused attempt creates no account or session. A
    forwarding header from the trusted proxy sets the counted source. The same header from an untrusted request does
    not change the key. *Blocked by A8* for the header, hop rule, configuration, values, and refusal. The
    source-attribution property is AUTH-14.
16. **T16 — An edit at and after the 24-hour boundary is refused without state change.** Given a message created at
    `t` and an injected clock: an edit at `t + 24h - 1s` succeeds, and a previous version and an event exist. Edits
    at `t + 24h` and `t + 24h + 1s` fail with `EditWindowExpired`. The body and versions are unchanged and no event
    is written. *Determinable* for the domain outcome (MSG-1); S2 for the status.
17. **T17 — Last-channel deletion is refused without state change.** Given a server with one channel, then deletion
    fails with `LastChannelDeletionForbidden` and the channel remains. Preventing two concurrent deletions from both
    succeeding is an implementation choice (DOC-2). *Determinable* (SRV-2).
18. **T18 — The last member administrator cannot leave, be removed, or be demoted through the contract.** Given a
    server whose only administrator is a current member: leaving, removal, and demotion each fail with
    `ServerRequiresAdministrator`, and the membership and position are unchanged. Given a second member
    administrator: demoting one succeeds. A non-member instance administrator does not count toward the invariant.
    *Determinable* (ADM-9, ADM-10, ADM-12). The concurrency mechanism is DOC-2's.
19. **T19 — Invitations are digest-stored and their errors are returned for the confirmed boundaries.** Given an
    invitation issued at `T` and an injected clock: the stored value is a digest that cannot be presented as a valid
    code. Acceptance at `T + 24h - 1s` creates the membership. At exactly `T + 24h`, `InvitationExpired` is returned
    and no membership is created. A reused invitation returns `InvitationAlreadyUsed`. *Determinable* for
    digest-at-rest and the boundaries (SRV-11, SRV-12). Q7 decides the format, digest algorithm, salting, and
    length.
20. **T20 — A private channel is not readable or sendable by an unadded member, and an administrator creator cannot
    be revoked.** Given a private channel with its creator, an added member, a server administrator, and an unadded
    member: the first three read and send successfully, and the unadded member is refused with no state change.
    Given a creator who counts as a server administrator, through the position or as a member instance
    administrator: revocation does not apply, and the creator keeps access. Given a creator who is not a server
    administrator: R4 and Q10 apply. *Determinable* for the confirmed set (SRV-5, SRV-7); R4 and Q10 for the
    status-loss edge.
21. **T21 — Direct-message content is limited to participants and the confirmed administrator read.** Given a
    conversation between A and B, and a third account C: A and B can read; C is refused. An instance administrator
    can read current contents. A server administrator who is not an instance administrator is refused previous
    versions. *Determinable* (DM-2; MSG-2). Q6 decides any further power.
22. **T22 — Previous versions are not returned through an ordinary message read.** Given an edited message: the
    non-administrator author's message read and list contain no previous version. A server administrator's history
    request returns the previous version. The author's history request is refused. *Determinable* (MSG-2).
23. **T23 — Deleted content is absent from every read path the contract exposes.** Given a message with versions
    that its author deletes, then the author, an ordinary member, a server administrator, and an instance
    administrator receive no body or version from the current, list, or history reads. No event payload carries the
    body (`04` P11). *Determinable* for the active store (MSG-4). The event payload and reapply are `04` M4's.
24. **T24 — No contract operation reads a backup or triggers a restore.** Given the artifact, then no operation
    exposes backup contents or a restore trigger. *Determinable* (P16; MSG-8; area 6).
25. **T25 — A restore does not expose deleted content before reapplication and fails closed.** Setup: a backup
    holding a message deleted after it was taken, and a protected ledger recording the deletion. Running the restore
    procedure: no API response exposes the message before the reapply or after it. The ledger is protected
    independently, so handling the restored database or its backups cannot write to it or discard it. The procedure
    establishes the ledger's integrity, its coverage, and the reapply's completion before exposure. An unavailable,
    incomplete, or unverifiable ledger stops the restore before exposure. Before exposure the procedure also
    enforces expired edit-history retention and invalidates every restored session and outstanding invitation, so
    every account signs in again. A password changed after the backup is not reported as restored, because MSG-9
    leaves its handling unresolved. *Blocked by M4* for the reapply procedure, verification, and evidence, and by
    Q16 for the retention configuration. The gate itself is MSG-7 to MSG-9.
26. **T26 — Pagination uses a cursor and meets S3's chosen duplicate/skip guarantee.** Given a list with a cursor
    and a concurrent insert or delete, then the next page is bounded and continued by an opaque cursor, not an
    offset. It meets the duplicate and skip behaviour S3 chooses. The test assumes no snapshot isolation,
    serializable reads, or guarantee S3 has not chosen. Message paging follows RT-2. *Determinable* for cursor
    paging (API-3). *Blocked by S3* for order, page size, and direction. The encoding is chosen under D2.
27. **T27 — Message pages follow the per-stream counter order.** Given a channel whose commit order differs from its
    insert-time values, then paging follows the per-stream counter. No page orders by a global sequence, identity
    value, timestamp, or event identifier. *Determinable* for the order rule (RT-2), with serialization chosen under
    D6. *Blocked by M1* for control-event ordering.
28. **T28 — An unauthenticated or bad-origin WebSocket handshake is refused before the upgrade.** Given no session,
    an invalid session, a revoked session, an unapproved origin, and a missing or `null` `Origin`, then for each no
    connection is established and no frame is exchanged. A valid session from an approved origin is accepted.
    *Determinable* for the outcome (WS-1, WS-4 to WS-6); S5 for reporting and `02` A22 for configuration.
29. **T29 — No session credential appears in the WebSocket URL and no ticket is required.** Given the cookie
    handshake, then the credential appears nowhere in the request line, query string, fragment, or access log, and
    no ticket is required. A handshake without the cookie is refused even when it presents a ticket-like value.
    *Determinable* (AUTH-5; WS-2).
30. **T30 — A first WebSocket message is never an authentication step.** Given a handshake with no credential, when
    the client tries to send a valid session value in its first frame, then the handshake was already refused, no
    connection exists, and no frame is processed. *Determinable* (WS-1).
31. **T31 — A subscription to an invisible stream delivers no events.** Given a private channel the account cannot
    see and a conversation it is not part of, when it subscribes, then it receives no event for either stream. A
    later event for that stream is refused at delivery, even if the subscription was accepted (RT-5). *Determinable*
    for the delivery outcome. R5, R6, and M5 decide the refusal shape and any further checkpoint.
32. **T32 — The event envelope carries the required fields and no secret.** Given a delivered message event, then it
    carries `event_id`, the stream identity and sequence, the type, the version, the occurred time, the actor where
    applicable, and the payload. It carries no password, credential, digest, or body (RT-4). *Determinable* for the
    shape (P26).
33. **T33 — Replay after a cursor is ordered and unavailable replay is refused.** Given retained events and a cursor
    within retention, then replay returns the later events in order. Given a cursor outside retention, then the
    client receives `ReplayUnavailable` and is directed to resync over HTTP. *Blocked by M2 and M3* for the
    identifier, trigger, and handoff (RT-3).
34. **T34 — A lost permission filters the affected resource without closing the connection.** Given an open
    connection whose account loses private-channel access or membership, when events for that resource and for an
    unrelated direct message are dispatched, then the first is not delivered, the second is, and the connection
    stays open (RT-6; WS-9). This is not a session revocation. R5 and M5 own any further rule. *Determinable*.
35. **T35 — HTTP and WebSocket versions move independently.** An HTTP contract change leaves `event_version` and the
    protocol version unchanged. An event schema change leaves the HTTP path and the error envelope unchanged.
    *Blocked by S5* for the protocol version and *by M2* for the event version. `/api/v1` is API-2.
36. **T36 — An additive backend change keeps an older generated client working.** Given a client generated from the
    `/api/v1` schema, and a backend that adds an optional response field and a new operation: every operation the
    older client calls succeeds, with the same paths and statuses. The unknown field is ignored, and the backend
    does not reject the client for a schema mismatch. A change that cannot be made additively is not deployed inside
    `/api/v1`. *Determinable* (API-2; P13, P14).
37. **T37 — An instance administrator has no general server-content operation.** Given the artifact and the
    inventory, then: no operation gives a non-member instance administrator server-channel content or a "read any
    server" route; a member instance administrator reaches content through membership (ADM-6); the DM read is scoped
    to one conversation; recovery grants no content (ADM-11). *Determinable* as a scope check. The recovery
    mechanism is *blocked by R2/R6*.
38. **T38 — Operator-only actions have no public contract operation.** Given the artifact, then none of these has a
    public HTTP operation: setup; in-product appointment or removal of an instance administrator; backup and
    restore; setting, resetting, or recovering a password; account deletion; reading or exporting authentication-log
    or audit records. The session-ending action is exposed and audited, and no operation pairs ending a session with
    a credential change. *Determinable* (AUTH-12, AUTH-13, ADM-8; A10, A19, Q15, M4, A18; area 6).
39. **T39 — Invitation acceptance is limited in a domain separate from registration and sign-in.** Setup:
    test-supplied separate limits for registration, sign-in, and acceptance, all counting a
    trusted-proxy-established source. Exhausting the acceptance limit refuses further attempts and creates no
    membership, while registration and sign-in still work. Exhausting the registration or sign-in limit leaves
    acceptance working. An untrusted forwarding header does not choose the source. *Determinable* for the structure
    and the attribution (AUTH-14). A8 and Q7 decide the values, header, hop rule, keying, and refusal.
40. **T40 — An invitation code never reaches a log Concord writes or an error body.** Setup: a successful
    acceptance, an expired invitation, a used invitation, and a rate-limited acceptance. The code appears nowhere in
    the responses, application log, captured access logs, error bodies, metric labels, or audit records. Acceptance
    carries the code in the request body. Where Q7 offers links, the invitation page and any redirect send no
    cross-origin `Referer` carrying the code, and the recorded request line, query string, and path omit it.
    *Determinable* for the bare-value and never-log outcomes (SRV-13). Q7 decides the link mechanism, and area 6 the
    proxy logs.
41. **T41 — Each audited administrator action writes a content-free, durable audit record.** The successful actions
    are: an instance administrator reading a conversation; an instance administrator and a server administrator
    reading previous versions; a server administrator deleting another member's message; and an instance
    administrator recovering a server. Each writes one record naming the actor, the resource, the action, and the
    time. No record holds content, a credential, a session value, or a digest. The record survives a process
    restart. A participant reading the conversation, or an author reading their own message, writes no administrator
    record. When the record write is forced to fail, the action fails and its state change is not committed.
    *Determinable* (AUD-1 to AUD-4). A18 decides storage, retention, readers, the field set, and refused attempts.
42. **T42 — Every exposed HTTP operation is under `/api/v1`.** Given the artifact, then every HTTP operation is
    under `/api/v1`, and none is unversioned. The WebSocket endpoint is recorded separately (S1, S5). *Determinable*
    (API-2).
43. **T43 — The handshake needs only the session cookie and rejects a ticket substitute.** Given an approved origin,
    then a valid cookie with no ticket is accepted, and a ticket-like value without the cookie is refused before the
    upgrade. *Determinable* (WS-1; WS-2).
44. **T44 — Revalidation remains the safety net for expiry and a missed revocation.** Given an open connection, an
    injected clock, and a suppressed revocation notification, when the clock passes 30 seconds, then the session is
    revalidated against current state and no further event is delivered under the ended session. *Determinable* for
    the revalidation (WS-8). A23 decides the expiry-only treatment and the enforcement mechanism.
45. **T45 — A signed-in account can change a known password, and the change ends its other sessions.** Given an
    account with two sessions that knows its password, when it changes the password from one session, then: the new
    password authenticates and the old one does not. The changing session stays valid. The other session is revoked,
    and its WebSocket closes immediately. Without a session, the change is refused and nothing changes. No
    self-service reset or recovery is exposed. *Blocked by A15* for the request shape, confirmation, audit,
    concurrent sessions, and errors. The outcome is AUTH-11.
46. **T46 — A revoked or ended session's WebSocket is closed promptly.** Given a connection that only receives, when
    its session is revoked or signed out and only the closure path runs, then every connection under that session
    closes without waiting for revalidation, a delivery, or a client message. Delivered content is not retracted.
    The direction of traffic does not matter. *Determinable* for the closure (WS-8). A23 decides propagation, the
    close code, and reporting.
47. **T47 — An instance administrator ends a session but cannot change the credential.** Given an account with two
    sessions: when an instance administrator ends one, that session is refused and the other keeps working. The
    password still authenticates unchanged. One audit record names the actor, the account, the action, and the time,
    with no session value or credential. No operation sets, resets, or recovers the password. A failed audit write
    fails the action, under T41's rule. *Blocked by A19* for which sessions and the interface, and *by A18* for
    audit details. The authority is AUTH-12.
48. **T48 — A rendered message body follows the restricted Markdown policy.** Given a body with raw HTML, `http`,
    `https`, and `mailto` links, a link with a disallowed scheme, and remote-image syntax, when the D3 renderer
    renders it, then the HTML appears as text, the three links are navigable, the disallowed link is inert text, and
    no remote image request is made. *Determinable* for the security outcome (MSG-10). M6 decides the syntax,
    display, and location.

## Acceptance criteria

- [ ] Every action whose authority areas 1 to 4 confirm appears exactly once in the inventory, with its actor,
  check, named errors, and gating questions. That includes the known-password change, demotion, and ending a
  session. Reset and recovery are absent, and every action without a confirmed contract is listed as deliberately
  absent.
- [ ] No endpoint, method, relative path, field, status, frame, generator command, or dependency version is
  presented as approved. Each is marked `P<n>`, `S<n>`, or `D<n>`.
- [ ] No confirmed action is described as a confirmed endpoint, and no domain identifier as a confirmed status
  code.
- [ ] Every HTTP operation sits under `/api/v1`, and changes are additive (API-2). Retirement and skew handling stay
  open (S1).
- [ ] The deployment matches OPS-2. Split-origin and CORS deployments are excluded.
- [ ] HTTP carries request and response. WebSocket carries subscriptions and events and is never an authentication
  step. The write assignment (P1) is marked as area 4's proposal.
- [ ] Generated TypeScript meets API-1, the generator follows D1, and the output details are S4's. No runtime schema
  match is required. OpenAPI does not model WebSocket frames.
- [ ] WebSocket frame types are separate from OpenAPI-generated types, with their own schema and version, if S4
  chooses to generate them.
- [ ] The handshake and connection lifecycle meet WS-1 to WS-9. A23 owns the close code, propagation, reporting,
  and the expiry-only case.
- [ ] The synchronizer token is a browser-held defence value, not a credential. Its mechanics are A1's, and the
  cookie stays `HttpOnly`.
- [ ] Every operation declares whether it is public or session-required. Every protected operation declares its
  instance scope, resource scope, and current-state authorization inputs.
- [ ] A denial changes no state, and an unnamed denial gets a category rather than an invented identifier.
- [ ] No error or log contains a password, hash, credential, digest, or stack trace. R6 is not silently answered.
- [ ] Private-channel content, DM content, and previous versions go only to their confirmed audiences (SRV-5,
  SRV-7, DM-2, MSG-2, ADM-6). There is no "read any server" operation.
- [ ] Invitations meet SRV-11 to SRV-13 and AUTH-14. The encoding is D4. The Q7 and A8 items stay open.
- [ ] The three rate-limit domains meet AUTH-14, with defaults chosen under D5. A8's items stay open.
- [ ] The audited actions meet AUD-1 to AUD-4 and DM-2. No audit-read operation exists. A18 and R6 items stay open.
- [ ] Deleted content is absent from every read path, and no operation reads a backup or triggers a restore. The
  restore gate is MSG-7 to MSG-9, and M4's items stay open.
- [ ] Delivery meets RT-3 to RT-6.
- [ ] Rendering meets MSG-10, with the renderer chosen under D3. M6's items stay open.
- [ ] Lists paginate by cursor (API-3), with the encoding chosen under D2. Message order follows RT-2, with
  serialization chosen under D6. S3's items stay open. Pagination tests assume no snapshot isolation.
- [ ] The extension floor is stated as EXT-2. No extension adds a backend operation (EXT-5).
- [ ] The recovery-identification and peer-resolution reads stay proposed and open, not approved endpoints or
  disclosure rules.
- [ ] S1 to S6 are recorded and classified under "Open questions", and D1 to D6 as delegated.
- [ ] The known-password change meets AUTH-11. A15's items stay open, and no reset or recovery path exists.
- [ ] Appointment and demotion meet ADM-9 and ADM-10. R2's items stay open.
- [ ] No instance-administrator lifecycle operation exists (ADM-8). Session ending meets AUTH-12. The A19 and A18
  items stay open.
- [ ] No dependency is added or pinned.
- [ ] The tests are specific and hermetic, and every blocked test names its blocker.

## Out of scope

- Registration and sign-in mechanics, and the remaining `02` items A1, A15, A20, A21, A22, and A23 (area 2).
- Invitation entropy, length, digest design, delivery, and link mechanism (`01` Q7).
- Audit storage, retention, readers, field set, and reader-facing surfaces, and the DM notice's wording (`02` A18;
  `03` R6; area 6 `O7`).
- The role catalogue, the appointment and demotion interfaces, overrides, private-channel details, role-removal
  edges, and the default for unmentioned actions (area 3; R1 to R6).
- Control-event ordering, event retention, the replay window, slow-consumer policy, the ledger's contents and
  procedure, and the remaining Markdown details (area 4; M1 to M6).
- Packaging, configuration keys, the setup and instance-administrator commands, proxy, TLS, CSP, health checks,
  and backup tooling (area 6; S6 records the dependency).
- Frontend extension points (area 7).
- Federation (area 8).
- File uploads, voice, video, horizontal scaling, runtime plugins, and GitLab SSO (ARCH-6, ARCH-7).
- Presence, typing indicators, read receipts, reactions, threads, mentions, search, notifications, and push.
- Account deactivation and deletion (`01` Q15).
- Server deletion, channel rename, and deletion of a channel other than the last (`01` Q5, Q9, Q10).
- Administrator edits of messages, other administrator server-message deletion, and DM deletion (`01` Q13).
- Backup contents and restore procedures (`04` M4).

## Open questions

Only the user resolves these. The prefix `S` keeps them distinct from the `Q`, `A`, `R`, and `M` questions in other
documents. This document stays `proposed` while any S question is unanswered.

Answered by ADR 0016: none of S1 to S6 is fully answered. The handshake presentation, `02` A16, is answered by
WS-2, and the items listed under "Delegated choices" are DOC-2's.

| # | Question | Blocks implementation? |
| --- | --- | --- |
| S1 | Version retirement, WebSocket versioning, and skew handling | No for v1; yes before retiring or breaking a version |
| S2 | Error transport: the envelope and status mapping | Yes, for every operation |
| S3 | Pagination and list-ordering details | Yes, for list operations |
| S4 | Generation workflow details | Yes, for generated frontend types |
| S5 | WebSocket protocol schema and refusal reporting | Yes, for the real-time contract |
| S6 | Deployment configuration | No for v1; yes before a deployment is documented as supported |

### Needs the user

- **S1a — Version deprecation and retirement.** How is an `/api/v1` contract version deprecated and retired once a
  later version exists: a support window, removal criteria, or "later work, undecided"?
- **S1c — Frontend/backend skew handling.** Beyond the additive rule, does a deployment detect or handle skew
  between the frontend and backend builds? The options are no detection (additive rule only), a diagnostic report,
  or refusal.
- **S5d — Handshake refusal disclosure.** Does a refused WebSocket handshake tell the client which cause applied:
  missing session, invalid or revoked session, unapproved origin, or malformed `Origin`? Or does it return one
  undifferentiated refusal? This interacts with `02` A11.
- **S6a — Loopback development mode.** Does a loopback development mode exist, without TLS or the single-origin
  proxy? If so, how is it gated so that it cannot run in production?
- **S6b — CSP.** Which Content-Security-Policy does the supported deployment set, and who sets it: the proxy or the
  backend?
- **S6c — Backend TLS termination.** May the backend also terminate TLS itself, or is the proxy the only TLS
  endpoint?

### Delegated to the implementer (DOC-2)

- D1 — the OpenAPI-to-TypeScript generator, its version, and its command. It must meet API-1.
- D2 — the cursor encoding and its opacity. A cursor marks a position, never an offset (API-3).
- D3 — the Markdown renderer or sanitizer and its version. It must meet MSG-10.
- D4 — the invitation code's encoding. It must meet SRV-12 and SRV-13.
- D5 — safe default rate-limit thresholds. They must meet AUTH-14.
- D6 — per-stream counter serialization. It must meet RT-2.

### Delegated by ADR 0017

Delegated under DOC-2 (ADR 0017). Each choice must meet the constraint stated with it and is recorded with the
implementation's pinned dependencies.

- **S1b — WebSocket endpoint versioning and protocol negotiation.** Whether the endpoint path is versioned, and how
  the protocol version is signalled: a `hello` frame, a subprotocol, a header, or `event_version` alone. It is
  constrained by P15 and API-2.
- **S2a — Error envelope field names and shape.** Constrained by P10: there is a category, an optional
  `domain_error`, and no secrets.
- **S2b — HTTP status mapping.** The status for each category and confirmed identifier: for example,
  `InvalidCredentials` and `InvitationExpired`, and malformed versus semantic validation failures. It is
  constrained by R6, A5, and A11 wherever they collapse responses.
- **S3a — Page-size default and cap, and whether they are configurable.** Bounded, never unlimited (P11).
- **S3b — Message-history paging direction.** Older-only, newer-only, or bidirectional, with a default, over the
  RT-2 order.
- **S3c — Order and tie-break for lists without a confirmed order.** Servers, members, and invitations. The order
  must be stable (P12).
- **S3d — Invalid or expired cursor response.** For a non-message list, and whether the event-resume position
  reuses the list cursor form. Refusal, never a silent restart (P12).
- **S4a — Types-only output or a client with request functions.** Within D1 and P19.
- **S4b — Locations of the schema artifact and the generated output, and how CI runs the drift check.** Within
  API-1, P16, and P18.
- **S4c — Whether the generated output records a schema version or hash.** It is for diagnosis only, never runtime
  rejection (P14).
- **S4d — Whether WebSocket frame types get their own generated schema and CI check.** Within P20.
- **S5a — WebSocket frame names and fields.** For `hello`, `subscribe`, `subscribed`, `event`, `error`,
  `resync_required`, and close. Constrained by P24 to P30.
- **S5b — Post-upgrade close codes and error frames.** For an authorization failure, a replay refusal, and backlog
  overflow. Constrained by the policies M2, M3, and M5 choose.
- **S5c — The wire form of the pre-upgrade handshake refusal.** A status, a body, or both. Constrained by P23. The
  question of disclosure is S5d.
- **S6d — Reverse-proxy product and configuration, and certificate management.** Within OPS-2.
- **S6e — Proxy timeouts and WebSocket keepalive.** Within OPS-2 and WS-8.
- **S6f — Health checks.** These expose no resource content, session material, or authority.

## Dev plan

Stages are provisional. Each stage waits for the questions it names. D1 to D6 are implementation choices, made and
recorded at the stage that needs them. Implementation starts only when the user asks (DOC-1), and this document
cannot become `active` until every open question is answered.

1. **Contract skeleton and schema generation.** Enumerate every confirmed operation from the inventory as an
   OpenAPI operation, with a stable `operationId`, explicit request and response models, the security scheme, and
   the error envelope. Emit the artifact deterministically, without a database or network. No business logic.
   Every path sits under `/api/v1`. The skeleton can start before S2; relative paths and error mapping wait for S2.
2. **Generated TypeScript pipeline.** Choose the generator under D1. Generate types and request functions into a
   committed output, and add the CI drift check that names differing files (API-1). Add the frontend import
   boundary. Add no runtime schema-hash or version rejection; any recorded version or hash is S4's. Add no
   hand-maintained duplicate types.
3. **Error and input conventions.** Implement the S2 envelope and status mapping, and P5 to P8, with A1's token
   mechanics. Map the confirmed identifiers and leave unnamed denials unnamed. Add the R6 non-disclosure
   substitution where its answer requires it.
4. **List and history reads.** Implement cursor pagination (API-3; the encoding under D2; the details under S3),
   stable ordering, and message history in RT-2 order (the serialization under D6; control events under M1). Add
   the refusal and resync rule for an unusable cursor. Keep message content out of list responses the
   authorization rule forbids. This stage waits for S3 and, for control events, M1.
5. **HTTP operations for confirmed actions.** Implement:
   - registration, sign-in, sign-out, and the current-account read;
   - the known-password change (A15; session effect per AUTH-11);
   - administrator session ending (AUTH-12; A19);
   - server and channel creation and reads, and invitations;
   - leaving and removal;
   - message send, edit, and delete, and DM reads and sends;
   - the confirmed administrator reads.

   Each operation calls the area 3 authorization decision and the area 4 write path, and each refusal changes no
   state. The gates are:

   | Operation | Waits for |
   | --- | --- |
   | Registration | A2, A3, A4, A7, Q2, Q3, and A8 |
   | Sign-in | A5, Q2, and A8 |
   | Password change | A15 |
   | Invitations | Q7, and A8's acceptance and trusted-proxy settings. Defaults are chosen under D5 |
   | Channel and server creation | Q5 and Q9 |
   | Message content | Q14 and M6. The renderer is chosen under D3 |
   | DM reuse | Q12 |
   | Audit storage and fields | A18. Each audited action writes its AUD-1 to AUD-4 record now |
   | Appointment and demotion interfaces | R2. The authority is ADM-10, bounded by ADM-9 |
   | Recovery mechanism | R2 and R6. It exposes no content access |

   Instance-administrator appointment and removal stay outside the contract (ADM-8). The recovery-identification
   and peer-resolution reads stay proposed and open. Tests T19, T39, T40, T41, T45, T47, and T48.
6. **WebSocket contract.** Implement:
   - the cookie handshake (WS-2) and the origin boundary A22 settles;
   - 30-second revalidation and immediate closure of a revoked session (WS-8), with A23's details;
   - the S5 frames;
   - delivery-time authorization (RT-5), with any subscription check never the only gate;
   - the body-free envelope;
   - replay and resync, duplicate handling, and the pre-upgrade refusal.

   A lost access filters only that resource (RT-6; WS-9). Keep the WebSocket free of writes under `04` P13; if M2
   chooses a write path, add it in a later stage with its own rules. R5 and M5 add live rules when they are
   answered.
7. **Privacy, deletion, and restore boundary.** Verify that:
   - private channels, DMs, history, and administrator reads expose only the confirmed audiences, and a non-member
     instance administrator has no server content;
   - each audited action writes its record durably and atomically with the action (AUD-3, AUD-4), and no
     operation reads or edits audit records;
   - deleted content is absent from every read path and event payload;
   - no operation reads a backup or triggers a restore;
   - the MSG-7 to MSG-9 restore gate holds, including retention enforcement (Q16's configuration) and session and
     invitation invalidation.

   This stage cannot be completed as a deletion guarantee until M4 is answered.
8. **Versioning and deployment compatibility.** Apply S1 to retirement and skew handling, and document the
   compatibility promise. Add no runtime schema rejection. Keep the committed output and the drift check, with any
   recorded version or hash per S4. Apply S6's deployment configuration. Add the additive-change compatibility test
   and the rule that a non-additive change needs a new contract version.
9. **Acceptance.** Run the contract tests across every exposed operation, and mark the blocked tests with their
   questions. Confirm that no operation exists for an open or deferred action, and review the final contract
   against the inventory. This pass authorizes no implementation.
