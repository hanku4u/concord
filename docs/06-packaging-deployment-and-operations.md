---
status: proposed
description: Specifies the proposed first-release packaging, configuration, deployment topology, migration, observability, backup and restore, capacity, and upgrade surface; applies ADR 0014's prompt closure of a revoked session's connection, trusted-proxy rate-limit sources, durable audit records, digest-stored invitation codes, an independently protected and verifiable deletion ledger, the frontend extension v1 floor, and delegated engineering choices; applies ADR 0015's operator-run instance-administrator lifecycle, audit coupling, restore corrections before exposure, restricted Markdown policy, and delegated invitation and rate-limit defaults; and records the operational risks that remain open.
---

# 06 Packaging, configuration, deployment, and operations

## Purpose

This document covers area 6 of the planned specification set, "Packaging and operations". It defines how the
backend PyPI package and the deployable frontend npm package are built and distributed, how an operator
configures an instance and supplies its secrets, where TLS and WebSocket proxying sit, how schema migrations
and upgrades run, what an operator can observe, how backups and restores are handled without exposing deleted
content, and what capacity the first release claims. It builds on ADR 0001 (architecture), ADR 0002
(product and domain decisions), ADR 0003 to ADR 0006 (authentication and WebSocket security), ADR 0007 to ADR
0009 (roles and recovery), ADR 0010 (instance-administrator membership, the deletion-ledger exception, and
delivery-time authorization), ADR 0011 (invitation secrecy, administrator-access accountability, and safe
Markdown), ADR 0012 (first-release defaults for sessions, the contract, deployment, migrations, and
extensibility), ADR 0013 (signed-in known-password change), ADR 0014 (prompt closure of a revoked session's
connection, trusted-proxy rate-limit sources, durable audit records, digest-stored invitation codes, the
independently protected and verifiable deletion ledger, the frontend extension v1 floor, and delegated
engineering choices), ADR 0015 (the server- and instance-administrator lifecycle, audit coupling, restore
corrections before exposure, the restricted Markdown subset, and delegated invitation and rate-limit defaults),
and the proposed `01-product-domain.md` to
`05-api-surface-and-generated-types.md`. It contradicts none of them.

It authorizes no implementation and no deployment. The confirmed decisions fix the package split, the single
backend process, PostgreSQL as the source of truth with the deletion ledger as its one approved exception, the
default retention figures, the secure-cookie consequence and the rest of the session cookie shape, the 30-day
absolute and 7-day idle session lifetime, prompt closure of a revoked or ended session's WebSocket beside
resource-level filtering, the operator-run command-line setup and instance-administrator appointment and
removal, the single public origin behind a TLS reverse proxy, trusted-proxy-established rate-limit sources, the
additive `/api/v1` contract with committed generated TypeScript checked in CI, forward-only migrations with
restore-based rollback, the frontend extension API v1 with a versioned manifest and one documented navigation
contribution point, source-level-only backend extensibility, the trusted configuration sources, high-entropy
digest-stored invitation codes, the audit obligations for the administrator actions ADR 0011 names with durable
records written as part of the action, the known-password change that revokes the account's other sessions while
keeping the current one, an instance administrator's power to end a session but never reset a password, the
independently protected deletion ledger with the restore corrections completed before exposure, and the
direct-message access disclosure. They do not fix package names, publication identities, versioning scheme, a
configuration file format, configuration keys, the migration chain's version and checksum recording,
serialization, expand-and-contract rule, or mismatch refusal, the proxy product or configuration, the
trusted-proxy header and hop rule, whether generated output records a schema version or hash, a backup type, a
schedule, an observability stack, the rate-limit windows, further keying, or refusal response, email settings,
audit storage, retention, readers, field set, or atomic coupling mechanism, or an upgrade policy. How a password
changed after a backup is safely handled remains unresolved (ADR 0015). Those are proposals (`P<n>`) or open
questions (`O<n>`) below. ADR 0014 makes the OpenAPI-to-TypeScript generator (`D1`) and the migration tool and
its application mode (`D2`) implementation choices within their approved constraints, and ADR 0015 delegates the
invitation encoding, the safe default rate-limit thresholds, and the Markdown renderer to the implementer within
their owning specifications; each is recorded with the implementation's pinned dependencies. A proposal is not
settled policy, and an implementation must not cite one as approved.

No command, package pin, version number, registry, image, or configuration key is selected or invented here.
The repository has no build files, dependency manifest, or lockfile, and this document adds none.

### How statements are classified

Every statement below is one of four things, and the kind is marked:

- **Confirmed** — a requirement the user has approved, recorded in an accepted ADR or in an earlier proposed
  specification. Quoted or closely paraphrased, with the source.
- **Proposed** — this document's proposal for behaviour that follows from the confirmed requirements but that
  the user has not approved individually. Marked `P<n>`. An implementation must not treat a proposal as settled
  policy.
- **Open** — deliberately not decided. Marked `O<n>` and repeated in "Open questions". Only the user answers
  these. `Q<n>`, `A<n>`, `R<n>`, `M<n>`, and `S<n>` refer to open questions in `01-product-domain.md`,
  `02-authentication-and-sessions.md`, `03-roles-and-permissions.md`, `04-messaging-and-realtime.md`, and
  `05-api-surface-and-generated-types.md`; they are not renumbered or answered here.
- **Delegated** — a property or constraint an accepted record fixes while leaving the tool or mechanism open,
  which ADR 0014 and ADR 0015 make the implementer's choice. It needs no user answer and no new record, provided
  the choice satisfies every stated constraint, and it is recorded with the implementation's pinned
  dependencies. Marked `D<n>`. Delegation does not reach a product, security, authority, or policy question, a
  value no record has examined, or an item a record lists as open for the user.

Where a proposal depends on an open answer, the dependency is named. Nothing here may be read as choosing an
answer to an open question. In particular, this document does not settle the deletion ledger's contents,
storage technology, protection mechanism, reapply order, or verification scheme (`04` M4; `O6`); ADR 0010
fixes only that the ledger lives outside the database being restored, is the authority for deletions after a
backup, must outlive the backups it guards, and gates exposure, and ADR 0014 adds that its protection is
independent of the database and its backups and that the operator's procedure must be able to establish both
that the ledger is intact and covers the period the restore needs and that the reapply completed, with the
verification mechanism and evidence open. ADR 0015 fixes the additional restore corrections that precede
exposure — enforcing expired edit-history retention, invalidating every restored session and outstanding
invitation, and requiring sign-in — while their mechanisms and evidence, the order among them, and safe handling
of a password changed after the backup remain open. This document also does not settle the event-log retention
or backup treatment (`04` M3, M4); event rows carry identifiers and metadata, never a message body (ADR 0012). It
does not settle the remaining origin configuration keys or invalid-configuration behaviour (`02` A22), the
remaining session cookie and CSRF mechanics (`02` A1), the session credential digest or the expiry-only and
closure mechanics (`02` A20, A21, A23; ADR 0014 fixes prompt closure of a revoked or ended session's
connection), the rate-limit windows, further keying, configuration keys, or trusted-proxy header, hop, and
configuration settings (`02` A8; ADR 0015 delegates the safe default thresholds while the windows, further
keying, and refusal response stay open), the invitation code's numerical entropy floor, length, digest
algorithm, salting or peppering, delivery, link mechanism, revocation, targeting, or acceptance-limit settings
(`01` Q7; `02` A8; ADR 0014 fixes high-entropy generation and digest-only storage, and ADR 0015 delegates the
encoding while the floor and length stay open), the audit field set, storage, retention, readers, atomic
coupling mechanism, or refused-attempt recording (`02` A18; `O7`; ADR 0014 fixes durability and ADR 0015 fixes
that the record is written with the action and the action fails if the record cannot be written), the
instance-administrator command's shape, account identification, live-versus-stopped operation, session effect,
or audit (`02` A10; `O9`; ADR 0015 fixes the operator-run action and the invariant), the contract deprecation,
WebSocket version negotiation, skew handling beyond the additive rule, or the output location and schema-version
record of the generation workflow (`05` S1, S4, S5; the generator, its version, and the command are `D1`), or the
proxy and CSP details (`05` S6; `O3`).

## Scope

In scope: the build and distribution of the two packages and the artifacts they carry; the configuration
surface's shape, precedence, validation, and secret handling; the deployment topology and the TLS, reverse-proxy,
and WebSocket boundary; PostgreSQL migrations and the schema-version contract; operational logging, health,
metrics, and audit placement; backup scope, retention, the restore procedure, the deletion-reapply gate, and the
other pre-exposure corrections; capacity expectations; and the upgrade and rollback policy.

Open in this document rather than out of scope: package identities, versioning, and publication (`O1`), the
configuration format and key namespace (`O2`), the proxy product and the remaining TLS and proxy settings
(`O3`), the migration chain's version and checksum recording, serialization, expand-and-contract, and mismatch
refusal (`O4`; the tool and application mode are `D2`), backup mechanism, schedule, and verification (`O5`),
the restore deletion ledger's contents, storage technology, protection mechanism, verification scheme, and
reapply procedure (`O6`, with `04` M4), the mechanisms and evidence for the restore's retention, session, and
invitation corrections and its credential-rollback handling (`O6`), observability and log/audit retention
(`O7`), the access-log and `Referer` handling that keeps an invitation code out of logs (with `01` Q7), the
audit field set, retention, and atomic coupling mechanism (`O7`, with `02` A18), capacity and upgrade policy
(`O8`), and the secret source and operator credentials, including the instance-administrator lifecycle command
(`O9`). ADR 0010 already fixes the ledger's location outside the database being restored, its durability
relationship to backups, and the fail-closed exposure gate; ADR 0014 adds that its protection is independent of
the database and its backups and that the reapply must be verifiable before exposure, leaving the mechanism
open; ADR 0015 adds that expired edit-history retention, every restored session and outstanding invitation, and
a required sign-in are all corrected before exposure, leaving those mechanisms and the credential-rollback
handling open. ADR 0012 fixes the single-origin TLS reverse-proxy topology and the forward-only migration and
rollback shape; what `O3` and `O4` still cover is the operator's product, configuration, and operation, not
whether the deployment has one origin or whether v1 ships down-migrations.

