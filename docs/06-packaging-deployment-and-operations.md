---
status: proposed
description: Specifies the proposed first-release packaging, configuration, deployment topology, migration, observability, backup and restore, capacity, and upgrade surface, and records the operational risks and questions that remain open.
---

# 06 Packaging, configuration, deployment, and operations

## Purpose

This document covers area 6 of the planned specification set, "Packaging and operations": how the backend PyPI
package and the deployable frontend npm package are built and distributed, how an operator configures an instance
and supplies secrets, where TLS and WebSocket proxying sit, how migrations and upgrades run, what an operator can
observe, how backups and restores avoid exposing deleted content, and what capacity the first release claims. It
applies `docs/adr/0016-consolidated-first-release-decisions.md` and builds on the proposed `01` to `05`. It
authorizes no implementation or deployment (DOC-1).

No command, package pin, version number, registry, image, or configuration key is selected here. The repository has
no build files, dependency manifest, or lockfile, and this document adds none.

### How statements are classified

ADR 0016 decisions are cited by ID and not restated. `P<n>` is this document's proposal (not settled policy; an
implementation must not cite one as approved). `O<n>` is an open question of this document, `D<n>` a delegated
choice (DOC-2). `Q`, `A`, `R`, `M`, and `S` IDs are open questions owned by `01` to `05` and are not answered here.

## Scope

In scope: building and distributing the two packages; the configuration surface's shape, precedence, validation,
and secret handling; the deployment topology and the TLS, reverse-proxy, and WebSocket boundary; PostgreSQL
migrations and the schema-version contract; logging, health, metrics, and audit placement; backup scope and
retention, the restore procedure, the deletion-reapply gate, and the other pre-exposure corrections; capacity; and
upgrade and rollback.

Open here rather than out of scope: package identities and publication (`O1`), configuration format (`O2`), proxy
and TLS operation (`O3`), migration-chain mechanics (`O4`), backup mechanism (`O5`), the ledger and restore
mechanisms (`O6`, with `04` M4), observability and audit policy (`O7`, with `02` A18), capacity and upgrades
(`O8`), and secrets and operator credentials including the instance-administrator lifecycle command (`O9`, with
`02` A10).

Federation and horizontal scaling are separate later work (ARCH-7); nothing here is a federation design. The full
out-of-scope list is under "Out of scope".

## Terms

| Term | Meaning |
| --- | --- |
| **Backend package** | The FastAPI backend distributed as a PyPI package; PyPI is not the only way it is run (OPS-1). |
| **Frontend package** | The Vue frontend published as a deployable npm package the operator may extend (OPS-1). |
| **Deployment** | One instance: one backend process, its PostgreSQL database, the frontend build served to users, and the operator's configuration and secrets. |
| **Operator** | The person who controls a deployment: supplies configuration and secrets, runs setup, the instance-administrator lifecycle command, and migrations, takes backups, and decides when to restore. Not an in-product role. |
| **Service user** | A person or client using the running instance through its HTTP and WebSocket surface. |
| **Configuration surface** | The operator-settable properties, their keys, accepted values, defaults, and sources. |
| **Secret** | A value that grants access or authenticates: the database password, any bootstrap credential, a session cookie value in transit, later SSO client secrets. Password hashes and session digests are sensitive stored data, not secrets that authenticate on their own. |
| **Migration** | A versioned schema change applied to PostgreSQL, shipped with the backend package. |
| **Backup** | A Concord-controlled copy of PostgreSQL durable state (ARCH-3; MSG-5). The deletion ledger is separate durable state, not content (MSG-7). |
| **Restore** | Bringing backup data back into a deployment. Not a product action and has no HTTP route (`05`, "Deleted content"); must pass MSG-8 before exposure. |
| **Quarantine** | A restored state not reachable by service users, in which the MSG-8 steps and verification run. |
| **Exposure** | The moment a deployment accepts service-user HTTP requests or WebSocket connections. A process being up is not exposure. |
| **Deletion ledger** | The external record of post-backup deletions (MSG-7). Contents, storage, protection mechanism, reapply, and verification are open (`O6`; `04` M4). |
| **Delegated choice** | An implementation choice under DOC-2. This area owns `D1` and `D2` ("Delegated choices"). |
| **Readiness** | Whether the deployment can serve: database reachable, schema at the expected version, no restore gate active. |
| **Upgrade** | Replacing the backend package, the frontend package, or both, with or without a migration. |

## Governing decisions

- Architecture: ARCH-1 (repository split), ARCH-2 (one process, no broker or cache), ARCH-3 (PostgreSQL plus the
  ledger exception), ARCH-4, ARCH-5, ARCH-6 (scope), ARCH-7 (later work).
- Packaging and contract: OPS-1 (PyPI and npm), API-1 (generated TypeScript, CI drift), API-2 (`/api/v1`
  additive), API-3 (cursor pagination), EXT-1 to EXT-5 (build-time extensibility, frontend v1 floor, no backend
  plugin API).
- Sessions and credentials: AUTH-2 to AUTH-8 (sessions, digest, entropy, no URL credentials, lifetime, cookie,
  CSRF), AUTH-10 to AUTH-13 (no reset, known-password change, administrator session ending, setup), AUTH-14
  (rate limits through the trusted proxy chain), ADM-8 and ADM-9 (operator lifecycle command, zero-administrator
  invariant).
- Invitations: SRV-11 to SRV-13 (single use, digest-only storage, never logged).
- Messages and restore: MSG-3, MSG-5, MSG-7, MSG-8, MSG-9, MSG-10 (renderer pinned in area 4).
- Real time: RT-1, RT-3, RT-4 (body-free event rows), RT-5, RT-6.
- Audit: AUD-1 to AUD-4; DM-2 (disclosure).
- Process: DOC-1, DOC-2 (delegation), DOC-3.

### Deployment topology and transport security

OPS-2 (one public origin behind a TLS-terminating reverse proxy, one origin entry, TLS required), ARCH-2 (one
backend process and one PostgreSQL), ARCH-3, ARCH-4, AUTH-5, AUTH-7, WS-1 to WS-9, SRV-13. Horizontal scaling and
federation are separate later work (ARCH-7). Operational consequences recorded by this area:

- The proxy must pass the WebSocket upgrade and the request's `Origin` to the backend unchanged (`P20`), because
  the handshake is authenticated and origin-checked before upgrade with the session cookie (WS-1, WS-2, WS-5).
- A revoked or ended session's connections close at once and the 30-second revalidation stays as a safety net
  (WS-8); a lost resource authorization filters only that resource while the connection and unrelated streams,
  including direct messages, continue (WS-9; RT-5; RT-6).
- Access logs that record request lines must not become a credential store or an invitation store (`P22`).
- The rate-limit source is established through the configured trusted proxy chain (AUTH-14); the header, hop
  rule, and configuration are `02` A8's.

### Data, migrations, and operations

OPS-3 (forward-only, rollback is a restore through MSG-8), ARCH-3, RT-4. The event log is internal to one deployment
and is not the message archive: purging it must not delete messages, and deleting a message must not be assumed to
purge it (ARCH-7; `04` P1, P10). Whether it is backed up is open (`04` M3, M4). With one backend process,
concurrent migration runs are not a normal state, but an interrupted migration and a restart are. A deployment is
expected to serve about 500 users, not necessarily at once; no concurrency, latency, or availability target is
confirmed.

## Proposals

### Build and publication

**P1 — Both artifacts build from one clean checkout without contacting a public registry.** A backend build
produces the installable package and the OpenAPI schema artifact; a frontend build consumes that artifact and
produces the deployable package. Dependency resolution uses a pre-populated local cache or an operator-controlled
index. No command, tool, or pin is selected.

**P2 — The backend package carries everything a deployment needs to run and migrate:** application code, schema
migrations, and the deterministic schema artifact (`05` P16); no test fixtures, development credentials, example
secrets, or environment-specific configuration.

**P3 — The frontend package carries a deployable build and the committed generated output** (`05` P17). Whether
the output records the generator, its version, the schema version, or a hash is `05` S4's. Whether the package also
carries source for extension is `O1c` and area 7's; a prebuilt-only package would block EXT-2 unless the build is
reproducible from the repository.

**P4 — Generated types are checked in CI, and runtime compatibility is additive.** API-1 and API-2 apply (`05`
P14, P18). The deployment does not reject a client because its generated schema differs, and no runtime
schema-hash or schema-version check is defined. The generator is `D1`; output location is `05` S4's; skew beyond
the additive rule is `05` S1's.

**P5 — Publication is an explicit action, never a build side effect.** Building does not publish. Publication
credentials are supplied by the publisher and never committed. The mechanism is `O1d`.

