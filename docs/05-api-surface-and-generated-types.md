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
- **Question**: marked `S<n>`, listed under "Open questions". ADR 0020 answers or defers every one that needed
  the user; the rest are delegated.
- **Delegated**: marked `D<n>`. It is the implementer's choice under DOC-2.

`Q<n>`, `A<n>`, `R<n>`, `M<n>`, and `O<n>` are the question IDs of `01`, `02`, `03`, `04`, and `06`. An answer is
cited as "ADR 0020 A6a".

Three distinctions run through the whole document:

- A confirmed **action** is not a confirmed **endpoint**. The call shapes in the inventory are illustrative.
- A confirmed **domain error identifier** is not a confirmed **HTTP status code**. The transport mapping is `S2`
  (delegated).
- **Generated TypeScript types** describe the HTTP schema only. They are not the WebSocket protocol, and they are
  not an authorization check.

## Confirmed requirements

Governing decisions: ARCH-1 to ARCH-4, ID-1 to ID-3, AUTH-1 to AUTH-16, WS-1 to WS-9, ADM-1 to ADM-14, SRV-1 to
SRV-13, MSG-1 to MSG-12, DM-1, DM-2, RT-1 to RT-8, AUD-1 to AUD-5, API-1 to API-3, OPS-1 to OPS-3, EXT-1 to EXT-5,
DOC-1 to DOC-3, and the ADR 0020 answers cited below. The subsections below name the IDs each part of the contract
leans on, and record what this area adds.

### Transport, schema, and packaging

- Governing decisions: ARCH-2 (single process), ARCH-3 (PostgreSQL plus the ledger exception), ARCH-4 (HTTP plus
  WebSocket), RT-1 (transactional event log), API-1 (generated, committed TypeScript), API-2 (`/api/v1`, additive
  only), API-3 (cursor pagination), OPS-1 (separate packages), and OPS-2 (single-origin TLS proxy).
- Because the packages are separate, a deployment may run frontend and backend builds that were not produced
  together. Additive compatibility makes that safe within one contract version, and only within it.
- Frontend and backend of one release are deployed together. The backend reports its release version, and the
  frontend shows a "please reload" banner when the two differ; nothing is refused (ADR 0020 O8d, S1c).
- The proxy is the only TLS endpoint (ADR 0020 O3g), serves the Concord CSP (O3e), and meets a published proxy
  contract with an nginx sample (O3a). A loopback-only development mode exists behind an explicit setting (O3d).
- Delegated: the output location, any recorded schema version or hash, and a WebSocket frame schema (S4); list
  order, page size, and invalid-cursor handling (S3). Version retirement (S1a) is deferred. The generator is D1
  and the cursor encoding is D2.

### Authentication and the WebSocket handshake

- Governing decisions: AUTH-2 to AUTH-14 (sessions, cookie, CSRF, passwords, setup, rate limits) and WS-1 to WS-9
  (handshake, origin, revalidation, and closure).
- Answered in ADR 0020:
  - A1b: the cookie is persistent, expiring at the 30-day absolute deadline. A1d: the CSRF token mechanics (P8).
  - A5, A11, S5d: one generic sign-in refusal; missing, expired, and revoked sessions are indistinguishable; one
    undifferentiated handshake refusal.
  - A6a–c: at most 10 sessions per account (the 11th sign-in revokes the oldest); an account lists and ends its
    own sessions; sign-out ends only the current one.
  - A8b–d: windows, keying, and `X-Forwarded-For` trust (see "Configuration").
  - A15a–e: the password change re-enters the current password, is serialized per account, and is audited.
  - A22a–c: origin schemes and normalized exact comparison; invalid configuration stops startup.
  - A23a: an expiry-only session's WebSocket closes within 30 seconds with the revoked-session close code.
- Delegated (ADR 0017): the cookie name suffix (A1a), the token's header name (A1c), and the close code (A23c).

### Authorization

- Governing decisions: ID-1 (instance scoping), ADM-1 to ADM-13, SRV-5 to SRV-8, and RT-5 to RT-7. The enforcement
  detail for instance scoping is proposed in `02` P17.
- Authorization reads the actor's current membership, ladder position, and administrator status. A removed,
  demoted, or revoked account fails a check its former state would have passed (`03`, "Current state and
  denial").
- The backend decides every denial. Showing or hiding a control in the frontend decides nothing, and a direct
  request is refused by the same rule. A denied action changes no state (`01` journey 8; `03`).
- A WebSocket connection adds no authority of its own (`03`, "Authorization model"; RT-5).
- The contract exposes no in-product appointment or removal of instance administrators (ADM-8; ADR 0020 A10d).
- Answered in ADR 0020:
  - R2a, R2b, R2f: appointment and demotion take effect immediately with no acceptance step, after the acting
    administrator confirms in the interface; appointing a non-member is refused with `NotAMember`; both are
    audited.
  - R1a, R6b: Administrator holds the ADM-4 powers plus renaming and deleting the server and any channel and
    managing agents; instance administrators have no powers beyond the confirmed ones.
  - R2c (ADM-14): recovery lists members and grants Administrator to one, or makes the actor member and
    Administrator of a server with no members.
  - R4d: a creator who loses administrator status keeps creator management while access stands, and becomes
    subject to the revoke power.
  - R6h: a caller who cannot see a resource gets `not_found`; `forbidden` only when the resource is visible.

### Invitation secrecy

- Governing decisions: SRV-10 to SRV-13 and AUTH-14 (a separate acceptance domain).
- Where an illustrative shape below carries an invitation code, it carries it in a request body, never in a path,
  query string, or other logged location.
- Answered in ADR 0020 (encoding is D4):
  - Q7b, Q7c: 128 bits of CSPRNG entropy; stored as an unsalted SHA-256 digest, looked up by digest.
  - Q7d: a link carries the code in the URL fragment, never the path or query; the code can also be copied as a
    bare value; no other delivery channel exists.
  - Q7e: the issuer or any server administrator may revoke; invitations are never targeted.
  - Q7f, Q7j: a refused acceptance does not consume the code; of two racing acceptances the first commit wins; an
    existing member is refused with `AlreadyMember`.
  - Q7i: issuance is limited to 20 per account per hour, its own domain.
- Acceptance is limited by client source and by account over 15 minutes (ADR 0020 A8b), with thresholds under D5.
  Proxy access logging is allowed because the code never reaches a server in the fragment (ADR 0020 O7i).

### Administrator access, audit, and disclosure

- Governing decisions: AUD-1 to AUD-4, DM-2, AUTH-12, and ADM-11.
- Instance administrators read audit records through a read-only, paginated operation; reading is not audited
  (ADR 0020 A18d). No operation edits, deletes, or exports audit records.
- Answered in ADR 0020: A18a (the audited set), A18c (1-year retention, at least 90 days), A18e (fields: identifier,
  time, actor or "operator", action, target type and identifier, server where applicable, outcome; refused attempts
  recorded as "denied").
- The DM notice "Instance administrators can read direct messages. Each access is recorded." sits in every
  conversation header and must be acknowledged before the account's first DM send (ADR 0020 R6e).

### Messages, privacy, and deletion

- Governing decisions: MSG-1 to MSG-10, DM-1, DM-2, RT-2 to RT-4, SRV-4, SRV-5, and SRV-9.
- An edit at or after the 24-hour boundary is refused with the domain error `EditWindowExpired` (`01`).
- Answered in ADR 0020:
  - M1a: control events (membership, role, private channel) travel on a per-server control stream and personal
    events on a per-account stream, with no order against message events. Serialization is D6.
  - M2a, M2c, M3a: the client holds the cursor; queue overflow closes with a "resync required" close code; event
    rows are kept 7 days.
  - M4a–M4i (MSG-12): tombstones, the ledger, verification, and the restore order.
  - M6a–g, Q14g: the CommonMark subset, image syntax as an alt-text link, frontend rendering, source-text storage,
    a 4,000-code-point body limit, and no threads, reactions, or user mentions. The renderer is D3.
  - Q12a–c: one reused conversation per pair, self-messaging allowed, private per-account read positions.
  - Q13c–e, M5d: no administrator edit, no administrator DM deletion, a content-free "Message deleted"
    placeholder, and no live DM events for instance administrators.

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

This area's questions are S1 to S6; ADR 0020 answers or defers those that needed the user, and the rest are
delegated.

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
| **Deletion ledger** | The external, independently protected record a restore reapplies (MSG-7, MSG-8, MSG-12). ADR 0020 M4b–M4d fixes its format, contents, and procedure; area 4 specifies them. |

## Contract boundaries

### HTTP carries request and response

Every operation in the inventory is an HTTP operation unless it is a real-time subscription or delivery (ARCH-4).

**P1 — HTTP writes and reads; WebSockets deliver events.** This document follows area 4's P13: message sends,
edits, and deletes are HTTP requests, and the WebSocket carries committed server-to-client events. It is not a
second write path. Decided by ADR 0020 M2f: writes go over HTTP only.

### WebSockets carry real-time chat updates

The WebSocket surface is for subscriptions, replay, and server-to-client events. Its handshake, origin check,
revalidation, and closure rules are WS-1 to WS-9. Because the cookie is `SameSite=Lax`, a browser does not attach
it to a cross-site handshake, so that handshake also lacks a credential. The origin check stays the authoritative
gate (WS-7).

A session that only expired is closed by the revalidation that detects it, within 30 seconds, with the same close
code as a revoked session (ADR 0020 A23a). The close code value, its reason text, and propagation are delegated
(A23b, A23c). Approved origins use `https` (plain `http` only for loopback in development mode), are normalized
(lowercased scheme and host, IDNA A-labels, default port dropped) and compared exactly, and an invalid configuration
stops startup (ADR 0020 A22a–c). The keys and malformed-origin reporting are delegated (A22d).

### Neither carries operator or out-of-band actions

None of these is a user-facing contract operation:

- deployment setup, `concord setup` (AUTH-13; ADR 0020 A10a–c);
- appointment to and removal from instance-administrator authority, `concord admin grant` and `revoke` (ADM-8;
  ADR 0020 A10d);
- the operator password reset, `concord account reset-password` (ADR 0020 A9a);
- account deactivation and reactivation by an operator (ADR 0020 Q15a);
- backup, restore, and ledger pruning, `concord restore` and `concord ledger prune` (MSG-8; ADR 0020 M4b, M4d);
- direct database access;
- setting, resetting, or recovering another account's password in the product (AUTH-12).

No endpoint reads a backup or triggers a restore, and the contract exposes no public setup endpoint. An instance
administrator ending another account's session, and an account deleting itself (ADR 0020 Q15a), are in-product
actions and are inventoried below.

### The boundary is not a security boundary by itself

None of these grants an action: a generated client that contains an operation, a TypeScript type with an
administrative field, or a frontend control that offers the action. The backend refuses a direct request by the
same server-side rule (`03`, "Current state and denial").

The backend exposes no extension surface that could add an operation, route, permission, role, or event type
(EXT-5). The frontend extension API v1 has the floor EXT-2 sets, and an extension cannot bypass the protections in
EXT-3. Extensions make requests only through the host request service, with the user's authority (ADR 0020 E8a,
E6d). The manifest format and the navigation point's contract are area 7's.

## Confirmed action inventory

