---
status: proposed
description: Defines the proposed first-release HTTP and WebSocket contract surface, inventories the confirmed actions with their authorization and dependencies, records the contract defaults ADR 0012, ADR 0013, ADR 0014, and ADR 0015 fix — including prompt closure of a revoked session's connection beside resource filtering, trusted-proxy rate-limit sources, digest-stored invitations, durable audit coupled to its action, an independently protected and verifiable deletion ledger, the frontend extension v1 floor, server-administrator appointment and demotion, the operator-only instance-administrator lifecycle, the known-password change's session effect, the restore pre-exposure steps, the restricted Markdown subset, and delegated engineering choices — and keeps the error, pagination, versioning, privacy, and OpenAPI-to-TypeScript details those decisions leave open.
---

# 05 API surface and generated frontend types

## Purpose

This document covers area 5 of the planned specification set, "API surface and generated frontend types". It
inventories the user actions the confirmed decisions already require, names the authorization each one depends
on, separates the HTTP request/response surface from the WebSocket real-time surface, and records the contract
conventions — errors, input handling, pagination, versioning, generated TypeScript, privacy, and deletion — that
the frontend and backend must agree on. It builds on ADR 0001 (architecture), ADR 0002 (domain decisions),
ADR 0003 to ADR 0006 (authentication and WebSocket security), ADR 0007 to ADR 0010 (roles, recovery, the
deletion ledger, and delivery-time authorization), ADR 0011 (invitation secrecy, administrator-access
accountability, and safe Markdown), ADR 0012 (the `/api/v1` contract, additive compatibility, committed
generated TypeScript, cursor pagination, the single-origin deployment, the session-cookie handshake with
30-second revalidation, per-stream ordering, at-least-once delivery with body-free event rows, and the
restricted Markdown policy), ADR 0013 (the signed-in known-password change and the member instance
administrator creator rule), ADR 0014 (prompt closure of a revoked or ended session's connection beside
resource-level filtering, trusted-proxy rate-limit sources, durable audit records, digest-stored invitation
codes, the independently protected and verifiable deletion ledger, the frontend extension v1 floor, and
delegated engineering choices), ADR 0015 (server-administrator appointment and demotion bounded by the
member-administrator invariant, the operator-only instance-administrator lifecycle, the known-password
change's session effect, audit written with its action, the restore pre-exposure steps, the restricted Markdown
subset, and further delegated engineering choices), and the proposed
`01-product-domain.md`, `02-authentication-and-sessions.md`, `03-roles-and-permissions.md`, and
`04-messaging-and-realtime.md`. It contradicts none of them.

It authorizes no implementation. The confirmed decisions fix *what* actions exist and *who* may perform them,
and ADR 0012 fixes the contract defaults recorded under "Confirmed requirements"; they do not fix a single
endpoint, method, relative path, payload field, status code, WebSocket frame, generator, or package version.
Those are proposals (`P<n>`) or open questions (`S<n>`) below. A proposal is not settled policy, and an
implementation must not cite one as approved. The full specification set must be completed and reviewed before
implementation, and implementation then starts only when the user asks for it separately, as `AGENTS.md`
directs.

### How statements are classified

Every statement below is one of four things, and the kind is marked:

- **Confirmed** — a requirement the user has approved, recorded in an accepted ADR or in
  `01-product-domain.md` to `04-messaging-and-realtime.md`. Quoted or closely paraphrased, with the source.
- **Proposed** — this document's proposal for a contract convention that follows from the confirmed
  requirements but that the user has not approved individually. Marked `P<n>`. The user may accept, replace, or
  reject each; an implementation must not treat a proposal as settled policy.
- **Open** — deliberately not decided. Marked `S<n>` and repeated in "Open questions". Only the user answers
  these. `Q<n>`, `A<n>`, `R<n>`, and `M<n>` refer to open questions in `01-product-domain.md`,
  `02-authentication-and-sessions.md`, `03-roles-and-permissions.md`, and `04-messaging-and-realtime.md`; they are
  not renumbered or answered here.
- **Delegated** — a property an accepted record fixes while leaving the tool or mechanism open, which ADR 0014
  and ADR 0015 make the implementer's choice. Marked `D<n>`, it needs no user answer and no new record provided
  the choice satisfies every stated constraint, and it is recorded with the implementation's pinned
  dependencies.
  Delegation does not reach a product, security, authority, or policy question, a value no record has examined,
  or an item a record leaves open for the user.

ADR 0012 fixed the contract defaults this document now records as confirmed: `/api/v1` with one active contract
version and additive changes only, cursor pagination for HTTP lists, committed generated TypeScript with a CI
drift check, a single-origin TLS reverse proxy, the session-cookie handshake with no ticket and 30-second
session revalidation, per-stream counter ordering, at-least-once delivery with deduplication and HTTP resync,
body-free event rows, and the restricted Markdown policy. It narrowed S1, S3, S4, and S6 to the details those
decisions leave open, and resolved the handshake-presentation question `02` records as A16. ADR 0013 confirms
that a signed-in account may change a password it knows in v1 and leaves the operation, confirmation, audit,
validation, and errors open (`02` A15). ADR 0015 fixes that change's session effect — every other session of the
account is revoked while the session making the change stays valid — and fixes server-administrator appointment
and demotion, the operator-only instance-administrator lifecycle, audit coupled to its action, the restore
pre-exposure steps, the restricted Markdown subset with a delegated renderer, and the delegated invitation
encoding, default rate-limit thresholds, and counter serialization. What each decision leaves open is named at
the point it matters.

This document is reconciled with ADR 0014. ADR 0014 fixes that a revoked or ended session's WebSocket
connection is closed promptly, without waiting for the next revalidation or a delivery, while a lost resource
authorization keeps the connection and filters only that resource; that a rate limit counts a source
established through the deployment's configured trusted proxy chain; that an audited action produces a durable
record that survives a restart; that an invitation code is generated at high entropy and stored only as a
digest; that the deletion ledger is independently protected and its reapply is verifiable before exposure; that
frontend extension v1 includes a versioned manifest and at least one documented navigation contribution point;
and that enumerated engineering choices are the implementer's within approved constraints. Those outcomes are
stated as fixed below, and S1 to S6 and the inventory cover only the mechanics and values the records leave
open. The reconciliation answers no open question and changes no document's status.

This document is also reconciled with ADR 0015. ADR 0015 fixes that any member holding the Administrator
position may appoint and demote server administrators, with demotion refused where it would leave no
administrator who is a current member; that instance-administrator authority is appointed and removed by an
operator-run command-line action rather than an in-product operation; that a signed-in known-password change
ends the account's other sessions while the session making the change stays valid, and each ended session's
WebSocket closes (ADR 0014); that an instance administrator may end an account's session but may never set,
reset, or recover a password; that an audit record is written as part of its action and the action fails when
the record cannot be written; that a restore enforces expired edit-history retention and invalidates every
session and outstanding invitation in the restored data, requiring every account to sign in again, before
exposure, while a password changed after the backup may be lost; that message Markdown is the restricted subset
with raw HTML escaped, only `http`, `https`, and `mailto` links navigable, a disallowed link rendered as inert
text, and no remote image loaded; and that the maintained Markdown renderer, the invitation encoding, the safe
default rate-limit thresholds, and counter serialization are the implementer's choices within the stated
constraints. The appointment and demotion interfaces, the post-backup credential loss, and the exact Markdown
syntax remain open.

Where a proposal depends on an open answer, the dependency is named. Nothing here may be read as choosing an
answer to an open question. In particular:

- A **confirmed action** is not a **confirmed endpoint**. The inventory in "Confirmed action inventory" lists
  semantic actions the product must expose somewhere; the call shapes beside them are illustrative proposals.
- A **confirmed domain error identifier** is not a **confirmed HTTP status code**. The identifiers in
  `01-product-domain.md` and `03-roles-and-permissions.md` name domain failures; their transport mapping is
  `S2`.
- **Generated TypeScript types** describe the HTTP schema. They are not the WebSocket protocol, not a runtime
  authorization check, and not a substitute for the backend's current-state authorization.

## Confirmed requirements

### Transport, schema, and packaging

- HTTP carries request/response operations and WebSockets carry real-time chat updates, served by the same
  backend process (ADR 0001; `AGENTS.md`, "First release"). Every HTTP operation lives under the `/api/v1` path
  prefix (ADR 0012).
- The backend's OpenAPI schema is the source for generated frontend API types. Frontend request and response
  types are generated from that schema rather than hand-maintained in parallel, and the generated output is
  committed to the repository, deterministic, and not edited by hand; CI regenerates it and fails, naming the
  files that drift, when the committed output differs from what the schema produces (ADR 0001; ADR 0012). The
  generator tool, its exact version, and the command are the implementer's choice within those constraints
  (D1; ADR 0014); the output location, whether WebSocket frames get their own generated schema and check, and
  whether the output records a schema version or hash remain open (S4).
- The first release has one active contract version, and changes within it are additive: new operations, new
  optional fields, and new event types may be added, and an existing field's name, type, meaning, or
  required-ness does not change, so an older generated client keeps working against a newer backend. A change
  that cannot be expressed additively needs a new contract version, which is later work; how a version is
  deprecated or retired is open (ADR 0012; S1).
- The backend is distributed as a PyPI package and the frontend as an npm package. They are separate build
  artifacts that talk over the network; a deployment may therefore run backend and frontend builds that were not
  produced together (ADR 0001; `AGENTS.md`). Additive compatibility is what makes that skew safe within one
  contract version; it does not make a frontend built for a different contract version safe.
- A supported deployment serves the frontend build and the HTTP and WebSocket API from one public origin. A
  reverse proxy terminates TLS, serves the frontend, and forwards HTTP and WebSocket traffic to the backend,
  which is reachable only through that proxy; the approved-origin list therefore holds one explicitly configured
  entry for the deployment (ADR 0012). A split-origin or CORS deployment is not part of the first release. The
  proxy product and configuration, certificates, timeouts and keepalive, loopback mode, CSP, and health checks
  are open (S6; area 6).
- One deployment runs one backend process and one PostgreSQL database. PostgreSQL is the source of truth, with
  one approved exception: the deletion ledger is durable state kept outside the database being restored and is
  deliberately not reconstructible from it (ADR 0001; ADR 0010). Every other external copy must be
  reconstructible from PostgreSQL; no broker, shared cache, Dragonfly, or Ceph S3 is assumed, and the exception
  licenses no replica, cache, or event-log archive (ADR 0001; ADR 0010).
- A write that must produce a real-time effect records a domain event in the same PostgreSQL transaction as the
  state change it describes. Delivery reads that log after commit and never publishes ahead of it (ADR 0001).
- HTTP list responses paginate by an opaque cursor that identifies a position, not by an offset. The cursor's
  encoding and the details of its opacity are the implementer's choice within that constraint (D2; ADR 0014).
  The order of each list, the page-size default and cap, the direction of paging, the response for a missing or
  invalid cursor, and whether the event-resume position reuses the same form are open (ADR 0012; S3). A list
  read stays authorized per request; pagination is not a subscription or a cache (ADR 0003; ADR 0010).

### Authentication and the WebSocket handshake

- The first release authenticates with a local username and password (ADR 0001). Registration is refused until
  deployment setup has completed and is open without an invitation afterwards; no registration grants
  instance-administrator authority and the first registrant is never promoted (ADR 0003). A signed-in account
  that knows its current password may change it; this is a credential change, not recovery; the new password is
  subject to the confirmed Argon2id and 12–128-character policy; on success every other session of the account
  is revoked and the session making the change stays valid, with each revoked session's WebSocket closed
  promptly (ADR 0014; ADR 0015); and the operation, confirmation or re-authentication, audit, validation,
  concurrent-session handling, and errors are open (`02` A15; ADR 0013; ADR 0015).
- Registration and sign-in are rate limited in the first release, operator-configurable, and limited as
  separate domains. Each counts a source established through the deployment's configured trusted proxy chain:
  a forwarding header is honoured only when it arrives from a configured trusted proxy, so an untrusted request
  cannot choose the counted source (ADR 0003; ADR 0014). The safe default thresholds are the implementer's
  choice within those constraints (D5; ADR 0015); windows, keying beyond the client source, header names, the
  trusted-hop rule, configuration keys, what an absent configuration does, enforcement location, and the
  refusal response are open (`02` A8).
- A session is server-side and revocable, with a 30-day absolute lifetime and a 7-day idle timeout (ADR 0012).
  Its opaque credential travels in a browser cookie; PostgreSQL stores only a digest; every response that sets
  the cookie sets `Secure` and `HttpOnly`, and the cookie is host-only with the `__Host-` prefix,
  `SameSite=Lax`, `Path=/`, and no `Domain` (ADR 0003, ADR 0004; ADR 0012). The literal cookie name, expiry
  attribute, and browser-refresh behaviour are open (`02` A1).
- The session credential never appears in a URL, query string, fragment, or other referrer-leaking location, and
  it is never logged; the first release introduces no handshake ticket, so no ticket can appear in one either
  (ADR 0005; ADR 0012).
- A WebSocket handshake authenticates the session before the connection is upgraded, presenting the same
  session cookie the HTTP API uses. A handshake that presents no credential, or an invalid, expired, or revoked
  one, is refused. A message sent after the handshake is never an authentication step (ADR 0006; ADR 0012).
- An open connection's session is revalidated against current session state at least once every 30 seconds,
  beside the per-event delivery-time authorization below. This is a safety net for expiry and revocation; it is
  not a timing bound for authorization changes, and it does not retract already-delivered content. When a
  session is revoked or ended, every open WebSocket connection authenticated by it is closed promptly —
  without waiting for the next revalidation, a delivery attempt, or a client message — and the revalidation
  remains only the safety net for a revocation that path misses (ADR 0014). A lost resource authorization is a
  different event: it stops that resource's delivery while the connection and unrelated streams continue
  (ADR 0010). A session that has merely reached its absolute or idle deadline is a separate case; what its
  connection does, the close code and reason text, how the closure reaches a live connection, how a client
  distinguishes it from a network failure, and — for that expiry-only case only — whether a receive-only
  connection is treated the same remain open (`02` A23; ADR 0014). A revoked or ended session's connection is
  closed whether it is sending or receiving (ADR 0014).
- An authenticated handshake checks the request's `Origin` against approved origins taken only from trusted
  operator configuration or a trusted configured base URL. Missing, empty, or unusable configuration refuses
  handshakes; wildcards are rejected; each entry approves only itself; a missing, empty, `null`, or malformed
  `Origin` is refused (ADR 0003 to ADR 0006). The single-origin deployment's one frontend entry is configured
  explicitly; the keys, comparison rule, and refusal reporting are open (ADR 0012; `02` A22).
- The CSRF defence is a synchronizer token issued to the page by the server and validated server-side, so it
  stays effective without JavaScript reading the `HttpOnly` session cookie; `HttpOnly` is never relaxed or
  duplicated for it, and `SameSite=Lax` supports the token without replacing it (ADR 0005; ADR 0012). The
  token's name, carrier, issuance, binding, rotation, lifetime, protected requests, and refusal are open
  (`02` A1).

### Authorization

- Every authorization decision is scoped to one instance. A session issued by one instance authenticates
  nothing on another (ADR 0001, ADR 0003). The enforcement detail is proposed in `02` P17; it is not a
  separate confirmed source.
- Authorization reads the actor's current membership, ladder position, and administrator status. A removed,
  demoted, or revoked account fails a check its former state would have passed
  (`03-roles-and-permissions.md`, "Current state and denial").
- A denial is decided by the backend. Hiding or showing a control in the frontend is not an authorization
  decision, and a direct request that bypasses the frontend is refused by the same rule
  (`03-roles-and-permissions.md`).
- A denied action changes no state (`01-product-domain.md`, journey 8;
  `03-roles-and-permissions.md`).
- A WebSocket connection adds no authority of its own. Every message or event it carries is subject to
  authorization at the scope of the resource it concerns, against current state
  (`03-roles-and-permissions.md`, "Authorization model"; `04-messaging-and-realtime.md`). Every delivered event
  is authorized against current state immediately before delivery, a subscription check is not sufficient by
  itself, a lost access stops that resource's delivery, and the connection and unrelated direct messages
  continue (ADR 0010).
- Instance-administrator server authority follows membership. An instance administrator that is a current
  member of a server is a server administrator there with the confirmed powers; a non-member instance
  administrator is not, gains no server content access, and keeps only the recovery capability (ADR 0010).
  Exercising recovery is audited without copying content (ADR 0011); the record's storage, retention, readers,
  and full field set are `02` A18's. The status is separate authority evaluated beside the ladder, conditioned on
  a current membership and independent of holding the Administrator position; the ladder stays exactly two
  positions and Administrator remains the only administrator-counting one. Further instance-administrator
  permissions remain open (`03` R1, R6; `01` Q6; ADR 0012). Appointment to and removal from the authority are
  operator-run command-line actions, not in-product operations, and the contract exposes neither (ADR 0015);
  the command's shape, account identification, and re-run behaviour remain area 6's and `02` A10's.
- Any member holding the Administrator position may appoint another server member as a server administrator; no
  instance administrator, higher role, or separate authority is required, and a member instance administrator
  already holds that power. Any member holding the Administrator position may also demote a member from
  Administrator to Member, and demotion is refused where it would leave no member administrator. The operation,
  interface, confirmation step, acceptance, audit, and response when the target is not a member remain open
  (`03` R2; ADR 0012; ADR 0015); further role management and role-removal edges beyond this pair remain open.
- A server administrator may revoke and restore a private channel creator's access, but the revoke power does not
  apply while the creator counts as a server administrator, whether by holding the Administrator position or by
  membership-conditioned instance-administrator authority. The restore power, the creator's management while
  access is not revoked, administrator control after the creator leaves, and the grant clearing stay as ADR 0002
  and ADR 0008 record them; what happens when the creator loses administrator status stays open (ADR 0012; ADR
  0013; Q10; R4).

### Invitation secrecy

- An invitation code is an unguessable, single-use bearer secret generated at high entropy from a
  cryptographically secure random source and stored only as a digest, never verbatim, so the stored form cannot
  be presented as an invitation; its value is not derivable from the server, the issuer, an account, the issue
  time, or any other predictable input (ADR 0011; ADR 0014). Its encoding is the implementer's choice within
  those constraints (D4; ADR 0015); its entropy floor, length, digest algorithm, salting or peppering and its
  secret, lookup form, delivery, and link mechanism are open (`01` Q7).
