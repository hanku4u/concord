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

Governing decisions: ARCH-1 to ARCH-4, ID-1 to ID-3, AUTH-1 to AUTH-16, WS-1 to WS-9, ADM-1 to ADM-15, SRV-1 to
SRV-14, MSG-1 to MSG-13, DM-1, DM-2, RT-1 to RT-8, AUD-1 to AUD-5, API-1 to API-3, OPS-1 to OPS-3, EXT-1 to EXT-3
and EXT-5 (EXT-4 is superseded), AGT-17 (run-record reads), DOC-1 to DOC-3, the ADR 0020 answers cited below, and
ADR 0021, which wins where it revises ADR 0020 A1d, M4b, or M4c. The subsections below name the IDs each part of the contract
leans on, and record what this area adds.

### Transport, schema, and packaging

- Governing decisions: ARCH-2 (single process), ARCH-3 (PostgreSQL plus the ledger exception), ARCH-4 (HTTP plus
  WebSocket), RT-1 (transactional event log), API-1 (generated, committed TypeScript), API-2 (`/api/v1`, additive
  only), API-3 (cursor pagination), OPS-1 (one package carrying the prebuilt frontend; ADR 0023), and OPS-2
  (single-origin TLS proxy).
- The frontend is still a separate build artifact (ARCH-1) that the proxy serves, so a browser may run a frontend
  build that was not produced with the running backend: a page loaded before an upgrade, a stale exported directory,
  or an extension build from another release tag (`06` P62; `07` P10). Additive compatibility makes that safe
  within one contract version, and only within it.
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
  - A1b: the cookie is persistent, expiring at the 30-day absolute deadline. A1d, as revised by ADR 0021: the CSRF
    token is derived by HMAC from the session identifier and stored nowhere (P8).
  - A5, A11, S5d: one generic sign-in refusal; missing, expired, and revoked sessions are indistinguishable; one
    undifferentiated handshake refusal.
  - A6a–c: at most 10 sessions per account (the 11th sign-in revokes the oldest); an account lists and ends its
    own sessions; sign-out ends only the current one.
  - A8b–d: windows, keying, and `X-Forwarded-For` trust (see "Configuration").
  - A15a–e: the password change re-enters the current password, is serialized per account, and is audited. ADR
    0021: re-entering the current password, for a password change or account deletion, counts against the sign-in
    limit for that username.
  - A9a with ADR 0021: an operator one-time password carries 128 bits, is single-use, and expires 24 hours after
    issuance; a session it opens may only complete the change (P31).
  - A22a–c: origin schemes and normalized exact comparison; invalid configuration stops startup.
  - A23a: an expiry-only session's WebSocket closes within 30 seconds with the revoked-session close code.
- Delegated (ADR 0017): the cookie name suffix (A1a), and the close code (A23c). The token's header (A1c) is `X-CSRF-Token`, chosen at stage 1.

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
  - R2c (ADM-14): an administration page lists the servers that have no member administrator, by name and
    identifier only; recovery lists a server's members and grants Administrator to one, or makes the actor member
    and Administrator of a server with no members.
  - ADM-15 (ADR 0021): only a usable member administrator counts for recovery, so a deactivated or restore-locked
    one does not. Recovery's precondition, no usable member administrator, is read from current state and
    re-checked inside the recovery transaction, and recovery is refused otherwise. ADM-9 refusals still count every
    member administrator.
  - ADM-15a (ADR 0021): recovery cannot grant Administrator to a deactivated or restore-locked member
    (`RecoveryTargetUnusable`); when a server has members but none is usable, the actor may make themselves member
    and Administrator, as for a server with no members.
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
  - SRV-14 (ADR 0021): a member's unaccepted invitations become invalid the moment they leave, are removed, or
    delete their account; server administrators list a server's outstanding invitations (issuer, creation and expiry
    times, never the code) so they can revoke them.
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
  - M4a–M4i (MSG-12), with ADR 0021's write order, anchoring, and restore-required mode: tombstones, the ledger,
    verification, and the restore order.
  - MSG-13 and Q9c (ADR 0021): the ledger also records channel deletion, account deletion, operator deactivation
    and reactivation, instance-administrator grants and revokes, and removing an agent from a channel (AG15);
    deleting a channel deletes every message in it
    and writes one ledger entry for the channel.
  - M6a–g, Q14g: the CommonMark subset, image syntax as an alt-text link, frontend rendering, source-text storage,
    a 4,000-code-point body limit, and no threads, reactions, or user mentions. The renderer is D3.
  - Q12a–c: one reused conversation per pair, self-messaging allowed, private per-account read positions.
  - Q13c–e, M5d: no administrator edit, no administrator DM deletion, a content-free "Message deleted"
    placeholder, and no live DM events for instance administrators.

### Agents

- Governing decisions: AGT-21 (who lists the registered agents), AGT-22 (the run-record page), AGT-23 (acknowledgements
  end with the account), AGT-24 (an acknowledgement names the notice it covers), AGT-3 (server administrators assign
  agents to channels, never DMs), AGT-9 (agents are not accounts), AGT-10 (tags), AGT-12 (reply deletion, no editing),
  AGT-13 and AGT-20 (external badge, details, and the first-use notice), AGT-14 and AGT-18 (transient signals), AGT-17
  (run records and their readers); MSG-13 and ADR 0021 AG15 (assignment removal is ledgered). `09-backend-agents.md`
  owns agent behaviour; this document owns the operations, frames, and identifier transport below.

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
| **Deletion ledger** | The external, independently protected record a restore reapplies (MSG-7, MSG-8, MSG-12, MSG-13). ADR 0020 M4b–M4d, as revised by ADR 0021, fixes its format, contents, and procedure; area 4 specifies them. |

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
- the operator password reset, `concord account reset-password` (ADR 0020 A9a; its one-time password per ADR 0021);
- account deactivation and reactivation by an operator (ADR 0020 Q15a);
- backup, restore, and ledger pruning, `concord restore` and `concord ledger prune` (MSG-8; ADR 0020 M4b, M4d);
- defining, registering, and configuring agents, which are build-time code and operator configuration (AGT-1,
  AGT-2, AGT-6), and listing them with `concord agents list` (`06` P57; `09` P2);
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
| Register | A visitor, only after setup completes, with an `Origin` that exactly matches the approved origin. Takes a username, a password, and an optional display name, and nothing else; signs the new account in. Creates no membership (AUTH-13). | `POST /…/registrations` | `UsernameAlreadyTaken`; `UsernameInvalid`; `UsernameReserved`; `DisplayNameInvalid`; `PasswordTooShort`, `PasswordTooLong`, `PasswordTooCommon`; `OriginNotApproved`; `SetupRequired` before setup completes | ADR 0020 A2a–c, A3, A4, A7a–d, Q2a–c, Q3b, A1d, A10c; `06` |
| Sign in | A visitor with a local username and password, with an exactly matching `Origin`. Creates a server-side session; an 11th concurrent session revokes the oldest. A locked or deactivated account is refused the same way. | `POST /…/sessions` | `InvalidCredentials`, one generic refusal for every cause; `OriginNotApproved` | ADR 0020 A5, A6a, A8b, A1d, M4i, Q15a |
| Sign out | A session holder, including one restricted under P31. Ends only the current session; a repeat is harmless (`02` P14). | `DELETE /…/session` | None named | ADR 0020 A6c, A21b |
| List one's own sessions | **ADR 0020.** A session holder. Returns creation time, last use, and a coarse client description for each of the account's sessions; never a credential or digest. | `GET /…/account/sessions` | None named | ADR 0020 A6b |
| End one of one's own sessions | **ADR 0020.** A session holder, for a session of the same account. This is "sign out everywhere else" (A6c). The ended session's WebSocket closes (WS-8). | `DELETE /…/account/sessions/{session}` | None named | ADR 0020 A6b, A6c |
| End another account's sessions | An instance administrator, after a confirmation step in the administration page. Ends one session or all of the account's sessions, including another instance administrator's. Audited without any session value, and never touches the password (AUTH-12). | `DELETE /…/accounts/{account}/sessions[/{session}]` | `Forbidden` (`02` A19d, chosen at `02` stage 7); `NotFound` (R6h) | ADR 0020 A19a–c, A18e |
| List another account's sessions | **Supporting, ADR 0020.** An instance administrator, to choose the session A19a ends. Same fields as the own-session list. | `GET /…/accounts/{account}/sessions` | `Forbidden`; `NotFound` (R6h) | ADR 0020 A19a |
| Change a known password | A signed-in account that re-enters its current password, including a session opened with an A9a one-time password (P31). Carries the synchronizer token. Ends the account's other sessions and keeps the current one (AUTH-11); the current session continues under a new session identifier and credential, so its CSRF token changes (ADR 0021 A1d; reissue mechanism delegated, DOC-2); counts as authenticated use; serialized per account; audited; writes a ledger password-change entry (MSG-12). Each re-entry counts against the sign-in limit for that username (ADR 0021). Also completes the change A9a requires. | `POST /…/account/password` | `CurrentPasswordIncorrect`; `PasswordTooShort`, `PasswordTooLong`, `PasswordTooCommon`; `rate_limited` | ADR 0020 A15a–e, A7d, A9a, M4i; ADR 0021 A1d and re-entry limit; HTTP shape `02` A15f, chosen at `02` stage 8 |
| Delete one's own account | **ADR 0020.** A session holder that re-enters its password; the re-entry counts against the sign-in limit for that username (ADR 0021). Refused while the account is the sole member administrator of any server (ADM-9). Ends memberships, invalidates the account's unaccepted invitations (SRV-14), keeps messages attributed to "Deleted account", leaves DMs to the other participant read-only (ADR 0021 Q15d), removes sessions and credentials so every one of its WebSockets closes (WS-8), deletes its agent-notice acknowledgements (AGT-23), clears the display name, and writes a ledger entry (MSG-13); the username is never reused. | `DELETE /…/account` | `ServerRequiresAdministrator`; `InstanceAdministratorDeletionForbidden` while holding instance-administrator authority; `CurrentPasswordIncorrect` (proposed reuse from `02`); `rate_limited` | ADR 0020 Q15a–c; ADM-8; ADR 0021 |
| Change one's own display name | A session holder, for its own account only; no account may change another's (`01`). The value follows Q3b; an empty value restores the username default (delegated, DOC-2). | `PATCH /…/account` | `DisplayNameInvalid` | ADR 0020 Q3a, Q3b; `01` |
| Acknowledge the DM-access notice | **ADR 0020.** A session holder. Records that the account acknowledged "Instance administrators can read direct messages. Each access is recorded." Required before the account's first DM send. | `POST /…/account/notice-acknowledgements` | None named | ADR 0020 R6e |
| Acknowledge an external agent's first-use notice | A session holder, for a registered agent. The request carries the disclosure fingerprint of the notice the client showed, taken from the agent's details; the backend compares it with the agent's current external set, which it reads from its configuration (P5), and records the acknowledgement only when they match (AGT-24); the fingerprint's form is delegated (DOC-2). Acknowledging an internal agent succeeds and records nothing (delegated, DOC-2). | `POST /…/account/agent-acknowledgements/{agent}` (illustrative), with the fingerprint in the body | `AgentNotFound`; `AgentDisclosureChanged` when the fingerprint is not the current one, with nothing recorded | AGT-13, AGT-20, AGT-24; `09` P16 |
| Read the current account | **Supporting.** A session holder, including one restricted under P31, which the read reports. Returns the account the session names, the session's derived CSRF token in the body (ADR 0021 A1d; the same token on every read of that session), whether the DM-access notice is acknowledged, the account's agent acknowledgements, each naming the agent and the disclosure fingerprint it covered (`09` P16), the backend release version (D7), and a boolean for the caller's own instance-administrator authority, read from current state on each request (UI-1; additive, API-2; pending, `10` stage 1). The client shows an agent's notice when no acknowledgement carries that agent's current fingerprint. | `GET /…/session` | One unauthenticated refusal for a missing, expired, or revoked session | ADR 0020 A11, Q3, R6e, O8d; ADR 0021 A1d; AGT-13, AGT-24; UI-1 |
| Read the instance's public setup state | **Supporting.** A visitor. Reports whether registration is open, and may carry the instance display name (Q1b). It never carries the release version (D7). | `GET /…/instance` | None named | ADR 0020 A10c, A2c, Q1a, Q1b |
| Read the backend release version | **Supporting, ADR 0020.** A session holder. The frontend compares it with its own and shows a "please reload" banner on a difference; nothing is refused. It is carried only by the current-account read and the `hello` frame, never by an unauthenticated response or a health endpoint, so a visitor cannot fingerprint the release (D7; O7b). | Field of the current-account read and of `hello` | None | ADR 0020 O8d, S1c; D7 |

