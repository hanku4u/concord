# 0012 First-release defaults: sessions, server authority, messaging, contract, and extensibility

- **Status:** superseded by 0016 (accepted 2026-11-27; kept for rationale)
- **Supersedes:** none

## Context

Eleven accepted records fixed the first-release architecture and a series of domain, security, and
accountability decisions, and each left a list of mechanisms open. The specifications drafted against them
(`01` to `08`) carry those gaps as open questions. The user has now approved a set of six grouped defaults that
close the largest of them for version 1, so that the specification set can be reconciled and reviewed against
fixed answers instead of remaining open in six areas at once.

The six approved groups are:

1. **Sessions and account credentials.** 30-day absolute session lifetime, 7-day idle timeout, a host-only
   `__Host-` prefixed cookie with `SameSite=Lax` (and the already-mandatory `Secure` and `HttpOnly`), a
   page-issued synchronizer-token CSRF defence, Argon2id password hashing with 12–128 character passwords, no
   email verification and no self-service password reset in the first release, and an operator CLI command that
   creates the first instance administrator.
2. **WebSocket authentication.** The session cookie is presented during the handshake, and an open connection's
   session is revalidated at least every 30 seconds as a safety net beside the delivery-time authorization
   ADR 0010 already requires.
3. **Server authority.** Instance-administrator server status is separate authority conditioned on a current
   membership, not the Administrator ladder position; any member holding Administrator may appoint; a server
   always retains at least one administrator who is a member; and a private channel's creator cannot have access
   revoked while the creator counts as a server administrator.
4. **Messaging, ordering, and rendering.** Per-channel ordering from an explicit per-stream counter,
   at-least-once delivery with client deduplication and HTTP resync, event rows that carry no message body,
   cursor pagination, restricted Markdown with raw HTML escaped, links limited to `http`, `https`, and `mailto`,
   and no remote images.
5. **API contract and deployment.** An `/api/v1` path prefix with one active contract version and additive
   changes only, committed generated TypeScript checked for drift in CI, a single-origin TLS reverse proxy, and
   forward-only migrations.
6. **Extensibility.** A formal versioned build-time extension API for the frontend, and source-level
   extensibility only for the backend rather than a formal plugin API. Federation stays later work.

This record fixes those defaults and the constraints that follow from them. It is not a specification and it
authorizes no implementation: the full specification set must still be completed and reviewed, and the proposed
specifications still need a later, separately approved pass to be reconciled with this record. No specification
is edited in this change.

Two approved items change the scope of something an earlier record stated rather than filling a gap it left
open: the private-channel revocation power in ADR 0002, and the extension interface in ADR 0001. Both are stated
in full under "Relationship to the earlier records" and neither earlier record is superseded, following the
approach ADR 0010 took for the one clause of ADR 0001 it changed. Everything else here narrows an item that an
earlier record left open.

## Decision

### Sessions, cookies, CSRF, and account credentials

**Lifetime.** A session has a 30-day absolute lifetime measured from its creation, and a 7-day idle timeout
measured from its last authenticated use.

- The session remains the server-side, revocable record ADR 0003 fixed: a browser cookie carries its opaque
  credential and only a digest is stored.
- The two limits are independent and the session ends at whichever is reached first.
- Authenticated use resets the idle window. It never resets the absolute deadline. There is no sliding lifetime
  that extends a session past 30 days from creation.
- Whether a limit is inclusive at its exact boundary — a request at exactly the idle or absolute instant — is
  not decided here.
- The revocation mechanism and how quickly a revoked session is refused on HTTP (A21) stay open, as does how a
  session record is cleaned up (A14).

**Cookie.** The session cookie is host-only and carries the `__Host-` name prefix.

- `Secure`, `HttpOnly` (ADR 0004, unchanged), `SameSite=Lax`, `Path=/`, and no `Domain` attribute. The
  `__Host-` prefix requires `Secure` and `Path=/` and forbids a `Domain` attribute; a host-only cookie is what
  that combination produces.
- The literal cookie name after the prefix, the cookie's expiry attribute, and how the browser copy is refreshed
  are open.