The tables list actions whose authority areas 1 to 4 confirm. The **Proposed call shape** column is illustrative,
under `P2`, and is not an approved endpoint. No row is blocked: ADR 0020 answered the questions that gated them.
A row marked **supporting** is a proposed convenience read: it adds no authority beyond the confirmed read it
supports. A row marked **ADR 0020** is a proposed operation that an ADR 0020 answer implies; its authority is the
cited answer, and its call shape is illustrative like every other. The subscribe and replay rows are transport for
confirmed read visibility, not separate permissions. No user action is invented for frontend convenience.

Columns:

- **Action**: the semantic operation.
- **Actor and check**: who may perform it and what the backend evaluates.
- **Proposed call shape**: an illustrative HTTP method and resource, or a WebSocket subscription. It is not
  approved.
- **Confirmed refusals**: the domain identifiers areas 1 to 4 already name.
- **Decided by**: the answers that shape the operation, and any delegated detail.

### Session, registration, and identity

| Action | Actor and check | Proposed call shape | Confirmed refusals | Decided by |
| --- | --- | --- | --- | --- |
| Register | A visitor, only after setup completes, with an `Origin` that exactly matches the approved origin. Takes a username, a password, and an optional display name, and nothing else; signs the new account in. Creates no membership (AUTH-13). | `POST /…/registrations` | `UsernameAlreadyTaken`; `UsernameInvalid`; `UsernameReserved`; `DisplayNameInvalid`; `PasswordTooShort`, `PasswordTooLong`, `PasswordTooCommon`; `OriginNotApproved` | ADR 0020 A2a–c, A3, A4, A7a–d, Q2a–c, Q3b, A1d |
| Sign in | A visitor with a local username and password, with an exactly matching `Origin`. Creates a server-side session; an 11th concurrent session revokes the oldest. A locked or deactivated account is refused the same way. | `POST /…/sessions` | `InvalidCredentials`, one generic refusal for every cause; `OriginNotApproved` | ADR 0020 A5, A6a, A8b, A1d, M4i, Q15a |
| Sign out | A session holder. Ends only the current session; a repeat is harmless (`02` P14). | `DELETE /…/session` | None named | ADR 0020 A6c, A21b |
| List one's own sessions | **ADR 0020.** A session holder. Returns creation time, last use, and a coarse client description for each of the account's sessions; never a credential or digest. | `GET /…/account/sessions` | None named | ADR 0020 A6b |
| End one of one's own sessions | **ADR 0020.** A session holder, for a session of the same account. This is "sign out everywhere else" (A6c). The ended session's WebSocket closes (WS-8). | `DELETE /…/account/sessions/{session}` | None named | ADR 0020 A6b, A6c |
| End another account's sessions | An instance administrator, after a confirmation step in the administration page. Ends one session or all of the account's sessions, including another instance administrator's. Audited without any session value, and never touches the password (AUTH-12). | `DELETE /…/accounts/{account}/sessions[/{session}]` (illustrative) | None named; refusal identifier delegated (A19d) | ADR 0020 A19a–c, A18e |
| List another account's sessions | **Supporting, ADR 0020.** An instance administrator, to choose the session A19a ends. Same fields as the own-session list. | `GET /…/accounts/{account}/sessions` (illustrative) | None named | ADR 0020 A19a |
| Change a known password | A signed-in account (including one holding an A9a one-time password, whose other requests get `PasswordChangeRequired` until the change commits) that re-enters its current password. Carries the synchronizer token. Ends the account's other sessions and keeps the current one (AUTH-11); rotates the CSRF token; counts as authenticated use; serialized per account; audited. Also completes the change A9a requires at the next sign-in. | `POST /…/account/password` (illustrative) | `CurrentPasswordIncorrect`; `PasswordTooShort`, `PasswordTooLong`, `PasswordTooCommon` | ADR 0020 A15a–e, A7d, A1d, A9a; HTTP shape delegated (A15f) |
| Delete one's own account | **ADR 0020.** A session holder that re-enters its password. Refused while the account is the sole member administrator of any server (ADM-9). Ends memberships, keeps messages attributed to "Deleted account", leaves DMs to the other participant, removes sessions and credentials, and clears the display name; the username is never reused. | `DELETE /…/account` (illustrative) | `ServerRequiresAdministrator`; `CurrentPasswordIncorrect` (proposed reuse from `02`) | ADR 0020 Q15a–c |
| Acknowledge the DM-access notice | **ADR 0020.** A session holder. Records that the account acknowledged "Instance administrators can read direct messages. Each access is recorded." Required before the account's first DM send. | `POST /…/account/notice-acknowledgements` (illustrative) | None named | ADR 0020 R6e |
| Read the current account | **Supporting.** A session holder. Returns the account the session names, the session's CSRF token in the body (A1d), and whether the DM-access notice is acknowledged. | `GET /…/session` | One unauthenticated refusal for a missing, expired, or revoked session | ADR 0020 A1d, A11, Q3, R6e |
| Read the instance's public setup state | **Supporting.** A visitor. Reports whether registration is open, and may carry the instance display name (Q1b). | `GET /…/instance` | None named | ADR 0020 A10c, A2c, Q1a, Q1b |
| Read the backend release version | **Supporting, ADR 0020.** Any caller. The frontend compares it with its own and shows a "please reload" banner on a difference; nothing is refused. Health endpoints never carry it (O7b). | Carrier delegated: a field of the instance read or the `hello` frame | None | ADR 0020 O8d, S1c |

The frontend needs the current-account read before it can render. That read creates no authority and returns no
session material other than the CSRF token, which is not a credential. The setup-state read is not the setup
action: it only reports whether setup has completed. Registration and sign-in carry no CSRF token because no session
exists yet; the exact `Origin` match protects them (ADR 0020 A1d). The password identifiers name the failed rule
(ADR 0020 A7d); they and `CurrentPasswordIncorrect`, `PasswordChangeRequired`, and `OriginNotApproved` are `02`'s.
The username and display-name identifiers are `01`'s (ADR 0020 Q2b, Q3b).

### Servers, channels, and members

| Action | Actor and check | Proposed call shape | Confirmed refusals | Decided by |
| --- | --- | --- | --- | --- |
| Create a server | An instance administrator on the resource's instance (ADM-7, SRV-1, SRV-2). Requires a name of 1–100 code points, not unique, and the first channel's name (suggested `general`; non-private). Unlimited. | `POST /…/servers` | `ServerCreationForbidden` | ADR 0020 Q5a, Q5b, Q9a, Q9b; `01` T16 |
| List servers the account can see | **Supporting.** A current member. Returns the account's servers; a non-member instance administrator sees none. | `GET /…/servers` | None named | ADR 0020 R6b |
| Read a server and its roster | **Supporting for the roster.** A current member. The roster shows each display name with its `@username`. A non-member instance administrator is refused. | `GET /…/servers/{server}` | `NotFound` for a non-member | ADR 0020 Q3c, R6h |
| Rename a server | **ADR 0020.** A server administrator. | `PATCH /…/servers/{server}` | Not named | ADR 0020 Q5c, R1a |
| Delete a server | **ADR 0020.** A server administrator, after typing the server's name to confirm in the interface. Deletes every message under MSG-4, records the deletion in the ledger, and is audited. | `DELETE /…/servers/{server}` | Not named | ADR 0020 Q5c, M4b, A18a |
| Create a channel, private or non-private | Any current member (SRV-3). Name of 1–80 characters from `a–z`, `0–9`, `-`, `_`, unique in the server ignoring case. Privacy is fixed at creation. A non-member instance administrator is refused. | `POST /…/servers/{server}/channels` | `NotFound` for a non-member | ADR 0020 Q9a, R4i |
| List a server's channels | **Supporting.** A current member. Returns the channels the account can see, alphabetically. | `GET /…/servers/{server}/channels` | `NotFound` for a non-member | ADR 0020 Q9a |
| Read a non-private channel | Any current member (SRV-4). A non-member instance administrator is refused. | `GET /…/channels/{channel}` | `NotFound` for a non-member | ADR 0020 R6h |
| Read a private channel | The audience in SRV-5, including a member instance administrator. SRV-7 limits revocation. A newly added member sees the full current history. | `GET /…/channels/{channel}` | Not named; `not_found` for a caller outside the audience | ADR 0020 R4f, R6h |
| Rename or delete a channel | **ADR 0020.** A server administrator, or the creator while the creator has access. Deleting the last channel is refused (SRV-2). Deletion is audited. | `PATCH`/`DELETE /…/channels/{channel}` | `LastChannelDeletionForbidden` | ADR 0020 Q9c, R4g, R6o |
| Manage private-channel access (add or remove a member) | Per SRV-6: the creator while it has access, or a server administrator. An added member cannot manage access. A non-member instance administrator cannot. Audited. | `POST`/`DELETE /…/channels/{channel}/access/{account}` | Not named | ADR 0020 R4b, R4e, R6o |
| Revoke or restore the creator's access | A server administrator, subject to SRV-7. A creator who lost administrator status becomes subject to revocation from that moment. Revocation leaves the creator's messages in place. Audited. | `POST`/`DELETE /…/channels/{channel}/creator-access` | Not named | ADR 0020 R4d, R4j, R6o |
| Leave a server | The member themselves. Refused under ADM-9. Clears any private-channel grant at once. | `DELETE /…/servers/{server}/membership` | `ServerRequiresAdministrator` | ADR 0020 R4e; concurrency delegated (DOC-2) |
| Remove a member | A server administrator, with no reason required (ADM-12), and not themselves (they leave instead). Refused under ADM-9. Clears grants at once. Audited. | `DELETE /…/servers/{server}/members/{account}` | `MemberRemovalForbidden` (also for self-removal); `ServerRequiresAdministrator` | ADR 0020 R6f, R4e, R4h, R6o |
| Appoint a server administrator | Any server administrator (ADM-10), after confirming in the interface. Takes effect immediately with no acceptance step. Audited. | `POST /…/servers/{server}/administrators` | `NotAMember` for a non-member target | ADR 0020 R2a, R2f |
| Demote a server administrator to Member | Any server administrator (ADM-10), including self-demotion and demotion of the creator, after confirming. The target learns through the membership event. Demoting a member instance administrator changes no authority. Refused under ADM-9. Audited. | `DELETE /…/servers/{server}/administrators/{account}` (illustrative) | `ServerRequiresAdministrator` | ADR 0020 R2b, R2d, R2f, R6g |
| List members for recovery | **ADR 0020.** An instance administrator, member or not. Returns the server's current members by display name and username only, with no content. | `GET /…/servers/{server}/recovery/members` (illustrative) | Not named | ADR 0020 R2c |
| Recover a server with no administrators | An instance administrator, member or not (ADM-11, ADM-14). Grants Administrator to one picked current member; on a server with no members, the actor may make themselves its member and Administrator, the only case recovery confers membership. Leaves only the new position and the audit record. | `POST /…/servers/{server}/recovery` | Not named | ADR 0020 R2c, R2g, A18a |
| Identify a server that needs recovery | **ADR 0020 R2c.** An instance administrator. Lists the servers with no member administrator, by name and identifier only, without granting membership, channel, message, or history access. | `GET /…/servers/needing-recovery` (illustrative) | None named | ADR 0020 R2c covers the member list only |