- Acceptance attempts are rate limited in the first release, operator-configurable, and limited as a domain
  separate from registration and sign-in (ADR 0011; ADR 0003). The counted source is established through the
  deployment's configured trusted proxy chain: a forwarding header is honoured only when it arrives from a
  configured trusted proxy, so an untrusted request cannot choose the counted source (ADR 0014). The safe
  default thresholds are the implementer's choice within those constraints (D5; ADR 0015); windows, keying
  beyond the client source, header names, trusted-hop rule, configuration keys, and the refusal response are
  open (`01` Q7; `02` A8).
- An invitation code never appears in a log Concord writes, which covers application logs, access logs, error
  bodies, crash reports, metric labels, and audit records (ADR 0011). An invitation may be delivered as a link
  that carries the code only while the invitation page and any redirect keep it out of a `Referer` header sent
  to another origin and the server does not record the request line, query string, or path containing it in a
  log (ADR 0011). Whether links are offered, the mechanism that achieves that, and any other delivery channel
  are open (`01` Q7); how a deployment's proxy-level access logs are configured is area 6's. Where an
  illustrative shape below carries the code, it carries it in a request body rather than in a path, query
  string, or other logged location.
- The contract's wire representation of an invitation — an opaque value in a request or response field, a link
  that embeds it, or another form — is not decided (`01` Q7).

### Administrator access, audit, and disclosure

- Each of the following administrator actions is audited: an instance administrator viewing the current
  contents of a direct-message conversation; an administrator viewing previous versions of a message (a
  server administrator for a server message, an instance administrator for a direct message); a server
  administrator deleting another member's server message; and an instance administrator exercising server
  recovery (ADR 0011; ADR 0003).
- Each audited action produces a durable record: written to durable storage that survives a process restart and
  is not held only in memory, dropped as a best-effort log line, or emitted only to a stream an operator may not
  have collected (ADR 0014).
- An audit record names the acting account, the affected resource — the conversation, the message, or the
  server — the action, and the time. It identifies the access and does not copy the conversation, message,
  previous version, or other content, and it contains no credential or session value (ADR 0011; ADR 0003).
- The record is written as part of the audited action, and the action fails if the record cannot be written, so
  no audited action succeeds without its record (ADR 0015). Audit storage, retention, readers, the full field
  set, and whether refused attempts are also recorded are open (`02` A18; area 6 `O7`; ADR 0014). The contract
  exposes no operation that reads or edits audit records.
- Users are told that instance administrators can access their direct messages. The notice must be available
  to an account before it relies on direct messages for privacy; its placement, timing, and wording are open
  (`03` R6; ADR 0011).

### Messages, privacy, and deletion

- An author may edit and delete their own messages. An edit is allowed strictly before creation plus 24 hours
  and is refused at and after that instant with the domain error `EditWindowExpired`; the UI must hide the edit
  affordance at and after the boundary (ADR 0002).
- Previous versions are visible only to server administrators for server messages and to instance administrators
  for direct messages. A non-administrator author cannot view their own previous versions, and history access
  grants no other access (ADR 0002). Each administrator view of a previous version is audited without copying
  the content (ADR 0011); audit storage, retention, readers, and field set are `02` A18's.
- Deleting a message removes its current content and all previous versions from the active store. Deleted
  content may remain in Concord-controlled backups until they expire; the default backup retention is 90 days,
  the only approved exception. Restored data must have message deletions reapplied before exposure to service
  users; the deletion ledger is a protected store outside the database being restored, is independently
  protected so restoring the database or handling its backups cannot grant write access to it or discard it,
  must outlive any backup that could contain deleted content, and a restore fails closed until it is reapplied
  and verified (ADR 0002; ADR 0010; ADR 0014). Before exposure a restore also enforces expired edit-history
  retention, invalidates every session and outstanding invitation in the restored data so every account must
  sign in again, and a password changed after the backup may be lost because the restored hash is the earlier
  one, with safe handling of that unresolved (ADR 0015). The operator's procedure must establish that the
  ledger is intact and covers the period the restore needs and that the reapply completed before exposing data;
  the ledger's contents, storage and protection technology, verification mechanism and evidence, and reapply
  procedure remain open (`04` M4; ADR 0014).
- Non-private channels are visible to every server member. A private channel is visible to its creator (unless
  access is revoked while the creator is not a server administrator), to explicitly added server members, and to
  all server administrators; everyone who can see it can send there (ADR 0002; ADR 0012).
- Each channel and each direct-message conversation is an ordering stream. Events appended to a stream take the
  next value of a counter held for that stream, so a lower value always committed before a higher one in that
  stream; no order is claimed across streams, and message history is read in the same per-stream order as
  delivery. How the counter is serialized against concurrent appends is the implementer's choice within that
  ordering constraint (D6; ADR 0015); how a rolled-back allocation is represented and where control events are
  ordered stay open (ADR 0012; `04` M1).
- Delivery is at-least-once. A client may see an event twice after a restart, a replay, or a reconnect boundary,
  and deduplicates by the event's stable identifier, which is not an ordering value. A client that cannot resume
  from its position resyncs current state over HTTP and subscribes from the current end; message history
  therefore never depends on event-log retention. Event rows carry identifiers and metadata, never a message
  body. Cursor durability, the replay/live handoff, slow-consumer policy, maximum backlog, event-log retention,
  the refusal identifier for an unavailable replay, and reconnect behaviour stay open (ADR 0012; `04` M2, M3).
- Message bodies render as restricted Markdown in the approved first-release subset: ordinary formatting, lists,
  blockquotes, code, and links. Raw HTML is escaped and displayed as text rather than interpreted; a link
  becomes navigable only for the `http`, `https`, or `mailto` scheme, and a link outside those schemes renders
  as inert text; no remote image is loaded (ADR 0011; ADR 0012; ADR 0015). The maintained sanitizer or
  allowlist renderer is the implementer's choice within that policy and is pinned with the implementation
  (D3; ADR 0015). The exact syntax, how a disallowed link or image syntax is displayed beyond inert text,
  whether rendering happens on the server, the client, or both, the stored form, and body-length limits stay
  open (`01` Q14; `04` M6).
- A direct-message conversation is 1:1 between two registered accounts. No blocking exists in the first
  release. Instance administrators may view current direct-message contents, and each such view is audited
  without copying the contents; users are told that instance administrators can access their direct messages,
  with the notice's placement, timing, and wording open (`01` Q6; `03` R6; ADR 0011). Further administrator
  powers are open (`01` Q6, Q12; ADR 0002).
- A server administrator may delete another member's server message, and each such deletion is audited without
  copying content; whether other administrators may delete server messages, and whether instance
  administrators may delete direct messages, are open (`01` Q6, Q13; ADR 0011).
- Server membership changes do not affect direct messages (ADR 0002).

## Scope

In scope: the semantic operations the confirmed decisions require, their authorization inputs and dependencies,
the HTTP versus WebSocket boundary, proposed request and response conventions, the error model and its
transport mapping, input handling, opaque identifiers, pagination and list ordering, HTTP and WebSocket
versioning, the OpenAPI-to-TypeScript generation workflow, the WebSocket frame schema boundary, and the privacy,
deletion, and restore constraints every response and event must respect.

Open in this document rather than out of scope: version deprecation and retirement and any frontend/backend skew
handling beyond the confirmed additive rule (S1), the error envelope and status mapping (S2), list ordering,
page sizes, paging direction, and invalid-cursor response (S3; the cursor encoding is the implementer's choice,
D2), the output location and schema-version record of the generation workflow (S4; the generator, its version,
and the command are the implementer's choice, D1), the WebSocket protocol schema and refusal reporting (S5), and
the deployment's proxy product, certificates, timeouts, CSP, and other configuration details (S6; area 6). The
`/api/v1` prefix, one active contract version, additive compatibility, cursor pagination, committed generated
TypeScript with a CI drift check, the single-origin TLS proxy, prompt closure of a revoked session's
connection, trusted-proxy rate-limit sources, digest-stored invitation codes, durable audit coupled to its
action, the independently protected and verifiable deletion ledger, the frontend extension v1 floor,
server-administrator appointment and demotion bounded by the member-administrator invariant, the operator-only
instance-administrator lifecycle, the known-password change's session effect, the restore pre-exposure steps,
and the restricted Markdown subset are fixed by ADR 0012 to ADR 0015, not open here. The underlying product,
authentication, authorization, and delivery questions remain open in areas 1 to 4 and are named where this
document depends on them.

Out of scope: registration and sign-in mechanics beyond their contract surface (area 2); the permission
catalogue and authorization decisions themselves (area 3); control-event ordering, event retention,
slow-consumer policy, and the deletion ledger's contents, storage and protection technology,
verification mechanism, evidence, and reapply procedure (area 4; ADR 0010 and ADR 0014 fix the ledger's external
protected store, its independent protection, the verifiable reapply, and the fail-closed gate; ADR 0012 fixes
per-stream ordering, at-least-once delivery, body-free events, and cursor pagination; ADR 0015 delegates
counter serialization, D6); deployment setup and the operator commands that appoint or remove instance
administrators, packaging, configuration keys, backup tooling, and the proxy configuration (area 6); frontend
extension points
(area 7; ADR 0014 fixes the v1 floor of a versioned manifest and one navigation contribution point); federation
(area 8); file uploads, voice, video, horizontal scaling, runtime plugins, and GitLab SSO (ADR 0001's deferred
list).

## Terms

| Term | Meaning |
| --- | --- |
| **Operation** | A semantic action the product must expose, such as "create a channel" or "edit a message". An operation is confirmed only where areas 1 to 4 confirm its authority. |
| **HTTP operation** | A proposed mapping of an operation to an HTTP method and relative resource path. The `/api/v1` prefix is approved (ADR 0012); no method or relative path is. |
| **WebSocket frame** | A proposed message shape exchanged after an authenticated handshake. No frame name or field name is approved. |
| **Contract** | The set of HTTP operations, request and response schemas, error shapes, and WebSocket frames the frontend and backend agree on. |
| **OpenAPI schema** | The machine-readable HTTP schema FastAPI emits. ADR 0001 makes it the source for generated frontend types. |
| **Generated type** | A TypeScript type or client produced from the OpenAPI schema. It is a build artifact, not a runtime authority. |
| **Error category** | A transport-level classification such as unauthenticated, forbidden, conflict, or validation failure. It is not a replacement for a confirmed domain error identifier. |
| **Cursor** | An opaque position in a list or stream. HTTP lists paginate by cursor (ADR 0012); the encoding and opacity details are the implementer's choice within that constraint (D2; ADR 0014), while list order, page sizes, direction, and invalid-cursor behaviour stay open (S3), and whether a message cursor carries area 4's `(stream, sequence)` position is proposed. |
| **Resync** | Fetching current state over HTTP after replay is unavailable or a cursor is unusable (ADR 0012). |
| **Deletion ledger** | The durable record, kept outside the database being restored, that lets a restore identify messages deleted after a backup. ADR 0010 approves it as the one external durable store and ADR 0014 requires it to be independently protected from the database and its backups; it must outlive any backup containing deleted content, and a restore fails closed until it is reapplied and the operator's procedure has verified the ledger and the reapply. Its storage and protection technology, contents, verification mechanism, evidence, and reapply procedure are `04` M4's. |

## Contract boundaries

### HTTP carries request and response

ADR 0001 assigns request/response operations to HTTP. Every confirmed action in the inventory below is
therefore an HTTP operation unless it is a real-time subscription or delivery. Registration, sign-in, sign-out,
server and channel management, invitations, membership changes, message reads and writes, history reads, direct
messages, and instance-administrator reads are all request/response operations.

**P1 — HTTP writes and reads; WebSockets deliver events.** This document follows area 4's proposal (P13) that
message sends, edits, and deletes are HTTP requests and that the authenticated WebSocket carries committed
server-to-client events, not a second write path. P1 is conditional on `04` M2: if the user chooses a WebSocket
write path, that path needs its own refusal, idempotency, authorization, and ordering rules, and this contract
does not define it. ADR 0001 fixes the transport split, not which operations are writes.

### WebSockets carry real-time chat updates

The WebSocket surface is for subscriptions, replay, and server-to-client events. It is authenticated during the
handshake and origin-checked before the upgrade (ADR 0003 to ADR 0006). It adds no authority and is never an
authentication step after the handshake.

The handshake presents the session with the same session cookie the HTTP API uses. No separate handshake ticket
is introduced in the first release, and no credential or ticket travels in a URL, query string, fragment, or
other referrer-leaking location (ADR 0012; ADR 0005). Because the cookie is `SameSite=Lax`, a browser does not
attach it to a cross-site handshake, so such a handshake lacks a credential as well as failing the origin check;
the origin check remains the authoritative gate, and the cookie attribute is not substituted for it (ADR 0012).
An open connection's session is revalidated against current session state at least once every 30 seconds,
beside the per-event delivery-time authorization below. When a session is revoked or ended, every open
connection authenticated by it is closed promptly, without waiting for the next revalidation, a delivery, or a
client message; a lost resource authorization is a different event and filters only that resource (ADR 0010;
ADR 0014). A session that has merely reached its absolute or idle deadline, the close code and reason text, how
the closure reaches a live connection, and how a client distinguishes it from a network failure remain `02`
A23's. The origin configuration keys, permitted schemes and ports, comparison rule, malformed-origin reporting,
and refusal response remain `02` A22's.

### Neither carries operator or out-of-band actions

Deployment setup (`02` A10), appointment to and removal from instance-administrator authority (ADR 0015), backup
and restore (`04` M4; ADR 0010; area 6), direct database access, setting, resetting, or recovering another
account's password (`02` A19), and account deletion (`01` Q15) are not user-facing contract
operations in the first release. Setup may be a CLI command, a one-time URL, or another operator action; that
choice belongs to area 6 and A10, and this document does not expose a public setup endpoint as a consequence.
The same applies to the operator command that appoints or removes an instance administrator: it is not an API
route (ADR 0015). An instance administrator ending another account's session is a confirmed in-product action
and is inventoried below; no credential reset accompanies it.
Backup and restore are operator procedures, not API routes; no endpoint may read a backup or trigger a restore.

### The boundary is not a security boundary by itself

The HTTP and WebSocket surfaces are both fronted by the backend's authorization. A generated client that
contains an operation, a TypeScript type that includes an administrative field, or a frontend control that
offers an action does not grant it. A direct request without the frontend is refused by the same server-side
rule (`03-roles-and-permissions.md`, "Current state and denial").

The backend exposes no extension surface that could add an operation, route, permission, role, or event type:
backend extensibility is source-level only, so an operator extends it by changing the deployed package itself
(ADR 0012). The frontend extension API v1 is required to include a versioned manifest in which an extension
declares the interface version it targets, and at least one documented navigation contribution point
(ADR 0012; ADR 0014; area 7). The manifest's format and fields, the navigation point's contract, and further
points remain area 7's. A frontend extension built against the v1 extension API cannot bypass backend
authorization, the generated contract, the CSRF defence, the WebSocket handshake and origin check, or the
rendering policy (ADR 0012; ADR 0014; area 7).

## Confirmed action inventory

The tables below list the actions whose authority areas 1 to 4 confirm, the actor and check each depends on, the
domain errors already named, and the open questions that shape or block the contract. The **proposed call
shape** column is illustrative only: method, path, and field names are `P2` proposals, not approved endpoints.
An operation marked **blocked** may have confirmed authority but cannot be exposed until the named mechanism or
representation question is answered.

A row marked **supporting** is a proposed convenience read, not a separately confirmed action: it exposes no
authority beyond the confirmed read it supports. The two WebSocket subscribe rows and the replay row are
transport operations for the confirmed read visibility, not separate user permissions. This document does not
invent a user action merely because a frontend would find it convenient.

The columns are:

- **Action** — the semantic operation.
- **Actor and check** — who may perform it and what the backend must evaluate.
- **Proposed call shape** — an illustrative HTTP method and resource, or a WebSocket subscription. Not
  approved.
- **Confirmed refusals** — domain identifiers already named by areas 1 to 4.
- **Dependencies** — open questions that gate or shape the operation.

### Session, registration, and identity

| Action | Actor and check | Proposed call shape | Confirmed refusals | Dependencies |
| --- | --- | --- | --- | --- |
| Register | A visitor; allowed only after deployment setup completes; creates one account and no membership | `POST /…/registrations` | `UsernameAlreadyTaken` | A2, A3, A4, A7, Q2, Q3; **blocked by A3/A4** for the request and response, and by A2/A7 for the conditions and credential storage |
| Sign in | A visitor with a local username and password; creates a server-side session | `POST /…/sessions` | `InvalidCredentials` (proposed name; A5 decides disclosure) | A5, A7, A8, Q2; **blocked by A5** for the response and **A8** for throttling; A7 for hashing |
| Sign out | A session holder; ends the session used for the request; a repeat is harmless (proposed in `02` P14) | `DELETE /…/session` | None named | A6 (scope), A21 (revocation latency) |
| End another account's session | An instance administrator; the request ends a session of the target account, is audited with the actor, the affected account, the action, and the time without any session value, and never sets, resets, or recovers a password | `DELETE /…/accounts/{account}/sessions` (illustrative) | None named | A19 (which sessions may be ended, interface, audit storage, retention, readers); A18 (full audit field set); ADR 0015; **blocked by A19** for the interface |
| Change a known password | A signed-in account that knows its current password; a credential change, not recovery; a state-changing request carries the synchronizer token; on success every other session of the account is revoked and the session making the change stays valid | `POST /…/account/password` (illustrative) | None named | A15 (operation, confirmation or re-authentication, audit, validation, concurrent sessions, errors); ADR 0013; ADR 0015 (session effect); **blocked by A15** for the operation |
| Read the current account | **Supporting.** A session holder; returns the account the session names | `GET /…/session` | None named | A11, Q3, Q4; **blocked by A11** for the session-error response |
| Read the instance's public setup state | **Supporting.** A visitor; tells the frontend whether registration is open, without disclosing instance identity beyond Q1 | `GET /…/instance` | None named | A10, A2, Q1 |

The current-account read is a proposed supporting operation: the frontend must know which account the session
names and whether registration is open before it can render. It creates no authority and returns no session
material. The setup-state read is not the deployment-setup action; it only reports whether setup has completed,
and the setup mechanism remains A10's. Whether the setup state is exposed separately or folded into the
registration response is a contract detail, not a policy decision.

The known-password change is a confirmed operation (ADR 0013), not a proposal: a signed-in account that knows
its current password may change it, and no self-service reset or recovery path exists. Its request shape,
whether the current password is re-entered or the account re-authenticated, whether it is audited, its
validation, its concurrent-session handling, and its errors are A15's, so the call shape above is illustrative
and not an approved endpoint. The session effect is fixed: every other session of the account is revoked and
the session making the change stays valid, and each revoked session's WebSocket closes promptly (ADR 0014;
ADR 0015). That an instance administrator may end an account's session is confirmed and inventoried below, and
no administrator may set, reset, or recover a password (ADR 0015).