- `SameSite=Lax` is a supporting default, not the CSRF defence (ADR 0005's reasoning is unchanged).

**CSRF.** The defence is a synchronizer token issued to the page by the server.

- The server issues a token to the page through a response the page can read, and a state-changing request must
  present that token for server-side validation. The token is not the session cookie and JavaScript never reads
  the session cookie to obtain it (ADR 0005).
- The token's name, the header, field, or parameter that carries it, how the page obtains it, whether it is bound
  to the session and how, its rotation and lifetime, which requests require it, and the error returned when it is
  missing or invalid are open (A1).
- `SameSite=Lax` may accompany it and does not replace it.

**Passwords.** Passwords are hashed with Argon2id.

- An accepted password is 12 to 128 characters. The approved range is recorded as characters; whether counting
  is by Unicode code point, byte, or grapheme, and whether any Unicode normalisation is applied, are open. So are
  the maximum-length encoding, truncation behaviour, composition rules, breach or common-password checks, and the
  error wording.
- Argon2id parameters — memory, iterations, parallelism, salt generation, output encoding, the stored hash
  format, and the rehash-on-sign-in policy — are open (A7) and belong to the authentication specification.
- Every other open password-policy item ADR 0003 recorded stays open.

**Registration verification and recovery.** The first release has no email verification step and no
self-service password reset or self-service recovery flow.

- Registration stays open, as ADR 0001 and ADR 0003 require, and the first release adds no email verification
  step; registration does not wait on an email address confirmation. Whether registration collects an email
  address at all stays open (A2, A3).
- A signed-in account cannot reset its own password through the product, and an account that loses its password
  has no in-product recovery path. Administrator-initiated credential reset or session revocation is **not**
  granted by this record; ADR 0003 defers it and A19 keeps it open. An operator action outside the product is not
  approved by this record either.
- How the absence of recovery is disclosed to users is open.

**Deployment setup.** Setup is an operator-run command-line action that creates the first instance
administrator.

- Registration remains refused until setup completes, and no registration or first-registrant path grants
  instance-administrator authority (ADR 0003, unchanged).
- The command's name, flags, prompts, how the operator supplies or sets the administrator's password, how the
  command is packaged and invoked (area 6), its re-run and interrupted-run behaviour, and how further instance
  administrators are appointed or removed are open (A10; ADR 0002).

### WebSocket handshake presentation and session revalidation

**Presentation.** The WebSocket handshake presents the session with the same session cookie the HTTP API uses.

- No separate handshake ticket is introduced in the first release, and no credential or ticket travels in a URL
  (ADR 0005, unchanged).
- Because the cookie is `SameSite=Lax`, a browser does not attach it to a cross-site handshake, so such a
  handshake lacks a credential as well as failing the origin check. The origin check stays the authoritative gate;
  the cookie attribute is not substituted for it.
- Authentication still happens during the handshake, before the upgrade, and a first message is never an
  authentication step (ADR 0006, unchanged). The approved-origin rules are unchanged: explicit entries with no
  wildcards, each entry approving only itself, a missing or unusable configuration failing closed, and a
  missing, empty, `null`, or malformed `Origin` refused (ADR 0004 to ADR 0006).
- The origin configuration keys, permitted schemes and ports, normalisation and comparison rule, malformed-origin
  detection, whether invalid configuration stops the process, and the refusal response stay open (A22).

**Revalidation.** An open connection's session is revalidated against current session state at least once every
30 seconds.

- This is a safety net for expiry and revocation. It sits beside, and does not replace, the per-event
  authorization ADR 0010 requires immediately before each delivery, and it does not create a timing bound for
  authorization changes (ADR 0010).
- Whether a connection whose session has expired or been revoked is closed or has its next exchange refused,
  how the 30-second check is enforced, whether a receive-only connection is treated the same, the refusal or
  close reporting, keepalive behaviour, and whether revalidation re-checks subscriptions are open (A23; areas 4
  and 5).
- Already-delivered content is not retracted (ADR 0010).

### Server authority, appointment, and private-channel access

**Instance-administrator server status is separate authority.** An account's instance-administrator authority is
evaluated beside the ladder; it is not the Administrator position and it does not depend on holding it.

- An instance administrator that holds a current membership in a server is a server administrator there, with
  the confirmed server-administrator powers and no per-server appointment (ADR 0010, unchanged).
- A non-member instance administrator is not a server administrator there, has ADR 0009's recovery capability,
  and gains no access to that server's channels, messages, history, membership, or channel grants (ADR 0010,
  unchanged).
- The Administrator position stays the highest and only administrator-counting ladder position (ADR 0007,
  ADR 0008). The ladder still has exactly two positions.
- Because the status is separate authority, a member instance administrator does not need to hold the
  Administrator position; holding it changes nothing about the status. Further instance-administrator permissions
  beyond the confirmed powers, and how instance-administrator authority is appointed or removed, stay open.

**Appointment.** Any member holding the Administrator position may appoint another server member as a server
administrator.

- No instance administrator, higher role, or separate authority is required for the appointment, and an
  appointment does not need to be approved elsewhere.
- A member instance administrator already holds the confirmed administrator powers, including appointment
  (ADR 0010); this record does not remove or duplicate that path.
- The mechanism — the operation, its interface, whether the appointment is immediate or accepted, its
  authorization check, audit, and the response when the target is not a member — stays open, as do demotion,
  role removal, and every hierarchy restriction except administrator-to-administrator removal (ADR 0002).

**The invariant.** Unchanged: a server must never exist without at least one administrator who is a current
member, and any operation that would leave none is refused (ADR 0002; ADR 0010).

- A member instance administrator is a member and an administrator, so it can satisfy the requirement. A
  non-member instance administrator never does.
- When and how the invariant is checked, concurrency, and how administrator counting is computed stay open
  (ADR 0010).

**Private channels: the all-administrator rule wins.** A private channel's creator cannot have their access
revoked while the creator counts as a server administrator.

- Every server administrator can see every private channel (ADR 0002; ADR 0008; ADR 0010). A revocation that
  removed the creator's access while the creator is a server administrator would either contradict that access
  or be a no-op, so the revoke power does not apply to that creator for as long as the status holds.
- In the first release the status has two sources: the Administrator position, and instance-administrator
  authority with a current membership. Both are covered.
- The revoke and restore power ADR 0002 states continues to apply to a creator who is not a server
  administrator, and the rest of that record's private-channel rules are unchanged: the creator's access while
  it is not revoked, management following access, administrator control when the creator leaves, and the
  clearing of an added member's grant on leave and rejoin (ADR 0008).
- What happens if the creator loses administrator status, whether revocation becomes available at that moment,
  and every other Q10 and R4 edge stay open.

### Messaging, ordering, delivery, and rendering

**Per-stream ordering from an explicit counter.** Each channel and each direct-message conversation is an
ordering stream. Events appended to a stream take the next value of a counter held for that stream, and a lower
value always committed before a higher one in the same stream.