Out of scope: registration, sign-in, the remaining session mechanics beyond the operational consequences
recorded here, the known-password change's operation and the administrator session-ending interface, the
WebSocket handshake's remaining refusal reporting, the prompt-closure propagation and close code for a revoked
session, the expiry-only case, CSRF mechanics, and the origin comparison rule (area 2; A1, A15, A19, A20 to
A23, A25, A26); the role catalogue, authorization decisions, and the server appointment and demotion operations
and interfaces (area 3; R1 to R6; ADR 0015); event ordering, delivery guarantees, event retention, the deletion
ledger's contents, and Markdown sanitization and the renderer choice ADR 0015 delegates (area 4; M1 to M6);
HTTP paths, status codes, payloads, WebSocket frames, and generated type shapes (area 5; S1 to S6); `/api/v1`
and additive compatibility are confirmed by ADR 0012 and recorded here only as deployment consequences; frontend
extension points, the manifest's format and fields, the navigation point's contract, and build details (area 7);
ADR 0012 confirms a versioned frontend extension API and ADR 0014 fixes its v1 floor of a versioned manifest and
one documented navigation contribution point; federation protocol, discovery, identity mapping, and trust
(area 8); file uploads, voice, video, horizontal scaling, runtime plugins, GitLab SSO, and Dragonfly or Ceph S3
adoption (ADR 0001's deferred list).

## Terms

| Term | Meaning |
| --- | --- |
| **Backend package** | The FastAPI backend distributed as a PyPI package. PyPI is a distribution and embedding convenience, not the only way it is run (ADR 0001). |
| **Frontend package** | The Vue frontend published as a deployable npm package that the operator may extend with added features (ADR 0001). |
| **Deployment** | One instance: one backend process, its PostgreSQL database, the frontend build served to users, and the operator's configuration and secrets. |
| **Operator** | The person who controls a deployment: supplies configuration and secrets, runs setup, the instance-administrator lifecycle command, and migrations, takes backups, and decides when to restore. Not an in-product role. |
| **Service user** | A person or client using the running instance through the product's HTTP and WebSocket surface. |
| **Configuration surface** | The set of operator-settable properties, their keys, accepted values, defaults, and sources. |
| **Secret** | A value that grants access or authenticates: the database password, any bootstrap credential, a session cookie value in transit, and later SSO client secrets. Password hashes and session digests are sensitive stored data, not secrets that can authenticate on their own (ADR 0003). |
| **Migration** | A versioned schema change applied to PostgreSQL, shipped with the backend package. |
| **Backup** | A Concord-controlled copy of PostgreSQL durable state. Deleted content may remain in backups until they expire; the default backup retention is 90 days, and a backup is the only approved place deleted content may remain (ADR 0002). The deletion ledger is separate durable state, not a store of content (ADR 0010). |
| **Restore** | Bringing data from a backup back into a deployment. A restore is not a product action and has no HTTP route (`05`, "Deleted content"). Before exposure it reapplies deletions, enforces expired edit-history retention, invalidates every restored session and outstanding invitation, and requires every account to sign in again (ADR 0015). |
| **Quarantine** | A restored deployment state that is not reachable by service users, where deletion reapplication, the other pre-exposure corrections, and verification run before exposure. |
| **Exposure** | The moment a deployment accepts service-user HTTP requests or WebSocket connections. A process being up is not exposure. |
| **Deletion ledger** | The durable record, kept outside the database being restored, that lets a restore identify messages deleted after a backup was taken. ADR 0010 approves it as the one external durable store and ADR 0014 requires it to be independently protected from the database and its backups, so restoring the database, handling its backups, or compromising either cannot write to the ledger or discard it. Its contents, storage technology, protection mechanism, reapply procedure, verification scheme, and evidence remain open (`04` M4; `O6`; ADR 0010; ADR 0014). |
| **Delegated choice** | An implementation decision ADR 0014 or ADR 0015 permits where an accepted record fixes a property or constraint and leaves the mechanism open. It needs no user answer and no new record, must satisfy every stated constraint, and is recorded with the implementation's pinned dependencies. This area has two: the OpenAPI-to-TypeScript generator (`D1`) and the migration tool and application mode (`D2`). ADR 0015 adds choices owned by other areas — the invitation encoding (`01` Q7), the safe default rate-limit thresholds (`02` A8), and the Markdown renderer (area 4) — recorded in "Delegated choices". The cursor encoding (`05` D2) and the per-stream counter serialization (`04` D1) are the same kind of choice in their own areas. |
| **Readiness** | Whether the deployment can serve its contract: database reachable, schema at the expected version, and no restore gate active. |
| **Upgrade** | Replacing the backend package, the frontend package, or both, with or without a migration. |

## Confirmed requirements

### Packaging and distribution

- One repository holds both applications, in separate frontend and backend directories at the repository root
  (ADR 0001). The exact directory names and internal layout are not decided.
- The backend is distributed as a PyPI package. PyPI is primarily a distribution and embedding convenience, not
  the only way the backend is run (ADR 0001).
- The frontend is published as a deployable npm package that the user expects to extend with added features
  (ADR 0001).
- The backend serves both HTTP and WebSockets from the same process (ADR 0001).
- The backend's OpenAPI schema is the source for generated frontend API types; frontend request and response
  types are generated from it rather than hand-maintained (ADR 0001; `05`, "OpenAPI and generated TypeScript
  workflow").
- HTTP operations live under `/api/v1`. The first release has one active contract version, and changes within
  it are additive, so an older generated client keeps working against a newer backend (ADR 0012). Version
  deprecation and retirement, whether the WebSocket endpoint is versioned, and frontend/backend skew handling
  beyond the additive rule remain open (`05` S1, S5).
- Generated request and response TypeScript is produced from the OpenAPI schema, committed to the repository,
  and deterministic; CI regenerates it and fails when the committed output differs, naming the files that
  drift (ADR 0012). The generator, its exact version, and the command are the implementer's choice within those
  constraints and are recorded with the implementation's pinned dependencies (`D1`; ADR 0014); the output
  location and whether the output records a schema version or hash remain open (`05` S4).
- The backend and frontend are separate build artifacts that talk over the network, so a deployment may run
  builds that were not produced together (ADR 0001; `05`, "Versioning and compatibility"). Within one contract
  version, additive compatibility is what makes that skew safe; it is not a promise that the backend serves the
  exact schema a client was generated from.
- Extensibility is trusted and build-time: operators add their own trusted code when building the packages, and
  the runtime loads no untrusted third-party code. The frontend exposes a documented, versioned extension API
  whose first version is v1, and an extension declares the interface version it targets (ADR 0012). The v1
  floor is a versioned manifest and at least one documented navigation contribution point through which an
  extension adds an entry to the application's navigation (ADR 0014). The manifest's format and fields, the
  navigation point's contract, further points, compatibility within v1, build and verification, CSP
  interaction, and distribution remain open (area 7). The backend has no plugin API, hook registry, manifest,
  dynamic loader, contributed route, permission, role, or event type, and no stable internal module API; an
  operator extends the backend by changing or adding source in its own build (ADR 0012).
- Dragonfly and Ceph S3 are available to the project but not adopted; nothing may assume either (ADR 0001).

### Configuration and secrets

- Approved WebSocket origins come only from trusted, operator-controlled configuration or a trusted configured
  base URL, never from the request; a missing, empty, or unusable configuration fails closed (ADR 0004). Approved
  origins are listed explicitly with no wildcard or subdomain pattern, and each entry approves only itself (ADR
  0005, ADR 0006).
- Registration, sign-in, and invitation-acceptance rate limits are operator-configurable, and each is a
  separate throttling domain (ADR 0003; ADR 0011). Each limit counts a source established from the request as
  it arrived through the deployment's configured trusted proxy chain: a forwarding header is honoured only when
  it arrives from a configured trusted proxy, and an untrusted request cannot choose the value the limit is
  keyed on (ADR 0014). The implementer chooses a safe default threshold for each domain, and the operator can
  override it (ADR 0015). The configuration keys, windows, keying beyond the source, the header names, the
  trusted-hop rule, the unset default, and the refusal response remain open (`02` A8; `01` Q7).
- An invitation code is an unguessable, single-use bearer secret generated at high entropy from a
  cryptographically secure random source and stored only as a digest, never verbatim; acceptance verifies the
  presented code against the stored digest, so the stored value cannot be presented as an invitation (ADR
  0011; ADR 0014). Its exact encoding is the implementer's choice (ADR 0015); its numerical entropy floor and
  code length, digest algorithm, salting or peppering, lookup form, delivery channels, link mechanism,
  revocation, and targeting are open (`01` Q7). The code never
  appears in a log Concord writes —
  application logs, access logs, error bodies, crash reports, metric labels, and audit records — and a link may
  carry it only while the invitation page and any redirect keep it out of a `Referer` header sent to another
  origin and the server keeps it out of logged request lines, query strings, and paths (ADR 0011). The
  deployment's access-log configuration is this area's (`O7`); the mechanism that achieves the exclusion is
  Q7's.
- Every response that sets the session cookie carries `Secure` and `HttpOnly`; the cookie is host-only with the
  `__Host-` prefix, `SameSite=Lax`, `Path=/`, and no `Domain` (ADR 0004; ADR 0012). The literal name after the
  prefix, the expiry attribute, and how the browser copy is refreshed are open (`02` A1).
- A session has a 30-day absolute lifetime from creation and a 7-day idle timeout from its last authenticated
  use; authenticated use resets only the idle window, and no sliding lifetime extends a session past 30 days
  (ADR 0012). Boundary treatment is open (`02` A25), as is which uses reset the idle window (`02` A26); the
  revocation mechanism and HTTP revocation latency are open (`02` A21).
- The CSRF defence is a synchronizer token issued to the page by the server and validated server-side; it is not
  the session cookie, JavaScript never reads the `HttpOnly` cookie to obtain it, and `SameSite=Lax` supports the
  defence without replacing it (ADR 0005; ADR 0012). The token's mechanics are open (`02` A1).
- Deployment setup is an operator-run command-line action that creates the first instance administrator;
  registration is refused until setup completes, and no setup or registration path promotes the first
  registrant (ADR 0003; ADR 0012). Appointment to and removal from instance-administrator authority is likewise
  an operator-run command-line action, not an in-product operation by another administrator and not a
  registration side effect; removal is subject to the zero-administrator invariant and is refused where it would
  leave a server without an administrator who is a current member (ADR 0015). The commands' names, flags,
  prompts, credential input, packaging and invocation, account identification, live-versus-stopped operation,
  re-run and interrupted-run behaviour, whether removal ends the account's sessions immediately, and the audit
  of appointment and removal are open (`02` A10; `O9`; ADR 0015).
- The first release has no self-service password reset or self-service account recovery. An instance
  administrator may end an account's session but may never set, reset, or recover an account's password, and v1
  adds no administrator credential reset (ADR 0012; ADR 0015). A signed-in account that knows its current password
  may change it in v1; on success every other session of the account is revoked, the session that performed the
  change stays valid, and each revoked session's open WebSocket is closed without waiting for revalidation (ADR
  0013; ADR 0014; ADR 0015). The operation, whether the current password is re-entered or the account
  re-authenticated, validation and error responses, concurrent-session treatment, whether the current session's
  idle window resets, whether the user's own change is audited, which sessions an administrator may end, the
  interface and confirmation step, and how a refusal is reported remain open (`02` A15, A19; ADR 0013; ADR 0015).
- Administrator actions on an account's credential or session are audited with the actor, the affected account,
  the action, and the time, and never with passwords, hashes, or session values (ADR 0003). Each audited action
  produces a durable record: written to durable storage that survives a process restart and not held only in
  memory, dropped as a best-effort log line, or emitted only to a stream the operator may not have collected
  (ADR 0014). ADR 0011 adds four
  audited actions: an instance administrator viewing the current contents of a direct-message conversation; an
  administrator viewing previous versions of a message, a server administrator for a server message and an
  instance administrator for a direct message; a server administrator deleting another member's server
  message; and an instance administrator exercising server recovery. Each record names the acting account, the
  affected resource — the conversation, the message, or the server — the action, and the time, and it
  identifies the access without copying the content and without carrying a credential or session value (ADR
  0003; ADR 0011). An audit record is written as part of the action it records; if the record cannot be
  written, the action fails and reports failure, so a completed audited action always has its record (ADR
  0015). Audit storage, retention, readers, the full field set, whether refused attempts are recorded, and the
  atomic mechanism that couples the record to the action remain open (`02` A18; `O7`; ADR 0015). Whether a
  user's own known-password change is audited is also open (`02` A15; ADR 0013). The direct-message access
  notice's placement, timing, and wording remain open (`03` R6).
- Previous-version retention is a configurable fixed period, 90 days by default; backup retention is 90 days by
  default and a backup is the only approved place deleted content may remain (ADR 0002). A restore enforces
  expired edit-history retention before exposure, so history older than the configured period is not restored to
  visibility (ADR 0015). The deletion ledger is
  approved as a protected durable store outside the database being restored and is deliberately not
  reconstructible from it; that is the sole exception to the source-of-truth rule (ADR 0010). The keys, accepted
  values, measurement start, boundary treatment, and whether the operator may configure the backup period or
  schedule are open (`01` Q16).
- On restoration, message deletions must be reapplied before restored data is exposed to service users (ADR
  0002). The ledger, not the restored database, is the authority for deletions that happened after a backup was
  taken; it must survive at least as long as any backup that could contain deleted content, and a restore fails
  closed until the ledger has been reapplied and verified (ADR 0010). Its protection must not depend on the
  database or backup system being restored, so restoring the database, handling its backups, or compromising
  either cannot write to the ledger or discard it, and before exposure the operator's procedure must be able
  to establish both that the ledger is intact and covers the period the restore needs and that the reapply
  completed, without proceeding on a claim that has not been established (ADR 0014). Before exposure, the
  restore must also enforce edit-history retention, invalidate every session present in the restored data,
  invalidate every outstanding invitation in it, and require every account to sign in again (ADR 0015). A
  restore is therefore a credential rollback for every password changed after the backup: the earlier hash may
  be restored and a superseded password can authenticate again; no reset, forced change, notification, or
  re-authentication is approved, and safe handling of that credential rollback remains unresolved (ADR 0015).
  The ledger's contents, storage technology, protection mechanism, reapply order, verification scheme,
  evidence, and exposure mechanics, and the mechanisms and evidence for the retention, session, and invitation
  corrections, are open (`04` M4; `O6`).

### Deployment topology and transport security

- One deployment runs one backend process and one PostgreSQL database. It does not assume multiple processes,
  replicas, a shared cache, or a message broker; horizontal scaling is later work (ADR 0001).
- A supported deployment serves the frontend build and the HTTP and WebSocket API from one public origin behind
  a TLS-terminating reverse proxy. The proxy serves the frontend and forwards HTTP and WebSocket traffic to the
  backend, which is reachable only through that proxy. Because there is one origin, the approved-origin list
  has one explicitly configured entry for the deployment's frontend; each staging or preview host is still its
  own entry (ADR 0012). A split-origin or CORS deployment is not part of the first release (ADR 0012).
- PostgreSQL holds all durable state. One exception is approved: the deletion ledger lives in a protected store
  outside the database being restored and is deliberately not reconstructible from it, so the ledger corrects
  restored data rather than being rebuilt from it (ADR 0010). Every other state kept outside PostgreSQL must be
  reconstructible from it (ADR 0001), and no other external durable store is approved (ADR 0010).
- A session cookie that always carries `Secure` cannot work over plain HTTP; the supported single-origin
  deployment therefore serves users over TLS (ADR 0004; ADR 0012). The proxy product and configuration,
  certificate management, timeouts and keepalive, loopback development mode, CSP, health checks, and whether
  the backend may also terminate TLS remain open (`O3`).
- A WebSocket handshake is authenticated and origin-checked before the upgrade, and a handshake with no usable
  session, no usable `Origin`, or an unapproved origin is refused (ADR 0003 to ADR 0006). The handshake presents
  the session with the same session cookie the HTTP API uses and introduces no separate handshake ticket (ADR
  0012). A reverse proxy in front of the backend must therefore pass the upgrade and the request's `Origin` to
  the backend unchanged.
- An open connection's session is revalidated against current session state at least once every 30 seconds,
  beside the delivery-time authorization every event already gets (ADR 0010; ADR 0012). When a session is
  revoked or ends, every open connection authenticated by it is closed without waiting for the next
  revalidation, a delivery attempt, or a client message; the 30-second revalidation stays in force as the
  safety net for a revocation the closure path misses (ADR 0014). A lost resource authorization is a different
  event: delivery stops for that resource while the connection and its unrelated streams, including direct
  messages, continue (ADR 0010; ADR 0014). A revoked or ended session's connection is closed whether it is
  sending or receiving (ADR 0014). A session that has merely reached its absolute or idle deadline is a separate
  case, and the closure's propagation mechanism, close code, reason text, how a client tells an intentional
  closure from a network failure, whether a receive-only connection is treated the same for that expiry-only
  case, keepalive, the enforcement of the 30-second check, and how a non-revocation revalidation failure is
  handled remain open (`02` A23).
- Neither the session credential nor any handshake ticket appears in a URL, query string, fragment, or other
  referrer-leaking location, and neither is logged (ADR 0005). No handshake ticket is used in the first release
  (ADR 0012). An invitation code is not a session credential
  or a handshake ticket, but it is a bearer secret: a link may carry it only while the invitation page and any
  redirect keep it out of a `Referer` header sent to another origin and the server does not record the request
  line, query string, or path containing it in a log (ADR 0011). Access logs that record request lines must not
  become a credential store or an invitation store.

### Data, migrations, and operations

- Migrations are forward-only. The first release ships no down-migration; rolling back a release that migrated
  the schema means restoring the pre-upgrade backup and the previous packages, losing writes made after that
  backup, and the restore must complete its pre-exposure corrections — the deletion reapply, expired edit-history
  retention, session and invitation invalidation, and the sign-in requirement — before exposure (ADR 0012; ADR
  0010; ADR 0015). The migration
  tool and whether migrations run as an explicit operator step or automatically at start are the implementer's
  choice within those constraints, recorded with the implementation's pinned dependencies (`D2`; ADR 0014). How
  the applied version and checksums are recorded, serialization, expand-and-contract policy, non-transactional
  recovery, and the refusal when the database version does not match the package remain open (`O4`).
- The event log is not the message archive: purging it must not delete messages, and deleting a message must not
  be assumed to purge it (`04` P1, P10). Event rows carry identifiers and metadata, never a message body (ADR
  0012). Whether the event log is included in backups is open (`04` M3, M4).
- The first release runs one backend process (ADR 0001). Concurrent migration runs by several processes are
  therefore not a normal first-release state, but an interrupted migration and a restart are.
- A deployment is expected to serve about 500 users, not necessarily all at once (ADR 0001). No concurrency,
  latency, or availability target is confirmed.

## What is fixed, proposed, and open

| Area | Confirmed | Proposed here | Open |
| --- | --- | --- | --- |
| Packages | Two artifacts, one repository, PyPI backend, npm frontend, OpenAPI-derived types committed and checked for drift in CI, `/api/v1` additive compatibility, build-time extensions with frontend API v1 (a versioned manifest and one documented navigation contribution point) and source-level-only backend extension | Artifact contents, coordinated versions, offline build, provenance | O1: names, registries, publication identity, versioning, frontend package contents; S4: output location and whether output records a schema version or hash (the generator, its version, and the command are `D1`) |
| Configuration | Trusted origin source, fail-closed, explicit entries with one entry in the supported single-origin deployment; configurable rate limits including the separate invitation-acceptance domain, each counting a trusted-proxy-established source, with an implementer-chosen safe default and operator override (ADR 0015); high-entropy digest-stored invitation codes with an implementer-chosen encoding (ADR 0015); `Secure`/`HttpOnly` with host-only `__Host-`, `SameSite=Lax`, `Path=/`, no `Domain`; 30-day absolute and 7-day idle sessions; page-issued synchronizer-token CSRF; a known-password change that revokes the account's other sessions and keeps the current one; an instance administrator may end a session but never reset a password; durable audit records for credential, session, and the four ADR 0011 administrator actions, written with the action, which fails if the record cannot be written (ADR 0015) | One validated surface, secret values separate from non-secret settings, unknown keys rejected | O2, O9: format, namespace, precedence, secret source; A8: trusted-proxy header, hop, configuration, windows, further keying, and refusal response (safe default thresholds are delegated); A10, A15, A19: command shape, password-change operation, and session-ending interface; keys await A1, A8, A18, A20, A22, Q7, Q16, M3, O6, S3; the session-expiry boundary and idle-reset events await A25 and A26 |
| Topology | One backend process, one PostgreSQL, HTTP plus WS, one public origin served by a TLS-terminating reverse proxy with the frontend, HTTP and WebSocket forwarded to the backend, backend reachable only through the proxy, one approved origin entry, a trusted proxy chain that establishes the rate-limit source | Proxy operational contract, PostgreSQL private, fail-closed | O3: proxy product and configuration, certificates, timeouts and keepalive, loopback mode, CSP, health checks, backend TLS; A8: trusted-proxy header, hop, and configuration |
| Migrations | PostgreSQL source of truth (deletion ledger excepted); one process; forward-only with no down-migration; rollback is a pre-upgrade restore subject to the ledger gate; the tool and application mode are the implementer's choice within those constraints | Ordered chain in the backend package, explicit operator action, backup first | O4: version and checksum recording, serialization, expand-and-contract, mismatch refusal (the tool and application mode are `D2`) |
| Observability | No secrets or invitation codes in logs; auth-event content rule; durable audit records for credential and session actions and for the four ADR 0011 administrator actions, each written with its action, which fails if the record cannot be written (ADR 0015) | Structured logs, request correlation, health/readiness, delivery-lag and queue metrics, restore gate visible | O7: stack, sinks, log retention, health endpoint exposure, audit storage, retention, atomic coupling mechanism, and readers (A18), and access-log handling for invitation codes (Q7) |
| Backup and restore | 90-day backup default and the only approved place deleted content may remain; before exposure deletions are reapplied, expired edit-history retention is enforced, every restored session and outstanding invitation is invalidated, and every account signs in again (ADR 0015); the deletion ledger lives outside the restored database, is independently protected from it and its backups, has a verifiable reapply, and the gate is fail-closed; no API route; a password changed after the backup may be lost and safe handling remains unresolved (ADR 0015) | Encrypted off-host backups, periodic restore drills, quarantine restore, ledger reapply and the other pre-exposure corrections, fail-closed exposure gate | O5, O6: type, schedule, RPO/RTO, configurability; ledger contents, storage, protection mechanism, verification scheme, and evidence; mechanisms and evidence for retention, session, and invitation corrections and credential-rollback handling (M4) |
| Capacity and upgrades | 500 users, one process, no broker or replicas; rollback is package rollback plus data restore subject to the ledger gate and the other pre-exposure corrections | Measure and document limits; backend-first upgrade with backup; drain WebSockets | O8: targets, downtime, compatibility window beyond the additive rule, rollback authority |
| Operator credentials | Setup is an operator-run command-line action that creates the first instance administrator; appointment to and removal from instance-administrator authority is an operator-run command-line action, subject to the zero-administrator invariant; no first-registrant promotion; no shipped credential (`02` P30; ADR 0015) | Least-privilege runtime database role, separate migration role, run-time secret supply | O9: secret mechanism, rotation, bootstrap credential delivery and recovery (A10); the lifecycle command's shape, account identification, live-versus-stopped operation, session effect, and audit (A10; ADR 0015) |

## Proposals

### Build and publication

**P1 — Both artifacts build from one clean checkout without contacting a public registry.** A backend build produces
the installable backend package and the OpenAPI schema artifact; a frontend build consumes that artifact and
produces the deployable frontend package. Dependency resolution, where needed, uses a pre-populated local cache
or an operator-controlled index so the build does not depend on public registry availability. No command,
tool, or pin is selected here.

**P2 — The backend package carries everything a deployment needs to run and migrate.** It contains the
application code, the schema migrations, and the deterministic OpenAPI schema artifact (`05` P16). It contains
no test fixtures, development credentials, generated example secrets, or environment-specific configuration.

**P3 — The frontend package carries a deployable build and the committed generated output.** It contains the
built frontend assets and the generated request and response types, or the client output, produced from the
schema artifact (`05` P17). The generated output is committed and deterministic; whether it records the
generator, its version, the source schema version, or a hash is `05` S4's. Whether the package also
carries source for operator extension is `O1`'s and area 7's; a prebuilt-only package would block the
frontend extension API v1 ADR 0012 requires unless the build is reproducible from the repository.

**P4 — Generated types are checked in CI, and runtime compatibility is additive.** The OpenAPI schema is the
source; generated TypeScript is committed and deterministic, and CI regenerates it and fails when the committed
files differ, naming the files that drift (ADR 0012; `05` P14, P18). Within `/api/v1`, changes are additive, so
an older generated client keeps working against a newer backend; the deployment does not reject a client
because its generated schema differs, and no exact schema-hash or schema-version runtime check is defined
(ADR 0012). The generator, its exact version, and the command are the implementer's choice within those
constraints and are recorded with the implementation's pinned dependencies (`D1`; ADR 0014); the output
location and whether the output records a schema version or hash are `05` S4's; how a deployment handles skew
beyond the additive rule is `05` S1's.

**P5 — Publication is an explicit operator or maintainer action, never a build side effect.** Building does not
publish to PyPI or npm. Publication credentials are supplied by the publisher and never committed. Whether
publication uses a long-lived token, trusted publishing, or another mechanism is `O1`'s.

**P6 — Build-time extensions are included where the operator builds, not loaded later.** An operator who adds
trusted code adds it to the build inputs of the backend or frontend package. The frontend exposes a documented
extension API whose first version is v1; v1 includes a versioned manifest in which an extension declares the
interface version it targets and at least one documented navigation contribution point (ADR 0012; ADR 0014).
The backend has no plugin API, hook registry, manifest, dynamic loader, contributed route, permission, role, or
event type, and no stable internal module API; a backend change is a change to the operator's own build,
including its migrations (ADR 0012). The deployment refuses to run a frontend extension built against an
incompatible interface version. The manifest's format and fields, the navigation point's contract, further
points, compatibility rules within v1, build and verification, CSP interaction, and distribution remain open
(area 7).

**P7 — No secret or user data crosses the build boundary.** Build logs, artifacts, and package metadata contain
no database credential, bootstrap credential, session value, customer content, or deployment-specific origin
list. A test fixture that needs a credential uses a test-only value that is obviously not production and is not
packaged (see "Testing").

### Configuration surface

**P8 — One validated configuration surface, with secrets supplied separately.** Non-secret settings enter
through one operator-controlled surface; secret values enter through a separate run-time channel (`P14`). The
two are not merged into one committed file. The backend validates the whole surface at startup and reports every
missing or malformed required value. Whether an invalid value stops the process or refuses only the affected
feature is decided by the owning question — `02` A22 for the origin list, `O2` for the rest — but a missing
security-relevant value never widens access (`P9`).

**P9 — Missing security-relevant configuration never means "permit" or "unlimited".** A missing approved-origin
list refuses handshakes (ADR 0004). A missing rate-limit setting falls back to the implementer's documented
safe default, never to no limit (`02` P37; ADR 0015). A forwarding header that cannot be attributed to a
configured trusted proxy never chooses
the rate-limit source (ADR 0014); what the deployment does when no trusted proxy is configured is `02` A8's. A
missing database connection or setup state refuses the affected operation. This follows the confirmed
fail-closed decisions and does not choose any key or value.

**P10 — Unknown configuration keys are rejected, not ignored.** A typo in a security setting must fail visibly
rather than silently leave the default in force. Whether unknown keys stop the process or are reported while the
rest of the surface starts is decided with `O2`; either way the unknown key is reported.

**P11 — Precedence is fixed and documented once the format is chosen.** If the surface supports more than one
source (for example a file plus environment overrides), precedence is total and documented, and a secret value
supplied through the secret channel wins over any non-secret copy. Whether multiple sources exist is `O2`'s.

**P12 — No configuration key is named before its policy exists.** `02`, `04`, and `05` each name no key for the
same reason: a name would freeze a decision the user has not made. This document therefore names no key of its
own. The "Configuration" table lists the properties area 6 will own and the question that must be answered
first. When a question is answered, the answering change names each property, its top-level key, accepted
values, and the missing-value default, and checks the name against every key already in use. No key is in use
today.

**P13 — The surface is inspectable without exposing secrets.** An operator can see which values are in effect
and which defaults applied, with secret values redacted. The representation (a startup summary, a diagnostic
readout, or a health detail) is `O7`'s and `O2`'s, but it never prints a secret, a session value, a password
hash, or a digest (ADR 0003).

### Secrets and operator credentials

**P14 — Secrets are supplied at run time and never committed or packaged.** A secret is provided through the
operator's chosen mechanism (`O9`): an environment variable, a mounted file readable only by the service
account, or a secret manager. It is not stored in the repository, the package, the configuration file, build
output, a log line, an error body, or a crash report. This implements ADR 0003's "never logged" rule and `02`
P30's "no shipped credential".

**P15 — The runtime database role is least-privilege and is not the migration role.** The process that serves
users holds only the rights it needs on the application schema. Schema changes run under a separate role that
can alter schema but does not serve traffic. This limits what an application compromise or a serving-path bug
can change. The exact role names and grants are `O9`'s.

**P16 — Bootstrap and operator credentials are one-time or rotatable, and never defaulted.** The first instance
administrator is created by the confirmed operator-run command-line action (ADR 0012; `02` A10). Appointment to
and removal from instance-administrator authority is the same kind of operator-run action (ADR 0015); removal is
subject to the zero-administrator invariant and is refused where it would leave a server without an
administrator who is a current member. Whatever the commands' shape, they ship no default administrator
password, do not log the credential, and do not silently create a second administrator or repeat a completed
appointment or removal on a re-run (`02` P30, P31; ADR 0015). Database credentials and any future SSO client
secret are rotatable without a schema change. The commands' packaging and invocation, their credential input,
account identification, live-versus-stopped operation, re-run and interrupted-run behaviour, session effect,
audit, and the rotation procedure and its downtime are `O9` and `02` A10's (ADR 0015).

**P17 — Password hashes and session digests are treated as sensitive stored data, not reusable secrets.** A
database backup or dump contains them, so the backup's access control and encryption (`P40`) cover them. A
reader of the database still cannot present a session digest to authenticate (ADR 0003); the protection is
access control and encryption, not secrecy of the column's existence.

### Deployment topology, TLS, and WebSocket proxying

**P18 — The supported deployment shape is one public origin behind a TLS-terminating reverse proxy.** This is
confirmed by ADR 0012: the proxy serves the frontend build and forwards HTTP and WebSocket traffic to the
backend; the backend is reachable only through that proxy; the approved-origin list has one explicit entry for
the deployment's frontend. PostgreSQL is reachable only by the backend, on a private interface or a managed
endpoint. No component is exposed directly on a public interface except the TLS listener. The proxy product and
configuration, certificate management, timeouts and keepalive, loopback development mode, CSP, health checks,
and whether the backend may also terminate TLS remain `O3`'s.

**P19 — Split-origin or CORS deployment is not part of the first release.** ADR 0012 confirms one public
origin; a split frontend/API origin, CORS posture, or separate static host would be later work. Because there is
one origin, the browser's cookie handling and the WebSocket origin check line up without a CORS decision, and
each staging or preview host is still its own explicit origin entry. `05` S6 and `O3` do not reopen this; they
cover only the proxy, CSP, and contract details that remain open.

**P20 — The proxy passes `Upgrade`, `Connection`, and `Origin` unchanged, and the backend never trusts forwarded
headers for origin approval.** The approved-origin list is operator configuration or a configured base URL,
never `Origin`, `Host`, `X-Forwarded-Host`, `Referer`, or any other request-supplied value (ADR 0004). A proxy
that rewrites `Origin` or drops the upgrade headers breaks a supported deployment; the proxy configuration is
part of the operator's installation and is checked by the tests below. Which proxy product and configuration
syntax are used is the operator's choice, not this document's. The same proxy is the only source a rate limit
sees, so the backend establishes the counted source through the configured trusted proxy chain: a forwarding
header is honoured only when it arrives from a configured trusted proxy, and an untrusted request cannot choose
the value the limit is keyed on (ADR 0014). The header names, trusted-hop rule, and trusted-proxy configuration
are `02` A8's; the operator's proxy must be able to supply what that rule needs.

**P21 — Proxy timeouts do not silently kill an idle authenticated WebSocket.** Long-lived connections need an
idle timeout that either exceeds the client's keepalive interval or is paired with a keepalive the client and
server both implement. The exact values and whether a keepalive exists are `O3`'s and area 4's (M2). A proxy
default that closes idle sockets must be documented as a deployment requirement, not discovered in production.

**P22 — Access logs contain no credential, no handshake ticket, and no invitation code.** Because neither the
session credential nor a handshake ticket travels in a URL (ADR 0005), the request line is safe by construction,
and the deployment must not add a query parameter or path segment carrying either. An invitation code is
different: a link may carry it in a URL, but only while the invitation page and any redirect keep it out of a
`Referer` header to another origin and the server does not record the request line, query string, or path
containing it in a log (ADR 0011). A logged request line, query string, or path that contains one is the leak
ADR 0011 forbids; how the application and the proxy avoid it is Q7's mechanism, and the deployment's access-log
configuration is this area's and `O7`'s. If the operator enables body logging, it is off for authentication
endpoints, invitation issuance and acceptance, and the WebSocket upgrade; whether proxy-level logging is
permitted at all is `O7`'s.

**P23 — Loopback development is not a supported production topology.** A browser treats loopback differently
for `Secure` cookies. ADR 0012 leaves whether a loopback development mode exists, and how it is gated, open
(`O3`). A development setup that runs without TLS is a development-only mode and is never described as a
supported deployment.

**P24 — No CDN, cache, broker, or object store is assumed.** The first release serves the frontend build and the
API from the deployment's own components. Introducing a CDN, a shared cache, Dragonfly, or Ceph S3 is later work
and would need its own decision.

### Migrations

**P25 — The backend package carries an ordered, versioned migration chain.** Each migration is applied once,
recorded in the database with an identifier and a checksum or equivalent marker, and is never edited after it
has shipped. The database records the schema version the deployment is at. The migration tool is the
implementer's choice within the confirmed constraints (`D2`; ADR 0014); the exact recording representation is
`O4`'s, and the chain's presence in the package is `P2`.

**P26 — A migration is an explicit operator step before the new backend serves traffic.** The operator takes a
verified backup, stops or drains the old process, applies pending migrations, starts the new backend, and only
then exposes it. Automatic migration on process start is not proposed, because it makes a failed start and a
partially migrated schema hard to distinguish. Whether migrations run automatically is the implementer's
choice within ADR 0014's constraints (`D2`), not an open question; this document proposes the explicit step.

**P27 — A migration run is serialized.** The migration step takes a database lock or advisory lock so two
operators or a retry cannot apply the same chain concurrently. It is idempotent up to the recorded version: a
re-run after an interrupted migration resumes from the last committed migration rather than restarting the
chain.

**P28 — A failed migration leaves the database at its previous recorded version or reports exactly where it
stopped.** Each migration is transactional where PostgreSQL allows it. A migration that cannot be transactional
must say so, and the operator procedure must treat a partial state as requiring a restore rather than a retry.
No migration silently continues after an error.

**P29 — The backend refuses to serve against an unexpected schema version.** If the database is older than the
package expects, the backend refuses to serve and reports the migration requirement; if it is newer, the backend
refuses to serve rather than assume compatibility. Readiness is false in both cases. This prevents a rolling
deployment from writing through a schema it does not understand, which matters even with one process because
the old and new package can both exist during an upgrade.

**P30 — Destructive schema changes use an expand-and-contract sequence.** Dropping or renaming a column or table
that the previous release still reads is split across at least two releases: expand and dual-write or backfill,
then contract after the previous release is out of service. A single-release destructive migration is allowed
only when the data is not needed by the previous release and the operator accepts an irreversible step; the
policy is `O4`'s.

**P31 — Migrations are forward-only and rollback is a restore.** ADR 0012 confirms that the first release ships
no down-migration. Rolling back a release that migrated the schema means restoring the pre-upgrade backup and
the previous packages, losing writes made after that backup, and the restore must reapply the deletion ledger
before exposure (ADR 0010; ADR 0012). The migration tool and application mode are the implementer's choice
within those constraints (`D2`; ADR 0014); the version and checksum recording, serialization,
expand-and-contract, and mismatch refusal remain `O4`'s; the rollback authority and downtime remain `O8`'s. A
down-migration is not part of the first release.

**P32 — Extension code and its schema changes are part of the operator's build and the same chain.** Trusted
build-time extensions that need schema changes add migrations to the same ordered chain and are subject to
`P25` to `P31`. The extension interface version is checked at build or startup (`P6`). How extensions declare
migrations belongs to area 7.

### Observability

**P33 — Logs are structured and carry a request or connection identifier.** Each HTTP request and WebSocket
connection gets an identifier that appears in its log lines and in the error body's correlation field where the
contract has one (`05` T12). The backend logs the event, the outcome, the account identifier when known, and
the client origin, without request bodies, message content, passwords, hashes, session values, or digests (ADR
0003; `02` P35).

**P34 — Authentication, authorization, migration, backup, restore, and configuration events are logged.** At
minimum: successful and failed sign-ins, sign-outs, session revocation, bootstrap, setup completion,
registration refusal before setup, rate-limit refusals, invitation acceptance outcomes without the code,
invitation issuance, migration start and result, backup start and result, restore start, verification result,
exposure decision, and configuration validation failure. The audit records ADR 0003 requires for administrator
credential and session actions, and ADR 0011 requires for instance-administrator direct-message reads,
administrator previous-version reads, server-administrator deletion of another member's server message, and
server recovery, are separate from ordinary logs and durable: each is written to durable storage that survives
a process restart and is not only an in-memory entry or an uncollected log stream, and each is written as part
of the action it records, so the action fails if the record cannot be written (ADR 0014; ADR 0015). Their
storage, retention, readers, full field set, and the atomic coupling mechanism are `02` A18 and `O7`. Neither an
ordinary log line nor an audit record carries message or conversation content, a
credential or session value, or an invitation code (ADR 0003; ADR 0011).

**P35 — Health and readiness are separate and content-free.** Liveness reports that the process runs. Readiness
reports whether the deployment can serve: database reachable, schema at the expected version, and no restore
gate active. A readiness response never contains user content, a session value, a secret, or an internal error
string. Whether the health endpoints are public, authenticated, or network-restricted is `O7`'s.

**P36 — Delivery lag and queue depth are observable.** The dispatcher's read lag and each connection's queue
depth are exposed as operational signals (`04` P7). Their names, units, and whether they are metrics, log
fields, or both are `O7`'s; no monitoring stack is selected.

**P37 — Metrics carry no user content and no unbounded labels.** Counters and gauges may name an endpoint, an
outcome, an event type, or a queue, but not an account, a channel, a message, a conversation, or a free-form
value that grows without bound. A metric label set that grows with users is a memory leak and a privacy
exposure, not an observation. The metric backend is `O7`'s.

**P38 — Log and audit retention is an operator policy and is documented, not unbounded by accident.** Ordinary
logs have a stated retention; audit records have whatever retention `02` A18 settles. Neither is silently
infinite, and neither is shortened below what incident response needs. The values, defaults, and storage are
`O7`'s.

### Backup, restore, and retention

**P39 — Backups cover PostgreSQL durable state and are taken consistently.** A backup is a consistent snapshot
of the database, not a file copy of a running data directory, unless the chosen mechanism provides equivalent
consistency. The backup mechanism, type (logical, physical, or point-in-time recovery), schedule, and retention
configuration are `O5`'s. The event log's inclusion is `04` M3 and M4's; this document does not assume it is or
is not included. The deletion ledger is not part of this backup: it lives outside the database being restored
and must survive independently of every backup taken from that database (ADR 0010).

**P40 — Backups are encrypted in transit and at rest, access-controlled, and stored outside the deployment
host.** A backup contains password hashes and session digests (`P17`), so it is as sensitive as the database.
Access is limited to the operator or a backup service, and the storage is not the same volume that a host loss
destroys. The storage product is the operator's; no S3, Ceph, or Dragonfly assumption is made (ADR 0001).

**P41 — Backups expire after 90 days by default, and expiry is enforced by a scheduled action.** The 90-day
default is confirmed (ADR 0002). Whether the operator may configure the period, the schedule, and the type is
open (`01` Q16). Expiry is a deliberate deletion with an observable result, not a best-effort cleanup; the test
uses an injected clock. Deleted content may remain until expiry; how expiry is enforced is `O5`'s, and no
longer period is approved. The ledger has a separate retention obligation: it must survive at least as long
as any backup that could contain deleted content (ADR 0010). How that period is derived and enforced is open
(`O6`).

**P42 — Restore is a gated procedure outside the product, with no product route.** A restore runs outside the
product (no API route reads a backup; `05`, "Deleted content"). It brings data into quarantine, reapplies message
deletions from the approved ledger, enforces expired edit-history retention, invalidates every restored session
and outstanding invitation, requires every account to sign in again, verifies the result, and only then exposes
the deployment. The operator or a delegate the operator authorizes performs it; no service user and no instance
administrator can trigger it through the API. Who may authorize a restore, and whether a restore is audited and
with what fields, is open (`O6`). ADR 0011 audits an instance administrator's server recovery, which is a product
action and not a restore, and it does not settle whether a restore is audited. The restore is also a credential
rollback for every password changed after the backup, and safe handling of that is open (`O6`; ADR 0015).

**P43 — A restore never exposes deleted content, and exposure fails closed.** The confirmed outcome is that
deletions are reapplied before exposure (ADR 0002), and ADR 0010 confirms the fail-closed gate. ADR 0014 adds
that the ledger is independently protected and that the operator's procedure must be able to establish both
that the ledger is intact and covers the period the restore needs and that the reapply completed. ADR 0015 adds
that expired edit-history retention, every restored session and outstanding invitation, and a required sign-in
are corrected before exposure. This document proposes the operational shape:

1. The restored deployment starts in quarantine, not reachable by service users.
2. Deletions recorded after the backup are reapplied from the approved ledger, which lives outside the restored
   database and is protected independently of it and its backups (ADR 0010; ADR 0014; the ledger's contents
   and reapply procedure are `O6` and `04` M4).
3. The reapply is verified against the ledger, the result and the evidence that the ledger is intact and
   covers the period are recorded, and the procedure does not proceed on a claim it has not established.
4. Edit history older than the configured retention period — 90 days by default — is not restored to
   visibility (ADR 0002; ADR 0015).
5. Every session present in the restored data is invalidated, so no credential issued before the restore
   authenticates afterwards (ADR 0015).
6. Every outstanding invitation in the restored data is invalidated, so a code used, expired, or revoked after
   the backup cannot be accepted from the restored copy (ADR 0015).
7. Every account is required to sign in again; step 5 is what makes this true, and no pre-restore session
   survives it (ADR 0015).
8. Only after all corrections and verification does the deployment begin accepting HTTP and WebSocket traffic.

If the ledger is missing, unreadable, incomplete, unverifiable, or its protection cannot be established, or if a
retention, session, or invitation correction cannot be completed, the restore is refused and the deployment
stays unexposed. A running process that cannot verify is not ready (`P35`) and must not be reachable as a
service endpoint. The fail-closed exposure rule is confirmed by ADR 0010; the quarantine, protection mechanism,
verification mechanics, the order among the corrections, and their evidence are `O6`'s; the independent
protection and verifiability are confirmed by ADR 0014, and the corrections by ADR 0015. A restore is a
credential rollback for every password changed after the backup: the earlier hash may be restored and a
superseded password can authenticate again. No reset, forced change, notification, or re-authentication is
approved, and how the rollback is communicated and handled is open (`O6`; ADR 0015).

**P44 — Backup and restore are tested by restoring, not by trusting the backup job's exit code.** A periodic
restore drill restores a backup into an isolated environment, reapplies deletions, enforces expired edit-history
retention, invalidates restored sessions and invitations, checks the sign-in requirement, verifies, and discards
the result. The cadence, environment, and whether the drill uses production data or a synthetic set are `O5`'s. A
drill may test the backup and quarantine mechanics before the ledger and correction mechanisms are settled, but
it may not assert that the restore meets the deletion, retention, session, or invitation requirements until `O6`
and `04` M4 settle their mechanisms; ADR 0014 fixes that the reapply must be verifiable, and ADR 0015 fixes the
corrections.

**P45 — A restored deployment is not a replay source and does not resurrect events, content, sessions, or
invitations.** A backup is not a replay source for clients (`04` P10). Event rows carry identifiers and metadata,
never a message body (ADR 0012), so a restored event log cannot supply a deleted body from an event payload. A
restored active store must not return a deleted message, and a restored deployment must not resurrect a session
or an outstanding invitation that was revoked, ended, used, or expired after the backup; that is why every
restored session and invitation is invalidated before exposure (ADR 0015). Whether event-log rows or their
backups are subject to the deletion reapply is open (`04` M3, M4), so this document claims no guarantee about
event-log backups and treats them as part of `O6`'s verification surface.

### Capacity and upgrades

**P46 — The deployment documents its measured limits rather than claiming unmeasured capacity.** The confirmed
expectation is about 500 users, not necessarily concurrent, on one backend process (ADR 0001). The operator
documentation states the tested concurrent HTTP rate, concurrent WebSocket connections, message rate, database
size, and backup/restore time for the release, measured on a stated environment. The targets and the definition
of "supported load" are `O8`'s; no number is invented here.

**P47 — Backpressure is bounded and visible.** WebSocket queues are bounded (`04` P7), database connections come
from a bounded pool, and a pool or queue at its limit is reported through readiness or an operational signal
rather than growing until the process dies. The queue-overflow policy is `04` M2's; this document requires that
the deployment expose the condition.

**P48 — The upgrade order is backend first, then frontend, with a backup before any migration.** Because the two
packages are separate and may be built apart (`05`, "Versioning and compatibility"), the operator upgrades the
backend and applies migrations first, verifies readiness, then deploys the frontend. Within `/api/v1`, changes
are additive, so an older generated client keeps working against a newer backend; the deployment does not
reject a client because its generated schema differs (`P4`). A frontend that needs an operation the backend does
not provide fails per operation, and how a deployment detects or handles skew beyond the additive rule is
`05` S1's. The generated output is a build artifact, not a runtime exact-schema promise (`05` P14).

**P49 — WebSocket connections are drained on shutdown.** A graceful shutdown stops accepting new connections,
tells connected clients to reconnect, and closes them after a bounded interval or when they disconnect. Committed
events remain in PostgreSQL, so a reconnect replays or resyncs according to the answers to `04` M2 and M3. The
bound and the client-visible signal are `O8`'s and area 4's.

**P50 — Upgrades are operator-initiated; there is no auto-update.** A deployment applies a release when the
operator chooses, after reading the release notes and taking a backup. Security fixes follow the same path. The
maintenance window, whether downtime is required, and the notification policy are `O8`'s.

**P51 — Rollback is package rollback plus a data restore, with a stated data-loss boundary.** ADR 0012 confirms
that rolling back to a previous backend or frontend release after a migration means restoring the pre-upgrade
backup and the previous packages; no down-migration exists. Writes made after that backup are lost, and the
restore must reapply the deletion ledger and complete the other pre-exposure corrections before exposure (ADR
0010; ADR 0012; ADR 0015). The documentation states this before the operator upgrades, and the backup is verified
before the migration starts. Whether the first release supports any zero-downtime upgrade is `O8`'s; with one
process, it is not proposed.

## Open risks and requirements

These are risks the first release cannot close by this document alone. Each states the confirmed requirement,
why it is not yet satisfied, and what any approved answer must provide. None is a guarantee, and no
implementation may present one as settled.

### Risk 1 — The restore deletion ledger's mechanism is unspecified

- **Confirmed:** deleted content may remain only in Concord-controlled backups with a 90-day default, and
  restored data must have message deletions reapplied before exposure (ADR 0002). The deletion ledger is the
  authority for deletions made after a backup, must live in a protected store outside the database being
  restored, must survive at least as long as any backup that could contain deleted content, and must gate
  exposure fail-closed (ADR 0010). ADR 0014 adds that its protection is independent of the database and its
  backups, so restoring the database, handling its backups, or compromising either cannot write to the ledger
  or discard it, and that the operator's procedure must be able to establish both that the ledger is intact
  and covers the period and that the reapply completed.
- **Not satisfied:** ADR 0010 fixes the ledger's independence, durability relationship, and fail-closed gate,
  and ADR 0014 fixes the independent protection and the verifiability, but the ledger's contents, storage
  technology, protection mechanism, retention enforcement, reapply order, verification scheme and evidence, and
  quarantine mechanics are open (`04` M4; `01` Q16; `O6`). ADR 0015 adds the retention, session, invitation, and
  sign-in corrections beside the ledger gate; they do not settle the ledger mechanism. A backup taken before a
  deletion cannot, by itself, know about the deletion.
- **Why it is hard:** the ledger must survive the loss that makes a restore necessary, must cover deletions
  that happened after the backup, and must be trustworthy enough that "reapplied" can be verified rather than
  assumed. A ledger stored only inside the same database snapshot is restored to its own past and cannot
  correct it. A ledger stored only on the failed host is lost with it, so the approved answer puts it outside
  the restore boundary.
- **Requirements any approved mechanism must meet:**
  - Durability independent of the data being restored: a deletion recorded after backup B is discoverable when
    B is restored, even if every database copy in B predates it (ADR 0010).
  - Coverage: the ledger records deletions for at least as long as the longest backup retention the deployment
    may restore, and survives every backup that could contain deleted content (ADR 0010); how that period is
    derived and enforced is open.
  - Integrity: the restore can tell that the ledger is complete for the covered period, not merely readable; a
    silently truncated ledger is a failure, not an empty correction set. The ledger's protection is independent
    of the database and its backups (ADR 0014).
  - Verification: the reapply result is checkable against the ledger, the evidence is retained for the operator
    and, if approved, an audit record, and the procedure establishes both the ledger's integrity and coverage
    and the reapply's completion before exposure; the verification mechanism and evidence format are open, but
    the requirement that such evidence exists and is checked is fixed (ADR 0014).
  - Fail-closed: an unavailable, unreadable, incomplete, or unverifiable ledger refuses the restore and keeps
    the deployment unexposed (`P43`; ADR 0010).
  - Narrow exception: the ledger is the only approved durable store outside PostgreSQL and records deletion
    facts rather than content. It does not approve replicas, client caches, event-log archives, or any other
    external store, and it creates no new place deleted content may remain (`01` Q16; ADR 0010).
- **Owner:** `04` M4 and `O6`, with `01` Q16 for retention configuration.

### Risk 2 — Exposure must fail closed, including when verification cannot run

- **Confirmed:** restored data must not be exposed before deletions are reapplied (ADR 0002), and a restore
  fails closed until the approved ledger is reapplied (ADR 0010). Before exposure the restore also enforces
  expired edit-history retention, invalidates every restored session and outstanding invitation, and requires
  every account to sign in again (ADR 0015). The origin check and handshake rules also fail closed when their
  configuration is missing (ADR 0004).
- **Not satisfied:** the fail-closed rule is confirmed, but no approved procedure defines what "quarantine" is,
  how exposure is prevented, or what happens when the verification tool cannot run (`O6`). The mechanisms and
  evidence for the retention, session, and invitation corrections, the order among them, and safe handling of a
  password changed after the backup are also open (`O6`; ADR 0015).
- **Requirements:**
  - A restored deployment has a state in which it accepts no service-user HTTP request and no WebSocket
    upgrade. A process that is up but unverified is not that state.
  - The gate is enforced by the deployment (network or process), not by a UI flag or a convention.
  - A missing or failed verification, or a retention, session, or invitation correction that cannot be
    completed, is a refusal, never a warning followed by exposure.
  - The ledger's protection is independent of the database and backup system being restored, and the procedure
    establishes the ledger's integrity and coverage and the reapply's completion before exposure (ADR 0014).
  - Edit history older than the configured retention period — 90 days by default — is not restored to
    visibility; every session and outstanding invitation in the restored data is invalidated; every account
    signs in again (ADR 0015).
  - A restore is documented as a credential rollback for every password changed after the backup, and the
    known limitation is stated; no reset, forced change, notification, or re-authentication is presented as
    approved while safe handling remains open (ADR 0015).
  - The same fail-closed rule covers a fresh deployment whose required configuration is absent: the deployment
    reports unready and refuses the affected traffic rather than serving with a default that widens access.
  - The decision to expose is observable and, if the user later requires it, auditable (`P34`, `O6`, `O7`).
- **Owner:** `O6`, with `O3` for the network boundary and `01` Q16 for the retention period.

### Risk 3 — The event log's backup and deletion treatment is open

- **Confirmed:** the event log is not the message archive, a log purge must not delete messages, and the log is
  internal to one deployment (ADR 0001; `04` P1, P10). Event rows carry identifiers and metadata, never a
  message body (ADR 0012).
- **Not satisfied:** whether the event log is included in backups, whether its rows or backups are subject to
  message deletion, and how a restored log relates to a reapply are open (`04` M3, M4).
- **Requirements:**
  - The backup procedure states whether the event log is in scope. Silence is not an answer.
  - If it is in scope, the restore applies the same deletion reapply and verification to it (`P43`, `P45`).
  - A restored log is not used to reconstruct a deleted body or to bypass the active store's deletion state;
    event rows carry no body (ADR 0012), so an event payload cannot supply one, and a restored log or its
    backups are not treated as an alternative source of deleted content (`04` P11).
  - The ledger exception does not put the event log or its backups outside the database being restored;
    event-log retention remains `04` M3's (ADR 0010).
  - Event-log retention and backup retention are reconciled with ADR 0001's no-loss property (`04` P10, M3);
    a retention that purges an event before delivery can observe it must be an explicit decision, not an
    accident.
- **Owner:** `04` M3 and M4, with `O5` and `O6`.

### Risk 4 — Proxy configuration and WebSocket correctness remain open

- **Confirmed:** a supported deployment serves the frontend and API from one public origin behind a
  TLS-terminating reverse proxy, the backend is reachable only through that proxy, and the approved-origin list
  has one explicit entry (ADR 0012). A `Secure` cookie requires TLS, and approved origins come from operator
  configuration, never from a request-supplied value such as `Origin` or a forwarded host (ADR 0004). The three
  rate-limit domains each count a source established through the deployment's configured trusted proxy chain,
  and a forwarding header is honoured only from a configured trusted proxy (ADR 0014).
- **Not satisfied:** the proxy product and configuration, certificate management, idle timeouts and keepalive,
  loopback development, CSP, health checks, and whether the backend may also terminate TLS are open (`O3`;
  `05` S6). The header names, trusted-hop rule, trusted-proxy configuration keys, the unset default, enforcement
  location, rate-limit windows, further keying, and refusal response are open (`02` A8); the safe default
  thresholds are the implementer's choice and the operator can override them (ADR 0015).
- **Requirements:**
  - No supported deployment sends a password, session credential, or WebSocket handshake over plain HTTP to a
    service user.
  - The proxy serves the frontend and forwards `Upgrade`, `Connection`, and `Origin` unchanged, and the
    backend's approval list is configuration, never a forwarded header.
  - Each rate limit counts a source established through the configured trusted proxy chain; a forwarding header
    from a source that is not a configured trusted proxy is never authoritative, and a client cannot mint a
    fresh key per attempt (ADR 0014). What the deployment does when no trusted proxy is configured stays open
    with `02` A8 and `O3`.
  - A misconfigured proxy or missing origin configuration refuses handshakes rather than approving them
    (ADR 0004 to ADR 0006).
  - The operator documentation names the one origin the deployment must configure, states that a staging or
    preview host needs its own entry, and says that a split-origin deployment is not supported in the first
    release (ADR 0012).
- **Owner:** `O3`, with `02` A22 and `05` S6.

### Risk 5 — Operator credentials and secret handling can undo the authentication design

- **Confirmed:** no shipped credential, setup is an operator-run command-line action, no first-registrant
  promotion (ADR 0003; ADR 0012; `02` P30), appointment to and removal from instance-administrator authority is
  the same kind of operator-run action subject to the zero-administrator invariant (ADR 0015), and the session
  credential is never logged (ADR 0004, ADR 0005).
- **Not satisfied:** the secret source, rotation, database role model, the setup command's shape and credential
  input, bootstrap credential delivery, and recovery when the bootstrap credential is lost are open (`O9`, `02`
  A9, A10). The instance-administrator lifecycle command's name, flags, prompts, credential input, packaging,
  account identification, live-versus-stopped operation, re-run behaviour, session effect, and audit are open
  (`O9`, `02` A10; ADR 0015).
- **Requirements:**
  - No default or example credential is packaged, committed, or documented as usable.
  - The runtime database role cannot change schema; the migration role does not serve traffic (`P15`).
  - Secrets are supplied at run time, are absent from artifacts, logs, error bodies, and crash output, and are
    rotatable without a schema change (`P14`, `P16`).
  - The lifecycle command refuses an instance-administrator removal that would leave a server without an
    administrator who is a current member; appointment and removal are not a registration side effect and not
    an in-product operation by another administrator (ADR 0015).
  - A lost bootstrap credential has a stated path or an explicit statement that none exists (`02` P39); it is
    never "reset by editing the database" as an undocumented operator trick.
- **Owner:** `O9`, with `02` A9, A10, A19.

### Risk 6 — Package identities and publication are unapproved

- **Confirmed:** a PyPI backend package and an npm frontend package, separately deployable, with build-time
  extensions (ADR 0001).
- **Not satisfied:** the package names, registry scope, publication identity, versioning scheme, frontend
  package contents, and signing or provenance are open (`O1`).
- **Requirements:**
  - No name is reserved, registered, or published as part of this specification.
  - A published name is owned by the project and cannot be confused with an unrelated package; the publication
    identity is documented before the first release.
  - Versioning and additive compatibility are recorded where the two artifacts meet (`P4`); the scheme is
    `O1`'s.
  - The frontend package supports the operator's build-time extension path, or says explicitly that extension
    requires building from the repository.
  - No publication credential is committed or embedded; publication is an explicit action (`P5`).
- **Owner:** `O1`.

### Risk 7 — Audit durability and invitation storage add operational obligations

- **Confirmed:** every action the accepted records require to be audited produces a durable record that
  survives a process restart and is not held only in memory, dropped as a best-effort log line, or emitted
  only to a stream an operator may not have collected (ADR 0014). The record is written as part of the action,
  and the action fails and reports failure if the record cannot be written, so a completed audited action
  always has its record (ADR 0015). An invitation code is generated at high
  entropy from a cryptographically secure random source and stored only as a digest, never verbatim, so a
  reader of stored data or a copy cannot present the stored value as an invitation (ADR 0011; ADR 0014). Its
  exact encoding and the safe default rate-limit thresholds are the implementer's choice, and the operator can
  override the thresholds (ADR 0015).
- **Not satisfied:** the audit record's storage, retention, readers, full field set, whether refused attempts
  are recorded, and the atomic mechanism that couples the record to the action are open (`02` A18; `O7`). The
  invitation code's numerical entropy floor and length, digest algorithm, salting or peppering, where a pepper
  secret lives, lookup form, and delivery are open (`01` Q7); the encoding itself is delegated (ADR 0015).
- **Requirements:**
  - An audit record said to exist persists across a restart and is not satisfied by an uncollected log line.
  - An audited action does not complete without its record; if the record cannot be written, the action fails
    and reports failure (ADR 0015). The atomic mechanism is open, but the failure behaviour is fixed.
  - An audited action's failure path is specified before the action is implemented, because durability puts the
    audit write into that path (ADR 0014; ADR 0015).
  - An invitation's stored form is a digest; the code is never stored verbatim, and no artifact, backup, log,
    error body, crash report, metric label, or audit record contains the usable code (ADR 0011; ADR 0014).
    Whether a digest may appear in a log is not decided here.
  - The digest design must verify a presented code without a verbatim copy and must not make the stored value
    presentable as an invitation; the algorithm and salting are `01` Q7's.
- **Owner:** `02` A18 and `O7` for the audit record; `01` Q7 and `02` A8 for the invitation code and rate-limit defaults.

## Configuration

This document adds no configuration key of its own and names none, because every key it would own depends on an
unanswered policy (`P12`). The confirmed defaults below are recorded; no key, accepted-value set, or additional
default is asserted. When the owning question is answered, the answering change adds the key,
values, and default here and checks the name against the keys already in use; no key is in use today.

| Property | Policy owner | Top-level key | Default when missing | Status |
| --- | --- | --- | --- | --- |
| Approved WebSocket origin or base URL | `02` A22 | not named | none; handshakes refused | confirmed fail-closed; one explicit entry in the supported single-origin deployment |
| Registration rate limit | `02` A8 | not named | an implementer-chosen safe default, never unlimited; the operator may override it (ADR 0015) | confirmed configurable; counts a trusted-proxy-established source (ADR 0014); keys, windows, further keying, and refusal response open |
| Sign-in rate limit | `02` A8 | not named | an implementer-chosen safe default, never unlimited; the operator may override it (ADR 0015) | confirmed configurable; counts a trusted-proxy-established source (ADR 0014); keys, windows, further keying, and refusal response open |
| Invitation acceptance rate limit | `01` Q7, `02` A8 | not named | an implementer-chosen safe default, never unlimited; the operator may override it (ADR 0015) | confirmed configurable; separate domain (ADR 0011); counts a trusted-proxy-established source (ADR 0014); keys, windows, further keying, and refusal response open |
| Trusted proxy and forwarding-header rule for rate-limit sources | `02` A8, `O3` | not named | none; header, hops, keys, and the unset default open | property confirmed (ADR 0014); settings open |
| Session lifetime | `02` A1 | not named | 30-day absolute and 7-day idle; fixed by the confirmed decision | confirmed (ADR 0012); boundary treatment open (`02` A25) and which uses reset the idle window open (`02` A26) |
| Session cookie attributes and CSRF token mechanics | `02` A1 | not named | `Secure`, `HttpOnly`, host-only `__Host-`, `SameSite=Lax`, `Path=/`, no `Domain`; remaining attributes and token mechanics open | partly confirmed (ADR 0004, ADR 0012) |
| Session credential length, encoding, digest | `02` A20 | not named | A20's | open |
| Previous-version retention | `01` Q16 | not named | 90 days | confirmed default; a restore enforces expiry before exposure (ADR 0015); keys and boundary open |
| Backup retention | `01` Q16 | not named | 90 days | confirmed default; configurability open |
| Backup schedule and type | `01` Q16, `O5` | not named | none | open |
| Deletion ledger store, protection, and retention | `O6`, `01` Q16 | not named | none | approved outside the restored database and independently protected from it and its backups, with a verifiable reapply (ADR 0010; ADR 0014); storage, protection mechanism, verification scheme, and retention enforcement open |
| Event-log retention and replay window | `04` M3 | not named | none | open; event rows are body-free (ADR 0012) |
| Per-connection queue and backlog bound | `04` M2 | not named | none | open |
| WebSocket session revalidation interval | `02` A23 | not named | at least every 30 seconds | confirmed floor (ADR 0012); a revoked or ended session's connection closes promptly (ADR 0014); the expiry-only case, enforcement, and close reporting open |
| List page size and cap | `05` S3, `O2` | not named | S3's | open |
| Database connection and pool | `O2`, `O9` | not named | none | open |
| Public origin and TLS listener | `O3` | not named | one explicit origin entry for the supported single-origin deployment | topology confirmed (ADR 0012); key, proxy product, and configuration open |
| Bootstrap command inputs | `02` A10, `O9` | not named | operator-run CLI creates the first instance administrator | confirmed action (ADR 0012); command shape, flags, prompts, and credential input open |
| Instance-administrator appointment and removal command inputs | `02` A10, `O9` | not named | none | confirmed operator-run action, subject to the zero-administrator invariant (ADR 0015); name, flags, prompts, credential input, packaging, account identification, live-versus-stopped operation, re-run behaviour, session effect, and audit open |
| Log level and retention | `O7` | not named | O7's | open |
| Audit storage, retention, readers, and field set | `02` A18, `O7` | not named | A18's | open; the four audited actions are confirmed by ADR 0011, each record is durable (ADR 0014) and written with its action, which fails if the record cannot be written (ADR 0015); storage, retention, readers, field set, and atomic mechanism open |

Two consequences follow, and they are requirements rather than proposals:

- A missing value for a security-relevant property never widens access or removes a limit (`P9`).
- A configuration value that is present but invalid is reported, and the affected feature fails closed; whether
  the whole process stops is open for the origin list (`02` A22) and is `O2`'s for the rest.

## Errors

These are operational error identifiers. Transport representation, status codes, and payload shapes belong to
area 5. None is confirmed.

| Error | Raised when | Status |
| --- | --- | --- |
| `ConfigurationInvalid` | A required configuration value is missing or malformed, including a wildcard origin entry or an unparseable base URL | proposed; the process-versus-feature scope follows `O2` and `02` A22 |
| `SchemaVersionMismatch` | The database schema is older or newer than the backend package expects | proposed (`P29`) |
| `MigrationIncomplete` | A migration run stopped before the chain's recorded version | proposed (`P28`) |
| `DeletionLedgerUnavailable` | A restore cannot read, complete, or verify the deletion ledger, or cannot establish its independent protection | proposed (`P43`, `O6`); fail-closed is approved by ADR 0010, independent protection and verifiability by ADR 0014, and the identifier and mechanism remain this area's |
| `RestoreVerificationFailed` | The reapply ran but its result does not match the ledger, or the evidence does not establish the ledger's integrity and coverage and the reapply's completion | proposed (`P43`, `O6`); verification is required by ADR 0010 and ADR 0014, the mechanism and evidence are open |
| `RestoreCorrectionsIncomplete` | A restore cannot enforce expired edit-history retention or invalidate every restored session and outstanding invitation before exposure | proposed (`P43`, `O6`); the corrections and the resulting sign-in requirement are confirmed by ADR 0015, the mechanism and evidence are open |
| `SetupRequired` | An operation is attempted before deployment setup completed | proposed; setup gating is confirmed by ADR 0003, the error's transport is area 5's |

An operational refusal changes no application state. A migration failure leaves the recorded version where the
last successful migration put it (`P28`). A refused restore leaves the deployment unexposed (`P43`). Error
messages and logs never include a secret, a session value, a password hash, a digest, or a database error string
containing one.

## Additional dependencies

None. The repository has no dependency manifest, and this document selects no build tool, package manager,
migration tool, proxy, backup product, monitoring stack, log shipper, secret manager, or container runtime. The
OpenAPI-to-TypeScript generator (`D1`) and the migration tool and application mode (`D2`) are delegated
implementation choices (ADR 0014); neither is selected here, and their exact versions must be recorded with the
change that chooses each and pinned once the project has manifests. ADR 0015 delegates the invitation encoding,
the safe default rate-limit thresholds, and the maintained Markdown renderer. The first two are values recorded
with their owning specifications; the renderer is a dependency of the message-rendering area (`04`), selected
and pinned with that area's implementation, with hermetic tests and the security-update obligation accepted, not
a dependency this document adds. No pin, lockfile, suite result, command, or
image is claimed by this document.

## Delegated choices

ADR 0014 and ADR 0015 make a tool or mechanism the implementer's choice where an accepted record fixes the
property and leaves that mechanism open. A delegated choice is not an open question: no user answer is pending,
and none of `O1` to `O9` is reclassified as delegated. Each choice must satisfy the constraint beside it and is
recorded with the implementation's pinned dependencies. The cursor encoding (`05` D2) and the per-stream counter
serialization (`04` D1) are the same kind of choice in their own areas; they are not restated here.

| # | Delegated choice | Constraint the choice must satisfy | Source |
| --- | --- | --- | --- |
| D1 | The OpenAPI-to-TypeScript generator, its exact version, and the command | The OpenAPI schema is the source; generated TypeScript is committed, deterministic, and not hand-edited; CI regenerates it and fails on drift; tests stay hermetic; the choice is recorded with the implementation's pinned dependencies | ADR 0012; ADR 0014 |
| D2 | The migration tool, its invocation, and whether migrations are applied automatically or as an explicit operator step | Forward-only; no down-migration ships; rollback is a restore of a pre-upgrade backup and previous packages that clears the deletion-ledger gate and the other pre-exposure corrections; tests stay hermetic; the choice is recorded with the implementation's pinned dependencies | ADR 0012; ADR 0014; ADR 0015 |

ADR 0015 delegates three further choices that touch properties this document records but whose owning
specification is elsewhere. The invitation code's exact encoding is chosen with `01` Q7; the numerical entropy
floor and code length stay open. The safe default thresholds for the registration, sign-in, and
invitation-acceptance rate-limit domains are chosen with `02` A8, and the operator can override each; the keys,
windows, keying beyond the source, and refusal response stay open. The maintained Markdown sanitizer or
allowlist renderer and its pinned version are chosen with area 4; the exact syntax, disallowed-link and image
display, highlighting, length limits, rendering location, and stored form stay open. Each choice must satisfy
the constraint the owning specification states, and each is recorded with the implementation's pinned
dependencies.

Not delegated, and therefore still questions for the user: package names and publication (`O1`), configuration
format and keys (`O2`), proxy and TLS operation (`O3`), the migration chain's version and checksum recording,
serialization, expand-and-contract, non-transactional recovery, and mismatch refusal (`O4`), backup mechanism
and schedule (`O5`), the ledger's contents, storage, protection mechanism, verification scheme, and evidence
(`O6`), observability and audit policy (`O7`), capacity and upgrade policy (`O8`), and secret handling (`O9`).
ADR 0014 also names the administrator lifecycle, audit retention and readers, the invitation entropy floor and
digest design, the trusted-proxy configuration and hop rule, and the ledger's contents and verification
mechanism among the items it does not delegate. ADR 0015 leaves the instance-administrator command's shape and
audit, the audit's atomic coupling mechanism, the restore corrections' mechanisms and evidence, the invitation
entropy floor and length, and safe handling of a password changed after a backup open.

## Dependencies on other documents

| Document | What this document uses | What stays there |
| --- | --- | --- |
| ADR 0001 | Repository split, PyPI and npm artifacts, one process, PostgreSQL, HTTP plus WebSockets, OpenAPI-derived types, build-time extensions, no broker or replica; the direction of a versioned extension interface, now the frontend's v1 (ADR 0012) | Directory names, schema, migration tooling, package names, configuration format |
| ADR 0002 | 90-day defaults, deletion exception, reapply-before-exposure, invitation and message rules referenced by operations; ADR 0015 adds demotion and bounds it by the zero-administrator invariant | Retention key and boundary, backup configurability, ledger contents and reapply, the appointment and demotion operations and interfaces |
| ADR 0003 | Setup before registration, rate limits, audit fields for credential and session actions, revocable sessions; ADR 0014 adds durable audit records and the trusted-proxy source rule; ADR 0015 fixes that an instance administrator may end a session but never reset a password and couples the audit record to the action | Session digest (A20), revocation (A21), audit storage and retention, bootstrap command shape (A10), the session-ending interface and password reset absence (A19), rate-limit windows, further keying, and trusted-proxy settings (A8) |
| ADR 0004 | Trusted origin source, fail-closed, `Secure` and `HttpOnly`, TLS consequence, credential generation floor, host-only cookie direction | Origin keys and comparison (A22), cookie name and expiry (A1), loopback and proxy operation (O3) |
| ADR 0005, ADR 0006 | No credential or ticket in a URL, explicit per-origin approval, handshake-time authentication, session-cookie handshake | Refusal reporting, origin keys (A22), revalidation enforcement (A23) |
| ADR 0007 to ADR 0009 | Administrator and recovery context that backup and restore must not contradict; the recovery action ADR 0011 audits; ADR 0015's appointment, demotion, and instance-administrator lifecycle keep the zero-administrator invariant | Recovery mechanism, appointment and demotion operations and interfaces, what recovery leaves behind |
| ADR 0010 | Deletion-ledger exception to PostgreSQL source-of-truth, ledger durability and fail-closed gate, member-scoped instance-administrator context that restored data must preserve; ADR 0014 adds the ledger's independent protection and a verifiable reapply; ADR 0015 adds the retention, session, and invitation corrections and the sign-in requirement before exposure | Ledger contents, storage, protection mechanism, verification scheme and evidence, reapply and restore authority, representation of instance-administrator status, the correction mechanisms and the credential-rollback handling |
| ADR 0011 | Invitation code secrecy, the separate acceptance rate-limit domain, the obligation to keep the code out of logs and `Referer` headers including proxy access logs, the four audited administrator actions and their record fields, the direct-message access disclosure, and the restricted Markdown subset; ADR 0014 adds high-entropy digest-only invitation storage and durable audit records; ADR 0015 fixes audit coupling and delegates the renderer | Code entropy, length, digest algorithm, delivery, link mechanism, revocation, targeting, and acceptance-limit settings and trusted-proxy source (Q7; A8; the encoding is delegated); audit storage, retention, readers, field set, atomic coupling mechanism, and refused attempts (A18; O7); notice placement, timing, and wording (`03` R6); the exact Markdown syntax, disallowed-link and image display, highlighting, length limits, rendering location, and stored form (area 4) |
| ADR 0012 | 30-day absolute and 7-day idle sessions, host-only `__Host-` cookie with `SameSite=Lax`, synchronizer-token CSRF, operator CLI setup, session-cookie handshake with no ticket and 30-second revalidation, one public origin behind a TLS reverse proxy, `/api/v1` additive compatibility with committed generated TypeScript and a CI drift check, forward-only migrations with restore-based rollback subject to ADR 0010, and frontend extension API v1 with source-level-only backend extensibility; ADR 0014 adds the v1 floor and delegates the generator (`D1`) and migration tool (`D2`); ADR 0015 makes instance-administrator appointment and removal an operator command and adds demotion | Proxy product and configuration, certificates, timeouts, loopback, CSP, health checks (O3); migration chain version and checksum recording, serialization, expand-and-contract, mismatch refusal (O4; the tool and application mode are `D2`); generator output location and schema version or hash record (S4; the generator, version, and command are `D1`); deprecation, WebSocket versioning, skew beyond additive (S1, S5); package names (O1); manifest fields, the navigation point's contract, further points, compatibility within v1 (area 7); remaining cookie and CSRF mechanics (A1); revalidation enforcement and the expiry-only case (A23) |
| ADR 0013 | A signed-in account may change a known password in v1; no self-service reset or recovery and no administrator credential reset are added; ADR 0015 fixes that every other session is revoked and the current one stays, with each revoked connection closed immediately | The operation, confirmation or re-authentication, validation, errors, concurrent-session handling, idle reset, and whether a user's own change is audited (A15) |
| ADR 0014 | Prompt closure of a revoked or ended session's WebSocket beside resource-level filtering; trusted-proxy-established rate-limit sources; durable audit records; high-entropy digest-stored invitation codes; an independently protected deletion ledger whose reapply is verified before exposure; the frontend extension v1 floor of a versioned manifest and one navigation contribution point; delegated engineering choices; ADR 0015 settles the audit coupling and extends the delegated choices | The closure's propagation, close code, and expiry-only case (A23); trusted-proxy headers, hops, keys, and windows (A8); audit storage, retention, readers, field set, and atomic coupling mechanism (A18; O7); invitation entropy, length, and digest design (Q7); the generator (`D1`) and migration tool (`D2`), ledger technology and verification (M4); manifest fields and the navigation contract (area 7) |
| ADR 0015 | Server-administrator appointment and demotion bounded by the zero-administrator invariant; instance-administrator appointment and removal by an operator-run command; a known-password change revoking the account's other sessions while keeping the current one; an administrator session ending without any password reset; an audit record written with its action, which fails if the record cannot be written; restore corrections before exposure (deletion reapply, edit-history retention, session and invitation invalidation, sign-in); the restricted Markdown subset; delegated invitation encoding and safe rate-limit defaults; delegated generator, migration tool, cursor encoding, and counter serialization | The appointment and demotion operations and interfaces, acceptance, confirmation, and audit; the lifecycle command's name, flags, prompts, credential input, packaging, account identification, live-versus-stopped operation, re-run behaviour, session effect, and audit; the password-change operation, confirmation, concurrent sessions, and audit; which sessions an administrator may end and the audit's storage, retention, and readers; the audit field set and atomic coupling mechanism; restore mechanisms and evidence and safe handling of a password changed after the backup; the exact Markdown syntax and renderer dependency; the invitation entropy floor and length, digest, delivery, revocation, and rate-limit keys and windows |
| `01-product-domain.md` | Retention defaults, deletion scope, instance concept, invitation policy, Q7, Q16; ADR 0015 delegates the invitation encoding while the entropy floor and length stay open | Retention configuration, backup period and schedule, invitation delivery, the entropy floor, length, digest, and code format, ledger |
| `02-authentication-and-sessions.md` | Setup gating, no shipped credential, the instance-administrator lifecycle command, rate-limit domains and safe default thresholds, auth event content, session lifetime and cookie shape, the known-password change's other-session revocation, and an administrator's session ending without password reset | A1, A8, A9, A10, A15, A18, A19, A20, A21, A22, A23, A24, A25, A26; A16 is resolved by ADR 0012 |
| `03-roles-and-permissions.md` | Authorization context restored data must preserve; the server appointment and demotion operations and interfaces (ADR 0015) | Role catalogue, enforcement, live changes (R5) |
| `04-messaging-and-realtime.md` | Event log not the archive, backup/restore boundary, deletion reapply, delivery lag; the restricted Markdown subset and the renderer choice delegated by ADR 0015 | M1 to M6, especially M3 and M4; the exact Markdown syntax, renderer dependency, rendering location, and stored form |
| `05-api-surface-and-generated-types.md` | Schema artifact, committed generated types, additive compatibility, CI drift check, no backup route, secrets in responses, and no audit-read operation; the generator, version, and command (`05` D1) and cursor encoding (`05` D2) are the implementer's choice | S1 to S6, especially S1, S4, and S6 (output location, schema-version record, list order and page sizes); transport shapes |
| Area 7 | Build-time extension packaging boundary, the confirmed frontend extension API v1, and the v1 floor of a versioned manifest and one documented navigation contribution point (ADR 0014) | The manifest's format and fields, the navigation point's contract, further extension points, compatibility within v1, build and verification, CSP interaction, distribution |
| Area 8 | Instance-qualified state to back up and restore | Federation protocol, discovery, trust |

This area cannot be called complete until `O1` to `O9` are answered and the owning questions that gate
operations — `02` A1, A8, A10, A15, A18, A19, A20, A21, A23, A25, A26, `04` M2 to M4, `05` S1, S3, S4, S6,
and `01` Q7 and Q16 — are settled. A16 is resolved by ADR 0012. ADR 0014 fixes the properties behind several of
these and leaves
their mechanisms open: the closure path and close code with area 4 before real-time delivery; the trusted-proxy
configuration and hop rule with A8 before rate limits; the audit's atomic coupling mechanism and policy with A18
and O7; the invitation code format and digest design with area 2 before issuance; the ledger's protection and
verification with area 6 before the restore procedure; and the manifest and navigation point's contract with area
7 before an extension point is exposed. ADR 0015 fixes the operator-run instance-administrator lifecycle, the
known-password session effect, administrator session ending without password reset, the audit coupling, and the
restore corrections before exposure, and delegates the invitation encoding, the safe default rate-limit
thresholds, and the renderer to their owning areas; the command's shape, the audit and restore mechanisms and
evidence, the credential-rollback handling, and the invitation entropy floor and length stay open. This document
can be reviewed and its surface accepted before then.

## Testing

All tests run without external network access, without wall-clock sleeps, and without dependence on test order.
Build tests run in a temporary directory outside the repository, with dependency resolution limited to a
pre-populated cache or a local stub index, and never publish. Database, migration, and restore tests use a local
isolated PostgreSQL and a temporary data directory; time-based expiry uses an injected clock; proxy behaviour is
tested against a test-configured local proxy or by asserting the configuration contract, not against a public
network. No test writes to a real user's data or configuration directory, calls PyPI or npm, sends email, or
starts Dragonfly, Ceph S3, or a broker. Each case is marked **determinable** (writable once the described
behaviour is accepted) or **blocked by** the question or decision it depends on.

1. **T1 — Both packages build offline and contain no credential.** Given a clean checkout and a pre-populated
   dependency cache, when the backend and frontend packages are built, then each build succeeds without a
   registry request, the backend package contains the application, migrations, and schema artifact, and a scan
   of both artifacts and their build logs finds no test fixture value marked as a potential secret and no
   deployment credential. *Determinable* for the content and offline shape; names are `O1`'s.
2. **T2 — Generated TypeScript is deterministic, committed, and reproducible from the schema.** Given a schema
   artifact, when the frontend types are generated twice, then the two outputs are identical, the output is the
   committed artifact, and a changed schema produces a changed output; the generator, its version, and the
   command are `D1`'s, and whether the output records the generator, its version, the schema version, or a hash
   is `05` S4's. *Determinable* for determinism and the committed artifact (ADR 0012); the generator is `D1`
   (ADR 0014), and the header and output location are `05` S4's.
3. **T3 — CI detects generated-type drift, and runtime compatibility stays additive.** Given a committed
   generated output and a schema change that is not reflected in it, when CI regenerates and compares, then it
   fails and names the drifting files. Given a client generated from an older additive schema and a newer
   backend that only added optional fields or operations, when the client calls the operations it knows, then
   they succeed and the backend does not reject it for a schema or hash difference. *Determinable* (ADR 0012;
   `05` P13, P14, P18); the generator command is `D1`'s.
4. **T4 — Missing origin configuration refuses handshakes.** Given a deployment with no approved-origin list,
   when a browser-style handshake is attempted from any origin, then it is refused before upgrade and no
   WebSocket connection exists. *Determinable* (ADR 0004; `02` A22 for the key and whether the process also
   stops).
5. **T5 — A wildcard origin entry is rejected.** Given configuration containing `*` or a subdomain pattern,
   when it is validated, then the entry is rejected and does not widen the approved set; whether the process
   stops is reported according to `02` A22. *Determinable* for rejection (ADR 0005).
6. **T6 — A listed origin does not approve its subdomain.** Given an approved entry for `example.test`, when
   handshakes from `example.test` and `app.example.test` are attempted, then only the exact entry is accepted.
   *Determinable* (ADR 0006).
7. **T7 — The proxy preserves the upgrade and the origin.** Given a test proxy configuration and a backend that
   records what it receives, when a WebSocket upgrade is forwarded, then the backend sees the upgrade headers
   and the original `Origin` unchanged, and a forwarded-host value does not affect approval. *Determinable* for
   the pass-through contract (ADR 0012; `P20`); the operator's proxy product and configuration are `O3`'s.
8. **T8 — No credential or invitation code reaches a URL it should not or an access log.** Given sign-in, a
   protected request, a WebSocket handshake, a refused handshake, invitation issuance, and invitation
   acceptance (including a link-based attempt once Q7 settles that links are offered), when the request
   lines, referrers, and captured access logs are inspected, then none contains the session credential, a
   handshake ticket, or an invitation code; the link case additionally asserts that the invitation page and
   any redirect send no `Referer` carrying the code to another origin. *Determinable* for the credential, the
   ticket, and the bare-code case (ADR 0005; ADR 0011); Q7 for the link and access-log mechanism.
9. **T9 — Configuration validation reports unknown and invalid keys.** Given a configuration with an unknown key,
   a malformed base URL, and a missing required database connection, when validation runs, then each is
   reported, the deployment does not silently use a default that widens access, and no secret value appears in
   the report. *Blocked by* `O2` for the format and key names; the reporting rule is `P10` and `P13`.
10. **T10 — A fresh deployment refuses registration before setup.** Given a migrated database with setup
    incomplete, when registration and the setup-status read are called, then registration is refused and the
    status read reports incomplete without granting authority or returning a secret. *Determinable* (ADR 0003;
    the response shape is area 5's).
11. **T11 — A migration chain applies once and records its version.** Given an empty database, when the chain is
    applied, then every migration is recorded in order and the schema version is the chain's head; when the same
    chain is applied again, then no migration runs twice and the recorded version is unchanged. *Determinable*
    for the shape; the tool is `O4`'s.
12. **T12 — A failed migration does not advance the recorded version.** Given a migration forced to fail
    part-way, when the run ends, then the recorded version is the last successful migration, the failure is
    reported with its identifier, and the backend refuses to serve against the partial state. *Determinable*
    for the failure record (`P28`); the refusal against a partial state is `O4`'s (`P29`).
13. **T13 — The backend refuses an older or newer schema when the mismatch rule is adopted.** Given a database
    one migration behind and one migration ahead of the package, when the backend starts, then it refuses to
    serve in both cases if `O4` adopts the proposed refusal, readiness is false, and the expected version is
    reported without a stack trace or database error string. *Blocked by* `O4` for the mismatch refusal
    (`P29`); the behaviour is proposed, not confirmed by ADR 0012.
14. **T14 — A destructive change follows the expand-and-contract policy.** Given a proposed single-release
    column drop that the previous release reads, when the migration review or the schema-diff check runs, then
    it is rejected unless the policy `O4` settles permits it. *Blocked by* `O4`.
15. **T15 — Backup expiry uses the configured retention and an injected clock.** Given one backup whose age has
    reached the retention period and one inside it, when the expiry action runs at the boundary with the test
    clock, then the first is discarded and the event is reported, and the second remains. *Blocked by* `01` Q16
    for configurability and by `O5` for the mechanism; the 90-day default is confirmed.
16. **T16 — A restore into quarantine is not reachable by service users.** Given a backup and a restore in
    progress, when an HTTP request and a WebSocket upgrade are attempted before verification completes, then
    both are refused and no application data or event is returned. *Blocked by* `O6` and `O3` for the gate
    mechanics; the fail-closed rule is approved by ADR 0010 and `P43`.
17. **T17 — A deletion after the backup is not exposed by the restore.** Given a backup containing a message
    and a later deletion recorded in the approved ledger, when the restore and reapply run, then the message is
    absent from every read before exposure and the verification result names the deletion and produces the
    checkable evidence ADR 0014 requires. *Blocked by* `04` M4 and `O6` for the ledger's contents, reapply,
    verification scheme, and evidence; ADR 0010 and ADR 0014 approve the ledger's independence and the
    verifiable reapply, so the test may not claim a passing restore until those mechanism answers exist.
18. **T18 — An unreadable, incomplete, or unverifiable ledger refuses exposure.** Given a restore whose ledger
    is missing, truncated, unverifiable, or not independently protected from the database and its backups, when
    the procedure runs, then the restore is refused, the deployment is not reachable by service users, the
    procedure records that it did not establish the ledger's integrity and coverage and the reapply's
    completion, and the reason is reported without exposing content. *Blocked by* `04` M4 and `O6` for the
    mechanism; the fail-closed behaviour is approved by ADR 0010 and the independent protection and
    verifiability by ADR 0014.
19. **T19 — A restored event log does not resurrect a deleted body.** Given a backup that includes event-log
    rows and a message deleted after the backup, when the restore completes and a client replays, then the
    deleted body is not obtainable from the event payload or the active store, because event rows carry no body
    (ADR 0012) and a restored log is not treated as an alternative source. Whether the event log or its backups
    are subject to the deletion reapply is *blocked by* `04` M3 and M4; no guarantee about the backup's
    treatment is claimed until then.
20. **T20 — Logs and metrics carry no secret, invitation code, or user content.** Given sign-in, a failed
    sign-in, a denied action, a message send, an invitation issuance, an invitation acceptance, and a forced
    internal error, when the logs, readiness output, and metrics are inspected, then none contains a
    password, hash, session value, digest, ticket, invitation code, message body, previous version,
    conversation content, or database error string, and the request identifier correlates the error to its log
    line. *Determinable* (ADR 0003; ADR 0011; `02` P35; `05` T12).
21. **T21 — Readiness distinguishes an unready deployment.** Given a deployment with the database unreachable,
    with the schema mismatched, and with a restore gate active, when readiness is read, then it reports not
    ready in each case; liveness remains up while the process runs. *Determinable* (`P35`); endpoint exposure is
    `O7`'s.
22. **T22 — WebSocket connections are drained on shutdown.** Given an open authenticated connection, when the
    process is asked to stop, then it stops accepting new connections, the client is told to reconnect, and the
    connection closes within the approved bound; committed events remain readable after restart. *Blocked by*
    `O8` and `04` M2 for the bound and the client signal.
23. **T23 — A slow consumer is bounded and visible.** Given a connection whose queue reaches the approved bound,
    when more events are dispatched, then the approved policy applies without unbounded memory growth and the
    condition is observable. *Blocked by* `04` M2; the visibility requirement is `P36` and `P47`.
24. **T24 — An upgrade backup is verified before migration.** Given an upgrade procedure, when the backup step
    runs, then the procedure checks that the backup can be read before the migration starts, and a failed check
    stops the upgrade. *Determinable* for the order (`P26`, `P48`); the verification method is `O5`'s.
25. **T25 — Secret rotation does not require a schema change or expose the old value.** Given a rotated database
    credential supplied through the secret channel, when the backend restarts, then it connects with the new
    value, the old value appears in no artifact or log, and no migration runs. *Blocked by* `O9` for the
    mechanism; the prohibition is `P14` and `P16`.
26. **T26 — The runtime role cannot alter the schema.** Given the runtime database credential, when it attempts
    a schema change, then the database refuses it; given the migration credential, the same change is permitted
    in an isolated test database. *Determinable* (`P15`); role names are `O9`'s.
27. **T27 — The deletion ledger survives independently of the restored database and its backups.** Given a
    ledger held outside the database being restored and independently protected from it, and a backup taken
    before a later deletion, when the restored database and every backup copy are treated as lost or replaced,
    then the deletion is still discoverable from the ledger, the ledger's integrity and coverage can be
    established, and a restore that cannot read the ledger or establish its protection refuses exposure.
    *Blocked by* `04` M4 and `O6` for the ledger's contents, storage, protection mechanism, and verification
    scheme; the independence, durability relationship, independent protection, and fail-closed rule are
    approved by ADR 0010, ADR 0014, and `P43`.
28. **T28 — Each audited administrator action writes a durable, content-free audit record.** Given an instance
    administrator reading direct-message contents, an administrator reading previous versions, a server
    administrator deleting another member's server message, and an instance administrator recovering a server,
    when each action succeeds and the process restarts, then one audit record survives the restart and names
    the acting account, the affected resource, the action, and the time, and contains no message body, previous
    version, conversation content, credential, session value, digest, ticket, or invitation code; an ordinary
    participant read writes no such record; and the deployment exposes no route to read or edit it.
    *Determinable for the record's durability and forbidden content* (ADR 0011; ADR 0003; ADR 0014); the record
    is written with the action, so the action fails if the record cannot be written (ADR 0015); audit storage,
    retention, readers, field set, and the atomic coupling mechanism remain `02` A18's and `O7`'s.
29. **T29 — The supported deployment serves the frontend and API from one public origin.** Given a test TLS
    proxy, the frontend build, and one configured origin entry, when the frontend is fetched and an HTTP request
    and a WebSocket upgrade are made from that origin, then all three are served from the one origin, the
    backend port is not directly reachable, and a handshake from a second origin is refused. *Determinable* for
    the single-origin shape (ADR 0012; `P18`); the proxy product and configuration are `O3`'s.
30. **T30 — An open WebSocket revalidates its session at least every 30 seconds, and a revocation closes it promptly.**
    Given an authenticated connection and an injected clock, when its session is revoked or ends, then every
    connection authenticated by it is closed without waiting for the next revalidation, a delivery, or a client
    message, and the 30-second revalidation remains the safety net for a revocation the closure path misses;
    when only the idle or absolute deadline is reached, then the connection is revalidated within 30 seconds
    and the approved expiry action follows. *Blocked by* `02` A23 for the expiry-only action, the closure
    propagation mechanism, close code, and enforcement; the prompt-closure property is confirmed by ADR 0014 and
    the 30-second floor by ADR 0012.
31. **T31 — Rollback is documented and exercised as a restore, not a down-migration.** Given a deployment that
    migrated the schema, when the rollback procedure runs, then it restores the pre-upgrade backup and the
    previous packages, runs no down-migration, and completes the pre-exposure corrections — deletion reapply,
    edit-history retention, session and invitation invalidation, and the sign-in requirement — before exposure.
    *Determinable* for the policy (ADR 0010; ADR 0012; ADR 0015; `P31`); the backup, ledger, and correction
    mechanics are `O5` and `O6`'s.
32. **T32 — Setup creates the first instance administrator through the operator command.** Given a migrated
    database with setup incomplete, when the operator-run setup command completes in a test environment, then
    exactly one instance administrator exists, registration opens, no credential is printed to a log, and a
    re-run follows `02` A10 rather than silently creating a second administrator. *Blocked by* `02` A10 and
    `O9` for the command shape and credential input; the outcome is confirmed by ADR 0012.
33. **T33 — Rate limits count a trusted-proxy-established source and apply a safe default.** Given configured
    registration, sign-in, and invitation-acceptance limits and a configured trusted proxy whose chain establishes
    two clients' sources, when each client attempts within its threshold, then the attempts are counted separately
    rather than as one proxy source; when a request from a source that is not a configured trusted proxy carries a
    forwarding header naming a fresh value, then that header does not choose the counted source and the request
    cannot mint a fresh key per attempt. Given no operator override for a domain, when the deployment starts, then
    the domain applies a documented safe default threshold, never no limit, and the operator can override it.
    *Blocked by* `02` A8 for the header names, trusted-hop rule, configuration keys, windows, further keying, and
    refusal response; the trusted-proxy source is fixed by ADR 0014, and the safe default thresholds are the
    implementer's choice (ADR 0015).
34. **T34 — A revoked session's WebSocket is closed without waiting for revalidation.** Given an authenticated
    connection and an injected clock advanced less than 30 seconds, when the session is revoked or signed out,
    then the connection is closed before the next revalidation and without a further delivery or client
    message, while a separate connection whose resource access was lost stays open and stops receiving that
    resource's events. *Determinable* for the prompt-closure and filtering split (ADR 0010; ADR 0014); the
    propagation mechanism, close code, and reporting are `02` A23's.
35. **T35 — An invitation code is stored only as a digest.** Given an issued invitation, when the stored rows
    and any backup or support export are inspected, then no usable code appears verbatim, the issued code is
    accepted once, and a modified code is refused. *Determinable* for digest-only storage (ADR 0014); the
    numerical entropy floor and code length, digest algorithm, salting or peppering, and lookup form remain
    `01` Q7's; the exact encoding is the implementer's choice (ADR 0015).
36. **T36 — Ledger verification evidence is produced and checked before exposure.** Given a restore whose
    ledger is independently protected and whose reapply ran, when the procedure evaluates the evidence, then it
    establishes that the ledger is intact and covers the period and that the reapply completed before
    exposure; when the evidence is absent or does not establish either, exposure is refused. *Blocked by*
    `O6` and `04` M4 for the verification mechanism and evidence; the requirement is fixed by ADR 0010 and
    ADR 0014.
37. **T37 — A known-password change revokes the account's other sessions and keeps the current one.** Given an
    account signed in on two sessions, each with an open WebSocket, when it changes its known password
    successfully, then the current session stays valid and usable, the other session no longer authenticates,
    and its open connection is closed without waiting for the next revalidation; a change that fails the
    password policy or the current-password check leaves both sessions in place. *Determinable* for the session
    effect and closure (ADR 0013; ADR 0014; ADR 0015); the operation, current-password or re-authentication step,
    validation, errors, concurrent-session handling, idle reset, and audit remain open (`02` A15).
38. **T38 — An instance administrator ends a session but cannot reset a password.** Given an instance
    administrator and a target account with an active session, when the administrator ends the session, then the
    session no longer authenticates and its open connection is closed, a durable audit record names the actor,
    the affected account, the action, and the time without a password, hash, or session value, and no operation
    to set, reset, or recover a password exists; ending one session leaves unrelated connections open.
    *Determinable* for ending, no-reset, closure, and the record's core fields (ADR 0003; ADR 0014; ADR 0015);
    which sessions, the interface, confirmation, refusal reporting, and another instance administrator's session
    remain open (`02` A19); audit storage, retention, and readers remain open (`02` A18).
39. **T39 — A restore enforces expired edit-history retention before exposure.** Given restored data containing
    message history older than the configured retention period and history inside it, when a restore runs with
    the test clock at the boundary, then the expired versions are not visible before exposure, the retained
    versions are, and the procedure records the retention correction. *Blocked by* `O6` for how the period is
    computed and evidenced at restore time; the 90-day default is confirmed (ADR 0002) and the correction by
    ADR 0015.
40. **T40 — A restore invalidates every restored session and outstanding invitation and requires sign-in.**
    Given a backup containing an active session and an outstanding invitation, when the restore completes before
    exposure, then no pre-restore session authenticates, no restored invitation code is accepted even if it was
    used, expired, or revoked after the backup, every account must sign in again, and the procedure records the
    invalidation result. *Blocked by* `O6` for the mechanism and evidence; the outcome is confirmed by ADR 0015.
41. **T41 — A restore documents the credential rollback it cannot fix.** Given an account that changed its
    password after the backup, when the restore completes, then the procedure and operator documentation state
    that the earlier password hash is in force and a superseded password may authenticate again, and no reset,
    forced change, notification, or re-authentication is presented as approved; safe handling remains an explicit
    known limitation. *Determinable* for the statement; the handling and communication remain open (`O6`;
    ADR 0015).
42. **T42 — The operator command appoints and removes instance-administrator authority subject to the
    invariant.** Given a deployment with an account and a server, when the operator-run command appoints the
    account, then the authority is in force; when it tries to remove the authority while the account is the only
    member administrator of a server, then the removal is refused and the authority remains; no in-product route
    or registration path grants or removes the authority. *Blocked by* `02` A10 and `O9` for the command's shape,
    account identification, live-versus-stopped operation, session effect, and audit; the action and refusal are
    confirmed by ADR 0015.
43. **T43 — An audited action fails when its audit record cannot be written.** Given an audited administrator
    action (a direct-message read, a previous-version read, another member's server-message deletion, server
    recovery, or an administrator session ending) and an audit store forced to fail the write, when the action
    runs, then it fails and reports failure, and a completed audited action without its record is impossible;
    whether the coupling is one transaction, a coordinated write, or another atomic ordering remains open.
    *Determinable* for the failure behaviour (ADR 0015); storage, retention, readers, field set, and the atomic
    mechanism remain `02` A18's and `O7`'s.

## Acceptance criteria

- [ ] The backend and frontend packages build from one clean checkout, offline given a prepared dependency
  cache, and neither artifact nor its build log contains a credential, a test secret marker, or deployment
  configuration.
- [ ] The backend package carries the application, the migration chain, and the deterministic OpenAPI schema
  artifact; generated request and response TypeScript is produced from the schema, committed, deterministic, and
  checked in CI, which fails when the committed output drifts. No runtime exact-schema-hash or schema-version
  check rejects a client, and within `/api/v1` an older generated client keeps working against a newer backend.
- [ ] Publishing is an explicit action, uses no committed credential, and no package name is reserved or
  published by this specification.
- [ ] The configuration surface validates as a whole; unknown and malformed values are reported; a missing
  security-relevant value never widens access or removes a limit; secret values are supplied separately and
  are redacted in inspection output.
- [ ] No configuration key is asserted before its policy is answered; when a key is added, its accepted values
  and missing-value default are recorded in the same change and checked against keys already in use.
- [ ] Invitation codes never appear in a log Concord writes — application log, access log, error body, crash
  report, metric label, or audit record — and a link is permitted only while the invitation page and any
  redirect keep the code out of `Referer` headers and the server keeps it out of logged request lines, query
  strings, and paths. The code is generated at high entropy from a cryptographically secure random source and
  stored only as a digest, never verbatim (ADR 0014); its exact encoding is the implementer's choice (ADR 0015),
  and its numerical entropy floor and code length, digest algorithm and salting, delivery, revocation, targeting,
  and acceptance-limit settings remain open (ADR 0011; `01` Q7; `02` A8).
- [ ] A supported production deployment serves the frontend and API from one public origin behind a
  TLS-terminating reverse proxy; the proxy serves the frontend, forwards the WebSocket upgrade and `Origin`
  unchanged, and the backend is reachable only through it. The approved-origin list has one explicit entry for
  the deployment; the backend never derives approved origins from request headers; a missing or wildcard origin
  configuration refuses handshakes; a split-origin or CORS deployment is not claimed. Each of the three
  rate-limit domains counts a source established through the configured trusted proxy chain, and a forwarding
  header from a source that is not a configured trusted proxy is never authoritative; each domain has an
  implementer-chosen safe default that the operator can override, never no limit (ADR 0012; ADR 0014; ADR 0015;
  `02` A8 for the header, hop, keys, windows, further keying, and refusal response; `O3` for the proxy product
  and configuration).
- [ ] Session lifetime is 30 days absolute and 7 days idle; the session cookie is host-only `__Host-` with
  `SameSite=Lax`, `Path=/`, no `Domain`, and always `Secure`/`HttpOnly`; CSRF uses a page-issued synchronizer
  token; the WebSocket handshake presents the session cookie with no ticket and revalidates at least every 30
  seconds; a revoked or ended session's open connections are closed without waiting for that check, while a
  lost resource authorization stops delivery for that resource and keeps the connection. A known-password change
  revokes the account's other sessions and keeps the current one; an instance administrator may end a session but
  may never reset a password (ADR 0013; ADR 0015). Remaining cookie,
  token, digest, expiry-only, closure-mechanics, revalidation-enforcement, and session-ending details remain open
  (`02` A1, A15, A19, A20, A21, A23, A25, A26; ADR 0012; ADR 0014; ADR 0015).
- [ ] Deployment setup is an operator-run command-line action that creates the first instance administrator;
  appointment to and removal from instance-administrator authority is the same kind of operator action, subject
  to the zero-administrator invariant, and is not an in-product operation or a registration side effect; no
  first registrant is promoted; no default credential is shipped; the commands' shape, account identification,
  live-versus-stopped operation, session effect, audit, and re-run behaviour remain open (`02` A10; `O9`;
  ADR 0015).
- [ ] No self-service password reset or account recovery is introduced; a signed-in account may change a known
  password, with its operation, confirmation, audit, errors, and concurrent-session treatment still open; the
  change revokes the account's other sessions and keeps the current one (ADR 0012; ADR 0013; ADR 0015). An
  instance administrator may end an account's session and may never set, reset, or recover its password
  (ADR 0015).
- [ ] The runtime database role cannot change schema, and the migration role does not serve traffic.
- [ ] Once `O4` is answered, the migration chain is ordered, recorded, serialized, and applied once; a failed
  migration does not advance the recorded version; the backend refuses to serve against an older or newer
  schema if `O4` chooses that refusal. The migration tool and application mode are chosen by the implementer
  within the forward-only, no-down-migration, restore-rollback constraints and recorded with pinned
  dependencies (`D2`; ADR 0014).
- [ ] Migrations are forward-only and the first release ships no down-migration; rollback is documented as a
  package rollback plus data restore with its data-loss boundary, and the restore completes the deletion reapply,
  expired edit-history retention, session and invitation invalidation, and the sign-in requirement before
  exposure (ADR 0012; ADR 0010; ADR 0015).
- [ ] Destructive schema changes follow the expand-and-contract or irreversible-step policy `O4` approves.
- [ ] Logs are structured, correlated, and free of secrets, invitation codes, and message content; readiness
  reports database reachability, schema version, and the restore gate; delivery lag and queue depth are
  observable; metrics carry no user content and no unbounded labels. The four administrator actions ADR 0011
  names, and an administrator's session ending, write durable audit records that survive a process restart, name
  the actor, the affected resource or account, the action, and the time, copy no content, and carry no credential
  or session value; the record is written with the action, so the action fails and reports failure if the record
  cannot be written. Audit storage, retention, readers, field set, and the atomic coupling mechanism remain
  `02` A18's and `O7`'s (ADR 0015).
- [ ] Backups are consistent, encrypted, access-controlled, stored outside the deployment host, and expire
  after the confirmed 90-day default unless the operator configuration question is answered; a backup remains
  the only approved place deleted content may remain.
- [ ] A restore runs in quarantine with no service-user route, reapplies deletions from the approved deletion
  ledger, enforces expired edit-history retention, invalidates every session and outstanding invitation in the
  restored data, requires every account to sign in again, verifies the result, and exposes the deployment only
  after all corrections and verification. The ledger lives outside the
  database being restored, is not reconstructible from it, is independently protected from that database and
  its backups, and survives at least as long as any backup that could contain deleted content; before exposure
  the procedure establishes both that the ledger is intact and covers the period and that the reapply
  completed, and a missing, incomplete, unprotected, or unverifiable ledger or an incomplete retention, session,
  or invitation correction refuses the restore and leaves the
  deployment unexposed. A restore is documented as a credential rollback for every password changed after the
  backup; safe handling of that rollback remains open, and no reset, forced change, notification, or
  re-authentication is claimed as approved. The verification mechanism and evidence remain open (ADR 0010;
  ADR 0014; ADR 0015; `O6`). No
  other external durable store is approved.
- [ ] The event log's backup scope and deletion treatment are stated by the approved answer, and a restored log
  does not resurrect deleted content or bypass the active store's deletion state.
- [ ] The deployment documents measured limits for its stated environment; WebSocket queues and database
  connections are bounded and visible; no horizontal scaling, replica, broker, shared cache, Dragonfly, or
  Ceph S3 assumption is introduced.
- [ ] Upgrades are operator-initiated, backend first, backed by a verified backup before any migration, with
  WebSocket draining and a stated rollback procedure; no automatic schema change or auto-update is introduced.
- [ ] Operational failures are reported without secrets or internal detail, and a refused operation changes no
  application state.
- [ ] The frontend extension API v1 includes a versioned manifest in which an extension declares the interface
  version it targets and at least one documented navigation contribution point; the manifest's format and
  fields, the point's contract, further points, and distribution remain open (ADR 0012; ADR 0014; area 7).
- [ ] The OpenAPI-to-TypeScript generator (`D1`) and the migration tool and application mode (`D2`) are chosen
  by the implementer within their stated constraints and recorded with pinned dependencies; the invitation
  encoding and the safe default rate-limit thresholds are likewise chosen within their owning specifications
  (ADR 0015); none of these choices changes an approved property, and the cursor encoding (`05` D2) and counter
  serialization (`04` D1) remain the same kind of delegated choice (ADR 0014).
- [ ] No command, dependency pin, package name, registry, image, proxy product, backup product, or monitoring
  stack is asserted by this document or by an implementation that cites it as approved.

## Out of scope

- Registration, sign-in, sign-out, the remaining session mechanics beyond the operational consequences recorded
  here, the known-password change's operation and the administrator session-ending interface, CSRF mechanics,
  the WebSocket handshake's remaining refusal reporting, the origin comparison rule, the revoked-session
  closure's propagation and close code, and the expiry-only case (area 2; A1, A15, A19, A20 to A23, A25, A26;
  ADR 0014; ADR 0015).
- The role catalogue, permission names, the server appointment and demotion operations and interfaces, the
  recovery mechanism, and live-connection enforcement (area 3; R1 to R6; ADR 0009; ADR 0015).
- Event ordering, delivery guarantees, event-log retention values, the remaining event payload details beyond
  the body-free event row fixed by ADR 0012, the deletion ledger's contents, and Markdown sanitization and the
  renderer choice delegated by ADR 0015 (area 4; M1 to M6).
- HTTP paths, methods, status codes, error envelopes, pagination, WebSocket frames, and generated type shapes
  (area 5; S1 to S6); `/api/v1` and additive compatibility are confirmed by ADR 0012 and recorded here only as
  deployment consequences; the CORS and split-origin contract details remain `05` S6's, and a split-origin
  deployment is not part of the first release.
- Frontend extension points, the manifest's format and fields, the navigation point's contract, compatibility
  rules within v1, and distribution (area 7); a versioned frontend extension API is confirmed by ADR 0012 and
  its v1 floor of a versioned manifest and one documented navigation contribution point by ADR 0014.
- Federation protocol, discovery, cross-instance identity mapping, and trust (area 8).
- File uploads, voice, video, horizontal scaling, runtime plugins, GitLab SSO, and adopting Dragonfly or Ceph
  S3 (ADR 0001's deferred list).
- Business continuity targets, legal retention, and organizational incident response beyond the product's
  stated retention defaults and the operator procedures this document requires.
- Choosing or documenting a specific hosting provider, operating system package, container image, proxy
  product, backup product, monitoring product, or secret manager.

## Open questions

Only the user resolves these. The prefix `O` distinguishes them from `Q`, `A`, `R`, `M`, and `S` in the other
documents. This document is `proposed` while any remains unanswered. Each question bundles the related small
choices so a single answer settles an area instead of a dozen details; the "what an answer must settle" list is
the minimum, and the user may answer more narrowly.

| # | Question | Blocks implementation? |
| --- | --- | --- |
| O1 | Package identities, versioning, and publication: backend distribution name and frontend npm name, registry scope and owner, version scheme, frontend package contents, signing or provenance, and publication mechanism | yes for building a release artifact that can be published |
| O2 | Configuration surface: file format, top-level key namespace, source precedence, unknown-key handling, and which properties live in the file versus the secret channel | yes for any configurable feature |
| O3 | Proxy and TLS operation: proxy product and configuration, certificate management, timeouts and WebSocket keepalive, loopback development mode, CSP, health checks, and whether the backend may also terminate TLS (the single public origin, TLS-terminating reverse proxy, frontend serving, and one approved origin entry are fixed) | yes for a supported deployment |
| O4 | Migrations: version and checksum recording, serialization, expand-and-contract, non-transactional recovery, mismatch refusal, and extension migration rules (forward-only and no down-migrations are fixed; the tool and application mode are delegated to the implementer, `D2`) | yes before the schema can change |
| O5 | Backup: mechanism and type, schedule, encryption and access control, verification and restore-drill cadence, RPO/RTO, and operator configurability | yes before a live instance holds data |
| O6 | Restore deletion ledger and pre-exposure corrections: ledger contents, storage technology within the approved outside-restore store, protection mechanism, verification scheme and evidence, reapply order and races, quarantine and exposure gate, the mechanisms and evidence for edit-history retention, session and invitation invalidation, and the sign-in requirement, restore authority, audit, and safe handling and communication of a password changed after the backup (independent protection, a verifiable reapply, and the corrections before exposure are fixed) | yes before a restore can be trusted |
| O7 | Observability: log format and sink, health endpoint exposure, metrics stack, log and audit retention, who may read audit records, the audit field set, the atomic mechanism that couples an audit record to its action, and access-log handling that keeps invitation codes out of logs | no for a first development deployment; yes before production operation |
| O8 | Capacity and upgrades: supported concurrency and latency, downtime tolerance, maintenance window, drain bound, compatibility window beyond the additive rule, and rollback authority | no for development; yes before a production release |
| O9 | Secrets and operator credentials: secret source and format, rotation, database role model and grants, the setup command's and the instance-administrator lifecycle command's credential input, account identification, live-versus-stopped operation, session effect, audit, delivery, and recovery, and secret-manager integration | yes for setup and database access |

### O1 — Package identities, versioning, and publication

What must be settled: the backend distribution name and the frontend npm package name, including their registry
scope and owner; whether the two versions move together or independently; how a version identifies a breaking
contract change; what the frontend package contains (prebuilt assets only, source for extension, or both); and
whether publication uses a long-lived token, trusted publishing, or another mechanism, with signing or
provenance.

Candidate directions: two independently versioned packages with a recorded contract version; or a shared
release version for both. The first matches `05`'s warning that builds may be produced apart; the second makes
skew obvious but couples unrelated changes. No direction is chosen. The frontend contents interact with area 7:
prebuilt-only is simpler to deploy but must still allow the frontend extension API v1 ADR 0012 requires.

### O2 — Configuration surface

What must be settled: the file format, the single top-level key namespace, the order in which sources apply,
whether unknown keys stop startup or are reported, and which properties are allowed in a file versus required
through the secret channel. The names of the individual properties wait for their policies (`P12`).

Candidate directions: one file plus environment overrides for secrets; or a file plus a separate secret file
mounted by the operator; or a secret manager read at startup. The first is the least machinery; the third is the
most operationally robust and the most integration work. No direction is chosen. Whatever is chosen must satisfy
`P8` to `P13` and the confirmed fail-closed rules.

### O3 — Topology and TLS

What must be settled: the proxy product and configuration, certificate management, the WebSocket idle timeout
and keepalive, whether a loopback development mode exists and how it is gated, Content Security Policy
headers, health-check exposure, and whether the backend may also terminate TLS. The single public origin, the
TLS-terminating reverse proxy that serves the frontend, the backend reachable only through that proxy, and the
one explicit origin entry are confirmed by ADR 0012 and are not reopened. The trusted-proxy header, hop, and
configuration rule that establishes the rate-limit source is `02` A8's; this question covers the proxy product
and configuration that must supply it.

Candidate directions: document a proxy-agnostic contract the operator implements; or ship a sample
configuration for one named proxy product. The first avoids selecting a product; the second reduces operator
error. No direction is chosen. A loopback development mode, if approved, is never described as a supported
deployment.

### O4 — Migrations

What must be settled: how the applied version and checksums are recorded; serialization; whether every
destructive change must be expand-and-contract; how non-transactional migrations are declared and recovered;
whether the backend refuses an older or newer schema; and how extension migrations join the chain. ADR 0012
fixes forward-only with no down-migration and restore-based rollback; those are not reopened. ADR 0014 makes the
migration tool, its invocation, and whether migrations are applied automatically or as an explicit operator
step the implementer's choice within those constraints (`D2`), so they are not open questions.

Candidate direction for the remaining chain mechanics: an explicit, transactional-where-possible chain with a
separate migration role, matching the single-process, backup-first procedure and the confirmed restore-based
rollback. Automatic application on start would couple process start to schema change; that mode is `D2`'s
delegated choice, not an `O4` question. No direction is chosen for the remaining chain mechanics.

### O5 — Backup

What must be settled: the backup mechanism and type (logical, physical, or point-in-time recovery), schedule,
encryption and access control, retention configuration, verification, restore-drill cadence, RPO and RTO, and
who may take and restore a backup.

Candidate directions: periodic consistent logical backups with off-host encrypted storage and a periodic
restore drill; or continuous archiving with point-in-time recovery. The second gives a finer RPO at more
operational complexity. No direction is chosen. The 90-day default is confirmed; whether the operator may
configure the period remains `01` Q16.

### O6 — Restore deletion ledger mechanism, pre-exposure corrections, and exposure gate

What must be settled: the ledger's contents, storage technology and location within the approved protected
store, protection mechanism, and retention enforcement; how a deletion after a backup is recorded and found;
the reapply order and its behaviour against concurrent writes; the verification scheme and evidence; how
quarantine and the exposure gate are enforced; the mechanisms and evidence for enforcing expired edit-history
retention, invalidating every restored session and outstanding invitation, and requiring sign-in; how the
retention period is computed at restore time; who may authorize a restore; whether a restore is audited; and how
a password changed after the backup is safely handled and communicated. ADR 0010 fixes that the ledger must live
outside the database being restored, must outlive any backup that could contain deleted content, and must gate
exposure fail-closed; ADR 0014 fixes that its protection is independent of the database and its backups and that
the operator's procedure must be able to establish both the ledger's integrity and coverage and the reapply's
completion before exposure, without proceeding on an unestablished claim; ADR 0015 fixes that expired
edit-history retention, every restored session and outstanding invitation, and the sign-in requirement are
corrected before exposure, leaving their mechanisms and evidence and the credential-rollback handling open. This
question settles the remaining mechanism.

Candidate directions: a separate append-only ledger held in a protected store outside the restored database; or
a protected copy exported from a database-resident record and kept outside the restore boundary, so the
information a restore needs survives independently of the database (ADR 0010 permits either storage shape).
Either is restored into quarantine, verified against the ledger, and then has the retention, session, and
invitation corrections applied before exposure. No direction is chosen, and
`04` M4 must be answered with it. This question cannot be closed by an implementation convenience; a missing,
unprotected, or unverifiable ledger means no restore for a live instance.

### O7 — Observability

What must be settled: log format and destination, health and readiness endpoint exposure, whether a metrics
backend is integrated or metrics are optional, log retention, audit storage, retention, and readers (`02` A18),
the full field set for the audit records ADR 0011 requires, the atomic mechanism that couples an audit record to
the action it records (the coupling and failure behaviour are fixed by ADR 0015; storage, retention, readers,
field set, and mechanism remain open), and how the deployment's application and proxy
access logs are configured so that a request line, query string, or path carrying an invitation code is not
recorded (with `01` Q7 for the mechanism).

Candidate directions: structured logs to the operator's existing log system, health endpoints on a private
interface, and optional metrics; or no metrics in the first release beyond log fields. The first is more
operable; the second is less surface. No direction is chosen. Metrics and logs never carry user content or
secrets in either case.

### O8 — Capacity and upgrades

What must be settled: the supported concurrent user count, HTTP request rate, WebSocket connection count,
message rate, and latency target; whether any downtime is acceptable for an upgrade; the maintenance window;
the WebSocket drain bound; how long a frontend and backend version may remain out of step; and who authorizes a
rollback.

Candidate directions: a maintenance-window upgrade with a short downtime, because the first release runs one
process; or a best-effort rolling upgrade that is not actually zero-downtime without replicas. The second risks
claiming an availability property the one-process architecture cannot provide. No direction is chosen. The
confirmed expectation is about 500 users, not necessarily concurrent (ADR 0001), and no target is asserted.

### O9 — Secrets and operator credentials

What must be settled: the secret source and format (environment, mounted file, secret manager); the rotation
procedure and any restart; the runtime and migration database roles and their grants; how the setup command
obtains and supplies the administrator's credential, and what happens when it is lost (`02` A9, A10); how the
instance-administrator appointment and removal command identifies the account, operates against a live or
stopped deployment, affects that account's sessions, is audited, and behaves on a re-run or interrupted run
(`02` A10; ADR 0015); and
whether a secret manager is integrated in the first release. ADR 0012 fixes an operator-run command-line setup
action; ADR 0015 fixes the operator-run lifecycle action and its zero-administrator bound; their name, flags,
prompts, credential input, packaging, and re-run behaviour are `02` A10's.

Candidate directions: a mounted secret file readable only by the service account, with a documented rotation
that restarts the process; or environment variables supplied by the operator's process manager; or a secret
manager integration. The first avoids secrets in the process environment and shell history; the second is the
simplest; the third adds an integration. No direction is chosen. Whatever is chosen must satisfy `P14` to `P17`
and ship no default credential.

## Dev plan

Stages are provisional. This document authorizes no implementation. `O1` gates any publishable artifact; `O2`
and `O9` gate configuration and startup; `O3` gates a supported deployment; `O4` gates schema change; `O5` and
`O6` gate a live instance with data; `O7` and `O8` gate production operation. A stage that depends on an
unanswered question stays blocked; the shape of its work and tests is fixed here so the answer, when it comes,
does not require redesign.

1. **Package skeleton and build boundary.** The backend and frontend package definitions, the schema artifact
   step, the committed generated TypeScript output and CI drift check with the generator choice recorded with
   pinned dependencies (`D1`), the artifact-content rule, the version record, and the frontend extension API v1
   build input including the versioned manifest and one navigation contribution point. No publishing. Tests T1
   to T3. `O1` decides names and version scheme before a release artifact exists; the generator is `D1`'s and
   the manifest and navigation contract remain area 7's.
2. **Configuration and startup validation.** The single validation path, the non-secret and secret sources, the
   precedence and unknown-key rules, redacted inspection, and the fail-closed defaults for the one approved
   origin entry, rate limits (including the separate invitation-acceptance domain and a source established
   through the configured trusted proxy chain), and required values. The implementer chooses a safe default
   threshold for each of the three domains and records it with the implementation; the operator can override it
   (ADR 0015). No concrete key is added before its policy
   is answered. Tests T4 to T6, T9, T33. The trusted-proxy header, hop, and configuration settings are `02`
   A8's; the invitation encoding is chosen with area 1 and the Markdown renderer with area 4.
3. **Secrets and database roles.** The secret source, the runtime and migration roles, rotation, the
   operator-run setup command's credential path with no shipped value, and the operator-run
   instance-administrator appointment and removal command, including the zero-administrator refusal. Tests T10,
   T25, T26, T32, T42. Blocked by
   `O9` and `02` A10 for the command shape, credential input, account identification, live-versus-stopped
   operation, session effect, and audit (ADR 0015).
4. **Migration chain and schema contract.** The ordered chain, the recorded version, serialization, failure
   behaviour, the mismatch refusal if `O4` chooses it, the expand-and-contract rule, and the forward-only
   rollback-as-restore procedure with the ledger gate and the other pre-exposure corrections. The migration tool
   and application mode are chosen and
   recorded with pinned dependencies (`D2`; ADR 0014; ADR 0015). Tests T11 to T14 and T31. Blocked by `O4` for
   version and checksum recording, serialization, expand-and-contract, and the mismatch refusal, not for the
   tool.
5. **Deployment topology and proxy contract.** The single public origin, the TLS listener, the private backend
   interface, the static frontend serving, the WebSocket upgrade and `Origin` pass-through, the trusted-proxy
   chain that establishes the rate-limit source, the idle-timeout rule, the access-log and `Referer` handling
   that keeps an invitation code out of logged request lines, query strings, and paths, the prompt closure of a
   revoked session's connections — including the sessions a known-password change revokes and an administrator
   ends — and the loopback development gate. Tests T7, T8, T29, T30, T34, T37, T38. `O3` decides
   the proxy product and configuration; the trusted-proxy header, hop, and settings are `02` A8's.
6. **Observability.** Structured logs with correlation, the auth and operational event set, liveness and
   readiness, delivery-lag and queue signals, the no-content metric rule, and the durable audit records for the
   four administrator actions ADR 0011 names and for an administrator's session ending — actor, affected
   resource or account, action, and time, with no content and no credential, session value, or invitation code,
   persisted across a restart, and written with the action so the action fails if the record cannot be written.
   Tests T20, T21, T28, T43. `O7` decides sinks and exposure; audit storage, retention, readers, field set, and
   the atomic coupling mechanism stay with `02` A18 and `O7` (ADR 0015).
7. **Backup and restore gate.** Consistent encrypted backups, expiry with the confirmed default, the quarantine
   restore, the deletion reapply, expired edit-history retention, invalidation of every restored session and
   outstanding invitation, the sign-in requirement, verification with checkable evidence, the ledger's
   independent protection, the documented credential rollback, and the fail-closed exposure gate. Tests T15 to
   T19, T27, T36, T39 to T41. ADR 0010 fixes the ledger's independence,
   durability relationship, and fail-closed gate; ADR 0014 adds its independent protection and the verifiable
   reapply; ADR 0015 adds the retention, session, invitation, and sign-in corrections; `O5`, `O6`, and `04` M4
   still gate the ledger's contents, storage, protection mechanism, verification scheme, evidence, and reapply
   and the correction mechanisms, and no restore is called complete before they are settled.
8. **Capacity, upgrades, and acceptance.** The measured-limits document, the backend-first upgrade with a
   verified backup, the additive-compatibility and no-runtime-schema-rejection check, WebSocket draining, the
   forward-only rollback-as-restore boundary with the ledger reapply and the other pre-exposure corrections, and
   the full operational acceptance pass. Tests T22 to T24 and the acceptance criteria. Blocked by `O8` for
   targets and downtime policy.

Only the user's separate request starts implementation, and this document cannot become `active` until every
open question is answered and its stages are complete.