ADM-9 refusals apply wherever an operation would leave no member administrator. How concurrent attempts are kept
from both succeeding is an implementation choice within the invariant. There is no role change other than
appointment, demotion, and recovery (ADR 0020 R2e, R2g), and the ladder cannot be edited (R1d).

ADR 0020 R2c fixes what recovery shows once a server is named, but not how a non-member instance administrator
learns which server needs it. The "Identify" row stays a proposed convenience read, and the recovery power must not
be read as approving a directory of servers.

### Invitations and membership entry

| Action | Actor and check | Proposed call shape | Confirmed refusals | Decided by |
| --- | --- | --- | --- | --- |
| Issue an invitation | Any current server member (SRV-10), at most 20 per account per hour. A non-member instance administrator is refused. Returns the code once, as a bare value and as a link carrying it in the URL fragment. | `POST /…/servers/{server}/invitations` | `NotFound` for a non-member; `rate_limited` | ADR 0020 Q7a, Q7b, Q7d, Q7i; encoding is D4 |
| Revoke an invitation | **ADR 0020.** The issuer, or any server administrator. | `DELETE /…/invitations/{invitation}` (illustrative) | Not named | ADR 0020 Q7e |
| Accept an invitation | Any authenticated account holding a valid, unused, unrevoked code, looked up by its SHA-256 digest (SRV-11, SRV-12). Limited by source and by account over 15 minutes (AUTH-14). A refusal does not consume the code; of two racing acceptances, the first commit wins. | `POST /…/invitation-acceptances`, with the code in the request body (illustrative) | `InvitationExpired`; `InvitationAlreadyUsed`; `AlreadyMember`; `rate_limited` | ADR 0020 Q7c, Q7f, Q7j, A8b; thresholds D5; identifiers for other refusals delegated (Q7l) |
| Rejoin after leaving or removal | A new valid invitation. The account starts at Member (SRV-9), with no earlier grant or creator entitlement. | Same as acceptance | Invitation errors | ADR 0020 R4e |

The frontend reads the code from the link's fragment and sends it in the acceptance body; the fragment never reaches
a server or `Referer`, and a path or query string is exactly what a proxy logs (SRV-13; ADR 0020 Q7d). An
invitation response never returns the code again after issuance, because only the digest is stored.

### Messages, history, and direct messages

| Action | Actor and check | Proposed call shape | Confirmed refusals | Decided by |
| --- | --- | --- | --- | --- |
| Read current channel messages | Whoever can see the channel. A deleted message appears as a content-free "Message deleted" placeholder with author and time, from its tombstone. | `GET /…/channels/{channel}/messages` | Not named | ADR 0020 Q13e, M4a |
| Send a channel message | Whoever can see the channel. Authorized before any write or event (RT-7). The body is Markdown source text of at most 4,000 code points. | `POST /…/channels/{channel}/messages` | `validation_failed` over the limit | ADR 0020 M2f, M6e–g |
| Edit one's own message | The author, before 24 hours (MSG-1). An edit that loses a race to a delete gets `not_found`. No administrator may edit another account's message. | `PATCH /…/messages/{message}` | `EditWindowExpired` | ADR 0020 Q13c, M4e; transport delegated (Q13a) |
| Delete one's own message | The author. No time limit is stated. | `DELETE /…/messages/{message}` | None named | ADR 0020 M4a, M4e |
| Delete another member's server message | A server administrator, including a member instance administrator (MSG-6). A non-member instance administrator is refused. Audited. | `DELETE /…/messages/{message}` | Not named | ADR 0020 R6m |
| View previous versions of a server message | A server administrator, including a member instance administrator (MSG-2). Audited. | `GET /…/messages/{message}/versions` | Not named | ADR 0020 Q16b |
| Start or read a 1:1 conversation | Any registered account (DM-1). Each pair has exactly one conversation, which a repeat start returns; an account may message itself. | `POST /…/conversations`; `GET /…/conversations/{conversation}` | Not named | ADR 0020 Q12a, Q12b |
| Resolve a peer account for a direct message | **Supporting, proposed; not an approved endpoint.** Any registered account. Returns the display name and `@username`, no conversation content, and no authority. | `GET /…/accounts/{account}` (illustrative) | None named | ADR 0020 Q2a, Q3c |
| Read current direct-message contents | A participant. | `GET /…/conversations/{conversation}/messages` | Not named | DM-1 |
| View a DM as an instance administrator | **ADR 0020.** An instance administrator, who names the two accounts; there is no listing or search of conversations. Read over HTTP only. Each view is audited. | `GET /…/admin/direct-messages?accounts={a},{b}` (illustrative; account references, never content or secrets) | Not named | ADR 0020 R6b, M5d; DM-2 |
| Send a direct message | A participant who has acknowledged the DM-access notice. | `POST /…/conversations/{conversation}/messages` | Category only before acknowledgement (no identifier is named) | ADR 0020 R6e, M6g |
| Read or set one's own read position | **ADR 0020.** The account itself, for a channel it can see or a conversation it takes part in. Never returned to another account; there are no read receipts. | `GET`/`PUT /…/channels/{channel}/read-position`; `…/conversations/{conversation}/read-position` | Not named | ADR 0020 Q12c |
| View previous versions of a direct message | An instance administrator only (MSG-2). Audited. | `GET /…/direct-messages/{message}/versions` | Not named | ADR 0020 Q16b |
| Subscribe to channel, server-control, or account events | Whoever can see the stream. Checked at subscribe and reconnect, and each event is authorized at delivery (RT-5). | WebSocket subscribe | `stream_ended` on lost access | ADR 0020 M1a, M5a, M5c |
| Subscribe to conversation events | A participant only; instance administrators receive no live DM events. | WebSocket subscribe | Not named | ADR 0020 M5d |
| Replay from a cursor | Whoever may see the stream. The client holds the cursor; it must be within the 7-day event retention, otherwise the client resyncs over HTTP (RT-3). | WebSocket replay, or subscribe with a cursor | `ReplayUnavailable` (name delegated, M2e) | ADR 0020 M2a, M3a |

`EditWindowExpired` is a confirmed domain error. Its status and body are S2's (delegated). A refused send, edit, or
delete changes no state and writes no event (`04`, "Errors"). Event payloads carry no body (RT-4), so a client
fetches missed content over HTTP.

These pairs share one proposed operation, with different authorization rather than two routes:

- deleting one's own message, and an administrator deleting another member's server message;
- reading a channel as a member, and reading it as an administrator.

An audited action's record is not part of the HTTP or WebSocket response (AUD-1, AUD-2). The DM-access notice's
wording and placement are a product surface (ADR 0020 R6e); the contract carries only its acknowledgement.

### Administration

| Action | Actor and check | Proposed call shape | Confirmed refusals | Decided by |
| --- | --- | --- | --- | --- |
| Read audit records | **ADR 0020.** An instance administrator, read-only, paginated by cursor. Reading is not itself audited. Records carry the A18e fields and never content, credentials, or session values. | `GET /…/admin/audit-records` (illustrative) | Not named | ADR 0020 A18d, A18e |

The confirmed instance-administrator powers in this inventory are:

- creating a server;
- the DM view by naming two accounts, and DM previous versions;
- listing and ending another account's sessions;
- server-administrator status where the administrator is a member;
- recovery, including the recovery member list;
- reading audit records.

Instance administrators have no other power (ADR 0020 R6b). The contract must not expose a general "read any
server" operation, any listing or search of conversations, any in-product appointment or removal of instance
administrators, or any password set, reset, or recovery.

Starting a direct-message conversation is confirmed, but how an account names its peer is not fixed beyond the
case-insensitive username (ADR 0020 Q2a). The contract must not expose or imply an account directory, a username
search, or a conversation listing for administrators. A participant lists only its own conversations, with the
other participant and the last activity, and nothing beyond its own visibility (ADR 0020 Q12a).

## Actions with no first-release contract

These actions are absent from the contract on purpose. An implementation must not add one because a screen would
find it convenient.

| Action | Why it has no contract | Source |
| --- | --- | --- |
| Edit the role ladder, names, or permissions | The ladder is fixed in the first release | ADR 0020 R1d |
| Override a permission | No overrides exist | ADR 0020 R3a |
| Change a position other than by appointment, demotion, or recovery, or remove a position | No such route exists | ADR 0020 R2e, R2g; ADM-10 |
| Switch a channel between private and non-private | Not allowed in the first release | ADR 0020 R4i |
| Appoint or remove an instance administrator in-product | Operator command only | ADM-8; ADR 0020 A10d |
| Edit another account's message | Never granted | ADR 0020 Q13c |
| Delete a direct message as an instance administrator | Never granted | ADR 0020 Q13d |
| List or search conversations as an instance administrator | The administrator names two accounts | ADR 0020 R6b |
| Block another account | No blocking exists | DM-1 |
| Create a group conversation | Direct messages are 1:1 | DM-1 |
| Threads, reactions, user mentions | None in the first release; agent tags are the only tags | ADR 0020 Q14g |
| Presence, typing, read receipts, search, notifications, push | Not specified; read positions are never shown to others | `04`, "Out of scope"; ADR 0020 Q12c |
| Multi-factor authentication | None in the first release | ADR 0020 A13 |
| Close registration | No operator switch exists | ADR 0020 A2c |
| Change a username | Usernames are immutable | ADR 0020 Q2c |
| Upload a file; voice or video | Deferred; out of scope | ARCH-6 |
| Deactivate or reactivate an account | Operator command only | ADR 0020 Q15a |
| Self-service reset or recovery | None exists; the known-password change is separate | AUTH-10, AUTH-11; ADR 0020 A9a |
| Reset another account's credential in-product | Never granted; the operator reset is a command | AUTH-12; ADR 0020 A9a |
| Export, edit, or delete audit records, or read authentication logs | Audit is read-only to instance administrators | AUD-1 to AUD-5; ADR 0020 A18d |
| Deployment setup over HTTP | Operator action | AUTH-13; ADR 0020 A10a |
| Read a backup or trigger a restore | Operator procedure under MSG-8 | MSG-8; ADR 0020 M4d |
| Federation discovery or cross-instance delivery | Later work | ARCH-7; area 8 |

## Proposed request and response conventions

These conventions make the contract usable. ADR 0020 answers fix the product inputs; the delegated S items may refine
the mechanics within them.

### Resources, methods, and operation identifiers

**P2 — Resource-oriented HTTP with stable operation identifiers.**

- Collections are plural nouns.
- An item is addressed by an opaque identifier.
- Each method matches its effect.
- Every operation carries an explicit, stable `operationId`, so generated method names survive route
  reorganization.

Relative paths are illustrative and sit under `/api/v1`. Whether the WebSocket endpoint is versioned is S1b's
(delegated).

**P3 — Opaque identifiers on the wire.** The client treats every server, channel, message, conversation, account,
and invitation identifier as an opaque string. It never parses or constructs one, or infers an instance from one.
The identifier form is delegated (Q4a), and remote identities are deferred (Q4b). The contract may treat the instance as implied by the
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
frontend (API-2). The request models follow ADR 0020's input rules:

- registration: a username (3–32 of `a–z`, `0–9`, `.`, `_`, `-`; starts with a letter or digit; never ends with
  `.` or `-`; folded to lowercase; not reserved), a password (12–128 code points after NFC), and an optional
  display name (1–64 code points after NFC and trimming, no control or format characters) (Q2a, Q2b, Q3a, Q3b,
  A7a);
