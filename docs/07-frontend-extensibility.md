---
status: proposed
description: Defines the first-release frontend extension boundary — the trusted build-time model, the confirmed v1 extension API (a versioned manifest and at least one documented navigation contribution point) and source-level-only backend boundary, API and permission limits, and the versioning, security, distribution, Markdown, and federation interactions it records, with the open details marked.
---

# 07 Frontend extensibility

## Purpose

Area 7 of the planned specification set. It defines how the deployable Vue frontend package is extended with
trusted operator code, where extensions sit relative to the browser, the session, the backend API, and message
content, and how an extension's interface version is recorded and checked. It builds on ADR 0016 and the
proposed `01` to `06`, and authorizes no implementation (DOC-1).

Decisions are cited by ADR 0016 ID. `P<n>` is this document's proposal, not approved policy; `E<n>` is an open
question listed under "Open questions". `Q`, `A`, `R`, `M`, `S`, `O`, and `D` identifiers belong to `01` to `06`.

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
- ARCH-1, OPS-1 — separate frontend build artifact; Vue frontend as an extendable npm package.
- API-1, API-2 — generated, committed, CI-checked TypeScript; `/api/v1` with additive changes only, so builds
  not produced together stay compatible within one contract version (`05`, "Versioning and compatibility").
- OPS-2 — single public origin behind a TLS-terminating proxy; no split-origin or CORS deployment.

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
privacy, and federation; build, deployment, and runtime failures an operator must see.

Out of scope: implementing anything; a backend plugin system or backend extension points, extension-supplied
routes, events, roles, permissions, or migrations (`03` R1); client-side permission enforcement; the HTTP and
WebSocket contract's open details (`05` S1, S2, S4 to S6); package names, configuration keys, and proxy, TLS,
health-check, and observability settings (`06` O1 to O3, O7); exact Markdown syntax, display, highlighting,
stored form, rendering location, and length limits (`01` Q14; `04` M6); remaining session, CSRF-token, origin,
revalidation, and password-change mechanics (`02` A1, A15, A20 to A23); audit retention, readers, and
field set (`02` A18; `06` O7); federation (area 8); file uploads, voice, video, horizontal scaling, runtime
plugins, and GitLab SSO (ARCH-6, ARCH-7); signing, attestation, review process, marketplace, or discovery (E5
may decide whether any exist; none is proposed).

## Terms

| Term | Meaning |
| --- | --- |
| **Host** | The Concord frontend application and its build, before any extension is added. |
| **Extension** | Trusted code compiled into the host artifact at build time; never fetched or installed at run time. |
| **Extension package** | A source package or local build input contributing an extension; its form is E1's. |
| **Build-time composition** | Resolving, checking, and compiling extensions into the artifact; the only supported composition point. |
| **Public extension API** | The documented, versioned surface an extension may import and call; everything else is internal. |
| **Extension point** | A named contract where the host invokes extension code. v1 has at least the navigation contribution point (EXT-2); the rest is E6's. |
| **Manifest** | The versioned declaration an extension ships, naming the interface version it targets (EXT-2); fields and format are E2's. |
| **Extension interface version** | The public API version an extension targets; the compatibility key. First version v1. |
| **API schema version** | The OpenAPI schema the generated client came from; record form (version or hash) is `05` S4's. |
| **Capability declaration** | Manifest metadata saying an extension uses a service or point; review aid, never an enforced permission. |
| **Trusted** | The operator runs the code with the page's privileges; not a claim that it is safe, reviewed, signed, or isolated. |
| **Rebuild** | Producing a new frontend artifact after changing the host, an extension, or generated types. |

## What is fixed, proposed, delegated, and open

| Area | Confirmed | Proposed | Delegated (DOC-2) | Open |
| --- | --- | --- | --- | --- |
| Extension model | EXT-1, EXT-2, EXT-5 | Build is the only composition point; rebuild required (P6, P7) | — | E1, E2, E6 |
| Trust | EXT-1, EXT-3 | No isolation claimed; provenance recorded (P1, P2) | — | E5 |
| Distribution | OPS-1 | Extendable path needs source or scaffold (P10) | — | E1; `06` O1 |
| API boundary | API-1, API-2, EXT-3 | Generated client only; no new operations or events (P36, P37) | Generator (API-1) | E2, E6, E8; `05` S1, S2, S4, S5 |
| Compatibility | EXT-2, API-2 | Semver within v1; refusal only for genuine incompatibility (P41, P46) | — | E3; `05` S1, S4 |
| Lifecycle | EXT-1 | Install, upgrade, remove by rebuild (P14) | — | E1, E4, E9 |
| Content and privacy | MSG-10, MSG-4, MSG-5 | Host renderer only; no extra durable copies (P33 to P35) | Markdown renderer (MSG-10) | E7; `01` Q14, Q16; `04` M6 |
| Security headers | none; no CSP exists | Strict-CSP-compatible default (P30) | — | E5; `06` O3 |
| Origin | OPS-2 | Host client and one origin only | — | `05` S6; `06` O3 |
| Federation | ID-1, ARCH-7 | Opaque identifiers; no cross-instance calls | — | E8; `01` Q4 |

