---
status: proposed
description: Defines the first-release frontend extension boundary — the trusted build-time model, the v1 extension API (a five-field versioned manifest and one navigation contribution point) and source-level-only backend boundary, API and permission limits, and the versioning, security, CSP, distribution, Markdown, and federation interactions, with the ADR 0020 and ADR 0021 answers applied, build-time-only compatibility checks, extension storage cleared at every session end, and the host's agent surfaces.
---

# 07 Frontend extensibility

## Purpose

Area 7 of the planned specification set. It defines how the Vue frontend, shipped prebuilt inside the backend
package (OPS-1), is extended with trusted operator code, where extensions sit relative to the browser, the
session, the backend API, and message content, and how an extension's interface version is recorded and checked.
It builds on ADR 0016, ADR 0020, ADR 0023, and the proposed `01` to `06`, and authorizes no implementation
(DOC-1).

Decisions are cited by ADR 0016 ID or by ADR 0020 question ID ("ADR 0020 E6a"). `P<n>` is this document's
proposal; `E<n>` is this document's question ID. `Q`, `A`, `R`, `M`, `S`, `O`, and `D` identifiers belong to `01`
to `06`.

This document defines no backend extension interface and adds no HTTP operation, WebSocket event, role,
permission, migration, or server-side hook (EXT-5).

## Confirmed requirements

### Distribution and extension model

- EXT-1 — trusted, build-time extensibility; no untrusted runtime code; runtime plugins later (ARCH-7).
- EXT-2 — formal versioned frontend extension API starting at v1; floor is a versioned manifest declaring the
  targeted interface version plus at least one documented navigation contribution point.
- EXT-3 — an extension cannot bypass backend authorization, the generated contract, CSRF, the handshake and
  origin check, or the rendering policy.
- EXT-5 — backend extensibility is source-level only, with no compatibility promise, apart from the agent
  interface (AGT-2), which frontend extensions cannot use to define agents.
- ARCH-1, OPS-1 — separate frontend build artifact; the prebuilt default frontend ships inside the one PyPI
  package, and Concord publishes no npm package (ADR 0023).
- API-1, API-2 — generated, committed, CI-checked TypeScript; `/api/v1` with additive changes only, so builds
  not produced together stay compatible within one contract version (`05`, "Versioning and compatibility").
- OPS-2 — single public origin behind a TLS-terminating proxy; no split-origin or CORS deployment.
- ADR 0020 E1 to E9 — answered below where they apply; E8b is deferred.

### Authority, sessions, and content

- Backend decides every authorization outcome; a frontend control is not an authorization decision (`03`,
  "Current state and denial"; `05`, "The boundary is not a security boundary by itself"); RT-5, RT-6, RT-7.
- AUTH-2, AUTH-5, AUTH-7, AUTH-8 — server-side sessions, no credential in URLs, cookie attributes, synchronizer
  token CSRF defence with `HttpOnly` never relaxed.
- WS-1, WS-2, WS-5 to WS-9 — handshake-time cookie authentication and origin check, 30-second revalidation,
  immediate closure on revocation, resource-level filtering on lost access.
- AUTH-11, AUTH-12 — known-password change and administrator session ending are account operations; an
  extension has no credential surface of its own (P4).
- MSG-10 — restricted Markdown subset, escaped raw HTML, `http`/`https`/`mailto` only, inert disallowed links,
  no remote images, maintained renderer chosen by the implementer.
- MSG-2, MSG-4, MSG-5, MSG-8, DM-2 — history and DM audiences, deletion, backup-only retention exception,
  restore gate.
- AUD-1 to AUD-4 — durable audit written by the backend with the action; an extension neither writes nor
  suppresses it and is audited as the signed-in account (P4).
- ID-1, ARCH-7 — instance-aware identifiers; federation is later work.

## Scope

In scope: the extension trust boundary; build-time composition, distribution, and lifecycle (install, build,
verify, deploy, upgrade, remove, roll back); the public extension API and permission boundary; interface
versioning within v1; interactions with authentication, CSRF, CSP, generated API types, Markdown, deletion and
privacy, and federation; build and runtime failures an operator must see; and the host's agent surfaces (P50, P51).

Out of scope: implementing anything; a backend plugin system or backend extension points, extension-supplied
routes, events, roles, permissions, or migrations (`03`; ADR 0020 R1a, R1d, R3a); client-side permission
enforcement; the HTTP and WebSocket contract's delegated details (`05` S2, S4, S5); package publication,
configuration format, and proxy, TLS, health-check, and observability settings (`06`); Markdown syntax and
display beyond what extensions must respect (`01` Q14; `04` M6); session, CSRF-token, origin, revalidation, and
password-change mechanics (`02`); audit retention, readers, and field set (`02` A18); federation (area 8); file
uploads, voice, video, horizontal scaling, runtime plugins, and GitLab SSO (ARCH-6, ARCH-7); signing, review
process, marketplace, or discovery (none exists, ADR 0020 E5a).

## Terms

| Term | Meaning |
| --- | --- |
| **Host** | The Concord frontend application and its build, before any extension is added. |
| **Extension** | Trusted code compiled into the host artifact at build time; never fetched or installed at run time. |
| **Extension package** | An npm package or a local directory, listed in the build configuration (ADR 0020 E1b, unchanged by ADR 0023). |
| **Release source** | Concord's git repository checked out at the tag of the release a deployment runs; the supported starting point for a build with extensions (P10). |
| **Build-time composition** | Resolving, checking, and compiling extensions into the artifact; the only supported composition point. |
| **Public extension API** | The documented, versioned surface an extension may import and call: a narrow set of host services with typed extension points (ADR 0020 E2a); everything else is internal. |
| **Extension point** | A named contract where the host invokes extension code. v1 has only the navigation point (ADR 0020 E6b). |
| **Manifest** | The versioned declaration an extension ships, with fields `id`, `version`, `interfaceVersion`, `entry`, and `contributes` (ADR 0020 E2b); serialization is delegated (E2d). |
| **Extension interface version** | The public API major an extension declares; the compatibility key. First version v1. |
| **API schema record** | A version or hash of the OpenAPI schema the generated client came from, present only if `05` S4c's delegated choice records one; without it, API-1's drift check is the only schema check. |
| **Build manifest** | The record the build writes of every extension's name and version and the P12 provenance (ADR 0020 E5a). |
| **Build check** | The checks the frontend build runs before it emits an artifact (P8, P46); there is no separate deployment-time check. |
| **Session end** | Any point at which the host learns its session is no longer valid: sign-out, a `SessionRequired` response, or a WebSocket closed with the revoked/expired-session close code (`02` A23c). |
| **Trusted** | The operator runs the code with the page's privileges; not a claim that it is safe, reviewed, signed, or isolated. |
| **Rebuild** | Producing a new frontend artifact after changing the host, an extension, or generated types. |

## What is fixed, proposed, and delegated