- a server name of 1–100 code points (Q5a) and a channel name of 1–80 of `a–z`, `0–9`, `-`, `_` (Q9a);
- a message body of Markdown source text, at most 4,000 code points (M6f, M6g);
- an invitation code as an opaque value in the acceptance body (Q7d).

The contract must not invent a required field beyond these.

**P7 — Validation failures never change state and never echo secrets.** Each of these produces a validation error
and no state change: a malformed body, an unknown field, an out-of-range value, or an invalid identifier. No error,
log, or response ever contains a password, a session credential, a digest, or a password hash (`02` P2, P5, P35;
AUTH-4).

**P8 — State-changing requests carry the synchronizer token (AUTH-8; ADR 0020 A1d).** One token per session, at
least 128 bits from a CSPRNG, stored only as its SHA-256 digest beside the session. The current-account read
returns it in its body. Every `POST`, `PUT`, `PATCH`, and `DELETE` carries it in a request header, sign-out and
password change included; safe reads do not. It rotates at sign-in and at a password change. Registration and
sign-in instead require an `Origin` exactly matching the approved origin. The header name (A1c) and error
identifier (A1e) are delegated.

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
| Accepting an invitation to a server the account already belongs to (the code is not consumed) | `AlreadyMember` |
| Editing at or after 24 hours | `EditWindowExpired` |
| Editing a message whose delete committed first | `NotFound` |
| Deleting an account that is the sole member administrator of a server | `ServerRequiresAdministrator` |

No role removal exists apart from demotion (ADR 0020 R2e). How concurrent attempts are serialized is an implementation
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

The names are proposals. S2a (delegated) fixes the final envelope. A refused handshake happens before any frame
exists and carries one undifferentiated refusal (ADR 0020 S5d).

### Categories

| Category | Meaning | Typical cause |
| --- | --- | --- |
| `unauthenticated` | No usable session, or an expired or revoked one | Missing cookie, expiry, sign-out, revocation. One client-visible outcome, `SessionRequired`; the cause is logged server-side only (ADR 0020 A11) |
| `forbidden` | A valid session whose account can see the resource but lacks the permission (ADR 0020 R6h) | A member who is not an administrator; a creator whose access was revoked |
| `not_found` | Absent, or not visible to the caller (ADR 0020 R6h) | A non-member acting on a server, an unadded member on a private channel, a non-participant on a conversation |
| `conflict` | Conflicts with current state or an invariant | `ServerRequiresAdministrator`, `LastChannelDeletionForbidden`, `InvitationAlreadyUsed`, `InvitationExpired`, `AlreadyMember`, `UsernameAlreadyTaken` |
| `validation_failed` | Malformed, or violates a confirmed input rule | Unknown field, bad identifier, invalid body, a name or body outside its ADR 0020 limits, a rejected password |
| `rate_limited` | A registration, sign-in, invitation-acceptance, or invitation-issuance limit was reached (AUTH-14; ADR 0020 Q7i) | Source from `X-Forwarded-For` through trusted proxies (A8c); the refusal identifier and retry guidance are delegated (A8g) |
| `replay_unavailable` | A WebSocket cursor is outside retention or otherwise unusable | A cursor older than the 7-day retention (ADR 0020 M3a); the name is delegated (M2e) |
| `internal` | A server failure with no safe detail | Database or event-log failure. No stack trace is returned |
| `handshake_refused` | A handshake refused before the upgrade | Missing or invalid session, unapproved origin, missing or malformed `Origin`, all undifferentiated (ADR 0020 S5d); wire form delegated (S5c) |
| `unavailable` | The backend is in restore mode and refuses all user HTTP and WebSocket traffic with `503` (ADR 0020 M4d) | A restore in progress |

### Confirmed and proposed domain identifiers

| Domain identifier | Confirmed source | Proposed category |
| --- | --- | --- |
| `UsernameAlreadyTaken` | `01` | `conflict` |
| `UsernameInvalid` | `01` (ADR 0020 Q2b) | `validation_failed` |
| `UsernameReserved` | `01` (ADR 0020 Q2b) | `validation_failed` |
| `DisplayNameInvalid` | `01` (ADR 0020 Q3b) | `validation_failed` |
| `ServerCreationForbidden` | `01` | `forbidden` |
| `NotFound` | `01`, `03` (ADR 0020 R6h, M4e); also a non-member acting on a server | `not_found` |
| `Forbidden` | `03` (ADR 0020 R6h) | `forbidden` |
| `NotAMember` | `01`, `03`; only when the *target* of an action is not a member (ADR 0020 R2a) | `forbidden` |
| `MemberRemovalForbidden` | `01`, `03`; includes self-removal through the removal path (ADR 0020 R6f) | `forbidden` |
| `AlreadyMember` | `01`, `03` (ADR 0020 Q7j) | `conflict` |
| `ServerRequiresAdministrator` | `01` | `conflict` |
| `LastChannelDeletionForbidden` | `01` | `conflict` |
| `EditWindowExpired` | `01` | `conflict` |
| `InvitationExpired` | `01` | `conflict` |
| `InvitationAlreadyUsed` | `01` | `conflict` |
| `InvalidCredentials` | `02`; one generic sign-in refusal for every cause (ADR 0020 A5) | `unauthenticated` |
| `SessionRequired` | `02`; the single outcome for a missing, expired, or revoked session (ADR 0020 A11). `SessionExpired` and `SessionRevoked` are retired | `unauthenticated` |
| `PasswordTooShort`, `PasswordTooLong`, `PasswordTooCommon` | `02` (ADR 0020 A7d) | `validation_failed` |
| `CurrentPasswordIncorrect` | `02` (ADR 0020 A15a) | `forbidden` or `validation_failed` (S2b) |
| `PasswordChangeRequired` | `02` (ADR 0020 A9a) | `forbidden` (S2b) |
| `OriginNotApproved` | `02` (ADR 0020 A1d) | `forbidden` (S2b) |
| `SetupAlreadyCompleted` | `02` (ADR 0020 A10c); a CLI refusal, not an HTTP response | — |
| `ReplayUnavailable` | `04`; name delegated (M2e) | `replay_unavailable` |

The `02` identifiers are proposed names there. No `ContractVersionMismatch` exists: a frontend/backend version
difference shows a banner and refuses nothing (ADR 0020 O8d, S1c).

Some denials have no name, and they get no invented identifier:

- in `03`: beyond `NotFound` and `Forbidden`, private-channel access, history access, appointment, message
  modification, channel access, and conversation access carry no further identifier (identifiers delegated, R6i);
- in `04`: backlog overflow (a close, ADR 0020 M2c) and a send before the DM-access notice is acknowledged.

They use a category, or `NotFound`/`Forbidden` under R6h, and no invented identifier.

### Disclosure

ADR 0020 R6h decides it: a caller who cannot see a resource gets `NotFound`, the same whether or not the resource
exists, and `Forbidden` only when the caller can see it but lacks the permission. A non-member acting on a server
therefore gets `NotFound`, not `NotAMember`.

### Handshake refusals

A refused handshake happens before the upgrade (WS-1). It is an HTTP-shaped response or a transport-level
rejection, not an application frame. It is one undifferentiated refusal; the cause is recorded only in the server
log, never with the credential (ADR 0020 A11, S5d). Its wire form is delegated (S5c). The refusal must never:

- become a post-handshake authentication challenge;
- include the session credential;
- accept a first message as authentication.

## Pagination and list ordering

**P11 — Cursor pagination, no offset windows.** The client sends back the cursor to continue (API-3). The server
chooses the page size: a client may ask for a smaller page but never an unbounded one. S3 decides the default and
cap, and whether they are configurable (S3a, delegated). The contract must not hard-code an unlimited page.

**P12 — Stable ordering within a list.**

- Message history uses the per-stream order (RT-2), never arrival order, a timestamp, an identity value, or a
  global sequence. Serialization is D6. Control events live on their own per-server stream, with no order against
  message events (ADR 0020 M1a).
- Channels are listed alphabetically (ADR 0020 Q9a). Other lists with no confirmed order (servers, members,
  invitations, sessions, audit records) use a stable tie-break, such as creation order plus identifier, so paging
  neither duplicates nor skips an item while the list changes. The exact order is S3c's (delegated).

The contract should support both directions for message history, older messages before a cursor and newer ones
after it, rather than making the client reverse a page. S3b (delegated) decides whether both are exposed and
which is the default.

A deleted message keeps a content-free tombstone for as long as its stream exists (ADR 0020 M4a), so a cursor at
it still resolves. A page shows it as the "Message deleted" placeholder (author and time, Q13e) and never
discloses its content.

A cursor that is outside retention or cannot be resolved is refused, never silently restarted, because a silent
restart would let a client believe its history has no gaps:

- For message streams, a cursor older than the 7-day event retention gets `ReplayUnavailable` and the client
  resyncs over HTTP (RT-3; ADR 0020 M3a). The name is delegated (M2e).
- For other lists, an invalid cursor is a validation failure and the client re-fetches the first page.

S3d (delegated) decides the details.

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

Retirement of `/api/v1` is deferred until a `v2` exists (ADR 0020 S1a). Skew handling is the O8d banner: the
backend reports its release version and nothing is refused (S1c). WebSocket endpoint versioning and negotiation are
delegated (S1b).

**P14 — The CI drift check is a build-time artifact check, not a runtime schema match.** It proves the committed
output is current (API-1). It is not a compatibility test between a frontend build and a running backend. The
contract defines no runtime rejection of a client by exact schema hash or version. Additive changes are the
compatibility guarantee. Whether the output records a schema version or hash is S4c's (delegated, diagnosis only).
The backend reports its release version for the O8d banner.

**P15 — WebSocket protocol versioning is separate from HTTP versioning.** A connection carries a protocol version
in a proposed server `hello` frame or an equivalent handshake-time signal, and each event carries its own
`event_version`. A change to the HTTP path or error envelope must not silently change the event schema, and an
event schema change must not need a new HTTP path. Negotiation (S1b) and unknown-type handling (M2g) are
delegated.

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
- the synchronizer token's request header (ADR 0020 A1d; name delegated, A1c);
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
| The security scheme for the session cookie | The cookie's literal name (A1a, delegated) and its expiry at the absolute deadline (ADR 0020 A1b) |
| Pagination cursor and page types | The server's page-size policy (S3, area 6) |

The security scheme's name is a label, not the cookie's wire name. The other cookie attributes are fixed (AUTH-7).
The cookie name suffix is delegated (A1a); the frontend never reads or sets the cookie by name, so the schema may
mark operations as session-required without naming it.

### Generator choice

**P21 — No generator is selected in this document.** The candidates are a types-only generator, a generated fetch
client, and a full client generator. The choice depends on whether the frontend needs a typed fetch wrapper, a
framework-specific client, or only types, and on how each handles the S2 envelope and the A1d token header. It
is made under D1. No dependency is pinned, because the repository has no manifest.

### Delegated choices

These are the DOC-2 choices this area uses. None needs a user answer; each is recorded with the implementation's
pinned dependencies.