## Trust boundary

An extension runs with the host page's privileges — not in a worker, iframe, separate origin, or capability
sandbox. This follows from EXT-1.

**P1 — No isolation or sandboxing is claimed.** The host provides a documented interface and build checks, not
a security boundary. A determined extension can read and change the document and every page-readable value;
read any content the signed-in account can display, including DMs and history it was never "given"; make HTTP
and WebSocket requests with the account's session (subject to backend authorization and CSRF); copy content to
storage, logs, or external services; consume resources or break the page. API structure and build rejections
are review aids, not sandbox controls.

**P2 — A build record is provenance, not verification.** No signature, allowlist, sandbox, or permission system
is approved (E5). Until E5 is answered, the operator's trust decision is the control.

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
its transitive dependencies run in every user's browser with that user's authority. Operator documentation must
say so and must not present an extension as safe because it passed a build check.

## Build-time distribution and lifecycle

**P6 — Extensions are build inputs.** The build resolves, validates, type-checks, and compiles them. The runtime
never discovers, fetches, or executes a plugin from a registry, URL, manifest endpoint, query parameter, or user
storage.

**P7 — The build is the only composition point.** Adding, removing, enabling, or disabling an extension means
changing build inputs and rebuilding. A build-time flag may gate code already in the artifact; whether any flag
exists is E4's.

**P8 — The build validates what it can.** An unknown extension point, duplicate identifier, missing entry
module, invalid manifest, incompatible interface version, or failed type check fails the build; it never warns
and continues.

**P9 — A trust label does not make remote code loading acceptable.** Injected script tags, runtime URL imports,
and `eval`/`new Function` loading code from outside the artifact defeat the model. P30 makes this visible; E5
sets enforcement strictness.

**P10 — The supported extension path needs build inputs.** Either the published package carries source and a
build scaffold, or operators build from the repository; a prebuilt-only package must document that (`06` P3,
Risk 6; `06` O1).

**P11 — The extension build is offline-capable and locked.** Resolution uses a lockfile or pre-populated cache,
not a public registry. Package manager, lockfile, and scaffold are E1/E4's.

**P12 — The artifact records what it contains:** host package version, extension interface version, each
extension's identifier and version, the API schema record `05` S4 settles, and generated-output provenance
(`05` P14, P17; `06` P4). The deployment check verifies the record against itself and the host's supported
interface and compares the contract version with the backend's; it does not require schema identity (P46).

**P13 — The build carries no secrets or user data.** Artifacts, logs, and metadata contain no database or
bootstrap credential, session value, customer content, deployment origin list, or extension secret (`06` P7).
Browser-delivered code cannot keep a secret.

**P14 — Lifecycle is rebuild and redeploy.** Install, upgrade, and removal change build inputs and rebuild;
rollback deploys the previous compatible artifact or rebuilds without the change (P47). No in-product installer,
runtime enable screen, or remote update channel.

**P15 — Removal is not data deletion.** Data an extension wrote to browser storage, a remote service, or another
copy survives the rebuild and cannot be inventoried by the host (E7).

**P16 — An extension is upgraded with the frontend.** It creates no separate deployment channel; upgrade order and
contract comparison remain `06` P48 and `05` S1/S4's.

**P17 — Invalid or incompatible extensions fail before exposure** with `ExtensionInterfaceIncompatible`,
`ExtensionManifestInvalid`, `ExtensionSchemaMismatch`, or the relevant build error, and never silently omit an
extension from a complete-looking page.

**P18 — Runtime failures are contained where possible.** The host may wrap extension points in error boundaries
and report failures. That is availability, not isolation; no test may claim a malicious extension is contained.

## Extension interface and API boundaries

### Public API

**P19 — One documented, versioned public API.** Imports from host internals, private modules, generated
internals, or undocumented DOM selectors are unsupported, and the build rejects them where detectable. Import
specifier and package layout are E2's.

**P20 — The public API is narrow.** It exposes extension point contracts, host services, the generated client and
types, and lifecycle hooks. It does not expose the session credential, server-only configuration, password
hashes, session digests, or another account's data beyond what the account may see. The synchronizer token is a
page-readable defence value, not a server secret (AUTH-8; `05` P8).

**P21 — The API does not promise secrecy from the extension.** A value the host uses is generally reachable by
trusted code; narrowness reduces coupling, not exposure.

**P22 — An extension point is exposed only with a complete contract:** inputs, outputs, error behaviour, lifecycle
and ordering, multi-extension conflict resolution, accessibility, and whether it receives sensitive content. The
navigation point (EXT-2) is required to exist; its contract is E6's.

**P23 — Further surfaces are illustrative only.** Routes, extra navigation or panels, message renderers or
actions, composer actions, settings panels, and sign-in/sign-out/connection hooks are E6 candidates; none is
approved and none may be cited as such.