The frontend needs the current-account read before it can render. That read creates no authority and returns no
session material other than the CSRF token, which is not a credential.

**P31 — A one-time-password session may only finish the change (ADR 0020 A9a; ADR 0021).** A session opened with
an operator one-time password may make exactly three requests: the current-account read (it supplies the CSRF token
the change needs), the known-password change, and sign-out. Every other HTTP request is refused with
`PasswordChangeRequired` and changes nothing, and a WebSocket handshake under that session is refused as
`handshake_refused`. The allowed set is the minimum that makes A9a's required change reachable; it is recorded as a
delegated mechanism (DOC-2); `02` P38 states the same rule. The change ends the restriction. An expired or
already-used one-time password fails sign-in with `InvalidCredentials` (A5).

`SetupRequired` (`06`) refuses registration until `concord setup` completes (AUTH-13). The setup-state read is not the setup
action: it only reports whether setup has completed. Registration and sign-in carry no CSRF token because no session
exists yet; the exact `Origin` match protects them (ADR 0020 A1d). The password identifiers name the failed rule
(ADR 0020 A7d); they and `CurrentPasswordIncorrect`, `PasswordChangeRequired`, and `OriginNotApproved` are `02`'s.
The username and display-name identifiers are `01`'s (ADR 0020 Q2b, Q3b).

### Servers, channels, and members

| Action | Actor and check | Proposed call shape | Confirmed refusals | Decided by |
| --- | --- | --- | --- | --- |
| Create a server | An instance administrator on the resource's instance (ADM-7, SRV-1, SRV-2). Requires a name of 1–100 code points, not unique, and the first channel's name (suggested `general`; non-private). Unlimited. | `POST /…/servers` | `ServerCreationForbidden`; `ServerNameInvalid`; `ChannelNameInvalid` | ADR 0020 Q5a, Q5b, Q9a, Q9b; `01` T16 |
| List servers the account can see | **Supporting.** A current member. Returns the account's servers; a non-member instance administrator sees none. | `GET /…/servers` | None named | ADR 0020 R6b |
| Read a server and its roster | **Supporting for the roster.** A current member. The roster shows each display name with its `@username`. A non-member instance administrator is refused. | `GET /…/servers/{server}` | `NotFound` for a non-member | ADR 0020 Q3c, R6h |
| Rename a server | **ADR 0020.** A server administrator. A member who is not one gets `Forbidden`. | `PATCH /…/servers/{server}` | `ServerNameInvalid`; `Forbidden`; `NotFound` for a non-member | ADR 0020 Q5a, Q5c, R1a, R6h |
| Delete a server | **ADR 0020.** A server administrator, who types the server's name to confirm; the backend checks the typed name, carried in the request body. Deletes every message under MSG-4, invalidates its invitations, records the deletion in the ledger, and is audited. | `DELETE /…/servers/{server}` | `ServerNameConfirmationMismatch`; `Forbidden`; `NotFound` for a non-member | ADR 0020 Q5c, M4b, A18a; ADR 0021 ledger write order |
| Create a channel, private or non-private | Any current member (SRV-3). Name of 1–80 characters from `a–z`, `0–9`, `-`, `_`, unique in the server ignoring case. Privacy is fixed at creation. A non-member instance administrator is refused. | `POST /…/servers/{server}/channels` | `ChannelNameInvalid`; `ChannelNameTaken`; `NotFound` for a non-member | ADR 0020 Q9a, R4i |
| List a server's channels | **Supporting.** A current member. Returns the channels the account can see, alphabetically. | `GET /…/servers/{server}/channels` | `NotFound` for a non-member | ADR 0020 Q9a |
| Read a non-private channel | Any current member (SRV-4). A non-member instance administrator is refused. | `GET /…/channels/{channel}` | `NotFound` for a non-member | ADR 0020 R6h |
| Read a private channel | The audience in SRV-5, including a member instance administrator. SRV-7 limits revocation. A newly added member sees the full current history. A creator whose access is revoked is outside the audience and gets `NotFound` like any other caller outside it. | `GET /…/channels/{channel}` | `NotFound` for a caller outside the audience | ADR 0020 R4f, R6h |
| Rename or delete a channel | **ADR 0020.** A server administrator, or the creator while the creator has access. Deleting the last channel is refused (SRV-2). Deletion deletes every message in the channel under MSG-4, removes its assignments and grants, writes one ledger entry for the channel (ADR 0021 Q9c; MSG-13), and is audited. Every channel view carries the caller's own can-manage flag for exactly this test (UI-6; ADR 0026), read from current state and never naming the creator; additive (API-2), built at `10` stage 5. | `PATCH`/`DELETE /…/channels/{channel}` | `LastChannelDeletionForbidden`; `ChannelNameInvalid`, `ChannelNameTaken` on rename; `Forbidden`; `NotFound` | ADR 0020 R4g, R6o; ADR 0021 Q9c |
| Manage private-channel access (add or remove a member) | Per SRV-6: the creator while it has access, or a server administrator. An added member cannot manage access. A non-member instance administrator cannot. Audited. | `POST`/`DELETE /…/channels/{channel}/access/{account}` | `NotAMember` for a non-member target; `Forbidden`; `NotFound` (`01` stage 3) | ADR 0020 R4b, R4e, R6o |
| Revoke or restore the creator's access | A server administrator, subject to SRV-7. A creator who lost administrator status becomes subject to revocation from that moment. Revocation leaves the creator's messages in place. Audited. | `POST`/`DELETE /…/channels/{channel}/creator-access` | `Forbidden` for a creator who is a server administrator; `NotFound` (`01` stage 3) | ADR 0020 R4d, R4j, R6o |
| Read a private channel's access list | **ADR 0024.** The creator while their access stands, or a server administrator of the channel's server (UI-2; SRV-6, SRV-7). Returns the grantees (display name and `@username`), the creator, and whether the creator's access is revoked; no content. Additive (API-2); built at `10` stage 5. Its refusal for a non-private channel is delegated (DOC-2): `NotFound`, as the channel's access-management operations answer, so it discloses no more than the channel's visibility. | `GET /api/v1/channels/{channel}/access` (`readChannelAccess`) | `NotFound` for a caller who cannot see the channel; `Forbidden` for one who can (R6h) | UI-2; ADR 0020 R6h |
| List the registered agents | A server administrator of any server, or an instance administrator, member or not (AGT-21); server administrators use it to choose an agent to add. Each entry is the agent's details: identifier, display name, description, the "External" mark, the model provider, and every service destination by name, each with its inside or external mark, and the disclosure fingerprint of that external set (`09` P16; AGT-24); never a credential, endpoint secret, or run data. | `GET /…/agents` (illustrative) | `Forbidden` for any other account (`03`) | AGT-21; AGT-3, AGT-13, AGT-20 |
| List a channel's agents | **Supporting.** Whoever can see the channel. Returns the agents assigned to it, each with the same details as the registered-agent list, so every member who can see the channel sees which assigned agents are external (`09` P16). | `GET /…/channels/{channel}/agents` (illustrative) | `NotFound` for a caller who cannot see the channel | AGT-13, AGT-20 |
| Add or remove an agent in a channel | A server administrator (AGT-3), for any channel of the server, private included; never a direct-message conversation. Writes `agent.assigned` or `agent.unassigned` on the server-control stream in the same transaction; adding a present assignment or removing an absent one succeeds with no event (`09` P4). Removal writes a ledger entry (MSG-13; ADR 0021 AG15). Adding grants no person access to the channel (SRV-5). | `PUT`/`DELETE /…/channels/{channel}/agents/{agent}` (illustrative) | `AgentAssignmentForbidden`; `AgentNotFound`; `AgentDirectMessageUnsupported` for a direct-message conversation; `NotFound` for a caller who cannot see the channel | AGT-3; ADR 0021 AG15; `03`; `09` P4 |
| Leave a server | The member themselves. Refused under ADM-9. Clears any private-channel grant at once and invalidates the member's unaccepted invitations (SRV-14). | `DELETE /…/servers/{server}/membership` | `ServerRequiresAdministrator` | ADR 0020 R4e; SRV-14; concurrency delegated (DOC-2) |
| Remove a member | A server administrator, with no reason required (ADM-12), and not themselves (they leave instead). Refused under ADM-9. Clears grants at once and invalidates the removed member's unaccepted invitations (SRV-14). Audited. | `DELETE /…/servers/{server}/members/{account}` | `MemberRemovalForbidden` (also for self-removal); `ServerRequiresAdministrator`; `NotAMember` for a non-member target | ADR 0020 R6f, R4e, R4h, R6o; SRV-14 |
| Appoint a server administrator | Any server administrator (ADM-10), after confirming in the interface. Takes effect immediately with no acceptance step. Audited. | `POST /…/servers/{server}/administrators` | `NotAMember` for a non-member target | ADR 0020 R2a, R2f |
| Demote a server administrator to Member | Any server administrator (ADM-10), including self-demotion and demotion of the creator, after confirming. The target learns through the membership event. Demoting a member instance administrator changes no authority. Refused under ADM-9. Audited. | `DELETE /…/servers/{server}/administrators/{account}` | `ServerRequiresAdministrator`; `NotAMember` for a non-member target | ADR 0020 R2a, R2b, R2d, R2f, R6g, R6h |
| Identify servers that need recovery | **ADR 0020.** An instance administrator. Lists the servers with no usable member administrator (ADM-15), by name and identifier only, without granting membership, channel, message, or history access. | `GET /…/admin/servers-needing-recovery` | `Forbidden` for an account without instance-administrator authority (`03`) | ADR 0020 R2c; ADR 0021 ADM-15 |
| List members for recovery | **ADR 0020.** An instance administrator, member or not, for a server that has no usable member administrator (ADM-15). Returns the server's current members by display name and username only, with no content. | `GET /…/servers/{server}/recovery/members` | `RecoveryNotRequired` when a usable member administrator exists; an account without instance-administrator authority gets `NotFound` when it is not a member of the server and `Forbidden` when it is (R6h; `03`) | ADR 0020 R2c; ADR 0021 ADM-15 |
| Recover a server with no administrators | An instance administrator, member or not (ADM-11, ADM-14). Precondition: the server has no usable member administrator, read from current state and re-checked inside the recovery transaction (ADM-15). Grants Administrator to one picked current member, who must be usable: a deactivated or restore-locked pick is refused (ADM-15a). On a server with no members, or with members of whom none is usable, the actor may make themselves its member and Administrator, the only cases recovery confers membership; a self-join while a usable member exists is refused. Target usability is re-checked in the same transaction. Leaves only the new position, any membership the self-join created, and the audit record. | `POST /…/servers/{server}/recovery` | `RecoveryNotRequired` when the precondition fails, with no state change; `RecoveryTargetUnusable` for a deactivated or restore-locked pick or a self-join while a usable member exists, with no state change; `NotAMember` for a picked account that is not a current member; a non-instance-administrator gets `NotFound` (non-member) or `Forbidden` (member) (R6h) | ADR 0020 R2c, R2g, A18a; ADR 0021 ADM-15, ADM-15a |