| # | Delegated choice | Constraint the choice must satisfy | Source |
| --- | --- | --- | --- |
| D1 | The OpenAPI-to-TypeScript generator, its exact version, and the command | The OpenAPI schema is the source; the output is committed, deterministic, and not hand-edited; CI regenerates it and fails on drift; tests stay hermetic | API-1; DOC-2 |
| D2 | The cursor's encoding and the details of its opacity | A cursor marks a position in a defined order and is never an offset | API-3; DOC-2 |
| D3 | The maintained Markdown sanitizer or allowlist renderer and its exact version | It meets every MSG-10 rule | MSG-10; DOC-2 |
| D4 | The invitation code's encoding | It meets SRV-12 and SRV-13 and carries 128 bits of entropy (ADR 0020 Q7b) | SRV-12; DOC-2 |
| D5 | Safe default thresholds for the three AUTH-14 rate-limit domains | The windows and keys are ADR 0020 A8b's; each domain stays separate and operator-configurable, counts a trusted-proxy-established source, and defaults to a limit that is neither unlimited nor effectively unenforced | AUTH-14; DOC-2 |
| D6 | How the per-stream counter is serialized against concurrent appends | It meets the RT-2 ordering rule | RT-2; DOC-2 |

The pure mechanism choices in S1 to S6 listed under "Open questions" are delegated by ADR 0017. The invitation
entropy floor and digest algorithm, and the trusted-proxy hop rule, were never delegated; ADR 0020 Q7b, Q7c, and
A8c decide them.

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
prompt to authenticate. It does not distinguish a missing session, an invalid or revoked session, an unapproved
origin, or a malformed `Origin` (ADR 0020 S5d, A11).

### Connection and subscription

**P24 — A server `hello` frame opens the protocol.** It carries the protocol version, a connection identifier,
and, proposed for diagnosis, the server's schema version. It carries no credential and no authority. The client
then sends `subscribe` frames naming streams and, where it has one, the last cursor per stream.

**P25 — Delivery is authorized against current state per event (RT-5, RT-6).** A subscription to a stream the
account cannot see is refused at subscribe and at reconnect (ADR 0020 M5a), with no more disclosure than R6h's
`NotFound`; the RT-5 delivery check stays the gate. When access to a subscribed stream is lost, the client receives
a `stream_ended` frame that names the stream and gives no reason (M5c). There is no timing bound beyond the
delivery check (M5b). Session revalidation and closure follow WS-8 and WS-9, and neither check replaces the other;
an expiry-only session closes within 30 seconds with the revoked-session close code (A23a). The close code value
and propagation are delegated (A23b, A23c).

**P26 — The event envelope mirrors area 4's proposed fields.**

| Field | Meaning |
| --- | --- |
| `event_id` | Globally unique, stable identifier for deduplication. Not an ordering value. |
| `instance_id` | The deployment the event belongs to. |
| `stream_kind` | `channel`, `conversation`, the per-server control stream, or the per-account personal stream (ADR 0020 M1a); wire spellings proposed. |
| `stream_id` | The channel, conversation, server, or account identifier. |
| `stream_sequence` | The per-stream counter value (RT-2). |
| `event_type` | A logical name such as `message.created`, `message.edited`, or `message.deleted`. |
| `event_version` | The payload schema version. |
| `occurred_at` | Server time for display and diagnosis. Not an ordering value. |
| `actor_account_id` | The account whose action produced the event, where there is one. |
| `subject` | The identifiers the event concerns. |
| `payload` | Event-specific metadata. Never a message body or a secret (RT-4). |

Area 4 owns the logical fields; this document proposes their wire spelling. The payload never carries a password,
session credential, session digest, or message body. A deleted message keeps a content-free tombstone (ADR 0020
M4a), and its event rows expire with normal retention (M4g).

**P27 — Duplicates are expected; clients deduplicate by `event_id` (RT-3).** The client keeps one rendered result
per `event_id`. Exactly-once delivery is not promised.

**P28 — Replay uses the per-stream position, and resync uses HTTP.** A client that has seen events through
sequence `s` asks for the events after `s`. The client cannot resume when its cursor is older than retention, the
stream is gone, or the backlog is too large. The client holds the cursor, as the last counter seen per stream; the
server stores none (ADR 0020 M2a). Event rows are kept 7 days (M3a). The server refuses an unusable cursor with
`ReplayUnavailable` (name delegated, M2e), and the client resyncs over HTTP and subscribes from the current end.
The handoff order is delegated (M2b). The handoff may duplicate at the boundary, and the contract claims no
gap-free handoff.

**P29 — Unknown event types and higher event versions are ignorable without losing the stream.** API-2 allows new
event types. The contract should not require a client to close the connection when it sees an unknown type. The
handling rule is delegated (M2g).

**P30 — Backpressure closes the connection with "resync required" (revised to ADR 0020 M2c).** Area 4's
per-connection queue is bounded (P7). When it overflows, the server closes the connection with a close code meaning
"resync required", and the client resyncs over HTTP. It never silently discards an authorized event. The queue
size (M2d) and close code value (S5b) are delegated.

### What the WebSocket does not carry

Under P1 and `04` P13, the WebSocket is not a write path. It carries no credential in its URL. It is not an
authentication step and not a backup or restore action, and it has no authority of its own. A lost resource
authorization filters that resource's events, and a revoked or ended session closes the connection (WS-8, WS-9,
RT-6). This document promises no other timing bound (ADR 0020 M5b), retraction, or gap-free handoff. Instance
administrators receive no live DM events (M5d). A send refused because of a lost permission is
still refused before any write (`04` P12b).

## Privacy, deletion, and restore boundaries

### Every read is authorized

Every protected read is authorized at the scope of the resource it returns. The public setup-state read is the one
exception: it is unauthenticated, and returns no resource content, session material, or authority. A protected
response omits any field the caller may not see, and never returns it for the frontend to hide. A generated type
may include an administrative field, but the server never populates it for an unauthorized caller. An
unauthorized read follows R6h: `NotFound` when the caller cannot see the resource, `Forbidden` otherwise.

### Private channels and direct messages

Private-channel content goes only to the SRV-5 audience, and SRV-7 limits revocation. The contract must not
expose:

- a revocation route that succeeds against a creator who counts as a server administrator;
- a general server-content route for a non-member instance administrator (ADM-6).

A creator who loses administrator status keeps creator management while access stands and becomes subject to
revocation from that moment (ADR 0020 R4d).

Direct-message contents go to the two participants and, under DM-2, to an instance administrator. A third account
is refused. Previous versions of a direct message are for instance administrators only (MSG-2). A participant, and
a server administrator who is not an instance administrator, are refused. Each administrator access is audited
(AUD-1, AUD-2). An instance administrator views a DM only by naming its two accounts, over HTTP, and receives no
live DM events (ADR 0020 R6b, M5d).

### History

Reading previous versions is an operation separate from reading current content. This document proposes that
separation so an ordinary message read cannot expose versions to a non-administrator by accident. A history
response grants no other access (MSG-2). Whether it returns a list of versions or a single version is a proposal
detail.

### Deleted content

A deleted message's content is absent from every current-content read, history read, list page, and, under area
4's P11, event payload (MSG-4). Reads show its tombstone as the "Message deleted" placeholder: author, time, and
whether the author or an administrator deleted it, never content (ADR 0020 Q13e, M4a). The contract exposes no
endpoint that reads deleted content or a backup.

A repeated delete is proposed to be idempotent in effect. The message stays absent, and the response reveals no
more about whether it existed than R6h permits. An author deleting their own message is not an administrator action
and is not audited under AUD-1.

Backups may hold deleted content (MSG-5). No API route reads a backup or triggers a restore, and the restore gate
is MSG-7 to MSG-9 and MSG-12. ADR 0020 M4b–M4d fixes the ledger (append-only JSON lines, hash-chained,
content-free, written before commit) and the restore order: verify the ledger, reapply deletions, enforce
retention, invalidate every session and invitation, lock every account whose password changed after the backup,
verify the result. Throughout, restore mode refuses all user HTTP and WebSocket traffic with `503`. A locked
account cannot sign in until an operator reset (M4i).

No cache, replica, event-log, or client-copy guarantee is approved. This contract does not retract
already-delivered events (RT-6). A deleted message's event metadata may remain in a client's local state, and the
client must remove the body from its view.

### Secrets and audit

The contract never returns any of these in a body, header, URL, or error:

- a password or password hash;
- a session credential or session digest;
- a server-only secret.

No handshake ticket exists (WS-2). An invitation code never appears in an error body, a log Concord writes, an
audit record, a path, or a query string (SRV-13). The issuance response carries it once, as a bare value and as a
link with the code in the URL fragment (ADR 0020 Q7d). The synchronizer token is not a session credential or a server-only secret.

Audit records follow AUD-1 to AUD-5 and ADR 0020 A18a–e: the audited set adds own password changes, operator
grants, revokes, resets, deactivation and reactivation, role changes, member removals, private-channel access
changes, channel and server deletion, recovery, and restores; records are kept 1 year; refused attempts are
recorded with outcome "denied". Instance administrators read them through the read-only audit operation, which is
not itself audited. The contract exposes no export, edit, or deletion of audit records and no read of
authentication logs.

## Configuration

This document names no configuration key; keys are area 6's. The values the contract depends on:

| Value | Default or rule | Source |
| --- | --- | --- |
| The `/api/v1` prefix and the additive rule | Fixed | API-2 |
| Version retirement | Deferred until a `v2` exists | ADR 0020 S1a |
| Frontend/backend skew | Banner only, nothing refused | ADR 0020 O8d |
| Page-size default and cap | Bounded, never unlimited; delegated | S3a |
| Session lifetimes and cookie attributes | Fixed and not configurable; cookie expires at the 30-day absolute deadline | AUTH-6, AUTH-7, AUTH-16; ADR 0020 A1b |
| Concurrent sessions per account | 10; the 11th sign-in revokes the oldest | ADR 0020 A6a |
| CSRF token | 128 bits, SHA-256 digest stored, header on every state-changing request, rotated at sign-in and password change | ADR 0020 A1d |
| The approved origin | One explicit `https` entry; normalized exact comparison; invalid configuration stops startup | OPS-2; ADR 0020 A22a–c |
| Development mode | Explicit setting, loopback only, plain `http` for loopback origins; refuses to start on a non-loopback bind | ADR 0020 O3d |
| Trusted proxies | Explicit list of IPs or CIDR ranges; only `X-Forwarded-For`; rightmost untrusted address; required outside development mode | ADR 0020 A8c, A8d |
| Registration limit | Per client source, 1-hour sliding window, in memory; threshold D5 | ADR 0020 A8b |
| Sign-in limit | Per client source and per target username, 15-minute window; threshold D5 | ADR 0020 A8b |
| Invitation-acceptance limit | Per client source and per account, 15-minute window; threshold D5 | ADR 0020 A8b |
| Invitation-issuance limit | 20 per account per hour (configurable) | ADR 0020 Q7i |
| Message body limit | 4,000 code points | ADR 0020 M6g |
| Edit-history retention | 90 days, accepts 1–3,650 | MSG-3; ADR 0020 Q16b |
| Backup retention | 90 days, accepts 7–365 | MSG-5; ADR 0020 O5f |
| Event-log retention | 7 days, at least 1 | ADR 0020 M3a |
| Audit retention | 1 year, at least 90 days | ADR 0020 A18c |
| Instance display name | Defaults to the instance identity | ADR 0020 Q1b |
| CSP, TLS, health checks | Proxy-served Concord CSP; TLS at the proxy only; unauthenticated liveness and readiness returning status only | ADR 0020 O3e, O3g, O7b |