**P24 — No extension point bypasses backend authority or content policy** (EXT-3): it cannot grant a permission,
invent a request field, bypass the generated client, CSRF, or the handshake, or render content outside MSG-10 and
the `01` Q14 / `04` M6 choices.

### Permission boundaries

**P25 — No client-side permission system.** An extension cannot make a control authoritative or assign a role.
Whether a backend build-time extension may add permissions is `03` R1's.

**P26 — Declared capabilities are not enforced.** The build may compare declarations with imports; a mismatch is a
review finding, not a control, and no test may claim otherwise.

**P27 — Backend calls go through the host's API client by default.** It carries the cookie without reading it,
applies the CSRF token (`02` A1 mechanics), decodes the error envelope (`05` S2), and follows `/api/v1` (`05`
P19). Hand-rolled requests obey the same contract and get no privileged path.

**P28 — An extension must not read, copy, or re-send the session cookie,** use the CSRF token except through the
host client, relax `HttpOnly` or `Secure`, or put a credential in a URL, storage, or log (AUTH-5, AUTH-7,
AUTH-8).

**P29 — No separate WebSocket authentication path.** Extensions use the host's connection. A second connection is
unsupported; if opened anyway, WS-1 to WS-9 and AUTH-5 apply in full and it gains no exemption.

### CSP and content injection

No specification selects a Content Security Policy (`02` A1; `06` O3); this document does not choose one.

**P30 — The default build is strict-CSP compatible.** Host and extension output must not require
`unsafe-inline`, `unsafe-eval`, remote script, or a weakened `script-src`. A required relaxation is reported and
the default is to reject the extension, not weaken the deployment. Exact policy and reporting are E5's.

**P31 — CSP is not a sandbox.** It limits injected script and some exfiltration, but bundled code still reads the
DOM, makes allowed requests, and copies content (P1).

**P32 — No script from message content.** Message content is untrusted: never passed to `innerHTML`, an evaluating
template compiler, `eval`, or an equivalent sink, and never inserted into a URL outside `http`, `https`, or
`mailto` (MSG-10). Exact disallowed-link display is `04` M6's; the safe fallback is escaped text (`04`,
"Markdown boundary").

### Markdown and rendering

**P33 — Message bodies stay source text in this proposal.** Stored form is `04` M6's (source text is the `04` P14
candidate, not adopted). An extension must not store a rendered message as the message or create a second
rendered copy a later sanitizer fix would not reach.

**P34 — Extensions use the host renderer** (MSG-10) or display escaped text. An extension must not ship its own
Markdown parser unless E6 defines a renderer contract that still applies MSG-10 and the M6 choices.

**P35 — Message content is not retained outside the host's storage contract.** Extensions must not write bodies,
DM contents, or previous versions to browser storage, logs, analytics, or remote services beyond the host's
documented storage service. This binds reviewed code, not a guarantee: an extension copy is an independently
saved copy outside MSG-5, not an approved retention exception, and the documentation must say so (E7).

### API types and backend contract

**P36 — Extensions consume the generated contract** (API-1) through the host request client or service (`05` P16
to P21; E8), with no hand-maintained duplicate types. A generated type is not an authorization promise.

**P37 — A frontend extension adds no API operation or event type,** cannot expose an unsupported route through the
host client, and cannot rely on fields the schema lacks; unknown fields are rejected (`05` P6).

**P38 — OpenAPI does not model the WebSocket protocol.** If E6 and E8 approve a live-event point, extensions use
the host WebSocket client and the separately defined event types (`05` P20, P26). Whether extensions consume
events in the first release is not decided here.

### No backend extension API

EXT-5 governs. This document defines no backend hook, contributed route, permission, role, or event type,
extension migration, plugin registry, or backend-read manifest. Source-level backend changes are neither
specified nor authorized here; any such interface needs its own specification and decision.

## Versioning and compatibility

**P39 — Four versions meet at an extension.**

| Version | Identifies | Owner |
| --- | --- | --- |
| Host version | The deployed frontend package/build; diagnostic and support only | `06` O1 |
| Extension interface version | The public API targeted; the compatibility key; first v1 | E3 |
| API schema version or hash | The OpenAPI contract the generated client came from | `05` S1, S4 |
| Extension version | The extension's own release, not the API it targets | E1 |

**P40 — The manifest declares the interface version (EXT-2) and the API schema it was built against.** The schema
value's form is `05` S4's. A missing interface version makes the extension invalid. The schema record is checked
for consistency with the generated output, not equality with the running backend (P46).

**P41 — Semantic versioning within v1, subject to E3.** A host accepts an extension whose declared major equals
its supported major and whose version is not newer than the host provides; patch and additive minor differences
are compatible.

**P42 — Additive changes are minor.** An optional point, field, service, or ignorable event type must not break an
extension built against an earlier minor.

**P43 — Removal, renaming, or semantic change is major.** That includes signature or required-input changes,
lifecycle or error-behaviour changes, and optional inputs becoming required; a major change never silently
reinterprets an old extension.