**P6 — Build-time extensions are included where the operator builds, not loaded later.** Trusted code is added to
the build inputs (EXT-1, EXT-5); frontend extensions use the v1 manifest and navigation point (EXT-2). The
deployment refuses to run a frontend extension built against an incompatible interface version. Manifest format,
the point's contract, further points, compatibility within v1, build and verification, CSP interaction, and
distribution are area 7's.

**P7 — No secret or user data crosses the build boundary.** Build logs, artifacts, and package metadata contain no
database credential, bootstrap credential, session value, customer content, or deployment-specific origin list. A
fixture that needs a credential uses an obviously test-only value that is not packaged.

### Configuration surface

**P8 — One validated configuration surface, with secrets supplied separately.** Non-secret settings enter through
one operator-controlled surface; secrets enter through a separate run-time channel (`P14`); the two are not merged
into one committed file. The backend validates the whole surface at startup and reports every missing or malformed
required value. Whether an invalid value stops the process or refuses only the affected feature is `02` A22's for
the origin list and `O2b`'s for the rest; a missing security-relevant value never widens access (`P9`).

**P9 — Missing security-relevant configuration never means "permit" or "unlimited".** A missing origin list
refuses handshakes (WS-4). A missing rate-limit setting falls back to the implementer's documented safe default,
never to no limit (AUTH-14; `02` P37). A forwarding header not attributable to a configured trusted proxy never
chooses the rate-limit source; behaviour with no trusted proxy configured is `02` A8's. A missing database
connection or setup state refuses the affected operation.

**P10 — Unknown configuration keys are rejected, not ignored.** A typo in a security setting fails visibly. Whether
an unknown key stops the process or is reported while the rest starts is `O2b`; either way it is reported.

**P11 — Precedence is total and documented once the format is chosen.** If more than one source exists, precedence
is documented and the secret channel wins over any non-secret copy. Whether multiple sources exist is `O2a`.

**P12 — No configuration key is named before its policy exists.** This document names no key. The "Configuration"
table lists the properties area 6 will own and the question that gates each. The change that answers a question
names the property, top-level key, accepted values, and missing-value default, and checks the name against keys in
use. No key is in use today.

**P13 — The surface is inspectable without exposing secrets.** An operator can see the values in effect and which
defaults applied, with secrets redacted. The representation is `O2a`/`O7a`'s; it never prints a secret, session
value, password hash, or digest.

### Secrets and operator credentials

**P14 — Secrets are supplied at run time and never committed or packaged.** A secret comes through the operator's
chosen mechanism (`O9a`) and is not stored in the repository, package, configuration file, build output, log line,
error body, or crash report (AUTH-4; `02` P30).

**P15 — The runtime database role is least-privilege and is not the migration role.** The serving process holds only
the rights it needs on the application schema; schema changes run under a separate role that does not serve
traffic. Role model is `O9c`; names are `O9d`.

**P16 — Bootstrap and operator credentials are one-time or rotatable, and never defaulted.** The setup command
(AUTH-13) and the lifecycle command (ADM-8, bounded by ADM-9) ship no default administrator password, do not log
the credential, and do not silently create a second administrator or repeat a completed appointment or removal on a
re-run (`02` P30, P31). Database credentials and any future SSO secret are rotatable without a schema change. The
commands' shape is `02` A10's; credential input, account identification, live-versus-stopped operation, re-run,
session effect, audit, and rotation are `O9`'s.

**P17 — Password hashes and session digests are sensitive stored data, not reusable secrets.** A backup contains
them, so backup access control and encryption (`P40`) cover them. A database reader still cannot present a digest
to authenticate (AUTH-3).

### Deployment topology, TLS, and WebSocket proxying

**P18 — The supported shape is OPS-2.** PostgreSQL is reachable only by the backend, on a private interface or a
managed endpoint; no component is exposed publicly except the TLS listener. Proxy product, certificates, timeouts,
loopback mode, CSP, health checks, and backend TLS are `O3`'s.

**P19 — Split-origin or CORS deployment is not part of the first release (OPS-2).** Each staging or preview host is
its own origin entry. `05` S6 and `O3` do not reopen this.

**P20 — The proxy passes `Upgrade`, `Connection`, and `Origin` unchanged, and the backend never trusts forwarded
headers for origin approval (WS-3).** A proxy that rewrites `Origin` or drops the upgrade headers breaks a supported
deployment; the tests below check the pass-through contract. The proxy is also the only source a rate limit sees, so
the backend establishes the counted source through the trusted proxy chain (AUTH-14); the operator's proxy must be
able to supply what `02` A8's rule needs.

**P21 — Proxy timeouts do not silently kill an idle authenticated WebSocket.** The idle timeout either exceeds the
client keepalive interval or is paired with a keepalive both sides implement. Values are `O3c` with area 4 (M2). A
proxy default that closes idle sockets is documented as a deployment requirement.

**P22 — Access logs contain no credential, no handshake ticket, and no invitation code.** Session credentials never
travel in a URL (AUTH-5), so the deployment must not add a query parameter or path segment carrying one. An
invitation link may carry a code only under SRV-13; a logged request line, query, or path containing one is the
forbidden leak. The mechanism is `01` Q7's; the deployment's access-log configuration is `O7h`. If body logging is
enabled, it is off for authentication endpoints, invitation issuance and acceptance, and the WebSocket upgrade;
whether proxy-level logging is permitted at all is `O7i`.

**P23 — Loopback development is not a supported production topology.** Whether a loopback mode exists and how it is
gated is `O3d`; a development setup without TLS is never described as supported.

**P24 — No CDN, cache, broker, or object store is assumed (ARCH-2).** Introducing any is later work needing its own
decision.

### Migrations

**P25 — The backend package carries an ordered, versioned migration chain.** Each migration is applied once,
recorded in the database with an identifier and a checksum or equivalent marker, and never edited after shipping.
The database records the current schema version. Tool is `D2`; recording representation is `O4a`.

**P26 — A migration is an explicit operator step before the new backend serves traffic.** Take a verified backup,
stop or drain the old process, apply pending migrations, start the new backend, then expose it. Automatic migration
on start is not proposed, because it makes a failed start and a partially migrated schema hard to tell apart. The
mode is `D2`'s choice; this is the proposed choice.

**P27 — A migration run is serialized** by a database or advisory lock so two operators or a retry cannot apply the
chain concurrently, and is idempotent up to the recorded version: a re-run after an interruption resumes from the
last committed migration.

**P28 — A failed migration leaves the database at its previous recorded version or reports exactly where it
stopped.** Each migration is transactional where PostgreSQL allows; one that cannot be must say so, and the
procedure treats its partial state as requiring a restore rather than a retry (`O4d`). No migration silently
continues after an error.

**P29 — The backend refuses to serve against an unexpected schema version.** Older than expected: refuse and report
the migration requirement. Newer: refuse rather than assume compatibility. Readiness is false in both cases. This
matters even with one process, because old and new packages coexist during an upgrade. Adoption is `O4e`.

**P30 — Destructive schema changes use expand-and-contract.** Dropping or renaming something the previous release
still reads spans at least two releases: expand and dual-write or backfill, then contract once the previous release
is out of service. A single-release destructive migration only when the previous release does not need the data and
the operator accepts an irreversible step. Policy is `O4c`.

**P31 — Rollback is a restore (OPS-3).** It loses writes after the pre-upgrade backup and must pass MSG-8. Recording
and serialization are `O4`'s; rollback authority and downtime are `O8`'s.

**P32 — Extension schema changes join the same chain** and are subject to `P25` to `P31` (EXT-5). The interface
version is checked at build or startup (`P6`). How extensions declare migrations is `O4f` with area 7.

### Observability

**P33 — Logs are structured and carry a request or connection identifier,** which also appears in the error body's
correlation field where the contract has one (`05` T12). Logs record the event, outcome, account identifier when
known, and client origin, without request bodies, message content, passwords, hashes, session values, or digests
(`02` P35).

**P34 — Authentication, authorization, migration, backup, restore, and configuration events are logged.** At
minimum: sign-in success and failure, sign-out, session revocation, bootstrap, setup completion, registration
refusal before setup, rate-limit refusals, invitation issuance, invitation acceptance outcomes without the code,
migration start and result, backup start and result, restore start, verification result, exposure decision, and
configuration validation failure. AUD-1 audit records are separate from ordinary logs and obey AUD-2 to AUD-4.
Storage, retention, readers, and field set are `O7e`/`O7f` (`02` A18). No log line or audit record carries content,
a credential or session value, or an invitation code.

**P35 — Health and readiness are separate and content-free.** Liveness reports that the process runs; readiness
reports database reachability, schema version, and no active restore gate. Neither contains user content, a session
value, a secret, or an internal error string. Endpoint exposure is `O7b`.