The contract must not hard-code an unlimited page, or a threshold that stands in for a default no one has chosen.

## Additional dependencies

None. The repository has no dependency manifest. This document selects no OpenAPI generator, schema validator,
TypeScript client library, WebSocket library, Markdown renderer, or test framework. FastAPI and Vue are not new
dependencies (OPS-1). When D1 selects the generator, D3 selects the renderer, or S5 chooses a WebSocket schema
tool, that change records each dependency here with an exact version and adds the pin once manifests exist. No
pin, lockfile, or suite result is claimed.

## Dependencies on other documents

| Document | What this document uses | What stays there |
| --- | --- | --- |
| ADR 0016 | The decisions listed under "Confirmed requirements" | Nothing open. Delegated and deferred items are in `docs/open-decisions.md` |
| ADR 0020 | The answers cited throughout | Deferred items A24, S1a, Q4b, E8b, F1–F12 |
| `01-product-domain.md` | Confirmed actions, vocabulary, named errors, input rules | Username, naming, invitation, DM, edit, retention, Markdown, and account-lifecycle detail |
| `02-authentication-and-sessions.md` | Registration, sign-in, sign-out, sessions, password change, session errors, bootstrap, rate limits, audit content, its error identifiers | Mechanics behind the contract; A24 deferred |
| `03-roles-and-permissions.md` | The action matrix, current-state checks, R6h disclosure, `NotFound`/`Forbidden` | Role catalogue, private-channel detail, recovery detail |
| `04-messaging-and-realtime.md` | Message lifecycle, events, streams, ordering, replay, retention, deletion, the ledger, delivery | Event-log and ledger mechanics |
| Area 6 | Configuration keys, packaging, setup command, TLS and proxy, backup tooling, audit storage, proxy access logs | The contract names none of those keys |
| Area 7 | The frontend extension API v1 (EXT-2, EXT-3) | Manifest format, navigation contract, extension-point catalogue |
| Area 8 | Instance-qualified identifiers and cross-instance trust | Federation protocol and discovery |

ADR 0020 answers every question this contract waited on from `01` to `04` and its own S items that needed the
user. What remains is delegated (D1 to D6 and the ADR 0017 list) or deferred (S1a).

## Testing

Hermeticity applies to every test:

- No external network access, no wall-clock sleeps, and no dependence on test order.
- HTTP tests use the application's in-process transport. WebSocket tests use the in-process client and an injected
  clock.
- Database cases use an isolated test database.
- Generated-code tests run in a temporary directory outside the repository.
- No test writes to a real user's configuration or data directory, calls a package registry, or starts a broker.
- Fixtures for accounts and administrators are test-only and decide no open question.

Every test is **determinable**: ADR 0020 answered the questions that blocked them. Where a delegated choice (D1 to
D6, or an S item) is the subject, the test runs once that choice is recorded. Contract tests do not assert a method,
relative path, or field name that a delegated S item has not settled. They may assert the `/api/v1` prefix. Where a
proposal is the subject, the test uses the proposed shape.

1. **T1 — The OpenAPI schema is generated deterministically and offline.** Given the backend and no database or
   network, when the artifact is generated twice from the same source, then the two documents are byte-identical.
   They contain every operation the inventory lists, including the ADR 0020 rows, and none under "Actions with no
   first-release contract". *Determinable* (P16). The location is S4b's.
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
   No hand-written registration, sign-in, or session model exists. *Determinable* (API-1; P17).
6. **T6 — Every protected operation refuses an unauthenticated request and changes no state.** Given each
   session-requiring operation, when it is called with no cookie, an expired session, and a revoked session, then
   each gets the same `unauthenticated` response with `SessionRequired`, indistinguishable by cause, and no row,
   event, or membership changes. *Determinable* (AUTH-2; ADR 0020 A11).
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
    calling a server-scoped operation, then the response carries `NotFound`. Given an appointment of a non-member
    target, then it carries `NotAMember`. Given a non-administrator member removing a member, or an administrator
    removing themselves, then it carries `MemberRemovalForbidden`. In every case, server, membership, channel,
    message, and event counts are unchanged. *Determinable* (ADR 0020 R6h, R2a, R6f).
11. **T11 — An unnamed denial does not invent a domain identifier.** Given denials of private-channel access,
    history access, appointment, and message modification, then each response carries a category and no
    `domain_error` that no spec names. *Determinable* (P10; ADR 0020 R6h; `04` Errors).
12. **T12 — Error responses contain no secrets or internal detail.** Given a failed sign-in, a validation failure, a
    denial, and a forced internal failure, then no response or log contains the password, its hash, the session
    credential or its digest, a stack trace, or a database error string. The `request_id` correlates to the server
    log without exposing it. *Determinable* (`02` P2, P5, P35; AUTH-4; P10).
13. **T13 — A denial does not disclose resource existence.** Given a server, channel, message, or conversation the
    account cannot see, and an identifier for one that does not exist, then both get the identical `NotFound`
    response. Given a resource the account can see but may not act on, then it gets `Forbidden`. *Determinable*
    (ADR 0020 R6h).
14. **T14 — State-changing requests require the synchronizer token.** Given a cookie session, when a `POST`,
    `PUT`, `PATCH`, or `DELETE` (sign-out and password change included) is sent without the token header or with a
    stale one, then it is refused and no state changes; with the token from the current-account read, it succeeds.
    After sign-in and after a password change, the previous token is refused. Only the token's SHA-256 digest is
    stored. Registration and sign-in without an exactly matching `Origin` are refused with `OriginNotApproved`. The
    cookie stays `HttpOnly` throughout. *Determinable* (AUTH-8; ADR 0020 A1d).
15. **T15 — Rate limits use the decided windows, keys, and trusted-proxy source.** Setup: test-supplied thresholds,
    an injected clock, and a configured trusted-proxy CIDR. Registration is refused with `rate_limited` once the
    per-source limit is reached within 1 hour; sign-in is refused once either the per-source or the per-username
    limit is reached within 15 minutes, and allowed again after the window slides. Each refused attempt creates no
    account or session, and the other domain still works. The counted source is the rightmost `X-Forwarded-For`
    address that is not a trusted proxy; a header from an untrusted peer does not change the key, and a missing or
    all-trusted header falls back to the socket peer and is logged. *Determinable* (AUTH-14; ADR 0020 A8b, A8c).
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
    and no membership is created. A reused invitation returns `InvitationAlreadyUsed`. The stored value is the
    SHA-256 of a 128-bit code, and acceptance finds it by that digest. *Determinable* (SRV-11, SRV-12; ADR 0020
    Q7b, Q7c).
20. **T20 — A private channel is not readable or sendable by an unadded member, and an administrator creator cannot
    be revoked.** Given a private channel with its creator, an added member, a server administrator, and an unadded
    member: the first three read and send successfully, and the unadded member is refused with no state change.
    Given a creator who counts as a server administrator, through the position or as a member instance
    administrator: revocation does not apply, and the creator keeps access. Given a creator who is not a server
    administrator, then a server administrator can revoke and restore its access; a creator who is demoted keeps
    management while access stands and can be revoked from that moment. *Determinable* (SRV-5, SRV-7; ADR 0020
    R4d).
21. **T21 — Direct-message content is limited to participants and the confirmed administrator read.** Given a
    conversation between A and B, and a third account C: A and B can read; C is refused. An instance administrator
    can read current contents only by naming A and B. A server administrator who is not an instance administrator
    is refused previous versions. No operation lists or searches conversations. *Determinable* (DM-2; MSG-2; ADR
    0020 R6b).
22. **T22 — Previous versions are not returned through an ordinary message read.** Given an edited message: the
    non-administrator author's message read and list contain no previous version. A server administrator's history
    request returns the previous version. The author's history request is refused. *Determinable* (MSG-2).
23. **T23 — Deleted content is absent from every read path the contract exposes.** Given a message with versions
    that its author deletes, then the author, an ordinary member, a server administrator, and an instance
    administrator receive no body or version from the current, list, or history reads; list reads show a
    "Message deleted" placeholder with author and time only. No event payload carries the body (`04` P11). An edit
    racing the delete that commits second gets `NotFound`. *Determinable* (MSG-4; ADR 0020 Q13e, M4a, M4e).
24. **T24 — No contract operation reads a backup or triggers a restore.** Given the artifact, then no operation
    exposes backup contents or a restore trigger. *Determinable* (P16; MSG-8; area 6).
25. **T25 — A restore does not expose deleted content before reapplication and fails closed.** Setup: a backup
    holding a message deleted after it was taken, and a protected ledger recording the deletion. Running the restore
    procedure: no API response exposes the message before the reapply or after it. The ledger is protected
    independently, so handling the restored database or its backups cannot write to it or discard it. The procedure
    establishes the ledger's integrity, its coverage, and the reapply's completion before exposure. An unavailable,
    incomplete, or unverifiable ledger stops the restore before exposure. Before exposure the procedure also
    enforces expired edit-history retention and invalidates every restored session and outstanding invitation, so
    every account signs in again. An account whose password changed after the backup is locked, and its sign-in is
    refused until an operator reset. During the restore every user HTTP request and WebSocket handshake gets `503`.
    The restore receipt records each step's counts. *Determinable* (MSG-7 to MSG-9, MSG-12; ADR 0020 M4b–M4d,
    M4i, O6g, Q16b).
26. **T26 — Pagination uses a cursor and meets S3's chosen duplicate/skip guarantee.** Given a list with a cursor
    and a concurrent insert or delete, then the next page is bounded and continued by an opaque cursor, not an
    offset. It meets the duplicate and skip behaviour S3 chooses. The test assumes no snapshot isolation,
    serializable reads, or guarantee S3 has not chosen. Message paging follows RT-2, and channels list
    alphabetically. *Determinable* (API-3; ADR 0020 Q9a); order, page size, and direction run once S3a–S3c are
    recorded, and the encoding under D2.
27. **T27 — Message pages follow the per-stream counter order.** Given a channel whose commit order differs from its
    insert-time values, then paging follows the per-stream counter. No page orders by a global sequence, identity
    value, timestamp, or event identifier. Control events arrive on the per-server control stream, never in the
    message stream. *Determinable* (RT-2; ADR 0020 M1a), with serialization chosen under D6.
28. **T28 — An unauthenticated or bad-origin WebSocket handshake is refused before the upgrade.** Given no session,
    an invalid session, a revoked session, an unapproved origin, and a missing or `null` `Origin`, then for each no
    connection is established, no frame is exchanged, and every case gets the same undifferentiated refusal, with
    the cause only in the server log. A valid session from an approved origin is accepted. *Determinable* (WS-1,
    WS-4 to WS-6; ADR 0020 S5d, A22b).
29. **T29 — No session credential appears in the WebSocket URL and no ticket is required.** Given the cookie
    handshake, then the credential appears nowhere in the request line, query string, fragment, or access log, and
    no ticket is required. A handshake without the cookie is refused even when it presents a ticket-like value.
    *Determinable* (AUTH-5; WS-2).