| Area | Confirmed | Proposed | Delegated (DOC-2) | Settled by ADR 0020 |
| --- | --- | --- | --- | --- |
| Extension model | EXT-1, EXT-2, EXT-5 | Build is the only composition point; rebuild required (P6, P7) | E2d | E1b, E2a, E2b, E4a, E6b |
| Trust | EXT-1, EXT-3 | No isolation claimed; provenance recorded (P1, P2) | — | E5a, E5c, E9d |
| Distribution | OPS-1 | Prebuilt assets in the backend package; extension builds from the release source (P10) | E4b; `06` D3 | E1a, O1a as revised by ADR 0023 |
| API boundary | API-1, API-2, EXT-3 | Host request service only; no new operations or events (P27, P36, P37) | Generator (API-1); E8c; `05` S2, S4 | E2c, E6d, E8a |
| Compatibility | EXT-2, API-2 | Declared integer major; additive minors; checked at build (P40, P41, P46) | `interfaceVersion` format (P40); schema record (`05` S4c) | E3a, E3b; S1c |
| Lifecycle | EXT-1 | Install, upgrade, remove, disable by rebuild (P14) | E4b | E4a, E9a |
| Content and privacy | MSG-10, MSG-4, MSG-5 | Host renderer only; no extra durable copies; storage cleared at every session end (P33 to P35, P49) | Markdown renderer (MSG-10); storage prefix (P49) | E6d, E7a, E7b; M6a–g |
| Security headers | — | Artifact runs under the specified CSP (P30) | — | E5b / O3e |
| Origin | OPS-2 | Host client and one origin only | — | A22a–c |
| Federation | ID-1, ARCH-7 | Opaque identifiers; no cross-instance calls | — | E8b deferred |
| Host agent surfaces | AGT-9, AGT-12 to AGT-14, AGT-17, AGT-18, AGT-20 to AGT-22, AGT-24 | Badges, lists, details, suggestions, notice, indicator, failure notice (P50); run-record page (P51) | Notice and failure wording; suggestion matching (P50); page filters and layout (P51) | — |

## Trust boundary

An extension runs with the host page's privileges — not in a worker, iframe, separate origin, or capability
sandbox. This follows from EXT-1.

**P1 — No isolation or sandboxing is claimed.** The host provides a documented interface and build checks, not
a security boundary. A determined extension can read and change the document and every page-readable value;
read any content the signed-in account can display, including DMs and history it was never "given"; make HTTP
and WebSocket requests with the account's session (subject to backend authorization and CSRF); copy content to
storage or logs; consume resources or break the page. API structure and build rejections are review aids, not
sandbox controls.

**P2 — A build record is provenance, not verification.** Extensions need no signing; the build records every
extension's name and version in a build manifest, and the operator is responsible for what they include (ADR 0020
E5a). No signature, allowlist, sandbox, or permission system exists.

**P3 — An extension cannot add or change server authority.** It uses the same HTTP and WebSocket contract as the
host, cannot add an operation, event type, role, permission, membership rule, migration, or server-side hook,
and cannot make the backend accept a client-supplied actor, role, instance, author, timestamp, sequence, or
deletion state (`05` P5, P6).

**P4 — The extension acts as the signed-in account.** No separate identity, service account, or elevated token.
Its requests carry the user's session and are checked against current membership, position, and administrator
status; an unauthorized control still gets a refusal and changes nothing.

**P5 — Client-side permission checks are affordances only.** The extension handles the backend's denial rather
than assuming a visible control granted anything.

**Operator responsibility.** Adding an extension is a trust decision comparable to adding server code: it and
its transitive dependencies run in every user's browser with that user's authority. Operator documentation warns
that extensions can read everything the user can, DMs included, and must not present an extension as safe
because it passed a build check. An "About" page lists the installed extensions (name and version) to every user
(ADR 0020 E5c). The project supports no third-party extension code (ADR 0020 E9d).

## Build-time distribution and lifecycle

**P6 — Extensions are build inputs.** The build resolves, validates, type-checks, and compiles them. The runtime
never discovers, fetches, or executes a plugin from a registry, URL, manifest endpoint, query parameter, or user
storage.

**P7 — The build is the only composition point.** Adding or removing an extension means changing the build
configuration's extension list and rebuilding. There is no enable/disable flag; the build list is the only switch
(ADR 0020 E4a).

**P8 — The build validates what it can.** An unknown extension point, duplicate extension or contribution
identifier, missing entry module, invalid manifest, incompatible interface version, import of a host internal
(P19), CSP-incompatible output (P30), or failed type check fails the build with the matching error ("Errors"); it
never warns and continues.

**P9 — A trust label does not make remote code loading acceptable.** Injected script tags, runtime URL imports,
and `eval`/`new Function` loading code from outside the artifact defeat the model. The ADR 0020 O3e CSP blocks
them at run time (P30), and the build rejects output that needs them with `ExtensionCspIncompatible` (P30
detection rules).

**P10 — The supported extension path builds from the release source.** The backend package carries only the
prebuilt default frontend, and no frontend package is published (ADR 0020 E1a / O1c as revised by ADR 0023; `06`
P3). An operator who adds extensions builds the frontend from the release source with their build list and deploys
the built directory in place of the bundled one (`06` P62). The source distribution is not a supported starting
point, whatever `06` D3 places in it. Extensions themselves still come from npm or a local directory (E1b).

**P11 — The extension build is offline-capable and locked.** Resolution uses a lockfile or pre-populated cache,
not a public registry. Package manager, lockfile, and scaffold are delegated (E4b).

**P12 — The artifact records what it contains** in its build manifest: host release version (`06` P5a), host interface
version (`major.minor`), each extension's `id`, `version`, and declared `interfaceVersion`, generated-output provenance
(`05` P14, P17; `06` P4), and the API schema record if `05` S4c records one. The build checks the manifest against the
build list and the host's supported interface before emitting the artifact (P46); nothing is checked at deployment, and
a backend version difference is never refused.

**P13 — The build carries no secrets or user data.** Artifacts, logs, and metadata contain no database or
bootstrap credential, session value, customer content, deployment origin list, or extension secret (`06` P7).
Browser-delivered code cannot keep a secret.

**P14 — Lifecycle is rebuild and redeploy.** Install, upgrade, removal, and disabling a broken extension change
build inputs and rebuild (ADR 0020 E9a); rollback deploys the previous compatible artifact or rebuilds without
the change within the same release (O8d); a release rollback is a restore (`06` P31), authorized by the
operator (O8e). No in-product installer, runtime enable screen, or remote
update channel.

**P15 — Removal is not data deletion.** Data an extension wrote to browser storage or another copy survives the
rebuild and cannot be inventoried by the host, except that the host clears the whole extension storage namespace,
removed extensions' keys included, at the next session end (P49; ADR 0020 E7a).

**P16 — An extension is upgraded with the frontend.** It creates no separate deployment channel; the frontend and
backend of one release are deployed together (ADR 0020 O8d), so a release upgrade means rebuilding from the new release
source (P10). The upgrade guide lists every interface change (ADR 0020 E9d).

**P17 — Invalid or incompatible extensions fail the build** with `ExtensionInterfaceIncompatible`,
`ExtensionManifestInvalid`, `ExtensionSchemaMismatch` (only where a schema record exists, P46),
`ExtensionCspIncompatible`, or the relevant build error, so no artifact containing them exists to deploy; an
extension is never silently omitted from a complete-looking page.

**P18 — Runtime failures are contained where possible.** Each navigation contribution renders inside its own
error boundary (ADR 0020 E6a); failures appear in that boundary and the browser console, and there is no
diagnostic mode (ADR 0020 E9c). That is availability, not isolation; no test may claim a malicious extension is
contained. There is no performance budget in v1 (ADR 0020 E9b).

## Extension interface and API boundaries

### Public API

**P19 — One documented, versioned public API.** Imports from host internals, private modules, or generated
internals are unsupported: the build rejects any import that resolves into the host package outside the public
API entry with `ExtensionImportForbidden`. Undocumented DOM selectors cannot be detected and are unsupported
without a build check. Import specifier and package layout are delegated (E2d); the specifier resolves inside a
build from the release source (P10), since no host package is published.

**P20 — The public API is narrow (ADR 0020 E2a).** The complete v1 catalogue is:

| Surface | Kind | Contract |
| --- | --- | --- |
| Navigation point | Extension point, declared in `contributes` | P22 |
| Contribution context | Read-only value passed to a contribution's component; the predicate gets only its administrator flag | P22 |
| Host request service | Service | P27 |
| Host renderer | Service: renders a message body through the pinned MSG-10 renderer, or returns escaped text | P34 |
| Generated types | Type-only exports of the `05` generated contract | P36 |

Nothing else is public. There are no host lifecycle hooks: a contribution's component uses the ordinary Vue
component lifecycle (mount, unmount) and receives no sign-in, sign-out, session, or connection callback (P23). The
API does not expose the session credential, server-only configuration, password hashes, session digests, or
another account's data beyond what the account may see. The synchronizer token is a page-readable defence value,
not a server secret (AUTH-8; `05` P8).

**P21 — The API does not promise secrecy from the extension.** A value the host uses is generally reachable by
trusted code; narrowness reduces coupling, not exposure.

**P22 — The navigation point's contract (ADR 0020 E6a, E6c).** A contribution, listed in the manifest's
`contributes`, supplies:

- an id, unique across the build; a duplicate fails the build;
- a label;
- an icon, from the host's icon set or as an SVG component;
- the component rendered in the main pane;
- a numeric order; contributions sort by order and then by id;
- an optional visibility predicate, which receives only whether the current user is an administrator of the
  current server; where no server is selected (a DM or the home view) it receives `false` (delegated, DOC-2).

The component receives a read-only contribution context (delegated, DOC-2): the signed-in account's identifier and
the current server's identifier, or `null` where none is selected, both opaque (`05` P3), plus the same
administrator flag the predicate receives. It gets no other host state; anything else it fetches through the host
request service. Each contribution renders inside its own error boundary and must be keyboard-reachable and
labelled. The predicate and the flag are affordances only (P5).

**P23 — No further surfaces in v1.** The navigation point is the only extension point (ADR 0020 E6b). Routes,
panels, message renderers or actions, composer actions, settings panels, and sign-in/sign-out/connection hooks
are not extension points or hooks and may not be cited as such; a manifest naming one fails with
`ExtensionPointUnknown`.

**P24 — No extension point bypasses backend authority or content policy** (EXT-3): it cannot grant a permission,
invent a request field, bypass the host request service, CSRF, or the handshake, or render content outside MSG-10
and the M6 rules. No extension point receives message content directly; an extension that fetches content does
so through the host request service with the user's authority (ADR 0020 E6d).

### Permission boundaries

**P25 — No client-side permission system.** An extension cannot make a control authoritative or assign a role.
The first-release permission set is fixed, the ladder cannot be edited, and there are no overrides (ADR 0020 R1a,
R1d, R3a).

**P26 — No capability declarations (revised to ADR 0020 E2c).** The manifest carries none, so the build makes no
declaration-versus-import comparison, and no test may claim a capability control.

**P27 — Backend calls go only through the host request service (revised to ADR 0020 E8a).** It carries the cookie
without reading it, applies the CSRF token (returned by every session read and derived from the session, ADR 0021
A1d; header name delegated, A1c), decodes the error envelope (`05` S2, delegated), and follows `/api/v1` (`05` P19). Hand-rolled
requests are unsupported and get no privileged path.

**P28 — An extension must not read, copy, or re-send the session cookie,** use the CSRF token except through the
host request service, relax `HttpOnly` or `Secure`, or put a credential in a URL, storage, or log (AUTH-5,
AUTH-7, AUTH-8).

**P29 — No separate WebSocket authentication path.** v1 exposes no live-event point (ADR 0020 E6b), and a second
connection is unsupported; if opened anyway, WS-1 to WS-9 and AUTH-5 apply in full and it gains no exemption.

### CSP and content injection

The proxy serves the Content Security Policy Concord specifies (ADR 0020 O3e / E5b): `default-src 'self'`,
`script-src 'self'`, `style-src 'self'`, `img-src 'self' data:`, `connect-src 'self'` plus the deployment's `wss:`
origin, `object-src 'none'`, `base-uri 'none'`, `form-action 'self'`, and `frame-ancestors 'none'`. The proxy also
sends `Strict-Transport-Security: max-age=31536000` and `X-Content-Type-Options: nosniff` (ADR 0021); no header is
extension-configurable.

**P30 — The artifact runs under that policy unchanged (revised to ADR 0020 E5b).** Host and extension output must
not require inline script or style, `unsafe-eval`, remote script, or any source the policy omits. No route lets
an extension relax the policy; an extension that needs a relaxation cannot be used, and the build rejects it with
`ExtensionCspIncompatible` where detectable. Detection (delegated, DOC-2) scans the emitted artifact and fails on:

- inline `<script>` content, inline event-handler attributes, `style` attributes, or `<style>` elements in emitted
  HTML;
- `eval`, `new Function`, or a string argument to `setTimeout` or `setInterval` in emitted code;
- an uncompiled Vue template: every template is precompiled at build time, the artifact ships the runtime-only Vue
  build, and a component with a string `template` option or the template compiler in the bundle fails;
- a script, module, `import()`, or `importScripts` source that is not a relative path inside the artifact;
- runtime insertion of `<style>` elements (for example CSS-in-JS injection); component CSS is extracted to files.

What the scan cannot see is still blocked by the CSP at run time (T8); passing the scan is not a safety claim.

**P31 — CSP is not a sandbox.** `connect-src 'self'` limits where requests go, but bundled code still reads the
DOM, makes allowed requests, and copies content (P1).

**P32 — No script from message content.** Message content is untrusted: never passed to `innerHTML`, an evaluating
template compiler, `eval`, or an equivalent sink, and never inserted into a URL outside `http`, `https`, or
`mailto` (MSG-10). A disallowed link renders as its literal source text (ADR 0020 M6b).

### Markdown and rendering

**P33 — Message bodies are stored as source text** (ADR 0020 M6f), at most 4,000 code points (M6g). An extension
must not store a rendered message as the message or create a second rendered copy a later sanitizer fix would not
reach.

**P34 — Extensions use the host renderer** (P20; MSG-10; the frontend renders with the pinned renderer, ADR 0020
M6e) or display escaped text. The renderer takes source text and returns rendered output for the host to mount; it
never returns an HTML string for the extension to insert. An extension must not ship its own Markdown parser; v1 has no renderer point (E6b).

**P35 — Message content is not retained outside the host.** There is no storage service; an extension may use
browser storage only under a key prefix of its own, which the host clears at every session end (P49; ADR 0020
E7a). Extensions must not write bodies, DM contents, or previous versions to browser storage, logs, or analytics.
This binds reviewed code, not a guarantee: like copies recipients save themselves (MSG-5), a copy an extension
makes is outside Concord's control and outside the deletion guarantee (MSG-4, MSG-8), and the documentation says
so (ADR 0020 E7b).

**P49 — Extension storage prefix and clearing (implements ADR 0020 E7a).**

- **Prefix (delegated, DOC-2).** An extension's keys start with `concord.ext.<id>.`, where `<id>` is its manifest
  `id`; the namespace `concord.ext.` is reserved for extensions and the host stores nothing under it.
- **Storage APIs.** Only `localStorage` and `sessionStorage` are supported. IndexedDB, Cache Storage, cookies,
  and service-worker storage are unsupported for extensions, and the host cannot clear what an extension puts there
  (P1).