**P36 — Delivery lag and queue depth are observable** (`04` P7). Names, units, and form are `O7c`.

**P37 — Metrics carry no user content and no unbounded labels.** Labels may name an endpoint, outcome, event type,
or queue, not an account, channel, message, conversation, or other value that grows without bound.

**P38 — Log and audit retention is a documented operator policy, not unbounded by accident.** Neither is silently
infinite or shorter than incident response needs. Values are `O7d` and `O7e`.

### Backup, restore, and retention

**P39 — Backups cover PostgreSQL durable state and are consistent** — a consistent snapshot, not a file copy of a
running data directory unless the mechanism guarantees equivalent consistency. Mechanism, type, and schedule are
`O5a`. Event-log inclusion is `04` M3/M4's and is not assumed either way. The deletion ledger is not part of this
backup; it is the one external durable store (ARCH-3; MSG-7) and survives independently of every backup.

**P40 — Backups are encrypted in transit and at rest, access-controlled, and stored off the deployment host.** A
backup holds hashes and digests (`P17`), so it is as sensitive as the database. Access is limited to the operator or
a backup service. No S3, Ceph, or Dragonfly assumption (ARCH-2).

**P41 — Backups expire after 90 days by default, enforced by a scheduled action** (MSG-5). Expiry is a deliberate
deletion with an observable result; the test uses an injected clock. Configurability is `01` Q16; the enforcement
mechanism is `O5f`. The ledger must outlive every backup that could contain deleted content (MSG-7); how that
period is derived and enforced is `O6c`.

**P42 — Restore is a gated procedure outside the product, with no product route.** It brings data into quarantine,
runs the MSG-8 steps, verifies, and only then exposes the deployment. The operator or a delegate the operator
authorizes performs it; no service user or instance administrator can trigger it through the API. Who may authorize
a restore is `O6h`; whether it is audited is `O6i`. A server recovery (ADM-11) is an audited product action, not a
restore. The restore's credential rollback (MSG-9) is `O6j`.

**P43 — A restore never exposes deleted content, and exposure fails closed.** Proposed operational shape for MSG-8:

1. The restored deployment starts in quarantine, not reachable by service users.
2. Deletions recorded after the backup are reapplied from the ledger (`O6a`, `O6b`; `04` M4).
3. The reapply is verified against the ledger, and the result and the evidence that the ledger is intact and covers
   the period are recorded; the procedure does not proceed on an unestablished claim (`O6d`).
4. Edit history older than the configured retention (MSG-3) is not restored to visibility.
5. Every session in the restored data is invalidated.
6. Every outstanding invitation in the restored data is invalidated, so a code used, expired, or revoked after the
   backup cannot be accepted.
7. Every account must sign in again; step 5 makes this true.
8. Only then does the deployment accept HTTP and WebSocket traffic.

If the ledger is missing, unreadable, incomplete, unverifiable, or its protection cannot be established, or a
retention, session, or invitation correction cannot be completed, the restore is refused and the deployment stays
unexposed. An unverified process is not ready (`P35`) and must not be reachable as a service endpoint. Quarantine
mechanics, order among the corrections, and their evidence are `O6e` to `O6g`. The operator documentation states
the MSG-9 credential rollback as a known limitation and presents no reset, forced change, notification, or
re-authentication as approved (`O6j`).

**P44 — Backup and restore are tested by restoring, not by trusting the job's exit code.** A periodic drill restores
into an isolated environment, runs the `P43` steps, verifies, and discards the result. Cadence, environment, and
data set are `O5c`. A drill may test backup and quarantine mechanics before `O6` and `04` M4 settle, but may not
assert that the restore meets MSG-8 until they do.

**P45 — A restored deployment does not resurrect events, content, sessions, or invitations.** A backup is not a
replay source (`04` P10). Event rows carry no body (RT-4), so a restored event log cannot supply a deleted body. A
restored active store must not return a deleted message, and no session or invitation revoked, ended, used, or
expired after the backup survives (MSG-8). Whether event-log rows or their backups are subject to the reapply is
`04` M3/M4's, so no guarantee about event-log backups is claimed; they are part of `O6`'s verification surface.

### Capacity and upgrades

**P46 — The deployment documents measured limits rather than claiming unmeasured capacity.** Operator documentation
states the tested concurrent HTTP rate, concurrent WebSocket connections, message rate, database size, and
backup/restore time for the release, on a stated environment. Targets are `O8a`; no number is invented.

**P47 — Backpressure is bounded and visible.** WebSocket queues are bounded (`04` P7), database connections come
from a bounded pool, and a pool or queue at its limit is reported through readiness or an operational signal. The
overflow policy is `04` M2's.

**P48 — Upgrade order is backend first, then frontend, with a backup before any migration.** The operator upgrades
the backend and applies migrations, verifies readiness, then deploys the frontend. An older generated client keeps
working (API-2; `P4`); a frontend that needs an operation the backend lacks fails per operation. Skew handling
beyond the additive rule is `05` S1's; the generated output is not a runtime exact-schema promise (`05` P14).

**P49 — WebSocket connections are drained on shutdown.** Graceful shutdown stops accepting connections, tells clients
to reconnect, and closes them after a bounded interval or when they disconnect. Committed events stay in PostgreSQL,
so reconnect replays or resyncs per `04` M2/M3 (RT-3). The bound and signal are `O8c` with area 4.

**P50 — Upgrades are operator-initiated; there is no auto-update.** Security fixes follow the same path. Window,
downtime, and notification are `O8b`.

**P51 — Rollback is package rollback plus a data restore, with a stated data-loss boundary (OPS-3).** The
documentation states this before the operator upgrades, and the backup is verified before migration starts. No
zero-downtime upgrade is proposed with one process (`O8b`).

## Open risks and requirements

Risks the first release cannot close by this document alone. None is a guarantee.

### Risk 1 — The restore deletion ledger's mechanism is unspecified

- **Fixed:** MSG-5, MSG-7, MSG-8, ARCH-3.
- **Open:** contents, storage technology, protection mechanism, retention enforcement, reapply order, verification
  scheme and evidence, quarantine mechanics (`O6`; `04` M4; `01` Q16). A backup taken before a deletion cannot know
  about it.
- **Why it is hard:** the ledger must survive the loss that makes a restore necessary, cover deletions after the
  backup, and be trustworthy enough that "reapplied" is verified, not assumed. A ledger inside the same snapshot is
  restored to its own past; one only on the failed host is lost with it.
- **Requirements any approved mechanism must meet:**
  - Durability independent of the restored data: a deletion recorded after backup B is discoverable when B is
    restored, even if every database copy in B predates it.
  - Coverage for at least the longest backup retention the deployment may restore.
  - Integrity: the restore can tell the ledger is complete for the covered period, not merely readable; a silently
    truncated ledger is a failure, not an empty correction set.
  - Verification: the reapply is checkable against the ledger, and the evidence is retained for the operator (and an
    audit record, if `O6i` approves one).
  - Fail-closed per `P43`.
  - Narrow exception: the ledger records deletion facts, not content, and approves no other external store.
- **Owner:** `O6` and `04` M4, with `01` Q16.

### Risk 2 — Exposure must fail closed, including when verification cannot run

- **Fixed:** MSG-8, WS-4.
- **Open:** what quarantine is, how exposure is prevented, what happens when verification cannot run, the
  correction mechanisms, their order and evidence, and MSG-9 handling (`O6`).
- **Requirements:**
  - A restored deployment has a state accepting no service-user HTTP request and no WebSocket upgrade; a process
    that is up but unverified is not that state.
  - The gate is enforced by the deployment (network or process), not by a UI flag or convention.
  - A missing or failed verification or correction is a refusal, never a warning followed by exposure.
  - The MSG-9 rollback is documented as a known limitation.
  - A fresh deployment missing required configuration reports unready and refuses the affected traffic.
  - The exposure decision is observable and, if later required, auditable (`P34`; `O6i`; `O7`).
- **Owner:** `O6`, with `O3` for the network boundary and `01` Q16.

### Risk 3 — The event log's backup and deletion treatment is open

- **Fixed:** ARCH-7, RT-1, RT-4; `04` P1, P10.
- **Open:** whether the event log is backed up, whether its rows or backups are subject to deletion, and how a
  restored log relates to a reapply (`04` M3, M4).
- **Requirements:**
  - The backup procedure states whether the event log is in scope; silence is not an answer.
  - If in scope, the same reapply and verification apply to it (`P43`, `P45`).
  - A restored log is never a source of deleted content or a bypass of the active store's deletion state (`04` P11).
  - The ledger exception does not put the event log or its backups outside the restored database.
  - Event-log and backup retention are reconciled with RT-1's no-loss property; purging an event before delivery can
    observe it must be an explicit decision.