30. **T30 — A first WebSocket message is never an authentication step.** Given a handshake with no credential, when
    the client tries to send a valid session value in its first frame, then the handshake was already refused, no
    connection exists, and no frame is processed. *Determinable* (WS-1).
31. **T31 — A subscription to an invisible stream delivers no events.** Given a private channel the account cannot
    see and a conversation it is not part of, when it subscribes, then it receives no event for either stream. A
    later event for that stream is refused at delivery, even if the subscription was accepted (RT-5). Losing access
    to a subscribed stream produces a `stream_ended` frame that names it and gives no reason. *Determinable*
    (ADR 0020 M5a, M5c).
32. **T32 — The event envelope carries the required fields and no secret.** Given a delivered message event, then it
    carries `event_id`, the stream identity and sequence, the type, the version, the occurred time, the actor where
    applicable, and the payload. It carries no password, credential, digest, or body (RT-4). *Determinable* for the
    shape (P26).
33. **T33 — Replay after a cursor is ordered and unavailable replay is refused.** Given retained events and a cursor
    within retention, then replay returns the later events in order. Given a cursor outside retention, then the
    client receives `ReplayUnavailable` and is directed to resync over HTTP. With an injected clock, a cursor at an
    event older than 7 days is outside retention. Given a delivery queue that overflows, the connection closes with
    the "resync required" close code. *Determinable* (RT-3; ADR 0020 M2a, M2c, M3a); the handoff order is M2b's.
34. **T34 — A lost permission filters the affected resource without closing the connection.** Given an open
    connection whose account loses private-channel access or membership, when events for that resource and for an
    unrelated direct message are dispatched, then the first is not delivered, the second is, and the connection
    stays open (RT-6; WS-9). This is not a session revocation. *Determinable*.
35. **T35 — HTTP and WebSocket versions move independently.** An HTTP contract change leaves `event_version` and the
    protocol version unchanged. An event schema change leaves the HTTP path and the error envelope unchanged.
    *Determinable* once the protocol version signal (S1b) is recorded. `/api/v1` is API-2.
36. **T36 — An additive backend change keeps an older generated client working.** Given a client generated from the
    `/api/v1` schema, and a backend that adds an optional response field and a new operation: every operation the
    older client calls succeeds, with the same paths and statuses. The unknown field is ignored, and the backend
    does not reject the client for a schema mismatch. A change that cannot be made additively is not deployed inside
    `/api/v1`. *Determinable* (API-2; P13, P14).
37. **T37 — An instance administrator has no general server-content operation.** Given the artifact and the
    inventory, then: no operation gives a non-member instance administrator server-channel content or a "read any
    server" route; a member instance administrator reaches content through membership (ADM-6); the DM read is scoped
    to the conversation of two named accounts; recovery returns only member names and usernames and grants no
    content, and confers membership only on a server with no members (ADM-11, ADM-14). *Determinable* (ADR 0020
    R2c, R6b).
38. **T38 — Operator-only actions have no public contract operation.** Given the artifact, then none of these has a
    public HTTP operation: setup; in-product appointment or removal of an instance administrator; backup and
    restore; setting, resetting, or recovering a password; account deactivation or reactivation; reading
    authentication logs; exporting or editing audit records. Account self-deletion and the read-only audit read are
    exposed. The session-ending action is exposed and audited, and no operation pairs ending a session with a
    credential change. *Determinable* (AUTH-12, AUTH-13, ADM-8; ADR 0020 A9a, A10, A18d, A19, Q15a, M4d).
39. **T39 — Invitation acceptance is limited in a domain separate from registration and sign-in.** Setup:
    test-supplied separate limits for registration, sign-in, and acceptance, all counting a
    trusted-proxy-established source. Exhausting the acceptance limit refuses further attempts and creates no
    membership, while registration and sign-in still work. Exhausting the registration or sign-in limit leaves
    acceptance working. Acceptance counts per source and per account over 15 minutes. An untrusted forwarding
    header does not choose the source. Issuance beyond 20 per account per hour is refused in its own domain.
    *Determinable* (AUTH-14; ADR 0020 A8b, A8c, Q7i).
40. **T40 — An invitation code never reaches a log Concord writes or an error body.** Setup: a successful
    acceptance, an expired invitation, a used invitation, and a rate-limited acceptance. The code appears nowhere in
    the responses, application log, captured access logs, error bodies, metric labels, or audit records. Acceptance
    carries the code in the request body. The issued link carries the code only in the URL fragment, so the
    invitation page's request line, path, query string, and any `Referer` omit it. *Determinable* (SRV-13; ADR 0020
    Q7d, O7i).
41. **T41 — Each audited administrator action writes a content-free, durable audit record.** The successful actions
    are: an instance administrator reading a conversation; an instance administrator and a server administrator
    reading previous versions; a server administrator deleting another member's message; and an instance
    administrator recovering a server. Each writes one record naming the actor, the resource, the action, and the
    time. No record holds content, a credential, a session value, or a digest. The record survives a process
    restart. A participant reading the conversation, or an author reading their own message, writes no administrator
    record. When the record write is forced to fail, the action fails and its state change is not committed. Each
    record carries the A18e fields, and a refused attempt at an audited administrator action writes a record with
    outcome "denied". *Determinable* (AUD-1 to AUD-5; ADR 0020 A18a, A18e).
42. **T42 — Every exposed HTTP operation is under `/api/v1`.** Given the artifact, then every HTTP operation is
    under `/api/v1`, and none is unversioned. The WebSocket endpoint (S1b) and the health endpoints (S6f, ADR 0020
    O7b) are recorded separately. *Determinable* (API-2).
43. **T43 — The handshake needs only the session cookie and rejects a ticket substitute.** Given an approved origin,
    then a valid cookie with no ticket is accepted, and a ticket-like value without the cookie is refused before the
    upgrade. *Determinable* (WS-1; WS-2).
44. **T44 — Revalidation remains the safety net for expiry and a missed revocation.** Given an open connection, an
    injected clock, and a suppressed revocation notification, when the clock passes 30 seconds, then the session is
    revalidated against current state and no further event is delivered under the ended session. A session that
    reaches its idle or absolute deadline without revocation is closed by that revalidation, within 30 seconds, with
    the revoked-session close code. *Determinable* (WS-8; ADR 0020 A23a, A25).
45. **T45 — A signed-in account can change a known password, and the change ends its other sessions.** Given an
    account with two sessions that knows its password, when it changes the password from one session, then: the new
    password authenticates and the old one does not. The changing session stays valid. The other session is revoked,
    and its WebSocket closes immediately. A wrong current password gets `CurrentPasswordIncorrect`, and a too-short,
    too-long, or common new password gets `PasswordTooShort`, `PasswordTooLong`, or `PasswordTooCommon`; neither changes anything. Without
    a session, the change is refused and nothing changes. A successful change writes one audit record and rotates the
    CSRF token. No self-service reset or recovery is exposed. *Determinable* (AUTH-11; ADR 0020 A15a–d, A7d, A1d).
46. **T46 — A revoked or ended session's WebSocket is closed promptly.** Given a connection that only receives, when
    its session is revoked or signed out and only the closure path runs, then every connection under that session
    closes without waiting for revalidation, a delivery, or a client message. Delivered content is not retracted.
    The direction of traffic does not matter. *Determinable* (WS-8); the close code value is A23c's.
47. **T47 — An instance administrator ends a session but cannot change the credential.** Given an account with two
    sessions: when an instance administrator ends one, that session is refused and the other keeps working; when it
    ends all, both are refused. The same works on another instance administrator's account. The
    password still authenticates unchanged. One audit record names the actor, the account, the action, and the time,
    with no session value or credential. No operation sets, resets, or recovers the password. A failed audit write
    fails the action, under T41's rule. *Determinable* (AUTH-12; ADR 0020 A19a, A19c, A18e).
48. **T48 — A rendered message body follows the restricted Markdown policy.** Given a body with raw HTML, `http`,
    `https`, and `mailto` links, a link with a disallowed scheme, and remote-image syntax, when the D3 renderer
    renders it, then the HTML appears as text, the three links are navigable, the disallowed link is inert text, and
    no remote image request is made. Image syntax with an allowed scheme renders as a link labelled with its alt
    text; headings, tables, and reference-style links render as literal text; a body over 4,000 code points is
    refused with `validation_failed`. *Determinable* (MSG-10; ADR 0020 M6a–c, M6g).
49. **T49 — An instance administrator views a DM only by naming its two accounts.** Given a conversation between A
    and B, when an instance administrator names A and B, then the current contents are returned and one audit
    record names the actor, the conversation, the action, and the time without content. Naming A and an account with
    no conversation with A returns `NotFound`. A non-administrator using the same operation gets `NotFound`, and no
    operation lists or searches conversations. The administrator's WebSocket receives no event for that
    conversation. *Determinable* (DM-2; ADR 0020 R6b, M5d).
50. **T50 — An account lists and ends its own sessions, capped at 10.** Given an account with ten sessions, when it
    signs in an eleventh time, then the oldest session is revoked, its WebSocket closes, and ten remain. The
    own-session list returns creation time, last use, and a client description for each, and no credential or
    digest. Ending another listed session revokes it at once and leaves the current one valid; sign-out ends only
    the current session. A session of another account cannot be ended through this operation (`NotFound`).
    *Determinable* (ADR 0020 A6a–c).
51. **T51 — Audit records are readable only by instance administrators, read-only.** Given audited actions, an
    instance administrator's audit read returns the records with the A18e fields, paginated by cursor, and writes
    no audit record of its own. A server administrator or ordinary member gets `NotFound`. No operation edits,
    deletes, or exports a record. *Determinable* (ADR 0020 A18d, A18e).
52. **T52 — The DM-access notice gates the first DM send, and read positions stay private.** Given an account that
    has not acknowledged the notice, a DM send is refused and writes nothing; after the acknowledgement operation,
    the send succeeds and the current-account read reports the acknowledgement. Given A sets its read position in a
    channel, then B's reads of the channel, its members, and A's profile carry no position for A. *Determinable*
    (ADR 0020 R6e, Q12c).
53. **T53 — An account can delete itself, except as a sole member administrator.** Given an account that is the only
    member administrator of a server, deletion is refused with `ServerRequiresAdministrator` and nothing changes.
    With a wrong password it gets `CurrentPasswordIncorrect`. Otherwise deletion ends its memberships and sessions,
    its messages stay attributed to "Deleted account", its DMs stay readable by the other participant, its display
    name is cleared, and registering its username again gets `UsernameAlreadyTaken`. *Determinable* (ADR 0020
    Q15a–c).
54. **T54 — Invitations can be revoked and an existing member is refused without consuming the code.** Given an
    invitation, the issuer or a server administrator can revoke it, after which acceptance is refused; another
    member cannot revoke it. Given an account already a member, acceptance gets `AlreadyMember` and a different
    account can still accept the same code. Of two concurrent acceptances, exactly one creates a membership.
    *Determinable* (ADR 0020 Q7e, Q7f, Q7j).

## Acceptance criteria