- **Clearing.** The host removes every key under `concord.ext.` — not only those of installed extensions, so a
  removed extension's keys go too — in each tab, whenever that tab detects a session end, and again when a sign-in
  is submitted, before the new account's view loads, so a later account in the same browser never sees an earlier
  account's extension data even if no tab detected the end.
- **Not a guarantee.** A browser that never returns to Concord keeps the data; clearing limits exposure to the next
  account and is not deletion (P15).

### API types and backend contract

**P36 — Extensions consume the generated contract** (API-1) through the host request service (`05` P16 to P21;
ADR 0020 E8a), with no hand-maintained duplicate types. A generated type is not an authorization promise.

**P37 — A frontend extension adds no API operation or event type,** cannot expose an unsupported route through the
host request service, and cannot rely on fields the schema lacks; unknown fields are rejected (`05` P6).

**P38 — OpenAPI does not model the WebSocket protocol.** v1 offers extensions no live-event point (ADR 0020 E6b);
extensions do not consume events in the first release.

### No backend extension API

EXT-5 governs. This document defines no backend hook, contributed route, permission, role, or event type,
extension migration, plugin registry, or backend-read manifest. Source-level backend changes are neither
specified nor authorized here; any such interface needs its own specification and decision.

## Host agent surfaces

**P50 — The host shows agents as `09` specifies (AGT-9, AGT-12 to AGT-14, AGT-18, AGT-20, AGT-24; `09` P3, P14, P16,
P19, P21).** These are host components, built from the `05` operations and frames; none is an extension point (P23), and
an extension cannot add, hide, or restyle them. Every control here is an affordance: the backend decides each outcome
(P5).

- **Message list.** An agent reply shows the agent's display name with an "Agent" badge, and a "removed" marker
  when the agent is no longer in the build, from the `05` P32 author. It shows its reply link to the tagging
  message, which leads to the "Message deleted" placeholder once that message is deleted. It renders through the
  host renderer like any body (MSG-10; P34) and offers no edit control (AGT-12); its delete control is offered to
  server administrators and to the tagging user.
- **Channel agent list.** Every member who can see the channel can open the list of agents assigned to it. Each
  entry shows the display name, the "Agent" badge, and an "External" badge for an external agent. A server
  administrator's view also offers adding an agent, chosen from the registered-agent list with the same badges,
  and removing one.
- **Agent details.** Opened from either list, it names the agent's model provider and every service destination,
  each marked inside or external (AGT-13, AGT-20).
- **Tag suggestions.** Typing `@` in a channel composer suggests the agents assigned to that channel, each with the
  "External" badge where it applies (delegated, DOC-2: which agents are suggested and how matching works). No
  suggestion is shown in a direct-message composer (AGT-3).
- **First-use notice.** Sending a message that tags an assigned external agent whose current notice the account
  has not acknowledged (per the current-account read) first shows that notice, naming the external provider and
  external service destinations and saying that copies sent there are not deleted when messages are deleted in
  Concord (MSG-11, AGT-20). The acknowledgement sends the fingerprint of the notice shown (AGT-24), and the message
  is sent only after the acknowledgement succeeds; cancelling keeps the draft unsent. When the acknowledgement is
  refused with `AgentDisclosureChanged`, or a send with `AgentDisclosureNotAcknowledged`, the host re-reads the
  agent's details and shows the updated notice; the backend gate is the authority (`09` P16). Wording beyond those
  required points is delegated (DOC-2).
- **Working indicator.** On `agent.working` the channel shows "Agent X is working" for that tagging message, with
  no content, and clears it as `09` P14 states.
- **Failure notice.** On `agent.failed` the tagging user sees a transient notice that the agent could not answer,
  with a short description of the reason category; nothing is added to the channel, and the notice is not stored
  (AGT-14). Its wording is delegated (DOC-2).

**P51 — The run-record page (AGT-22, AGT-17; `05` run-record reads).** A read-only administration page beside the
audit page lists agent run records, newest first, each with its tool-call records, paging by cursor. An instance
administrator's page reads every server's records; a server administrator's reads those of each server they
administer; any other account is offered no link to it, and a direct visit shows the backend's refusal. It shows only
the `09` P17 fields, offers no edit, export, or deletion, and adds no operation (`05`). Like P50, it is a host
surface, not an extension point. Filters and layout are delegated (DOC-2).

## Versioning and compatibility

**P39 — Four versions meet at an extension.**

| Version | Identifies | Owner |
| --- | --- | --- |
| Host version | The deployed frontend build, bundled or built from the release source; the backend package's release version (O1b as revised by ADR 0023) | `06` P5a |
| Extension interface version | The public API major targeted (`interfaceVersion`); the compatibility key; first v1 | ADR 0020 E3a |
| API schema record (if any) | The OpenAPI contract the generated client came from; exists only if `05` S4c records one | `05` S4c (delegated) |
| Extension version | The extension's own release (`version`), not the API it targets | ADR 0020 E2b |

**P40 — The manifest declares the interface version (EXT-2) in `interfaceVersion` (revised to ADR 0020 E2b).** Its
value is the targeted major as a positive integer, `1` in v1 (delegated, DOC-2); a string, zero, negative,
fractional, or `major.minor` value, or a missing required field, makes the manifest invalid
(`ExtensionManifestInvalid`). Any API schema record lives in the build manifest (P12), not the extension manifest,
and is checked for consistency with the generated output, not equality with the running backend (P46).

**P41 — Declared major, additive minors (revised to ADR 0020 E3a).** An extension declares a major interface
version; the host accepts it only when that equals its supported major. The host's own interface version is
`major.minor` (recorded in the build manifest, P12); minor versions are additive and are not declared by
extensions.

**P42 — Additive changes are minor.** An optional point, field, or service must not break an extension built
against an earlier minor.

**P43 — Removal, renaming, or semantic change is major.** That includes signature or required-input changes,
lifecycle or error-behaviour changes, and optional inputs becoming required; a major change never silently
reinterprets an old extension.

**P44 — Deprecation lasts until the next major.** A deprecated surface names its replacement and stays until the
next major version (ADR 0020 E3b).

**P45 — No runtime negotiation.** No fallback to an older API or other point, no interpretation of a newer
manifest; incompatible extensions are refused.

**P46 — The build check verifies build-internal compatibility, not backend identity (revised to ADR 0020
S1c).** Before emitting an artifact, the build checks each declared `interfaceVersion` against the host's
supported major and that the build manifest lists every extension in the build list with its provenance (P12;
`06` P4). The generated output's consistency with the schema is API-1's CI drift check (`05` P14, P18); if `05`
S4c records a schema record, the build also checks that the record matches the committed output. An unsupported
interface version is `ExtensionInterfaceIncompatible`, a recorded schema record contradicting the committed output
is `ExtensionSchemaMismatch`, and a missing or mismatched provenance entry is `ExtensionArtifactMissing`; none is a
warning. These checks run in every frontend build: the bundled one and an operator's build from the release source
(P10). Nothing is checked or refused at deployment. A frontend/backend version difference is not refused: the
backend reports its version and the frontend shows a "please reload" banner when the two differ (ADR 0020 S1c /
O8d). An artifact built against the same contract version works after additive backend changes (API-2).

**P47 — An extension does not widen frontend/backend compatibility.** It inherits the frontend's generated
contract (and schema record, if any), cannot bypass the drift or interface checks, and does not make a non-additive backend change acceptable.

**P48 — The promise is source-level, not binary.** No ABI, bundle hash, or module identity is promised across host
versions; operators rebuild rather than copy old bundles forward.

## Interactions with other areas