ADM-9 refusals apply wherever an operation would leave no member administrator. How concurrent attempts are kept
from both succeeding is an implementation choice within the invariant. There is no role change other than
appointment, demotion, and recovery (ADR 0020 R2e, R2g), and the ladder cannot be edited (R1d).

A deactivated or restore-locked member administrator does not make a server ineligible for recovery (ADM-15), but
it still counts for ADM-9 refusals, so recovery never coexists with a route that removes the last member
administrator. The identify list is the only server listing an instance administrator gets; it carries no content.
`RecoveryNotRequired` is `01`'s delegated name (DOC-2), and `RecoveryTargetUnusable` is `01`'s name from ADR 0021
ADM-15a.

### Invitations and membership entry

| Action | Actor and check | Proposed call shape | Confirmed refusals | Decided by |
| --- | --- | --- | --- | --- |
| Issue an invitation | Any current server member (SRV-10), at most 20 per account per hour. A non-member instance administrator is refused. Returns the code once, as a bare value and as a link carrying it in the URL fragment. | `POST /…/servers/{server}/invitations` | `NotFound` for a non-member; `InvitationIssuanceLimitReached` (category `rate_limited`) | ADR 0020 Q7a, Q7b, Q7d, Q7i; encoding is D4 |
| List a server's outstanding invitations | **ADR 0021.** A server administrator. Returns each unaccepted, unexpired, unrevoked invitation's identifier, issuer, creation time, and expiry time, never the code or its digest. A member who is not a server administrator gets `Forbidden`. | `GET /…/servers/{server}/invitations` | `Forbidden`; `NotFound` for a non-member | SRV-14 |
| Revoke an invitation | **ADR 0020.** The issuer, or any server administrator. Another member gets `Forbidden`. | `DELETE /…/invitations/{invitation}` | `Forbidden`; `NotFound` | ADR 0020 Q7e |
| Accept an invitation | Any authenticated account holding a valid, unused, unrevoked code, looked up by its SHA-256 digest (SRV-11, SRV-12). Limited by source and by account over 15 minutes (AUTH-14). A refusal does not consume the code; of two racing acceptances, the first commit wins. | `POST /…/invitation-acceptances`, with the code in the request body | `InvitationExpired`; `InvitationAlreadyUsed`; `InvitationRevoked` (also for an invitation SRV-14 invalidated, `01`); `InvitationNotFound` for an unknown or malformed code, counted against the limit; `AlreadyMember`; `rate_limited` | ADR 0020 Q7c, Q7f, Q7j, A8b; thresholds D5; identifiers for other refusals delegated (Q7l) |
| Rejoin after leaving or removal | A new valid invitation. The account starts at Member (SRV-9), with no earlier grant or creator entitlement. | Same as acceptance | Invitation errors | ADR 0020 R4e |

The frontend reads the code from the link's fragment and sends it in the acceptance body; the fragment never reaches
a server or `Referer`, and a path or query string is exactly what a proxy logs (SRV-13; ADR 0020 Q7d). An
invitation response never returns the code again after issuance, because only the digest is stored.

### Messages, history, and direct messages