- A value allocated at insert time by a database sequence, identity column, or timestamp does not establish
  commit order, so none of those is the ordering value (ADR 0010's delivery reasoning depends on this).
- Channel and conversation history are read in the same per-stream order as delivery, so a message's position
  does not depend on its arrival time. An edit or delete event takes a later sequence and does not reorder the
  message.
- No order is claimed between different channels, different conversations, or a message stream and a control
  stream. A client must not infer cross-stream causality from arrival order.
- How the counter is serialized against concurrent appends, how a rolled-back allocation is represented or
  skipped, where control events are ordered or stored, and whether any cross-stream order is needed stay open
  (M1).

**At-least-once delivery with client deduplication and HTTP resync.**

- Delivery may repeat an event after a restart, a replay, or a reconnect boundary, and it must not silently drop
  a committed event for an authorized connection. Clients deduplicate by the event's stable identifier, which is
  not an ordering value.
- A client that cannot resume from its position — the position is older than retention, the stream is gone, or
  the backlog is too large — resyncs current state over HTTP and subscribes from the current end. Message history
  therefore never depends on event-log retention.
- Cursor durability and storage, the replay/live handoff, the slow-consumer and queue-overflow policy, maximum
  backlog, event-log retention and its relation to backups, the refusal identifier for an unavailable replay,
  reconnect behaviour, and keepalive stay open (M2, M3).

**Event rows carry no message body.** A `message.created` or `message.edited` event carries identifiers and
metadata, never the body; the exact field set is the contract's to define.

- A client obtains the body from the HTTP write result or from the active store, not from the event log.
- Deleting a message therefore does not require rewriting immutable event rows, and a replay cannot serve
  content that deletion has removed. The active store's deletion state governs; a replayed creation event never
  resurrects a deleted body.
- Whether a content-free tombstone exists, the deletion ledger's contents and storage, event-log deletion and
  event-log backups, purge timing, and retention enforcement stay open (M4; ADR 0010).

**Cursor pagination.** HTTP list responses paginate by an opaque cursor that identifies a position, not by an
offset.

- The order of each list, the page-size default and cap, the cursor's encoding and opacity, the direction of
  paging, the response for a missing or invalid cursor, and whether the event-resume position reuses the same
  form stay open (S3). The event-resume position is per stream and is not an offset either.
- A list read stays authorized per request; pagination is not a subscription or a cache (ADR 0003; ADR 0010).

**Restricted Markdown with escaped raw HTML and an explicit link allowlist.**

- Message bodies render as a restricted Markdown subset. Raw HTML is escaped and displayed as text; it is never
  interpreted as markup and is not rejected outright. This settles ADR 0011's escape-versus-reject item.
- A link becomes navigable only when its scheme is `http`, `https`, or `mailto`. Any other scheme — including
  `javascript:`, `data:`, and `vbscript:` — never becomes a navigable link. How a disallowed link is displayed
  stays open.
- The first release loads no remote image. Markdown image syntax does not cause a reader's browser to fetch a
  remote resource; whether the syntax renders as its alt text, a plain link, or nothing stays open.
- The subset (which constructs are supported), code highlighting, the renderer or sanitizer library and version,
  whether rendering happens on the server, the client, or both, the stored form, body-length limits, and the
  tests that prove the policy stay open (Q14; M6). The renderer is still a maintained sanitizer or allowlist
  renderer and the policy still holds for direct messages and previous versions wherever rendering happens
  (ADR 0011).
- Source text remains the candidate stored form; this record does not adopt the `04` P14 proposal.

### API contract, generated types, deployment, and migrations

**`/api/v1` and one active contract version.**

- HTTP operations live under a versioned path prefix, `/api/v1`. The first release has one active contract
  version.
- Within that version, changes are additive: new operations, new optional fields, and new event types may be
  added, and an existing field's name, type, meaning, or required-ness does not change. An older generated
  client keeps working against a newer backend.
- A change that cannot be expressed additively needs a new contract version, which is later work; this record
  does not decide how a version is deprecated or retired. Whether the WebSocket endpoint is versioned, how the
  real-time protocol negotiates a version, the error envelope, and frontend/backend skew handling stay open
  (S1, S2, S5).
- The OpenAPI schema remains the source for frontend types (ADR 0001).

**Committed generated TypeScript with a CI drift check.**

- Generated request and response types are produced from the backend's OpenAPI schema, committed to the
  repository, not edited by hand, and deterministic: the same source produces the same output.
- CI regenerates the output and fails when the committed files differ from what the schema produces, naming the
  files that drift.
- The generator tool and exact version, the command, the output location, how the frontend build consumes the
  committed output, whether the output records the schema version or a hash, and whether WebSocket frame types get
  their own separate generated schema and check stay open (S4). A generated type is a build artifact, not a
  runtime authorization promise.

**Single origin behind a TLS reverse proxy.**

- A supported deployment serves the frontend build and the HTTP and WebSocket API from one public origin. A
  reverse proxy terminates TLS, serves the frontend, and forwards HTTP and WebSocket traffic to the backend. The
  backend is reachable only through that proxy.
- Because there is one origin, the approved-origin list has one entry for the deployment's frontend. The origin
  is still configured explicitly by the operator and each staging or preview host is still its own entry
  (ADR 0004 to ADR 0006, unchanged). A split-origin or CORS deployment is not part of the first release.
- The proxy product and configuration, certificate management, timeouts and WebSocket keepalive, whether a
  loopback development mode exists and how it is gated, Content Security Policy headers, health checks, and
  whether the backend may also terminate TLS stay open (O3; S6).
- `Secure` cookies require TLS, so this deployment shape is what makes the approved cookie usable (ADR 0004).

**Forward-only migrations.**

- The migration chain is forward-only. The first release ships no down-migration: rolling back a release that
  migrated the schema means restoring a pre-upgrade backup and the previous packages, and losing writes made
  after that backup.
- A restore used for rollback must still satisfy ADR 0010: the restored database is not exposed until the
  deletion ledger is reapplied, and a restore fails closed when it cannot be.
- The migration tool, whether migrations run as an explicit operator step or automatically at start, how the
  applied version and checksums are recorded, the serialization lock, expand-and-contract policy for destructive
  changes, and the refusal when the database version does not match the package stay open (O4).
- Rollback expectations must be documented as a restore, not as a reverse migration.

**Package identities.** Package names, publication identity, versioning scheme, and publish process for the
PyPI backend and the npm frontend are deferred (O1). The distribution requirements of ADR 0001 are unchanged.

### Extensibility

**Frontend: a formal build-time extension API, version 1.**

- The frontend exposes a documented, versioned public extension API, whose first version is v1. An extension
  builds against it at build time and declares the interface version it targets, which is the versioned
  extension interface ADR 0001 required.
- Extensibility stays trusted and build-time: the runtime loads no untrusted third-party code, and an extension
  runs with the trust of the build that included it (ADR 0001). How far the public API exposes host values and
  what it must not expose are the extension specification's to define.
- The extension-point catalogue and each point's contract, the manifest format and field names, the import
  specifier and package layout, the build, verification, and compatibility rules within v1, the CSP interaction,
  and the distribution, install, and removal workflow stay open (E1 to E6). No extension point is approved by
  this record; the `07` P23 candidate list stays illustrative.
- A frontend extension still cannot bypass backend authorization, the generated contract, the CSRF defence, the
  WebSocket handshake and origin check, or the rendering policy.

**Backend: source-level extensibility only.**

- The backend has no plugin API, hook registry, manifest, dynamic loader, contributed route, contributed
  permission or role, contributed event type, or stable internal module API in the first release, and offers no
  compatibility promise for backend internals.
- An operator extends the backend by changing or adding source in their own build of the backend package. Such a
  change is a change to the deployed package, including its migrations, and it is the operator's to maintain.
- A backend interface in a later release would be new work with its own decision; nothing here may be cited as
  one.
- Whether an extension may add a server role or permission remains open exactly as `03` R1 records it. This
  record settles only that there is no formal backend extension surface through which it could do so.

**Federation stays later.** Nothing here is a federation protocol, discovery mechanism, identity mapping, or
trust model. Instance-qualified identities (ADR 0001) and stream-scoped events are preserved so a later
federation layer can be added without remodelling, and the single-origin deployment shape is a first-release
choice, not a statement about federation.

## Relationship to the earlier records

No earlier record is superseded. Where this record narrows an item an earlier record left open, the earlier
record keeps its status and wording and this record carries the narrowing, as `0004` to `0011` already do. Two
items change the scope of a clause an earlier record stated; each is stated in full below, and the earlier
record still keeps its status and wording.

| Earlier record decided or left open | This record decides | Still open |
| --- | --- | --- |
| Session lifetime, idle timeout, and sliding renewal (ADR 0003; A1) | 30-day absolute lifetime from creation, 7-day idle timeout from last authenticated use, activity resets only the idle window, no sliding past the absolute deadline | Boundary treatment, the revocation mechanism and HTTP latency (A21), cleanup (A14) |
| The cookie's name, `SameSite`, domain, path, expiry, and `__Host-` prefixing (ADR 0003; ADR 0004; A1) | Host-only `__Host-` prefixed cookie with `SameSite=Lax`, `Path=/`, no `Domain`, plus the mandatory `Secure` and `HttpOnly` | The literal name after the prefix, the expiry attribute, and how the browser copy is refreshed |
| Which CSRF defence applies, and the cookie's `SameSite` (ADR 0003; ADR 0005; A1) | A page-issued synchronizer token validated server-side; `SameSite=Lax` supports it and is not the defence | Token name, carrier, issuance, binding, rotation, lifetime, protected requests, and the refusal (A1) |
| Password policy and hashing (ADR 0003; A7) | Argon2id; 12–128 character passwords; no email verification; no self-service reset or self-service recovery in v1 | Argon2id parameters and stored format (A7); Unicode counting and normalisation; composition, breach checks, length encoding; whether an email address is collected (A2, A3); how the absence of recovery is disclosed; the credential model (A12) |
| The bootstrap mechanism and its re-run behaviour (ADR 0003; ADR 0002; A10) | An operator-run CLI command creates the first instance administrator; registration stays closed until setup completes | Command name, flags, prompts, credential input, packaging, re-run and interrupted-run behaviour, and how further instance administrators are appointed or removed |
| How the handshake presents the session credential, and whether a ticket is used (ADR 0003; ADR 0005; ADR 0006; A16) | The session cookie, with no handshake ticket in v1; URL exclusion and handshake-time authentication unchanged | Origin configuration and refusal reporting (A22) |
| The WebSocket revalidation interval and enforcement (ADR 0003; A23) | Revalidation against current session state at least every 30 seconds, beside delivery-time authorization | Close-versus-refuse, enforcement mechanism, receive-only treatment, refusal reporting, keepalive, re-checking subscriptions (A23; M5) |
| Whether instance-administrator server status is a ladder position or separate authority (ADR 0008; ADR 0010; R1) | Separate authority evaluated beside the ladder, conditioned on a current membership, and independent of holding the Administrator position; the Administrator position stays the only administrator-counting ladder position | Further instance-administrator permissions; appointment and removal of the authority |
| The server-administrator appointment mechanism (ADR 0002; R2) | Any member holding Administrator may appoint another server member | The operation, interface, acceptance, audit, demotion, and role removal |
| A server administrator may revoke and restore the private-channel creator's access (ADR 0002; Q10; R4) | The revoke power does not apply to a creator who counts as a server administrator; the all-administrator visibility rule wins | What happens when the creator loses administrator status; every other Q10 and R4 edge |
| Commit order and event ordering (M1); delivery guarantee (M2); event payload (M4) | Per-stream ordering from an explicit per-stream counter; at-least-once delivery with deduplication by event id and HTTP resync; event rows carry no message body | Counter serialization, control-event ordering, cross-stream order, cursor durability, handoff, slow consumers, retention, tombstones, ledger contents, event-log deletion and backups |
| Pagination (S3) | Cursor pagination for HTTP lists | Order, page size, cursor encoding, direction, invalid-cursor response |
| Markdown choices beyond ADR 0011's policy (Q14; M6) | Restricted Markdown; raw HTML escaped as text; navigable links limited to `http`, `https`, `mailto`; no remote images loaded | Subset, disallowed-link display, image-syntax treatment, code highlighting, renderer and version, rendering location, stored form, length limits, tests |
| HTTP API versioning (S1); generator workflow (S4) | `/api/v1`, one active contract version, additive changes only; generated TypeScript committed with a CI drift check | Deprecation and retirement, WebSocket versioning (S5), error envelope (S2), generator tool and command, output location, frame types |
| Deployment topology, TLS, and origin posture (O3; S6) | One public origin: a TLS-terminating reverse proxy serves the frontend and forwards HTTP and WebSocket to the backend, which is reachable only through it | Proxy product and configuration, certificates, timeouts and keepalive, loopback mode, CSP, health checks, backend TLS |
| Migration tooling and rollback policy (O4) | Forward-only; no down-migrations; rollback is a restore subject to ADR 0010's ledger gate | Tool, automatic versus explicit application, version and checksum recording, serialization, expand-and-contract, mismatch refusal |
| Package names and publication (O1) | Deferred | Names, identity, version scheme, and publish process |
| The versioned extension interface, extension points, manifest, and compatibility policy (ADR 0001; E2, E3, E6) | A formal build-time frontend extension API v1; backend extensibility is source-level only, with no formal backend interface | Extension points and contracts, manifest, import layout, compatibility rules within v1, build and verification, CSP, distribution; whether a later release defines a backend interface |

Everything else the earlier records left open stays open exactly as they recorded it: rate-limit settings
(A8), audit storage, retention, readers, and field set (A18), the recovery mechanism and what it leaves behind
(R2, R6), both roles' remaining permissions and ladder management, invitation code settings and rate limits
(Q7), direct-message reuse, self-messaging and read state, account lifecycle, the deletion ledger's contents and
reapply procedure, event-log retention, and federation.

### Effect on ADR 0002's private-channel revocation clause

ADR 0002 states that a server administrator may revoke the creator's access to a private channel and restore it,
and that a creator whose access is revoked loses management until it is restored. This record changes the scope
of that clause: the revoke power does not apply to a creator while the creator counts as a server administrator,
because every server administrator can see every private channel and the all-administrator rule wins. The
restore power, the creator's management while access is not revoked, administrator control after the creator
leaves, and the grant clearing ADR 0008 fixed are unchanged.

This is the only change this record makes to ADR 0002. Every other clause of that record stands, ADR 0002 keeps
its status and wording, and this record supersedes nothing. Following ADR 0010's treatment of the one clause of
ADR 0001 it changed, the change is stated here in full and a reader must apply both records together.

### Effect on ADR 0001's extensibility clause

ADR 0001 fixed trusted build-time extensibility and a versioned extension interface, and left the extension
points, manifest format, and compatibility policy unrecorded without distinguishing the two applications. This
record records that the versioned interface is the frontend's extension API v1, and that the backend's trusted
build-time surface is source-level only, with no formal backend interface or compatibility promise. ADR 0001
keeps its status and wording, its trusted-and-build-time constraint, its "runtime loads no untrusted code" rule,
and its deferral of runtime plugins; this record supersedes none of them.

### Unchanged by this record

- PostgreSQL remains the source of truth, with the deletion ledger as the only approved external durable store
  (ADR 0001; ADR 0010). This record adds no store.
- Every real-time event is still authorized against current state immediately before delivery, a lost access
  filters that resource rather than closing the connection, and unrelated direct messages continue (ADR 0010).
- Session revocation still ends a session; only a digest is stored; the credential is CSPRNG output with at
  least 128 bits of entropy; `Secure` and `HttpOnly` are always set (ADR 0003; ADR 0004).
- Approved origins are explicit, exact, and fail closed; a handshake without a usable `Origin` is refused; no
  credential or ticket travels in a URL (ADR 0004 to ADR 0006).
- A server always retains at least one administrator who is a member; a non-member instance administrator keeps
  recovery and no content access (ADR 0009; ADR 0010).
- Invitation codes are unguessable single-use secrets, rate limited separately, and absent from Concord's logs;
  administrator access to DM contents and previous versions, deletion of another member's server message, and
  recovery are audited; no raw HTML renders as markup (ADR 0011).

## Options considered

### Session lifetime: fixed absolute, idle-only, or absolute plus idle

An idle-only timeout keeps active users signed in indefinitely, so a stolen cookie stays usable as long as it is
exercised, and a session that leaks into a backup has no outer bound. A fixed absolute lifetime with no idle
timeout signs out an active user mid-work and leaves an abandoned session valid for the full period. The
combination was chosen: the idle timeout retires unused sessions early, and the absolute deadline caps the value
of any session however it is used. Not sliding past the absolute deadline costs the long-running user a
re-authentication at 30 days; sliding would make the absolute limit advisory.

### CSRF: double-submit from the session cookie, `SameSite` only, or a page-issued token

Double-submit reads the session cookie from JavaScript, which ADR 0005 already excluded because it forces
`HttpOnly` off or copies the value into script. `SameSite=Lax` alone is browser behaviour the application cannot
observe or test and differs across clients. A synchronizer token issued to the page keeps `HttpOnly` intact and
gives the server a value to validate. It costs token issuance, transport, and rotation rules, which stay open.

### Password hashing: Argon2id, bcrypt, scrypt, or PBKDF2

All four are acceptable password hashes. Argon2id was chosen: it is memory-hard, resists GPU and ASIC search
better at equivalent cost, and is the current recommendation for new applications. The cost is a native
dependency and parameters an operator may need to tune, both of which stay open. bcrypt's 72-byte input limit
also sits awkwardly against a 128-character maximum.

### Email verification and recovery: verify by email, self-service reset, or neither

An email verification step needs an outbound mail path, a token flow, and a deliverability obligation for a
deployment that may have no mail service; it also gates open registration behind a channel the operator does not
control. Self-service reset has the same dependency and turns account takeover through mailbox compromise into a
product feature. No verification and no self-service recovery were chosen for v1. The cost is that a lost password is
unrecoverable without an administrator action the product does not yet offer (A19 stays open), so the limitation
must be documented rather than discovered.

### Bootstrap: CLI creates the administrator, setup URL, or promote a registered account

A one-time setup URL is reachable by whoever finds the fresh deployment before the operator does, which is the
race ADR 0003 rejected for first-registrant promotion in a different shape. Promoting an operator-registered
account keeps the credential path in the registration flow but makes setup depend on that flow already working
and on the operator registering before anyone else. The CLI command was chosen: it runs where the operator
already has deployment access, it needs no public endpoint, and it ships no default credential. Its command
shape and re-run behaviour remain open.

### Handshake presentation: cookie, header, subprotocol token, or ticket

A header or subprotocol token is not available to the browser `WebSocket` API without a wrapper, and a ticket
adds an issue, deliver, and expire step to reach a handshake the cookie can already authenticate. The cookie was
chosen: the browser sends it on the handshake, ADR 0006's handshake-time authentication is unchanged, and no new
secret-handling surface appears. The cost is that the handshake's credential is the session itself, so CORS and
origin rules carry the whole cross-site defence.

### Revalidation interval: none, every message, or a periodic safety net

Revalidating on every message costs a database read per delivered event and duplicates the per-event
authorization that already reads current state. Never revalidating lets an ended session keep receiving until
the connection drops. A 30-second check was chosen as a cheap upper bound on how long a revoked or expired
session stays honoured on an idle connection. The cost is a timer per connection and a decision about closing
versus refusing the next exchange, which stays open.

### Instance-administrator status: ladder position, separate authority, or neither

Assigning the Administrator position on membership would make instance authority indistinguishable from a
per-server appointment, make demotion ambiguous, and leave the audit trail unable to tell an appointed
administrator from an instance administrator. Not counting at all is excluded by ADR 0008 and ADR 0010. Separate
authority was chosen: the check reads two independent sources, the ladder stays two positions, and a non-member
keeps recovery without content access. The cost is a second branch in every administrator check that must agree
with the ladder branch on the same powers.

### Appointment: any Administrator, only the creator, or instance administrators only

Restricting appointment to the creator leaves a server unable to replace an absent creator without recovery.
Requiring an instance administrator makes every routine appointment an instance-level act and couples server
management to instance policy. Any Administrator was chosen: it matches ADR 0002's "existing server
administrators may appoint", keeps the top ladder position sufficient, and leaves the invariant enforceable from
inside the server.

### Private-channel revocation versus all-administrator visibility

ADR 0002 grants every server administrator visibility of every private channel and also a revoke power over the
creator. Applied to an administrator-creator, the two conflict: the revocation either does nothing or the
administrator loses access every administrator is supposed to have. Excluding the revoke while the creator is a
server administrator was chosen. The cost is that a server administrator's own channel access cannot be narrowed
by this route, and the transition when the creator loses the status stays open.

### Ordering: global sequence, per-stream counter, or client sort

A global sequence with a commit watermark keeps write concurrency but needs transaction-state reasoning and adds
latency; a single global append lock serializes unrelated conversations. Client sorting by time or identifier is
unreliable under clock ties and commit skew and makes "which came first" untestable. A per-stream explicit
counter was chosen: it gives the total order a chat view needs, leaves different conversations concurrent, and
makes the ordering value a thing a test can assert. The cost is contention on a busy stream and a defined
serialization mechanism, which stays open.

### Delivery: at-most-once, at-least-once, or exactly-once

At-most-once can silently lose a committed event for a connected client. Exactly-once needs durable per-client
acknowledgements and a handoff protocol the first release does not need. At-least-once with deduplication by a
stable event identifier was chosen; duplicates are harmless and HTTP resync covers the gap when replay is not
possible. The cost is client-side deduplication and a resync path.

### Event payload: identifiers only or inline bodies

Inline bodies lower latency for a reader but make the event log a content store, so deletion must rewrite
immutable rows or purge log and backup rows, and a replay becomes a content archive the deletion rules must
chase. Identifiers only were chosen: the body comes from the write result or the active store, deletion stays
confined to the active store and its ledger, and replay cannot resurrect deleted content. The cost is an extra
read for a client that missed the write result.

### Pagination: offset or cursor

Offset paging over a list that changes between pages skips or repeats rows and makes the page depend on the
reader's timing. A cursor was chosen: it identifies a position in a defined order and stays stable under
insertion. The cost is a defined order per list and an encoding to specify.

### Markdown: raw HTML passthrough, reject, or escape; open scheme list; remote images

Passthrough is the stored-XSS defect ADR 0011 excludes. Rejecting a body that contains raw HTML surprises users
who paste angle brackets and loses the message; escaping keeps the text and never interprets it. An explicit
`http`/`https`/`mailto` allowlist excludes the script-bearing schemes; a broader list would need a per-scheme
argument. Loading no remote image keeps a reader's browser from making a request the reader did not choose and
avoids the tracking and privacy questions file uploads being deferred does not answer. The cost is a narrower
rendering than users may expect and a disallowed-link treatment still to choose.

### API versioning: unversioned, path prefix, or media type

Unversioned additive-only works until the first breaking change, which then has nowhere to live. A media-type
version is precise but awkward for a generated client, logs, and proxies. `/api/v1` was chosen: one visible
version, additive changes inside it, and a new path when a break is unavoidable. The cost is a version that must
eventually be retired and a rule that forbids the convenient breaking edit.

### Generated types: committed or generated at build time

Generating only at build time makes the frontend depend on a working backend toolchain and hides a contract change
until the frontend build runs. Committing the output with a CI drift check makes the contract visible in review
and fails the build when it is stale. The cost is a generated artifact in review and a CI step to maintain.

### Deployment: single origin, or split frontend and API origins

A split deployment needs CORS, one approved origin per frontend host, and a CSRF and cookie configuration that
works across the split; each of those is a way to get the security properties subtly wrong. A single origin
behind one TLS proxy lines the cookie, the origin check, and the CSRF defence up and gives one approved origin
entry. The cost is that the frontend and backend scale and deploy together, which the single-process first
release assumes anyway (ADR 0001).

### Migrations: reversible, forward-only, or automatic

Down-migrations double the migration surface and are rarely exercised, so they fail when needed. Forward-only
with restore as rollback was chosen: one direction to test, and a restore path that already exists and is
gated by the deletion ledger. The cost is a coarse rollback that loses writes made after the backup.

### Extensibility: formal backend plugin API, or source-level backend extension

A formal backend API needs a hook set, a manifest, a compatibility policy, and a trust model for code that runs
with full backend authority; the first release has one process and no isolation to offer it. Source-level
extension was chosen: the operator already builds and deploys the package, and a change to it is visible in
their own tree. The cost is no supported way to ship a backend feature as a separate artifact, and upgrades that
must be reapplied by hand. The frontend keeps a formal interface because its extensions are built against a
public API and a broken import is detectable at build time.

## Consequences

Easier:

- Sessions, cookies, CSRF, passwords, setup, and handshake presentation have fixed answers, so the authentication
  specification can be reviewed against decisions instead of proposals.
- A single revalidation bound and a single cookie mechanism remove two branches from the real-time
  authentication path.
- Administrator checks read two named sources that agree on the confirmed powers, and appointment is available
  from inside the server, so routine administration no longer waits on instance policy.
- Ordering, delivery, and the content-free event row fit together: a client can always recover current content
  over HTTP, and the event log never becomes an archive that deletion must chase.
- The contract has one version and one generated artifact, so a breaking change is visible before it ships.
- One origin, one proxy, and forward-only migrations give an operator a single deployment shape to document and
  a rollback story that is a restore rather than a second migration path.
- Frontend extensions have a named interface to target, and the backend has no extension surface that could be
  mistaken for a supported one.

Harder:

- A 30-day absolute lifetime forces re-authentication even for continuous users, and a 7-day idle timeout ends
  quiet sessions sooner than a token would.
- The `__Host-` prefix forbids a `Domain` attribute, so a later subdomain deployment cannot share the cookie and
  every host needs its own sign-in.
- A page-issued CSRF token needs issuance, transport, rotation, and validation rules, and a token that is not
  bound correctly is a live bypass the tests must exclude.
- Argon2id parameters are a tuning decision with a memory cost the operator must plan for, and a wrong setting is
  either weak or unavailable on a small host.
- With no email verification and no self-service recovery, a lost password is unrecoverable through the product,
  so the limitation is a support and documentation obligation and an account-lifecycle gap.
- The creator-revocation exclusion means an administrator's own channel access cannot be narrowed by revocation,
  and the demotion transition needs its own rule.
- Per-stream ordering puts contention on a busy channel, and the serialization mechanism is still to be chosen.
- At-least-once delivery makes every client carry deduplication state and a resync path, and resync needs
  endpoints and an order.
- Metadata-only events add a read for a client that did not see the write result.
- `/api/v1` forbids breaking edits and commits the project to a retirement decision later; the committed
  generated artifact adds review noise and a CI step.
- A single origin couples frontend and backend releases and rules out the split-origin deployment some operators
  use.
- Forward-only migrations turn a bad release into a restore that loses writes, and the restore must clear the
  ledger gate.
- Source-level backend extension means each operator re-applies their changes across upgrades with no
  compatibility promise.

Adopted improvements, approved with these defaults:

- 30-day absolute and 7-day idle session lifetimes, with no sliding past the absolute deadline.
- A host-only `__Host-` cookie with `SameSite=Lax`, `Secure`, and `HttpOnly`.
- A page-issued synchronizer-token CSRF defence that keeps `HttpOnly` intact.
- Argon2id password hashing with 12–128 character passwords.
- No email verification and no self-service reset or self-service recovery in v1.
- An operator CLI command that creates the first instance administrator.
- The session cookie as the WebSocket handshake credential, with 30-second session revalidation beside
  delivery-time authorization.
- Separate, membership-conditioned instance-administrator server authority; appointment by any Administrator; a
  member-administrator invariant; and the all-administrator rule over creator revocation.
- Per-stream ordering from an explicit counter; at-least-once delivery with deduplication and HTTP resync;
  event rows with no message body; cursor pagination.
- Restricted Markdown with escaped raw HTML, `http`/`https`/`mailto` links, and no remote images.
- `/api/v1` with additive changes only; committed generated TypeScript with a CI drift check.
- A single-origin TLS reverse proxy deployment and forward-only migrations.
- A formal frontend extension API v1 and source-level backend extensibility only.

Prerequisites before implementing the affected areas:

- The session credential's length, encoding, digest, and comparison (A20), the revocation mechanism and HTTP
  latency (A21), the CSRF token's mechanics (A1), and the cookie's literal name and expiry must be specified
  before sessions are implemented.
- Argon2id parameters, the stored hash format, and the password-length encoding and normalisation must be
  specified before credential storage is implemented; the setup command's shape before the setup path is.
- The origin configuration keys, comparison rule, malformed-origin reporting, and refusal response (A22), and the
  close-versus-refuse behaviour of revalidation (A23), must be specified with area 4 before real-time
  authentication and delivery are implemented.
- The instance-administrator check, the member-administrator invariant, appointment, and the creator-revocation
  rule must be specified before authorization and private-channel access are implemented; the recovery mechanism
  stays open with R2.
- Counter serialization, cursor durability, the resync endpoints, event-log retention, and the ledger's contents
  must be specified before chat delivery and deletion are implemented.
- The Markdown subset, renderer, version, rendering location, stored form, and proof tests must be specified
  before message rendering is implemented.
- The generator tool and command, the drift check, the error envelope, and the WebSocket frame schema must be
  specified before the contract is published; the proxy configuration and migration procedure before a
  deployment is documented as supported.
- The extension-point catalogue and contracts, the manifest, and the compatibility rules must be specified
  before any extension point is exposed.

Deferred:

- Federation protocol, discovery, identity mapping, and trust model (ADR 0001, unchanged).
- Runtime plugins, horizontal scaling, file uploads, and GitLab SSO (ADR 0001, unchanged).
- Administrator-initiated credential reset and session revocation (ADR 0003, unchanged; A19).
- Retraction of delivered content, invalidation mechanisms, the deletion ledger's storage, contents, and reapply
  procedure, and audit storage, retention, and readers (ADR 0010; ADR 0011, unchanged).

Not decided by this record; do not infer it from it:

- Session boundary semantics, the revocation mechanism and HTTP latency, session-record reads and cleanup, and
  whether concurrent sessions are allowed (A6, A14, A20, A21).
- The cookie's literal name and expiry attribute, and how the browser copy is refreshed.
- The CSRF token's name, carrier, issuance response, session binding, rotation, lifetime, protected request set,
  and refusal.
- Argon2id parameters, salt and hash encoding, rehash policy, Unicode counting and normalisation, composition and
  breach checks, length-limit handling, and the wording of credential errors.
- Whether registration collects an email address, and every other registration input (A2, A3).
- How the absence of recovery is disclosed, and any account-lifecycle behaviour on account deletion.
- The setup command's name, flags, prompts, credential input, packaging, re-run behaviour, and how further
  instance administrators are appointed or removed.
- Origin configuration keys, schemes and ports, normalisation and comparison, malformed-origin detection,
  invalid-configuration behaviour, and handshake refusal reporting (A22).
- Whether a revalidation failure closes the connection or refuses its next exchange, and how the interval is
  enforced (A23).
- Further instance-administrator permissions, and how instance-administrator authority is appointed or removed.
- The appointment operation and interface, the accepted appointment, its audit, demotion, role removal, the
  creator's role-loss behaviour, and every hierarchy restriction beyond administrator-to-administrator removal.
- What happens when a private-channel creator loses administrator status, and the remaining Q10 and R4 edges.
- Counter serialization and rollback handling, control-event ordering and stream placement, cross-stream order,
  and the ordering of events written by one transaction (M1).
- Cursor durability and storage, the replay/live handoff, slow-consumer and overflow policy, maximum backlog,
  event-log retention and backup treatment, replay refusal, reconnect behaviour, and keepalive (M2, M3).
- Tombstones, the deletion ledger's contents and storage, event-log deletion and backups, purge timing, and
  retention enforcement (M4).
- List ordering, page size, cursor encoding, direction, and invalid-cursor handling (S3); the event resume
  position's encoding.
- The Markdown subset, disallowed-link treatment, image-syntax treatment, code highlighting, renderer and
  version, rendering location, stored form, length limits, and tests (M6).
- Deprecation and retirement of v1, WebSocket versioning and negotiation, the error envelope, the generator tool
  and version, output location, whether the output records a schema version or hash, and frame types
  (S1, S2, S4, S5).
- Proxy product and configuration, certificate management, timeouts and keepalive, loopback development mode,
  CSP, health checks, and backend TLS (O3, S6).
- Migration tool, automatic versus explicit application, version and checksum recording, serialization,
  expand-and-contract, and version-mismatch refusal (O4).
- Package names, publication identity, version scheme, and publish process (O1).
- The extension-point catalogue and contracts, manifest format, import layout, compatibility rules within v1,
  build and verification, CSP interaction, distribution, and whether a later release defines a backend
  interface (E1 to E6).
- Everything else the earlier records already listed as open and this record does not name: rate-limit settings,
  audit storage and readers, invitation settings and rate limits, direct-message reuse and read state, both
  roles' remaining permissions and ladder management, account lifecycle, and federation.