| Area | Interaction | Settled or delegated |
| --- | --- | --- |
| Authentication and sessions | Acts as the signed-in account; cannot read the cookie or relax its attributes; uses the host request service for CSRF; inherits WS-1 to WS-9; password change and session ending are account operations (P4, P27 to P29) | ADR 0021 A1d; ADR 0020 A15, A23a; delegated A1c, A23c |
| CSP and headers | Runs under the specified CSP with no relaxation; CSP is not a sandbox (P30, P31) | ADR 0020 O3e / E5b |
| API types | Generated contract under `/api/v1` via the host request service; no duplicate types; no new operations or events (P36 to P38) | ADR 0020 E8a, S1c; delegated `05` S2, S4 |
| Markdown and content | Host renderer service only; source-text stored body; no extra rendered copy (P20, P32 to P34) | ADR 0020 M6a–g |
| Privacy and deletion | Sees what the user sees; extension storage namespace cleared at every session end; deletion cannot reach extension copies (P35, P49) | ADR 0020 E7a, E7b; prefix delegated |
| Roles and permissions | No client-side permission or role contribution; no capability declarations (P25, P26) | ADR 0020 R1a, R1d, R3a, E2c |
| Packaging and operations | Build input; built from the release source (P10); build manifest recorded; no secrets in build (P6 to P13; `06` P62) | ADR 0020 E1a, O1a (as revised by ADR 0023), O2c |
| Federation | Identifiers are opaque; no local-instance assumption, discovery, or cross-instance calls (`05` P3; `08` FDN-13; T21) | E8b deferred; Q4a chosen at `03` stage 1 |
| Backend agents | The host shows agent replies, badges, agent lists and details, tag suggestions, the first-use notice, the working indicator, and failure notices (P50), and the run-record page (P51); none is an extension point, and extensions cannot define agents (EXT-5) | `09` P3, P14, P16, P17, P19, P21; AGT-22; wording, suggestion matching, and page layout delegated |

## Risks and requirements

Risks the confirmed model cannot close, and what the answers provide.

| Risk | Requirements on an answer | Owner |
| --- | --- | --- |
| **Risk 1 — Trusted code can compromise every user who loads it** | Honest that code is unsandboxed and the operator accepts the exposure; no capability claim; provenance without a safety claim; "About" page lists extensions; removal is rebuild-and-deploy | E5a, E5c, E1b, E4a |
| **Risk 2 — An extension build can weaken the CSP** | The specified policy is never relaxed; an extension needing relaxation cannot be used; CSP not described as isolation (P31) | E5b / O3e |
| **Risk 3 — Supply chain** | Lockfile or controlled cache, recorded; documentation says trusting an extension trusts its dependency tree; no build secret exposed (`06` P7) | E1b, E5a; E4b delegated |
| **Risk 4 — Client-side permission illusion** | Backend response is the outcome and refusals are surfaced; the visibility predicate is an affordance; T11 | E6a, E6d |
| **Risk 5 — Retention outside Concord-controlled storage** | No storage service; extension namespace cleared at every session end and before the next sign-in (P49); extension copies documented as outside the deletion guarantee, like recipient copies (MSG-5); no point receives content directly | E6d, E7a, E7b |
| **Risk 6 — Compatibility drift and rebuild burden** | Interface major declared and checked at build; schema drift caught by API-1's CI check; incompatible extensions refused by name; upgrade guide lists every interface change | E2b, E3a, E3b, E9d |
| **Risk 7 — Availability and performance** (one process, about 500 users; ARCH-2) | Per-contribution error boundaries and console reporting; no performance budget; documentation says an extension can degrade the page; no containment claim (P18) | E9b, E9c |
| **Risk 8 — Catalogue limited to the v1 floor** | The navigation contract is complete before exposure; further points need a later decision; no point claimed beyond E6b | E6a, E6b |

## Configuration

The only operator-set inputs are the build list and the build's resolution source; both are build
configuration, not runtime configuration. No key is named here; configuration format, namespace, and precedence
are `06` O2a's (delegated), and `06` P12 forbids naming a key first. The other rows are fixed host behaviour,
listed so no one adds a key for them.

| Property | Policy owner | Settable by | Default when missing | Status |
| --- | --- | --- | --- | --- |
| Extension build list (each entry an npm package or local directory) | ADR 0020 E1a (as revised by ADR 0023), E1b, E4a | operator, at build | empty; no extensions | decided |
| Build cache and offline resolution | P11; E4b (delegated) | operator, at build | lockfile-pinned local cache only; never a public registry | delegated |
| Supported extension interface version | ADR 0020 E3a; EXT-2 | no one (host constant) | major 1 only | decided |
| Enable/disable flag | ADR 0020 E4a | does not exist | — | decided |
| CSP and permitted script sources | ADR 0020 O3e / E5b | no one (proxy contract, `06`) | the specified policy | decided |
| Extension storage namespace and clearing | ADR 0020 E7a; P49 | no one (host constant) | `concord.ext.<id>.`; cleared at every session end | decided; prefix delegated |

Requirements: a missing compatibility or build-input value never means "accept any extension" or "load from the
network"; an invalid value fails the build closed and never silently omits an extension.

## Errors

Build or diagnostic identifiers — not HTTP statuses or API envelopes (`05` S2). All proposed. The build reports every
failure it finds, each with its identifier and the extension it concerns.

| Error | Raised when | Source |
| --- | --- | --- |
| `ExtensionManifestInvalid` | Manifest missing or unparseable, a required field (`id`, `version`, `interfaceVersion`, `entry`, `contributes`) absent, or a field malformed (P40) | P8, P40; ADR 0020 E2b |
| `ExtensionInterfaceIncompatible` | Well-formed `interfaceVersion` naming a major the host does not support | P41, P46 |
| `ExtensionPointUnknown` | `contributes` names a point other than navigation | P8, P23 |
| `ExtensionEntryPointMissing` | The `entry` module or a contribution's component module, named in a valid manifest, cannot be resolved | P8, P22 |
| `ExtensionDuplicate` | Duplicate extension `id` or navigation contribution id | P8, P22; ADR 0020 E6c |
| `ExtensionImportForbidden` | An import resolves into the host package outside the public API entry | P19 |
| `ExtensionCspIncompatible` | Emitted output matches a P30 detection rule | P9, P30; ADR 0020 E5b |
| `ExtensionBuildFailed` | Type-checking or bundling fails for a reason no other identifier names | P8 |
| `ExtensionSchemaMismatch` | Only where `05` S4c records a schema record: the record contradicts the committed generated output; a difference from the live backend is never this error | P46; `05` S4c |
| `ExtensionArtifactMissing` | The build manifest lacks or misstates an extension in the build list or its provenance | P12, P46 |
| `ExtensionRuntimeFailure` | A contribution throws at runtime and its error boundary reports it (diagnostic, not security) | P18 |

A build refusal produces no deployable artifact, so the previously deployed artifact stays in place. No
deployment-time refusal exists. No message contains a secret, session value, hash, digest, or message body.

## Additional dependencies

None. No manifest exists, and this document selects no build tool, package manager, bundler, loader, CSP library,
Markdown parser, sanitizer, or test framework; Vue is confirmed (OPS-1). The generator (API-1), Markdown renderer
(MSG-10), and E4b build tooling are delegated choices pinned where they are implemented (DOC-2), not here.

## Testing