- **Owner:** `04` M3 and M4, with `O5` and `O6`.

### Risk 4 — Proxy configuration and WebSocket correctness remain open

- **Fixed:** OPS-2, AUTH-7, WS-3 to WS-6, AUTH-14.
- **Open:** `O3`; `05` S6; `02` A8 (header names, hop rule, trusted-proxy keys, unset default, windows, keying,
  refusal response).
- **Requirements:**
  - No supported deployment sends a password, session credential, or handshake over plain HTTP.
  - The proxy serves the frontend and forwards `Upgrade`, `Connection`, and `Origin` unchanged; approval is
    configuration, never a forwarded header.
  - A forwarding header from a non-trusted source is never authoritative, and a client cannot mint a fresh key per
    attempt; the no-trusted-proxy case stays with `02` A8 and `O3`.
  - A misconfigured proxy or missing origin configuration refuses handshakes.
  - Operator documentation names the one origin to configure, states that a staging or preview host needs its own
    entry, and says split-origin is not supported.
- **Owner:** `O3`, with `02` A22 and `05` S6.

### Risk 5 — Operator credentials and secret handling can undo the authentication design

- **Fixed:** AUTH-4, AUTH-13, ADM-8, ADM-9; `02` P30.
- **Open:** `O9`; `02` A9, A10.
- **Requirements:**
  - No default or example credential is packaged, committed, or documented as usable.
  - The runtime role cannot change schema; the migration role does not serve traffic (`P15`).
  - Secrets are supplied at run time, absent from artifacts, logs, error bodies, and crash output, and rotatable
    without a schema change (`P14`, `P16`).
  - The lifecycle command refuses a removal that would violate ADM-9.
  - A lost bootstrap credential has a stated path or an explicit statement that none exists (`02` P39), never
    "reset by editing the database" as an undocumented trick.
- **Owner:** `O9`, with `02` A9, A10, A19.

### Risk 6 — Package identities and publication are unapproved

- **Fixed:** OPS-1, EXT-1.
- **Open:** `O1`.
- **Requirements:**
  - No name is reserved, registered, or published as part of this specification.
  - A published name is owned by the project and not confusable with an unrelated package; the publication identity
    is documented before the first release.
  - Versioning and additive compatibility are recorded where the two artifacts meet (`P4`).
  - The frontend package supports the build-time extension path or says extension requires building from the
    repository.
  - No publication credential is committed or embedded (`P5`).
- **Owner:** `O1`.

### Risk 7 — Audit durability and invitation storage add operational obligations

- **Fixed:** AUD-1 to AUD-5, SRV-12, SRV-13, AUTH-14.
- **Open:** audit retention, readers, field set, refused-attempt recording (`O7e`, `O7f`; `02` A18), the
  coupling mechanism (`O7g`); invitation entropy floor, length, digest algorithm, salting or peppering and where a
  pepper lives, lookup form, and delivery (`01` Q7). Whether a digest may appear in a log is not decided here.
- **Requirements:**
  - An audit record said to exist survives a restart and is not satisfied by an uncollected log line.
  - An audited action's failure path, including the audit write, is specified before the action is implemented.
  - No artifact, backup, log, error body, crash report, metric label, or audit record contains a usable invitation
    code; the digest design verifies a presented code without a verbatim copy.
- **Owner:** `02` A18 and `O7` for audit; `01` Q7 and `02` A8 for invitations and rate-limit defaults.

## Configuration

This document names no key (`P12`). The table lists the properties area 6 will own and what gates each; the
answering change adds the key, values, and default here and checks the name against keys in use.

| Property | Policy owner | Top-level key | Default when missing | Status |
| --- | --- | --- | --- | --- |
| Approved WebSocket origin or base URL | `02` A22 | not named | none; handshakes refused | WS-3 to WS-6; one entry in the supported deployment (OPS-2) |
| Registration rate limit | `02` A8 | not named | implementer-chosen safe default, never unlimited; operator may override | AUTH-14; keys, windows, further keying, refusal response open |
| Sign-in rate limit | `02` A8 | not named | as above | AUTH-14; as above |
| Invitation acceptance rate limit | `01` Q7, `02` A8 | not named | as above | AUTH-14 (separate domain); as above |
| Trusted proxy and forwarding-header rule | `02` A8, `O3` | not named | none; header, hops, keys, unset default open | AUTH-14 property fixed; settings open (not delegated, DOC-2) |
| Session lifetime | `02` A1 | not named | 30-day absolute, 7-day idle (fixed) | AUTH-6; boundary (`02` A25) and idle-reset events (`02` A26) open |
| Session cookie attributes and CSRF token mechanics | `02` A1 | not named | AUTH-7 attributes; remainder open | AUTH-7, AUTH-8 |
| Session credential length, encoding, digest | `02` A20 | not named | A20's | open |
| Previous-version retention | `01` Q16 | not named | 90 days | MSG-3; restore enforces it (MSG-8); keys and boundary open |
| Backup retention | `01` Q16 | not named | 90 days | MSG-5; configurability open |
| Backup schedule and type | `01` Q16, `O5a` | not named | none | open |
| Deletion ledger store, protection, retention | `O6`, `01` Q16 | not named | none | MSG-7, MSG-8; mechanism open |
| Event-log retention and replay window | `04` M3 | not named | none | open; rows body-free (RT-4) |
| Per-connection queue and backlog bound | `04` M2 | not named | none | open |
| WebSocket session revalidation interval | `02` A23 | not named | at least every 30 seconds | WS-8; expiry-only case, enforcement, close reporting open |
| List page size and cap | `05` S3, `O2` | not named | S3's | open |
| Database connection and pool | `O2`, `O9` | not named | none | open |
| Public origin and TLS listener | `O3` | not named | one explicit origin entry | OPS-2; key, proxy product, configuration open |
| Bootstrap command inputs | `02` A10, `O9` | not named | operator CLI creates the first instance administrator | AUTH-13; shape, flags, prompts, credential input open |
| Instance-administrator appointment and removal command inputs | `02` A10, `O9` | not named | none | ADM-8, ADM-9; shape and behaviour open |
| Log level and retention | `O7` | not named | O7's | open |
| Audit storage, retention, readers, field set | `02` A18, `O7` | not named | A18's | AUD-1 to AUD-4; remainder open |

Two requirements follow:

- A missing value for a security-relevant property never widens access or removes a limit (`P9`).
- A present but invalid value is reported and the affected feature fails closed; whether the whole process stops is
  `02` A22's for the origin list and `O2b`'s for the rest.

## Errors

Operational error identifiers. Transport representation, status codes, and payloads belong to area 5. None is
confirmed; the names are delegated (`O2d`; ADR 0017).

| Error | Raised when | Status |
| --- | --- | --- |
| `ConfigurationInvalid` | A required value is missing or malformed, including a wildcard origin entry or an unparseable base URL | proposed; process-versus-feature scope follows `O2b` and `02` A22 |
| `SchemaVersionMismatch` | The schema is older or newer than the package expects | proposed (`P29`, `O4e`) |
| `MigrationIncomplete` | A migration run stopped before the chain's recorded version | proposed (`P28`) |
| `DeletionLedgerUnavailable` | A restore cannot read, complete, or verify the ledger, or cannot establish its independent protection | proposed (`P43`, `O6`); fail-closed is MSG-8 |
| `RestoreVerificationFailed` | The reapply ran but does not match the ledger, or the evidence does not establish integrity, coverage, and completion | proposed (`P43`, `O6d`) |
| `RestoreCorrectionsIncomplete` | A restore cannot enforce edit-history retention or invalidate every restored session and outstanding invitation | proposed (`P43`, `O6g`) |
| `SetupRequired` | An operation is attempted before deployment setup completed | proposed; gating is AUTH-13, transport is area 5's |

An operational refusal changes no application state. A migration failure leaves the recorded version at the last
successful migration (`P28`); a refused restore leaves the deployment unexposed (`P43`). Error messages and logs
never include a secret, session value, password hash, digest, or database error string containing one.

## Additional dependencies

None. The repository has no dependency manifest, and this document selects no build tool, package manager,
migration tool, proxy, backup product, monitoring stack, log shipper, secret manager, or container runtime. `D1`
and `D2` are recorded and pinned with the change that chooses each. The Markdown renderer (MSG-10) is area 4's
dependency, not one this document adds. No pin, lockfile, suite result, command, or image is claimed.

## Delegated choices

Choices DOC-2 makes the implementer's. Each must satisfy its constraint, is recorded with the implementation's pinned
dependencies, and keeps tests hermetic. No `O` question is reclassified as delegated by this table.