### Servers, channels, and members

| Action | Actor and check | Proposed call shape | Confirmed refusals | Dependencies |
| --- | --- | --- | --- | --- |
| Create a server | An instance administrator on the resource's instance; creation grants membership, Administrator, and the named first channel | `POST /…/servers` | `ServerCreationForbidden` | Q5, Q9; `01` T16 |
| List servers the account can see | **Supporting.** A current member; returns the servers the account belongs to; a non-member instance administrator sees none | `GET /…/servers` | None named; the list is scoped to the account's memberships | R1, R6 (further permissions) |
| Read a server and its roster | **Supporting for the roster.** A current member; a non-member instance administrator is refused | `GET /…/servers/{server}` | `NotAMember` | R1, R6 |
| Create a channel, private or non-private | Any current member; a non-member instance administrator is refused | `POST /…/servers/{server}/channels` | `NotAMember` | Q9, R1, R4, R6 |
| Read a non-private channel | Any current member; a non-member instance administrator is refused | `GET /…/channels/{channel}` | `NotAMember` | R1, R6 |
| Read a private channel | Its creator while access is held, an explicitly added member, or a server administrator; a member instance administrator counts as a server administrator; the creator cannot have access revoked while counting as a server administrator (ADR 0012; ADR 0013) | `GET /…/channels/{channel}` | Not named | R4, R6, Q10 (creator status-loss transition) |
| Manage private-channel access (add or remove a member) | The creator while they have access, or a server administrator regardless (including a member instance administrator); a non-member instance administrator cannot | `POST`/`DELETE /…/channels/{channel}/access/{account}` | Not named | R4, R6 |
| Revoke or restore the creator's access | A server administrator; revocation applies to a creator who is not a server administrator, and does not apply while the creator counts as one, whether by the Administrator position or by membership-conditioned instance-administrator authority (ADR 0012; ADR 0013) | `POST`/`DELETE /…/channels/{channel}/creator-access` | Not named | R4, Q10 (status-loss transition) |
| Leave a server | The member themselves; refused if it would leave no member administrator | `DELETE /…/servers/{server}/membership` | `ServerRequiresAdministrator` | the concurrency mechanism within the invariant is an implementation choice (ADR 0014) |
| Remove a member | A server administrator, including a member instance administrator; no reason required; refused if it would leave no member administrator | `DELETE /…/servers/{server}/members/{account}` | `MemberRemovalForbidden`; `ServerRequiresAdministrator` | the concurrency mechanism within the invariant is an implementation choice (ADR 0014) |
| Appoint a server administrator | A member holding the Administrator position, or a member instance administrator through the administrator powers; the target is a current member; no higher authority or separate approval is required | `POST /…/servers/{server}/administrators` | Not named (non-member target open) | R2 (operation, interface, acceptance, audit, non-member response); ADR 0012; ADR 0015; blocked by R2 for the mechanism |
| Demote a server administrator to Member | A member holding the Administrator position, or a member instance administrator through the administrator powers; no higher authority is required; refused where it would leave no administrator who is a current member | `DELETE /…/servers/{server}/administrators/{account}` (illustrative) | `ServerRequiresAdministrator` | R2 (operation, interface, confirmation, audit); the concurrency mechanism within the invariant is an implementation choice (ADR 0014); ADR 0015; blocked by R2 for the mechanism |
| Recover a server with no administrators | An instance administrator, member or not; restores at least one server administrator without an existing administrator or per-server appointment; recovery grants no membership or server content access by itself; the action is audited without copying content | `POST /…/servers/{server}/recovery` | Not named | R2, R6; A18 (audit storage, retention, readers, field set); blocked by R2/R6 for the mechanism |
| Identify a server that needs recovery | **Supporting, proposed; not an approved endpoint.** An instance administrator, member or not; resolves a reference to a server with no member administrator without granting membership, channel, message, or history access; whether it lists, searches, or requires an identifier is open | `GET /…/servers/needing-recovery` (illustrative) | None named | R2, R6; no disclosure rule is approved, and this supporting read must not be inferred from the confirmed recovery power |
| Delete the last channel | No one; refused when only one channel remains | `DELETE /…/channels/{channel}` | `LastChannelDeletionForbidden` | Q9; the mechanism preventing two concurrent deletions from leaving zero is an implementation choice within the invariant (ADR 0014) |

The member-administrator invariant is confirmed: every server must retain at least one administrator who is a
current member, and a non-member instance administrator never counts (ADR 0010). The refusal is confirmed
wherever an operation would leave no member administrator; how concurrent attempts are kept from both succeeding
is an implementation choice within the invariant (ADR 0014). Demotion authority is confirmed for any member
holding the Administrator position and is bounded by that invariant (ADR 0015), so the demotion row above is a
confirmed action with an open mechanism; the contract must not expose a broader role change or role-removal
operation merely because the invariant appears here, and those edges remain R2's.

Recovery of a server with no administrators is confirmed for any instance administrator, member or not, but the
product has no confirmed way for a non-member instance administrator to learn which server needs recovery. The
supporting "Identify a server that needs recovery" row is a proposed, open convenience read, not an accepted
endpoint: whether it lists servers, requires an identifier, or reveals existence, and what it returns, are
R2/R6's, and no disclosure policy is approved. It grants no membership, channel, message, or history access,
and the confirmed recovery power must not be read as approving a directory of servers.

### Invitations and membership entry