**P44 — Deprecation has a stated window** naming the replacement; length and whether the first release promises
one are E3's.

**P45 — No runtime negotiation.** No fallback to an older API or other point, no interpretation of a newer
manifest; incompatible extensions are refused.

**P46 — The deployment check verifies compatibility rules, not schema identity.** It checks the recorded host
version, interface version, extension identifiers, and generated-output provenance against the host's supported
interface (P12; `06` P4), checks the committed output matches the schema the artifact records, and compares the
recorded contract version with the backend's active `/api/v1` version. An artifact built against the same
contract version is served after additive backend changes (API-2). A genuine incompatibility — unsupported
interface version, different contract version, or a record contradicting its own output — is
`ExtensionInterfaceIncompatible`, `ContractVersionMismatch` (area 5's), or `ExtensionSchemaMismatch`, never a
warning.

**P47 — An extension does not widen frontend/backend compatibility.** It inherits the frontend's schema record,
cannot bypass the drift or interface checks, and does not make a non-additive backend change acceptable.

**P48 — The promise is source-level, not binary.** No ABI, bundle hash, or module identity is promised across host
versions; operators rebuild rather than copy old bundles forward.

## Interactions with other areas

| Area | Interaction | Still open |
| --- | --- | --- |
| Authentication and sessions | Acts as the signed-in account; cannot read the cookie or relax its attributes; uses the host client for CSRF; inherits WS-1 to WS-9; password change and session ending are account operations (P4, P27 to P29) | `02` A1, A15, A18, A20 to A23 |
| CSP and headers | Strict-CSP-compatible default; CSP is not a sandbox (P30, P31) | E5; `06` O3; `02` A1 |
| API types | Generated client under `/api/v1`; no duplicate types; no new operations or events (P36 to P38) | `05` S1, S2, S4, S5, S6 |
| Markdown and content | Host renderer only; source-text stored body proposed; no extra rendered copy (P32 to P34) | `01` Q14; `04` M6 |
| Privacy and deletion | Sees what the user sees; must not create durable copies; deletion cannot reach them (P35) | E7; `01` Q16; `04` M4 |
| Roles and permissions | No client-side permission or role contribution; declarations are review metadata (P25, P26) | `03` R1 to R3 |
| Packaging and operations | Build input; provenance recorded; no secrets in build (P6 to P13) | `06` O1, O2, O3 |
| Federation | Identifiers are opaque; no local-instance assumption, discovery, or cross-instance calls (`05` P3; T21) | E8; `01` Q4; area 8 |

The boundary can be reviewed before those answers; the affected extension path stays blocked until they are
settled. The v1 floor itself is blocked only on E2 and E6.

## Risks and requirements

Risks the confirmed model cannot close, and what any approved answer must provide.

| Risk | Requirements on an answer | Owner |
| --- | --- | --- |
| **Risk 1 — Trusted code can compromise every user who loads it** | Honest that code is unsandboxed and the operator accepts the exposure; no capability claim unless enforced outside the page; provenance without a safety claim; removal is rebuild-and-deploy | E5, E1, E4 |
| **Risk 2 — An extension build can weaken a future CSP** | Default targets no inline/eval/remote script; relaxation explicit, reported, operator-approved; CSP not described as isolation (P31); reconciled with AUTH-8 and OPS-2 | E5; `02` A1; `06` O3 |
| **Risk 3 — Supply chain** | Lockfile or controlled cache, recorded; documentation says trusting an extension trusts its dependency tree; no build secret exposed (`06` P7) | E1, E4, E5 |
| **Risk 4 — Client-side permission illusion** | Backend response is the outcome and refusals are surfaced; no point implies an ungranted permission; T11 | E5, E6 |
| **Risk 5 — Retention outside Concord-controlled storage** | Any host storage names its retention and clearing; extension copies documented as independently saved, not a retention period (MSG-5); no point receives history or DMs beyond the account's access | E7; `01` Q16 |
| **Risk 6 — Compatibility drift and rebuild burden** | Interface version declared, checked at build, verified at deployment; incompatible extensions refused by name; documentation says extensions rebuild with their frontend | E2, E3, E4 |
| **Risk 7 — Availability and performance** (one process, about 500 users; ARCH-2) | Error boundaries and failure reporting; documentation says an extension can degrade the page; no containment claim (P18) | E9, E4 |
| **Risk 8 — No CSP owner and no catalogue beyond the v1 floor** | E2 and E6 settle the manifest and navigation contract before exposure; further points wait for E6; E5 settles content policy with areas 2 and 6; no CSP or point claimed beyond EXT-2 | E2, E5, E6 |

## Configuration

No key is named here: every property depends on an open policy, and `06` P12 forbids naming a key first. Format,
namespace, and precedence are `06` O2's.

| Property | Policy owner | Key | Default when missing | Status |
| --- | --- | --- | --- | --- |
| Extension build inputs and order | E1, E4 | not named | none; no extensions | open |
| Supported extension interface version | E3; EXT-2 | not named | v1; range within v1 open | partly confirmed |
| Extension package contents and form | E1, `06` O1 | not named | none | open |
| Build-time enable flag | E4 | not named | absent; compiled code only | open |
| CSP and permitted script sources | E5, `02` A1, `06` O3 | not named | no policy selected | open |
| Extension storage namespace and retention | E7 | not named | no host storage service | open |
| Build cache and offline resolution | E4, `06` O1 | not named | none | open |

Requirements: a missing compatibility or build-input value never means "accept any extension" or "load from the
network"; an invalid value fails the build or deployment closed and never silently omits an extension.

## Errors

Build, deployment, or diagnostic identifiers — not HTTP statuses or API envelopes (`05` S2). All proposed.

| Error | Raised when | Source |
| --- | --- | --- |
| `ExtensionManifestInvalid` | Manifest missing, unparseable, or lacking a required declaration | P8, P40 |
| `ExtensionInterfaceIncompatible` | Targeted interface major or version unsupported by the host | P41, P46 |
| `ExtensionEntryPointMissing` | A declared point or entry module cannot be resolved | P8, P22 |
| `ExtensionDuplicate` | Duplicate extension identifier or point registration | P8 |
| `ExtensionPointUnknown` | Names a point the host does not expose | P8, P22 |
| `ExtensionBuildFailed` | Type-checking, bundling, or a build rule fails | P8 |
| `ExtensionSchemaMismatch` | Shipped generated output contradicts the same artifact's schema record; a difference from the live backend alone is not this error | P46; `05` S4 |
| `ExtensionArtifactMissing` | Artifact lacks a recorded extension or provenance entry it claims | P12, P46 |
| `ExtensionRuntimeFailure` | An extension point throws at runtime and the host reports it (diagnostic, not security) | P18 |

A build refusal produces no deployable artifact. A deployment refusal leaves the previous artifact in place and
reports the mismatch. No message contains a secret, session value, hash, digest, or message body.

## Additional dependencies

None. No manifest exists, and this document selects no build tool, package manager, bundler, loader, CSP library,
Markdown parser, sanitizer, or test framework; Vue is confirmed (OPS-1). The generator (API-1) and Markdown
renderer (MSG-10) are delegated choices pinned where they are implemented (DOC-2), not here. A later E1 to E9
answer that picks a tool records it here with an exact version.

## Testing

All tests are hermetic: no external network, no wall-clock sleeps, no order dependence. Build tests run in a
temporary directory outside the repository, resolve only from a pre-populated cache or local stub registry, and
never publish. Browser tests use an in-process local server and headless browser against a test fixture; no test
writes to real user data or configuration, calls npm or PyPI, or starts a broker. Extension code in tests is a
clearly marked, unpackaged fixture. Each case is **determinable** or **blocked by** a named question.

1. **T1 — A compatible extension composes at build time.** Host plus a fixture declaring a supported interface
   version; build in a temp directory. Expect the entry in the artifact, the record of identifier, version,
   interface version, and schema record (P12), and no runtime fetch of the extension. *Blocked by E1, E2, E4.*
2. **T2 — An incompatible interface major is refused.** Host supports major `M`; fixture declares `M + 1` or a
   newer version. Build fails with `ExtensionInterfaceIncompatible` naming both versions; no artifact.
   *Blocked by E3* (P8, P41).
3. **T3 — An additive minor does not break an older extension.** Fixture built for minor `m`; host adds an unused
   optional point, field, or service in `m + 1`. Extension still builds; artifact records the host interface.
   *Blocked by E3* (P42).
4. **T4 — A removed or renamed surface is a major change.** Fixture uses a point removed in the next interface
   version; build against the new host fails with a named incompatibility (or type error plus the check), never a
   silent drop. *Blocked by E3* (P43).
5. **T5 — Duplicate and malformed extensions are rejected.** Two fixtures with one identifier, one with no entry
   module, one whose manifest omits the interface version: `ExtensionDuplicate`, `ExtensionEntryPointMissing`,
   `ExtensionManifestInvalid`; no partial artifact. *Blocked by E2 for manifest fields* (P8).
6. **T6 — A prebuilt-only package states whether it can be extended.** Inspect the published artifact: it carries
   the source/scaffold the documented path needs, or its documentation says extension requires a repository
   build. *Blocked by E1 and `06` O1* (P10).
7. **T7 — Adding or removing an extension is a rebuild.** Add to inputs and rebuild: new artifact contains it;
   remove and rebuild: old artifact unchanged, new one lacks the entry; no in-product or remote install path.
   *Blocked by E1, E4* (P14).
8. **T8 — No remote code loader.** Start the production artifact with network disabled: it renders and extension
   points run without fetching any script, module, manifest, or plugin; an injected remote script tag in a
   fixture is reported where detectable. *Determinable for artifact inspection; blocked by E5 for the CSP rule*
   (P6, P9).
9. **T9 — Builds and artifacts contain no secret.** Scan artifact, source maps, build logs, and package metadata:
   no database or bootstrap credential, session value, handshake credential, deployment origin list, or
   production-marked secret fixture. *Determinable* (`06` P7; P13).
10. **T10 — A genuinely incompatible deployment is refused before exposure.** Artifacts with a different contract
    version, a schema record contradicting their own output, and an unsupported interface version are refused
    with `ContractVersionMismatch`, `ExtensionSchemaMismatch`, or `ExtensionInterfaceIncompatible`; the previous
    artifact stays; the page is not presented healthy. A schema identifier difference alone is not refused
    (T29). *Blocked by `05` S1 and `05` S4* (P46).
11. **T11 — An extension cannot exceed the account's authority.** A fixture offers member removal to a
    non-administrator; the backend refuses, nothing changes, and the extension shows the refusal. *Determinable*
    (ADM-12; P3 to P5).
12. **T12 — The session cookie is unreadable to extension code.** In a signed-in session a fixture reads
    `document.cookie` and storage: the session value is absent, and a state-changing request through the host
    client still carries the synchronizer token. *Determinable* (AUTH-7, AUTH-8); cookie name and token
    mechanics stay `02` A1's.
13. **T13 — The CSRF defence is not bypassed.** A fixture's state-changing request without the token is refused
    with no state change; with the host client's token it succeeds; the cookie stays `HttpOnly`. *Determinable*
    (AUTH-8; P27).
14. **T14 — The default artifact does not need a weakened CSP.** Build host plus a public-points fixture and
    inspect entry points: no inline, eval, or remote script requirement; a fixture declaring `unsafe-inline` or
    `unsafe-eval` is reported, not accepted. The CSP header itself is not asserted. *Blocked by E5* (P30).
15. **T15 — Raw HTML is not rendered by an extension.** A message with raw HTML and a script-like payload shown
    through the host renderer and a fixture point is escaped text, never executable markup. *Determinable*
    (MSG-10); exact syntax and display are `01` Q14 / `04` M6's; E6 blocks only a renderer point.
16. **T16 — No backend operation or event type is added.** Inspect the OpenAPI schema and the extension output:
    no operation, path, event type, frame, role, permission, or error identifier was added. *Determinable* (P3,
    P37; "No backend extension API").
17. **T17 — Generated types, not duplicates.** Search fixture source for a hand-written request or response
    shape; only generated definitions are present, a duplicate is a defect. *Determinable* (`05` P17; P36).
18. **T18 — Schema/output drift fails the build.** Build schema with a new hash and committed output carrying the
    old one: build fails with `ExtensionSchemaMismatch` naming both; passes after regeneration. Compares
    same-build schema and output only, not a later backend (T29). *Blocked by `05` S4* (P46).
19. **T19 — Provenance is recorded and checked.** Two artifacts with different extension sets: the deployment
    check reports each recorded identifier and version and refuses a missing or mismatched record
    (`ExtensionArtifactMissing`). *Blocked by E1, E4* (P12, P17).
20. **T20 — Point failure is reported without claiming containment.** A throwing fixture point yields a report or
    error boundary, not a silently complete page; a fixture blocking the event loop or mutating the DOM outside
    its point is not claimed to be contained. *Determinable for reporting* (P18).
21. **T21 — Identifiers stay opaque.** A fixture receives server, channel, message, conversation, and account
    identifiers from a host service and passes them back without parsing, constructing, or inferring an
    instance. *Determinable for the host API's shape* (`05` P3); wire format is `01` Q4's.
22. **T22 — Removal is by rebuild.** Remove an extension from inputs and redeploy: no code or provenance entry
    remains; no runtime disable path is required. *Determinable* (P14).
23. **T23 — Disallowed schemes stay inert and images do not load.** A message with non-`http`/`https`/`mailto`
    links, an approved link, and remote image syntax, shown through the host renderer and a fixture point:
    disallowed links are inert text, the approved link navigates, no image request is made. *Determinable*
    (MSG-10); exact display is `04` M6's.
24. **T24 — DMs and previous versions follow the same policy.** A DM and a previous version containing raw HTML
    and a disallowed link, through the host renderer and a fixture point allowed that content: no executable
    markup, no navigable disallowed link. *Determinable* (MSG-10); E6/E7 decide which points may receive it.
25. **T25 — One-origin `/api/v1` contract.** In the single-origin deployment a fixture uses the host client and
    WebSocket: requests are same-origin under `/api/v1` with no CORS or split-origin configuration.
    *Determinable* (OPS-2, API-2; P36, P47).
26. **T26 — v1 exposes its floor.** A fixture ships a manifest declaring the interface version and contributes a
    navigation entry: the build accepts it, the entry appears, and documentation names the point and its
    interface version. Asserts no field names, label, icon, placement, ordering, or destination. *Determinable
    for the floor (EXT-2); blocked by E2 and E6 for details.*
27. **T27 — A navigation contribution adds no route, permission, or operation.** Inspect artifact and backend
    contract with a navigation fixture and make the request its entry triggers: no backend operation, path,
    permission, role, or event type was added and the request is authorized as the signed-in account.
    *Determinable* (EXT-2, EXT-3; P3, P4, P24, P37).
28. **T28 — Revocation closes; lost access filters.** With an extension on the host WebSocket: revoking or ending
    the session closes the connection without waiting for revalidation or delivery; losing access to one server
    instead stops only that server's events while other streams, including DMs, continue. *Determinable* (WS-8,
    WS-9, RT-6); close code, propagation, and the expiry-only case are `02` A23's (P29).