| # | Delegated choice | Constraint the choice must satisfy | Source |
| --- | --- | --- | --- |
| D1 | OpenAPI-to-TypeScript generator, its exact version, and the command | API-1: schema is the source; output committed, deterministic, not hand-edited; CI regenerates and fails on drift naming the files | DOC-2; API-1 |
| D2 | Migration tool, its invocation, and whether migrations run automatically or as an explicit operator step (`P26` proposes the explicit step) | OPS-3: forward-only, no down-migration, rollback is a restore through MSG-8 | DOC-2; OPS-3 |

Owned by other areas: invitation encoding (SRV-12; `01`), safe default rate-limit thresholds (AUTH-14; `02`), the
Markdown renderer (MSG-10; `04`), cursor encoding (API-3; `05` D2), and counter serialization (RT-2; `04` D1).

## Dependencies on other documents

| Document | What this document uses | What stays there |
| --- | --- | --- |
| ADR 0016 | Every decision cited above | Rationale in the superseded records 0001 to 0015 |
| `01-product-domain.md` | Retention defaults, deletion scope, invitation policy | Q7 (invitation entropy, length, digest, delivery), Q16 (retention and backup configuration) |
| `02-authentication-and-sessions.md` | Setup gating, no shipped credential, lifecycle command, rate-limit domains, auth event content, session and cookie rules, password change, session ending | A1, A8, A9, A10, A15, A18, A19, A20, A21, A22, A23, A24, A25, A26 |
| `03-roles-and-permissions.md` | Authorization context restored data must preserve; appointment and demotion | Role catalogue, enforcement, live changes (R5), disclosure wording (R6) |
| `04-messaging-and-realtime.md` | Event log not the archive, backup boundary, deletion reapply, delivery lag, renderer | M1 to M6, especially M3 and M4 |
| `05-api-surface-and-generated-types.md` | Schema artifact, committed types, additive compatibility, CI drift check, no backup or audit-read route | S1 to S6, especially S1, S3, S4, S6; transport shapes |
| Area 7 | Build-time extension packaging boundary (EXT-1 to EXT-3) | Manifest format and fields, the navigation contract, further points, compatibility within v1, build, CSP interaction, distribution |
| Area 8 | Instance-qualified state to back up and restore | Federation protocol, discovery, trust |

This area cannot be complete until `O1` to `O9` are answered and the owning questions that gate operations — `02`
A1, A8, A10, A15, A18, A19, A20, A21, A23, A25, A26; `04` M2 to M4; `05` S1, S3, S4, S6; `01` Q7, Q16 — are
settled. Its surface can be reviewed before then.

## Testing

All tests run without external network access, wall-clock sleeps, or dependence on test order. Build tests run in
a temporary directory outside the repository, resolve dependencies only from a pre-populated cache or local stub
index, and never publish. Database, migration, and restore tests use a local isolated PostgreSQL and a temporary
data directory; expiry uses an injected clock; proxy behaviour is tested against a test-configured local proxy or by
asserting the configuration contract. No test writes to a real user's data or configuration directory, calls PyPI
or npm, sends email, or starts Dragonfly, Ceph S3, or a broker. Each case is **determinable** or **blocked by** the
question it depends on.

1. **T1 — Both packages build offline and contain no credential.** Given a clean checkout and a pre-populated
   cache, when both packages build, then neither makes a registry request, the backend package contains the
   application, migrations, and schema artifact, and a scan of both artifacts and build logs finds no fixture value
   marked as a potential secret and no deployment credential. *Determinable* for content and offline shape; names
   are `O1a`'s.
2. **T2 — Generated TypeScript is deterministic, committed, and reproducible.** Given a schema artifact, when types
   are generated twice, then the outputs are identical and equal the committed artifact, and a changed schema
   changes the output. *Determinable* (API-1; generator `D1`); header and location are `05` S4's.
3. **T3 — CI detects drift, and runtime compatibility stays additive.** Given committed output and an unreflected
   schema change, when CI regenerates and compares, then it fails and names the drifting files. Given a client
   generated from an older additive schema and a backend that only added optional fields or operations, when the
   client calls operations it knows, then they succeed and no schema or hash difference is rejected.
   *Determinable* (API-1, API-2; `05` P13, P14, P18).
4. **T4 — Missing origin configuration refuses handshakes.** Given no approved-origin list, when a browser-style
   handshake is attempted from any origin, then it is refused before upgrade. *Determinable* (WS-4); key and
   process-stop are `02` A22's.
5. **T5 — A wildcard origin entry is rejected.** Given configuration containing `*` or a subdomain pattern, when
   validated, then the entry is rejected and does not widen the set; process-stop follows `02` A22.
   *Determinable* (WS-6).
6. **T6 — A listed origin does not approve its subdomain.** Given an entry for `example.test`, when handshakes from
   `example.test` and `app.example.test` are attempted, then only the exact entry is accepted. *Determinable*
   (WS-6).
7. **T7 — The proxy preserves the upgrade and the origin.** Given a test proxy configuration and a recording
   backend, when an upgrade is forwarded, then the backend sees the upgrade headers and the original `Origin`
   unchanged, and a forwarded-host value does not affect approval. *Determinable* (`P20`; WS-3); proxy product is
   `O3a`'s.
8. **T8 — No credential or invitation code reaches a URL or access log.** Given sign-in, a protected request, a
   handshake, a refused handshake, invitation issuance, and acceptance (including a link-based attempt once Q7
   offers links), when request lines, referrers, and captured access logs are inspected, then none contains the
   session credential, a handshake ticket, or an invitation code; the link case also asserts no `Referer` carrying
   the code goes to another origin. *Determinable* for the credential, ticket, and bare-code cases (AUTH-5;
   SRV-13); *blocked by* `01` Q7 for the link and access-log mechanism.
9. **T9 — Validation reports unknown and invalid keys.** Given an unknown key, a malformed base URL, and a missing
   database connection, when validation runs, then each is reported, no access-widening default is used, and no
   secret appears in the report. *Determinable* once the implementer records the format and key names (`O2a`, delegated); the rule is
   `P10`, `P13`.