| Action | Actor and check | Proposed call shape | Confirmed refusals | Decided by |
| --- | --- | --- | --- | --- |
| Read current channel messages | Whoever can see the channel. A deleted message appears as a content-free "Message deleted" placeholder with author and time, from its tombstone. Agent replies carry the P32 author and reply link. | `GET /…/channels/{channel}/messages` | Not named | ADR 0020 Q13e, M4a; `09` P3, P11 |
| Send a channel message | Whoever can see the channel. Authorized before any write or event (RT-7). The body is Markdown source text of at most 4,000 code points. A message tagging assigned agents is checked for the author's disclosure acknowledgements and writes its run requests in the same transaction (`04` P4); runs report back only through the P33 frames, never in this response. | `POST /…/channels/{channel}/messages` | `MessageTooLong` over the limit; `AgentDisclosureNotAcknowledged` when a tagged external agent's current notice is unacknowledged, with nothing written | ADR 0020 M2f, M6e–g; `01`; AGT-10, AGT-13; `09` P6, P7, P16 |
| Edit one's own message | The author, before 24 hours (MSG-1). An edit that loses a race to a delete gets `not_found`. No administrator may edit another account's message, and no one edits an agent reply (AGT-12). An edit never starts a run (AGT-10). | `PATCH /…/messages/{message}` | `EditWindowExpired`; `MessageTooLong`; `AgentReplyNotEditable` for an agent reply | ADR 0020 Q13c, M4e; transport delegated (Q13a); AGT-12; `09` P13 |
| Delete one's own message | The author. No time limit is stated. | `DELETE /…/messages/{message}` | None named | ADR 0020 M4a, M4e |
| Delete another member's server message | A server administrator, including a member instance administrator (MSG-6). A non-member instance administrator is refused. Audited. For an agent reply, the tagging user may also delete it, and auditing follows `09` P13 (AGT-12). | `DELETE /…/messages/{message}` | `Forbidden` for any other member (`03`) | ADR 0020 R6m; AGT-12; `09` P13 |
| View previous versions of a server message | A server administrator, including a member instance administrator (MSG-2). Audited. | `GET /…/messages/{message}/versions` | Not named | ADR 0020 Q16b |
| Start or read a 1:1 conversation | Any registered account (DM-1). The start names the peer by its case-insensitive username in the request body (Q2a); an unknown or deleted username gets `NotFound`. Each pair has exactly one conversation, which a repeat start, from either side, returns rather than creating another; an account may message itself. Starting a conversation, and resolving a peer, is limited to 30 per account per hour (configurable; ADR 0021); over the limit gets `rate_limited`. | `POST /…/conversations`; `GET /…/conversations/{conversation}` | `NotFound` | ADR 0020 Q12a, Q12b |
| List one's own conversations | **ADR 0020.** A session holder. Returns only the conversations it takes part in, each with the other participant (display name and `@username`) and the last activity time, never content. | `GET /…/conversations` | None named | ADR 0020 Q12a, Q3c |
| Resolve a peer account for a direct message | **ADR 0027 (UI-7).** Any signed-in account, by exact username only; there is no prefix, partial, or bulk lookup. Returns the opaque account identifier, display name, and `@username`, no conversation content, and no authority. An unknown username or a deleted account gets `NotFound`. Starting a conversation, and resolving a peer, is limited to 30 per account per hour (configurable; ADR 0021); over the limit gets `rate_limited`. | `GET /api/v1/accounts/by-username/{username}` (`resolveAccount`, built at `10` stage 7) | `NotFound` | ADR 0020 Q2a, Q3c |
| Read current direct-message contents | A participant. | `GET /…/conversations/{conversation}/messages` | Not named | DM-1 |
| View a DM as an instance administrator | **ADR 0020.** An instance administrator, who names the two accounts; there is no listing or search of conversations. Read over HTTP only. Every attempt is audited, including one that names a pair with no conversation (outcome "denied", A18e), so probing which pairs have talked leaves a record. | `GET /api/v1/admin/direct-messages?accounts={a},{b}` (`viewDirectMessages`, built at `04` stage 9; account identifiers, never content or secrets) | Not named | ADR 0020 R6b, M5d; DM-2 |
| Send a direct message | A participant who has acknowledged the DM-access notice. | `POST /…/conversations/{conversation}/messages` | `DirectMessageNoticeNotAcknowledged` (`03`) before acknowledgement, with nothing written; `ConversationReadOnly` when the other participant deleted their account (ADR 0021 Q15d); `MessageTooLong` | ADR 0020 R6e, M6g |
| Read or set one's own read position | **ADR 0020.** The account itself, for a channel it can see or a conversation it takes part in. Never returned to another account; there are no read receipts. | `GET`/`PUT /…/channels/{channel}/read-position`; `…/conversations/{conversation}/read-position` | Not named | ADR 0020 Q12c |
| View previous versions of a direct message | An instance administrator only (MSG-2). Audited. | `GET /api/v1/messages/{message}/versions` (`readMessageVersions`, the server messages' operation; built at `04` stage 9) | Not named | ADR 0020 Q16b |
| Subscribe to channel, server-control, or account events | Whoever can see the stream. Checked at subscribe and reconnect, and each event is authorized at delivery (RT-5). | WebSocket subscribe | `stream_ended` on lost access | ADR 0020 M1a, M5a, M5c |
| Subscribe to conversation events | A participant only; instance administrators receive no live DM events. | WebSocket subscribe | Not named | ADR 0020 M5d |
| Replay from a cursor | Whoever may see the stream. The client holds the cursor; it must be within the 7-day event retention, otherwise the client resyncs over HTTP (RT-3). | WebSocket replay, or subscribe with a cursor | `ReplayUnavailable` (name delegated, M2e) | ADR 0020 M2a, M3a |

`EditWindowExpired` is a confirmed domain error. Its status and body are S2's (delegated). A refused send, edit, or
delete changes no state and writes no event (`04`, "Errors"). Event payloads carry no body (RT-4), so a client
fetches missed content over HTTP.

These pairs share one proposed operation, with different authorization rather than two routes:

- deleting one's own message, an administrator deleting another member's server message, and the tagging user
  deleting an agent reply;
- reading a channel as a member, and reading it as an administrator.

An audited action's record is not part of the HTTP or WebSocket response (AUD-1, AUD-2). The DM-access notice's
wording and placement are a product surface (ADR 0020 R6e); the contract carries only its acknowledgement.

**P32 — A message author is an account or an agent (`09` P3, P11, P21; `04` P22).** Every message, tombstone, and
`message.created` payload names its author as one of two kinds: an account (opaque identifier, display name, and
`@username`), or an agent (its identifier, display name, an agent marker for the "Agent" badge, and a "removed"
marker when the agent is no longer in the build). An agent author carries no account identifier, and the event's
`actor_account_id` is empty. An agent reply also carries a reply link naming the tagging message, which a page or
event resolves like any message reference, to the tombstone once that message is deleted. Field names and the
discriminator's spelling are delegated (S5a for frames; DOC-2 for HTTP models), and the discriminated form is one
generated type, never two parallel message types.

### Administration

| Action | Actor and check | Proposed call shape | Confirmed refusals | Decided by |
| --- | --- | --- | --- | --- |
| Read audit records | **ADR 0020.** An instance administrator, read-only, paginated by cursor. Reading is not itself audited. Records carry the A18e fields and never content, credentials, or session values. | `GET /api/v1/admin/audit-records` (`listAuditRecords`, built at `10` stage 7; `cursor`, `limit`; newest first by S3c) | Not named | ADR 0020 A18d, A18e |
| Read every agent run record | An instance administrator, member or not, read-only, paginated by cursor. Each run record carries the `09` P17 fields with its tool-call records, and never a prompt, argument, result, message content, or credential. | `GET /…/admin/agent-runs` (illustrative) | `Forbidden` for an account without instance-administrator authority (`03`) | AGT-17; `03`; `09` P17 |
| Read a server's agent run records | A server administrator of that server, for the server's channels, private ones included; same fields and paging as above. These two reads back the AGT-22 run-record page (`07` P51), which adds no operation. | `GET /…/servers/{server}/agent-runs` (illustrative) | `Forbidden` for a member who is not a server administrator; `NotFound` for a non-member (R6h) | AGT-17; `03`; `09` P17 |

The confirmed instance-administrator powers in this inventory are:

- creating a server;
- the DM view by naming two accounts, and DM previous versions;
- listing and ending another account's sessions;
- server-administrator status where the administrator is a member;
- recovery, including the list of servers needing it and the recovery member list (ADM-15);
- reading audit records;
- reading every agent run record (AGT-17), shown on the run-record page (AGT-22);
- listing the registered agents (AGT-21).

Instance administrators have no other power (ADR 0020 R6b). The contract must not expose a general "read any
server" operation, any listing or search of conversations, any in-product appointment or removal of instance
administrators, or any password set, reset, or recovery.

An account names its DM peer by the case-insensitive username (ADR 0020 Q2a). A username lookup confirms only that
the exact username exists, the same disclosure registration already makes (ADR 0020 A5). The contract must not
expose or imply an account directory, a username search or prefix match, or a conversation listing for
administrators. Account identifiers are opaque and not sequential (D8), so they cannot be walked. A participant
lists only its own conversations (ADR 0020 Q12a).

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
| Define, register, or configure an agent in-product | Agents are build-time code; providers, destinations, and credentials are operator configuration | AGT-1, AGT-2, AGT-6; EXT-5 |
| Add an agent to a direct-message conversation | Not in the first release | AGT-3 |
| Edit an agent reply | Never granted | AGT-12 |
| Confirm, approve, or cancel an agent's tool call | No confirmation step exists | AGT-17 |
| Read a run's prompt, arguments, results, or output | Never recorded | AGT-17; `09` P17, P18 |
| Set an agent usage limit or budget | Concord sets none | AGT-15 |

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
The identifier form is 22 base64url characters over 128 random bits (`01` Q4a, chosen at `03` stage 1), not
sequential or otherwise enumerable (D8), and remote identities are deferred (Q4b). The contract may treat the
instance as implied by the session and deployment, but must not bake in a local numeric identifier that a later
federation would break (ID-1).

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
- an invitation code as an opaque value in the acceptance body (Q7d);
- a peer username to start a conversation (Q2a).

Other request fields are only the inputs the inventory names for an operation: the current and new password, the
first channel's name, a channel's privacy flag, a picked member, an opaque identifier, a read position, or a cursor.
The contract must not add a required field that neither this list nor an inventory row names.

**P7 — Validation failures never change state and never echo secrets.** Each of these produces a validation error
and no state change: a malformed body, an unknown field, an out-of-range value, or an invalid identifier. No error,
log, or response ever contains a password, a session credential, a digest, or a password hash (`02` P2, P5, P35;
AUTH-4).

**P8 — State-changing requests carry the synchronizer token (AUTH-8; ADR 0021 A1d).** The token is
`HMAC-SHA256(server CSRF secret, session identifier)`: 256 bits, the secret from the secret channel (ADR 0020 O2c),
and the identifier the stored session row's id, never the credential. Nothing about the token is stored. Every
current-account read of a session returns the same token in its body, so every tab works. Every `POST`, `PUT`,
`PATCH`, and `DELETE` carries it in a request header, sign-out and password change included; safe reads do not.
Validation recomputes it and compares in constant time. A new session gets a new token, so it rotates at sign-in
and at a password change; rotating the server secret invalidates every token, and the next read issues fresh ones.
Registration and sign-in instead require an `Origin` exactly matching the approved origin. The header is `X-CSRF-Token` (A1c)
and the refusal is `CsrfTokenInvalid` (403; A1e), both chosen at stage 1.

**P9 — The first release defines no client-supplied idempotency key.** A client must not automatically retry a
write whose outcome it did not observe, because a retry may create a duplicate. This is a recorded limitation, not
a claim that duplicates are prevented. Later idempotency keys are not decided here.

### State, conflicts, and concurrency

A write responds with the resulting resource or a minimal acknowledgement. The exact body is a per-operation
proposal.

The confirmed invariants produce these conflicts:

| Refused request | Identifier |
| --- | --- |
| Leaving, removal, demotion, or account deletion that would leave no member administrator (ADM-9); the single ADM-9 identifier | `ServerRequiresAdministrator` |
| Deleting the last channel | `LastChannelDeletionForbidden` |
| Accepting an invitation twice | `InvitationAlreadyUsed` |
| Accepting an invitation to a server the account already belongs to (the code is not consumed) | `AlreadyMember` |
| Editing at or after 24 hours | `EditWindowExpired` |
| Editing a message whose delete committed first | `NotFound` |
| Deleting an account that is the sole member administrator of a server | `ServerRequiresAdministrator` |
| Creating or renaming a channel to a name the server already uses, ignoring case | `ChannelNameTaken` |
| Accepting a revoked or SRV-14-invalidated invitation | `InvitationRevoked` |
| Recovering a server that has a usable member administrator (ADM-15) | `RecoveryNotRequired` |
| Recovery picking a deactivated or restore-locked member, or self-joining while a usable member exists (ADM-15a) | `RecoveryTargetUnusable` |
| Sending in a DM whose other participant deleted their account | `ConversationReadOnly` |
| Registering before setup completes | `SetupRequired` |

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

These names are final (S2a, closed at stage 1). A refused handshake happens before any frame
exists and carries one undifferentiated refusal (ADR 0020 S5d).

### Categories

| Category | Meaning | Typical cause |
| --- | --- | --- |
| `unauthenticated` | No usable session, or an expired or revoked one | Missing cookie, expiry, sign-out, revocation. One client-visible outcome, `SessionRequired`; the cause is logged server-side only (ADR 0020 A11) |
| `forbidden` | A valid session whose account can see the resource but lacks the permission (ADR 0020 R6h) | A member who is not an administrator renaming the server; a send before the DM-access notice, or a tagged external agent's notice, is acknowledged; a one-time-password session making any request but those P31 allows. A creator whose private-channel access was revoked cannot see the channel and gets `not_found` |
| `not_found` | Absent, or not visible to the caller (ADR 0020 R6h) | A non-member acting on a server, an unadded member on a private channel, a non-participant on a conversation |
| `conflict` | Conflicts with current state or an invariant | `ServerRequiresAdministrator`, `LastChannelDeletionForbidden`, `InvitationAlreadyUsed`, `InvitationExpired`, `AlreadyMember`, `UsernameAlreadyTaken`, `RecoveryNotRequired`, `RecoveryTargetUnusable`, `AgentDisclosureChanged` |
| `validation_failed` | Malformed, or violates a confirmed input rule | Unknown field, bad identifier, invalid body, a name or body outside its ADR 0020 limits, a rejected password |
| `rate_limited` | A registration, sign-in, invitation-acceptance, invitation-issuance, or conversation-start limit was reached, including a current-password re-entry counted against the sign-in limit and a peer resolution counted against the conversation-start limit (30 per account per hour, configurable; AUTH-14; ADR 0020 Q7i; ADR 0021) | Source from `X-Forwarded-For` through trusted proxies (A8c); the refusal is `RateLimited` with a `Retry-After` header (A8g, chosen at stage 1), and invitation issuance keeps `InvitationIssuanceLimitReached` |
| `replay_unavailable` | A WebSocket cursor is outside retention or otherwise unusable | A cursor older than the 7-day retention (ADR 0020 M3a); the name is delegated (M2e) |
| `internal` | A server failure with no safe detail | Database or event-log failure, or `AuditWriteFailed` (AUD-4). No stack trace is returned |
| `handshake_refused` | A handshake refused before the upgrade | Missing or invalid session, unapproved origin, missing or malformed `Origin`, all undifferentiated (ADR 0020 S5d); wire form delegated (S5c) |
| `unavailable` | The backend refuses with `503` because serving would be unsafe: restore mode, restore-required mode, a schema it cannot serve, or a deletion ledger that a ledgered action cannot append to (ADR 0020 M4d, O4e; ADR 0021) | `SchemaVersionMismatch` for an older, newer, or modified schema (`06` P29); and three distinct identifiers: `RestoreInProgress` while `concord restore` runs; `RestoreRequired` after a start that found a persisted restore-in-progress flag or a ledger ahead of the database's anchor (including after a manual `pg_restore`), or after a failed restore, until `concord restore` succeeds; `DeletionLedgerUnavailable` for a ledgered action whose append fails or whose writer lock cannot be taken (`06`) |

### Confirmed and proposed domain identifiers

| Domain identifier | Confirmed source | Proposed category |
| --- | --- | --- |
| `UsernameAlreadyTaken` | `01` | `conflict` |
| `UsernameInvalid` | `01` (ADR 0020 Q2b) | `validation_failed` |
| `UsernameReserved` | `01` (ADR 0020 Q2b) | `validation_failed` |
| `DisplayNameInvalid` | `01` (ADR 0020 Q3b) | `validation_failed` |
| `ServerCreationForbidden` | `01` | `forbidden` |
| `ServerNameInvalid` | `01` (ADR 0020 Q5a) | `validation_failed` |
| `ChannelNameInvalid` | `01` (ADR 0020 Q9a) | `validation_failed` |
| `ChannelNameTaken` | `01` (ADR 0020 Q9a) | `conflict` |
| `MessageTooLong` | `01` (ADR 0020 M6g) | `validation_failed` |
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
| `InvitationRevoked` | `01` (ADR 0020 Q7e; also when the issuer departed, SRV-14) | `conflict` |
| `InvitationIssuanceLimitReached` | `01` (ADR 0020 Q7i) | `rate_limited` |
| `RecoveryNotRequired` | `01`; name delegated (DOC-2); precondition ADM-15 | `conflict` |
| `InvitationNotFound` | `01`; an unknown or malformed code; counts against the acceptance limit; name delegated (DOC-2) | `not_found` |
| `ServerNameConfirmationMismatch` | `01`; a server deletion's typed name, checked by the backend, differs; name delegated (DOC-2) | `validation_failed` |
| `InstanceAdministratorDeletionForbidden` | `01` (ADM-8); self-deletion while holding instance-administrator authority; name delegated (DOC-2) | `forbidden` |
| `ConversationReadOnly` | `01` (ADR 0021 Q15d); a send in a DM whose other participant deleted their account | `forbidden` |
| `RecoveryTargetUnusable` | `01` (ADR 0021 ADM-15a); a recovery pick that is deactivated or restore-locked, or a self-join while a usable member exists | `conflict` |
| `DirectMessageNoticeNotAcknowledged` | `03` (ADR 0020 R6e); a DM send before the DM-access notice is acknowledged; name delegated (DOC-2) | `forbidden` |
| `AuditWriteFailed` | `03` (AUD-4; R6i); an audited action's record cannot be written, so the action fails and changes no state | `internal` |
| `AgentNotFound` | `09` (P4); an assignment or acknowledgement names an agent that is not registered | `not_found` |
| `AgentAssignmentForbidden` | `09` (AGT-3); someone who is not a server administrator adds or removes an agent | `forbidden` |
| `AgentDirectMessageUnsupported` | `09` (AGT-3); an assignment names a direct-message conversation | `validation_failed` |
| `AgentDisclosureNotAcknowledged` | `09` (P16); a send tags an assigned external agent whose current notice its author has not acknowledged; nothing is written | `forbidden` |
| `AgentReplyNotEditable` | `09` (AGT-12; P13); an edit of an agent reply | `forbidden` |
| `AgentDisclosureChanged` | `09` (AGT-24; P16); an acknowledgement's fingerprint is not the agent's current external set, so nothing is recorded | `conflict` |
| `AgentRegistrationInvalid` | `09` (P2); a startup refusal, not an HTTP response | — |
| `AgentRunFailed` | `09` (P19); carried only by the `agent.failed` frame (P33) with its reason category, never as an HTTP response to the tagging message | — |
| `InstanceIdentityInvalid` | `01`; a `concord setup` refusal, not an HTTP response; name delegated (DOC-2) | — |
| `InvalidCredentials` | `02`; one generic sign-in refusal for every cause (ADR 0020 A5) | `unauthenticated` |
| `SessionRequired` | `02`; the single outcome for a missing, expired, or revoked session (ADR 0020 A11). `SessionExpired` and `SessionRevoked` are retired | `unauthenticated` |
| `PasswordTooShort`, `PasswordTooLong`, `PasswordTooCommon` | `02` (ADR 0020 A7d) | `validation_failed` |
| `CurrentPasswordIncorrect` | `02` (ADR 0020 A15a) | `forbidden` (S2b) |
| `PasswordChangeRequired` | `02` (ADR 0020 A9a) | `forbidden` (S2b) |
| `OriginNotApproved` | `02` (ADR 0020 A1d) | `forbidden` (S2b) |
| `SetupRequired` | `06` (AUTH-13); registration before setup completes | `conflict` (S2b) |
| `CsrfTokenInvalid` | `02` A1e (delegated, chosen at stage 1); a state-changing request without the right `X-CSRF-Token` | `forbidden` |
| `RateLimited` | `02` A8g (delegated, chosen at stage 1); any AUTH-14 or conversation-start limit, with a `Retry-After` header | `rate_limited` |
| `SetupAlreadyCompleted` | `02` (ADR 0020 A10c); a CLI refusal, not an HTTP response | — |
| `PasswordSourceRefused` | `02` (ADR 0020 A10b); an operator command given a password by flag or environment variable, or with no terminal and no `--password-stdin`; a CLI refusal, not an HTTP response; name delegated (DOC-2) | — |
| `PasswordHashingBusy` | `02` P45; no Argon2id worker slot came free within the bounded wait; name delegated (DOC-2) | `unavailable` |
| `ReplayUnavailable` | `04`; name delegated (M2e) | `replay_unavailable` |
| `DeletionLedgerUnavailable` | `06` (MSG-7; ADR 0021 ledger write order); a ledgered action's append fails or the writer lock cannot be taken, so the action fails and nothing commits | `unavailable` |
| `SchemaVersionMismatch` | `06` (P29; ADR 0020 O4e); the schema is older, newer, never migrated, edited, or unrecorded | `unavailable` |
| `RestoreInProgress` | `06` (ADR 0020 M4d); any user request while `concord restore` runs | `unavailable` |
| `RestoreRequired` | `06` (P55; ADR 0021); any user request in restore-required mode, entered at a start that finds the ledger ahead of the anchor or a restore-in-progress flag set, or after a failed restore | `unavailable` |

The `02` identifiers are proposed names there. No `ContractVersionMismatch` exists: a frontend/backend version
difference shows a banner and refuses nothing (ADR 0020 O8d, S1c).

Some denials have no name, and they get no invented identifier:

- in `03`: beyond `NotFound` and `Forbidden`, private-channel access, history access, appointment, message
  modification, channel access, and conversation access carry no further identifier (identifiers delegated, R6i);
- in `04`: backlog overflow (a close code, ADR 0020 M2c).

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
- Channels are listed alphabetically (ADR 0020 Q9a). Other lists with no confirmed order (servers, members, invitations,
  sessions, audit records, agent run records, agents) use a stable tie-break, such as creation order plus identifier, so
  paging neither duplicates nor skips an item while the list changes. The exact order is S3c's (delegated).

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
- the synchronizer token's request header, `X-CSRF-Token` (ADR 0020 A1d; A1c, chosen at stage 1);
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

**P21 — The generator is `openapi-typescript` 7.13.0, types only (chosen under D1 at `06` stage 1).** It reads
the committed schema artifact `backend/src/concord/openapi.json` and writes the committed
`frontend/src/api/schema.d.ts` (`npm run api:generate`). `npm run api:check` regenerates in memory and fails, naming
the file, on drift. A types-only output keeps the S2 envelope and the A1d token header in one hand-written host
request service rather than in generated code. Whether a typed fetch helper is added on top is S4a's choice.

### Delegated choices

These are the DOC-2 choices this area uses. None needs a user answer; each is recorded with the implementation's
pinned dependencies.

| # | Delegated choice | Constraint the choice must satisfy | Source |
| --- | --- | --- | --- |
| D1 | The OpenAPI-to-TypeScript generator, its exact version, and the command. **Chosen:** `openapi-typescript` 7.13.0, `npm run api:generate` (P21) | The OpenAPI schema is the source; the output is committed, deterministic, and not hand-edited; CI regenerates it and fails on drift; tests stay hermetic | API-1; DOC-2 |
| D2 | The cursor's encoding and the details of its opacity | A cursor marks a position in a defined order and is never an offset | API-3; DOC-2 |
| D3 | The maintained Markdown sanitizer or allowlist renderer and its exact version | It meets every MSG-10 rule | MSG-10; DOC-2 |
| D4 | The invitation code's encoding | It meets SRV-12 and SRV-13 and carries 128 bits of entropy (ADR 0020 Q7b) | SRV-12; DOC-2 |
| D5 | Safe default thresholds for the three AUTH-14 rate-limit domains | The windows and keys are ADR 0020 A8b's; each domain stays separate and operator-configurable, counts a trusted-proxy-established source, and defaults to a limit that is neither unlimited nor effectively unenforced | AUTH-14; DOC-2 |
| D6 | How the per-stream counter is serialized against concurrent appends | It meets the RT-2 ordering rule | RT-2; DOC-2 |
| D7 | Where the backend release version is carried: chosen here as a field of the current-account read and of `hello` | Only authenticated responses carry it; no unauthenticated response or health endpoint does | ADR 0020 O8d, O7b; DOC-2 |
| D8 | The opaque identifier form. **Chosen at `03` stage 1:** 22 base64url characters over 128 random bits (`01` Q4a) | Random or otherwise non-sequential, so identifiers cannot be enumerated, and never a bare local integer (ID-1) | ADR 0020 Q4a; DOC-2 |
| D9 | The compatibility check for T36: CI compares the generated schema with the last released `/api/v1` schema and fails on a removed or renamed response field, a changed type, a newly required request field, or a removed operation | It enforces P13 at build time and adds no runtime rejection (P14) | API-2; DOC-2 |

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
transport-level rejection, with the `handshake_refused` category. It is never a post-upgrade error frame or a prompt
to authenticate. It does not distinguish a missing session, an invalid or revoked session, an unapproved origin, or
a malformed `Origin` (ADR 0020 S5d, A11). Chosen at `02` stage 6: an HTTP 403 before the upgrade (S5c); the endpoint
is `/api/v1/events`.

### Connection and subscription

**P24 — A server `hello` frame opens the protocol.** It carries the protocol version, a connection identifier, the
backend release version (D7), and, proposed for diagnosis, the server's schema version. It carries no credential and
no authority. The client then sends `subscribe` frames naming streams and, where it has one, the last cursor per
stream. Chosen at `04` stage 3: `hello` carries the protocol version, which stands in for a schema version until S1b
and S4d settle WebSocket versioning. The frame names chosen there (S5a) are `hello`, `subscribe`, `subscribed`,
`subscribe_refused`, `replay_unavailable`, `event`, `stream_ended`, and `unsubscribe`.

**P25 — Delivery is authorized against current state per event (RT-5, RT-6; `04` P16).** A subscription to a stream the
account cannot see is refused at subscribe and at reconnect (ADR 0020 M5a), with no more disclosure than R6h's
`NotFound`; the RT-5 delivery check stays the gate. When access to a subscribed stream is lost, the client receives
a `stream_ended` frame that names the stream and gives no reason (M5c). There is no timing bound beyond the
delivery check (M5b). Session revalidation and closure follow WS-8 and WS-9, and neither check replaces the other;
an expiry-only session closes within 30 seconds with the revoked-session close code (A23a). The close code value
and propagation are delegated (A23b, A23c). Chosen at `02` stage 6: an ended, revoked, or expired session closes
with 4001 and one a password change replaced with 4002, found by the dispatcher's per-tick session check.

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

**P28 — Replay uses the per-stream position, and resync uses HTTP.** A client that has seen events through sequence
`s` asks for the events after `s`. The client cannot resume when its cursor is older than retention or the backlog
is too large; a stream that is gone is refused like a hidden one (`04` P9, R6h). The client holds the cursor, as the
last counter seen per stream; the server stores none (ADR 0020 M2a). Event rows are kept 7 days (M3a). The server
refuses an unusable cursor with `ReplayUnavailable` (name delegated, M2e), and the client resyncs over HTTP and
subscribes from the current end. The handoff order is delegated (M2b). The handoff may duplicate at the boundary,
and the contract claims no gap-free handoff. Chosen at `04` stage 4: the frame is `replay_unavailable` for a cursor
ahead of the head, before the oldest retained event, or more than 200 events behind (M2e); replay and live delivery
share one position (M2b).

**P29 — Unknown event types and higher event versions are ignorable without losing the stream.** API-2 allows new
event types. The contract should not require a client to close the connection when it sees an unknown type. The
handling rule is delegated (M2g).

**P30 — Backpressure closes the connection with "resync required" (revised to ADR 0020 M2c).** Area 4's
per-connection queue is bounded (P7). When it overflows, the server closes the connection with a close code meaning
"resync required", and the client resyncs over HTTP. It never silently discards an authorized event. The queue size
(M2d) and close code value (S5b) are delegated. Chosen at `04` stage 3: a 256-event queue and close code 4003 (M2d,
S5b).

### Agent frames and assignment events

**P33 — Agent signals are transient frames, not events (`04` P20; `09` P14, P19).** Three server-to-client frames
sit outside the P26 envelope: they carry no `event_id`, take no stream sequence, advance no cursor, and are never
replayed or resynced, so a frame missed while disconnected is lost.

| Frame | Sent to | Carries |
| --- | --- | --- |
| `agent.working` | Connections whose account can see the channel, authorized at send time (RT-5) | The agent, the channel, the tagging message, and an expiry no later than the run's timeout deadline |
| `agent.idle` | The same connections, when the run ends with or without a reply | The agent, the channel, and the tagging message |
| `agent.failed` | Only the tagging user's connections | The agent, the channel, the tagging message, and the `09` P19 reason category (`AgentRunFailed`) |

None carries message content, a prompt, a tool argument or result, model output, or a credential. How a client
clears the working indicator is `09` P14. Frame names and fields are S5a's (delegated).

`agent.assigned` and `agent.unassigned` are ordinary control events in the P26 envelope on the server-control stream,
authorized against their channel like any other (`04` P3, P16), so a private channel's non-grantees never receive
them. They carry the agent and the channel, never a credential or destination endpoint.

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

Backups may hold deleted content (MSG-5). No API route reads a backup or triggers a restore, and the restore gate is
MSG-7 to MSG-9, MSG-12, and MSG-13. ADR 0020 M4b–M4d, as revised by ADR 0021, fixes the ledger (append-only,
hash-chained, content-free; each ledgered transaction records its sequence and the head anchor in the database,
appends durably after authorization and validation, then commits) and the restore order: verify the ledger, reapply
every entry after the restored anchor (message, channel, server, and account deletions, password changes,
deactivations and reactivations, authority grants and revokes, and agent removals from channels), enforce retention,
invalidate every session and invitation, lock every account whose password changed after the backup, verify the
result. A refused API request therefore writes no ledger entry. Restore-required mode refuses all user HTTP and
WebSocket traffic with `503`, and the backend enters it at every start when the ledger is ahead of the database's
anchor or the restore-in-progress flag is set (ADR 0021). A locked account cannot sign in until an operator reset
(M4i).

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
recorded with outcome "denied", including an instance administrator's DM view that names a pair with no
conversation. Instance administrators read them through the read-only audit operation, which is not itself
audited. The contract exposes no export, edit, or deletion of audit records and no read of
authentication logs.

## Configuration

This document names no configuration key; keys are area 6's. The values the contract depends on:

| Value | Default or rule | Source |
| --- | --- | --- |
| The `/api/v1` prefix and the additive rule | Fixed | API-2 |
| Version retirement | Deferred until a `v2` exists | ADR 0020 S1a |
| Frontend/backend skew | Banner only, nothing refused | ADR 0020 O8d |
| Page-size default and cap | Bounded, never unlimited; chosen at `06` stage 2 as 50 and 200 (`lists.page_size`, `lists.page_size_max`, at most 500) | S3a |
| Session lifetimes and cookie attributes | Fixed and not configurable; cookie expires at the 30-day absolute deadline | AUTH-6, AUTH-7, AUTH-16; ADR 0020 A1b |
| Concurrent sessions per account | 10; the 11th sign-in revokes the oldest | ADR 0020 A6a |
| CSRF token | `HMAC-SHA256(server CSRF secret, session id)`, stored nowhere, same on every read of a session, header on every state-changing request, new with every new session (sign-in, password change); the secret comes from the secret channel | ADR 0021 A1d; ADR 0020 O2c |
| The approved origin | One explicit `https` entry; normalized exact comparison; invalid configuration stops startup | OPS-2; ADR 0020 A22a–c |
| Development mode | Explicit setting, loopback only, plain `http` for loopback origins; refuses to start on a non-loopback bind | ADR 0020 O3d |
| Trusted proxies | Explicit list of IPs or CIDR ranges; only `X-Forwarded-For`; rightmost untrusted address; required outside development mode | ADR 0020 A8c, A8d |
| Registration limit | Per client source, 1-hour sliding window, in memory; threshold D5 | ADR 0020 A8b |
| Sign-in limit | Per client source and per target username, 15-minute window; threshold D5. Current-password re-entry for a password change or account deletion counts against the per-username limit | ADR 0020 A8b; ADR 0021 |
| Invitation-acceptance limit | Per client source and per account, 15-minute window; threshold D5 | ADR 0020 A8b |
| Invitation-issuance limit | 20 per account per hour (configurable) | ADR 0020 Q7i |
| Message body limit | 4,000 code points | ADR 0020 M6g |
| Edit-history retention | 90 days, accepts 1–3,650 | MSG-3; ADR 0020 Q16b |
| Backup retention | 90 days, accepts 7–365 | MSG-5; ADR 0020 O5f |
| Event-log retention | 7 days, at least 1 | ADR 0020 M3a |
| Audit retention | 1 year, at least 90 days | ADR 0020 A18c |
| Instance display name | Defaults to the instance identity | ADR 0020 Q1b |
| CSP, TLS, health checks | Proxy-served Concord CSP, `Strict-Transport-Security: max-age=31536000`, and `X-Content-Type-Options: nosniff`; TLS at the proxy only; unauthenticated liveness and readiness returning status only | ADR 0020 O3e, O3g, O7b; ADR 0021 |
| Restore-required mode | Entered at every start when the ledger is ahead of the database's anchor or the restore-in-progress flag is set; `503` to all user traffic until `concord restore` completes | ADR 0021 |

The contract must not hard-code an unlimited page, or a threshold that stands in for a default no one has chosen.

## Additional dependencies

- `openapi-typescript` 7.13.0, exact pin in `frontend/package.json` (D1; P21). It requires TypeScript 5, so the
  frontend pins `typescript` to ~5.9.3.

FastAPI and Vue are not new dependencies (OPS-1); `06` "Additional dependencies" lists the stage 1 versions. D3 (the
renderer) and any S5 WebSocket schema tool are recorded here when they are chosen.

## Dependencies on other documents

| Document | What this document uses | What stays there |
| --- | --- | --- |
| ADR 0016 | The decisions listed under "Confirmed requirements" | Nothing open. Delegated and deferred items are in `docs/open-decisions.md` |
| ADR 0020 | The answers cited throughout | Deferred items A24, S1a, Q4b, E8b, F1–F12 |
| ADR 0021 | Revised A1d (P8), ADM-15, ADM-15a, SRV-14, MSG-13 (including AG15 agent removal), Q9c, the re-entry limit, the conversation-start limit, the one-time password, HSTS, restore-required mode | Nothing open |
| `01-product-domain.md` | Confirmed actions, vocabulary, named errors, input rules | Username, naming, invitation, DM, edit, retention, Markdown, and account-lifecycle detail |
| `02-authentication-and-sessions.md` | Registration, sign-in, sign-out, sessions, password change, session errors, bootstrap, rate limits, audit content, its error identifiers | Mechanics behind the contract; A24 deferred |
| `03-roles-and-permissions.md` | The action matrix, current-state checks, R6h disclosure, `NotFound`/`Forbidden` | Role catalogue, private-channel detail, recovery detail |
| `04-messaging-and-realtime.md` | Message lifecycle, events, streams, ordering, replay, retention, deletion, the ledger, delivery | Event-log and ledger mechanics |
| Area 6 | Configuration keys, packaging, setup command, TLS and proxy, backup tooling, audit storage, proxy access logs | The contract names none of those keys |
| Area 7 | The frontend extension API v1 (EXT-2, EXT-3) | Manifest format, navigation contract, extension-point catalogue |
| Area 8 | Instance-qualified identifiers and cross-instance trust | Federation protocol and discovery |
| `09-backend-agents.md` | The agent operations (registered and channel agent lists with agent details, assignment, acknowledgement, run-record reads), the agent author and reply link (P32), the agent frames (P33), the AGT-12 delete and edit rules, and the agent identifiers | Agent registration, runs, tools, disclosure rules, record contents, and the reason categories |

ADR 0020 and ADR 0021 answer every question this contract waited on from `01` to `04` and its own S items that
needed the user. What remains is delegated (D1 to D9 and the ADR 0017 list) or deferred (S1a).

## Testing

Hermeticity applies to every test:

- No external network access, no wall-clock sleeps, and no dependence on test order.
- HTTP tests use the application's in-process transport. WebSocket tests use the in-process client and an injected
  clock.
- Database cases use an isolated test database.
- Generated-code tests run in a temporary directory outside the repository.
- No test writes to a real user's configuration or data directory, calls a package registry, or starts a broker.
- Fixtures for accounts and administrators are test-only and decide no open question.
- Ledger-touching cases use an in-memory append-only storage adapter, never a real file or bucket.

Every test is **determinable**: ADR 0020 and ADR 0021 answered the questions that blocked them. Where a delegated
choice (D1 to D9, or an S item) is the subject, the test runs once that choice is recorded. Contract tests do not assert a method,
relative path, or field name that a delegated S item has not settled. They may assert the `/api/v1` prefix. Where a
proposal is the subject, the test uses the proposed shape.

1. **T1 — The OpenAPI schema is generated deterministically and offline.** Given the backend and no database or
   network, when the artifact is generated twice from the same source, then the two documents are byte-identical.
   A committed table maps every inventory row to the `operationId` (or WebSocket frame) that implements it, rows
   sharing an operation map to the same one, and the test fails on a row with no mapping, a mapped `operationId`
   absent from the artifact, or an artifact operation no row maps to. No operation implements an action under
   "Actions with no first-release contract". *Determinable* (P16). The location is S4b's.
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
5. **T5 — No hand-maintained duplicate request or response types exist.** Given the frontend source outside the
   generated output, when a static check lists every exported type or interface, then none has the name of an
   OpenAPI schema component or the same set of field names as one; a fixture file that redeclares the session
   response makes the check fail. *Determinable* (API-1; P17).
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
14. **T14 — State-changing requests require the derived synchronizer token.** Given a cookie session and a
    test-supplied CSRF secret, when a `POST`, `PUT`, `PATCH`, or `DELETE` (sign-out and password change included)
    is sent without the token header, with another session's token, or with a stale one, then it is refused and no
    state changes; with the token from the current-account read, it succeeds. Two reads of one session return the
    same token, equal to `HMAC-SHA256(secret, session id)`, and two tabs using it both succeed. No table or column
    holds the token or a digest of it. After sign-in and after a password change, the previous token is refused.
    After the secret is rotated, every old token is refused and the next read returns a working one. Registration
    and sign-in without an exactly matching `Origin` are refused with `OriginNotApproved`. The cookie stays
    `HttpOnly` throughout. *Determinable* (AUTH-8; ADR 0021 A1d).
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
    "Message deleted" placeholder with author and time only. No event payload carries the body (`04` P11c). An edit
    racing the delete that commits second gets `NotFound`. *Determinable* (MSG-4; ADR 0020 Q13e, M4a, M4e).
24. **T24 — No contract operation reads a backup or triggers a restore.** Given the artifact, then no operation
    exposes backup contents or a restore trigger. *Determinable* (P16; MSG-8; area 6).
25. **T25 — The contract exposes nothing a restore must remove, and restore-required mode refuses all traffic.**
    Setup: an isolated PostgreSQL database restored from a fixture backup whose anchor precedes ledger entries
    (held in an in-memory append-only ledger adapter) for a deleted message, a deleted channel, a deleted account,
    and a password change; an injected clock. Before `concord restore` completes, the backend starts in
    restore-required mode: every user HTTP request and WebSocket handshake gets `503` with category `unavailable`.
    The same holds when the ledger and the anchor agree but the restore-in-progress flag is set. After the restore
    completes, no read returns the message, any message of the deleted channel, or the deleted account's display
    name; every pre-restore session gets `SessionRequired`; every pre-restore invitation is refused; and the account
    whose password changed is refused sign-in with `InvalidCredentials` until an operator reset. The procedure's own
    steps are tested in `04` and `06`. *Determinable* (MSG-7 to MSG-9, MSG-12, MSG-13; ADR 0020 M4d, M4i; ADR
    0021).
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
35. **T35 — HTTP and WebSocket versions move independently.** Given the committed OpenAPI artifact and the
    WebSocket frame schema (or, if S4d generates none, the frame definitions' recorded `event_version` and protocol
    version), when a fixture adds an optional HTTP response field, then the frame schema, every `event_version`, and
    the `hello` protocol version are unchanged; when a fixture adds an event field, then the OpenAPI artifact is
    byte-identical. *Determinable* (P15); the signal's carrier is S1b's. `/api/v1` is API-2.
36. **T36 — An additive backend change keeps an older generated client working, and a breaking change fails CI.**
    Given a client generated from the `/api/v1` schema, and a backend that adds an optional response field and a new
    operation: every operation the older client calls succeeds, with the same paths and statuses. The unknown field
    is ignored, and the backend does not reject the client for a schema mismatch. Given fixture schemas that remove a
    response field, change a field's type, make an optional request field required, or remove an operation, the D9
    check fails and names the change; the additive fixture passes. *Determinable* (API-2; P13, P14; D9).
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
    text; headings, tables, and reference-style links render as literal text; a send or edit of a body of 4,001
    code points is refused with `MessageTooLong` and writes nothing, while 4,000 succeeds. *Determinable* (MSG-10;
    ADR 0020 M6a–c, M6g).
49. **T49 — An instance administrator views a DM only by naming its two accounts.** Given a conversation between A
    and B, when an instance administrator names A and B, then the current contents are returned and one audit
    record names the actor, the conversation, the action, and the time without content. Naming A and an account with
    no conversation with A returns `NotFound` and writes one audit record with outcome "denied" naming the actor and
    the two accounts, so the audit trail cannot be bypassed by probing pairs. A non-administrator using the same operation gets `NotFound`, and no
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
    name is cleared, its open WebSocket closes, one ledger entry records the deletion, and registering its username
    again gets `UsernameAlreadyTaken`. The other participant can still read their DM but a send gets
    `ConversationReadOnly`. An account holding instance-administrator authority gets
    `InstanceAdministratorDeletionForbidden` and nothing changes. *Determinable* (ADR 0020 Q15a–c; ADR 0021 Q15d;
    ADM-8; WS-8; MSG-13).
54. **T54 — Invitations can be revoked and an existing member is refused without consuming the code.** Given an
    invitation, the issuer or a server administrator can revoke it, after which acceptance is refused; another
    member cannot revoke it. Given an account already a member, acceptance gets `AlreadyMember` and a different
    account can still accept the same code. Of two concurrent acceptances, exactly one creates a membership.
    *Determinable* (ADR 0020 Q7e, Q7f, Q7j).
55. **T55 — A one-time-password session can only finish the change.** Setup: an isolated database and an account
    whose operator reset issued a one-time password at `t`, with an injected clock. Signing in with it before
    `t + 24h` opens a session whose current-account read succeeds and reports the restriction; every other request
    (a server list, a message send, a session list) gets `PasswordChangeRequired` and changes nothing; a WebSocket
    handshake is refused. Changing the password with the token from that read succeeds and lifts the restriction;
    sign-out also works while restricted. A second sign-in with the same one-time password, or a first at
    `t + 24h`, gets `InvalidCredentials`. *Determinable* (P31; ADR 0020 A9a; ADR 0021).
56. **T56 — Registration is refused before setup.** Given a database where setup has not completed, registration
    with valid inputs gets `SetupRequired` and creates no account, and the setup-state read reports registration
    closed; after setup the same request succeeds. *Determinable* (AUTH-13; `06`).
57. **T57 — Recovery works only when no usable member administrator exists.** Setup: an isolated database. Given a
    server whose only member administrator is deactivated by the operator command, the identify list includes it by
    name and identifier only; the member list returns names and usernames; recovery granting Administrator to a picked
    member succeeds, writes one audit record, and the actor gains no membership or content access. Given a server with
    a usable member administrator, it is absent from the identify list, and the member list and recovery get
    `RecoveryNotRequired` with no state change. Given a recovery whose precondition is made false by a concurrent
    operator reactivation committed after the read but before the recovery transaction's re-check, the recovery is
    refused. Picking a non-member gets `NotAMember`. An account without instance-administrator authority gets
    `Forbidden` from the identify list; from the member list and the recovery grant it gets `Forbidden` when it is a
    member of that server and `NotFound` when it is not (R6h; `03`). Given a server with no usable member
    administrator and members U (usable) and D (deactivated), picking D, or a restore-locked member, gets
    `RecoveryTargetUnusable` with no state change, and so does a self-join by the actor; picking U succeeds. Given a
    server whose every member is deactivated or restore-locked, the actor's self-join makes them member and
    Administrator and writes one audit record. *Determinable* (ADM-11, ADM-14, ADM-15; ADR 0020 R2c; ADR 0021
    ADM-15a).
58. **T58 — A conversation is reused per pair and lists only one's own.** Given A, B, and C: A starting with `b`
    (any case) and then B starting with A return the same conversation; A starting with itself returns a
    self-conversation; starting with an unknown username gets `NotFound` and creates nothing. A's conversation list
    holds exactly its two conversations with the other participant and the last activity and no content, and C's
    list is empty. The peer lookup accepts an exact username only and refuses a prefix with `NotFound`.
    *Determinable* (ADR 0020 Q12a, Q12b, Q2a).
59. **T59 — Server and channel rename and deletion follow their authority and leave no content.** Setup: an
    isolated database and an in-memory append-only ledger adapter. A server administrator renames the server (an
    empty or 101-code-point name gets `ServerNameInvalid`) and renames a channel (a bad form gets
    `ChannelNameInvalid`, an existing name in another case gets `ChannelNameTaken`); an ordinary member doing either
    gets `Forbidden`; the private channel's creator may rename it while it has access. Deleting a channel with
    messages makes every message unreadable, removes its grants, appends exactly one ledger entry for the channel,
    and writes one audit record; a refused deletion appends nothing. Deleting the server after it makes every
    channel and message `NotFound` and invalidates its invitations; a deletion whose typed name differs gets
    `ServerNameConfirmationMismatch` and changes nothing. *Determinable* (ADR 0020 Q5a, Q5c, Q9a; ADR 0021
    Q9c; MSG-13).
60. **T60 — Only the account changes its own display name.** A valid change shows in the roster beside `@username`;
    a value with a control character gets `DisplayNameInvalid`; there is no operation by which B changes A's
    display name. *Determinable* (ADR 0020 Q3a–c).
61. **T61 — Administrators list outstanding invitations, and a departing member's invitations die.** Given
    invitations from M1 and M2 and an injected clock: a server administrator's list shows both with issuer and
    times and no code or digest; an expired, accepted, or revoked one is absent; an ordinary member gets
    `Forbidden`. When M1 leaves, is removed, or deletes its account (three cases), M1's invitation is refused with
    `InvitationRevoked` immediately and M2's still works. An unknown or malformed code gets `InvitationNotFound` and
    counts one attempt against the acceptance limit. *Determinable* (SRV-14; `01`).
62. **T62 — Current-password re-entry is rate limited as sign-in.** With a test-supplied per-username sign-in
    threshold `n` and an injected clock, `n` wrong re-entries in a password change or account deletion make the next
    re-entry and the next sign-in for that username get `rate_limited`, even with the right password, and nothing
    changes; after the window slides both work. *Determinable* (ADR 0021; ADR 0020 A8b).
63. **T63 — The release version and identifiers do not fingerprint or enumerate.** No unauthenticated response,
    including the setup-state read, health endpoints, and error bodies, contains the release version; the
    current-account read and `hello` do. Identifiers of two accounts created in sequence are not consecutive
    integers and do not reveal creation order. *Determinable* (D7, D8).
64. **T64 — Starting conversations is rate limited.** Given an account and an injected clock, when it starts 30
    conversations (or peer resolutions) within an hour, the 31st gets `rate_limited` and creates nothing; after the
    window passes it succeeds again. *Determinable* (ADR 0021).
65. **T65 — The added identifiers map to their categories and stay distinct.** Setup: an isolated PostgreSQL
    database, an in-memory ledger adapter that can be made to fail, an audit store that can be made to refuse
    writes, and an injected clock. A DM send before acknowledgement gets category `forbidden` with
    `DirectMessageNoticeNotAcknowledged` and writes nothing. An administrator's deletion of another member's message
    with the audit store refusing gets category `internal` with `AuditWriteFailed`, and the message remains. A
    message deletion with the ledger adapter failing its append gets `503`, category `unavailable`, with
    `DeletionLedgerUnavailable`, and the message remains. While `concord restore` runs, a user HTTP request and a
    WebSocket handshake get `503` with `RestoreInProgress`; after a start that finds the restore-in-progress flag
    set, or the ledger ahead of the anchor, they get `503` with `RestoreRequired`, and never `RestoreInProgress`,
    until `concord restore` succeeds. Each body uses the P10 envelope and carries no secret or content.
    *Determinable* (AUD-4; MSG-7; ADR 0020 R6e, M4d; ADR 0021; `03`, `06`).
66. **T66 — The agent operations, author representation, and frames follow the contract.** Setup: an isolated
    PostgreSQL database, a test-registered internal agent `x` and external agent `y` running under PydanticAI's
    `TestModel`, a server with a non-private and a private channel, and an injected clock. Given the artifact, the
    inventory's agent rows each have an operation, and every agent author in the schema is one discriminated type.
    An account that administers no server listing the registered agents gets `forbidden` with `Forbidden`, and an
    instance administrator who is a member of no server gets the list. A member who is not a server administrator
    adding `x` gets category `forbidden` with
    `AgentAssignmentForbidden`; an unknown agent gets `not_found` with `AgentNotFound`; a send tagging `@y` before
    acknowledgement gets `forbidden` with `AgentDisclosureNotAcknowledged` and writes nothing; editing `x`'s reply
    gets `forbidden` with `AgentReplyNotEditable`. Acknowledging `y` with a stale fingerprint gets `conflict` with
    `AgentDisclosureChanged` and records nothing. After acknowledging `y` with the fingerprint from its details, the
    current-account read lists it with that fingerprint, and
    after that account is deleted no acknowledgement of it remains. The
    channel's agent list shows `y` as external with its provider and destination names and no endpoint secret or
    credential. A page holding `x`'s reply gives it an agent author with no account identifier and a reply link to
    the tagging message, which resolves to the tombstone after that message is deleted. The run-record reads return
    only `09` P17 fields, to the readers the inventory names. The `agent.working`, `agent.idle`, and `agent.failed`
    frames carry no `event_id`, stream sequence, or content, and a replay from a cursor returns none of them.
    Behaviour behind these operations is tested in `09` (T3, T4, T12, T15 to T17, T19, T20, T24). *Determinable*
    (AGT-3, AGT-12, AGT-13, AGT-17, AGT-18, AGT-21, AGT-23, AGT-24; P32, P33).

## Acceptance criteria

- [ ] Every action whose authority areas 1 to 4 or ADR 0020 confirm appears exactly once in the inventory, with its
  actor, check, named errors, and deciding answers. That includes the known-password change, demotion, ending a
  session, and the ADR 0020 rows (own sessions, account self-deletion, the DM-access acknowledgement, read
  positions, invitation revocation, server and channel rename and deletion, the recovery server and member lists,
  the instance-administrator DM view, and the audit read), the own display-name change and conversation list, and
  the server invitation list (SRV-14), and the agent rows (`09`). Reset and recovery are absent, and every action
  without a contract is listed as deliberately absent.
- [ ] No endpoint, method, relative path, field, status, frame, generator command, or dependency version is
  presented as approved. Each is marked `P<n>`, `S<n>`, or `D<n>`.
- [ ] No confirmed action is described as a confirmed endpoint, and no domain identifier as a confirmed status
  code.
- [ ] Every HTTP operation sits under `/api/v1`, and changes are additive (API-2). Retirement is deferred (S1a), and
  skew shows only the O8d banner.
- [ ] The deployment matches OPS-2, ADR 0020 O3a–O3g, and ADR 0021's HSTS and `nosniff` headers. Split-origin and CORS deployments are excluded.
- [ ] HTTP carries request and response, and all writes (ADR 0020 M2f). WebSocket carries subscriptions and events
  and is never an authentication step.
- [ ] Generated TypeScript meets API-1, the generator follows D1, and the output details are S4's. No runtime schema
  match is required. OpenAPI does not model WebSocket frames.
- [ ] WebSocket frame types are separate from OpenAPI-generated types, with their own schema and version, if S4d
  chooses to generate them.
- [ ] The handshake and connection lifecycle meet WS-1 to WS-9 and ADR 0020 A23a; handshake refusals are
  undifferentiated (S5d).
- [ ] The synchronizer token is a browser-held defence value, not a credential, derived and stored nowhere per
  ADR 0021 A1d, and the cookie stays `HttpOnly`.
- [ ] A one-time-password session can make only the P31 requests, and `SetupRequired` refuses registration before
  setup.
- [ ] Recovery and its lists require no usable member administrator, re-checked in the transaction (ADM-15).
- [ ] Departing members' invitations die and administrators can list outstanding ones (SRV-14).
- [ ] Every instance-administrator DM-view attempt is audited, including a pair with no conversation.
- [ ] Current-password re-entry counts against the sign-in limit (ADR 0021).
- [ ] The release version appears only on authenticated responses (D7), and identifiers are not enumerable (D8).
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
- [ ] Deleted content is absent from every read path (placeholders carry no content), and no operation reads a backup
  or triggers a restore. The restore gate is MSG-7 to MSG-9, MSG-12, and MSG-13, with the ADR 0020 M4b–M4d order as
  revised by ADR 0021.
- [ ] Delivery meets RT-3 to RT-6 and ADR 0020 M1a, M2a, M2c, M3a, and M5a–d.
- [ ] Message authors are accounts or agents in one discriminated type with the agent reply link (P32), and the
  agent frames are transient, content-free, and outside the event envelope (P33) (T66).
- [ ] Rendering meets MSG-10 and ADR 0020 M6a–g, with the renderer chosen under D3.
- [ ] Lists paginate by cursor (API-3), with the encoding chosen under D2. Message order follows RT-2, with
  serialization chosen under D6. Pagination tests assume no snapshot isolation.
- [ ] The extension floor is stated as EXT-2. No extension adds a backend operation (EXT-5).
- [ ] The peer-resolution read stays proposed and exact-username only; the recovery server list is ADR 0020 R2c's
  and carries names and identifiers only.
- [ ] S1 to S6 are recorded and classified under "Open questions", and D1 to D9 as delegated.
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
- Agent definition, registration, runs, tools, and record contents (`09`; AGT-1 to AGT-24).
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
| S2 | Error transport: the envelope and status mapping | Closed at stage 1 (S2a, S2b), within R6h |
| S3 | Pagination and list-ordering details | Delegated (S3a–S3d) |
| S4 | Generation workflow details | Delegated (S4a–S4d) |
| S5 | WebSocket protocol schema and refusal reporting | S5d answered (ADR 0020 A11); S5a–S5c delegated |
| S6 | Deployment configuration | S6a–S6d and S6f answered (ADR 0020 O3d, O3e, O3g, O3a, O7b); S6e delegated |

### Needs the user

Answered by ADR 0020: S1c, S5d, S6a, S6b, S6c (and, from the delegated list, S6d and S6f).

### Deferred until after the first release

- S1a — deprecating and retiring `/api/v1` once a `v2` exists (ADR 0020).

### Delegated to the implementer (DOC-2)

- D1 — closed at `06` stage 1: `openapi-typescript` 7.13.0, `npm run api:generate` (P21).
- D2 — the cursor encoding and its opacity. A cursor marks a position, never an offset (API-3).
- D3 — the Markdown renderer or sanitizer and its version. It must meet MSG-10.
- D4 — the invitation code's encoding. It must meet SRV-12 and SRV-13.
- D5 — safe default rate-limit thresholds. They must meet AUTH-14.
- D6 — per-stream counter serialization. It must meet RT-2.
- D7 — the release-version carrier: authenticated responses only.
- D8 — the opaque identifier form: not enumerable.
- D9 — the CI schema-compatibility check behind T36. It must enforce P13 at build time only.

### Delegated by ADR 0017

Delegated under DOC-2 (ADR 0017). Each choice must meet the constraint stated with it and is recorded with the
implementation's pinned dependencies.

- **S1b — WebSocket endpoint versioning and protocol negotiation.** Whether the endpoint path is versioned, and how
  the protocol version is signalled: a `hello` frame, a subprotocol, a header, or `event_version` alone. It is
  constrained by P15 and API-2.
- **S2a — closed at stage 1.** The envelope is the P10 table as written: `category`, `domain_error` (only for a
  named identifier), `message`, `details` (field locations and rule names, never input values; an unknown key is
  reported as `(unknown field)`, not by its name), and `request_id`, which every response, a `500` included, also
  returns as the `X-Request-ID` header.
- **S2b — closed at stage 1.** `unauthenticated` 401, `forbidden` 403, `not_found` 404 (also for an unrouted path
  or method), `conflict` 409, `validation_failed` 422 (malformed JSON included), `rate_limited` 429, `internal`
  500, `unavailable` 503. `replay_unavailable` and `handshake_refused` are WebSocket outcomes (S5). Each confirmed
  identifier keeps the category in the identifier table.
- **S3a — closed at `06` stage 2:** 50 by default, capped at 200 (`lists.page_size`, `lists.page_size_max`).
- **S3b — closed at stage 1.** Message history pages both ways over the RT-2 order: `before` a cursor (older) and
  `after` a cursor (newer). With no cursor, a read returns the newest page.
- **S3c — closed at stage 1.** Servers by case-folded name, members by join time, invitations by creation time,
  sessions newest first, and audit records newest first; each list breaks ties by identifier. Channels are
  alphabetical (ADR 0020 Q9a). Agent run records are newest first by start time and agent lists are by identifier,
  chosen at `09` stage 1.
- **S3d — closed at stage 1.** An invalid or unresolvable cursor on a non-message list is `validation_failed` with
  `details` naming the `cursor` field and no domain identifier; the client fetches the first page again. The
  event-resume position is a per-stream `(stream, sequence)` pair, separate from list cursors, and one outside
  retention is `ReplayUnavailable` (P12).
- **S4a — Whether a typed fetch helper sits on top of the generated types.** The generated output is types only
  (chosen at `06` stage 1; P21). Within D1 and P19.
- **S4b — Closed at `06` stage 1.** The schema artifact is `backend/src/concord/openapi.json`, the generated output
  is `frontend/src/api/schema.d.ts`, and CI runs `concord schema export --check` and `npm run api:check` (P21).
- **S4c — Whether the generated output records a schema version or hash.** It is for diagnosis only, never runtime
  rejection (P14).
- **S4d — Whether WebSocket frame types get their own generated schema and CI check.** Within P20.
- **S5a — WebSocket frame names and fields.** For `hello`, `subscribe`, `subscribed`, `event`, `error` (including a
  replay refusal), `stream_ended` (ADR 0020 M5c), and the agent frames (P33). "Resync required" is a close code, not a
  frame (M2c). Constrained by P24 to P30.
- **S5b — Post-upgrade close codes and error frames.** Close codes for a revoked or expired session and for backlog
  overflow ("resync required", M2c); the error frame for a replay refusal (M3a). Constrained by ADR 0020 M2c, M3a,
  A23a, and M5c.
- **S5c — The wire form of the pre-upgrade handshake refusal.** A status, a body, or both. Constrained by P23 and
  the single undifferentiated refusal (ADR 0020 S5d).
- **S6e — Proxy timeouts and WebSocket keepalive.** Within OPS-2 and WS-8.

## Dev plan

Stages are provisional. D1 to D9 and the ADR 0017 S items are implementation choices, made and recorded at the
stage that needs them. Implementation starts only when the user asks (DOC-1). `09` stage 1 added the agent
operations to the inventory, so the skeleton enumerates them too.

1. **Error and input conventions.** Record S2a, S2b, and the S3 choices first, because every later stage maps to
   them. Implement the envelope and status mapping, P5 to P8 with the ADR 0021 A1d derived token, P31, and the
   ADR 0020 input limits. Map the confirmed identifiers, apply R6h (`NotFound` versus `Forbidden`), and leave
   unnamed denials unnamed. Tests T6 to T14, T55, T56. **Completed 2026-11-28.** The envelope, handlers, request
   models, input rules, derived token, and `Origin` rule are built and tested against a test-only router
   (`backend/tests/test_conventions.py`). Tested here: T8, T9, T11, and T13 in full; T12's internal-failure case;
   T14's token derivation, refusal, and `Origin` mechanics. Deferred to the stage that adds each endpoint (`02`
   stages 3 to 9, `03`, `04`): T6, T7, T10, T12's sign-in and validation cases, T14's rotation at sign-in and
   password change and its no-storage check, T55, and T56. P31's gate is `02` stage 9, and `AgentAssignmentForbidden`
   joins the identifier table with `09`'s endpoints.