29. **T29 — An older frontend works against an additively upgraded backend.** Artifact generated from schema A;
    backend serves schema B with only additive changes in `/api/v1`. The deployment check does not refuse it,
    its requests succeed, and it passes its own drift check. Non-additive changes are not asserted.
    *Determinable* (API-2); record form is `05` S4's.

## Acceptance criteria

- [ ] Extension code is described as trusted, build-time, and unsandboxed; no isolation or capability enforcement
  is claimed; no runtime loading, remote script, registry install, or in-product installer exists.
- [ ] The EXT-2 floor is implemented; interface or contract incompatibility is refused before serving, a schema
  identifier difference alone is not, and the build records the P12 provenance (T10, T18, T26, T29).
- [ ] No backend extension surface is implied (EXT-5); an extension adds no operation, event, role, permission,
  migration, or hook, has no separate identity, and cannot supply authority fields (T16, T27).
- [ ] Extensions use the generated `/api/v1` client from one origin (API-1, API-2, OPS-2; T17, T25).
- [ ] Client controls are affordances and backend refusals are surfaced (T11).
- [ ] AUTH-5, AUTH-7, AUTH-8, and WS-1 to WS-9 are not relaxed or bypassed; revocation closure and resource
  filtering stay distinct (T12, T13, T28); password change and session ending remain account operations.