All tests are hermetic: no external network, no wall-clock sleeps, no order dependence. Build tests run in a
temporary directory outside the repository, resolve only from a pre-populated cache or local stub registry, and
never publish. Browser tests use an in-process local server and headless browser against a test fixture; no test
writes to real user data or configuration, calls npm or PyPI, or starts a broker. Extension code in tests is a
clearly marked, unpackaged fixture. Tests that need a host at another interface version (T3, T4) build against a
test-only host stub exposing that version's public API, generated in the temporary directory, never a published
host. Browser-storage and close-code tests use a stub backend in the same process. Every case is
**determinable**; delegated details (E2d, E4b, `05` S4) are
fixed by the stage that chooses them.

1. **T1 — A compatible extension composes at build time.** Host plus a fixture (once as an npm package, once as a
   local directory, both in the build list) declaring `interfaceVersion` 1; build in a temp directory. Expect the
   entry in the artifact, the build manifest recording each `id`, `version`, and `interfaceVersion`, the host
   interface version, provenance, and the schema record if `05` S4c records one (P12), and no runtime fetch of the extension. *Determinable* (ADR 0020 E1b, E2b).
2. **T2 — An incompatible interface major is refused.** Host supports major `M`; fixture declares `M + 1`. Build
   fails with `ExtensionInterfaceIncompatible` naming both versions; no artifact. *Determinable* (P8, P41; ADR
   0020 E3a).
3. **T3 — An additive minor does not break an older extension.** Fixture developed against host stub `1.m`; host
   stub `1.(m + 1)` adds an unused optional field or service. Extension still builds; the build manifest records
   host interface `1.(m + 1)`.
   *Determinable* (P42; ADR 0020 E3a).
4. **T4 — A removed or renamed surface is a major change.** Fixture declares `M` and uses a surface deprecated in
   host stub `M` and removed in stub `M + 1`; it builds against `M`, and the build against `M + 1` fails with
   `ExtensionInterfaceIncompatible`, never a silent drop. *Determinable* (P43, P44; ADR 0020 E3b).
5. **T5 — Duplicate and malformed extensions are rejected.** Two fixtures with one `id`; two contributions with
   one id; one fixture with no `entry` module; one whose manifest omits `interfaceVersion`: `ExtensionDuplicate`
   (twice), `ExtensionEntryPointMissing`, `ExtensionManifestInvalid`; no partial artifact. *Determinable* (P8;
   ADR 0020 E2b, E6c).
6. **T6 — The bundled frontend works, and the release source builds with extensions.** Build the backend package
   in the temporary directory (never published) and inspect it: it carries the prebuilt assets and their build
   manifest and no frontend source or build scaffold; serving those assets from the in-process server with no
   extensions works unchanged. From a copy of the repository's frontend source at the same revision, a build with
   a fixture in the build list succeeds, and its build manifest records the same host release version as the
   bundled one. *Determinable* (P10, P12; ADR 0020 E1a as revised by ADR 0023).
7. **T7 — Adding or removing an extension is a rebuild.** Add to the build list and rebuild: new artifact contains
   it; remove and rebuild: old artifact unchanged, new one lacks the entry; no in-product, remote, or flag-based
   enable path exists. *Determinable* (P7, P14; ADR 0020 E4a).
8. **T8 — No remote code loader.** Serve the production artifact with network disabled and the O3e CSP header:
   it renders and the navigation contribution runs without fetching any script, module, manifest, or plugin; an
   injected remote script tag in a fixture is blocked by the CSP and reported as a violation. *Determinable* (P6,
   P9; ADR 0020 E5b).
9. **T9 — Builds and artifacts contain no secret.** Scan artifact, source maps, build logs, and package metadata:
   no database or bootstrap credential, session value, handshake credential, deployment origin list, or
   production-marked secret fixture. *Determinable* (`06` P7; P13).
10. **T10 — A build-internal incompatibility is refused at build; version skew is not.** A build with an
    unsupported interface version fails with `ExtensionInterfaceIncompatible` and emits no artifact, leaving the
    previous output directory unchanged. An artifact whose release version differs from the stub backend's is
    served, its requests are not refused, and it shows the "please reload" banner. No deployment-time check runs.
    *Determinable* (P46; ADR 0020 S1c).
11. **T11 — An extension cannot exceed the account's authority.** A fixture offers member removal to a
    non-administrator (its visibility predicate forced true); the backend refuses, nothing changes, and the
    extension shows the refusal. *Determinable* (ADM-12; P3 to P5).
12. **T12 — The session cookie is unreadable to extension code.** In a signed-in session a fixture reads
    `document.cookie` and storage: the session value is absent, and a state-changing request through the host
    request service carries the synchronizer token from the session-read response. *Determinable* (AUTH-7,
    AUTH-8; ADR 0021 A1d).
13. **T13 — The CSRF defence is not bypassed.** A fixture's state-changing request without the token is refused
    with no state change; through the host request service it succeeds; the cookie stays `HttpOnly`.
    *Determinable* (AUTH-8; P27).
14. **T14 — The artifact runs under the specified CSP.** Serve host plus a navigation fixture with the exact O3e
    policy: no violation is reported. A fixture needing inline script, an inline style, or `eval` fails the build
    with `ExtensionCspIncompatible`; no relaxation route exists. *Determinable* (P30; ADR 0020 E5b).
15. **T15 — Raw HTML is not rendered by an extension.** A message with raw HTML and a script-like payload,
    fetched by a fixture through the host request service and shown through the host renderer, is escaped text,
    never executable markup. *Determinable* (MSG-10; ADR 0020 M6a, M6e).
16. **T16 — No backend operation or event type is added.** Inspect the OpenAPI schema and the extension output:
    no operation, path, event type, frame, role, permission, or error identifier was added. *Determinable* (P3,
    P37; "No backend extension API").
17. **T17 — The host request service is typed by the generated contract.** A fixture calls an operation through
    the host request service with a field the generated request type lacks, and another reads a response field the
    generated type lacks: both builds fail with `ExtensionBuildFailed` naming the field; a fixture using only
    generated fields builds. The public API's request types are the generated ones (type-identity check), not
    copies. *Determinable* (`05` P17; P36, P37).
18. **T18 — Schema/output drift fails the build.** Change the schema without regenerating the committed output:
    API-1's drift check fails and names the drifting files; it passes after regeneration. Only if `05` S4c records a
    schema record: a record contradicting the committed output also fails with `ExtensionSchemaMismatch` naming
    both. Compares same-build schema and output only, not a later backend (T29). *Determinable* (P46; API-1).
19. **T19 — Provenance is recorded and checked at build.** Two builds with different extension sets: each build
    manifest lists every extension's name and version; a build whose manifest step is made to omit or misstate one
    entry (injected fault) fails with `ExtensionArtifactMissing` and emits no artifact. *Determinable* (P12, P17; ADR 0020 E5a).
20. **T20 — Contribution failure is reported without claiming containment.** A throwing contribution shows its
    error boundary and logs to the console while other contributions and the host keep working; a fixture
    blocking the event loop or mutating the DOM outside its component is not claimed to be contained.
    *Determinable* (P18; ADR 0020 E6a, E9c).
21. **T21 — The host keeps identifiers opaque.** The public API types every identifier as an opaque string and
    exports no function that parses, constructs, or derives an instance from one. A fixture takes a server
    identifier from the contribution context and a message identifier from a list response and passes both back
    through the host request service; the stub backend receives byte-identical values. *Determinable for the host
    API's shape* (`05` P3; `08` FDN-13); wire format is `01` Q4a's (chosen at `03` stage 1).
22. **T22 — Removal is by rebuild.** Remove an extension from the build list and redeploy: no code, provenance
    entry, or "About" listing remains; no runtime disable path exists. *Determinable* (P14; ADR 0020 E9a).