- [ ] Every action whose authority areas 1 to 4 or ADR 0020 confirm appears exactly once in the inventory, with its
  actor, check, named errors, and deciding answers. That includes the known-password change, demotion, ending a
  session, and the ADR 0020 rows (own sessions, account self-deletion, the DM-access acknowledgement, read
  positions, invitation revocation, server and channel rename and deletion, the recovery member list, the
  instance-administrator DM view, and the audit read). Reset and recovery are absent, and every action without a
  contract is listed as deliberately absent.
- [ ] No endpoint, method, relative path, field, status, frame, generator command, or dependency version is
  presented as approved. Each is marked `P<n>`, `S<n>`, or `D<n>`.
- [ ] No confirmed action is described as a confirmed endpoint, and no domain identifier as a confirmed status
  code.
- [ ] Every HTTP operation sits under `/api/v1`, and changes are additive (API-2). Retirement is deferred (S1a), and
  skew shows only the O8d banner.
- [ ] The deployment matches OPS-2 and ADR 0020 O3a–O3g. Split-origin and CORS deployments are excluded.
- [ ] HTTP carries request and response, and all writes (ADR 0020 M2f). WebSocket carries subscriptions and events
  and is never an authentication step.
- [ ] Generated TypeScript meets API-1, the generator follows D1, and the output details are S4's. No runtime schema
  match is required. OpenAPI does not model WebSocket frames.
- [ ] WebSocket frame types are separate from OpenAPI-generated types, with their own schema and version, if S4d
  chooses to generate them.
- [ ] The handshake and connection lifecycle meet WS-1 to WS-9 and ADR 0020 A23a; handshake refusals are
  undifferentiated (S5d).
- [ ] The synchronizer token is a browser-held defence value, not a credential, with the ADR 0020 A1d mechanics,
  and the cookie stays `HttpOnly`.
- [ ] Every operation declares whether it is public or session-required. Every protected operation declares its
  instance scope, resource scope, and current-state authorization inputs.
- [ ] A denial changes no state, follows R6h (`NotFound` when not visible, `Forbidden` otherwise), and gets no
  invented identifier.
- [ ] No error or log contains a password, hash, credential, digest, or stack trace.
- [ ] Private-channel content, DM content, and previous versions go only to their confirmed audiences (SRV-5,
  SRV-7, DM-2, MSG-2, ADM-6). There is no "read any server" operation and no conversation listing for
  administrators.
- [ ] Invitations meet SRV-11 to SRV-13, AUTH-14, and ADR 0020 Q7a–Q7j. The encoding is D4.
- [ ] The rate-limit domains meet AUTH-14 and ADR 0020 A8b, A8c, and Q7i, with thresholds chosen under D5.
- [ ] The audited actions meet AUD-1 to AUD-5, DM-2, and ADR 0020 A18a–e. The audit read is read-only and
  instance-administrator-only.
- [ ] Deleted content is absent from every read path (placeholders carry no content), and no operation reads a
  backup or triggers a restore. The restore gate is MSG-7 to MSG-9 and MSG-12, with the ADR 0020 M4b–M4d order.
- [ ] Delivery meets RT-3 to RT-6 and ADR 0020 M1a, M2a, M2c, M3a, and M5a–d.
- [ ] Rendering meets MSG-10 and ADR 0020 M6a–g, with the renderer chosen under D3.
- [ ] Lists paginate by cursor (API-3), with the encoding chosen under D2. Message order follows RT-2, with
  serialization chosen under D6. Pagination tests assume no snapshot isolation.
- [ ] The extension floor is stated as EXT-2. No extension adds a backend operation (EXT-5).
- [ ] The recovery-identification and peer-resolution reads stay proposed, not approved endpoints or disclosure
  rules.
- [ ] S1 to S6 are recorded and classified under "Open questions", and D1 to D6 as delegated.
- [ ] The known-password change meets AUTH-11 and ADR 0020 A15a–e, and no self-service reset or recovery path
  exists.
- [ ] Appointment and demotion meet ADM-9, ADM-10, and ADR 0020 R2a–R2f.
- [ ] No instance-administrator lifecycle operation exists (ADM-8). Session ending meets AUTH-12 and ADR 0020
  A19a–c.
- [ ] No dependency is added or pinned.
- [ ] The tests are specific and hermetic.

## Out of scope

- Registration, sign-in, and session mechanics behind the contract (area 2).
- The role catalogue and permission internals (area 3).
- Event-log, ledger, and restore mechanics, and the Markdown renderer's internals (area 4).
- Packaging, configuration keys, the setup and operator commands, proxy, TLS, CSP, health checks, and backup tooling
  (area 6).
- Frontend extension points (area 7).
- Federation (area 8).
- Agent contracts (`09`; AGT-1 to AGT-19).
- File uploads, voice, video, horizontal scaling, runtime plugins, and GitLab SSO (ARCH-6, ARCH-7).
- Presence, typing indicators, read receipts, reactions, threads, user mentions, search, notifications, and push.

## Open questions

The prefix `S` keeps these distinct from the `Q`, `A`, `R`, and `M` questions in other documents. The status stays
`proposed` until the document is promoted under `docs/README.md`.

Answered by ADR 0016: the handshake presentation, `02` A16, by WS-2; the items under "Delegated choices" are
DOC-2's.

| # | Question | Status |
| --- | --- | --- |
| S1 | Version retirement, WebSocket versioning, and skew handling | S1a deferred; S1b delegated; S1c answered (ADR 0020 O8d) |
| S2 | Error transport: the envelope and status mapping | Delegated (S2a, S2b), within R6h |
| S3 | Pagination and list-ordering details | Delegated (S3a–S3d) |
| S4 | Generation workflow details | Delegated (S4a–S4d) |
| S5 | WebSocket protocol schema and refusal reporting | S5d answered (ADR 0020 A11); S5a–S5c delegated |
| S6 | Deployment configuration | S6a–S6d and S6f answered (ADR 0020 O3d, O3e, O3g, O3a, O7b); S6e delegated |

### Needs the user

Answered by ADR 0020: S1c, S5d, S6a, S6b, S6c (and, from the delegated list, S6d and S6f).

### Deferred until after the first release

- S1a — deprecating and retiring `/api/v1` once a `v2` exists (ADR 0020).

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
  constrained by ADR 0020 R6h, A5, and A11, and by the `503` of restore mode (M4d).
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
- **S5b — Post-upgrade close codes and error frames.** For a revoked session, a replay refusal, and backlog
  overflow ("resync required"). Constrained by ADR 0020 M2c, M3a, and M5c (`stream_ended`).
- **S5c — The wire form of the pre-upgrade handshake refusal.** A status, a body, or both. Constrained by P23 and
  the single undifferentiated refusal (ADR 0020 S5d).
- **S6e — Proxy timeouts and WebSocket keepalive.** Within OPS-2 and WS-8.

## Dev plan

Stages are provisional. D1 to D6 and the ADR 0017 S items are implementation choices, made and recorded at the
stage that needs them. Implementation starts only when the user asks (DOC-1).

1. **Contract skeleton and schema generation.** Enumerate every confirmed operation from the inventory as an
   OpenAPI operation, with a stable `operationId`, explicit request and response models, the security scheme, and
   the error envelope. Emit the artifact deterministically, without a database or network. No business logic.
   Every path sits under `/api/v1`. Relative paths and error mapping follow S2 once recorded.
2. **Generated TypeScript pipeline.** Choose the generator under D1. Generate types and request functions into a
   committed output, and add the CI drift check that names differing files (API-1). Add the frontend import
   boundary. Add no runtime schema-hash or version rejection; any recorded version or hash is S4c's. Add no
   hand-maintained duplicate types.
3. **Error and input conventions.** Implement the S2 envelope and status mapping, and P5 to P8, with the ADR 0020
   A1d token mechanics and input limits. Map the confirmed identifiers, apply R6h (`NotFound` versus `Forbidden`),
   and leave unnamed denials unnamed.
4. **List and history reads.** Implement cursor pagination (API-3; the encoding under D2; the details under S3),
   stable ordering, and message history in RT-2 order (the serialization under D6; control events on their own stream, ADR 0020 M1a). Add
   the refusal and resync rule for an unusable cursor. Keep message content out of list responses the
   authorization rule forbids. Show deleted messages as content-free placeholders (ADR 0020 Q13e).
5. **HTTP operations for confirmed actions.** Implement:
   - registration, sign-in, sign-out, the current-account read, and own-session listing and ending (ADR 0020 A3,
     A4, A5, A6a–c);
   - the known-password change and account self-deletion (A15a–e; Q15a–c);
   - administrator session listing and ending (AUTH-12; A19a–c);
   - server and channel creation, reads, rename, and deletion (Q5a–c, Q9a–c);
   - invitations, including revocation (Q7a–j);
   - leaving, removal, appointment, demotion, and recovery (R2a–g; ADM-14);
   - message send, edit, and delete, DM reads and sends, the DM-access acknowledgement, and read positions (Q12a–c,
     R6e, M6g);
   - the instance-administrator DM view and the audit read (R6b; A18d).

   Each operation calls the area 3 authorization decision and the area 4 write path, and each refusal changes no
   state. Rate-limit thresholds are chosen under D5 and the renderer under D3. Each audited action writes its
   A18e record atomically. Instance-administrator appointment and removal stay outside the contract (ADM-8). The
   recovery-identification and peer-resolution reads stay proposed. Tests T19, T39, T40, T41, T45, T47, T48, and
   T49 to T54.
6. **WebSocket contract.** Implement:
   - the cookie handshake (WS-2) and the origin boundary (ADR 0020 A22a–c);
   - 30-second revalidation and immediate closure of a revoked session (WS-8), and closure of an expiry-only
     session at revalidation (A23a);
   - the S5 frames, including `stream_ended` (M5c) and the "resync required" close (M2c);
   - per-server control and per-account personal streams (M1a);
   - delivery-time authorization (RT-5), with any subscription check never the only gate;
   - the body-free envelope;
   - replay and resync, duplicate handling, and the pre-upgrade refusal.

   A lost access filters only that resource (RT-6; WS-9). Keep the WebSocket free of writes (M2f). Check access at
   subscribe and reconnect as well (M5a), and send instance administrators no live DM events (M5d).
7. **Privacy, deletion, and restore boundary.** Verify that:
   - private channels, DMs, history, and administrator reads expose only the confirmed audiences, and a non-member
     instance administrator has no server content;
   - each audited action writes its record durably and atomically with the action (AUD-3, AUD-4), and no
     operation reads or edits audit records;
   - deleted content is absent from every read path and event payload;
   - no operation reads a backup or triggers a restore;
   - the MSG-7 to MSG-9 and MSG-12 restore gate holds in the ADR 0020 M4d order, with restore mode returning `503`,
     retention enforcement (Q16b), session and invitation invalidation, and the M4i account lock.
8. **Versioning and deployment compatibility.** Report the backend release version for the O8d banner and document
   the compatibility promise; retirement waits for a `v2` (S1a). Add no runtime schema rejection. Keep the committed
   output and the drift check, with any recorded version or hash per S4c. Apply the ADR 0020 O3 deployment rules. Add the additive-change compatibility test
   and the rule that a non-additive change needs a new contract version.
9. **Acceptance.** Run the contract tests across every exposed operation. Confirm that no operation exists for an open or deferred action, and review the final contract
   against the inventory. This pass authorizes no implementation.