- [ ] No CSP is claimed as approved; the default build is strict-CSP compatible and relaxations are explicit (T14).
- [ ] Rendering goes through the host renderer or escaped text under MSG-10; source text is a proposed, not
  approved, stored form; no extra rendered copy is stored (T15, T23, T24).
- [ ] Extension copies of content are documented as outside Concord's deletion guarantee.
- [ ] Identifiers are opaque; no federation, discovery, or cross-instance call is added (T21).
- [ ] Audit records are written by the backend with the action (AUD-3, AUD-4), never by an extension.
- [ ] Nothing in E1 to E9 or the proposed delegations is presented as approved; delegated choices are pinned
  where implemented.
- [ ] Every test above passes hermetically and every blocked test names its blocker.
- [ ] The dev plan keeps discrete stages, none authorizing implementation before the user asks.

## Open questions

Only the user resolves these. `E` distinguishes them from other documents' prefixes. This document stays
`proposed` while any remains.

| # | Topic | Blocks implementation? |
| --- | --- | --- |
| E1 | Distribution and build scaffold | yes, for a published extendable artifact |
| E2 | Interface and manifest | yes, for any extension |
| E3 | Compatibility within v1 | yes, for a stable interface |
| E4 | Build and verification | yes, for a reproducible build |
| E5 | Security and trust controls | yes, before trusting an extension |
| E6 | Extension points and UI composition | yes, for the navigation point and any further point |
| E7 | Data, storage, retention, deletion | yes, for content-bearing extensions |
| E8 | Backend interaction and federation | yes, with `05` S1/S4 and area 8 |
| E9 | Operations and support | no for development; yes before production |