23. **T23 — Disallowed schemes stay inert and images do not load.** A message with a `javascript:` link, an
    approved `https` link, and image syntax with an `https` URL and with a disallowed URL, shown through the host
    renderer: the disallowed link renders as its literal source text, the approved link navigates, the allowed
    image renders as a link labelled with its alt text, the disallowed image is inert, and no image request is
    made. *Determinable* (MSG-10; ADR 0020 M6b, M6c).
24. **T24 — DMs and previous versions follow the same policy.** A DM and a previous version containing raw HTML
    and a disallowed link, fetched by a fixture through the host request service with an account allowed that
    content and shown through the host renderer: no executable markup, no navigable disallowed link; an account
    without access gets the backend refusal. *Determinable* (MSG-10; ADR 0020 E6d).
25. **T25 — One-origin `/api/v1` contract.** In the single-origin deployment a fixture uses the host request
    service: requests are same-origin under `/api/v1` with no CORS or split-origin configuration.
    *Determinable* (OPS-2, API-2; P36, P47).
26. **T26 — The navigation point follows its contract.** Three fixtures contribute entries with orders 2, 1, 1
    (ids `b`, `c`, `a`): entries appear in the order `a`, `c`, `b`, each with its label and icon (one host icon,
    one SVG component), each keyboard-reachable with an accessible name, and selecting one renders its component
    in the main pane. A predicate returning true only for administrators shows its entry to a server
    administrator and hides it from a member; the predicate receives only the administrator flag. Documentation
    names the point and interface version 1. *Determinable* (EXT-2; ADR 0020 E6a, E6c).
27. **T27 — A navigation contribution adds no route, permission, or operation.** Inspect artifact and backend
    contract with a navigation fixture and make the request its entry triggers: no backend operation, path,
    permission, role, or event type was added and the request is authorized as the signed-in account.
    *Determinable* (EXT-2, EXT-3; P3, P4, P24, P37).
28. **T28 — Revocation closes; lost access filters.** With an extension loaded on the host WebSocket: revoking or
    ending the session closes the connection without waiting for revalidation or delivery, and an expired session
    is closed by the revalidation that detects it within 30 seconds with the same close code; losing access to
    one server instead stops only that server's events while other streams, including DMs, continue.
    *Determinable* (WS-8, WS-9, RT-6; ADR 0020 A23a); the close-code value is delegated (`02` A23c).
29. **T29 — An older frontend works against an additively upgraded backend.** Artifact generated from schema A;
    the stub backend serves schema B with only additive changes in `/api/v1`. Nothing refuses it, its requests
    succeed, and it passes its own drift check. Non-additive changes are not asserted.
    *Determinable* (API-2).
30. **T30 — Installed extensions are disclosed.** Build with two fixtures and sign in as a member: the "About" page
    lists both extensions' names and versions from the build manifest; with none installed it lists none.
    *Determinable* (ADR 0020 E5c).
31. **T31 — Extension storage is cleared at sign-out.** A fixture writes `localStorage` and `sessionStorage` keys
    under `concord.ext.<id>.`; a key `concord.ext.gone.x` stands for a removed extension; the host writes an
    unrelated key. On sign-out every `concord.ext.` key, `gone` included, is removed and the host key follows the
    host's own rule; no host storage service is exposed. *Determinable* (P35, P49; ADR 0020 E7a).
32. **T32 — Every session end clears extension storage before the next account.** Seed `concord.ext.` keys as in
    T31, then in separate cases: (a) the stub backend answers a request with `SessionRequired`; (b) it closes the
    WebSocket with the revoked/expired-session close code (value per `02` A23c); (c) the session is expired with no
    tab open, then a different account signs in. In (a) and (b) the keys are gone before the host shows the
    signed-out view; in (c) they are gone before the new account's view loads, and a fixture running as the new
    account reads none of them. *Determinable* (P49; ADR 0020 E7a).
33. **T33 — Unknown points and internal imports are refused.** A fixture whose `contributes` names `routes`, and one
    importing a host module outside the public API entry: the builds fail with `ExtensionPointUnknown` and
    `ExtensionImportForbidden`, each naming the extension and the point or module; no artifact. *Determinable* (P19,
    P23).
34. **T34 — Each CSP detection rule fails the build.** One fixture per P30 rule — inline event-handler attribute,
    `new Function`, string `setTimeout`, a component with a string `template` option, a remote `import()` URL, and
    runtime `<style>` injection: each fails with `ExtensionCspIncompatible` naming the rule; the host's own artifact
    passes the scan. *Determinable* (P9, P30).
35. **T35 — `interfaceVersion` format.** Manifests with `"1"`, `0`, `-1`, `1.5`, and `"1.0"` fail with
    `ExtensionManifestInvalid`; `2` on a major-1 host fails with `ExtensionInterfaceIncompatible`; `1` builds.
    *Determinable* (P40, P41).
36. **T36 — The public API is the P20 catalogue.** Enumerate the public entry's exports: exactly the navigation
    contribution types, the contribution context type, the host request service, the host renderer, and the
    generated types; no lifecycle, session, or connection hook. A mounted fixture component receives the account
    identifier, the current server identifier (`null` in a DM view), and the administrator flag (`false` in a DM
    view), and nothing else; the host renderer given raw HTML returns escaped rendered output, not an HTML string.
    *Determinable* (P20, P22, P34).

The agent cases run against the stub backend, which serves the `05` agent operations and sends scripted agent
frames; no agent runs and no model is called.

37. **T37 — Agent replies are badged and limited.** A page with a reply from agent `x` and one from a removed agent
    `z`: both show the display name and "Agent" badge, `z` also shows "removed", and each reply link leads to its
    tagging message; after the stub reports the tagging message deleted, the link leads to the "Message deleted"
    placeholder. No edit control is offered; the delete control appears for a server administrator and for the
    tagging user and for no other member. A reply holding raw HTML renders it as escaped text. *Determinable*
    (AGT-9, AGT-12; P50; `09` P21).
38. **T38 — External agents are badged everywhere they are listed or suggested.** With internal agent `x` and
    external agent `y` assigned: the channel's agent list, the administrator's registered-agent list, and the `@`
    suggestions show "External" for `y` only; `y`'s details name its provider and each destination with its mark; a
    member who is not an administrator is offered no add or remove control; a DM composer offers no suggestions.
    *Determinable* (AGT-3, AGT-13, AGT-20; P50).
39. **T39 — The first-use notice gates the send.** A user who has not acknowledged `y` sends `@y hello`: the notice
    appears, naming `y`'s external provider and destinations and the deletion caveat, and no send request is made;
    cancelling keeps the draft and sends nothing; acknowledging records it and then sends. When the stub then
    refuses a send with `AgentDisclosureNotAcknowledged`, the notice is shown again. A tag of internal agent `x`
    shows no notice. *Determinable* (AGT-13, MSG-11; P50; `09` P16).
40. **T40 — The working indicator clears on the first signal.** Three cases under an injected clock, each starting
    with `agent.working`: (a) `agent.idle` arrives; (b) the reply's `message.created` arrives; (c) nothing arrives
    before the expiry. The indicator shows without content and clears at (a), at (b), and exactly at the expiry in
    (c). After a reconnect with no new frame, no indicator is shown. *Determinable* (AGT-18; P50; `09` P14).
41. **T41 — Failure notices are transient and private.** On `agent.failed` with reason `usage_limit`, the tagging
    user sees the failure notice and nothing is added to the channel; after a reload it is gone, and no browser
    storage holds it. *Determinable* (AGT-14; P50; `09` P19).
