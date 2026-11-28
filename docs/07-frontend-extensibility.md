---
status: proposed
description: Defines the first-release frontend extension boundary — the trusted build-time model, the confirmed v1 extension API (a versioned manifest and at least one documented navigation contribution point) and source-level-only backend boundary, API and permission limits, and the versioning, security, distribution, Markdown, and federation interactions it records, with the open details marked.
---

# 07 Frontend extensibility

## Purpose

This document covers area 7 of the planned specification set, "Frontend extensibility". It defines how the
deployable Vue frontend package is extended with trusted operator code, where those extensions sit relative to
the browser, the session, the backend API, and the message content they can see, and how an extension's
interface version is recorded and checked. It builds on ADR 0001 (architecture), ADR 0002 (product and domain
decisions), ADR 0003 to ADR 0006 (authentication and WebSocket security), ADR 0007 to ADR 0009 (roles and
recovery), ADR 0011 (invitation secrecy, administrator-access accountability, and safe Markdown), ADR 0012
(the formal frontend extension API v1, source-level-only backend extensibility, and the first-release
contract, deployment, and rendering defaults), ADR 0013 (signed-in known-password change and the
member-instance-administrator creator rule), ADR 0014 (the v1 extension floor, the revoked-session connection
rule, durable audit, and delegated engineering choices), ADR 0015 (administrator lifecycle, restore safety, the
restricted Markdown subset with its renderer delegation, and audit coupling), and the proposed
`01-product-domain.md` to `06-packaging-deployment-and-operations.md`. It contradicts none of them.

This document is reconciled with ADR 0012, ADR 0013, ADR 0014, and ADR 0015. ADR 0012 fixes the existence of a
formal, documented, versioned frontend build-time extension API whose first version is v1, backend extensibility
as source-level only with no backend plugin API, the `/api/v1` contract with additive changes and committed
generated TypeScript checked for drift in CI, the single-origin TLS reverse-proxy deployment, the restricted
Markdown policy (raw HTML escaped as text, only `http`/`https`/`mailto` links navigable, no remote image), and
the session, cookie, CSRF, and handshake defaults those surfaces rely on. ADR 0013 confirms that a signed-in
account may change a password it knows. ADR 0014 fixes the minimum shape of v1 — a versioned manifest and at
least one documented navigation contribution point — and keeps trusted build-time extensibility, the
source-level-only backend boundary, and the extension interface's compatibility rules unchanged. It also fixes,
beside this document's subject, that a revoked or ended session's WebSocket connection is closed without waiting
for the next revalidation while a lost resource authorization keeps the connection and filters only that
resource, that audited actions produce durable records, and that enumerated engineering choices are the
implementer's within approved constraints. ADR 0015 fixes the first-release Markdown subset — ordinary
formatting, lists, blockquotes, code, and links, with disallowed links inert and images not loading — and makes
the maintained renderer's selection and pinning the implementer's delegated choice; beside this document's
subject it also fixes that an audited action's record is written with the action and the action fails if the
record cannot be written, that a known-password change ends the account's other sessions while the current one
stays, that an instance administrator may end a session but never reset a password, and the steps a restore
completes before exposure. Those outcomes are stated as fixed; the open questions below cover only what the
records leave open — the manifest's fields and format, the navigation point's contract, further extension
points, the public API shape, compatibility rules within v1, build and verification, distribution, the exact
Markdown syntax and display details, CSP, and the remaining session mechanics. No `E` question is answered by the
reconciliation — ADR 0014 narrows `E1` and `E2` and fixes `E6`'s minimum without settling its contract, and the
renderer selection ADR 0015 delegates is an implementation dependency rather than an `E` question — and no other
document's status changes.

It authorizes no implementation. The confirmed decisions fix that extensibility is trusted and build-time,
that operators add their own trusted code when building the frontend package, that the runtime loads no
untrusted third-party code, and that the frontend's public extension interface is versioned, with v1 as its
first version and a fixed minimum of a versioned manifest and one documented navigation contribution point.
They do not fix the manifest's fields and format, the navigation point's contract, any further extension
point, the public API shape, the package name, the distribution artifact, the build scaffold, the compatibility
rules within v1, or the UI surfaces an extension may change. Those are proposals (`P<n>`) or open questions
(`E<n>`) below. A proposal is not settled policy, and an implementation must not cite one as approved.

ADR 0014 delegates enumerated engineering choices to the implementer where an accepted record fixes a property
and leaves the mechanism open — the OpenAPI-to-TypeScript generator (`05` D1), the pagination cursor's encoding
(`05` D2), the migration tool (`06` D2), and the per-stream counter's serialization (`04` D1). ADR 0015 adds one
in this document's neighbourhood: the maintained Markdown renderer that enforces the fixed rendering policy is
selected and pinned by the implementer, subject to that policy and the security-update obligation. That
delegation does not reach the rest of this document's subject: the manifest's fields and format, the navigation
contribution point's contract, further extension points, the public API shape, compatibility within v1, the CSP
interaction, and distribution are product, interface, and security questions that stay with the user as `E1` to
`E9`. An implementation must not treat any of them as an implementer's choice.

This document defines no backend extension interface and no backend plugin API. ADR 0012 settles that the
backend has no plugin API, hook registry, manifest, dynamic loader, contributed route, permission, role, or
event type, and no stable internal module API; an operator extends it only by changing or adding source in
their own build of the backend package, and no compatibility promise applies. That source-level surface is not
specified here and is not authorized by this document. Nothing below adds an HTTP operation, WebSocket event,
role, permission, migration, or server-side hook to the backend.

### How statements are classified

Every statement below is one of four things, and the kind is marked:

- **Confirmed** — a requirement the user has approved, recorded in an accepted ADR or in an earlier proposed
  specification. Quoted or closely paraphrased, with the source.
- **Proposed** — this document's proposal for behaviour that follows from the confirmed requirements but that
  the user has not approved individually. Marked `P<n>`. An implementation must not treat a proposal as
  settled policy.
- **Open** — deliberately not decided. Marked `E<n>` and repeated in "Open questions". Only the user answers
  these. `Q<n>`, `A<n>`, `R<n>`, `M<n>`, `S<n>`, and `O<n>` refer to open questions in
  `01-product-domain.md`, `02-authentication-and-sessions.md`, `03-roles-and-permissions.md`,
  `04-messaging-and-realtime.md`, `05-api-surface-and-generated-types.md`, and
  `06-packaging-deployment-and-operations.md`; they are not renumbered or answered here.
- **Delegated** — a property an accepted record fixes while leaving the tool or mechanism open, which ADR 0014
  makes the implementer's choice. It needs no user answer and no new record provided the choice satisfies every
  stated constraint, and it is recorded with the implementation's pinned dependencies. This area holds one: the
  maintained Markdown renderer's selection and pinning (ADR 0015), which must satisfy the fixed rendering policy
  and accept the security-update obligation. The generator (`05` D1), the cursor encoding (`05` D2), the
  migration tool (`06` D2), and the per-stream counter serialization (`04` D1) are the same kind of choice in
  their own areas. Delegation does not reach a product, security, authority, or policy question; selecting the
  renderer chooses neither the subset, nor the display of a disallowed link or image, nor any extension
  contract, and no `E` question below is delegated.

Where a proposal depends on an open answer, the dependency is named. Nothing here may be read as choosing an
answer to an open question. In particular, this document does not settle the frontend package contents (`06`
O1) or the configuration surface (`06` O2); the `/api/v1` prefix, one active contract version, additive
changes, and committed generated TypeScript with a CI drift check are confirmed by ADR 0012, while deprecation
and retirement, the error envelope, the output location, the schema-version-or-hash record, and WebSocket
versioning remain `05` S1, S2, S4, and S5's and the generator, its version, and its command are the
implementer's choice (`05` D1; ADR 0014); the cookie attributes, session
lifetime, page-issued synchronizer-token CSRF defence, session-cookie handshake, no-ticket rule, and
30-second revalidation are confirmed by ADR 0012, while the token mechanics, the literal cookie name and
expiry, origin settings, and revalidation enforcement remain `02` A1 and A20 to A23's; the Markdown policy —
raw HTML escaped and displayed as text, only `http`, `https`, and `mailto` links navigable, no remote image
loaded, and a maintained sanitizer or allowlist renderer — is fixed by ADR 0011 and ADR 0012, and ADR 0015 fixes
the first-release subset as ordinary formatting, lists, blockquotes, code, and links, with a disallowed-scheme
link inert and images not loading, while the exact accepted syntax within that subset, how a disallowed link or
image syntax is displayed, code highlighting, rendering location, stored form, and length limits remain `01` Q14
and `04` M6's and the renderer's selection and pinning is the implementer's delegated choice (ADR 0015); and no
CSP is settled.

## Confirmed requirements

### Distribution and extension model

- The frontend is a Vue application published as a deployable npm package that the user expects to extend with
  added features (ADR 0001; `AGENTS.md`).
- Extensibility is trusted and build-time. Operators add their own trusted code when building the backend and
  frontend packages, and the runtime loads no untrusted third-party code (ADR 0001). The frontend exposes a
  formal, documented, versioned public extension API whose first version is v1; an extension is built against
  it at build time and declares the interface version it targets (ADR 0012). The extension points beyond the
  v1 floor, the public API shape, the manifest's fields and format, the package layout, the build and
  verification workflow, the compatibility rules within v1, the CSP interaction, and the distribution
  workflow are not recorded (ADR 0012; ADR 0014).
- The minimum shape of v1 is fixed: an extension ships a versioned manifest in which it declares the interface
  version it targets, and v1 documents at least one point through which an extension contributes an entry to
  the application's navigation (ADR 0014). The manifest's format, field names, serialization, how the host
  reads it, and what else it may declare are open (`E2`). The navigation entry's label, icon, placement,
  ordering, visibility rules, and destination, and the contract an extension implements to supply them, are
  the point's contract to define and are open (`E6`). Further points, the full catalogue, the import specifier
  and package layout, the build and verification steps, the compatibility rules within v1, the CSP
  interaction, and distribution stay open (`E1` to `E6`).
- Backend extensibility is source-level only. The backend has no plugin API, hook registry, manifest, dynamic
  loader, contributed route, permission, role, or event type, and no stable internal module API, and offers no
  compatibility promise for backend internals; an operator extends it by changing or adding source in their
  own build of the backend package (ADR 0012).
- The backend and frontend are separate build artifacts that talk over the network, so a deployment may run
  builds that were not produced together; within one contract version, additive compatibility is what makes
  that skew safe (ADR 0001; ADR 0012; `05`, "Versioning and compatibility").
- HTTP operations live under `/api/v1`. The first release has one active contract version, and changes within
  it are additive (ADR 0012). The backend's OpenAPI schema is the source for generated frontend request and
  response types, which are committed to the repository, deterministic, not edited by hand, and checked for
  drift in CI; the generator, its version, and its command are the implementer's choice (`05` D1; ADR 0014),
  while the output location and whether the output records a schema version or hash are open (`05` S4).
- A supported deployment serves the frontend and the HTTP and WebSocket API from one public origin behind a
  TLS-terminating reverse proxy, which forwards to a backend reachable only through it; the approved-origin
  list therefore holds one explicit entry for the deployment, and a split-origin or CORS deployment is not
  part of the first release (ADR 0012; ADR 0004 to ADR 0006). The proxy product and configuration,
  certificates, timeouts and keepalive, loopback mode, CSP, health checks, and backend TLS remain open (`05`
  S6; `06` O3).
- Runtime plugins are deferred. They are separate later work, not a second supported extension path in the
  first release (ADR 0001; ADR 0012).

### Authority, sessions, and content