### Needs the user

- **E1a** — Does the published frontend npm package carry source plus a documented build scaffold (more usable,
  larger), only prebuilt assets with extension requiring a repository build (simpler), or both? Either must
  support the EXT-2 floor (P10).
- **E1b** — Are extensions separate npm packages, local source directories in the operator's build, or either?
- **E2a** — What shape is the public extension API: a narrow host-services API with typed extension points, or a
  broader plugin object with lifecycle hooks (more flexible, harder to keep compatible)? P19 to P24 constrain it.
- **E2b** — Which fields does the v1 manifest carry beyond the interface version? Candidates: identifier,
  extension version, entry module, declared points, declared host services, API schema record, description.
- **E2c** — Do capability declarations exist in the manifest, and if so does the build compare them with actual
  imports (review aid only, P26)?
- **E3a** — Which compatibility scheme applies within v1: exact major with additive minors and patches (P41 to
  P43), or an exact interface version with no range (forces a rebuild on every host interface change)?
- **E3b** — Does the first release promise a deprecation window for extension API surfaces, and how long?
- **E4a** — Does a build-time enable/disable flag for compiled-in extensions exist, or is the build input list
  the only switch (P7)?
- **E5a** — Is any review, signature, provenance attestation, allowlist, or dependency policy required for
  extensions, or does the project rely on the operator plus the build record and documentation? No answer may
  claim a sandbox (P1, P26).