| Action | Actor and check | Proposed call shape | Confirmed refusals | Dependencies |
| --- | --- | --- | --- | --- |
| Issue an invitation | Any current server member; a non-member instance administrator is refused | `POST /…/servers/{server}/invitations` | `NotAMember` | Q7 (entropy, digest design, delivery, link mechanism, revocation, targeting); R1, R6; ADR 0014 (high-entropy generation and digest-only storage); ADR 0015 (encoding is D4) |
| Accept an invitation | Any authenticated account holding a valid, unused invitation; the presented code is verified against the stored digest; acceptance grants membership and is rate limited in a domain separate from registration and sign-in, counting a trusted-proxy-established source | `POST /…/invitation-acceptances` with the code in the request body (illustrative) | `InvitationExpired`; `InvitationAlreadyUsed` | Q7 (digest design, already-member response); A8 (acceptance-limit windows, keying, keys, refusal; safe defaults are D5); ADR 0014; ADR 0015 |
| Rejoin after leaving or removal | A new valid invitation; the member starts at Member | Same as acceptance | Invitation errors | Q7; A8; R1 (Member's permissions) |

The invitation is a confirmed unguessable, single-use bearer secret generated at high entropy from a
cryptographically secure random source and stored only as a digest, never verbatim; its encoding is the
implementer's choice within those constraints (D4; ADR 0015), while its entropy floor, length, digest
algorithm, salting or peppering, lookup form, delivery, and link mechanism are open (ADR 0011; ADR 0014;
`01` Q7). The wire representation is not decided: the contract may carry the code as an opaque field
or deliver a link that embeds it, but the format and the link mechanism are Q7's and must not be fixed here.
The illustrative acceptance call carries the code in the request body, not in the path or query string,
because a path or query string is exactly the part a proxy logs. Acceptance attempts are rate limited as a
domain separate from registration and sign-in, counting a source established through the configured trusted
proxy chain (ADR 0011; ADR 0014), with the safe default thresholds as the implementer's choice (D5; ADR 0015)
and the windows, keying, keys, and refusal response open (`01` Q7; `02` A8).
An invitation code never appears in a log Concord writes — including access logs, error bodies, crash reports,
metric labels, and audit records — and a link is permitted only while the page keeps the code out of `Referer`
headers sent to another origin and the server keeps it out of logged request lines, query strings, and paths
(ADR 0011); area 6 owns the deployment's proxy-level access-log handling. The response for an account that
already holds a membership is open (Q7) and must not be guessed as "already joined" or "refused".

### Messages, history, and direct messages

| Action | Actor and check | Proposed call shape | Confirmed refusals | Dependencies |
| --- | --- | --- | --- | --- |
| Read current channel messages | Whoever can see the channel | `GET /…/channels/{channel}/messages` | Not named for channel access | M1 (control events; serialization is D6), M2/M3 (pagination/replay), Q16 |
| Send a channel message | Whoever can see the channel; send authorization before any write or event | `POST /…/channels/{channel}/messages` | Not named for channel access | Q14, M6, M4 (tombstones), `04` P13 |
| Edit one's own message | The author; strictly before creation plus 24 hours | `PATCH /…/messages/{message}` | `EditWindowExpired` | Q13, Q14; S2 for transport |
| Delete one's own message | The author; no time limit is stated for deletion | `DELETE /…/messages/{message}` | None named | Q13, Q16, M4 |
| Delete another member's server message | A server administrator, including a member instance administrator; a non-member instance administrator is refused; the deletion is audited without copying content | `DELETE /…/messages/{message}` | Not named | Q13, R6; A18 (audit storage, retention, readers, field set) |
| View previous versions of a server message | A server administrator, including a member instance administrator; a non-member instance administrator and a non-administrator author are refused; the view is audited without copying content | `GET /…/messages/{message}/versions` | Not named | Q13, Q16, R6; A18 (audit storage, retention, readers, field set) |
| Start or read a 1:1 conversation | Any registered account; the conversation has exactly two participants; how an account names its peer is a proposed, open supporting read below | `POST /…/conversations`; `GET /…/conversations/{conversation}` | Not named | Q12 (reuse, self-messaging), Q6 (conversation discovery), R6 |
| Resolve a peer account for a direct message | **Supporting, proposed; not an approved endpoint.** Any registered account; resolves an account reference so a 1:1 conversation can be started; returns no conversation content and grants no authority; account discovery, identifier form, and disclosure are open | `GET /…/accounts/{account}` (illustrative) | None named | Q1 to Q4, Q6, Q12, R6; the 1:1 conversation itself is confirmed |
| Read current direct-message contents | A participant, or an instance administrator; how an instance administrator selects a conversation is open; an instance-administrator view is audited without copying the contents | `GET /…/conversations/{conversation}/messages` | Not named | Q6 (further administrator powers and conversation discovery), R6; A18 (audit storage, retention, readers, field set) |
| Send a direct message | A participant | `POST /…/conversations/{conversation}/messages` | Not named | Q12, Q14, M6 |
| View previous versions of a direct message | An instance administrator; participants and other administrators are refused; the view is audited without copying content | `GET /…/direct-messages/{message}/versions` | Not named | Q13, Q16; A18 (audit storage, retention, readers, field set) |
| Subscribe to channel events | Whoever can see the channel; every delivered event is authorized against current state immediately before delivery, and a subscription check is not sufficient | WebSocket subscribe | Not named | R5, M5 (additional live rules), `02` A22, A23; ADR 0012 (cookie handshake, 30-second revalidation) |
| Subscribe to conversation events | A participant; whether an instance administrator receives live DM events is open | WebSocket subscribe | Not named | Q6, R5, M5, `02` A22, A23; ADR 0012 |
| Replay from a cursor | Whoever may see the stream; the cursor must be within retention; resync after refusal uses the normal HTTP reads | WebSocket replay or subscription with cursor | `ReplayUnavailable` (proposed identifier) | M2, M3 (retention, handoff, refusal identifier); ADR 0012 (at-least-once, HTTP resync) |

`EditWindowExpired` is a confirmed domain error. Its HTTP status code, error body, and whether the UI receives
it as a validation failure or a conflict are area 5's transport choices (S2), not a new product decision. A
refused send, edit, or delete changes no state and writes no event
(`04-messaging-and-realtime.md`, "Errors").

Delivery is at-least-once (ADR 0012): a client may see the same event twice and deduplicates by the event's
stable identifier, and a client that cannot resume from its position resyncs current content over HTTP rather
than expecting the event log to replay it. Event payloads carry identifiers and metadata, never a message body,
so the HTTP read is where a client obtains content it missed. The replay/live handoff, slow-consumer policy,
event-log retention, and the refusal identifier for an unavailable replay remain M2 and M3's.

Deleting one's own message and an administrator's deletion of another member's server message use the same
proposed HTTP operation with different authorization, not two routes. The same is true of reading a channel as
a member and reading it as an administrator: one operation, with the backend deciding the audience.

Every audited administrator action in the table — the conversation read, both previous-version reads, the
deletion of another member's server message, and recovery — writes an audit record naming the acting account,
the affected resource, the action, and the time, copying no content and carrying no credential or session value
(ADR 0011; ADR 0003). The record is not part of the HTTP or WebSocket response, and no operation returns or
edits audit records; its storage, retention, readers, and full field set are `02` A18's and area 6's. The
direct-message access notice is a product surface, not an operation of this contract; its placement, timing,
and wording are `03` R6's.

The confirmed instance-administrator powers are already inventoried above: create a server, view current
direct-message contents (the conversation read), end another account's session, count as a server administrator
on every server where it holds a current membership, and recover a server with no administrators. A non-member
instance administrator is not a server administrator, gains no server content access, and keeps recovery
(ADR 0010). The status is separate authority evaluated beside the ladder, conditioned on a current membership
and independent of holding the Administrator position; a member instance administrator reaches server-channel
content through membership and administrator status (ADR 0012). Further permissions remain open (Q6; `03` R1,
R6), but appointment to and removal from the authority are operator-run command-line actions: this contract
exposes no in-product operation that appoints or removes an instance administrator, and no operation lets an
administrator set, reset, or recover a password (ADR 0015). This contract must not expose a general "read any
server" operation as if it were approved.

Starting a direct-message conversation is confirmed, but how an account names its peer is not. The supporting
"Resolve a peer account" row is proposed and open, not an approved endpoint: account discovery, the identifier
form, and any disclosure are Q1 to Q4, Q6, R6, and Q12's. The contract must not expose or imply a general
account directory, username search, or conversation listing as approved; it may carry an opaque peer reference
the user already knows.

The proposed administrator read of direct-message contents is addressed by conversation identifier. How an
instance administrator discovers which conversations exist remains open (Q6), as does how a participant obtains
its own conversation list. Both are open supporting needs, not approved endpoints, and neither should be
inferred from the confirmed read; a participant's own list, if specified, exposes nothing beyond the
participant's confirmed visibility, while an administrator discovery operation remains a disclosure decision.

## Actions with no first-release contract

These actions are either open, explicitly excluded, or deferred. Their absence from the contract is deliberate;
an implementation must not add an operation because a frontend screen would find it convenient.

| Action | Why it has no contract | Source |
| --- | --- | --- |
| Delete or rename a server | Not decided | `01` Q5 |
| Rename or delete a channel other than the last | Not decided; only last-channel deletion is refused | `01` Q9, Q10 |
| Edit the role ladder, names, or permissions | Not decided | `03` R1, R2 |
| Override a permission | Not decided, including whether overrides exist | `03` R3 |
| Change a member's position other than appointment or demotion, or remove a position | Not decided; only appointment and demotion are confirmed | `03` R2; ADR 0015 |
| Appoint or remove an instance administrator in-product | Operator-run command-line action, not an API operation; the command's shape is area 6's and `02` A10's | ADR 0015 |
| Edit another account's message | Not decided | `01` Q13 |
| Delete a direct message as an instance administrator | Not decided | `01` Q13 |
| Block another account | No blocking exists in the first release | ADR 0002 |
| Create a group conversation | Direct messages are 1:1 only | ADR 0002 |
| Threads, reactions, mentions | Not decided; this area does not add them | `01` Q14; `04` |
| Presence, typing indicators, read receipts, search, notifications, push | Not specified | `04`, "Out of scope" |
| Upload a file | Deferred | ADR 0001 |
| Voice or video | Out of scope | ADR 0001 |
| Deactivate or delete an account | Not decided | `01` Q15 |
| Regain access without the current password (self-service reset or recovery) | No self-service reset or recovery exists in the first release; a signed-in known-password change is a separate confirmed operation | ADR 0012; ADR 0013; `01` Q15 |
| Reset another account's credential | No administrator credential reset is granted; an instance administrator may end an account's session but may never set, reset, or recover a password | ADR 0015; `01` Q15; `02` A19 |
| Read, export, or edit audit records or authentication logs | No audit-read authority is confirmed; the contract writes the confirmed durable records (ADR 0014), each as part of its action (ADR 0015), but exposes no way to read them; storage, retention, readers, and field set are open | ADR 0011; `02` A18; area 6 `O7` |
| Deployment setup over HTTP | Mechanism open; operator action, not a public user action | `02` A10; area 6 |
| Read a backup or trigger a restore | Backup and restore are operator procedures; deletions must be reapplied from the independently protected ledger and the reapply verified before exposure, the restore fails closed until then, and before exposure it also enforces expired edit-history retention and invalidates every session and outstanding invitation in the restored data (ADR 0015) | `04` M4; ADR 0010; ADR 0014; ADR 0015; area 6 |
| Federation discovery or cross-instance delivery | Later work | ADR 0001; area 8 |

## Proposed request and response conventions

These proposals make the contract usable without deciding the open product questions. They are not approved
conventions, and S1 to S6 may replace them where they remain open; the ADR 0012 defaults recorded above are
confirmed, not proposed.

### Resources, methods, and operation identifiers

**P2 — Resource-oriented HTTP with stable operation identifiers.** Collections are plural nouns; an item is
addressed by an opaque identifier; state changes use the method that matches the effect. The relative paths in
this document are illustrative; every HTTP operation lives under the `/api/v1` prefix (ADR 0012). The contract
assigns an explicit, stable `operationId` to every operation so that generated client method names do not
change when a route is reorganized; that assignment is proposed. Whether the WebSocket endpoint is versioned is
S1's.

**P3 — Opaque identifiers on the wire.** The client treats every server, channel, message, conversation, account,
and invitation identifier as an opaque string. It does not parse one, construct one, or infer an instance from
one. The wire form of the instance-qualified identifier is Q4's; the first release is single-instance, so the
contract may treat the instance as implied by the session and deployment, but it must not bake a local numeric
identifier into a client-side assumption that a later federation would break.

**P4 — JSON request and response bodies over UTF-8.** Request bodies and responses use JSON. Binary uploads do
not exist in the first release. The exact media type and any content negotiation are proposal details, not
product decisions.

### Input handling

**P5 — The server derives authority-bearing fields.** The client never supplies the acting account, the
instance, the actor's role or administrator status, a message author, a creation or edit timestamp, a stream
sequence, an event identifier, a deletion state, or a history-retention state. The backend derives each from the
session, the resource, and the injected clock. A request that includes such a field is rejected (P6), not
silently trusted.

**P6 — Request models reject unknown fields.** A write request that carries a field the contract does not
define is refused with a validation error. This keeps a client from smuggling an authority-bearing field past a
permissive model and makes a contract change visible. Response consumers ignore unknown fields they do not
understand, so an additive backend change does not break an older frontend (ADR 0012). The exact request models
depend on the open input questions listed in the inventory: registration inputs (A3, Q2, Q3), server and channel
naming (Q5, Q9), message content (Q14), and invitation representation (Q7). The contract must not invent a
required field before those answers.

**P7 — Validation failures never change state and never echo secrets.** A malformed body, an unknown field, an
out-of-range value, or an invalid identifier produces a validation error and no state change. A password, a
session credential, a digest, and a password hash never appear in an error, a log, or a response (`02` P2, P5,
P35; ADR 0003).

**P8 — State-changing requests carry the synchronizer token ADR 0012 confirms, and it works without JavaScript
reading the `HttpOnly` session cookie.** Safe reads do not require the token. The server issues the token to
the page through a response the page can read, and the state-changing request presents it for server-side
validation. The token's name, the header, field, or parameter that carries it, how the page obtains it, whether
it is bound to the session and how, its rotation and lifetime, which requests require it, and the error returned
when it is missing or invalid are A1's. The contract must expose whatever issuance or read operation A1
requires, which this document does not invent in advance. The token is not a session credential and does not
require relaxing the session cookie's `HttpOnly`; it is the value the defence requires the page to send back.
`SameSite=Lax` may accompany it and does not replace it (ADR 0005; ADR 0012).

**P9 — The first release defines no client-supplied idempotency key.** A client must not automatically retry a
write whose outcome it did not observe, because a retry may create a second message, invitation, channel, or
server. This is a recorded limitation, not a claim that duplicate writes are prevented. Whether a later release
adds idempotency keys is not decided here.

### State, conflicts, and concurrency

A write responds with the resulting resource or a minimal acknowledgement, so the client can update without a
second read. The exact response body is a proposal per operation and follows the models the OpenAPI schema
exposes.

The confirmed invariants produce conflicts: leaving, removal, or demotion that would leave no administrator who
is a current member (`ServerRequiresAdministrator`), while role-removal edges beyond demotion remain
undecided; deleting the last channel (`LastChannelDeletionForbidden`);
accepting an invitation twice (`InvitationAlreadyUsed`); editing at or after 24 hours (`EditWindowExpired`).
How concurrent attempts are serialized is an implementation choice within each confirmed invariant (ADR 0014),
so the contract must not promise that two concurrent operations both fail cleanly or that one always wins. It may
promise only that a successful operation does not leave the forbidden state and that a refused operation changes
no state.

## Error model

The confirmed decisions name domain failures but not their transport. This section proposes a two-level error
model, marks the transport choices open in S2, and keeps unnamed denials unnamed.

### Envelope

**P10 — One error envelope for HTTP responses and WebSocket refusals.** The proposed fields are:

| Field | Purpose |
| --- | --- |
| `category` | A stable machine-readable transport category from the table below. Clients branch on this. |
| `domain_error` | The confirmed domain identifier, present only where an area names one. |
| `message` | A human-readable sentence for display and diagnosis. Clients do not parse it. |
| `details` | Optional structured context, such as which request field failed validation. It never contains a secret. |
| `request_id` | An opaque correlation identifier for logs and support. It is not an authorization value. |

The names are proposals. S2 decides the final envelope and whether the same envelope is used for a refused
WebSocket handshake, which happens before any WebSocket frame exists (ADR 0006 leaves the refusal response
open).

### Categories

| Category | Meaning | Typical cause |
| --- | --- | --- |
| `unauthenticated` | No usable session, or the session is expired or revoked | Missing cookie, sign-out, revocation; A11 decides whether the causes stay distinguishable |
| `forbidden` | The session is valid but the account may not perform the action | Non-member, non-administrator, non-participant, missing private-channel access |
| `not_found` | The resource does not exist, or the response deliberately does not disclose that it does | R6 decides whether absence and denial are distinguishable |
| `conflict` | The request conflicts with current state or an invariant | `ServerRequiresAdministrator`, `LastChannelDeletionForbidden`, `InvitationAlreadyUsed`, `InvitationExpired` at the boundary |
| `validation_failed` | The request is malformed or violates a confirmed input rule | Unknown field, bad identifier, invalid body |
| `rate_limited` | A registration, sign-in, or invitation-acceptance limit was reached | Separate limits per domain (ADR 0003; ADR 0011), each counting a source established through the configured trusted proxy chain (ADR 0014); A8 and Q7 decide the header, hop, configuration, value, response, and retry guidance |
| `replay_unavailable` | A WebSocket cursor is outside retention or otherwise unusable | Proposed `ReplayUnavailable`; M2 and M3 decide the trigger |
| `internal` | The server failed and no safe detail is available | Database or event-log failure; the client must not receive a stack trace |
| `handshake_refused` | A WebSocket handshake was refused before the upgrade | Missing or invalid session, unapproved origin, or missing/malformed `Origin`; S5 decides the wire form |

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
| `SetupAlreadyCompleted` | Proposed in `02` only if A10 chooses refusal | `conflict` |
| `ReplayUnavailable` | Proposed in `04`; M2 and M3 decide the trigger | `replay_unavailable` |

The unnamed denials in `03-roles-and-permissions.md` (private-channel access, history access, appointment,
message modification, channel access, conversation access) and in `04-messaging-and-realtime.md` (delivery
backlog overflow, Markdown rejection) get no invented domain identifier here. They use a category, and the
absence of a domain identifier is deliberate: naming one would settle an open question about the denial's
identity or disclosure. A later user answer may name them and add a row to this table.

### Disclosure

Whether a denial reveals that a server, channel, message, conversation, or account exists is open
(`03` R6). The contract must not promise a distinction the authorization layer has not chosen. If R6 chooses
non-disclosure, a `forbidden` and a `not_found` response for the same unauthorized resource may be collapsed
into one observable response, and a confirmed domain identifier may be retained in the server log while the
response carries only the generic category. That substitution is a transport decision under S2, not a change to
the domain rule that produced it.

### Handshake refusals

A refused WebSocket handshake happens before the connection is upgraded (ADR 0006), so it is an HTTP-shaped
response or a transport-level rejection, not an application frame. Whether it returns a status code, an error
body, a close code, or a combination is open; ADR 0006 assigns the refusal reporting to area 5 and leaves
whether it distinguishes a missing credential from a revoked session or an unapproved origin undecided. S5 owns
the choice. Whatever it is, it must not turn into a post-handshake authentication challenge, must not include
the session credential, and must not accept a first message as authentication.

## Pagination and list ordering

**P11 — Cursor pagination, no offset windows.** HTTP list responses paginate by an opaque cursor that
identifies a position, not by an offset; the client sends the cursor back to continue (ADR 0012). Offset
pagination is excluded because inserts and deletions make an offset skip or repeat items. A page size is chosen
by the server; a client may request a smaller page but cannot request an unbounded one. The page-size default
and cap, the cursor's encoding, and whether they are operator-configurable are
S3; the contract must not hard-code an unlimited page.

**P12 — Stable ordering within a list.** A list that has a confirmed order uses it. Message history and
delivery share the per-stream order ADR 0012 confirms: each channel and each direct-message conversation is an
ordering stream, an event or message takes the next value of a counter held for that stream, and a lower value
always committed before a higher one in that stream. No order is claimed across streams. Message history does
not use arrival order, timestamp order, an identity value, or a global sequence. How the counter is serialized
against concurrent appends is the implementer's choice within that ordering constraint (D6; ADR 0015); how a
rolled-back allocation is represented and where control events are ordered are M1's. Lists without a confirmed
order (servers, members, invitations) use a stable tie-break, such as
creation order with an identifier tie-break, so paging does not duplicate or skip an item while the list
changes; the exact ordering is S3, and the cursor encoding is the implementer's choice (D2).

Message history has two directions a chat client may need: older messages before a cursor and newer messages
after one. The contract should express both rather than force the client to reverse a page. Whether the first
release exposes both directions, and what the default is, is S3. A cursor that points at a deleted message is
skipped; the response does not resurrect the message or disclose its content.

A cursor outside retention or one that cannot be resolved is refused rather than silently restarted, because a
silent restart would let a client believe it has a gap-free history. For message streams the refusal identifier
is proposed as `ReplayUnavailable` and the client resyncs over HTTP (ADR 0012; area 4, P9); the identifier and
trigger are M2 and M3's. For non-message lists, an invalid cursor is a validation failure and the client
re-fetches the first page. S3 decides the details.

## Versioning and compatibility

HTTP operations live under the `/api/v1` prefix. The first release has one active contract version, and
changes within it are additive: new operations, new optional fields, and new event types may be added, and an
existing field's name, type, meaning, or required-ness does not change (ADR 0012). An older generated client
keeps working against a newer backend. A change that cannot be expressed additively needs a new contract
version, which is later work; how a version is deprecated or retired is open (S1). `04-messaging-and-realtime.md`
proposes an `event_version` on event payloads (P2), but that is an event schema version, not the HTTP contract
version, and it does not version the request/response surface.

**P13 — The additive compatibility rule.** The confirmed rule applies to every change within `/api/v1`:

- Adding an optional response field, a new operation, a new optional request field, or a new event type is
  compatible.
- Removing or renaming a response field, changing a field's type or meaning, making an optional request field
  required, changing a success status, or changing an error category for the same condition is incompatible.
- An incompatible change creates a new contract version. Deprecation, retirement, whether the WebSocket endpoint
  is versioned, how the real-time protocol negotiates a version, and how a deployment detects or handles
  frontend/backend skew beyond the additive rule are S1's and S5's.

**P14 — CI drift is a build-time artifact check, not a runtime schema match.** CI regenerates the TypeScript
from the OpenAPI schema and fails when the committed output differs, naming the files that drift (ADR 0012).
That check proves the committed artifact is current; it is not a compatibility test between a frontend build and
a running backend, and the contract defines no runtime exact-schema-hash or schema-version rejection of a
client. An older generated client remains usable against a newer backend because changes are additive; that is
the compatibility guarantee, and how a deployment handles other frontend/backend skew is open (S1). Whether the
generated output records a schema version or hash, and whether the backend reports one for diagnosis, are S4's.

**P15 — WebSocket protocol versioning is separate from HTTP versioning.** A connection carries a protocol
version in a proposed server `hello` frame or an equivalent handshake-time signal, and each event carries its
own `event_version`. A change to the HTTP path or error envelope must not silently change the event schema, and
an event schema change must not require a new HTTP path. ADR 0012 leaves whether the WebSocket endpoint is
versioned and how the real-time protocol negotiates a version open (S1, S5); S5 owns the negotiation, and M2
owns whether an unknown event type or a higher `event_version` must be ignorable rather than fatal.

The frontend and backend are separate packages (ADR 0001), so a deployment can run builds that were not produced
together. Additive compatibility is what makes that skew safe within one contract version; it does not make a
frontend built for a different contract version safe. A generated client is a build artifact of one schema, not
a runtime promise that the server still serves that exact schema, and the backend does not reject a client for
a schema mismatch.

## OpenAPI and generated TypeScript workflow

ADR 0001 confirms the direction: the backend's OpenAPI schema is the source, and frontend request and response
types are generated from it rather than hand-maintained in parallel. ADR 0012 adds that the generated output is
committed to the repository, deterministic, and checked for drift in CI. The generator, its exact version, and
the command are the implementer's choice within those constraints (D1; ADR 0014); the output location and
whether the output records the schema version or a hash are S4's.

**P16 — The backend emits a deterministic schema artifact.** The backend build produces an OpenAPI document
from the application without requiring a live database or network access. Operation identifiers, schema keys,
and enum order are deterministic, so the same source produces the same bytes; ADR 0012's determinism
requirement applies to the generated TypeScript output this schema produces. The artifact is versioned with the
backend package or stored in the repository, so the frontend can generate without starting a server. The exact
command is the implementer's choice (D1), and the artifact's storage location is S4's.

**P17 — TypeScript is generated into a dedicated output, committed, and never edited by hand.** Generated
request and response types, and the request functions the frontend uses, are committed to the repository and
reproduce deterministically from the schema (ADR 0012). A proposed header names the generator, its version,
and, if S4 chooses, the source schema version and hash. The frontend imports types
and the request functions from that output. Hand-written request or response interfaces that duplicate the
schema are a defect, because they drift from the contract ADR 0001 requires to be generated.

**P18 — CI regenerates and compares.** A continuous-integration check regenerates the TypeScript from the
schema artifact and fails when the committed output differs, naming the files that drift (ADR 0012). It should
also validate that the schema is a valid OpenAPI document and that every operation has a stable `operationId`.
This keeps the committed artifact current; it is not a version-compatibility check (P14). The generator, its
version, and the command are D1's, and the remaining output details are S4's.

**P19 — The generated client is thin and does not read the session cookie.** It carries transport concerns: the
base URL, the fetch credentials mode the browser needs to attach the `HttpOnly` session cookie, the synchronizer
token's carrier as A1 defines it, JSON serialization, error-envelope decoding, and pagination cursors. The
browser, not JavaScript, owns the session cookie; the client never reads, stores, or re-sends its value. The
client does not carry product rules such as "an author may edit for 24 hours" or "an administrator may remove a
member". Those remain backend decisions and are mirrored in the UI only as affordances, never as authority.

**P20 — OpenAPI documents HTTP; it does not model the WebSocket protocol.** OpenAPI can document the handshake
path for humans and can describe the session security scheme, but it does not model the connection upgrade or
the frames exchanged after it. Generated HTTP clients do not perform the WebSocket handshake, and a handshake
entry in the OpenAPI document is documentation, not a generated operation. The WebSocket frames need their own
schema, generated or maintained separately, with its own version; whether they get their own generated schema
and CI check is S4's. Treating an
OpenAPI-generated type as a WebSocket frame type is a contract error even when the field names happen to match.

### What is generated and what is not

| Generated from OpenAPI | Not generated from OpenAPI |
| --- | --- |
| Path, query, header, and body types | WebSocket frame types |
| Response body types per status | Client-side state and cache shapes |
| Operation identifiers and method names | UI view models and display formatting |
| The error envelope and its categories | The domain rules behind an error |
| The security scheme for the session cookie | The cookie's literal name and expiry (A1; the other attributes are fixed) |
| Pagination cursor and page types | The server's page-size policy (S3, area 6) |

The security scheme's schema name is a label, not necessarily the cookie's wire name. The cookie's literal name
and expiry are A1's; its `__Host-` prefix, `Secure`, `HttpOnly`, `SameSite=Lax`, `Path=/`, and absence of
`Domain` are fixed (ADR 0004; ADR 0012). Until A1 answers the literal name, the schema can mark operations as
session-required without committing to a concrete cookie name, or use a placeholder that changes with A1. A
client that sets or reads the cookie by a name chosen before A1 is answered would break when the setting is
chosen.

### Generator choice

**P21 — No generator is selected in this document.** The candidates include an OpenAPI-to-TypeScript type
generator, a generated fetch client, and a full client generator. The choice depends on whether the frontend
needs a typed fetch wrapper, a framework-specific client, or only types, and on whether the generator handles the
error envelope and the session security scheme the way S2 and the remaining A1 settings settle. The generator,
its exact version, and the command are the implementer's choice under D1 (ADR 0014), constrained by the schema
source, committed deterministic output, the CI drift check, and hermetic tests; the output location, schema
version or hash record, and CI integration details remain S4's. No dependency is pinned in this document
because the repository has no manifest and no generator is chosen.

### Delegated choices

ADR 0014 and ADR 0015 make a tool, value, or mechanism the implementer's choice where an accepted record fixes
the property and leaves that choice open. A delegated choice is not an open question: no user answer is
pending, and none of S1 to S6 is reclassified as delegated.

| # | Delegated choice | Constraint the choice must satisfy | Source |
| --- | --- | --- | --- |
| D1 | The OpenAPI-to-TypeScript generator, its exact version, and the command | The OpenAPI schema is the source; generated TypeScript is committed, deterministic, and not hand-edited; CI regenerates it and fails on drift; tests stay hermetic; the choice is recorded with the implementation's pinned dependencies | ADR 0012; ADR 0014 |
| D2 | The cursor's encoding and the details of its opacity | A list cursor identifies a position in a defined order and is never an offset | ADR 0012; ADR 0014 |
| D3 | The maintained Markdown sanitizer or allowlist renderer and its exact version | It renders only the approved subset — ordinary formatting, lists, blockquotes, code, and links; escapes raw HTML as text rather than interpreting it; makes only `http`, `https`, and `mailto` links navigable; renders a link outside those schemes as inert text; and makes no remote image request. The choice is recorded with the implementation's pinned dependencies | ADR 0011; ADR 0012; ADR 0015 |
| D4 | The invitation code's encoding | High entropy from a cryptographically secure random source, single-use, stored only as a digest and never verbatim or in a log Concord writes, and not derivable from predictable input | ADR 0011; ADR 0014; ADR 0015 |
| D5 | The safe default thresholds for the separate registration, sign-in, and invitation-acceptance rate limits | Each domain is operator-configurable and separate, counts a source established through the configured trusted proxy chain, and has a safe default that is not an unlimited or effectively unenforced limit | ADR 0003; ADR 0011; ADR 0014; ADR 0015 |
| D6 | How the per-stream counter is serialized against concurrent appends | Each channel and conversation is an ordering stream whose next counter value is allocated so a lower value always committed before a higher one in that stream; no order is claimed across streams | ADR 0012; ADR 0015 |

Not delegated, and therefore still questions for the user: list order, page-size default and cap, paging
direction, invalid-cursor behaviour, the schema artifact and output locations, whether the output records a
schema version or hash, the WebSocket schema and versioning, the error envelope and status mapping, origin and
proxy configuration, rate-limit windows, keys, and refusal, the invitation's entropy floor, length, digest
design, delivery, and link mechanism, the appointment and demotion interfaces, the exact Markdown syntax,
rendering location, and stored form, and every product, security, authority, and retention question this
document names.

## WebSocket contract

The WebSocket surface exists for real-time chat updates. Its security boundary is the handshake, and its
payloads are events the backend authorizes. The frames below are proposals; none is approved.

### Handshake

A client opens the WebSocket endpoint from an approved origin. The handshake presents the same session cookie
the HTTP API uses; the backend validates the session and the origin before the upgrade, and a failure is
refused before any frame is exchanged (ADR 0006; ADR 0012). The endpoint's relative path is a proposal. No
credential or ticket appears in the URL, query string, or fragment (ADR 0005; ADR 0012). An open connection's
session is revalidated against current session state at least once every 30 seconds, beside the per-event
authorization below (ADR 0012). A first client frame is never an authentication step, and the server must not
accept a connection and wait for one.

**P22 — The handshake uses the session cookie (confirmed by ADR 0012).** The browser attaches the cookie to the
handshake automatically and the contract needs no client-side credential handling. No separate handshake
ticket is introduced in the first release. Because the cookie is `SameSite=Lax`, a cross-site handshake does not
carry it and also fails the origin check; the origin check remains the authoritative gate, and the contract does
not move the credential to a header, subprotocol, or URL to work around the cookie attribute. If a later release
changes the handshake credential, the endpoint and the client's connection code change, and the no-URL rule
still applies.

**P23 — A refused handshake is reported before the upgrade.** The response is an HTTP-shaped refusal or a
transport-level rejection carrying the `handshake_refused` category, not a post-upgrade error frame and not a
request for the client to authenticate. Whether it distinguishes a missing session, an invalid or revoked
session, an unapproved origin, and a malformed `Origin` is S5; ADR 0006 leaves that open and A11 may collapse
the session causes.

### Connection and subscription

**P24 — A server `hello` frame opens the protocol.** It carries the protocol version, a connection identifier,
and, proposed for diagnosis, the server's schema version. It carries no session credential and no authority.
The client then sends `subscribe` frames naming the streams it wants and, if it has one, the last cursor per
stream.

**P25 — Delivery is authorized against current state per event.** A subscription to a private channel the
account cannot see, or to a conversation the account does not participate in, is refused or omitted. A
subscription check may exist but is not sufficient: the backend authorizes every delivered event against
current state immediately before delivery and never sends an event for a stream the account cannot see at that
moment (ADR 0010). When access is lost, that resource's delivery stops while the connection stays open and
unrelated direct messages continue. Independently, the connection's session is revalidated against current
session state at least every 30 seconds (ADR 0012); a revoked or ended session is the session case and closes
the connection promptly, while a lost resource authorization does not (ADR 0014). The expiry-only case, the
close code and reason text, and how the closure reaches the connection remain A23's, and neither check replaces
the other. The disclosure rule is R6's;
additional checkpoints and refusal reporting are R5 and M5's. Whether the client receives a refusal for an
invisible stream, or only an empty subscription, is a disclosure decision the contract must not make in
advance.

**P26 — The event envelope mirrors area 4's proposed fields.** The wire fields are proposed as:

| Field | Meaning |
| --- | --- |
| `event_id` | Globally unique, stable identifier for client deduplication. Not an ordering value. |
| `instance_id` | The deployment the event belongs to. |
| `stream_kind` | `channel` or `conversation`; control kinds are M5's. |
| `stream_id` | The channel or conversation identifier. |
| `stream_sequence` | The next value of the per-stream counter ADR 0012 confirms. |
| `event_type` | Logical name such as `message.created`, `message.edited`, or `message.deleted`. |
| `event_version` | The payload schema version. |
| `occurred_at` | Server time for display and diagnosis. Not an ordering value. |
| `actor_account_id` | The account whose action produced the event, where there is one. |
| `subject` | Identifiers the event concerns. |
| `payload` | Event-specific metadata. It contains no message body and never a secret (ADR 0012). |

The names are proposals; area 4 owns the logical fields and this document proposes their wire spelling. ADR 0012
confirms that event rows carry identifiers and metadata, never a message body, and that each stream is ordered
by an explicit per-stream counter. The payload must not carry a password, session credential, session digest, or
message body, and the body comes from the HTTP write result or the active store. Whether a content-free
tombstone exists is M4's.

**P27 — Duplicates are expected; clients deduplicate by `event_id`.** Delivery is at-least-once (ADR 0012): a
client may see the same event twice at a replay/live boundary or after a reconnect. The client keeps one
rendered result per `event_id`. Exactly-once delivery is not promised, and a committed event must not be
silently dropped for an authorized connection.

**P28 — Replay uses the per-stream position and resync uses HTTP.** A client that has seen events through
sequence `s` asks for events after `s`. A cursor older than retention, a stream that is gone, or a backlog too
large means the client cannot resume: the server refuses with `ReplayUnavailable` (proposed identifier) and the
client resyncs current state over HTTP, then subscribes from the current end (ADR 0012). The refusal identifier
and trigger, the replay/live handoff, and the slow-consumer policy are M2 and M3's; the replay/live handoff may
duplicate at the boundary, and the contract must not claim a gap-free
handoff.

**P29 — Unknown event types and higher event versions are ignorable without losing the stream.** ADR 0012's
additive rule allows new event types within a contract version. How an unknown type or a higher `event_version`
is handled — ignorable rather than fatal — is M2's and S5's. The contract should not require a client to close
the connection because it sees an event type it does not know.

**P30 — Backpressure is surfaced according to M2's chosen policy.** Area 4's per-connection queue is bounded
(P7), and the policy when it fills — disconnect and require resync, drop with a stale cursor, or block — is M2's.
The contract carries whatever client-visible signal that policy requires — a resync-required notice, a
stale-cursor notice, a connection close, or none if M2 chooses a blocking policy — and must not silently discard
an authorized event without the treatment that policy selects. The exact frame or close code is S5.

### What the WebSocket does not carry

Under area 4's P13 proposal, the WebSocket is not a write path: sends, edits, and deletes are HTTP requests. If
M2 chooses a WebSocket write path, it needs its own refusal, idempotency, authorization, and ordering rules, and
this contract does not define it. The WebSocket carries no credential in its URL. It is not an authentication
step, not a backup or restore action, and has no authority of its own.

Live authorization is fixed at delivery, and delivery is at-least-once: a role change, membership removal, or
private-channel revocation stops delivery for the affected resource's events, the connection stays open, and
unrelated direct messages continue (ADR 0010; ADR 0012). A revoked or ended session is not that event: its
connection is closed promptly, without waiting for revalidation or a delivery (ADR 0014). The 30-second session
revalidation is a safety net for expiry and a revocation the closure path misses; it is not a timing bound for
authorization changes. This document does not promise any additional timing bound, invalidation mechanism,
reconnect rule, refusal shape, retraction of already-delivered content, or gap-free handoff; those remain R5,
M5, and M2's. A send refused by a lost permission is still refused before any write (P12b in area 4).

## Privacy, deletion, and restore boundaries

### Every read is authorized

Every protected read operation in the inventory is authorized at the scope of the resource it returns. The
public setup-state read is an explicit exception: it is unauthenticated and returns no resource content, no
session material, and no authority. A protected response may omit a field the account cannot see; it must not
return the field and rely on the frontend to hide it. A generated TypeScript type may include an administrative
field because the schema is shared, but the server must not populate it for an unauthorized caller. Whether an
unauthorized read returns `forbidden` or `not_found` is R6's disclosure question, not a contract decision.

### Private channels and direct messages

A private channel's content is returned only to its creator while access is held, an explicitly added member,
or a server administrator. A member instance administrator counts as a server administrator there; a non-member
instance administrator has no server content access (ADR 0010; ADR 0012). The creator cannot have access
revoked while it counts as a server administrator, whether by holding the Administrator position or by
membership-conditioned instance-administrator authority, so the contract must not expose a revocation route
that succeeds for such a creator (ADR 0012; ADR 0013). What happens when the creator loses administrator status
stays open (Q10; R4). The contract must not add a general server-content route for a non-member instance
administrator.

A direct-message conversation's current contents are returned to its two participants and, under the confirmed
power, to an instance administrator. A third account is refused. Each instance-administrator read of the
conversation is audited with the actor, the conversation, the action, and the time, and the record copies no
conversation content (ADR 0011). Previous versions of a direct message are for instance administrators only; a
participant and a server administrator who is not an instance administrator are refused, and each such view is
audited without copying the version (ADR 0011). Whether an instance administrator receives live DM events is
open (Q6), so the contract must not promise a live subscription for them. Users are told that instance
administrators can access their direct messages; the notice's placement, timing, and wording are open (`03` R6;
ADR 0011).