10. **T10 — A fresh deployment refuses registration before setup.** Given a migrated database with setup incomplete,
    when registration and the setup-status read are called, then registration is refused and the status read
    reports incomplete without granting authority or returning a secret. *Determinable* (AUTH-13; shape area 5's).
11. **T11 — A migration chain applies once and records its version.** Given an empty database, when the chain is
    applied, then every migration is recorded in order and the version is the chain's head; when applied again, no
    migration runs twice and the version is unchanged. *Determinable* for the shape; the tool is `D2`'s.
12. **T12 — A failed migration does not advance the recorded version.** Given a migration forced to fail part-way,
    when the run ends, then the recorded version is the last successful migration, the failure is reported with its
    identifier, and the backend refuses to serve against the partial state. *Determinable* for the failure record
    (`P28`); the refusal is `O4e`'s (`P29`).
13. **T13 — The backend refuses an older or newer schema if the refusal is adopted.** Given a database one migration
    behind and one ahead, when the backend starts, then it refuses to serve in both cases, readiness is false, and
    the expected version is reported without a stack trace or database error string. *Blocked by* `O4e`.
14. **T14 — A destructive change follows the expand-and-contract policy.** Given a single-release column drop the
    previous release reads, when migration review or the schema-diff check runs, then it is rejected unless the
    `O4c` policy permits it. *Blocked by* `O4c`.
15. **T15 — Backup expiry uses the configured retention and an injected clock.** Given one backup at the retention
    age and one inside it, when expiry runs at the boundary, then the first is discarded and reported and the second
    remains. *Blocked by* `01` Q16 and `O5f`; the 90-day default is MSG-5.
16. **T16 — A restore in quarantine is not reachable.** Given a restore in progress, when an HTTP request and a
    WebSocket upgrade are attempted before verification completes, then both are refused and no data or event is
    returned. *Blocked by* `O6f` and `O3` for gate mechanics; fail-closed is MSG-8.
17. **T17 — A deletion after the backup is not exposed.** Given a backup containing a message and a later deletion in
    the ledger, when the restore and reapply run, then the message is absent from every read before exposure and the
    verification result names the deletion with checkable evidence. *Blocked by* `04` M4 and `O6a`, `O6d`; no
    passing restore may be claimed until then.
18. **T18 — An unreadable, incomplete, or unverifiable ledger refuses exposure.** Given a ledger that is missing,
    truncated, unverifiable, or not independently protected, when the procedure runs, then the restore is refused,
    the deployment is unreachable, the procedure records that it did not establish integrity, coverage, and
    completion, and the reason is reported without content. *Blocked by* `04` M4 and `O6` for the mechanism;
    behaviour fixed by MSG-7, MSG-8.
19. **T19 — A restored event log does not resurrect a deleted body.** Given a backup with event-log rows and a
    message deleted after it, when the restore completes and a client replays, then the deleted body is not
    obtainable from the event payload or the active store (RT-4). *Determinable* for that; whether the log or its
    backups are subject to the reapply is *blocked by* `04` M3, M4.
20. **T20 — Logs and metrics carry no secret, invitation code, or content.** Given sign-in, a failed sign-in, a
    denied action, a message send, invitation issuance and acceptance, and a forced internal error, when logs,
    readiness output, and metrics are inspected, then none contains a password, hash, session value, digest, ticket,
    invitation code, message body, previous version, conversation content, or database error string, and the
    request identifier correlates the error to its log line. *Determinable* (AUTH-4; SRV-13; `02` P35; `05` T12).
21. **T21 — Readiness distinguishes an unready deployment.** Given the database unreachable, the schema mismatched,
    and a restore gate active, when readiness is read, then it reports not ready in each case while liveness stays
    up. *Determinable* (`P35`); exposure is `O7b`'s.
22. **T22 — WebSocket connections are drained on shutdown.** Given an open authenticated connection, when the
    process stops, then it accepts no new connections, tells the client to reconnect, and closes within the approved
    bound; committed events remain readable after restart. *Blocked by* `04` M2a and M2c; the drain bound is
    delegated (`O8c`).
23. **T23 — A slow consumer is bounded and visible.** Given a connection whose queue reaches the bound, when more
    events are dispatched, then the approved policy applies without unbounded memory growth and the condition is
    observable. *Blocked by* `04` M2; visibility is `P36`, `P47`.
24. **T24 — An upgrade backup is verified before migration.** Given an upgrade procedure, when the backup step runs,
    then the backup is checked readable before migration and a failed check stops the upgrade. *Determinable* for
    the order (`P26`, `P48`); the verification method is `O5c`'s.
25. **T25 — Secret rotation needs no schema change and exposes no old value.** Given a rotated database credential
    through the secret channel, when the backend restarts, then it connects with the new value, the old value is in
    no artifact or log, and no migration runs. *Blocked by* `O9a`, `O9b`; the prohibition is `P14`, `P16`.
26. **T26 — The runtime role cannot alter the schema.** Given the runtime credential, when it attempts a schema
    change, then the database refuses; the migration credential is permitted in an isolated test database.
    *Determinable* (`P15`); role names are `O9d`'s.
27. **T27 — The ledger survives independently of the restored database and its backups.** Given a ledger held
    outside and independently protected from the database, and a backup taken before a later deletion, when the
    database and every backup copy are treated as lost or replaced, then the deletion is still discoverable, the
    ledger's integrity and coverage can be established, and a restore that cannot read the ledger or establish its
    protection refuses exposure. *Blocked by* `04` M4 and `O6a`, `O6b`, `O6d`; properties fixed by MSG-7, MSG-8.
28. **T28 — Each audited administrator action writes a durable, content-free record.** Given an instance
    administrator reading DM contents, an administrator reading previous versions, a server administrator deleting
    another member's server message, and an instance administrator recovering a server, when each succeeds and the
    process restarts, then one record survives naming the actor, the affected resource, the action, and the time,
    with no body, previous version, conversation content, credential, session value, digest, ticket, or invitation
    code; an ordinary participant read writes no record; no route reads or edits it. *Determinable* (AUD-1 to
    AUD-3); storage, retention, readers, field set are `O7e`, `O7f`.
29. **T29 — One public origin serves frontend and API.** Given a test TLS proxy, the frontend build, and one origin
    entry, when the frontend is fetched and an HTTP request and upgrade are made from that origin, then all three are
    served from it, the backend port is not directly reachable, and a handshake from a second origin is refused.
    *Determinable* (OPS-2; `P18`); proxy product is `O3a`'s.
30. **T30 — Revalidation at least every 30 seconds, and prompt closure on revocation.** Given an authenticated
    connection and an injected clock, when its session is revoked or ends, then every connection it authenticates
    closes without waiting for revalidation, a delivery, or a client message; when only the idle or absolute
    deadline is reached, the connection is revalidated within 30 seconds and the approved expiry action follows.
    *Determinable* for prompt closure (WS-8); *blocked by* `02` A23 for the expiry-only action, propagation,
    close code, and enforcement.
31. **T31 — Rollback is exercised as a restore, not a down-migration.** Given a migrated deployment, when rollback
    runs, then it restores the pre-upgrade backup and previous packages, runs no down-migration, and completes MSG-8
    before exposure. *Determinable* for the policy (OPS-3; `P31`); mechanics are `O5`, `O6`.
32. **T32 — Setup creates the first instance administrator through the operator command.** Given setup incomplete,
    when the setup command completes in a test environment, then exactly one instance administrator exists,
    registration opens, no credential is logged, and a re-run follows `02` A10 rather than silently creating a
    second. *Blocked by* `02` A10 and `O9e`, `O9i`; outcome fixed by AUTH-13.
33. **T33 — Rate limits count a trusted-proxy-established source and apply a safe default.** Given configured limits
    for the three domains and a trusted proxy whose chain establishes two clients' sources, when each attempts within
    its threshold, then they are counted separately; when a request from a non-trusted source carries a forwarding
    header with a fresh value, it does not choose the source and cannot mint a fresh key. Given no operator override,
    each domain applies a documented safe default, never no limit, which the operator can override. *Blocked by*
    `02` A8 for header names, hop rule, keys, windows, keying, and refusal response; properties fixed by AUTH-14.
34. **T34 — A revoked session's WebSocket closes without waiting for revalidation.** Given a connection and a clock
    advanced under 30 seconds, when the session is revoked or signed out, then the connection closes before the next
    revalidation without a further delivery or client message, while a separate connection that lost a resource's
    access stays open and stops receiving that resource's events. *Determinable* (WS-8, WS-9, RT-6); mechanism and
    close code are `02` A23's.
35. **T35 — An invitation code is stored only as a digest.** Given an issued invitation, when stored rows and any
    backup or support export are inspected, then no usable code appears verbatim, the code is accepted once, and a
    modified code is refused. *Determinable* (SRV-11, SRV-12); entropy floor, length, digest, salting, and lookup
    are `01` Q7's.
36. **T36 — Ledger verification evidence is produced and checked before exposure.** Given an independently protected
    ledger and a completed reapply, when the procedure evaluates the evidence, then it establishes integrity,
    coverage, and completion before exposure; when the evidence is absent or insufficient, exposure is refused.
    *Blocked by* `O6d` and `04` M4; requirement fixed by MSG-8.
37. **T37 — A known-password change revokes other sessions and keeps the current one.** Given an account on two
    sessions, each with an open WebSocket, when it changes its known password, then the current session stays valid,
    the other no longer authenticates and its connection closes without waiting for revalidation; a change failing
    the policy or the current-password check leaves both in place. *Determinable* (AUTH-11, WS-8); operation,
    re-authentication, validation, errors, concurrency, idle reset, and audit are `02` A15's.
38. **T38 — An instance administrator ends a session but cannot reset a password.** Given an instance administrator
    and a target with an active session, when the administrator ends it, then it no longer authenticates and its
    connection closes, a durable audit record names actor, account, action, and time without a password, hash, or
    session value, no operation sets, resets, or recovers a password, and unrelated connections stay open.
    *Determinable* (AUTH-12, AUD-1 to AUD-3); which sessions, interface, confirmation, and refusal reporting are
    `02` A19's; audit storage and readers `02` A18's.
39. **T39 — A restore enforces expired edit-history retention.** Given restored history older than and inside the
    retention period, when a restore runs with the clock at the boundary, then expired versions are not visible
    before exposure, retained ones are, and the correction is recorded. *Blocked by* `O6g` for how the period is
    computed and evidenced; outcome fixed by MSG-3, MSG-8.
40. **T40 — A restore invalidates every restored session and invitation and requires sign-in.** Given a backup with
    an active session and an outstanding invitation, when the restore completes, then no pre-restore session
    authenticates, no restored invitation is accepted even if used, expired, or revoked after the backup, every
    account must sign in, and the invalidation is recorded. *Blocked by* `O6g`; outcome fixed by MSG-8.
41. **T41 — A restore documents the credential rollback it cannot fix.** Given an account that changed its password
    after the backup, when the restore completes, then the procedure and documentation state that the earlier hash
    is in force and a superseded password may authenticate, and no reset, forced change, notification, or
    re-authentication is presented as approved. *Determinable* for the statement (MSG-9); handling is `O6j`.
42. **T42 — The operator command appoints and removes instance-administrator authority subject to the invariant.**
    Given an account and a server, when the command appoints the account, then the authority is in force; when it
    tries to remove it while the account is the server's only member administrator, the removal is refused and the
    authority remains; no in-product route or registration grants or removes it. *Blocked by* `02` A10 and `O9f` to
    `O9i`; action and refusal fixed by ADM-8, ADM-9.
43. **T43 — An audited action fails when its audit record cannot be written.** Given an audited administrator action
    (DM read, previous-version read, another member's message deletion, server recovery, or session ending) and an
    audit store forced to fail, when the action runs, then it fails and reports failure; a completed action without
    its record is impossible. *Determinable* (AUD-4); the coupling mechanism is `O7g`.

## Acceptance criteria

- [ ] Both packages build from one clean checkout, offline given a prepared cache; neither artifact nor its build log
  contains a credential, test secret marker, or deployment configuration.
- [ ] The backend package carries the application, the migration chain, and the deterministic schema artifact;
  generated TypeScript meets API-1; no runtime schema check rejects a client, and an older client keeps working
  (API-2).
- [ ] Publishing is an explicit action using no committed credential; no package name is reserved or published by
  this specification.
- [ ] Configuration validates as a whole; unknown and malformed values are reported; a missing security-relevant
  value never widens access or removes a limit; secrets are supplied separately and redacted in inspection output.
- [ ] No configuration key is asserted before its policy is answered; a new key's values and default are recorded in
  the same change and checked against keys in use.
- [ ] Invitation codes satisfy SRV-12 and SRV-13 in every log, access log, error body, crash report, metric label,
  audit record, and backup.
- [ ] A supported deployment matches OPS-2; the proxy forwards the upgrade and `Origin` unchanged; origins come only
  from configuration (WS-3 to WS-6); each rate-limit domain counts a trusted-proxy-established source with a safe
  default the operator can override (AUTH-14).
- [ ] Sessions, cookies, CSRF, handshake, and revalidation match AUTH-6 to AUTH-8 and WS-1 to WS-9; a password change
  and an administrator session ending behave per AUTH-11 and AUTH-12.
- [ ] Setup and the instance-administrator lifecycle are operator commands per AUTH-13, ADM-8, and ADM-9; no default
  credential is shipped.
- [ ] No self-service reset or recovery and no administrator credential reset is introduced (AUTH-10, AUTH-12).
- [ ] The runtime database role cannot change schema, and the migration role does not serve traffic.
- [ ] Once `O4` is answered, the chain is ordered, recorded, serialized, and applied once; a failed migration does
  not advance the version; the backend refuses a mismatched schema if `O4e` adopts it; the tool and mode (`D2`) are
  recorded with pinned dependencies.
- [ ] Rollback is documented as package rollback plus a restore with its data-loss boundary, passing MSG-8 (OPS-3).
- [ ] Destructive schema changes follow the policy `O4c` approves.
- [ ] Logs are structured, correlated, and free of secrets, invitation codes, and content; readiness reports
  database, schema version, and restore gate; delivery lag and queue depth are observable; metrics carry no content
  and no unbounded labels; AUD-1 actions write records meeting AUD-2 to AUD-4.
- [ ] Backups are consistent, encrypted, access-controlled, off-host, and expire at the 90-day default unless `01`
  Q16 changes configurability; a backup is the only approved place deleted content may remain (MSG-5).
- [ ] A restore runs in quarantine with no service-user route, completes MSG-8 with recorded verification, refuses
  and stays unexposed on any ledger or correction failure, and documents the MSG-9 rollback as unresolved; no other
  external durable store is approved (ARCH-3).
- [ ] The event log's backup scope and deletion treatment are stated by the approved answer, and a restored log does
  not resurrect deleted content.
- [ ] Measured limits are documented for a stated environment; queues and pools are bounded and visible; no scaling,
  replica, broker, shared cache, Dragonfly, or Ceph S3 assumption is introduced.
- [ ] Upgrades are operator-initiated, backend first, with a verified backup before any migration, WebSocket draining,
  and a stated rollback; no auto-update.
- [ ] Operational failures are reported without secrets or internal detail, and a refused operation changes no state.
- [ ] Frontend extension v1 meets EXT-2; the remaining extension details stay with area 7.
- [ ] `D1` and `D2` are chosen within their constraints and recorded with pinned dependencies; no delegated choice
  changes an approved property.
- [ ] No command, pin, package name, registry, image, proxy product, backup product, or monitoring stack is asserted
  by this document or by an implementation citing it as approved.

## Out of scope

- Registration, sign-in, sign-out, remaining session and CSRF mechanics, the password-change operation, the
  session-ending interface, handshake refusal reporting, origin comparison, closure propagation and close code, and
  the expiry-only case (area 2; A1, A15, A19, A20 to A23, A25, A26).
- The role catalogue, permission names, appointment and demotion operations, the recovery mechanism, and
  live-connection enforcement (area 3; R1 to R6).
- Event ordering, delivery, event-log retention values, event payload details beyond RT-4, ledger contents, and
  Markdown rendering and its renderer (area 4; M1 to M6).
- HTTP paths, methods, status codes, error envelopes, pagination, WebSocket frames, and generated type shapes
  (area 5; S1 to S6); split-origin and CORS contract details (`05` S6).
- Extension points, manifest format, the navigation contract, compatibility within v1, and distribution (area 7).
- Federation protocol, discovery, identity mapping, and trust (area 8).
- File uploads, voice, video, horizontal scaling, runtime plugins, GitLab SSO, and adopting Dragonfly or Ceph S3
  (ARCH-2, ARCH-6, ARCH-7).
- Business continuity targets, legal retention, and organizational incident response beyond the stated defaults and
  required operator procedures.
- Choosing a hosting provider, OS package, container image, proxy product, backup product, monitoring product, or
  secret manager.

## Open questions

Only the user resolves these. The prefix `O` distinguishes them from `Q`, `A`, `R`, `M`, and `S` in other documents.
This document stays `proposed` while any remains unanswered.

| # | Area | Blocks implementation? |
| --- | --- | --- |
| O1 | Package identities, versioning, publication | yes for a publishable release artifact |
| O2 | Configuration surface | yes for any configurable feature |
| O3 | Proxy and TLS operation | yes for a supported deployment |
| O4 | Migration-chain mechanics | yes before the schema can change |
| O5 | Backup | yes before a live instance holds data |
| O6 | Restore ledger, pre-exposure corrections, exposure gate | yes before a restore can be trusted |
| O7 | Observability and audit policy | no for a first development deployment; yes before production |
| O8 | Capacity and upgrades | no for development; yes before a production release |
| O9 | Secrets and operator credentials | yes for setup and database access |

### Needs the user

**O1 — Package identities, versioning, and publication** (OPS-1 defers these)

- **O1a** — What are the backend PyPI distribution name and the frontend npm package name, and which registry scope
  and owner publish them?
- **O1b** — Do the two packages share one release version, or version independently with a recorded contract
  version? (Independent matches builds produced apart; shared makes skew obvious but couples changes.)
- **O1c** — What does the frontend npm package contain: prebuilt assets only, source for build-time extension, or
  both? (Prebuilt-only must still allow EXT-2.)
- **O1d** — How is publication authenticated (long-lived token, trusted publishing, other), and is signing or
  provenance required?

**O2 — Configuration surface**

- **O2c** — Which properties may live in the configuration file and which must come only through the secret
  channel (`P8`, `P14`)?

**O3 — Proxy and TLS operation** (OPS-2 fixes the topology)

- **O3a** — Is the supported proxy a documented proxy-agnostic contract the operator implements, or does Concord ship
  a sample configuration for one named proxy product; and does Concord document or automate certificate management?
- **O3d** — Does a loopback (non-TLS) development mode exist, and if so how is it gated so it is never a supported
  deployment (AUTH-7)?
- **O3e** — What Content Security Policy does the deployment serve, and is it set by the proxy or the backend?
- **O3g** — May the backend also terminate TLS itself, or is TLS only at the proxy?

Health-check exposure at the proxy is answered with `O7b`.

**O4 — Migrations**

- **O4c** — Must every destructive schema change be expand-and-contract across two releases, and when, if ever, is a
  single-release irreversible step allowed (`P30`)?
- **O4e** — Does the backend refuse to serve when the database schema is older or newer than the package expects
  (`P29`), or tolerate some mismatch?

**O5 — Backup**

- **O5a** — What backup mechanism, type (logical, physical, or point-in-time recovery), and schedule does the first
  release support?
- **O5b** — What encryption and access control are required for backups, and where must they be stored (`P40`)?
- **O5c** — How is a backup verified, and how often is a restore drill run, against what data (`P44`)?
- **O5d** — What RPO and RTO does the first release target?
- **O5e** — Who may take a backup?
- **O5f** — How is the 90-day backup expiry enforced and evidenced (`P41`)?

**O6 — Restore deletion ledger, pre-exposure corrections, and exposure gate** (DOC-2 does not delegate the ledger's
contents or verification; MSG-7 and MSG-8 fix the properties). Candidate shapes: a separate append-only ledger in a
protected external store, or a protected export of a database-resident record kept outside the restore boundary.

- **O6a** — What does the deletion ledger record, and how is a deletion after a backup recorded and found?
- **O6b** — What storage technology and location hold the ledger, and what mechanism protects it independently of
  the database and its backups?
- **O6c** — How is the ledger's retention derived from backup retention and enforced?
- **O6d** — What verification scheme and evidence establish the ledger's integrity and coverage and the reapply's
  completion?
- **O6e** — In what order do the reapply and the other MSG-8 steps run, and how are concurrent writes or races during
  the reapply handled?
- **O6f** — How are quarantine and the exposure gate enforced (network boundary, process state, or both)?
- **O6g** — What evidence shows that a restore completed edit-history retention, session invalidation, and
  invitation invalidation? How they are carried out, including how the period is computed at restore time, is
  delegated (`04` M4h; ADR 0017).
- **O6h** — Who may authorize a restore?
- **O6i** — Is a restore audited, and with what fields?
- **O6j** — How is a password changed after the backup (MSG-9) safely handled and communicated to affected users?

**O7 — Observability and audit policy**

- **O7b** — Are health and readiness endpoints public, authenticated, or network-restricted?
- **O7d** — What is the retention period and default for ordinary logs?
- **O7e** — How long are audit records retained, and who may read them (not delegated, DOC-2; with `02` A18)?
  Storage is PostgreSQL (AUD-5).
- **O7f** — What is the full audit field set beyond AUD-2, and are refused attempts recorded?
- **O7i** — Is proxy-level access logging permitted at all, given SRV-13 (`P22`)?

**O8 — Capacity and upgrades**

- **O8a** — What supported concurrent users, HTTP request rate, WebSocket connections, message rate, and latency
  does the first release target (`P46`)?
- **O8b** — Is downtime acceptable for an upgrade, what is the maintenance window, and how are operators notified of
  releases (`P50`, `P51`)?
- **O8d** — How long may a deployed frontend and backend remain on different releases beyond the additive rule?
- **O8e** — Who authorizes a rollback?

**O9 — Secrets and operator credentials** (DOC-2 does not delegate administrator lifecycle items)

- **O9a** — Where do secrets come from (environment, mounted file readable only by the service account, secret
  manager), and is a secret manager integrated in the first release?
- **O9b** — What is the rotation procedure for secrets, and does rotation require a restart?
- **O9c** — Is the database split into a least-privilege runtime role and a separate migration role (`P15`), and
  what grants does each hold?
- **O9e** — How does the setup command obtain and deliver the first administrator's credential, and what happens
  when it is lost (`02` A9, A10)?
- **O9f** — How does the instance-administrator lifecycle command identify the target account, and does it run
  against a live or a stopped deployment?
- **O9g** — Does removing instance-administrator authority end that account's sessions immediately?
- **O9h** — Are instance-administrator appointment and removal audited, and how?
- **O9i** — How do the setup and lifecycle commands behave on a re-run or an interrupted run?

### Delegated to the implementer (DOC-2)

- **D1** — OpenAPI-to-TypeScript generator, version, and command, within API-1.
- **D2** — Migration tool and whether migrations run automatically or as an explicit operator step, within OPS-3.
  (Formerly within O4.)

### Delegated by ADR 0017

Delegated under DOC-2 (ADR 0017). Each choice must meet the constraint stated with it and is recorded with the
implementation's pinned dependencies.

- **O2a** — Configuration file format, top-level key namespace, and source precedence, within `P8`, `P11`, `P13`.
- **O2b** — Whether an unknown key or invalid non-origin value stops the process or refuses only the affected
  feature, within `P8`–`P10` (reported and fail-closed either way).
- **O2d** — Operational error identifier names in "Errors".
- **O3c** — Proxy WebSocket idle-timeout and keepalive values, within `P21` and area 4's keepalive decision.
- **O4a** — How the applied migration version and checksums are recorded, within `P25`.
- **O4b** — The migration serialization lock, within `P27`.
- **O4d** — How a non-transactional migration is declared, within `P28` (partial state requires restore).
- **O4f** — How build-time extension migrations join the chain, within `P32` and EXT-5.
- **O7a** — Log format, sink, and the redacted configuration-inspection output, within `P13`, `P33`.
- **O7c** — Whether a metrics backend is integrated, and metric names and units, within `P36`, `P37`.
- **O7g** — The mechanism coupling an audit record to its action (one transaction or coordinated write), within
  AUD-4 and depending on `O7e`.
- **O7h** — Application and proxy access-log configuration that keeps invitation codes out of logs, within SRV-13
  (mechanism with `01` Q7).
- **O8c** — WebSocket drain bound on shutdown and the client reconnect signal, within `P49` and area 4.
- **O9d** — Database role names, within `O9c`'s approved model.

Partly answered by ADR 0016 and dropped from these questions: whether a version identifies a breaking contract
change (API-2: a non-additive change needs a new contract version); the migration tool and application mode (D2).
No `O` question is fully answered by ADR 0016.

## Dev plan

Stages are provisional, and a stage that depends on an unanswered question stays blocked; its work and tests are
fixed here so the answer does not require redesign. `O1` gates a publishable artifact; `O2` and `O9` gate
configuration and startup; `O3` a supported deployment; `O4` schema change; `O5` and `O6` a live instance with data;
`O7` and `O8` production operation.

1. **Package skeleton and build boundary.** Package definitions, the schema artifact step, committed generated
   TypeScript and the CI drift check (`D1`), the artifact-content rule, the version record, and the frontend
   extension v1 build input (EXT-2). No publishing. Tests T1 to T3. `O1` decides names and versions before a release
   artifact; the manifest and navigation contract are area 7's.
2. **Configuration and startup validation.** Single validation path, non-secret and secret sources, precedence and
   unknown-key rules, redacted inspection, and fail-closed defaults for the origin entry, the three rate-limit
   domains (trusted-proxy source; implementer-chosen safe defaults recorded with the implementation), and required
   values. No key before its policy. Tests T4 to T6, T9, T33. Trusted-proxy settings are `02` A8's.
3. **Secrets and database roles.** Secret source, runtime and migration roles, rotation, the setup command's
   credential path with no shipped value, and the lifecycle command with the ADM-9 refusal. Tests T10, T25, T26,
   T32, T42. Blocked by `O9` and `02` A10.
4. **Migration chain and schema contract.** Ordered chain, recorded version, serialization, failure behaviour, the
   mismatch refusal if `O4e` adopts it, the expand-and-contract rule, and rollback-as-restore through MSG-8; tool
   and mode recorded (`D2`). Tests T11 to T14, T31. Blocked by `O4`, not by the tool.
5. **Deployment topology and proxy contract.** Single public origin, TLS listener, private backend interface, static
   frontend serving, upgrade and `Origin` pass-through, the trusted-proxy chain, idle-timeout rule, access-log and
   `Referer` handling for invitation codes, prompt closure of revoked sessions' connections (including password
   change and administrator session ending), and the loopback gate. Tests T7, T8, T29, T30, T34, T37, T38. `O3`
   decides the proxy; trusted-proxy settings are `02` A8's.
6. **Observability.** Structured correlated logs, the auth and operational event set, liveness and readiness,
   delivery-lag and queue signals, the no-content metric rule, and AUD-1 records meeting AUD-2 to AUD-4. Tests T20,
   T21, T28, T43. `O7` decides sinks, exposure, and audit policy.
7. **Backup and restore gate.** Consistent encrypted backups, expiry at the default, quarantine restore, the MSG-8
   steps with checkable verification evidence, the ledger's independent protection, the documented MSG-9 rollback,
   and the fail-closed gate. Tests T15 to T19, T27, T36, T39 to T41. `O5`, `O6`, and `04` M4 gate the mechanisms;
   no restore is called complete before they are settled.
8. **Capacity, upgrades, and acceptance.** Measured-limits document, backend-first upgrade with a verified backup,
   the additive-compatibility check, WebSocket draining, rollback-as-restore, and the full acceptance pass. Tests T22
   to T24 and the acceptance criteria. Blocked by `O8`.

Only the user's separate request starts implementation, and this document cannot become `active` until every open
question is answered and its stages are complete.