2. **Contract skeleton and schema generation.** Enumerate every inventory row as an OpenAPI operation, with a
   stable `operationId`, explicit request and response models, the security scheme, and the envelope, and commit
   the row-to-operation table. Emit the artifact deterministically, without a database or network. Every path sits
   under `/api/v1`. Tests T1, T2, T24, T38, T42.
3. **Generated TypeScript pipeline.** The generator (D1), the committed output, and the API-1 CI drift check were
   done at `06` stage 1. This stage adds the D9 compatibility check and the frontend import boundary. Add no
   runtime schema-hash or version rejection; any recorded version or hash is S4c's. Tests T3 to T5, T35, T36.
4. **List and history reads.** Implement cursor pagination (API-3; D2; S3), stable ordering, and message history
   in RT-2 order (D6; control events on their own stream, ADR 0020 M1a), with the refusal and resync rule for an
   unusable cursor and content-free placeholders (ADR 0020 Q13e). Tests T22, T23, T26, T27.
5. **HTTP operations for confirmed actions.** Implement:
   - registration, sign-in, sign-out, the current-account read, the display-name change, and own-session listing
     and ending (ADR 0020 A3 to A6c, Q3a);
   - the known-password change and account self-deletion, with the re-entry limit (A15a–e; Q15a–c; ADR 0021);
   - administrator session listing and ending (AUTH-12; A19a–c);
   - server and channel creation, reads, rename, and deletion, with the ledger entries (Q5a–c, Q9a; ADR 0021 Q9c,
     MSG-13);
   - invitations, including revocation, the administrator list, and SRV-14 invalidation (Q7a–j);
   - leaving, removal, appointment, demotion, and recovery with its lists, ADM-15 precondition, and ADM-15a target
     usability (R2a–g; ADM-14; ADR 0021);
   - message send, edit, and delete, DM start, the own conversation list, DM reads and sends, the DM-access
     acknowledgement, and read positions (Q12a–c, R6e, M6g);
   - the instance-administrator DM view with attempt auditing, and the audit read (R6b; A18d, A18e);
   - the agent operations, the P32 author representation, and the AGT-12 delete and edit rules, built with `09`
     stages 3, 6, and 7 (T66).

   Each operation calls the area 3 authorization decision and the area 4 write path, and each refusal changes no
   state and writes no ledger entry. Rate-limit thresholds are chosen under D5 and the renderer under D3. Each
   audited action writes its A18e record atomically. Tests T10, T13, T15 to T21, T39 to T41, T45, T47 to T54,
   T57 to T65.