### History

Previous-version reads are a separate operation from current-content reads. A history response grants no
current content, no edit authority, and no delete authority. Each administrator previous-version read — a
server administrator for a server message, an instance administrator for a direct message — is audited with
the actor, the message, the action, and the time, and the record copies no version content (ADR 0011). This
document proposes that history is a separate operation rather than a field embedded in an ordinary message
read, so an ordinary read cannot accidentally expose versions to a non-administrator. Whether the response is
a list of versions or a single previous version is a proposal detail; the authorization rule is confirmed.

### Deleted content

A deleted message is absent from current-content reads, from history reads, from list pages, and from any event
payload under area 4's P11 proposal. The contract exposes no endpoint that reads a message's deleted content or
a backup, and no tombstone body. This document proposes that a repeated delete is idempotent in effect: the
message remains absent, and the response does not reveal whether it existed beyond whatever R6's disclosure
rule permits. Whether a placeholder is shown is open (Q13); if the user chooses one, it is a presentation
decision, not a returned body. A server administrator's deletion of another member's server message is audited
with the actor, the message, the action, and the time, and the record copies no body or previous version
(ADR 0011); an author deleting their own message is not an administrator action and is not audited under that
rule.

Deleted content may remain in Concord-controlled backups until they expire, with a 90-day default, the only
approved exception (ADR 0002). No API route reads a backup or triggers a restore. On restoration, message
deletions must be reapplied before restored data is exposed to service users; the deletion ledger is a
protected store outside the database being restored, is independently protected so restoring the database or
handling its backups cannot grant write access to it or discard it, must outlive any backup that could contain
deleted content, and a restore fails closed until it is reapplied and verified (ADR 0010; ADR 0014). Before
exposure a restore also enforces expired edit-history retention and invalidates every session and outstanding
invitation in the restored data, so every account must sign in again; a password changed after the backup may
be lost, and safe handling of that loss is unresolved (ADR 0015). The
operator's procedure must be able to establish, before exposure, that the ledger is intact and covers the
period the restore needs and that the reapply completed; the ledger's contents, storage and protection
technology, verification mechanism and evidence, and reapply procedure are M4's, and no restore procedure may be
described as satisfying the deletion requirement until they are specified.

No cache, replica, event-log, or client-copy guarantee is approved. Already-delivered events in a client cache
are not retracted by this contract; a deleted message's event metadata may remain in a client's local state, and
the client must remove the message body from its view. Independently saved recipient copies are outside
Concord's direct control, which does not approve any other retention (ADR 0002).

### Secrets and audit

The contract never returns a password, password hash, session credential, session digest, or server-only secret
in a body, header, URL, or error; no handshake ticket exists in the first release (ADR 0012). An invitation code
is a bearer secret (ADR 0011) generated at high entropy and stored only as a digest (ADR 0014): the contract
never puts it in an error body, a log Concord writes, an audit record, a path, or a query string, and the
response shape that carries a newly issued code, and any link that embeds it, are `01` Q7's.
The synchronizer token that ADR 0012
confirms is not a session credential or a server-only secret: it is issued to the page by the mechanism A1
selects, and this document does not decide that mechanism.

The contract writes the audit records ADR 0011 requires — an instance-administrator read of current
direct-message contents, an administrator read of previous versions, a server-administrator deletion of
another member's server message, and an instance-administrator server recovery — each naming the actor, the
affected resource, the action, and the time, copying no content, and carrying no credential or session value
(ADR 0011; ADR 0003). Each record is durable and survives a process restart (ADR 0014), and each is written as
part of the action it records, which fails if the record cannot be written (ADR 0015). This document exposes no
authentication-log or audit-record read, export, or edit operation; the audit event set beyond those actions,
the storage, retention, readers, full field set, and whether refused attempts are recorded are `02` A18's and
area 6's `O7`. Administrator actions on an account's credential or session are audited without secrets
(ADR 0003; `02` A19): the confirmed instance-administrator session ending is inventoried above and audited with
the actor, the affected account, the action, and the time, while no password set, reset, or recovery exists to
audit (ADR 0015).

## Configuration

This document names no configuration key. The contract's configurable values are either owned by another area or
still open:

- The `/api/v1` prefix and additive rule are fixed (ADR 0012); version deprecation and retirement (S1), the
  page-size default and cap (S3), and any WebSocket protocol-version negotiation (S5) are not decided.
- The 30-day absolute and 7-day idle session lifetimes, the `__Host-` prefix, `SameSite=Lax`, `Path=/`, no
  `Domain`, `Secure`, `HttpOnly`, and a synchronizer-token CSRF defence are confirmed and not configurable
  (ADR 0004; ADR 0012); the literal cookie name, expiry, and the token's mechanics are A1's.
- The deployment's approved origin is configured explicitly and the single-origin deployment has one entry
  (ADR 0012); the keys, permitted schemes and ports, and comparison rule are A22's, and the configuration
  surface belongs to area 6.
- Rate-limit windows, keying, keys, and the refusal response are A8's; the safe default thresholds are the
  implementer's choice (D5; ADR 0015). Registration, sign-in, and invitation
  acceptance are separate domains (ADR 0003; ADR 0011), each counting a source established through the
  configured trusted proxy chain (ADR 0014); the acceptance-limit settings are `01` Q7's and `02` A8's, and this
  document names no key. The trusted-proxy header names, hop rule, and configuration keys are A8's.
- Audit storage, retention, readers, and field set are `02` A18's and area 6's `O7`; the record is durable
  (ADR 0014) and written as part of its action, which fails if the record cannot be written (ADR 0015), and this
  document names no audit key.
- Previous-version retention, backup retention, and their keys are Q16's; a restore enforces expired
  previous-version retention before exposure (ADR 0015); event-log retention is M3's.
- The single-origin TLS reverse-proxy deployment is confirmed (ADR 0012); the proxy product and configuration,
  certificates, timeouts and keepalive, loopback mode, CSP, and health checks are area 6's, with S6 recording
  the contract's dependency on them. A split-origin or CORS deployment is not part of the first release.
- Page-size defaults and caps, if configurable, are area 6's; the contract must not hard-code an unlimited page
  or a threshold that substitutes for an unanswered default.

When the user answers any of these, the answering change must name each property, its top-level key, accepted
values, and the default used when the file or value is missing, and must check the key against names other
specifications use. Naming a key before its policy exists would freeze a decision nobody made.

## Additional dependencies

None. The repository has no dependency manifest, and this document selects no OpenAPI generator, schema
validator, TypeScript client library, WebSocket library, Markdown sanitizer or renderer, or test framework.
FastAPI and Vue are confirmed by ADR 0001 and `AGENTS.md`; their use here is not a new dependency. ADR 0012
requires the generated TypeScript to be committed and checked for drift in CI, and ADR 0014 and ADR 0015 make
the generator, its exact version, and the command (D1) and the maintained Markdown renderer and its exact
version (D3) implementation choices, so no dependency is pinned here. When D1 selects the generator, D3 selects
the renderer, and S5 chooses a WebSocket schema tool, that change must record each dependency with an exact
version here and add the matching pin once the project has manifests. No pin, lockfile, or suite result is
claimed by this document.

## Dependencies on other documents and open questions