42. **T42 — The run-record page follows its readers.** The stub backend holds run records for servers S and T. An
    instance administrator who is a member of neither sees both servers' records; an administrator of S only sees
    S's; a member who administers no server is offered no link, and visiting the page shows the `Forbidden`
    refusal. Each row shows only the `09` P17 fields with its tool calls, and no edit, export, or delete control
    exists. *Determinable* (AGT-17, AGT-22; P51).
43. **T43 — A changed external set re-shows the notice.** The stub serves `y`'s details with fingerprint F1, and
    the user opens `y`'s notice; the stub then changes `y`'s external set to fingerprint F2 and refuses the
    acknowledgement carrying F1 with `AgentDisclosureChanged`. The host sends no message, re-reads `y`'s details,
    and shows the notice naming the new provider or destination; acknowledging it sends F2, which succeeds, and the
    message is then sent. *Determinable* (AGT-24; P50; `09` P16).

## Acceptance criteria

- [ ] Extension code is described as trusted, build-time, and unsandboxed; no isolation or capability enforcement
  is claimed; no runtime loading, remote script, registry install, in-product installer, or enable flag exists.
- [ ] The EXT-2 floor is implemented as the five-field manifest and the ADR 0020 E6a navigation contract;
  interface or build-internal incompatibility fails the build, version skew shows the reload banner instead, and
  the build manifest records the P12 provenance (T10, T18, T19, T26, T29, T35).
- [ ] The public API is exactly the P20 catalogue, with no lifecycle hooks; unknown points and internal imports
  fail the build (T33, T36).
- [ ] No backend extension surface is implied (EXT-5); an extension adds no operation, event, role, permission,
  migration, or hook, has no separate identity, and cannot supply authority fields (T16, T27).
- [ ] Extensions use the generated `/api/v1` contract only through the host request service from one origin
  (API-1, API-2, OPS-2; T17, T25).
- [ ] Client controls and visibility predicates are affordances and backend refusals are surfaced (T11).
- [ ] AUTH-5, AUTH-7, AUTH-8, and WS-1 to WS-9 are not relaxed or bypassed; revocation closure and resource
  filtering stay distinct (T12, T13, T28); password change and session ending remain account operations.
- [ ] The artifact runs under the ADR 0020 O3e CSP with no relaxation route, templates are precompiled, and each
  P30 detection rule fails the build (T8, T14, T34).
- [ ] Rendering goes through the host renderer or escaped text under MSG-10 and M6; bodies are stored as source
  text; no extra rendered copy is stored (T15, T23, T24).
- [ ] Documentation warns that extensions read everything the user can, DMs included, and that extension copies
  are outside Concord's deletion guarantee; the "About" page lists installed extensions (T30); the extension
  storage namespace is cleared at every session end and before the next sign-in (T31, T32).
- [ ] Identifiers are opaque; no federation, discovery, or cross-instance call is added (T21).
- [ ] The host's agent surfaces follow P50: badges and the removed marker, agent lists and details, tag suggestions,
  the first-use notice with its fingerprint check, the working indicator, and failure notices (T37 to T41, T43); the
  run-record page follows P51 (T42).
- [ ] Audit records are written by the backend with the action (AUD-3, AUD-4), never by an extension.
- [ ] Delegated choices (E2d, E4b, E8c, generator, renderer) are pinned and recorded where implemented.
- [ ] Every test above passes hermetically.
- [ ] The dev plan keeps discrete stages, none authorizing implementation before the user asks.

## Open questions

Answered by ADR 0020: E1a (as revised by ADR 0023), E1b, E2a–c, E3a, E3b, E4a, E5a–c, E6a–d, E7a, E7b, E8a, E9a–d.

Answered by ADR 0016 (sub-items dropped): E3's starting version (EXT-2), E2's existence of a versioned manifest
(EXT-2), E8's split-origin/CORS question (OPS-2).

### Deferred until after the first release

- **E8b** — Whether a later extension may display or act on entities from another instance, and what the v1
  interface must avoid so federation needs no redesign (`08` F12, FDN-13); answered with federation (ADR 0020; ARCH-7).

### Delegated to the implementer (DOC-2)

- OpenAPI-to-TypeScript generator, version, and command used for extension types — must produce deterministic,
  committed, CI-checked output (API-1).
- Markdown renderer or sanitizer and version used by the host renderer extensions share — must enforce MSG-10 and
  the M6 rules and take on its security updates.
- Choices made here under DOC-2 and recorded with the implementation: the `interfaceVersion` integer form (P40),
  the predicate's `false` outside a server and the contribution context (P22), the CSP detection rules (P30),
  the `concord.ext.<id>.` storage prefix (P49), the agent notice and failure wording and tag-suggestion
  matching (P50), and the run-record page's filters and layout (P51).

### Delegated by ADR 0017

Delegated under DOC-2 (ADR 0017). Each choice must meet the constraint stated with it and is recorded with the
implementation's pinned dependencies.

- **E2d** — Manifest serialization (file name, JSON versus typed module), entry-module convention, import
  specifier, and package layout, within ADR 0020 E2a/E2b and P19; the public-API import specifier must resolve
  inside a build from the release source without any published host package (ADR 0023).
- **E4b** — Frontend build tool, package manager, lockfile format, and composition mechanism (the build
  configuration's extension list feeding a scaffold-generated composition root or equivalent), provided P6 to P13
  and P46 hold and the build is offline-capable and locked.
- **E8c** — If `05` S4c records a schema record, how an extension build obtains it, in the form S4c fixes; if not,
  E8c falls away and API-1's drift check is the only schema check.

## Dev plan

Implementation starts only when the user asks (DOC-1), and the document becomes `active` only through the
documented process.

1. **Trust boundary and interface freeze.** Record the unsandboxed model, the no-backend-extension rule, the public
   API boundary, the five-field manifest and its serialization (E2d), and the navigation point's contract (P22);
   add the build-time-only rule and build-manifest fields.
2. **Build composition and distribution.** Build-list inputs (npm package or local directory), composition root, offline
   resolution, manifest validation, unknown-point and internal-import checks, build manifest, committed generated-output
   boundary, the prebuilt assets the backend package bundles (`06` stage 1's ADR 0023 amendment), and the documented
   build from the release source deployed in place of them (P10; `06` P62); pin the delegated generator (API-1) and E4b
   tooling. Tests T1, T5, T6, T9, T19, T33, T35.
3. **Compatibility checks at build.** `interfaceVersion` major check, API-1 drift check (and the schema-record
   check only if `05` S4c records one), run in every frontend build, the operator's build from the release source
   included (P46), the reload banner for version skew, and error identifiers; serve same-contract artifacts after
   additive backend changes. Tests T2 to T4, T10, T18, T29.
4. **Public API and the navigation point.** The P20 catalogue, the host request service, the contribution context,
   ordering, the visibility predicate, per-contribution error boundaries, and accessibility. Tests T11, T17, T20,
   T21, T25 to T28, T36 (renderer case after stage 5).
5. **Security and content guards.** No-remote-code rule, the O3e CSP and the P30 detection rules, `HttpOnly` and
   CSRF non-bypass, MSG-10 and M6 through the host renderer with the delegated renderer pinned, and P49 storage
   clearing at every session end. Tests T8, T12 to T15, T23, T24, T31, T32, T34.
6. **Operations, removal, and acceptance.** "About" page, console failure reporting, operator warning, upgrade
   guide listing interface changes, removal documentation, and the acceptance pass. Tests T7, T16, T22, T30 and
   the acceptance criteria.
7. **Host agent surfaces.** The P50 components and the P51 run-record page against the `05` agent operations and
   frames, built as `09` stage 8. Tests T37 to T43.