6. **WebSocket contract.** Implement:
   - the cookie handshake (WS-2) and the origin boundary (ADR 0020 A22a–c);
   - 30-second revalidation and immediate closure of a revoked session (WS-8), and closure of an expiry-only
     session at revalidation (A23a);
   - the S5 frames, including `stream_ended` (M5c), and the "resync required" close code (M2c);
   - per-server control and per-account personal streams (M1a);
   - delivery-time authorization (RT-5), with any subscription check never the only gate;
   - the body-free envelope with the release version in `hello` (D7);
   - replay and resync, duplicate handling, and the pre-upgrade refusal;
   - the P33 agent frames and the assignment control events, with `09` stage 6.

   A lost access filters only that resource (RT-6; WS-9). Keep the WebSocket free of writes (M2f). Check access at
   subscribe and reconnect as well (M5a), and send instance administrators no live DM events (M5d). Tests T28 to
   T34, T43, T44, T46.
7. **Privacy, deletion, and restore boundary.** Verify that private channels, DMs, history, and administrator
   reads expose only the confirmed audiences; that audit records are durable and atomic with their actions
   (AUD-3, AUD-4); that deleted content is absent from every read path and event payload; and that restore-required
   mode returns `503` at every start it applies to (ADR 0021). Tests T23, T25, T37, T41.
8. **Versioning and deployment compatibility.** Report the release version for the O8d banner on authenticated
   responses only, document the compatibility promise, and apply the ADR 0020 O3 rules and the ADR 0021 headers.
   Retirement waits for a `v2` (S1a). Tests T35, T36, T63.
9. **Review.** Run every test above, confirm against the inventory that no operation exists for an absent or
   deferred action, and record each D choice. Promotion to `active` follows `docs/README.md`.