| Document | What this document uses | What stays there |
| --- | --- | --- |
| ADR 0001 | HTTP plus WebSockets, OpenAPI as the type source, one process, PostgreSQL with the ADR 0010 deletion-ledger exception, transactional event log, separate packages | Generator choice, schema storage, package names, deployment topology |
| ADR 0002 | The confirmed actions, administrator powers, message edit/delete/history, channel and DM visibility, invitation and membership rules | Role catalogue, appointment mechanism, channel naming, account lifecycle, retention key |
| ADR 0003 to ADR 0006 | Session cookie, digest, `Secure`/`HttpOnly`, no credential in a URL, handshake authentication, origin checks, per-entry approval | The literal cookie name and expiry, the CSRF token's mechanics (A1), origin keys and comparison (A22), handshake refusal reporting (S5) |
| ADR 0007 to ADR 0010 | Administrator status, the two-position ladder, membership-conditioned instance-administrator status, the member-administrator invariant, private-channel grant clearing, recovery without content access, delivery-time authorization, the external deletion ledger and fail-closed restore | Appointment and demotion operations and audit, recovery mechanism, further instance-administrator permissions, ledger contents and reapply procedure, audit storage, retention, readers, and field set (A18) |
| ADR 0011 | Invitation code secrecy, the separate acceptance rate-limit domain, log and `Referer` handling for an invitation link, the four audited administrator actions and their record fields, the direct-message access disclosure, and the safe-Markdown policy; ADR 0014 adds high-entropy digest-only storage and durable audit records; ADR 0015 fixes the restricted subset and delegates the renderer, the invitation encoding, and safe default rate-limit thresholds | Code entropy, length, digest design, delivery, link mechanism, revocation, targeting, and already-member response (Q7; encoding is D4); acceptance-limit windows, keys, and refusal (A8; safe defaults are D5); audit storage, retention, readers, and field set (A18; O7; coupling is fixed by ADR 0015); notice placement and timing and wording (R6); exact Markdown syntax, disallowed-link and image display, rendering location, and stored form (Q14; M6; the renderer is D3) |
| ADR 0012 | `/api/v1` and additive compatibility, committed generated TypeScript with a CI drift check, cursor pagination, the single-origin TLS proxy, the session-cookie handshake with 30-second revalidation, separate membership-conditioned instance-administrator authority, appointment by any Administrator, the member-administrator invariant, the all-administrator rule over creator revocation, per-stream counter ordering, at-least-once delivery with deduplication and HTTP resync, body-free event rows, the restricted Markdown policy, and the frontend extension API v1 with no formal backend extension surface | Version deprecation and retirement and skew handling (S1), error envelope (S2), list order, page sizes, direction, and invalid-cursor response (S3), schema artifact and output locations and schema-version record (S4), WebSocket schema and version negotiation (S5), proxy configuration and CSP (S6; area 6), appointment and demotion mechanisms (R2), further administrator permissions, control events (M1), replay and retention (M2, M3), tombstones and ledger (M4), exact Markdown syntax and rendering location (M6); the generator and command are D1, the cursor encoding D2, and counter serialization D6 |
| ADR 0013 | A signed-in known-password change exists in v1 as a credential change, not recovery; the non-revocable private-channel rule covers a creator who is a member instance administrator | The password-change operation, confirmation or re-authentication, audit, validation, concurrent sessions, and errors (A15); the creator's status-loss transition (Q10; R4) |
| ADR 0014 | Prompt closure of a revoked or ended session's WebSocket beside resource filtering; trusted-proxy-established rate-limit sources; durable audit records; high-entropy digest-stored invitation codes; an independently protected deletion ledger whose reapply is verified before exposure; the frontend extension v1 floor of a versioned manifest and one navigation contribution point; delegated engineering choices within approved constraints | The closure's propagation, close code, and expiry-only case (A23); trusted-proxy headers, hops, and keys (A8; safe defaults are D5); audit storage, retention, readers, and field set (A18; O7; coupling is fixed by ADR 0015); invitation entropy, length, and digest design (Q7; encoding is D4); the generator, version, and command (D1), cursor encoding (D2), counter serialization (D6), ledger technology and verification (M4); manifest fields and the navigation contract (area 7) |
| ADR 0015 | Server-administrator appointment and demotion bounded by the member-administrator invariant; the operator-only instance-administrator lifecycle; the known-password change's session effect; an instance administrator's power to end a session with no password reset; audit written with its action and failing the action when it cannot be written; the restore pre-exposure steps, including expired history retention and session and invitation invalidation, with post-backup credential loss unresolved; the restricted Markdown subset; delegated renderer, invitation encoding, default rate-limit thresholds, and counter serialization | The appointment and demotion interfaces, confirmation, and audit (R2); which sessions an administrator may end and the audit record's full field set, storage, retention, and readers (A19; A18); safe handling of a post-backup credential loss; the exact Markdown syntax, disallowed-link display details, rendering location, and stored form (M6); the delegated choices themselves (D3 to D6) |
| `01-product-domain.md` | Confirmed actions, domain vocabulary, named errors, Q2 to Q16, in the parts ADR 0010 and ADR 0012 leave open | Username and display-name rules, server and channel naming, invitation format, DM reuse, edit authority, retention, Markdown subset |
| `02-authentication-and-sessions.md` | Registration, sign-in, sign-out, the known-password change, session errors, bootstrap, rate limits, account recovery, and the audit record-content rule | A1 to A15, A18 to A24; A16 was resolved by ADR 0012 (cookie handshake, no ticket) |
| `03-roles-and-permissions.md` | The action matrix, current-state checks, denial rules, instance scoping, R5 and R6, including the ADR 0010 membership condition and invariant, the ADR 0012 authority, appointment, and demotion rules, and the ADR 0011 audit obligations and disclosure | The role catalogue, the appointment and demotion interfaces, overrides, private-channel details, role-removal edges beyond appointment and demotion, additional live enforcement, the default for unmentioned actions, audit storage and retention, notice wording |
| `04-messaging-and-realtime.md` | Message lifecycle, events, ordering, replay, retention, deletion, delivery, M1 to M6, including the ADR 0010 delivery-time check and ledger gate, the ADR 0011 audit records for content access and the safe-rendering policy, and the ADR 0012 ordering, delivery, and payload rules; ADR 0015 fixes the restricted subset and delegates counter serialization and the renderer | Control events (M1; counter serialization is D6), replay, retention, and slow-consumer policy (M2, M3), tombstones and ledger contents (M4), additional live rules (M5), exact Markdown syntax and remaining rendering choices (M6; renderer is D3) |
| S1 to S6 here | The remaining version retirement and skew handling, error mapping, list-order and invalid-cursor details, generator output details, WebSocket schema, and proxy/origin configuration | This area only; the cursor encoding (D2) and the generator, version, and command (D1) are delegated choices, not open questions |
| Area 6 | Configuration keys, defaults, packaging, setup command, TLS and proxy configuration, backup tooling, audit storage and retention, and proxy access-log handling for invitation codes | The contract must not name those keys |
| Area 7 | The frontend extension API v1, whose required floor is a versioned manifest and at least one documented navigation contribution point, and its interaction with the generated contract and authorization; backend extensibility is source-level only | The manifest's format and fields, the navigation point's contract, the extension-point catalogue, import layout, and compatibility rules |
| Area 8 | Instance-qualified identifiers and cross-instance trust | Federation protocol and discovery |