- The backend decides every authorization outcome. Hiding or showing a frontend control is not an
  authorization decision, and a direct request that bypasses the frontend is refused by the same rule
  (`03-roles-and-permissions.md`, "Current state and denial"; `05`, "The boundary is not a security boundary by
  itself").
- A session is server-side and revocable, with a 30-day absolute lifetime and a 7-day idle timeout; its opaque
  credential travels in a browser cookie, PostgreSQL stores only a digest, and the cookie always carries
  `Secure` and `HttpOnly` (ADR 0003, ADR 0004, ADR 0012). The cookie is host-only with a `__Host-` prefixed
  name, `SameSite=Lax`, `Path=/`, and no `Domain`; the literal name after the prefix, the expiry attribute,
  the credential's digest, and the revocation mechanism remain open (`02` A1, A20, A21; ADR 0012).
- The CSRF defence is a page-issued synchronizer token validated server-side, and `HttpOnly` is never relaxed
  for it; `SameSite=Lax` accompanies it and does not replace it. Neither the session credential nor a
  handshake ticket appears in a URL, query string, fragment, referrer, or log (ADR 0003, ADR 0005, ADR 0012).
  The token's name, carrier, issuance, binding, rotation, lifetime, and refusal remain open (`02` A1).
- A WebSocket handshake authenticates the session with the same session cookie the HTTP API uses and checks
  the request's `Origin` before the upgrade; no separate handshake ticket is introduced, and a message sent
  after the handshake is never an authentication step. An open connection's session is revalidated against
  current session state at least every 30 seconds, beside the per-event delivery-time authorization (ADR 0003
  to ADR 0006, ADR 0012). When the session is revoked or ended, every open connection authenticated by it is
  closed without waiting for the next revalidation or a delivery; a lost resource authorization is a different
  event and stops delivery for that resource while the connection and its unrelated streams, including direct
  messages, continue (ADR 0010; ADR 0014). The origin configuration keys, comparison rule, and refusal, the
  close code and how a client is told a closure was intentional, the propagation mechanism, whether an
  expiry-only session's connection closes, and whether a failed revalidation that is not a revocation closes
  the connection or refuses its next exchange remain open (`02` A22, A23).
- A signed-in account that knows its current password may change it in v1; this is a credential change, not
  account recovery, and it adds no self-service reset or recovery path (ADR 0013). On success every other
  session of the account is revoked while the session making the change stays valid, and each revoked session's
  WebSocket closes immediately (ADR 0014; ADR 0015). The operation and interface, whether the current password
  is re-entered, audit, validation, and error responses remain open (`02` A15; ADR 0013; ADR 0015). An extension
  has no separate credential surface: it acts as the signed-in account (`P4`) and cannot add a credential
  operation the backend contract does not define.
- Messages may use Markdown or plain text. First-release rendering uses a restricted Markdown subset — ordinary
  formatting (emphasis and strong text), lists, blockquotes, inline and fenced code, and links — in which
  user-authored raw HTML is escaped and displayed as text — never interpreted as markup and not rejected
  outright — a link becomes navigable only for the `http`, `https`, or `mailto` scheme, a link outside those
  schemes renders as inert text with no navigable target, and no remote image is requested (ADR 0011; ADR 0012;
  ADR 0015). The policy applies to every message body the product renders, including direct messages and
  previous versions, and holds on both the server and the client wherever rendering happens; a maintained
  sanitizer or allowlist renderer enforces it, and the implementer selects and pins that renderer, accepting the
  security-update obligation, within the fixed policy (ADR 0011; ADR 0015). The exact accepted syntax within the
  subset, how a disallowed link or an image is displayed as text, code highlighting, the rendering location,
  the stored form, and length limits remain open (`01` Q14; `04` M6; ADR 0015).
- Deleting a message removes its current content and previous versions from the active store; deleted content
  may remain only in Concord-controlled backups until they expire; restored data must reapply deletions before
  exposure, and before exposure a restore also enforces expired edit-history retention, invalidates every
  session and outstanding invitation so every account signs in again, and leaves a password changed after the
  backup unresolved (ADR 0010; ADR 0015; `04` M4; `05`, "Privacy, deletion, and restore boundaries"). Previous
  versions and direct-message contents have confirmed administrator audiences (ADR 0002).
- Administrator actions the records require to be audited produce a durable record that survives a process
  restart, not a best-effort log line or an in-memory buffer (ADR 0011; ADR 0014). The record is written as part
  of the action, and the action fails and reports failure when the record cannot be written (ADR 0015). The
  backend writes that record when the action is taken, so a frontend extension neither writes nor suppresses
  it; an extension that triggers an audited action is audited as the signed-in account (`P4`). The field set,
  storage, retention, readers, and whether refused attempts are recorded remain open (`02` A18; `06` O7).
- Federation is later work inside one trusted corporate environment. No federation protocol, discovery
  mechanism, identity mapping, or trust model is approved (ADR 0001).

## Scope

In scope: the frontend extension trust boundary; build-time composition and distribution; the extension
package and build lifecycle (install, build, verify, deploy, upgrade, remove, roll back); the public extension
API and permission boundary; the interface version and compatibility rules within v1; the extension build's
interaction with authentication, CSRF, CSP, generated API types, Markdown rendering, deletion and privacy, and
future federation; and the build, deployment, and runtime failures an operator must see.

Open in this document rather than out of scope: the distribution artifact and build scaffold (E1), the
manifest's fields and format and the public API shape (E2), the compatibility rules within v1 (E3), the build
and verification workflow (E4), security and trust controls (E5), the navigation contribution point's contract
and further extension points and UI composition (E6), data and retention boundaries (E7), backend interaction
and federation (E8), and failure, operations, and support (E9).

Out of scope: implementing the frontend or any extension; choosing the extension points beyond the confirmed
v1 floor, the public API shape, the manifest's fields and format, the package name, or the compatibility rules
within v1 (the existence of the formal frontend extension API v1, its versioned manifest and one documented
navigation contribution point, and the source-level-only backend extensibility are confirmed by ADR 0012 and
ADR 0014 and are not reopened here); a backend plugin system or any backend extension interface; defining
extension points in the backend, a route added by an extension, an event type added by an extension, or an
extension-supplied role or permission (area 3; `03` R1); the HTTP and WebSocket contract shapes (`05` S1 to
S6), except that `/api/v1`, one active contract version, additive changes, committed generated TypeScript, and
the CI drift check are confirmed by ADR 0012, while the generator, its version, and its command are the
implementer's choice (`05` D1; ADR 0014); package names and contents, configuration keys, and the remaining
proxy, TLS, CSP, health-check, and host configuration (`06` O1 to O3, and `05` S6), while the single-origin TLS
reverse-proxy shape is confirmed by ADR 0012; the exact accepted syntax within the Markdown subset,
disallowed-link and image-syntax display, code highlighting, stored form, rendering location, and length
limits (`01` Q14, `04` M6), while the policy and the subset — raw HTML escaped as text, only
`http`/`https`/`mailto` links navigable, disallowed links inert, no remote image, maintained sanitizer or
allowlist renderer — are fixed by ADR 0011, ADR 0012, and ADR 0015, and the renderer's selection and pinning
is the implementer's delegated choice (ADR 0015); the remaining session,
cookie, CSRF-token, origin, and revalidation mechanics (`02` A1, A20 to A23), while the session lifetime,
cookie attributes, synchronizer-token defence, session-cookie handshake, no-ticket rule, prompt connection
closure on revocation, and 30-second revalidation are confirmed by ADR 0012 and ADR 0014; the signed-in
known-password change is confirmed by ADR 0013, its other-session revocation and current-session survival by
ADR 0015, and its operation and audit remain open (`02` A15); audit storage, retention, readers, field set, and
refused attempts, which are area 2's and area 6's, while durable audit records and their write-with-the-action
coupling are confirmed (ADR 0014; ADR 0015); federation (area 8); file uploads, voice, video, horizontal
scaling, runtime plugins, and GitLab SSO (ADR 0001's deferred list).

## Terms

| Term | Meaning |
| --- | --- |
| **Host** | The Concord frontend application and its build, before an operator adds any extension. |
| **Extension** | Trusted code an operator adds to the frontend build. It is compiled into the host artifact; it is not fetched or installed at run time. |
| **Extension package** | A source package or local build input that contributes an extension. Its distribution form is E1's. |
| **Build-time composition** | Resolving extensions, checking their declarations, and compiling them into the host artifact during a frontend build. It is the only supported composition point. |
| **Runtime plugin loading** | Fetching or executing code that was not part of the built artifact after the page has loaded. It is deferred and not supported (ADR 0001). |
| **Public extension API** | The documented, versioned surface an extension may import and call. Everything else in the host is internal. |
| **Extension point** | A named place or contract where the host invokes extension code, such as a view, a navigation entry, or a message renderer. The catalogue is E6's; v1 requires at least one documented navigation contribution point (ADR 0014). |
| **Manifest** | The declaration an extension ships, naming the interface version it targets. A versioned manifest is part of v1's minimum (ADR 0014); its format, field names, serialization, and how the host reads it are E2's. |
| **Extension interface version** | The version of the public extension API. An extension declares the version it targets; it is the compatibility key. The first version is v1 (ADR 0012); the version scheme within v1 is E3's. |
| **API schema version** | The version of the backend's OpenAPI schema from which the host and extension client types were generated; the generated output is committed and CI-checked for drift (ADR 0012; `05` P13, P14). Within the one `/api/v1` contract version, additive backend changes keep an older client working (ADR 0012). Whether the record is a version or a hash is `05` S4's; the generator, its version, and its command are the implementer's choice (`05` D1). |
| **Capability declaration** | A manifest statement that an extension intends to use a host service or extension point. It is build-time metadata for review and compatibility, never an enforced sandbox permission. |
| **Delegated choice** | An implementation decision ADR 0014 permits where an accepted record fixes a property or constraint and leaves the mechanism open. It needs no user answer and no new record, must satisfy every stated constraint, and is recorded with the implementation's pinned dependencies. This area has one: the maintained Markdown renderer's selection and pinning, which ADR 0015 delegates (ADR 0014 supplies the general delegation rule); the choice must satisfy the fixed rendering policy and accept the security-update obligation; the generator (`05` D1), the cursor encoding (`05` D2), the migration tool (`06` D2), and the per-stream counter serialization (`04` D1) are the same kind of choice in their own areas. |
| **Trusted** | The operator has chosen to run the code with the page's privileges. It is not a claim that the code is safe, reviewed, signed, or isolated. |
| **Rebuild** | Producing a new frontend artifact after changing the host, an extension, or the generated API types. There is no runtime installation path. |

## What is fixed, proposed, delegated, and open

| Area | Confirmed | Proposed here | Open |
| --- | --- | --- | --- |
| Extension model | Trusted build-time code; no untrusted runtime code; formal frontend extension API v1; v1 minimum of a versioned manifest and one documented navigation contribution point; backend extensibility source-level only (ADR 0001; ADR 0012; ADR 0014) | Extensions are build inputs; build is the only composition point; rebuild required | E1: artifact, scaffold, package form; E2: manifest fields and format, public API shape; E6: the navigation point's contract and further points |
| Trust | Trusted code, not sandboxed; backend is the authority | No security isolation claimed; provenance recorded; operator reviews supplied code | E5: review and trust controls, declared capabilities, CSP interaction |
| Distribution | npm frontend package, separate from backend; extension API v1 is confirmed (ADR 0001; ADR 0012) | Source or build scaffold required for extension; prebuilt-only package must say extension requires a repository build | E1; `06` O1 |
| API boundary | OpenAPI-generated types, committed and CI-checked; backend authorization; no client authority (ADR 0001; ADR 0012; `03`, `05`) | Extensions use the public API and generated client only; no new operations, events, roles, permissions, or backend hooks; the generator, its version, and its command are the implementer's choice (`05` D1) | E2, E6, E8; `05` S1, S2, S4, S5 for the remaining contract mechanics |
| Compatibility | Interface is versioned; first version v1 (ADR 0012) | Interface semver within v1; build-time check; deployment refusal only for a genuine incompatibility, while an artifact built against the same contract version is served when the backend changes additively | E3; `05` S1, S4 (contract-version comparison and schema record form) |
| Lifecycle | Operator builds the package with trusted code | Install/build/verify/deploy/upgrade/remove by rebuild; no in-product installer or runtime enable | E1, E4, E9 |
| Content and privacy | Restricted Markdown subset of formatting, lists, blockquotes, code, and links; raw HTML escaped as text; only `http`/`https`/`mailto` links navigable; disallowed links inert; images do not load; maintained sanitizer or allowlist renderer, selected and pinned by the implementer (ADR 0011; ADR 0012; ADR 0015; ADR 0002; `01` Q14; `04` M6) | Extensions render through the host policy; no second renderer and no extra durable copies | E7; `01` Q14, Q16; `04` M6 (exact accepted syntax, disallowed-link and image-syntax display, code highlighting, rendering location, stored form, length limits); the renderer's selection and pinning is delegated (ADR 0015) |
| Security headers | None approved; no CSP exists in the specification set | Default CSP target forbids inline/eval/remote script; extension may not require relaxation silently | E5; `02` A1; `06` O3 |
| Deployment and origin | One public origin behind a TLS-terminating reverse proxy; backend reachable only through it; one explicit approved origin; no split-origin or CORS deployment (ADR 0012) | Extension requests use the host client and the one origin; no second base URL | `06` O3 (proxy product, certificates, timeouts, loopback, CSP, health checks); `05` S6 |
| Federation | Later work; instance-aware identity (ADR 0001) | Extension API treats identifiers as opaque; no cross-instance discovery or calls | E8; `01` Q4; `05` P3 |

## Trust boundary

### Trusted means unsandboxed

An extension is trusted code compiled into the page. It runs with the privileges of the host page, not in a
worker, an iframe, a separate origin, or a capability sandbox. This is a consequence of the confirmed
build-time model, not a new decision: ADR 0001 chose trusted build-time code precisely because runtime
isolation of third-party code was out of scope.

**P1 — No isolation or sandboxing is claimed.** The host provides a documented interface and build checks; it
does not enforce a security boundary between extension and host. A determined extension can:

- read and change the document, the rendered conversation, and every value the page can read;
- read any account, server, channel, message, direct message, or history content the signed-in account can
  display, including content the extension was never "given";
- make HTTP requests and open WebSocket connections with the account's session, subject to the backend's
  authorization and the CSRF defence;
- copy content into browser storage, a request body, a log, or an external service;
- consume CPU and memory, throw uncaught errors, block rendering, or break the application;
- change the page's behaviour in ways the host did not intend.

The host may structure the public API to discourage these outcomes and may reject builds that break documented
rules. Those are review aids, not sandbox controls.

**P2 — A build record is provenance, not verification.** The build records which extensions and versions it
contains, but provenance does not prove the code is safe. No extension signature, allowlist, sandbox, or
permission system is approved; E5 carries that question. Until it is answered, the operator's trust decision
is the control.

### Backend authority is not extended

**P3 — An extension cannot add or change server authority.** A frontend extension calls the same HTTP and
WebSocket contract as the host. It cannot add an HTTP operation, a WebSocket event type, a role, a permission,
a membership rule, a migration, or a server-side hook. It cannot make the backend accept a client-supplied
actor, role, instance, author, timestamp, sequence, or deletion state; the contract already rejects such
fields (`05` P5, P6).

**P4 — The extension acts as the signed-in account, not as itself.** It has no separate identity, service
account, or elevated token. A request it makes carries the user's session and is checked against the user's
current membership, position, and administrator status. If the account may not remove a member, an extension
that offers that control still gets a refusal and changes no state.

**P5 — Client-side permission checks are affordances only.** An extension may hide or show its own controls,
but the backend decides. A denial is the backend's response, and the extension must handle it rather than
assume the control's presence granted anything (`03`, "Current state and denial").

### Operator responsibility

Adding an extension is a trust decision comparable to adding server-side code: the extension and its
dependencies run in every signed-in user's browser with that user's authority. The operator is responsible
for reviewing the extension, its transitive dependencies, and its data handling before building it in. The
documentation must say so plainly rather than present an extension as safe because it passed a build check.

## Build-time distribution and lifecycle

### Composition model

**P6 — Extensions are build inputs, not runtime downloads.** An operator adds extension source or extension
packages to the frontend build, and the build resolves, validates, type-checks, and compiles them into the
artifact. The runtime does not discover, fetch, install, or execute a plugin from a registry, a URL, a
manifest endpoint, a query parameter, or user storage.

**P7 — The build is the only composition point.** Enabling, disabling, adding, or removing an extension means
changing the build inputs and rebuilding. A build-time feature flag may gate code that is already in the
artifact, but enabling code that is not in the artifact is not a supported operation. E4 decides whether any
build-time flag exists.

**P8 — The build validates what it can.** An extension with an unknown extension point, a duplicate
identifier, a missing entry module, an invalid manifest, an incompatible interface version, or a failed type
check fails the build. No artifact, or an artifact the deployment check refuses, is the result; the build does
not warn and continue.

**P9 — Remote code loading is not made acceptable by a trust label.** An extension that injects a script tag,
imports a URL at run time, or uses `eval`/`new Function` to load code from outside the artifact defeats the
build-time model even if the operator trusts the source. P30 proposes the build and CSP rules that make this
visible; E5 decides how strictly it is enforced.

### Distribution and rebuild

**P10 — The supported extension path needs build inputs.** An operator can extend the frontend only if the
published package carries source and a build scaffold, or if the operator builds from the repository. A
prebuilt-only npm artifact with no source, no build inputs, and no documented scaffold cannot be extended. If
that is the published form, its documentation must say that extension requires building from the repository
(`06` P3, Risk 6; `06` O1).

**P11 — The extension build is offline-capable and locked.** The build resolves extension packages and their
dependencies from a lockfile or a pre-populated cache, not from a public registry at run time. The package
manager, lockfile, and scaffold are E1/E4's. No dependency is pinned by this document because the repository
has no manifest.

**P12 — The artifact records what it contains.** The built frontend records the host package version, the
extension interface version, each extension's identifier and version, the API schema version or hash that `05`
S4 settles for the generated client, and the generated-output provenance (`05` P14, P17; `06` P4; ADR 0012).
The deployment check verifies that record against itself and against the host's supported interface, and
compares the recorded contract version with the backend's active contract version; it does not require the
artifact's schema identifier to equal the backend's current schema, because additive changes within `/api/v1`
keep an older generated client working (`P46`; ADR 0012).

**P13 — The build carries no secrets and no user data.** Build logs, artifacts, and package metadata contain
no database credential, bootstrap credential, session value, customer content, deployment-specific origin
list, or extension secret (`06` P7). An extension that needs a secret does not get one through the frontend
build; browser-delivered code cannot keep one.

### Install, upgrade, and removal

**P14 — Lifecycle is rebuild and redeploy.** Install means adding the extension to the build inputs and
rebuilding. Upgrade means updating the extension source or package and rebuilding. Removal means deleting it
from the build inputs and rebuilding. Rollback means deploying the previous compatible artifact or rebuilding
without the change, subject to the frontend/backend compatibility rule (P47). There is no in-product extension
installer, no runtime enable screen, and no remote update channel.

**P15 — Removal is not a data-deletion guarantee.** Removing an extension removes its code from the next
artifact. Data it wrote to browser storage, a remote service, or another copy is not removed by the rebuild,
and the host cannot inventory it. E7 decides what the host-provided storage contract says and what the
operator must disclose.

**P16 — An extension is upgraded with the frontend.** Because the frontend and backend are separate packages
(`05`, "Versioning and compatibility"), an extension is deployed as part of a frontend build. The backend-first
upgrade order and the contract-version comparison remain `06` P48 and `05` S1/S4's; an extension does not create
a separate deployment channel.

### Failure handling

**P17 — Incompatible or invalid extensions fail before exposure.** A build or deployment check reports
`ExtensionInterfaceIncompatible`, `ExtensionManifestInvalid`, `ExtensionSchemaMismatch`, or the relevant build
error and produces no usable artifact. It never silently omits an extension and serves a page that looks
complete.

**P18 — Runtime extension failures are contained where the host can contain them.** The host may wrap an
extension point in an error boundary so a thrown error does not blank the whole application, and may report
the failure for diagnosis. That is availability work, not isolation: trusted code can still break the page,
and no test may claim a malicious extension is contained.

## Extension interface and API boundaries

### Public API

**P19 — One documented, versioned public extension API.** Extensions import only from the public API. Imports
from host internals, private modules, generated internals, or undocumented DOM selectors are unsupported, and
the build should reject an import that is not on the public surface where the toolchain can detect it. The
exact import specifier and package layout are E2's.

**P20 — The public API is narrow and purposeful.** It exposes the extension point contracts, host services,
the generated API client and types, and lifecycle hooks. It does not expose the session credential, server-only
configuration, password hashes, session digests, handshake tickets, or another account's data beyond what the
current account may already see. The synchronizer token is a page-readable browser-held defence value, not a
server secret (ADR 0012; `05` P8); its transport mechanics remain `02` A1's.

**P21 — The API does not promise secrecy from the extension.** Because the extension runs in the page, a value
the host uses is generally reachable by trusted extension code even if it is not passed as an argument. The
public API's narrowness reduces accidental coupling; it is not a confidentiality boundary.

**P22 — Extension point contracts must be complete before use.** Each approved extension point defines its
inputs, outputs, error behaviour, lifecycle and ordering, conflict resolution when several extensions
contribute, accessibility requirements, and whether it receives sensitive content. An extension point without
those definitions is not exposed. E6 owns the catalogue and these contracts.

ADR 0014 confirms that v1 documents at least one navigation contribution point; the point's contract — its
inputs, the entry's label, icon, placement, ordering, visibility rules, destination, and error behaviour — is
that point's to define and remains `E6`'s. The floor fixes that the point exists and is documented, not what
it looks like.

**P23 — Beyond the v1 floor, candidate extension surfaces are illustrative, not approved.** The following
classes are plausible candidates for further points in E6's catalogue; none is approved beyond the confirmed
navigation contribution point, and no implementation may cite this list as one:

- a route or full-page view;
- an additional navigation surface or workspace panel;
- a message renderer or message action;
- a composer action;
- a settings or account panel;
- a lifecycle hook around sign-in, sign-out, or connection state.

**P24 — No extension point may bypass backend authority or content policy.** A point cannot grant a permission,
invent a request field, bypass the generated client, bypass the synchronizer-token CSRF defence, bypass the
WebSocket handshake and origin check, or render message content outside the fixed rendering policy — the
restricted subset of formatting, lists, blockquotes, code, and links; raw HTML escaped and displayed as text;
only `http`, `https`, and `mailto` links navigable; disallowed links inert; no remote image; a maintained
sanitizer or allowlist renderer — or outside the exact syntax and display choices `04` M6 and `01` Q14 still
settle (ADR 0011; ADR 0012; ADR 0015).

### Permission boundaries

**P25 — This document defines no client-side permission system.** A frontend extension cannot make a host
control authoritative, cannot assign a server role, and has no mechanism here to add a permission the backend
honours. A capability declaration is metadata for review and compatibility only. Whether a backend build-time
extension may add a permission or role is `03` R1's open question and is not answered here; the first-release
role ladder and permission catalogue remain area 3's (ADR 0007, ADR 0008).

**P26 — The extension's declared capabilities are not enforced.** Because the code is trusted and unsandboxed,
the host cannot prevent an extension from doing more than it declared. The build may compare declarations with
the extension points and services it imports, but a mismatch is a review finding, not a security control. No
test may claim otherwise.

**P27 — Backend calls go through the host's API client by default.** That client carries the browser's
session cookie without reading it, applies the confirmed synchronizer-token CSRF defence (its mechanics are
`02` A1's), decodes the error envelope (whose shape is `05` S2's), and follows the generated `/api/v1`
contract (ADR 0012; `05` P19). An extension that hand-rolls requests must still obey the same contract and
defences; it does not get a privileged path.

**P28 — An extension must not read, copy, or re-send the session cookie.** It cannot read the `HttpOnly`
cookie value, and it must not try to obtain it from another source. The synchronizer token is page-readable by
design (ADR 0012); the extension may use it only through the host client, and its mechanics remain `02` A1's.
No extension may relax `HttpOnly` or `Secure` or put a session credential or ticket in a URL, storage, or log
(ADR 0004, ADR 0005, ADR 0012).

**P29 — An extension must not create a separate WebSocket authentication path.** It uses the host's
authenticated connection. Opening a second connection is not a supported extension path; if extension code
does so anyway, the same handshake authentication, origin check, 30-second session revalidation, prompt closure
when the session is revoked or ended, resource-level delivery filtering, and no-URL-credential rules apply, and
it gains no authority and no exemption (ADR 0003 to ADR 0006, ADR 0010, ADR 0012, ADR 0014; `02` A22, A23).

### CSP and content injection

No existing specification selects a Content Security Policy. The deployment's headers and the CSRF token's
remaining mechanics are separate open areas (`02` A1; `06` O3), and this document does not choose a policy.

**P30 — The default build must be compatible with a strict CSP.** The extension build and the host's produced
artifact must not require `unsafe-inline`, `unsafe-eval`, remote script sources, or a weakened `script-src` to
function. If an extension requires a relaxation, the build reports it explicitly and the operator must decide;
the default is to reject the extension, not to weaken the deployment. The exact CSP and its reporting are E5's.

**P31 — CSP is not an extension sandbox.** A strict CSP limits injected script and some exfiltration channels,
but bundled trusted code runs inside it. It does not stop an extension from reading the DOM, making an allowed
network request, or copying content. CSP is a defence against content injection; P1's trust boundary still
applies.

**P32 — Extensions must not create script from message content.** Message content is untrusted input. An
extension must not pass it to `innerHTML`, a template compiler that evaluates markup, `eval`, or an equivalent
sink; raw HTML is escaped and displayed as text and never interpreted as markup in the first release (ADR
0011; ADR 0012). It must not insert content into a URL whose scheme is not `http`, `https`, or `mailto`; any
other scheme never becomes a navigable link (ADR 0011; ADR 0012). A disallowed-scheme link renders as inert text
with no navigable target (ADR 0015); the exact display remains `04` M6's, and the safe fallback is escaped text
(`04`, "Markdown boundary").

### Markdown and rendering

**P33 — Message bodies remain source text in this document's proposal.** The stored form is `04` M6's; ADR
0012 records source text as the candidate without adopting the `04` P14 proposal. An extension must not store
a rendered message as if it were the message, and must not introduce a second rendered copy that a later
sanitization fix would not reach.

**P34 — Extensions use the host renderer.** An extension point that displays a message body receives the
source and uses the host's renderer, which implements the fixed policy and subset — the restricted subset of
formatting, lists, blockquotes, code, and links; raw HTML escaped and displayed as text; only `http`, `https`,
and `mailto` links navigable; disallowed links inert; no image loaded; a maintained sanitizer or allowlist
renderer selected and pinned by the implementer (ADR 0015) — or displays escaped text while the exact accepted
syntax, disallowed-link and image-syntax display, and the rendering location remain `04` M6 and `01` Q14's. It
must not ship its own Markdown parser as a way around the host policy unless E6 defines a renderer contract that
still applies the fixed policy and the M6 choices. No raw HTML is rendered as markup, before or after those
answers (ADR 0011; ADR 0012; ADR 0015).

**P35 — Message content is not retained outside the host's storage contract.** An extension must not write
message bodies, direct-message contents, or previous versions into browser storage, logs, analytics, or a
remote service beyond what the host's documented storage service allows. This is a rule for reviewed code,
not an enforceable guarantee: ADR 0002's deletion rule covers Concord-controlled storage, and an extension
that copies content creates an independently saved copy outside that control. This document does not approve
that copy as a retention exception. The operator accepts the risk when adding the extension, and the
documentation must say so (E7).

### API types and backend contract

**P36 — Extensions consume the generated contract.** An extension imports request and response types from the
host's generated output, which is produced from the backend's OpenAPI schema, committed to the repository, and
checked for drift in CI (ADR 0012), and uses the host's request client or request service (`05` P16 to P21;
E8). It does not hand-maintain a duplicate request or response interface. A generated type is a build
artifact, not a runtime authorization promise.

**P37 — A frontend extension may not add API operations or event types.** The backend contract's operations,
event types, frames, and error envelope are area 5's, within the confirmed `/api/v1` additive rule (ADR 0012).
A frontend extension cannot expose a new route to the host's API client as if the backend supported it, cannot
add a WebSocket event type to the backend contract, and cannot claim a field the schema does not define.
Unknown fields are rejected by the backend (`05` P6), and an extension must not rely on them. Whether a backend
build-time extension may add an operation or event type is `04` and area 5's open question, not this
document's.

**P38 — OpenAPI does not model the WebSocket protocol.** If E6 and E8 approve an extension point that needs live
events, extension code uses the host's WebSocket client and the separately defined event types, not an
OpenAPI-generated type as a frame type (`05` P20, P26). This document does not decide whether extensions
consume events in the first release. If an extension needs an event field, it waits for the event schema and
its version, not a hand-written guess.

### No backend extension API

This document defines no backend extension interface. It does not define a backend hook, a route contributed
by an extension, a permission contributed by an extension, a role contributed by an extension, an event type
contributed by an extension, an extension migration, a server-side plugin registry, or a manifest the backend
reads. ADR 0012 settles that the backend has no such formal extension surface, no stable internal module API,
and no compatibility promise; the only backend extensibility is an operator changing or adding source in its
own build. That source-level surface is not specified here and is not authorized by this document. A frontend
extension cannot reach it, and a backend extension cannot be inferred from this document. Any such work needs
its own specification and approval.

## Versioning and compatibility

### Version axes

**P39 — Four versions meet at an extension.** They are:

| Version | What it identifies | Owner |
| --- | --- | --- |
| Host version | The frontend package/build the operator deployed | `06` O1 |
| Extension interface version | The public extension API the extension was built against; the first version is v1 (ADR 0012) | E3 |
| API schema version or hash | The backend OpenAPI contract the generated client came from; the output is committed and CI-checked (ADR 0012) | `05` S1, S4 (record form open) |
| Extension version | The extension package's own release | E1 |

The interface version is the compatibility key; the first version is v1 (ADR 0012). The host version is
diagnostic and for support. The API schema version (or the hash `05` S4 settles) identifies the backend contract
the generated client was built from; within the one active `/api/v1` contract version, additive backend changes
keep that client working (ADR 0012). The extension version identifies the extension's own change, not the host
API it targets.

**P40 — The manifest declares the interface version and the API schema it was built against.** ADR 0014
confirms that a versioned manifest is part of v1 and that it carries the interface-version declaration ADR 0012
requires; the manifest's format, field names, serialization, and what else it may declare are E2's. This
document proposes that it also records the API schema the extension was built against, and P12 requires that
record; the schema value's form is `05` S4's. An extension that does not declare the interface version it
targets is invalid for a build that accepts extensions. The record says what the artifact was built from; it is
checked for internal consistency with the generated output, not for equality with the running backend's current
schema (`P46`).

### Interface compatibility rule

**P41 — The extension interface's first version is v1, with a semantic version proposed within it.** ADR 0012
fixes v1 as the first version, so the starting-version question is settled. This document proposes
`MAJOR.MINOR.PATCH` semantics for it, subject to E3: a host accepts an extension whose declared major is the
host's supported major and whose declared version is not newer than the interface the host provides. Patch and
additive minor differences are compatible; a major difference is not. E3 still decides the exact scheme and
any stricter rule within v1; this document does not fix the accepted range or deprecation policy.

**P42 — Additive changes are compatible.** Adding an optional extension point, an optional field, an optional
host service, or a new event type that a consuming extension may ignore is a minor change. An extension built
against an earlier minor must still work when it does not use the addition.

**P43 — Removing, renaming, or changing semantics is incompatible.** Removing or renaming an extension point,
service, field, or hook; changing a signature or required input; changing lifecycle ordering or error
behaviour; making an optional input required; or changing what a value means is a major change. A major change
may require a rebuild and an extension update; it never silently reinterprets an old extension.

**P44 — Deprecation has a stated window.** A removed surface is deprecated for a stated window before removal,
with the replacement named. The exact window and whether the first release promises one are E3's; no number is
fixed here.

**P45 — There is no runtime negotiation.** Compatibility is decided by the build and verified by the deployment
check. The host does not try an older API, fall back to a different extension point, or interpret a newer
manifest. An incompatible extension is refused, not adapted.

### Deployment and skew

**P46 — The deployment check verifies the composed artifact against the compatibility rules, not exact schema
identity.** It checks the artifact's recorded host version, extension interface version, extension identifiers,
and generated-output provenance against the host's supported interface (`P12`; `06` P4), and it checks that the
artifact is internally consistent: the committed generated output is the output produced from the schema the
artifact records (the generator and record form are `05` D1 and S4's). It compares the recorded contract version
with the backend's active `/api/v1` contract version; an artifact built against the same contract version is
served when the backend's schema has since changed additively, because that is the confirmed `/api/v1` rule
(ADR 0012; `05`, "Versioning and compatibility"). An exact schema identifier difference between the artifact's
record and the running backend's current schema is therefore not by itself a refusal. A genuine incompatibility —
an unsupported interface version, a different contract version, or an artifact whose recorded schema contradicts
its own generated output — is `ExtensionInterfaceIncompatible`, `ContractVersionMismatch` (where area 5 owns
it), or `ExtensionSchemaMismatch`, not a warning that leaves the deployment looking healthy. The schema
identifier's form stays `05` S4's, and the upgrade order stays `06` P48's.

**P47 — An extension does not widen frontend/backend compatibility.** The frontend and backend remain separately
deployable, and the compatibility rule is the confirmed `/api/v1` additive rule (ADR 0012) plus `05` S1 and S4's
remaining mechanics. An extension is part of the frontend build; it inherits the frontend's schema record and
cannot be used to bypass the generated-output drift check or the interface-version check, and it does not make a
non-additive backend change or a different contract version acceptable.

**P48 — The compatibility promise is source-level, not binary.** No ABI, bundle-hash, or runtime module
identity is promised across host versions. A new host version may require a rebuild and an extension update.
The build must say which interface version it targets, and the operator must rebuild rather than copy an old
bundle forward.

## Interactions with other areas

| Area | Confirmed or proposed interaction | What remains open |
| --- | --- | --- |
| Authentication and sessions | An extension acts as the signed-in account; it cannot read the `HttpOnly` cookie or relax `Secure`/`HttpOnly`, uses the host client for the confirmed synchronizer-token CSRF defence, and inherits the session-cookie handshake with 30-second revalidation. A revoked or ended session's connections close without waiting for revalidation, while a lost resource authorization filters only that resource (ADR 0010; ADR 0014). A signed-in known-password change is a confirmed account operation that revokes every other session of the account while keeping the current one, not an extension surface (ADR 0003 to ADR 0006; ADR 0012; ADR 0013; ADR 0014; ADR 0015; `05` P19). | `02` A1 (token mechanics, literal cookie name and expiry), A15 (password-change operation, confirmation, and audit), A18 (audit storage, retention, readers, and field set; the write-with-the-action coupling is fixed by ADR 0015), A20 to A23 (digest, revocation, closure reporting, origin, revalidation enforcement, and the expiry-only case). |
| CSP and browser headers | A strict CSP is the proposed default; extensions may not require `unsafe-inline`, `unsafe-eval`, or remote script silently. CSP is not a sandbox (P30, P31). | E5; no CSP is confirmed; `06` O3; `02` A1. |
| API types | Extensions use the generated types and the host request client/service under the confirmed `/api/v1` additive contract; the generated output is committed and CI-checked; no hand-written duplicate request/response types; no added operations or event types (P36 to P38; ADR 0012). The generator, its version, and its command are the implementer's choice within those constraints (`05` D1; ADR 0014). | `05` S1 (deprecation and retirement), S2 (error envelope), S4 (output location and schema-version-or-hash record), S5 (WebSocket schema); `05` S6 and `06` O3 for the remaining proxy and origin settings. The single-origin deployment is confirmed (ADR 0012). |
| Markdown and content | Message bodies stay source text in this document's proposal (the stored form is `04` M6's; ADR 0012 leaves source text the candidate without adopting `04` P14); extensions use the host renderer; the subset is limited to ordinary formatting, lists, blockquotes, code, and links; raw HTML is escaped and displayed as text; only `http`, `https`, and `mailto` links are navigable; disallowed links are inert; images do not load; the renderer is a maintained sanitizer or allowlist renderer selected and pinned by the implementer; no extra rendered copy (ADR 0011; ADR 0012; ADR 0015; P32 to P34). | `01` Q14 and `04` M6 (exact accepted syntax, disallowed-link and image-syntax display, code highlighting, stored form, rendering location, length limits); the renderer's selection and pinning is delegated (ADR 0015). |
| Privacy and deletion | An extension can see what the user can see; it must not create durable copies; deletion does not reach an independently saved copy (P35). | E7; `01` Q16; ADR 0002; `04` M4. |
| Roles and permissions | No client-side permission or role contribution; backend checks current state; extension capabilities are declarative only (P25, P26). | `03` R1 to R3. |
| Packaging and operations | Extension is a frontend build input; artifact records provenance; no secrets in the build; the supported deployment is single-origin behind a TLS proxy (ADR 0012; P6 to P13). | `06` O1 (package names and contents), O2 (configuration surface), O3 (proxy product, certificates, timeouts, loopback, CSP, health checks). |
| Federation | Identifiers are opaque; the extension API must not assume a local numeric instance or add discovery or cross-instance calls. No federation is implemented (ADR 0001; `05` P3). | `01` Q4 (identifier format); area 8 (protocol, discovery, trust). |

## Risks and requirements

These are risks the confirmed model cannot close. Each states the confirmed requirement, why it is not
satisfied, and what an approved answer must provide. None is a guarantee.

### Risk 1 — Trusted extension code can compromise every user who loads it

- **Confirmed:** extensions are trusted build-time code and the runtime loads no untrusted code (ADR 0001).
- **Not satisfied:** no sandbox, permission enforcement, signature, or review process is approved. An
  extension can read and exfiltrate anything the signed-in user can see, including direct messages, and can
  perform any action the user may perform.
- **Requirements any approved control must meet:**
  - It is honest that the extension is trusted code, not sandboxed, and that the operator accepts the data
    exposure.
  - It does not claim a capability system protects against a malicious extension unless it is actually
    enforced outside the page.
  - It records enough provenance for an operator to know what was built in, without presenting provenance as
    a safety proof.
  - It says how a compromised extension is removed: rebuild without it and deploy.
- **Owner:** E5, with E1 and E4.

### Risk 2 — CSP can be weakened by an extension build

- **Confirmed:** no CSP is specified; `HttpOnly`, `Secure`, and the synchronizer-token CSRF defence are
  confirmed and must not be relaxed (ADR 0003 to ADR 0005; ADR 0012).
- **Not satisfied:** no policy forbids `unsafe-inline`, `unsafe-eval`, remote script, or an extension-supplied
  relaxation. A build that adds inline script can undo a future CSP and weaken injection defences for message
  content.
- **Requirements:**
  - The default artifact and build target a CSP without inline/eval/remote script.
  - A relaxation is explicit, reported, and operator-approved; it is never a silent build side effect.
  - The documentation states that CSP does not isolate trusted extension code (P31).
  - The chosen CSP is reconciled with the confirmed synchronizer-token CSRF defence (remaining mechanics are
    `02` A1's) and the confirmed single-origin TLS deployment (ADR 0012; `06` O3 for proxy details).
- **Owner:** E5, with `02` A1 and `06` O3.

### Risk 3 — Supply chain and dependency trust

- **Confirmed:** the runtime loads no untrusted third-party code; the operator adds trusted code at build time
  (ADR 0001).
- **Not satisfied:** an extension's transitive dependencies are also bundled and trusted. No lockfile,
  provenance, signature, review, or registry policy is approved.
- **Requirements:**
  - The build resolves from a lockfile or a controlled cache and records what it resolved.
  - The documentation makes clear that trusting an extension means trusting its dependency tree.
  - No build-time secret or deployment credential is exposed to extension code (`06` P7).
- **Owner:** E1, E4, E5.

### Risk 4 — A client-side permission illusion

- **Confirmed:** the backend decides authorization; a frontend control is not an authorization decision
  (`03`, "Current state and denial").
- **Not satisfied:** an extension can draw an administrator control, hide a warning, or present a "success"
  state without the backend agreeing. A user may believe the extension's display rather than the server's
  answer.
- **Requirements:**
  - Extensions use the backend response as the outcome and surface a refusal rather than swallowing it.
  - No extension point or API call implies a permission the backend has not granted.
  - Tests cover an extension offering an unauthorized action and the backend refusing it with no state change.
- **Owner:** E5, E6.

### Risk 5 — Deletion and retention outside Concord-controlled storage

- **Confirmed:** deleting a message removes it from the active store; deleted content may remain only in
  Concord-controlled backups until expiry; restored data reapplies deletions, and a restore completes its
  pre-exposure steps before exposing anything (ADR 0002; ADR 0010; ADR 0015).
- **Not satisfied:** an extension can copy message content into browser storage, a log, or a remote service.
  That copy is outside the host's storage and outside the confirmed deletion rule; no mechanism can retract it.
- **Requirements:**
  - The host storage service, if one is exposed, names its retention and deletion behaviour and is cleared on
    sign-out or account change as E7 decides.
  - The documentation states that extension-created copies are an independently saved copy the operator
    accepts, not a sanctioned retention period.
  - No extension point receives previous versions or direct-message content beyond what the current account
    may already see.
- **Owner:** E7, with `01` Q16 and ADR 0002.

### Risk 6 — Compatibility drift and rebuild burden

- **Confirmed:** the extension interface is versioned with v1 as its first version; backend extensibility is
  source-level only; frontend and backend may be built apart (ADR 0001; ADR 0012; `05`).
- **Not satisfied:** the manifest's fields and format, a compatibility scheme within v1, a deprecation
  window, and the check points are not approved.
- **Requirements:**
  - The interface version is declared, checked at build, and verified at deployment.
  - An incompatible extension is refused with a named error, not silently skipped.
  - The operator documentation states that an extension must be rebuilt with the frontend it runs in.
- **Owner:** E2, E3, E4.

### Risk 7 — Availability and performance

- **Confirmed:** the first release runs one backend process and expects about 500 users, not necessarily
  concurrent (ADR 0001).
- **Not satisfied:** an extension can block rendering, leak memory, or add network load; no budget or
  containment is approved.
- **Requirements:**
  - The host wraps extension points in error boundaries where possible and reports failures for diagnosis.
  - The operator documentation states that an extension can degrade the page and that removal requires a
    rebuild.
  - No test claims a malicious extension is contained (P18).
- **Owner:** E9, E4.

### Risk 8 — No CSP owner, and a catalogue beyond the confirmed v1 floor

- **Confirmed:** ADR 0012 confirms a formal frontend extension API v1; ADR 0014 fixes v1's minimum as a
  versioned manifest and at least one documented navigation contribution point. No CSP and no further
  extension point are approved.
- **Not satisfied:** the manifest's fields and format, the navigation point's contract, and the rest of the
  catalogue are undecided, and the deployment's content policy is undecided, so a complete extension mechanism
  cannot be finished.
- **Requirements:**
  - E2 settles the manifest's fields and format and E6 the navigation point's contract before that point is
    exposed; any further point waits for E6; E5 settles the content policy with area 2 and area 6.
  - The specification does not claim a CSP or an extension point beyond the ADR 0014 floor that no accepted
    decision names.
- **Owner:** E2, E5, E6; `02` A1; `06` O3.

## Configuration

This document names no configuration key. Every property it would own depends on a policy or detail the records
leave open, and `06` P12 forbids naming a key before its policy exists. The configuration surface's format,
namespace, and precedence are `06` O2's; package names and package contents are `06` O1's; the generated-type
output location and schema-version-or-hash record are `05` S4's, while the generator, its version, and its
command are the implementer's choice (`05` D1; ADR 0014). The confirmed v1 minimum — a versioned manifest and
one navigation contribution point — needs no configuration key named by this document.

| Property | Policy owner | Top-level key | Default when missing | Status |
| --- | --- | --- | --- | --- |
| Extension build inputs and order | E1, E4 | not named | none; no extensions | open |
| Extension interface version supported by the host | E3; ADR 0012 | not named | v1; accepted range within v1 open | partly confirmed (v1); range open |
| Extension package contents and distribution form | E1, `06` O1 | not named | none | open |
| Whether a build-time enable flag exists | E4 | not named | absent; compiled code only | open |
| CSP and permitted script sources | E5, `02` A1, `06` O3 | not named | no policy selected | open |
| Extension storage namespace and retention | E7 | not named | no host storage service | open |
| Build cache and offline resolution | E4, `06` O1 | not named | none | open |

Two consequences are requirements rather than proposals:

- A missing compatibility or build-input value never means "accept any extension" or "load from the network".
- A present but invalid value is reported and the build or deployment fails closed; it does not silently
  omit an extension and present a complete-looking page.

## Errors

These are build, deployment, or diagnostic identifiers. They are not HTTP status codes and not API error
envelopes; area 5 owns transport (`05` S2). None is confirmed.

| Error | Raised when | Status |
| --- | --- | --- |
| `ExtensionManifestInvalid` | The manifest is missing, unparseable, or lacks a required declaration | proposed (`P8`, `P40`; a versioned manifest and its interface-version declaration are confirmed by ADR 0014, while the format and fields are E2's) |
| `ExtensionInterfaceIncompatible` | The extension targets an interface major or version the host does not support | proposed (`P41`, `P46`; v1 first version is confirmed by ADR 0012, while the accepted range within v1 is E3's) |
| `ExtensionEntryPointMissing` | A declared extension point or entry module cannot be resolved | proposed (`P8`, `P22`) |
| `ExtensionDuplicate` | Two extensions declare the same identifier or a duplicate point registration | proposed (`P8`) |
| `ExtensionPointUnknown` | An extension names a point the host does not expose | proposed (`P8`, `P22`; catalogue is E6's) |
| `ExtensionBuildFailed` | Type-checking, bundling, or a build-time rule fails | proposed (`P8`) |
| `ExtensionSchemaMismatch` | The committed generated output an artifact ships contradicts the schema record or provenance the same artifact carries; a difference from the live backend schema alone is not this error | proposed (`P46`; `05` S1, S4; the committed output and CI drift check are confirmed by ADR 0012, the record form is S4's; additive backend changes do not raise it) |
| `ExtensionArtifactMissing` | The deployment artifact lacks a recorded extension or provenance entry it claims | proposed (`P12`, `P46`) |
| `ExtensionRuntimeFailure` | An extension point throws at runtime and the host reports it | proposed diagnostic (`P18`; not a security outcome) |

A build refusal produces no deployable artifact. A deployment refusal leaves the previous artifact in place
and reports the mismatch. No error message contains a secret, a session value, a password hash, a digest, or a
message body.

## Additional dependencies

None. The repository has no dependency manifest, and this document selects no build tool, package manager,
bundler, extension loader, CSP library, Markdown parser, sanitizer, or test framework. Vue is confirmed by ADR
0001 and `AGENTS.md`; its use here is not a new dependency. When E1 to E9 choose a tool or package, that change
must record each dependency with an exact version here and add the matching pin once the project has
manifests. A delegated engineering choice ADR 0014 permits in another area — the generator (`05` D1), the cursor
encoding (`05` D2), the migration tool (`06` D2), or the counter serialization (`04` D1) — is recorded with the
implementation's pinned dependencies by that area's implementation, not here. The Markdown renderer ADR 0015
delegates is the same kind of choice: it is selected and pinned when rendering is implemented, with that version
recorded there, and no renderer is named here. No pin, lockfile, command, or suite result is claimed by this
document.

## Dependencies on other documents and open questions

| Document | What this document uses | What stays there |
| --- | --- | --- |
| ADR 0001 | Vue frontend as an npm package, separate artifacts, build-time trusted extensibility, no runtime plugins, OpenAPI-derived types, deferred federation; the versioned interface is now the frontend's v1 (ADR 0012) | Extension points beyond the v1 floor, public API and manifest fields, compatibility within v1, distribution, package names, repository layout |
| ADR 0002 | Message edit/delete/history, deletion and backup retention, private-channel and direct-message audiences | Retention keys and boundary, backup configuration, ledger |
| ADR 0003 to ADR 0006 | Session cookie, `HttpOnly`/`Secure`, CSRF without cookie readability, no credential in URL, handshake authentication and origin checks | The remaining token, cookie-name, digest, revocation, origin, and revalidation mechanics (A1, A20 to A23); A16 is resolved by ADR 0012; ADR 0014 fixes prompt connection closure on revocation while a lost resource authorization filters only that resource, leaving the close code, propagation, and expiry-only case open |
| ADR 0007 to ADR 0009 | Administrator status, two-position ladder, instance administrators, recovery | Role permissions and management, appointment, recovery mechanism, non-member counting |
| ADR 0011 | The safe-rendering boundary — no raw HTML interpreted as markup, restricted link schemes, maintained sanitizer or allowlist renderer — applying to every rendered body including direct messages and previous versions; ADR 0012 fixes raw HTML escaped as text, only `http`/`https`/`mailto` links navigable, and no remote images; the administrator-access audit context an extension must not undermine, with durable records fixed by ADR 0014 and their write-with-the-action coupling by ADR 0015 | Exact accepted syntax within the subset, disallowed-link and image-syntax display, code highlighting, rendering location, stored form, length limits (`01` Q14; `04` M6), with the renderer's selection and pinning the implementer's delegated choice (ADR 0015); audit storage, retention, readers, field set, and refused attempts (`02` A18); notice placement and wording (`03` R6) |
| ADR 0012 | Frontend extension API v1; source-level-only backend extensibility; `/api/v1` with additive changes; committed generated TypeScript and a CI drift check; the single-origin TLS reverse-proxy deployment; restricted Markdown with escaped raw HTML, `http`/`https`/`mailto` links, and no remote images; session lifetime, cookie attributes, synchronizer-token CSRF, session-cookie handshake, no ticket, and 30-second revalidation | Extension points beyond the v1 floor, manifest fields, compatibility within v1, build and distribution (E1 to E6); generator output location and schema-version-or-hash record (`05` S4, with the generator, its version, and its command the implementer's choice, `05` D1; ADR 0014); proxy product and configuration, certificates, timeouts, loopback, CSP, health checks (`06` O3, `05` S6); remaining cookie and CSRF mechanics (A1); revalidation enforcement and the closure's reporting (A23) |
| ADR 0013 | A signed-in account may change a known password in v1; no self-service reset or recovery and no administrator credential reset are added | The password-change operation, confirmation, audit, validation, and errors (`02` A15); the session effect is fixed by ADR 0015 (every other session revoked, the current one kept, and each revoked connection closed immediately per ADR 0014); it is an account operation, not an extension surface |
| ADR 0014 | Frontend extension v1's minimum shape — a versioned manifest and at least one documented navigation contribution point; trusted build-time extensibility, the source-level-only backend boundary, and the rendering policy unchanged; prompt closure of a revoked or ended session's WebSocket while a lost resource authorization filters only its resource; durable audit records; delegated engineering choices within approved constraints | The manifest's fields and format and the navigation point's contract (E2, E6); further points and the catalogue (E6); compatibility, build and verification, CSP, and distribution (E1, E3, E4, E5); the closure's close code, propagation mechanism, and expiry-only case (`02` A23); audit storage, retention, readers, field set, and refused attempts (`02` A18; `06` O7); no extension question is delegated, so E1 to E9 stay the user's |
| ADR 0015 | The restricted Markdown subset (formatting, lists, blockquotes, code, and links) with the safety properties unchanged, and the renderer selected and pinned by the implementer within that policy; an audited action's record written with the action, the action failing if it cannot be written; a known-password change revoking every other session while the current one stays; an instance administrator ending a session but never resetting a password; the restore pre-exposure steps | Exact accepted Markdown syntax, disallowed-link and image display, highlighting, length limits, rendering location, and stored form (`01` Q14; `04` M6); audit storage, retention, readers, field set, and refused attempts (`02` A18; `06` O7); the password-change operation and audit (`02` A15); the interface and audit of administrator session ending; the restore mechanism, evidence, authority, and the credential-changed-after-backup case |
| `01-product-domain.md` | Message content, Markdown, deletion, DM and privacy decisions, Q14, Q16 | Exact accepted Markdown syntax, disallowed-link and image-syntax display, rendering location, stored form, length limits, retention configuration; the renderer's selection and pinning is the implementer's delegated choice (ADR 0015) |
| `02-authentication-and-sessions.md` | Cookie, CSRF, handshake, origin, rate-limit and audit context | A1, A15, A18 (durability is confirmed by ADR 0014 and the write-with-the-action coupling by ADR 0015; storage, retention, readers, field set, and refused attempts are open), A20 to A23 |
| `03-roles-and-permissions.md` | Backend authority, current-state checks, no client-side authorization, R1 to R3 | Whether a backend build-time extension may add permissions or roles (R1); this document defines no such frontend mechanism |
| `04-messaging-and-realtime.md` | Source-text storage, the ADR 0011/ADR 0012/ADR 0015 fixed rendering policy and subset, event and deletion boundaries, M6 | Markdown mechanics beyond the fixed policy and subset — exact syntax, disallowed-link and image-syntax display, code highlighting, rendering location, stored form, length limits — with the renderer delegated (ADR 0015), plus the event payload and delivery guarantees |
| `05-api-surface-and-generated-types.md` | Generated client and types, no client authority, `/api/v1` additive compatibility, committed output with a CI drift check, opaque identifiers, S1 to S6; the generator, its version, and its command are the implementer's choice (`05` D1; ADR 0014) | Deprecation and retirement, error envelope, output location, schema-version-or-hash record, WebSocket versioning and schema, remaining origin/proxy settings |
| `06-packaging-deployment-and-operations.md` | Build-time extension input, frontend contents, provenance, no secrets in build, single-origin TLS deployment, no configuration key before policy | O1, O2, O3, O4; package names and contents; remaining proxy, TLS, CSP, and host configuration |
| Area 8 | Opaque, instance-aware identifiers to avoid a single-instance assumption | Federation protocol, discovery, cross-instance trust |

Area 7 cannot be completed without E1 to E9, and it inherits the dependencies named above: the remaining `02`
A1 and A20 to A23 mechanics (A16 is resolved by ADR 0012; the prompt closure on revocation is fixed by ADR
0014, leaving its close code, propagation, and the expiry-only case open), the remaining `05` S1, S2, S4, and
S5 contract mechanics (`/api/v1`, additive changes, committed output, and the CI drift check are confirmed by
ADR 0012; the generator, its version, and its command are `05` D1's delegated choice under ADR 0014), the
remaining `01` Q14 and `04` M6 Markdown choices (the fixed escaping, scheme-list, inert-disallowed-link,
no-remote-image, and maintained-renderer policy, and the restricted subset, are confirmed by ADR 0011, ADR 0012,
and ADR 0015; the renderer's selection and pinning are the implementer's delegated choice), the `02` A15
password-change operation (ADR 0013 confirms the change itself, while ADR 0014 and ADR 0015 fix the
other-session revocation and connection closure), the `02` A18 audit settings beside the durability ADR 0014
fixes and the write-with-the-action coupling ADR 0015 fixes, and the remaining `06` O1 to O3 package,
configuration, proxy, and CSP-adjacent hosting settings (the single-origin TLS shape is confirmed by ADR
0012). It can be reviewed and its boundary accepted before those answers; an
implementation of the affected extension path is blocked until they are settled. The v1 floor itself is not
blocked on those answers, only on its own open contracts: E2 for the manifest's fields and format and E6 for
the navigation point's contract.

## Testing

All tests run without external network access, without wall-clock sleeps, and without dependence on test
order. Build tests run in a temporary directory outside the repository with dependency resolution limited to a
pre-populated cache or a local stub registry, and never publish. Browser-facing tests use an in-process local
server and a headless browser against a test-only fixture, not a public site; no test writes to a real user's
data or configuration directory, calls npm or PyPI, or starts a broker. Extension code used in tests is a
test-only fixture, clearly marked and not packaged, not a real third-party extension. Each case is marked
**determinable** (writable once the described behaviour is accepted) or **blocked by** the question it
depends on.

1. **T1 — A compatible extension composes at build time.** Given a host and a test extension declaring a
   supported interface version in its manifest, when the frontend is built in a temporary directory, then the
   extension's entry is present in the artifact, the artifact records the extension identifier, version,
   interface version, and the schema version or hash that `05` S4 settles, and no network request is made at
   runtime to obtain the extension. *Blocked by E1, E2, and E4 for the build mechanism and the manifest's
   fields and format;* the manifest and its interface-version declaration are confirmed (ADR 0014), and the
   record requirement is P12.
2. **T2 — An incompatible interface major is refused.** Given a host supporting interface major `M` and a
   test extension declaring major `M + 1` (or a version newer than the host provides), when the build runs,
   then it fails with `ExtensionInterfaceIncompatible`, no deployable artifact is produced, and the message
   names both versions. *Blocked by E3 for the scheme;* the refusal is P8 and P41.
3. **T3 — An additive minor change does not break an older extension.** Given an extension built against
   interface minor `m`, when the host adds an optional point, field, or service in minor `m + 1` and the
   extension does not use it, then the extension still builds and the artifact records the host's supported
   interface. *Blocked by E3 for additive compatibility;* P42.
4. **T4 — A removed or renamed surface is a major change.** Given an extension that uses an extension point
   or service removed in the host's next interface version, when it is built against the new host without an
   update, then the build fails with a named incompatibility (or a type error plus the compatibility check),
   and no artifact silently drops the extension. *Blocked by E3;* P43.
5. **T5 — Duplicate and malformed extensions are rejected.** Given two extensions with the same identifier,
   an extension with no entry module, and an extension whose manifest omits the interface version, when each
   is built, then each fails with `ExtensionDuplicate`, `ExtensionEntryPointMissing`, or
   `ExtensionManifestInvalid` respectively, and none produces a partial artifact. *Blocked by E2 for the
   manifest's fields and format;* the manifest and the interface-version declaration are confirmed (ADR 0014),
   and the refusal is P8.
6. **T6 — A prebuilt-only package states whether it can be extended.** Given the published frontend artifact,
   when its contents are inspected, then either it carries the source/build scaffold the documented extension
   path needs, or its documentation states that extending it requires building from the repository; an
   operator following the documented path never reaches a package with no way to add code. *Blocked by E1 and
   `06` O1;* P10.
7. **T7 — Adding or removing an extension is a rebuild, not a runtime install.** Given a built artifact, when
   an extension is added to the build inputs and the frontend is rebuilt, then the new artifact contains it;
   when it is removed and rebuilt, the old artifact is unchanged and the new one does not contain its entry.
   No supported in-product or remote install path exists. *Blocked by E1 and E4;* P14.
8. **T8 — The built artifact contains no remote code loader.** Given the production artifact and the host
   application, when it starts with network access disabled, then it renders and extension points run without
   fetching a script, module, manifest, or plugin from a URL; an injected remote script tag from a test
   extension is reported by the build check if the toolchain can detect it. *Determinable for the artifact
   inspection;* P6, P9. *Blocked by E5 only for the CSP rule.*
9. **T9 — The build and artifacts contain no secret.** Given a test extension and the host build, when the
   artifact, source maps, build logs, and package metadata are scanned, then they contain no database
   credential, bootstrap credential, session value, handshake ticket, deployment origin list, or secret
   fixture marked as production. *Determinable* (`06` P7; P13).
10. **T10 — A genuinely incompatible deployment is refused before exposure.** Given a frontend artifact whose
    recorded contract version is not the backend's active contract version, an artifact whose recorded schema or
    provenance contradicts the generated output it ships, and separately an artifact targeting an unsupported
    interface version, when the deployment check runs, then each is refused with `ContractVersionMismatch`,
    `ExtensionSchemaMismatch`, or `ExtensionInterfaceIncompatible`, the previous artifact stays in place, and
    the page is not presented as healthy. *Blocked by `05` S1 for the contract-version error and `05` S4 for
    the schema record's form;* the refusal is P46. The test does not treat a schema identifier difference alone
    as a refusal; T29 asserts the accepted additive skew.
11. **T11 — An extension cannot exceed the account's backend authority.** Given a test extension that offers a
    member-removal control to a non-administrator (or another unauthorized action), when the control is
    activated and the request reaches the backend, then the backend refuses it, no state changes, and the
    extension displays the refusal rather than a success. *Determinable* (ADR 0002; `03`; P3 to P5).
12. **T12 — The session cookie stays unreadable to extension code.** Given a signed-in browser session, when a
    test extension reads `document.cookie` and the page's storage, then the session cookie's value is absent,
    and a state-changing request made through the host client still carries the confirmed synchronizer token.
    *Determinable for the unreadability and the token's presence;* the `HttpOnly`/`Secure`/`__Host-`/
    `SameSite=Lax` cookie shape and the synchronizer-token defence are confirmed by ADR 0004 and ADR 0012, and
    the literal cookie name and token mechanics remain A1's.
13. **T13 — The CSRF defence is not bypassed by an extension.** Given a state-changing request from an
    extension without the confirmed synchronizer token, when it is sent, then it is refused and no state
    changes; with the host client's token it succeeds. The session cookie remains `HttpOnly` throughout.
    *Determinable for the refusal;* the token's transport and validation mechanics remain A1's (ADR 0012;
    P27).
14. **T14 — The default artifact does not require a weakened CSP.** Given the host and a test extension that
    uses only public points, when the artifact is built and its generated entry points are inspected, then it
    contains no inline/eval/remote script requirement; an extension that declares a need for `unsafe-inline`
    or `unsafe-eval` is reported by the build and not silently accepted. *Blocked by E5 for the build rule;*
    P30. The actual CSP response header is E5's and is not asserted here.
15. **T15 — Message content is not rendered as raw HTML by an extension.** Given a message containing raw
    HTML and a script-like payload, when it is displayed through the host renderer and through a test
    extension point, then the raw HTML is escaped and displayed as text, never becomes executable markup, and
    no executable markup is produced. *Determinable* (ADR 0011; ADR 0012); the exact accepted syntax within the
    subset and how a disallowed link or image is displayed remain `01` Q14 and `04` M6's (the subset itself is
    fixed by ADR 0015), and E6 blocks only a renderer extension point.
16. **T16 — A frontend extension cannot add a backend operation or event type.** Given the backend's OpenAPI
    schema and the extension's built output, when both are inspected, then the extension has added no operation,
    path, event type, frame, role, permission, or error identifier to the backend contract. *Determinable;*
    P3, P37, and the "No backend extension API" section.
17. **T17 — An extension uses the generated types, not a duplicate interface.** Given the extension source,
    when it is searched for a hand-written interface that restates an operation's request or response shape,
    then the only wire definitions come from the host's generated output; a duplicate is a defect. *Determinable*
    (`05` P17; P36).
18. **T18 — Drift between the build's schema and the committed generated output fails the build.** The generated
    output is committed and checked for drift in CI (ADR 0012). Given the build's schema artifact with a new hash
    and committed generated output still carrying the old hash, when the extension build runs, then it fails
    with `ExtensionSchemaMismatch` naming both, and after regeneration it passes. The check compares committed
    output with the schema of the same build; it does not compare an already-built artifact with a later backend
    schema, which additive changes within `/api/v1` keep compatible (T29). *Blocked by `05` S4 for the output
    location and whether the record is a version or a hash;* the generator, its version, and its command are
    `05` D1's delegated choice (ADR 0014), and the refusal is P46.
19. **T19 — The host records and checks extension provenance.** Given two artifacts built with different
    extension sets or versions, when the deployment check reads each, then it reports the recorded extension
    identifiers and versions and refuses an artifact whose record is missing or does not match what it claims.
    *Blocked by E1 and E4;* P12, P17, `ExtensionArtifactMissing`.
20. **T20 — An extension point failure is reported without claiming containment.** Given a test extension
    point that throws, when the page renders, then the failure is reported or an error boundary is shown and
    the rest of the page is not silently presented as a complete success; a second test extension that blocks
    the event loop or mutates the DOM outside the point is not claimed to be contained. *Determinable for the
    reporting;* P18.
21. **T21 — Extension identifiers remain opaque.** Given a test extension receiving a server, channel,
    message, conversation, and account identifier from a public host service, when it passes them back through
    the API client, then it does not parse, construct, or infer an instance from them; the fixture treats each
    as an opaque string. *Determinable for the host API's shape;* `05` P3. The identifier wire format is `01`
    Q4's.
22. **T22 — An extension is removed by rebuilding, not by a runtime switch.** Given a deployed artifact with
    an extension, when the operator removes it from the build inputs and redeploys, then the new artifact has
    no code or provenance entry for it; no runtime disable path is required. *Determinable;* P14.
23. **T23 — A disallowed link scheme never becomes navigable, and images do not load.** Given a message
    containing links with schemes outside `http`, `https`, and `mailto`, one with an approved scheme, and image
    syntax pointing at a remote URL, when it is displayed through the host renderer and through a test extension
    point, then the disallowed-scheme link is inert text with no navigable target, the approved link is
    navigable, and rendering makes no request for the remote image. *Determinable for the inert-link and
    no-remote-request outcomes* (ADR 0011; ADR 0012; ADR 0015); the exact display of disallowed link and image
    syntax remains `04` M6's.
24. **T24 — Direct messages and previous versions follow the same safe-rendering policy.** Given a direct
    message and a previous message version containing raw HTML and a disallowed-scheme link, when each is
    displayed through the host renderer and through a test extension point that is allowed to receive that
    content, then neither produces executable markup or a navigable disallowed link. *Determinable for the
    escaped-raw-HTML and restricted-link outcomes* (ADR 0011; ADR 0012); `04` M6 and `01` Q14 for the exact
    syntax and display (the subset is fixed by ADR 0015), and E6/E7 for which points may receive that content.
25. **T25 — An extension uses the one-origin `/api/v1` contract.** Given a built artifact in the supported
    single-origin deployment, when a test extension uses the host request client or opens the host WebSocket
    connection, then the request is same-origin under `/api/v1` and no CORS or split-origin configuration is
    required. *Determinable* (ADR 0012; P36, P47); `05` S6 and `06` O3 cover the proxy product and the remaining
    origin settings.
26. **T26 — v1 exposes its confirmed minimum: a versioned manifest and a navigation contribution point.**
    Given a host implementing the v1 floor, when a test extension ships a manifest declaring the interface
    version and contributes an entry through the documented navigation point, then the build accepts it, the
    entry appears in the application's navigation, and the documentation names the point and the interface
    version it belongs to. The test asserts only the floor: it does not assert manifest field names, the
    entry's label, icon, placement, ordering, or destination, or any other contract E2 and E6 have not settled.
    *Determinable for the floor* (ADR 0014); the manifest's fields and format are E2's and the point's contract
    is E6's. *Blocked by E2 and E6 for those details.*
27. **T27 — A navigation contribution adds no route, permission, or operation.** Given the built artifact and
    the backend contract with a test extension contributing an entry through the v1 navigation point, when both
    are inspected and the request the entry triggers is made, then the contribution has added no backend
    operation, path, permission, role, or event type, and the request is authorized as the signed-in account
    (ADR 0014; P3, P4, P24, P37). *Determinable* for the contract and authority outcomes; the navigation
    point's contract itself is E6's.
28. **T28 — A revoked session closes its WebSocket while a lost resource authorization filters only that
    resource.** Given an extension using the host's authenticated WebSocket connection, when the session is
    revoked or ended, then the connection closes without waiting for the next revalidation or a delivery; when
    instead the account loses access to one server, then delivery stops for that server's events while
    unrelated streams, including direct messages, continue on the same connection. *Determinable* for the two
    outcomes (ADR 0010; ADR 0014); the close code, the propagation mechanism, and the expiry-only case remain
    `02` A23's, and the extension has no separate connection of its own (P29).
29. **T29 — An older frontend keeps working against an additively upgraded backend.** Given a frontend artifact
    whose generated client was produced from backend schema A, and a backend that has since made only additive
    changes within the same `/api/v1` contract version, serving schema B, when the artifact is deployed and
    exercises the operations and fields it was generated from, then the deployment check does not refuse it for
    the schema identifier difference, the requests succeed, and the artifact still passes its own
    generated-output drift check. *Determinable for the compatibility outcome* (ADR 0012; `05`, "Versioning and
    compatibility"); the schema record's form is `05` S4's. The test asserts additive compatibility only; it
    does not assert behaviour against a backend that removed, renamed, or changed the meaning of a field, which
    is not additive.

## Acceptance criteria

- [ ] The document states that frontend extension code is trusted, build-time, and unsandboxed, and that no
  security isolation or capability enforcement is claimed.
- [ ] The frontend extension path is build-time only: no runtime plugin loading, remote script, registry
  install, or in-product extension installer is introduced.
- [ ] The extension interface is versioned; its first version is v1 (ADR 0012), and v1's minimum is stated as
  confirmed: a versioned manifest declaring the interface version, and at least one documented navigation
  contribution point (ADR 0014). An extension declares the interface version and API schema it was built
  against, and an extension whose interface version or contract version is incompatible is refused before it is
  served; a schema identifier difference alone, within the same contract version, is not a refusal (ADR 0012).
- [ ] Backend extensibility is source-level only: no formal backend plugin API, hook registry, manifest,
  dynamic loader, contributed route, permission, role, event type, or stable internal module API is implied
  (ADR 0012).
- [ ] The build records extension identifiers, versions, interface version, and the API schema version or hash
  `05` S4 provides, and the deployment check reports a missing record or one that contradicts the artifact's own
  generated output. It compares the recorded contract version with the backend's active `/api/v1` contract
  version; it does not require exact schema identity with the backend, so an older frontend is served against an
  additively upgraded backend (ADR 0012; T10, T18, T29).
- [ ] The API contract is `/api/v1` with one active version and additive changes; generated TypeScript is
  committed and CI checks for drift; an extension adds no operation or event type (ADR 0012).
- [ ] The supported deployment is single-origin behind a TLS reverse proxy with one explicit approved origin;
  no split-origin or CORS path is claimed (ADR 0012).
- [ ] A frontend extension has no separate identity, cannot add a backend operation, WebSocket event, role,
  permission, migration, or server-side hook, and cannot make the backend accept a client-supplied authority
  field.
- [ ] Client-side controls are described as affordances only; backend refusals are surfaced, not masked.
- [ ] The session cookie shape (`Secure`, `HttpOnly`, host-only `__Host-`, `SameSite=Lax`, `Path=/`, no
  `Domain`), the page-issued synchronizer-token CSRF defence, the session-cookie handshake with no ticket and
  30-second revalidation, the origin check, and the no-URL-credential rule are not relaxed or bypassed by an
  extension (ADR 0004 to ADR 0006; ADR 0012). Prompt closure of a revoked or ended session's connection, and
  the separation between that and a lost resource authorization that filters only its resource, are stated as
  confirmed (ADR 0010; ADR 0014). The literal cookie name and expiry, token mechanics, origin settings,
  revalidation enforcement, closure reporting, and the expiry-only case remain open (`02` A1, A20 to A23).
- [ ] A signed-in known-password change is confirmed (ADR 0013) and is described as an account operation, not
  an extension surface; on success every other session of the account is revoked while the current one stays,
  and each revoked connection closes (ADR 0014; ADR 0015); no self-service reset or recovery path is added.
- [ ] No CSP is asserted as approved; the default build is compatible with a strict policy, a relaxation is
  explicit, and CSP is not described as an extension sandbox.
- [ ] The document records source text as its proposed stored body, not as an approved stored form (`04` M6;
  ADR 0012 does not adopt `04` P14), and extensions render through the host renderer or escaped text;
  user-authored raw HTML is escaped and displayed as text and never interpreted as markup; the first-release
  subset is ordinary formatting, lists, blockquotes, code, and links; only `http`, `https`, and `mailto` links
  are navigable; a disallowed-scheme link renders as inert text with no navigable target; images do not load;
  and the renderer is a maintained sanitizer or allowlist renderer selected and pinned by the implementer
  within that policy, accepting the security-update obligation (ADR 0011; ADR 0012; ADR 0015). The exact
  accepted syntax within the subset, disallowed-link and image display, code highlighting, rendering location,
  stored form, and length limits remain `01` Q14 and `04` M6's; no extra rendered copy is stored.
- [ ] The extension API uses the OpenAPI-generated, committed, CI-checked client and types; no hand-maintained
  wire types and no added operations or event types are permitted (ADR 0012).
- [ ] Extension-created copies of message content are described as outside Concord's deletion guarantee, and
  the operator's trust decision for them is stated.
- [ ] Identifiers exposed to extensions are opaque and do not assume a single instance; no federation,
  discovery, or cross-instance call is introduced.
- [ ] Audited administrator actions are described as producing durable records that survive a restart (ADR 0014),
  written by the backend rather than by an extension and written with the action, so the action fails when the
  record cannot be written (ADR 0015); storage, retention, readers, field set, and whether refused attempts are
  recorded remain open (`02` A18; `06` O7).
- [ ] No package name, extension point beyond the v1 floor, public API shape, manifest field or format,
  compatibility rule within v1, configuration key, or dependency is presented as approved; the v1 existence,
  its manifest-and-navigation floor (ADR 0014), and the source-level-only backend boundary are fixed by
  ADR 0012 and ADR 0014, and every remaining choice is `P<n>` or `E<n>`; the repository still has no manifest.
- [ ] Engineering choices ADR 0014 and ADR 0015 delegate — the generator (`05` D1), the cursor encoding
  (`05` D2), the migration tool (`06` D2), the counter serialization (`04` D1), and the Markdown renderer's
  selection and pinning (ADR 0015) — are distinguished from the extension questions E1 to E9, which remain the
  user's; no manifest field, extension point, compatibility rule, CSP, or distribution detail is treated as an
  implementer's choice.
- [ ] The document has specific, hermetic tests for build, compatibility, distribution, authority, session,
  API version, single-origin deployment, CSP, Markdown, schema drift, additive frontend/backend skew,
  provenance, the v1 floor, and the revocation and resource-filtering behaviour, and every blocked test names
  its blocking question.
- [ ] The document has a dev plan with discrete stages, and no stage authorizes implementation before the
  user asks separately.

## Out of scope

- Implementing the frontend, an extension, a build tool, a bundler, an extension loader, or a public API.
- Choosing the extension points beyond the confirmed v1 floor, the public API shape, the manifest's fields and
  format, the package name, the distribution artifact, the build scaffold, or the compatibility rules within
  v1. The existence of the frontend extension API v1, its versioned manifest and one documented navigation
  contribution point, and the source-level-only backend extensibility are confirmed (ADR 0012; ADR 0014).
- A backend extension interface, backend plugin system, backend hook, extension-supplied route, event, role,
  permission, migration, or manifest the backend reads.
- Client-side enforcement of permissions or roles; the role catalogue and permission catalogue remain area 3's.
- The HTTP and WebSocket contract's open details — error envelope, deprecation and retirement, output location,
  schema-version-or-hash record, WebSocket versioning and schema, and the remaining origin settings (area 5;
  `05` S1, S2, S4 to S6). `/api/v1`, one active contract version, additive changes, committed generated
  TypeScript with a CI drift check, and the single-origin deployment are confirmed by ADR 0012; the generator,
  its version, and its command are the implementer's choice (`05` D1; ADR 0014).
- Package names and contents, configuration keys, and the remaining proxy, TLS, CSP, health-check, and
  observability settings (area 6; `06` O1 to O3, O7). The single-origin TLS reverse-proxy shape is confirmed
  by ADR 0012.
- Exact accepted syntax within the Markdown subset, disallowed-link and image-syntax display, code highlighting,
  stored form, rendering location, and length limits (`01` Q14; `04` M6). The policy and subset — raw HTML
  escaped as text, ordinary formatting, lists, blockquotes, code, and links, only `http`/`https`/`mailto` links
  navigable, disallowed links inert, images not loading, maintained sanitizer or allowlist renderer — are
  recorded under "Confirmed requirements" and constrain any answer (ADR 0011; ADR 0012; ADR 0015); the
  renderer's selection and pinning is the implementer's delegated choice (ADR 0015).
- The remaining session, cookie-name, CSRF-token, origin, and revalidation mechanics (`02` A1, A20 to A23).
  Session lifetime, cookie attributes, the synchronizer-token defence, session-cookie handshake, no-ticket
  rule, prompt connection closure on revocation, and 30-second revalidation are confirmed by ADR 0012 and
  ADR 0014; the signed-in known-password change is confirmed by ADR 0013, its other-session revocation and the
  current session's survival by ADR 0015, and its operation and audit remain open (`02` A15).
- Federation protocol, discovery, identity mapping, cross-instance delivery, and trust (area 8; ADR 0001).
- File uploads, voice, video, horizontal scaling, runtime plugins, and GitLab SSO (ADR 0001's deferred list).
- Signing, provenance attestation, extension review process, and marketplace or discovery features. E5 may
  decide whether any of these exist; this document proposes none.

## Open questions

Only the user resolves these. The prefix `E` distinguishes them from `Q`, `A`, `R`, `M`, `S`, and `O` in the
other documents. Each question bundles related small choices so one answer settles an area instead of a dozen
details; the "what an answer must settle" list is the minimum, and the user may answer more narrowly. This
document is `proposed` while any remains unanswered.

| # | Question | Blocks implementation? |
| --- | --- | --- |
| E1 | Extension distribution: source versus prebuilt package, build scaffold, extension package form, and how an operator adds one | yes for a published extendable artifact |
| E2 | Extension interface and manifest: public API shape, entry points, the manifest's fields and format (a versioned manifest is confirmed by ADR 0014), capability declarations, and import boundary | yes for any extension |
| E3 | Compatibility policy within v1: interface version scheme and accepted ranges, deprecation window, and refusal behaviour | yes for a stable interface |
| E4 | Build and verification workflow: composition mechanism, build tool, lockfile, provenance, CI check, and deployment check | yes for a reproducible build |
| E5 | Security and trust controls: review expectations, provenance versus verification, CSP target and relaxation, and data-exposure disclosure | yes before trusting an extension |
| E6 | Extension points and UI composition: the confirmed navigation contribution point's contract (ADR 0014), and beyond it further surfaces, ordering, conflicts, error boundaries, styling, and accessibility | yes for the navigation point and any further point |
| E7 | Data and retention: what host services expose, browser storage, deletion, sign-out clearing, and message-content copying | yes for content-bearing extensions |
| E8 | Backend interaction and federation: use of the generated client under `/api/v1`, opaque identifiers, and the no-cross-instance rule | yes with `05` S1/S4 and area 8 |
| E9 | Operations and support: failure reporting, performance budgets, upgrade and removal guidance, and operator documentation | no for development; yes before production use |

### E1 — Extension distribution and build scaffold

What must be settled: whether the published frontend package contains source and a build scaffold, only
prebuilt assets, or both; whether extensions are separate npm packages, local source directories, or a mix;
how the operator adds one to the build; and what the package names and registry scope are (`06` O1). Candidate
directions: publish source plus a documented scaffold, so an operator can add an extension and rebuild; or
publish prebuilt assets and state that extension requires building from the repository. The first is more
usable and larger; the second is simpler to deploy but may fail the confirmed extension expectation unless the
repository build is documented. No direction is chosen. P10 proposes the requirement that the documented path
must actually work, and whichever direction is chosen must support the confirmed v1 floor — a versioned
manifest and one navigation contribution point (ADR 0014).

### E2 — Extension interface and manifest

What must be settled: the public API's modules and functions, the extension point contracts, the manifest's
fields and format, the entry module convention, the import boundary, and whether capability declarations
exist. A versioned manifest carrying the interface version is confirmed (ADR 0014); its fields, format,
serialization, and how the host reads it are this question's. Candidate fields, not an approved schema:
extension identifier, extension version, interface version, entry module, declared extension points, declared
host services, required API schema version/hash, and a human-readable description. Candidate directions: a
narrow host-services API with typed extension points; or a broader plugin object with lifecycle hooks. The
second is more flexible and harder to keep compatible. No direction is chosen. P19 to P24 define the rules any
answer must satisfy.

### E3 — Compatibility policy within v1

What must be settled: v1 is the confirmed first version (ADR 0012); within it, whether the interface uses
semantic versioning; what a major, minor, and patch change mean; whether the host accepts an extension built
against an older minor; the accepted range and any stricter rule; the deprecation window; and how an
incompatible extension is refused at build and deployment. Candidate directions: exact-major with additive
minors (P41 to P43); or an exact interface version with no range, which is simpler but forces a rebuild for
every host interface change. No direction is chosen. P46 requires only that a genuine incompatibility be
visible and refused, not silently adapted, and the confirmed `/api/v1` additive rule keeps an older generated
client working against an additively upgraded backend.

### E4 — Build and verification workflow

What must be settled: the build tool and composition mechanism; how extension packages are resolved (lockfile,
workspace, local path); the offline cache; the generated-client step (`05` S4); what CI checks run; what the
deployment check reads; and whether a build-time enable flag exists. Candidate directions: a single frontend
build with a documented extension list and a lockfile; or a scaffold that generates a composition root from a
manifest. The first is smaller; the second is more declarative. No direction is chosen. P6 to P13 and P46
propose the outcome the workflow must produce.

### E5 — Security and trust controls

What must be settled: whether the project requires any review, signature, provenance attestation, allowlist,
or dependency policy for extensions; whether capability declarations are checked; the CSP target and what a
relaxation requires; how the operator is told that an extension can read and exfiltrate user data; and how
extension-created copies are disclosed. Candidate directions: no technical control beyond the build record and
documentation, relying on the operator; or a signature/allowlist check at build. The first is honest about
the trusted model; the second adds supply-chain process without making the code sandboxed. No direction is
chosen. No answer may claim a sandbox or capability enforcement that the page cannot provide (P1, P26).

### E6 — Extension points and UI composition

What must be settled: the contract of the confirmed navigation contribution point (ADR 0014) — its inputs, the
entry's label, icon, placement, ordering, visibility rules, destination, and error behaviour; and beyond that
floor, which UI surfaces are extensible; whether a route, message renderer, composer action, settings panel, or
lifecycle hook is a further point; how multiple extensions compose; ordering and conflict resolution; error
boundaries; styling isolation; accessibility; and which points receive sensitive content. The navigation
contribution point is confirmed as the v1 minimum; nothing else on that list is. Candidate directions: a small
set (the confirmed navigation contribution point plus one message action) with a strict contract; or a broad
view-level extension surface. The first is easier to keep stable; the second is more capable and more likely to
freeze internal structure. No direction is chosen for the further points. P22 to P24 and P32 to P34 propose the
constraints.

### E7 — Data, storage, retention, and deletion

What must be settled: which host services expose data to extensions; whether a host-managed storage service
exists; its namespace, clearing on sign-out or account change, and retention; whether extensions may use
browser storage directly; what the documentation says about extension-created copies; and how previous
versions and direct-message content are kept out of unnecessary points. Candidate directions: no host storage
service, so extensions that persist data do so at their own risk; or a namespaced host storage service with
defined clearing and no message-body persistence. The first is less code; the second gives the operator a
clearer contract. No direction is chosen. P35 and Risk 5 carry the disclosure requirement.

### E8 — Backend interaction and future federation

What must be settled: whether extensions use only the host request client/service or may construct requests;
how the extension gets the API schema version or hash `05` S4 records (the `/api/v1` same-origin contract is
confirmed by ADR 0012); how identifiers are passed; and what the interface must avoid so a later federation
layer does not require a redesign. The split-origin/CORS question is settled: the supported deployment is
single-origin, and a split-origin deployment is not part of the first release (ADR 0012). Candidate
directions: the host request service only, with opaque identifiers and no instance parsing; or a thin typed
client the extension may call directly. Both can satisfy `05` P3 and P19; the first centralises the
synchronizer-token CSRF handling and the error envelope. No direction is chosen, and no federation protocol or
cross-instance call is approved.

### E9 — Operations and support

What must be settled: how extension failures are reported; whether there is a performance budget; what the
operator documentation says about upgrading, removing, and rolling back an extension; whether a broken
extension has a supported disable path, and whether it is rebuild-only (P14) or something else; and what
support the project offers for third-party extension code. Candidate directions: documentation-only support
with rebuild-based recovery; or a diagnostic mode that names loaded extensions and failed points. The second
is more operable and adds surface. No direction is chosen.

## Dev plan

Stages are provisional. This document authorizes no implementation. E2 and E6 gate any public API or extension
point; E1 and E4 gate a buildable, distributable artifact; E3 gates compatibility; E5 gates trust and CSP
claims; E7 gates content-bearing extensions; E8 gates backend and federation assumptions; E9 gates production
support. A stage that depends on an unanswered question stays blocked; the shape of its work and tests is
fixed here so the answer, when it comes, does not require redesign. Implementation starts only when the user
asks for it separately, and this document cannot become `active` until every open question above is answered.

1. **Trust boundary and interface freeze.** Record the unsandboxed trust model, the no-backend-extension rule,
   the public API boundary, the manifest's fields and format, and the confirmed navigation contribution point's
   contract from E2 and E6, plus any further point's contract. Add the build-time-only rule and the provenance
   fields. The existence of the frontend extension API v1, its versioned manifest and one documented navigation
   contribution point (ADR 0014), and the source-level-only backend boundary are already confirmed by ADR 0012
   and ADR 0014 and are not reopened; only the fields, format, API shape, and further points are settled here.
   No extension point is exposed before its contract is complete. Blocked by E2 and E6.
2. **Build composition and distribution.** Implement the documented extension inputs, the composition root or
   extension list, offline resolution, the build checks, the provenance record, the committed generated-output
   boundary, and the source-or-scaffold package path. The generator, its version, and its command are the
   implementer's choice within the approved constraints (`05` D1; ADR 0014), recorded with the implementation's
   pinned dependencies. Tests T1, T5 to T9, T19. Blocked by E1 and E4.
3. **Compatibility and deployment checks.** Implement the manifest's interface-version declaration within the
   confirmed v1, the compatibility range, the artifact's own schema record and generated-output drift check, the
   contract-version comparison, the deployment refusal, and the error identifiers. The deployment check refuses
   a genuine incompatibility and serves an artifact built against the same contract version when the backend's
   schema has changed additively (ADR 0012). Tests T2 to T4, T10, T18, T29. Blocked by E3, `05` S1, and `05`
   S4; the generator is `05` D1's delegated choice and is not an open question.
4. **Public API and first extension points.** Implement the host services, the generated client boundary, the
   lifecycle, the ordering and conflict rules, the error boundaries, and the confirmed navigation contribution
   point. Tests T11, T17, T20, T21, T25, T26, T27, T28. Blocked by E2, E6, E8, and E9; the floor itself (a
   manifest and one navigation point) is confirmed by ADR 0014, while its details are E2's and E6's.
5. **Security and content guards.** Enforce the no-remote-code build rule, the CSP-compatible default, the
   `HttpOnly` and synchronizer-token non-bypass, the fixed rendering policy through the host renderer — the
   restricted subset of formatting, lists, blockquotes, code, and links; raw HTML escaped as text; only
   `http`/`https`/`mailto` links navigable; disallowed links inert; no remote image — select and pin the
   maintained sanitizer or allowlist renderer as ADR 0015's delegated choice, accepting the security-update
   obligation, and enforce the storage rule. Tests T9, T12 to T15, T23, T24. Blocked by E5, E7, and the
   remaining `02` A1 mechanics, and by `01` Q14 and `04` M6 for the exact syntax and display choices; the fixed
   cookie attributes, the synchronizer-token requirement, the rendering policy and subset, and the renderer
   selection are not blocked (ADR 0012; ADR 0015).
6. **Operations, removal, and acceptance.** Add the extension inventory, failure reporting, upgrade and
   removal documentation, and the acceptance pass over the trust boundary, compatibility, and privacy
   criteria. Tests T7, T16, T22 and the acceptance criteria. Blocked by E9; the final acceptance also waits
   for every other question and stage.