- **E5b** — What CSP target does a deployment use, and what does an extension-required relaxation need (operator
  approval, build flag, refusal)? Shared with `02` A1 and `06` O3.
- **E5c** — How and where are operators, and through them users, told that an extension can read and exfiltrate
  user data, including DMs?
- **E6a** — What is the navigation contribution point's contract: inputs, label, icon, placement, ordering,
  visibility rules, destination, and error behaviour?
- **E6b** — Which further extension points, if any, are in v1 (candidates in P23; e.g. navigation point plus one
  message action, or a broad view-level surface)?
- **E6c** — For multi-extension composition: ordering, conflict resolution, error boundaries, styling isolation,
  and accessibility requirements per point.
- **E6d** — Which extension points, if any, may receive sensitive content (message bodies, DMs, previous
  versions)?
- **E7a** — Does the host expose a storage service to extensions (namespaced, cleared on sign-out or account
  change, no message-body persistence), or none, leaving persistence at the extension's own risk? May extensions
  use browser storage directly?
- **E7b** — What must operator documentation say about extension-created copies of message content (P35)?
- **E8a** — Must extensions use only the host request service (centralises CSRF and the error envelope), or may
  they call a thin typed generated client directly? Both must satisfy `05` P3 and P19.
- **E8b** — May a later extension display or act on entities from another instance, and what must the v1
  interface avoid so federation needs no redesign (`08` I13)?
- **E9a** — Does a broken extension have a supported disable path other than rebuild (P14)?
- **E9b** — Is there a performance budget for extensions, and with what values?
- **E9c** — How are runtime extension failures surfaced: documentation-only with rebuild recovery, or a
  diagnostic mode naming loaded extensions and failed points?
- **E9d** — What support does the project offer for operator or third-party extension code, and what do upgrade,
  removal, and rollback guides promise?

### Delegated to the implementer (DOC-2)

- OpenAPI-to-TypeScript generator, version, and command used for extension types — must produce deterministic,
  committed, CI-checked output (API-1).
- Markdown renderer or sanitizer and version used by the host renderer extensions share — must enforce MSG-10 and
  take on its security updates.

### Delegated by ADR 0017

Delegated under DOC-2 (ADR 0017). Each choice must meet the constraint stated with it and is recorded with the
implementation's pinned dependencies.

- **E2d** — Manifest serialization (file name, JSON versus typed module), entry-module convention, import
  specifier, and package layout, within E2a/E2b's answers and P19.
- **E4b** — Frontend build tool, package manager, lockfile format, and composition mechanism (an explicit
  extension list versus a scaffold-generated composition root), provided P6 to P13 and P46 hold and the build is
  offline-capable and locked.
- **E8c** — How an extension obtains the API schema record at build time, once `05` S4 fixes its form.

Answered by ADR 0016 (sub-items dropped): E3's starting version (EXT-2), E2's existence of a versioned manifest
(EXT-2), E8's split-origin/CORS question (OPS-2).

## Dev plan

Stages are provisional; a stage blocked by an open question stays blocked, but its work and tests are fixed here.
Implementation starts only when the user asks (DOC-1), and the document cannot become `active` until every open
question is answered.

1. **Trust boundary and interface freeze.** Record the unsandboxed model, the no-backend-extension rule, the public
   API boundary, the manifest fields and format, the navigation point's contract, and any further point's
   contract; add the build-time-only rule and provenance fields. No point is exposed before its contract is
   complete. Blocked by E2 and E6.
2. **Build composition and distribution.** Extension inputs, composition root or list, offline resolution, build
   checks, provenance record, committed generated-output boundary, and the source-or-scaffold path; pin the
   delegated generator (API-1). Tests T1, T5 to T9, T19. Blocked by E1 and E4.
3. **Compatibility and deployment checks.** Interface-version declaration, compatibility range, schema record and
   drift check, contract-version comparison, deployment refusal, and error identifiers; serve same-contract
   artifacts after additive backend changes. Tests T2 to T4, T10, T18, T29. Blocked by E3, `05` S1, `05` S4.
4. **Public API and first extension points.** Host services, generated client boundary, lifecycle, ordering and
   conflict rules, error boundaries, and the navigation point. Tests T11, T17, T20, T21, T25 to T28. Blocked by
   E2, E6, E8, E9.
5. **Security and content guards.** No-remote-code rule, strict-CSP-compatible default, `HttpOnly` and CSRF
   non-bypass, MSG-10 through the host renderer with the delegated renderer pinned, and the storage rule. Tests
   T9, T12 to T15, T23, T24. Blocked by E5, E7, `02` A1, and `01` Q14 / `04` M6 for display details; the
   rendering policy and renderer selection are not blocked.
6. **Operations, removal, and acceptance.** Extension inventory, failure reporting, upgrade and removal
   documentation, and the acceptance pass. Tests T7, T16, T22 and the acceptance criteria. Blocked by E9; final
   acceptance waits for every other question and stage.