The API contract cannot be completed without answers to A1 (the remaining cookie and CSRF mechanics), A3, A4,
and A5 (the registration request/response and sign-in disclosure), A8 (the registration, sign-in, and
invitation-acceptance limit windows, keys, trusted-proxy settings, and refusal), A11 (session error disclosure),
A15 (the known-password change's operation, confirmation, and remaining details), A18
(audit storage, retention, readers, and field set), A19 (which sessions an administrator may end and the
interface), A22 (origin configuration), A23 (the closure's propagation and close code and the expiry-only
case), S1 to S6 here, the input
questions Q2, Q3, Q5, Q7, Q9, Q12, Q13, Q14, and Q16, and the authorization and delivery questions R1 to R6 and
M1 to M6 that the inventory names. The `/api/v1` prefix, additive compatibility, cursor pagination, committed
generated TypeScript, the single-origin deployment, the cookie handshake with 30-second revalidation,
per-stream ordering, at-least-once delivery, body-free events, prompt closure of a revoked session's
connection, trusted-proxy rate-limit sources, digest-stored invitations, durable audit coupled to its action,
the independently protected and verifiable ledger, the frontend extension v1 floor, server-administrator
appointment and demotion, the operator-only instance-administrator lifecycle, the known-password change's
session effect, the restore pre-exposure steps, and the restricted Markdown subset are fixed by ADR 0012 to
ADR 0015; the generator, version, and command (D1), the cursor encoding (D2), the Markdown renderer (D3), the
invitation encoding (D4), the safe default rate-limit thresholds (D5), and counter serialization (D6) are the
implementer's choices, so S3 and S4 cover only what those decisions leave open. It can be reviewed and its
inventory can be accepted before the remaining answers, but an implementation
of the affected operations is blocked as the inventory notes.

## Testing

These tests are contract and schema tests. They run without external network access, without wall-clock sleeps,
and without dependence on test order. HTTP tests use the application's in-process test transport rather than a
real socket; WebSocket tests use the in-process test client and an injected clock; database-backed cases use an
isolated test database; generated-code tests run in a temporary directory outside the repository; no test writes
to a real user's configuration or data directory, calls a package registry, or starts a broker. Tests that
depend on an unanswered question are marked **blocked by** that question; the rest are **determinable** once the
described behaviour is accepted. A test that needs an authenticated account, an instance administrator, a server
administrator, or a conversation uses a test-only fixture; it does not decide the open questions those roles
carry.

The contract tests do not assert a method, relative path, or field name that S1 to S6 have not settled; the
`/api/v1` prefix is fixed and may be asserted. Where a proposal is the subject, the test uses the proposed shape
and records that it changes with the answer.

1. **T1 — The OpenAPI schema is generated deterministically and offline.** Given the backend application and no
   running database or network, when the schema artifact is generated twice from the same source, then the two
   documents are byte-identical and contain every operation the inventory treats as exposed — that is, every
   operation whose dependency column does not mark it blocked and that is not listed in "Actions with no
   first-release contract". An operation whose row marks a blocking question, such as Register or Sign in under
   A3/A4 or A5, is omitted until the blocker is answered; the test must not claim that operation's shape early.
   *Determinable* for schema determinism and the unblocked set (P16; `02` A3, A4, A5, A11); the generator,
   version, and command are D1, and the schema artifact location is S4.
2. **T2 — Every exposed operation with a confirmed success path has a stable identifier and documented
   responses.** Given the schema artifact, when it is inspected, then every such operation has a non-empty
   unique `operationId`, at least one success response, and the error envelope schema; no operation has an
   untyped free-form response. A refusal-only case, such as deleting the last channel, is not required to have
   a success response and is tested by its refusal. *Determinable* (P2, P10, P18).
3. **T3 — Generated TypeScript compiles from the schema artifact.** Given the schema artifact, when the
   generator chosen under D1 runs in a temporary directory, then the output type-checks against the frontend's
   TypeScript settings and exports a type for each operation's request and response. *Determinable once D1 is
   chosen* (ADR 0014); the output location and schema-version record are S4's, and the shape is fixed.
4. **T4 — CI rejects stale generated output.** Given a schema change and unchanged committed generated files,
   when the generation check runs, then it fails and names the files that differ; with regenerated files it
   passes. *Determinable once D1 is chosen* for the command; the committed output and drift check are confirmed
   by ADR 0012 (P18; ADR 0014).
5. **T5 — No hand-maintained duplicate request or response types exist.** Given the frontend source, when it is
   searched for interfaces that restate an operation's request or response shape, then the only definitions are
   the generated output and domain/view types that do not mirror the wire schema; until A3, A4, and A5 settle
   the registration and sign-in models, the test asserts only that no hand-written model anticipates them.
   *Determinable* for the generated-output rule (ADR 0001; P17); the registration and sign-in shapes are
   A3/A4/A5's.
6. **T6 — Every protected operation refuses an unauthenticated request and changes no state.** Given each
   operation that requires a session, when it is called with no cookie, an expired session, and a revoked
   session in turn, then each is refused and no row, event, or membership changes; the error body and whether
   the three causes are distinguishable follow A11. *Determinable for the refusal and no-state-change outcome*
   (ADR 0003); *blocked by A11* for the response shape.
7. **T7 — A session from one instance does not authenticate on another.** Given two isolated instances in one
   harness, when a session issued by instance A is presented to instance B, then B treats the request as
   unauthenticated and returns no resource from A. *Determinable* (ADR 0003; `02` P17).
8. **T8 — Authority-bearing request fields are rejected, not trusted.** Given a create-message request that
   includes an `author`, an `instance`, a `role`, a `created_at`, or a `stream_sequence` field, when it is sent,
   then it is refused with `validation_failed` and no message or event is written; a request without those
   fields succeeds. *Determinable* (P5, P6).
9. **T9 — Unknown request fields are rejected.** Given a request with a field the schema does not define, when it
   is sent, then it is refused with `validation_failed` and no state changes; an unknown response field added by
   a newer backend does not break an older client's parsing. *Determinable* (P6).
10. **T10 — A denial changes no state and carries the confirmed identifier where one exists.** Given a
    non-member calling a server-scoped operation and a non-administrator removing a member, when each is refused,
    then the response carries `NotAMember` and `MemberRemovalForbidden` respectively (or the generic category if
    R6 requires non-disclosure), and the server, membership, channel, message, and event counts are unchanged.
    *Determinable* for the state rule; R6 for the disclosure shape.
11. **T11 — An unnamed denial does not invent a domain identifier.** Given a private-channel access denial, a
    history access denial, an appointment denial, and a message-modification denial, when each response is
    inspected, then it carries a category and no `domain_error` value that a previous specification did not
    name. *Determinable* (P10; `03` R6, `04` Errors).
12. **T12 — Error responses contain no secrets or internal detail.** Given a failed sign-in, a validation
    failure, a denied request, and a forced internal failure, when each response and its logs are inspected, then
    none contains the password, its hash, the session credential, its digest, a stack trace,
    or a database error string; the `request_id` correlates to the server log without exposing it. *Determinable*
    (`02` P2, P5, P35; ADR 0003; P10).
13. **T13 — A denial does not disclose resource existence beyond what R6 settles.** Given a server, channel,
    message, or conversation the account cannot see, when it is requested, then the status and body match the
    disclosure rule R6 chooses, and the same rule applies whether the resource exists or not. *Blocked by R6.*
14. **T14 — State-changing requests require the synchronizer token A1's mechanics define.** Given a cookie
    session and a state-changing request without the token, when it is sent, then it is refused and no state
    changes; with the token it succeeds. The session cookie remains `HttpOnly` throughout. *Blocked by A1* for
    the token's name, carrier, and validation; the synchronizer-token defence is confirmed (ADR 0012).
15. **T15 — Rate-limit refusal follows A8 and counts a trusted-proxy-established source.** Given test-supplied
    registration and sign-in limits and a configured trusted proxy, when each limit is exhausted, then the
    response matches A8's refusal, the other domain still works, and no account or session is created by the
    refused attempt; a forwarding header arriving from the configured trusted proxy establishes the counted
    source, while the same header arriving from an untrusted request does not change the key. *Blocked by A8*
    for the header name, hop rule, configuration, values, and refusal; the source-attribution property is fixed
    by ADR 0014.
16. **T16 — An edit at and after the 24-hour boundary is refused without state change.** Given a message created
    at `t` and an injected clock, when the author edits at `t + 24h - 1s`, then it succeeds and a previous
    version and an event exist; at exactly `t + 24h` and at `t + 24h + 1s`, then it fails with
    `EditWindowExpired`, the current body and versions are unchanged, and no event is written. *Determinable*
    for the domain outcome (ADR 0002; `04`); S2 for the status code.
17. **T17 — Last-channel deletion is refused without state change.** Given a server with one channel, when
    deletion is requested, then it fails with `LastChannelDeletionForbidden` and the channel remains; the
    mechanism that prevents two concurrent deletions from both succeeding is an implementation choice within the
    invariant (ADR 0014). *Determinable* (ADR 0002; ADR 0014).
18. **T18 — The last member administrator cannot leave, be removed, or be demoted through the contract.** Given
    a server whose only administrator is a current member, when that administrator leaves, when removal is
    requested, and when demotion to Member is requested, then each fails with `ServerRequiresAdministrator` and
    the membership and position are unchanged. Given a second member administrator, when one is demoted, then
    it succeeds and the remaining member administrator keeps the server valid. Given a non-member
    instance administrator and the same server, when its status is evaluated, then it does not count toward the
    invariant. *Determinable* (ADR 0002; ADR 0010; ADR 0015); the mechanism preventing concurrent attempts from
    both succeeding is an implementation choice within the invariant (ADR 0014).
19. **T19 — Invitations are digest-stored and their errors are returned for the confirmed boundaries.** Given
    an invitation issued at `T` and an injected clock, when it is issued, then the stored value is a digest, not
    the code, and the stored value cannot be presented as a valid invitation; when it is accepted at
    `T + 24h - 1s`, then membership is created; at exactly `T + 24h`, then `InvitationExpired` is returned and no
    membership is created; when an already-used invitation is accepted, then `InvitationAlreadyUsed` is
    returned. *Determinable for the digest-at-rest property and the confirmed boundaries* (ADR 0014; ADR 0002);
    Q7 for the code format, digest algorithm, salting, and length.
20. **T20 — A private channel is not readable or sendable by an unadded member, and an administrator creator
    cannot be revoked.** Given a private channel, its
    creator, an added member, a server administrator, and an unadded member, when each reads and sends, then the
    first three succeed and the unadded member is refused with no state change. Given a creator who counts as a
    server administrator, whether by the Administrator position or by membership-conditioned instance
    administrator authority, when a server administrator attempts to revoke the creator's access, then the
    creator retains access and the revoke power does not apply. Given a creator who is not a server
    administrator, when revocation is attempted, then the R4 and Q10 rules apply. *Determinable for the
    confirmed set* (ADR 0002; ADR 0012; ADR 0013); R4 and Q10 for the status-loss edge.
21. **T21 — Direct-message content is limited to participants and the confirmed administrator read.** Given a
    conversation between A and B and a third account C, when A and B read, then both succeed; when C reads, then
    it is refused; when an instance administrator reads current contents, then it succeeds; when a server
    administrator who is not an instance administrator reads previous versions, then it is refused.
    *Determinable* (ADR 0002; Q6 for any further power).
22. **T22 — Previous versions are not returned through an ordinary message read.** Given an edited message,
    when a non-administrator author reads the current message and the message list, then neither response
    contains a previous version; when a server administrator requests the history operation, then the previous
    version is returned; when the author requests it, then it is refused. *Determinable* (ADR 0002).
23. **T23 — Deleted content is absent from every read path the contract exposes.** Given a message with
    previous versions that its author deletes, when the author, an ordinary member, a server administrator, and
    an instance administrator request the current message, the list, and the history, then none receives the
    body or a version, and no event payload contains the body under area 4's P11 proposal. *Determinable* for
    the active-store outcome (ADR 0002; `04` M4 for the event payload and reapply procedure; ADR 0010 for the
    ledger's external store and fail-closed restore).
24. **T24 — No contract operation reads a backup or triggers a restore.** Given the schema artifact, when its
    operations are inspected, then no operation exposes backup contents or a restore trigger; restore remains an
    operator procedure. *Determinable* (P16; `04` M4; area 6).
25. **T25 — A restore does not expose deleted content before reapplication and fails closed.** Given a backup
    containing a message deleted after the backup and a protected ledger recording the deletion, when the
    approved restore procedure runs, then no API response exposes the message before the deletion is reapplied
    and none exposes it afterwards; the ledger is protected independently of the restored database and its
    backups, so restoring or handling them cannot write to it or discard it; the operator's procedure
    establishes that the ledger is intact and covers the period and that the reapply completed before exposure;
    if the ledger is unavailable, incomplete, or unverifiable, the restore does not reach exposure. Before
    exposure the same procedure also enforces expired edit-history retention and invalidates every session and
    outstanding invitation in the restored data, so a session or invitation that survived the backup cannot be
    used afterwards and every account must sign in again; a password changed after the backup is not silently
    reported as restored, because whether the earlier hash survives is unresolved. *Blocked by
    M4* for the reapply procedure, verification mechanism, and evidence, and by Q16 for the history-retention
    period; the ledger's external protected store, its independent protection, the verifiable reapply, the
    fail-closed gate, and the pre-exposure invalidation steps are confirmed by ADR 0010, ADR 0014, and
    ADR 0015.
26. **T26 — Pagination uses a cursor and meets S3's chosen duplicate/skip guarantee.** Given a list with a
    cursor and a concurrent insert or delete, when the next page is requested, then the response is a bounded
    page continued by an opaque cursor rather than an offset, and it meets the duplicate and skip behaviour S3
    chooses. The test asserts only that chosen guarantee; it does not assume snapshot isolation, serializable
    reads, or any no-duplicate or no-skip guarantee that S3 has not chosen. Message paging follows the confirmed
    per-stream order; exact ordering, page size, and direction follow S3, and the cursor encoding is the
    implementer's choice (D2). *Determinable for cursor-based paging* (ADR 0012); *blocked by S3* for order,
    page size, and direction, and by D2 for the encoding chosen at implementation.
27. **T27 — Message pages follow the per-stream counter order.** Given a channel with messages whose commit
    order differs from their insert-time values, when the message list is paged, then the order matches the
    per-stream counter ADR 0012 confirms and no page treats a global sequence, identity value, timestamp, or
    event identifier as the order. *Determinable* for the order rule; *blocked by M1* for counter serialization
    and control-event ordering.
28. **T28 — An unauthenticated or bad-origin WebSocket handshake is refused before the upgrade.** Given no
    session, an invalid session, a revoked session, an unapproved origin, and a missing or `null` `Origin`, when
    each handshake is attempted, then no connection is established and no frame is exchanged; a valid session
    from an approved origin is accepted. *Determinable* for the outcome (ADR 0003 to ADR 0006; ADR 0012); S5 for
    the reporting and `02` A22 for the origin configuration.
29. **T29 — No session credential appears in the WebSocket URL and no ticket is required.** Given the
    session-cookie handshake, when the request line, query string, fragment, and access log are inspected, then
    the session credential appears in none of them, and no handshake ticket is required. Given a handshake
    without the session cookie, then it is refused even if the client presents a ticket-like value.
    *Determinable* (ADR 0005; ADR 0006; ADR 0012).
30. **T30 — A first WebSocket message is never an authentication step.** Given a handshake with no credential,
    when the client attempts to supply a valid session value in its first frame, then the handshake was already
    refused, no connection exists, and no frame is processed. *Determinable* (ADR 0006).
31. **T31 — A subscription to an invisible stream delivers no events.** Given a private channel the account
    cannot see and a conversation the account does not participate in, when it subscribes, then it receives no
    event for that stream, and when a later event for that stream is dispatched, then delivery-time
    authorization refuses it even if the subscription was accepted (ADR 0010). Whether it receives a refusal or
    an empty acknowledgement follows R5 and R6. *Determinable* for the delivery outcome; R5 and M5 for the
    refusal shape and any additional checkpoint.
32. **T32 — The event envelope carries the required fields and no secret.** Given a delivered message event,
    when it is decoded, then it carries an `event_id`, stream identity, stream sequence, event type, event
    version, occurred time, actor where applicable, and payload; it contains no password, session credential,
    digest, or message body (ADR 0012). *Determinable* for the shape (P26).
33. **T33 — Replay after a cursor is ordered and unavailable replay is refused.** Given retained events in a
    stream and a cursor within retention, when the client replays, then it receives the events after the cursor
    in order; given a cursor outside retention, then it receives `ReplayUnavailable` and is directed to resync
    over HTTP. *Blocked by M2 and M3* for the refusal identifier, trigger, and handoff; at-least-once delivery
    and HTTP resync are confirmed (ADR 0012).
34. **T34 — A lost permission filters the affected resource without closing the connection.** Given an open
    connection whose account loses private-channel access or server membership, when the change commits and
    events for the affected resource and for an unrelated direct message are next dispatched, then the affected
    resource's event is not delivered, the direct message is delivered, and the connection stays open
    (ADR 0010). This is not a session revocation, which closes the connection (ADR 0014). Any additional
    checkpoint, timing bound, invalidation, reconnect, or retraction rule is R5 and M5's. *Determinable* for the
    confirmed outcome.
35. **T35 — HTTP and WebSocket versions move independently.** Given an HTTP contract change and an unchanged
    event schema, when the WebSocket handshake and events are inspected, then the event `event_version` and
    protocol version are unchanged; given an event schema change, then the HTTP path and error envelope are
    unchanged. *Blocked by S5* for the WebSocket protocol version and by M2 for the event version; `/api/v1`
    and one active HTTP contract version are confirmed (ADR 0012).
36. **T36 — An additive backend change keeps an older generated client working.** Given a client generated from
    the `/api/v1` schema and a backend whose schema adds an optional response field and a new operation, when
    every operation the older client calls is exercised, then each succeeds under the same paths and status
    codes, the unknown response field is ignored, and the backend does not reject the client for a schema
    mismatch. Given a change that cannot be expressed additively, then it is not deployed inside `/api/v1`.
    *Determinable* (ADR 0012; P13, P14); the generator, version, and command are D1's.
37. **T37 — An instance administrator has no general server-content operation.** Given the schema artifact and
    the inventory, when the operations available to an instance administrator are inspected, then no operation
    grants a non-member instance administrator server-channel content access or a general "read any server"
    route; a member instance administrator reaches content through membership and administrator status
    (ADR 0010), the confirmed direct-message read is conversation-scoped, and the recovery operation grants no
    content access. *Determinable as a contract-scope check; the recovery mechanism is blocked by R2/R6.*
38. **T38 — Operator-only actions have no public contract operation.** Given the schema artifact, when its
    operations are inspected, then deployment setup, in-product appointment or removal of an instance
    administrator, backup, restore, setting, resetting, or recovering an account's password, account deletion,
    and reading or exporting authentication-log or audit records have no public HTTP operation. The confirmed
    instance-administrator action that ends another account's session is exposed and audited instead, and no
    operation combines ending a session with changing a credential. *Determinable* (A10, A19, Q15, M4, A18;
    ADR 0015; area 6).
39. **T39 — Invitation acceptance is limited in a domain separate from registration and sign-in.** Given
    test-supplied separate limits for registration, sign-in, and invitation acceptance, all counting a source
    established through the configured trusted proxy chain, when the acceptance limit is exhausted, then
    further acceptance attempts are refused and no membership is created, while registration and sign-in still
    work; when the registration or sign-in limit is exhausted, then invitation acceptance still works; a
    forwarding header from an untrusted request does not choose the counted source. *Determinable for the
    separate-domain structure and source-attribution property* (ADR 0011; ADR 0014); A8 and Q7 for the values,
    header, hop rule, keying, and refusal shape.
40. **T40 — An invitation code never reaches a log Concord writes or an error body.**
    Given a successful acceptance, an expired invitation, an already-used invitation, and a rate-limited
    acceptance, when the responses, application log, captured access logs, error bodies, metric labels, and
    audit records are inspected, then no invitation code appears in any of them; the acceptance operation
    carries the code in its request body, not in its path or query string. Where Q7 settles that links are
    offered, a link-based case additionally asserts that the invitation page and any redirect send no
    `Referer` carrying the code to another origin and that the recorded request line, query string, and path do
    not contain it. *Determinable for the bare-value and never-log outcomes* (ADR 0011; ADR 0014); Q7 for the
    link mechanism, and area 6 for how the proxy's access logs are configured.
41. **T41 — Each audited administrator action writes a content-free, durable audit record.** Given an instance
    administrator reading a direct-message conversation, an instance administrator and a server administrator
    reading previous versions, a server administrator deleting another member's server message, and an
    instance administrator recovering a server with no administrators, when each action succeeds, then one
    audit record names the acting account, the affected resource, the action, and the time, and contains no
    message body, previous version, conversation content, credential, session value, or digest; the record
    survives a process restart and is not held only in memory; when a participant reads the same conversation
    or an author reads their own message, then no administrator audit record is written. Given the audit
    record's write is forced to fail, when an audited action is attempted, then the action fails and its state
    change is not committed, so no audited action succeeds without its record. *Determinable for the
    record's existence, durability, forbidden content, and commit-with-action coupling* (ADR 0011; ADR 0003;
    ADR 0014; ADR 0015); A18 for storage,
    retention, readers, the full field set, and refused attempts.
42. **T42 — Every exposed HTTP operation is under `/api/v1`.** Given the schema artifact, when its paths are
    inspected, then every HTTP operation appears under the `/api/v1` prefix and no operation is served
    unversioned; the WebSocket endpoint is recorded separately because its versioning is S1 and S5's.
    *Determinable* (ADR 0012).
43. **T43 — The handshake needs only the session cookie and rejects a ticket substitute.** Given an approved
    origin, when a handshake presents the valid session cookie and no ticket, then it is accepted; when it
    presents a ticket-like value without the session cookie, then it is refused before the upgrade.
    *Determinable* (ADR 0006; ADR 0012).
44. **T44 — Revalidation remains the safety net for expiry and a missed revocation.** Given an open connection,
    an injected clock, and a revocation notification the test suppresses, when the clock advances past the
    30-second bound, then the backend revalidates the session against current state and does not deliver a
    further event under the ended session; an expiry-only session's connection treatment and the revalidation
    enforcement mechanism remain A23's. *Determinable for the revalidation* (ADR 0012; ADR 0014); A23 for the
    expiry-only case and enforcement.
45. **T45 — A signed-in account can change a known password, and the change ends its other sessions.** Given a
    signed-in account with two sessions that knows its current password, when it changes the password from one
    session, then the new password authenticates and the previous one does not, the session making the change
    stays valid, the other session is revoked and refused afterwards, and any WebSocket authenticated by the
    revoked session is closed promptly (ADR 0014); given a request without a session, then it is refused and no
    credential changes; given the changed account, then no self-service reset or recovery operation is exposed.
    *Blocked by A15* for the request shape, confirmation or re-authentication, audit, concurrent-session
    handling, and errors; the operation's existence, the credential outcome, and the session effect are
    confirmed (ADR 0013; ADR 0015).
46. **T46 — A revoked or ended session's WebSocket is closed promptly.** Given an open connection that is
    receiving but sending nothing, when its session is revoked or signed out and no more than the closure path
    runs, then every connection authenticated by that session is closed without waiting for the 30-second
    revalidation, a delivery attempt, or a client message; already-delivered content is not retracted by the
    closure. How the revocation reaches the live connection, the close code and reason text, and how a client
    tells an intentional closure from a network failure remain A23's; the connection's direction of traffic does
    not affect the closure (ADR 0014). *Determinable for the closure outcome* (ADR 0014); A23 for its reporting
    and propagation.
47. **T47 — An instance administrator ends a session but cannot change the credential.** Given an account with
    two sessions and an instance administrator, when the administrator ends one session, then that session is
    refused afterwards, the other session keeps working, the account's password still authenticates unchanged,
    and one audit record names the actor, the affected account, the action, and the time with no session value
    or credential; given the same account, then no operation sets, resets, or recovers its password. The audit
    record's write failure fails the action under T41's rule. *Blocked by A19* for which sessions may be ended
    and the interface, and by A18 for the full audit field set, storage, retention, and readers; the authority,
    the no-reset prohibition, and the audit obligation are confirmed (ADR 0003; ADR 0015).
48. **T48 — A rendered message body follows the restricted Markdown policy.** Given a message body containing
    raw HTML, an `http`, `https`, and `mailto` link, a link with a disallowed scheme, and remote-image syntax,
    when it is rendered by the pinned renderer (D3), then the raw HTML appears as text rather than markup, the
    three approved links are navigable, the disallowed link renders as inert text, and no remote image request
    is made. *Determinable for the rendered-security outcome* (ADR 0011; ADR 0012; ADR 0015); D3 for the
    renderer and M6 for the exact syntax, the remaining display details, and the rendering location.

## Acceptance criteria

- [ ] Every action whose authority areas 1 to 4 confirm appears exactly once in the inventory, with its actor
  and check, the domain errors already named, and the open questions that gate it; the signed-in
  known-password change ADR 0013 confirms, the server-administrator demotion ADR 0015 confirms, and the
  instance administrator's session ending ADR 0015 confirms appear there, reset and recovery remain
  deliberately absent, and actions with no confirmed contract are listed as deliberately absent rather than
  left ambiguous.
- [ ] No endpoint, method, relative path, payload field, status code, WebSocket frame, generator command, or
  dependency version is presented as approved; every such shape is marked `P<n>`, `S<n>`, or `D<n>`, and the
  approved ADR 0012 to ADR 0015 defaults are recorded as confirmed.
- [ ] A confirmed action is not described as a confirmed endpoint, and a confirmed domain error identifier is
  not described as a confirmed HTTP status code.
- [ ] Every HTTP operation lives under the `/api/v1` prefix, the first release has one active contract version,
  changes within it are additive, and an older generated client keeps working against a newer backend; version
  deprecation and retirement and any skew handling beyond the additive rule remain open (S1).
- [ ] A supported deployment serves the frontend, HTTP, and WebSocket from one public origin behind the
  TLS-terminating reverse proxy, with the backend reachable only through it and one explicitly configured
  approved-origin entry; split-origin and CORS deployments are excluded from the first release (ADR 0012).
- [ ] The HTTP surface carries request/response operations; the WebSocket surface carries real-time
  subscriptions and server-to-client events and is not an authentication step. The HTTP-versus-WebSocket write
  assignment is marked as area 4's proposal (P13/P1), not as approved.
- [ ] The OpenAPI schema is the only source of HTTP request and response types; the generated TypeScript is
  committed, deterministic, and never hand-edited, and CI regenerates it and fails when the committed output
  drifts (ADR 0012). The generator tool, its version, and the command are the implementer's choice within
  those constraints (D1; ADR 0014); the output location and schema-version record remain open (S4), and no
  runtime exact-schema match is required or claimed. OpenAPI does not model WebSocket frames, and a handshake
  entry is documentation, not a generated operation.
- [ ] WebSocket frame types are explicitly separate from OpenAPI-generated HTTP types, with their own schema
  and version, if S4 chooses to generate them.
- [ ] The handshake presents the session with the same session cookie the HTTP API uses; no separate handshake
  ticket exists; no credential or ticket appears in a URL; no first WebSocket message authenticates; and an
  open connection's session is revalidated at least every 30 seconds beside the per-event authorization
  (ADR 0012; ADR 0006). A revoked or ended session closes its connection promptly, while a lost resource
  authorization filters only that resource and keeps the connection (ADR 0014); the close code, propagation,
  reporting, and expiry-only case remain A23's.
- [ ] The synchronizer token that ADR 0012 confirms is treated as a browser-held defence value, not as a
  session credential or server-only secret; its issuance and validation mechanics remain A1's, and the session
  cookie remains `HttpOnly`.
- [ ] Every operation declares whether it is public or requires a session, and every protected operation declares
  its instance scope, resource scope, and current-state authorization inputs; a client affordance is not an
  authorization decision.
- [ ] A denial changes no state, and an unnamed denial gets a transport category rather than an invented domain
  identifier.
- [ ] Error responses and logs contain no password, password hash, session credential, digest, or internal
  stack; the non-disclosure question R6 remains open and is not silently answered.
- [ ] Private-channel content, direct-message content, and previous versions are returned only to the confirmed
  audiences; a member instance administrator reaches server content through membership and administrator
  status, a non-member instance administrator has no server content access, and no general "read any server"
  operation exists (ADR 0010). The creator's access cannot be revoked while it counts as a server
  administrator, including as a member instance administrator (ADR 0012; ADR 0013).
- [ ] An invitation code is an unguessable single-use secret generated at high entropy from a cryptographically
  secure source and stored only as a digest; acceptance is rate limited in a domain separate from registration
  and sign-in, counting a source established through the configured trusted proxy chain; the code never appears
  in a log Concord writes, an error body, a metric label, an audit record, a path, or a query string, and a
  link is permitted only while logs and `Referer` headers are kept clear of it. The encoding is the
  implementer's choice (D4; ADR 0015); the code's entropy floor, length, digest algorithm, delivery channels,
  link mechanism, revocation, targeting, trusted-proxy settings, and the acceptance-limit windows, keys, and
  refusal remain open (ADR 0011; ADR 0014; Q7; A8).
- [ ] Registration, sign-in, and invitation acceptance are separate rate-limit domains, each counting a source
  established through the deployment's configured trusted proxy chain; a forwarding header is honoured only
  when it arrives from a configured trusted proxy, so an untrusted request cannot choose the counted source
  (ADR 0003; ADR 0011; ADR 0014). The safe default thresholds are the implementer's choice (D5; ADR 0015);
  windows, header names, the trusted-hop rule, configuration keys, absent-configuration behaviour, enforcement
  location, and the refusal response remain open (A8; Q7).
- [ ] The four administrator actions ADR 0011 adds — instance-administrator reads of direct-message contents,
  administrator reads of previous versions, server-administrator deletion of another member's server message,
  and server recovery — are audited with the actor, the affected resource, the action, and the time, copy no
  content, carry no credential or session value, and produce a durable record that survives a restart. The
  contract exposes no audit-read or edit operation, and users are told that instance administrators can access
  direct messages. Each record is written as part of its action, and the action fails when the record cannot be
  written (ADR 0015); audit storage, retention, readers, field set, whether refused attempts are recorded, and
  the notice's placement and wording remain open (ADR 0011; ADR 0014; A18; R6).
- [ ] Deleted content is absent from every read path the contract exposes, no operation reads a backup or
  triggers a restore, and restored data must have deletions reapplied before exposure; the deletion ledger is a
  protected store outside the database being restored, independently protected from that database and its
  backups, must outlive any backup containing deleted content, and the restore fails closed until the ledger is
  reapplied and the operator's procedure has verified it (ADR 0010; ADR 0014); before exposure the same
  procedure also enforces expired edit-history retention and invalidates every session and outstanding
  invitation in the restored data, so every account must sign in again, while a password changed after the
  backup may be lost (ADR 0015); the ledger's contents, storage and protection technology, verification
  mechanism, evidence, and reapply procedure remain M4.
- [ ] Every delivered WebSocket event is authorized against current state immediately before delivery, a
  subscription check is not the only gate, a lost access stops that resource's delivery, and the connection and
  unrelated direct messages continue (ADR 0010). Delivery is at-least-once with client deduplication by the
  event's stable identifier, a client that cannot resume resyncs over HTTP, and event rows carry identifiers
  and metadata rather than a message body (ADR 0012).
- [ ] A message body follows the confirmed restricted Markdown policy wherever it is rendered: raw HTML is
  escaped and displayed as text, only `http`, `https`, and `mailto` links become navigable, a link outside
  those schemes renders as inert text, and no remote image is loaded (ADR 0012; ADR 0015); the maintained
  renderer is the implementer's choice pinned with the implementation (D3; ADR 0015), while the exact syntax,
  remaining display details, rendering location, and stored form remain area 4's (M6).
- [ ] HTTP list responses paginate by an opaque cursor rather than an offset (ADR 0012); the cursor's encoding
  is the implementer's choice within that constraint (D2; ADR 0014), while list order, page-size default and
  cap, paging direction, and invalid-cursor behaviour remain open (S3). Message ordering follows the confirmed
  per-stream counter rather than a timestamp, identity value, or global sequence, and its serialization against
  concurrent appends is the implementer's choice within that order (D6; ADR 0015). Pagination tests assert only
  the duplicate/skip guarantee S3 chooses and do not assume snapshot isolation.
- [ ] The frontend extension API v1 is stated to include a versioned manifest and at least one documented
  navigation contribution point (ADR 0014), while the manifest's format and fields, the navigation point's
  contract, further points, and the rest of the catalogue remain area 7's; no extension adds a backend
  operation, route, permission, role, or event type (ADR 0012).
- [ ] Recovery of a server with no administrators is confirmed, but the way a non-member instance
  administrator identifies a server needing recovery is a proposed, open supporting read, not an approved
  endpoint or disclosure rule (R2; R6); likewise, starting a direct-message conversation does not approve an
  account directory, username search, or peer-discovery policy (Q1 to Q4; Q6; Q12; R6).
- [ ] Version deprecation and retirement, error mapping, list-order and remaining cursor details, generator
  output details, WebSocket schema, and proxy/origin configuration are recorded as open questions S1 to S6,
  with their dependencies named; the generator, version, and command (D1), the cursor encoding (D2), the
  Markdown renderer (D3), the invitation encoding (D4), the safe default rate-limit thresholds (D5), and counter
  serialization (D6) are recorded as delegated choices, not as open questions.
- [ ] A signed-in account can change a password it knows, as a credential change and not recovery; on success
  every other session of the account is revoked while the session making the change stays valid, and each
  revoked session's WebSocket closes promptly (ADR 0014; ADR 0015); the operation, confirmation or
  re-authentication, audit, validation, concurrent-session handling, and errors remain open (ADR 0013; A15),
  and no reset or recovery path is exposed.
- [ ] Any member holding the Administrator position may appoint a member as a server administrator and demote a
  server administrator to Member, without a higher authority; demotion is refused where it would leave no
  administrator who is a current member (ADR 0012; ADR 0015). The interfaces, confirmation step, acceptance,
  audit, non-member response, and role-removal edges beyond this pair remain open (R2).
- [ ] Instance-administrator authority is appointed and removed by an operator-run command-line action, not by
  an in-product operation, so the contract exposes neither; an instance administrator may end another
  account's session, audited with the actor, the affected account, the action, and the time, but may never set,
  reset, or recover a password (ADR 0015; A19). Which sessions may be ended, the interface, and the audit
  record's storage, retention, readers, and full field set remain open (A19; A18).
- [ ] No dependency is added or pinned; the repository still has no manifest, and the document says so.
- [ ] The document has specific, hermetic tests for the determinable contract behaviour and marks every
  blocked test with the question that blocks it.

## Out of scope

- Registration and sign-in mechanics, the invitation code's entropy floor, length, digest design, delivery, and
  link mechanism (its encoding is D4), the remaining cookie and CSRF mechanics (A1), the known-password
  change's operation, confirmation, and remaining details (A15; its session effect is fixed by ADR 0015), the
  credential's length and digest (A20), revocation mechanics (A21),
  origin configuration keys (A22), and the closure's propagation, close code, reporting, and expiry-only case
  (A23) (area 2; `01` Q7; ADR 0014; ADR 0015).
- Audit storage, retention, readers, the full field set, reader-facing audit surfaces, and the direct-message
  access notice's placement and wording (`02` A18; `03` R6; area 6 `O7`).
- The role catalogue, permission names, the appointment and demotion interfaces, confirmation step, and audit,
  overrides, private-channel authorization details, role-removal edges beyond appointment and demotion, and the
  default for unmentioned actions (area 3; R1 to R6; the authority and the member-administrator invariant are
  fixed by ADR 0012 and ADR 0015).
- Control-event ordering, event retention, replay window, the slow-consumer policy, the deletion ledger's
  contents and reapply procedure, and the exact Markdown syntax, remaining display details, rendering location,
  and stored form (area 4; M1 to M6; ADR 0010 fixes the ledger's external protected store and the fail-closed
  restore gate; ADR 0012 fixes per-stream ordering, at-least-once delivery, body-free events, and the rendering
  policy; ADR 0015 fixes the restricted subset and delegates counter serialization (D6) and the renderer (D3)).
- Packaging, configuration keys, the deployment setup command, the operator commands that appoint or remove
  instance administrators, the proxy product and configuration, certificates, timeouts and keepalive, loopback
  mode, CSP, health checks, and backup tooling (area 6; the safe default rate-limit thresholds are D5;
  S6 records the contract's dependency).
- Frontend extension points; backend extensibility is source-level only, so no extension adds a backend
  operation, route, permission, role, or event type (area 7; ADR 0012).
- Federation protocol, discovery, cross-instance identity mapping, and cross-instance delivery (area 8).
- File uploads, voice, video, horizontal scaling, runtime plugins, and GitLab SSO (ADR 0001).
- Presence, typing indicators, read receipts, reactions, threads, mentions, search, notifications, and push
  delivery (not specified; `04` does not add them).
- Account deactivation, deletion, and message handling on account deletion (`01` Q15).
- Server deletion, channel rename, and deletion of a channel other than the last (`01` Q5, Q9, Q10).
- Administrator edit of another account's message, other administrator deletion of server messages, and
  instance-administrator deletion of direct messages (`01` Q13).
- Backup contents, restore procedures, and the reapply mechanism (`04` M4; ADR 0010 fixes the ledger's external
  protected store and the fail-closed gate).

## Open questions

Only the user resolves these. The prefix `S` distinguishes them from `Q`, `A`, `R`, and `M` in the other
documents. Where a question restates another document's question, it does so only to define this area's
dependency and does not answer it. This document is `proposed` while any remains unanswered.

ADR 0012 decided the `/api/v1` prefix, one active contract version with additive changes only, cursor
pagination, committed generated TypeScript with a CI drift check, and the single-origin deployment. S1, S3, S4,
and S6 now cover only what those decisions leave open. The handshake presentation is not an open question here:
ADR 0012 fixes the session cookie with no ticket (the `02` question recorded as A16 is resolved). ADR 0013
confirms the signed-in known-password change; ADR 0015 fixes its session effect, while its operation,
confirmation, and remaining mechanics stay with `02` A15. ADR 0014 fixes a revoked or
ended session's prompt connection closure beside resource filtering, a trusted-proxy-established rate-limit
source, durable audit, digest-stored invitation codes, the independently protected and verifiable deletion
ledger, and the frontend extension v1 floor. It also delegates the generator, its version, and the command
(D1), and the cursor encoding (D2). ADR 0015 fixes server-administrator appointment and demotion bounded by the
member-administrator invariant, the operator-only instance-administrator lifecycle, the known-password
change's session effect, audit written with its action and failing the action when it cannot be written, the
restore pre-exposure steps, and the restricted Markdown subset with inert disallowed links, and it delegates
the Markdown renderer (D3), the invitation encoding (D4), the safe default rate-limit thresholds (D5), and
counter serialization (D6). Those delegated choices are implementation choices rather than open questions
here. The values and mechanisms the records leave open stay in S1 to S6 and the other areas' questions.

| # | Question | Blocks implementation? |
| --- | --- | --- |
| S1 | Version deprecation and retirement, whether the WebSocket endpoint is versioned and how the real-time protocol negotiates a version, and frontend/backend skew handling beyond the confirmed additive rule (`/api/v1` and additive compatibility are fixed) | no for the v1 contract; yes before retiring or breaking a version |
| S2 | Error transport: envelope shape, status mapping for each category and confirmed identifier, whether handshake refusals share it, and which error a validation failure returns | yes for every operation |
| S3 | Pagination and list ordering details: page-size default and cap, direction, ordering and tie-break for lists without a confirmed order, and invalid-cursor behaviour (cursor pagination is fixed, and the cursor encoding is the implementer's, D2) | yes for list operations |
| S4 | OpenAPI-to-TypeScript workflow details: schema artifact and output locations, whether the output records a schema version or hash, and whether WebSocket frames get their own generated schema and check (committed output and the CI drift check are fixed; the generator, its version, and the command are the implementer's, D1) | yes for generated frontend types |
| S5 | WebSocket protocol schema and refusal reporting: frame names, version negotiation, close codes, error frame, and the pre-upgrade refusal response | yes for the real-time contract |
| S6 | Deployment configuration: proxy product and configuration, certificates, timeouts and keepalive, loopback mode, CSP, health checks, and whether the backend also terminates TLS (the single-origin TLS proxy is fixed; split-origin and CORS are excluded from the first release) | no for the v1 contract; yes before a deployment is documented as supported |

1. **S1 — Version retirement and skew handling.** `/api/v1` is the fixed prefix, the first release has one
   active contract version, and changes within it are additive (ADR 0012). Still open: how a contract version
   is deprecated and retired, whether the WebSocket endpoint is versioned and how the real-time protocol
   negotiates a version, and how a deployment detects or handles frontend/backend skew beyond the additive rule.
   The confirmed constraints are that the OpenAPI schema is the source for generated types (ADR 0001) and that
   an older generated client keeps working against a newer backend (ADR 0012). The first release runs one
   backend process (ADR 0001), which makes a single-version deployment simple, but the frontend and backend are
   separate packages that can be deployed apart. P13 and P14 record the additive rule and the build-time-only
   drift check; the user may replace the remaining proposals.
2. **S2 — Error transport.** What is the final error envelope, and which HTTP status does each category and
   confirmed domain identifier carry? Does a validation failure use the same status for a malformed body and a
   semantic input violation? Does a refused WebSocket handshake use the envelope, a bare status, a close code,
   or a combination? Does `InvalidCredentials` return an unauthenticated or a validation status under A5? Does
   `InvitationExpired` return a conflict or a validation status? P10 proposes a two-level envelope with
   `category` and an optional `domain_error`; the exact status mapping is open. R6's disclosure answer may also
   collapse `forbidden` and `not_found`, which changes the observable mapping.
3. **S3 — Pagination and list ordering details.** Cursor pagination for HTTP lists is confirmed, offset paging
   is excluded (ADR 0012), and the cursor's encoding and opacity details are the implementer's choice within
   that constraint (D2; ADR 0014). Still open: the default and maximum page size and whether they are
   operator-configurable; for message history, whether paging is older-only, newer-only, or bidirectional and
   how a cursor interacts with the confirmed per-stream counter; for servers, members, and invitations, what
   order and tie-break are promised; what an expired or invalid cursor returns; and whether the event-resume
   position reuses the same form. P11 and P12 record the proposals for the open details.
4. **S4 — Generator and generation workflow details.** Committed, deterministic generated TypeScript produced
   from the OpenAPI schema and checked for drift in CI is confirmed (ADR 0012), and the generator, its exact
   version, and the command are the implementer's choice within those constraints (D1; ADR 0014). Still open:
   whether the generator emits types only or a client with request functions, where the schema artifact and
   output are stored, how CI runs the drift check, whether the output records a schema version or hash, and
   whether WebSocket frame types get their own generated schema and check. P16 to P21 record the proposals; the
   tool is chosen under D1 rather than asked here.
5. **S5 — WebSocket protocol schema and refusal reporting.** What are the frame names and fields for `hello`,
   `subscribe`, `subscribed`, `event`, `error`, `resync_required`, and close? How is the protocol version
   negotiated — a server frame, a subprotocol, a header, or the event `event_version` alone? What close code or
   error frame reports a post-upgrade authorization failure, a replay refusal, and a backlog overflow? What does
   a refused handshake return before the upgrade, and does it distinguish a missing session, an invalid or
   revoked session, an unapproved origin, and a malformed `Origin`? ADR 0006 leaves the refusal reporting open,
   ADR 0012 fixes the cookie handshake, and area 4 leaves the frame shapes and M2/M3/M5 behaviour open; this
   question fixes only the wire contract, not those policies.
6. **S6 — Deployment configuration.** The first release serves the frontend, HTTP, and WebSocket from one
   public origin behind a TLS-terminating reverse proxy, with the backend reachable only through it and one
   approved origin entry; a split-origin or CORS deployment is not part of the first release (ADR 0012). Still
   open: the proxy product and configuration, certificate management, timeouts and WebSocket keepalive, whether
   a loopback development mode exists and how it is gated, CSP headers, health checks, and whether the backend
   may also terminate TLS (area 6). The approved-origin rules in ADR 0004 to ADR 0006 still govern the
   handshake. This document does not define CORS headers, and it must not assume a cross-origin deployment is
   supported.

## Dev plan

Stages are provisional. S1 gates version retirement and any skew handling beyond the additive rule; S2 gates
every error mapping; S3 gates the remaining list details; S4 gates the remaining generator output details; S5
gates the real-time contract; S6 gates the remaining deployment configuration. A1, A3, A4, A5, A8, A11, A15,
A18, A19, A22, A23, and the input questions Q2, Q3, Q5, Q7, Q9, Q12, Q13, Q14, and Q16 gate the operations they
name, and R1 to R6 and M1 to M6 gate the authorization and delivery behaviour the contract exposes. The
generator, its version, and the command (D1), the cursor encoding (D2), the Markdown renderer (D3), the
invitation encoding (D4), the safe default rate-limit thresholds (D5), and counter serialization (D6) are
implementation choices, not user answers, and must still be made and recorded. Implementation starts only when
the user asks for it separately,
and this document cannot become `active` until every open question above is answered.

1. **Contract skeleton and schema generation.** Enumerate every confirmed operation from the inventory as an
   OpenAPI operation with a stable `operationId`, explicit request and response models, the security scheme, and
   the error envelope. Emit the schema artifact deterministically without a database or network. No business
   logic. Every path sits under `/api/v1` (ADR 0012); this stage can start before S2 for the skeleton, but the
   relative paths and error mapping wait for S2.
2. **Generated TypeScript pipeline.** Choose the generator, its exact version, and the command under D1, as
   ADR 0014 permits within the fixed constraints; generate the types and request functions into a dedicated
   committed output, and add the deterministic CI drift check ADR 0012 requires; the check fails and names the
   files that differ. Add the frontend import boundary. Do not add a runtime schema-hash or version rejection:
   additive compatibility is the guarantee, and whether the output records a schema version or hash stays S4's.
   No hand-maintained duplicate request or response types.
3. **Error and input conventions.** Implement the S2 envelope and status mapping, the P6 unknown-field rule,
   the P5 server-derived field rule, the P7 secret-free validation errors, and the P8 synchronizer-token hook
   with A1's mechanics. Map the confirmed domain identifiers and leave the unnamed denials unnamed. Add the R6
   non-disclosure substitution where the answer requires it.
4. **List and history reads.** Implement cursor pagination (confirmed by ADR 0012; encoding D2; page sizes,
   direction, and list order S3), stable ordering, message-history order from the confirmed per-stream counter
   (control events M1; serialization D6), and the refusal/resync rule for an unusable cursor. Keep message
   content out of list responses where the authorization rule does not allow it. This stage waits for S3 and,
   for control-event ordering, M1; the cursor encoding is chosen here under D2 and the counter serialization
   under D6.
5. **HTTP operations for confirmed actions.** Implement registration, sign-in, sign-out, current-account read,
   the signed-in known-password change (operation and confirmation A15; its session effect is fixed by
   ADR 0015), ending another account's session as an instance administrator, server and channel creation and
   reads, invitations, membership leave and removal, message send/edit/delete, direct-message reads and sends,
   and the confirmed administrator reads. Each operation calls the area 3 authorization decision and the area 4
   write path; each refusal changes no state. Registration waits for A2, A3, A4, A7, Q2, and Q3; sign-in waits
   for A5 and Q2; both wait for A8 for throttling; the password change waits for A15; invitations wait for Q7
   and the remaining A8 acceptance-limit settings (defaults are D5) and trusted-proxy settings; channel and
   server creation wait for Q5 and Q9; message content waits for Q14 and M6, with the renderer chosen under D3;
   direct-message reuse waits for Q12. The four audited administrator actions write the ADR 0011 record,
   durable per ADR 0014, with actor, resource, action, and time and no content; the record is written with its
   action, which fails if the record cannot be written (ADR 0015), and its storage, retention, readers, and full
   field set wait for A18. The instance-administrator session ending is audited the same way (ADR 0015; A19).
   Appointment and demotion authority are confirmed for any member holding Administrator (ADR 0012; ADR 0015),
   with demotion bounded by the member-administrator invariant, but their interfaces, confirmation step, and
   audit wait for R2; further role
   management and role-removal edges remain open. Instance-administrator appointment and removal are operator
   commands outside this contract (ADR 0015). The recovery operation is confirmed for any instance
   administrator but exposes no content access and its mechanism is R2's; identifying which server needs
   recovery is a proposed, open supporting read only. Resolving a direct-message peer is likewise a proposed,
   open supporting read, not an approved directory or disclosure policy. Tests T19, T39, T40, T41, T45, T47,
   and T48.
6. **WebSocket contract.** Implement the handshake with the session cookie (ADR 0012) and the origin boundary
   A22 settles, the 30-second session revalidation, the prompt closure of a revoked or ended session's
   connection (ADR 0014) with A23's propagation and close-code details, the S5 frames, the delivery-time
   authorization ADR 0010 fixes with an optional subscription check that is not the only gate, the body-free
   event envelope, replay and resync, duplicate handling, and the pre-upgrade refusal. Delivery is at-least-once
   and message history never depends on event-log retention (ADR 0012). A lost access stops only the affected
   resource's delivery while the connection and unrelated direct messages continue; a session revocation closes
   the socket. The expiry-only case and the remaining closure reporting follow A23. Keep the WebSocket free of
   writes under area 4's P13; if M2 chooses a write path, add it in a later stage with its own rules. Additional
   live rules follow R5 and M5 when they are answered.
7. **Privacy, deletion, and restore boundary.** Verify that private channels, direct messages, history, and
   administrator reads expose only the confirmed audiences, with a member instance administrator reaching
   server content through membership and a non-member having none; that each audited administrator action
   writes its content-free record durably (ADR 0014) as part of the action, which fails when the record cannot
   be written (ADR 0015), and no operation reads or edits audit records; that deleted content is absent from
   every read path and event payload; that no operation reads a backup or triggers a
   restore; and that the ADR 0010/ADR 0014/ADR 0015 restore gate is enforced: the ledger is a protected store
   outside the restored database, independently protected from that database and its backups, it must outlive
   any backup containing deleted content, its reapply is verifiable before exposure, and a restore fails closed
   until the ledger is reapplied and verified. Before exposure the same procedure also enforces expired
   edit-history retention (Q16's period) and invalidates every session and outstanding invitation in the
   restored data, so every account signs in again; a password changed after the backup may be lost, with safe
   handling of that unresolved. The ledger's storage and protection technology, contents, verification
   mechanism and evidence, and reapply procedure remain M4; this stage cannot be completed as a deletion
   guarantee until they are answered.
8. **Versioning and deployment compatibility.** `/api/v1` and the additive rule are fixed (ADR 0012); apply
   S1 to version retirement and any skew handling beyond the additive rule, and document the compatibility
   promise. Do not add a runtime schema-hash or schema-version rejection: keep the committed output and the CI
   drift check, with the generator chosen under D1 and any recorded version or hash per S4, and the cursor
   encoding chosen under D2. Apply S6's remaining deployment configuration. Add the compatibility test for an
   additive change and the rule that a non-additive change requires a new contract version.
9. **Acceptance.** Run the contract tests across every exposed operation, mark the blocked tests with their
   questions, confirm no operation exists for an open or deferred action, and review the final contract against
   the inventory. This is the final acceptance pass for the stages the user authorizes; it does not itself
   authorize implementation.
