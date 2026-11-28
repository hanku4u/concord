---
status: proposed
description: Specifies the proposed first-release packaging, configuration, secrets, deployment topology and proxy contract, operator commands, migration, observability, backup, deletion ledger and restore mode, capacity, and upgrade surface.
---

# 06 Packaging, configuration, deployment, and operations

## Purpose

This document covers area 6 of the planned specification set, "Packaging and operations": how the backend PyPI
package and the deployable frontend npm package are built and distributed, how an operator configures an instance
and supplies secrets, where TLS and WebSocket proxying sit, which operator commands exist, how migrations and
upgrades run, what an operator can observe, how backups, the deletion ledger, and restore mode avoid exposing
deleted content, and what capacity the first release targets. It applies
`docs/adr/0016-consolidated-first-release-decisions.md` and the answers in
`docs/adr/0020-answers-to-remaining-first-release-questions.md`, and builds on the proposed `01` to `05`. It
authorizes no implementation or deployment (DOC-1).

The operator commands named here (`concord setup`, `concord admin grant|revoke`, `concord account …`,
`concord restore`, `concord ledger prune`) come from ADR 0020. No package pin, registry account, image, or
configuration key is selected here; key names are delegated (`O2a`). The repository has no build files, dependency
manifest, or lockfile, and this document adds none.

### How statements are classified

ADR 0016 decisions are cited by ID and not restated; ADR 0020 answers are cited as "ADR 0020 <ID>" and are
accepted decisions. `P<n>` is this document's proposal; where an ADR 0020 answer fixes it, the proposal says so and
may be cited as decided. `O<n>` is a question of this document (all first-release ones are now answered), `D<n>` a
delegated choice (DOC-2). `Q`, `A`, `R`, `M`, and `S` IDs belong to `01` to `05`.

## Scope

In scope: building and distributing the two packages; the configuration surface's shape, precedence, validation,
and secret handling; the deployment topology, the proxy contract, the CSP, and the TLS and WebSocket boundary; the
operator command-line surface; PostgreSQL migrations and the schema-version contract; logging, health, metrics, and
audit placement; backup scope and retention, the deletion ledger, restore mode and its pre-exposure steps; capacity;
and upgrade and rollback.

Federation and horizontal scaling are separate later work (ARCH-7); nothing here is a federation design. The full
out-of-scope list is under "Out of scope".

## Terms

| Term | Meaning |
| --- | --- |
| **Backend package** | The FastAPI backend distributed as a PyPI package (`concord-server`, working name); PyPI is not the only way it is run (OPS-1; ADR 0020 O1a). |
| **Frontend package** | The Vue frontend published as a deployable npm package (`@concord-chat/web`, working name) the operator may extend (OPS-1; ADR 0020 O1a). |
| **Deployment** | One instance: one backend process, its PostgreSQL database, the frontend build served to users, the deletion ledger, and the operator's configuration and secrets. |
| **Operator** | The person who controls a deployment: supplies configuration and secrets, runs the `concord` commands and migrations, takes backups, and decides when to restore or roll back. Not an in-product role. |
| **Service user** | A person or client using the running instance through its HTTP and WebSocket surface. |
| **Configuration surface** | The operator-settable properties, their keys, accepted values, defaults, and sources. |
| **Secret** | A value that grants access or authenticates: database passwords, model-provider and agent service credentials, keys, the setup password at entry, a session cookie value in transit, later SSO client secrets. Password hashes and session digests are sensitive stored data, not secrets that authenticate on their own. |
| **Migration** | A versioned schema change applied to PostgreSQL, shipped with the backend package. |
| **Backup** | A Concord-controlled copy of PostgreSQL durable state, event-log rows included (ARCH-3; MSG-5; RT-8). The deletion ledger is separate durable state, not content (MSG-7). |
| **Restore** | Bringing backup data back into a deployment with `concord restore`. Not a product action and has no HTTP route (`05`, "Deleted content"); must pass MSG-8 before exposure. |
| **Restore mode** | The backend state during a restore: all user HTTP and WebSocket traffic is refused with `503` while the ADR 0020 M4d steps run (formerly "quarantine"). |
| **Exposure** | The moment a deployment accepts service-user HTTP requests or WebSocket connections. A process being up is not exposure. |
| **Deletion ledger** | The external, append-only, hash-chained JSON-lines record of post-backup deletions and password changes (MSG-7; MSG-12; ADR 0020 M4b). |
| **Restore receipt** | The record of what a restore applied: per-step counts and the ledger sequence range, stored in the restored database (ADR 0020 M4c, O6g). |
| **Development mode** | An explicitly enabled, loopback-only mode that permits plain `http` for loopback origins (ADR 0020 O3d). Never a supported deployment. |
| **Delegated choice** | An implementation choice under DOC-2. This area owns `D1` and `D2` ("Delegated choices"). |
| **Readiness** | Whether the deployment can serve: database reachable, schema at the expected version, not in restore mode. |
| **Upgrade** | Replacing the backend and frontend packages of one release, with or without a migration. |

## Governing decisions

- Architecture: ARCH-1 (repository split), ARCH-2 (one process, no broker or cache), ARCH-3 (PostgreSQL plus the
  ledger exception), ARCH-4, ARCH-5, ARCH-6 (scope), ARCH-7 (later work).
- Packaging and contract: OPS-1 (PyPI and npm), API-1 (generated TypeScript, CI drift), API-2 (`/api/v1`
  additive), API-3 (cursor pagination), EXT-1 to EXT-5 (build-time extensibility, frontend v1 floor, backend agent
  interface as the only backend exception), AGT-6 (operator-configured model providers).
- Sessions and credentials: AUTH-2 to AUTH-8, AUTH-10 to AUTH-14, ADM-8, ADM-9.
- Invitations: SRV-11 to SRV-13.
- Messages and restore: MSG-3, MSG-5, MSG-7, MSG-8, MSG-9 as narrowed by MSG-12, MSG-10.
- Real time: RT-1, RT-3, RT-4 (body-free event rows), RT-5, RT-6, RT-8 (event rows in backups).
- Audit: AUD-1 to AUD-5; DM-2 (disclosure).
- Process: DOC-1, DOC-2 (delegation), DOC-3.
- ADR 0020 answers owned here: O1a–d, O2c, O3a, O3d, O3e, O3g, O4c, O4e, O5a–f, O6a–j, O7b, O7d, O7i, O8a, O8b,
  O8d, O8e, O9a–c, O9e–i; used here: A8b–f, A9a, A10a–e, A18a–e, A22a–c, A23a, M2a, M2c, M3a–d, M4a–i, Q7d,
  Q15a, Q16b–d, G19.

### Deployment topology and transport security

OPS-2 (one public origin behind a TLS-terminating reverse proxy, one origin entry, TLS required), ARCH-2, ARCH-3,
ARCH-4, AUTH-5, AUTH-7, WS-1 to WS-9, SRV-13. Operational consequences recorded by this area:

- The proxy must pass the WebSocket upgrade and the request's `Origin` to the backend unchanged (`P20`), because
  the handshake is authenticated and origin-checked before upgrade with the session cookie (WS-1, WS-2, WS-5).
- A revoked or ended session's connections close at once and the 30-second revalidation stays as a safety net
  (WS-8); an expiry detected by revalidation closes the connection within 30 seconds with the same close code
  (ADR 0020 A23a); a lost resource authorization filters only that resource (WS-9; RT-5; RT-6).
- Access logs must not become a credential store; invitation codes travel only in the URL fragment, so proxy
  access logging is allowed (`P22`; ADR 0020 Q7d, O7i).
- The rate-limit source is the rightmost `X-Forwarded-For` address that is not a configured trusted proxy (AUTH-14;
  ADR 0020 A8c).

### Data, migrations, and operations

OPS-3 (forward-only, rollback is a restore through MSG-8), ARCH-3, RT-4, RT-8. The event log is internal to one
deployment and is not the message archive: purging it must not delete messages, and deleting a message must not be
assumed to purge it (ARCH-7; `04` P1, P10). Event rows are kept 7 days (configurable, at least 1 day), are included
in backups and follow backup retention, and carry no body (ADR 0020 M3a, M3c, M4g). With one backend process,
concurrent migration runs are not a normal state, but an interrupted migration and a restart are. Capacity targets
are ADR 0020 O8a (`P46`).

## Proposals

### Build and publication

**P1 — Both artifacts build from one clean checkout without contacting a public registry.** A backend build
produces the installable package and the OpenAPI schema artifact; a frontend build consumes that artifact and
produces the deployable package. Dependency resolution uses a pre-populated local cache or an operator-controlled
index. No build tool or pin is selected.

**P2 — The backend package carries everything a deployment needs to run, migrate, and operate:** application code,
schema migrations, the deterministic schema artifact (`05` P16), and the `concord` command-line entry point
(`P52`); no test fixtures, development credentials, example secrets, or environment-specific configuration.

**P3 — The frontend package carries both prebuilt assets and the source with a build scaffold** (decided, ADR 0020
O1c), so a deployment without extensions uses the assets and one with extensions rebuilds (EXT-2). It also carries
the committed generated output (`05` P17); whether that output records a schema version or hash is `05` S4's.

**P4 — Generated types are checked in CI, and runtime compatibility is additive.** API-1 and API-2 apply (`05`
P14, P18). The deployment does not reject a client because its generated schema differs. The generator is `D1`;
output location is `05` S4's.

**P5 — Publication is an explicit CI action, never a build side effect.** Building does not publish. The project's
CI publishes both packages through trusted publishing (OIDC) with provenance attestations; no long-lived publish
token exists (decided, ADR 0020 O1a, O1d). Names are confirmed available at first publication.

**P5a — Both packages share one release version; the API contract version (API-2) is separate** (decided, ADR 0020
O1b). The backend reports its release version (`P48`).

**P6 — Build-time extensions are included where the operator builds, not loaded later.** Trusted code is added to
the build inputs (EXT-1, EXT-5); frontend extensions use the v1 manifest and navigation point (EXT-2). The build
refuses a frontend extension built against an incompatible interface version and records every extension's name
and version in a build manifest (ADR 0020 E5a). Manifest, contract, and distribution are area 7's.

**P7 — No secret or user data crosses the build boundary.** Build logs, artifacts, and package metadata contain no
database credential, provider credential, setup password, session value, customer content, or deployment-specific
origin list. A fixture that needs a credential uses an obviously test-only value that is not packaged.

### Configuration surface

**P8 — One validated configuration surface, with secrets supplied separately.** Non-secret settings enter through
one operator-controlled surface; secrets enter only through mounted files or environment variables that the
configuration names by path or variable (`P14`; ADR 0020 O2c). The backend validates the whole surface at startup
and reports every missing or malformed value. An invalid origin configuration stops the process (ADR 0020 A22c);
for other values, process-versus-feature scope is `O2b`; a missing security-relevant value never widens access
(`P9`).

**P9 — Missing security-relevant configuration never means "permit" or "unlimited".** A missing origin list
refuses handshakes (WS-4). A missing rate-limit setting falls back to the documented safe default, never to no
limit (AUTH-14; `02` P37). Outside development mode the backend refuses to start with no trusted proxy configured
(ADR 0020 A8d). A forwarding header not attributable to a configured trusted proxy never chooses the rate-limit
source; a missing, malformed, or all-trusted `X-Forwarded-For` falls back to the socket peer and is logged
(ADR 0020 A8c). A missing database connection or setup state refuses the affected operation.

**P10 — Unknown configuration keys are rejected, not ignored.** Whether an unknown key stops the process or is
reported while the rest starts is `O2b`; either way it is reported.

**P11 — Precedence is total and documented.** If more than one source exists, precedence is documented and the
secret channel wins over any non-secret copy (`O2a`).

**P12 — Keys are named with their policy.** The "Configuration" table lists each property, its default, and its
accepted range from ADR 0020. The implementation names the keys under `O2a` and records them in this table in the
same change, checked against keys in use. No key is in use today.

**P13 — The surface is inspectable without exposing secrets.** An operator can see the values in effect and which
defaults applied, with secrets redacted. It never prints a secret, session value, password hash, or digest.

### Secrets and operator credentials

**P14 — Secrets are supplied at run time from mounted files or environment variables, and never committed or
packaged** (decided, ADR 0020 O2c, O9a). This covers database passwords, model-provider and agent service
credentials (AGT-6), and any keys; there is no secret-manager integration. A secret is not stored in the repository,
package, configuration file, build output, log line, error body, or crash report (AUTH-4; `02` P30). Rotating a
secret requires a restart, and the operator documentation describes the procedure (ADR 0020 O9b).

**P15 — Two database roles (decided, ADR 0020 O9c).** The runtime role may read and write data only and cannot
change schema; the migration role owns the schema and does not serve traffic. Role names are `O9d`.

**P16 — Setup and operator credentials are never defaulted, echoed, or logged.** `concord setup` (AUTH-13) reads the
password from a non-echoing prompt or `--password-stdin`, never a flag or environment variable (ADR 0020 A10b,
O9e). No command ships a default password or logs a credential. Database credentials and any future SSO secret are
rotatable without a schema change.

**P17 — Password hashes and session digests are sensitive stored data, not reusable secrets.** A backup contains
them, so backup access control and encryption (`P40`) cover them. A database reader still cannot present a digest
to authenticate (AUTH-3).

### Operator commands

**P52 — The backend package's `concord` CLI is the only operator command surface,** running against the configured
database with the migration or runtime credentials as each needs. Every command below is decided by the ADR 0020
answer cited; this area owns their packaging, input handling, and refusal reporting.

| Command | Behaviour | Source |
| --- | --- | --- |
| `concord setup --username <name>` | Creates the first instance administrator and marks setup complete in one transaction; an interrupted run leaves nothing and may be re-run; a run after completion is refused. Password per `P16`. | ADR 0020 A10a–c, O9e, O9i |
| `concord admin grant --username <name>` / `revoke --username <name>` | Grants or removes instance-administrator authority; works against a running deployment; revoke is refused where ADM-9 would break; revoke does not end sessions; each is audited with actor "operator". A repeated grant or revoke changes nothing. | ADM-8, ADM-9; ADR 0020 A10d, A10e, O9f–h |
| `concord account reset-password --username <name>` | Sets a random one-time password shown only to the operator, revokes every session, requires a change at next sign-in, clears an M4i lock, audited. | ADR 0020 A9a, M4i |
| `concord account deactivate` / `reactivate` | Deactivation blocks sign-in and ends every session; both audited. | ADR 0020 Q15a |
| `concord restore` / `concord restore --verify-only` | Runs restore mode (`P43`); `--verify-only` checks a backup against a scratch database without exposure. | ADR 0020 M4d, O5c |
| `concord ledger prune` | Deletes ledger entries older than backup retention plus 7 days. | ADR 0020 M4b, O5f |

A lost bootstrap credential is recovered with `reset-password` or by granting another account (ADR 0020 A10c);
editing the database is never the documented path. The migration command is `D2`'s.

### Deployment topology, TLS, and WebSocket proxying

**P18 — The supported shape is OPS-2.** PostgreSQL is reachable only by the backend, on a private interface or a
managed endpoint; no component is exposed publicly except the proxy's TLS listener. The backend never terminates
TLS (decided, ADR 0020 O3g); the operator manages certificates (ADR 0020 O3a).

**P19 — Split-origin or CORS deployment is not part of the first release (OPS-2).** Each staging or preview host is
its own origin entry.

**P20 — The proxy contract (decided, ADR 0020 O3a).** Concord publishes a proxy-agnostic contract and ships an nginx
sample configuration that meets it. The proxy:

1. terminates TLS and serves the frontend build and the CSP (`P20a`) from the one public origin;
2. forwards `/api/v1` HTTP and the WebSocket upgrade to the backend, passing `Upgrade`, `Connection`, and `Origin`
   unchanged; the backend never trusts forwarded headers for origin approval (WS-3);
3. sets `X-Forwarded-For` by appending the peer address, and its address is in the backend's trusted-proxy list of
   IP addresses or CIDR ranges; no other forwarding header is honoured (ADR 0020 A8c);
4. keeps idle WebSockets open per `P21`;
5. exposes liveness and readiness without authentication (`P35`).

Approved origins use `https` on any port, are normalized (lowercase scheme and host, IDNA A-labels, default port
dropped) and compared exactly; a value with a path, query, fragment, userinfo, or more than one origin is malformed
(ADR 0020 A22a, A22b).

**P20a — The CSP is served by the proxy and is exactly ADR 0020 O3e:** `default-src 'self'; script-src 'self';
style-src 'self'; img-src 'self' data:; connect-src 'self' wss://<origin-host>; object-src 'none'; base-uri 'none';
form-action 'self'; frame-ancestors 'none'`. No extension may relax it (ADR 0020 E5b); the sample configuration
sets it.

**P21 — Proxy timeouts do not silently kill an idle authenticated WebSocket.** The idle timeout exceeds the client
keepalive interval or is paired with a keepalive both sides implement. Values are `O3c` with area 4. A proxy
default that closes idle sockets is documented as a deployment requirement.

**P22 — Access logs contain no credential and no invitation code.** Session credentials never travel in a URL
(AUTH-5), and the deployment must not add a query parameter or path segment carrying one. Invitation links carry
the code in the URL fragment, which never reaches a server, so proxy and application access logging are allowed
(ADR 0020 Q7d, O7i). Body logging, if enabled, is off for authentication endpoints, invitation issuance and
acceptance, and the WebSocket upgrade.

**P23 — Development mode is explicit and never a supported topology (decided, ADR 0020 O3d).** It requires an
explicit setting, binds only to loopback, allows plain `http` for loopback origins only, waives the trusted-proxy
startup requirement (A8d), and logs a warning at startup. Enabled with a non-loopback bind address, the process
refuses to start.

**P24 — No CDN, cache, broker, or object store is assumed (ARCH-2).** Object storage with write-once retention is
an allowed ledger location (`P53`), not an assumption; Dragonfly and Ceph S3 are not adopted.

### Migrations

**P25 — The backend package carries an ordered, versioned migration chain.** Each migration is applied once,
recorded in the database with an identifier and a checksum or equivalent marker, and never edited after shipping.
The database records the current schema version. Tool is `D2`; recording representation is `O4a`.

**P26 — A migration is an explicit operator step before the new backend serves traffic.** Take a verified backup,
stop the old process, apply pending migrations with the migration role, start the new backend, then expose it.
Automatic migration on start is not proposed. The mode is `D2`'s choice; this is the proposed choice.

**P27 — A migration run is serialized** by a database or advisory lock (`O4b`) and is idempotent up to the recorded
version: a re-run after an interruption resumes from the last committed migration.

**P28 — A failed migration leaves the database at its previous recorded version or reports exactly where it
stopped.** Each migration is transactional where PostgreSQL allows; one that cannot be must say so (`O4d`), and the
procedure treats its partial state as requiring a restore rather than a retry.

**P29 — The backend refuses to serve against an older or newer schema version (decided, ADR 0020 O4e).** Older:
refuse and report the migration requirement. Newer: refuse rather than assume compatibility. Readiness is false in
both cases.

**P30 — Destructive schema changes use expand-and-contract across two releases (decided, ADR 0020 O4c).** A
single-release irreversible migration is allowed only when the release notes say so and require a pre-upgrade
backup.

**P31 — Rollback is a restore (OPS-3),** authorized by the operator (ADR 0020 O8e). It loses writes after the
pre-upgrade backup and must pass MSG-8 through restore mode.

**P32 — Extension schema changes join the same chain** and are subject to `P25` to `P31` (EXT-5). How extensions
declare migrations is `O4f` with area 7.

### Observability

**P33 — Logs are structured and carry a request or connection identifier,** which also appears in the error body's
correlation field where the contract has one (`05` T12). Logs record the event, outcome, account identifier when
known, and client source, without request bodies, message content, passwords, hashes, session values, or digests
(`02` P35). Ordinary logs are kept 30 days by default (configurable) and carry no content (decided, ADR 0020 O7d).

**P34 — Authentication, authorization, migration, backup, restore, and configuration events are logged.** At
minimum: sign-in success and failure, sign-out, session revocation, setup, registration refusal before setup,
rate-limit refusals, socket-peer fallback of the client source, invitation issuance and acceptance outcomes without
the code, migration start and result, backup start and result, restore start, each restore step's result, the
exposure decision, ledger prune and event-log purge results (ADR 0020 M3d), and configuration validation failure.
Audit records are separate (AUD-1 to AUD-5): the ADR 0020 A18a set, kept 1 year by default (configurable, at least
90 days), read by instance administrators on a read-only page and by operators in the database, with the A18e field
set and "denied" outcomes for refused attempts (ADR 0020 A18c–e). No log line or audit record carries content, a
credential or session value, or an invitation code.

**P35 — Health and readiness are separate, unauthenticated, and return only a status (revised to ADR 0020
O7b).** Liveness reports that the process runs; readiness evaluates database reachability,
schema version, and restore mode but returns only ready or not ready, with no version, count, configuration, or
error string.

**P36 — Delivery lag and queue depth are observable** (`04` P7). Names, units, and form are `O7c`.

**P37 — Metrics carry no user content and no unbounded labels.** Labels may name an endpoint, outcome, event type,
or queue, not an account, channel, message, conversation, or other value that grows without bound.

**P38 — Log and audit retention are the documented defaults in "Configuration",** enforced by scheduled deletion;
neither is silently infinite.

### Backup, restore, and retention

**P39 — Backups cover PostgreSQL durable state and are consistent (decided, ADR 0020 O5a).** The supported minimum is
a daily `pg_dump` in custom format; point-in-time recovery tooling may replace it if it meets the same retention and
protection rules. Event-log rows are included (RT-8). The deletion ledger is not part of this backup (ARCH-3;
MSG-7).

**P40 — Backups are encrypted with an operator-managed key, stored off the database host, and reachable only by the
operator role (decided, ADR 0020 O5b).** Only the operator takes backups (ADR 0020 O5e). No S3, Ceph, or Dragonfly
assumption (ARCH-2).

**P41 — Backup retention is 90 days by default, configurable from 7 to 365 days, and the backup tooling deletes
older backups (decided, ADR 0020 O5f, Q16c; MSG-5).** Expiry is a deliberate deletion with a logged result; the test
uses an injected clock. Ledger retention is backup retention plus 7 days (`P53`). The targets are a recovery point
within 24 hours and recovery within 4 hours (ADR 0020 O5d).

**P42 — Restore is an operator command outside the product, with no product route (decided, ADR 0020 M4f, O6h).**
It is authorized by the operator running `concord restore` with database access; no service user or instance
administrator can trigger it through the API. A server recovery (ADM-11) is an audited product action, not a
restore. On completion the restore writes an audit record into the restored database naming the backup and the
receipt (ADR 0020 O6i).

**P43 — Restore mode never exposes deleted content, and exposure fails closed (decided, ADR 0020 M4d, O6e, O6f).**
`concord restore` starts the backend in restore mode, in which every user HTTP request and WebSocket upgrade is
refused with `503` and readiness is false. No user write can occur while the steps run, in this order:

1. Verify the ledger (`P54`, checks 1 and 2).
2. Reapply every deletion entry after the backup point, skipping cancelled entries (MSG-8 step 1).
3. Enforce edit-history retention: versions whose age, measured from when a newer version replaced them, has reached
   the configured period are removed (MSG-3; ADR 0020 Q16b).
4. Invalidate every session and every outstanding invitation in the restored data, so every account must sign in
   again (MSG-8 steps 3 to 5).
5. Lock every account the ledger shows changed its password after the backup point (MSG-12; ADR 0020 M4i).
6. Verify the result (`P54`, check 3) and write the restore receipt and the audit record.

Restore mode ends only when every step succeeds. If any step fails, including a ledger that is missing, unreadable,
broken, or does not reach back past the backup point, the restore is refused, the deployment stays in restore mode,
and the failing step is reported without content.

**P44 — Backup and restore are tested by restoring (decided, ADR 0020 O5c).** Each backup is checked with
`concord restore --verify-only` against a scratch database; a full restore drill runs every quarter in an isolated
environment and is discarded afterwards.

**P45 — A restored deployment does not resurrect events, content, sessions, invitations, or old passwords.** A
backup is not a replay source (`04` P10). Event rows carry no body (RT-4; ADR 0020 M4g), so a restored event log
cannot supply a deleted body; a client whose cursor falls outside retained rows resyncs over HTTP (ADR 0020 M3a). A
restored active store returns no deleted message, no session or invitation survives (MSG-8), and a password
superseded after the backup can never authenticate again because the account is locked until
`concord account reset-password` (ADR 0020 M4i).

**P53 — The deletion ledger (decided, ADR 0020 M4b, O6a–c).**

- **Format:** an append-only file of JSON lines.
- **Location:** storage separate from the database and from its backups: a different volume or host, or object
  storage with write-once retention.
- **Entry:** sequence number, time, action, target identifiers, and the SHA-256 of the previous entry; never
  content or a hash of a password.
- **Actions:** message deletion, server deletion, password change (account and time only), and cancellation.
- **Write order:** an entry is written and fsynced before its transaction commits; if the transaction fails, a
  cancellation entry is appended; at startup a pending entry whose target still exists in the live database gets a
  cancellation. A crash that loses both the commit and the cancellation deletes rather than reveals.
- **Protection:** the backend appends to the file itself, in append-only mode, on storage where its OS user can
  append but cannot truncate, rewrite, or delete (an append-only attribute or write-once object retention). Only
  `concord ledger prune` removes entries, run as a separate operator account. Restoring the database or handling
  its backups gives no write or delete access to the ledger (MSG-7; ADR 0020 M4b).
- **Head anchoring:** the database periodically records the ledger's head hash, so a restored database names a
  point the ledger must contain.
- **Retention:** backup retention plus 7 days, enforced by `concord ledger prune`.

If the ledger cannot be written, the deletion or password change it would record fails (write-before-commit).

**P54 — Ledger verification (decided, ADR 0020 M4c, O6d).** A restore establishes that (1) the hash chain is
unbroken over the range it uses; (2) the ledger reaches back past the backup's point in time, shown by the head hash
the restored database last recorded appearing in the chain; and (3) after the reapply, no target an applied entry
names exists in the restored data. The restore receipt records the counts from each step and the sequence range
applied, and is stored in the restored database (ADR 0020 O6g).

### Capacity and upgrades

**P46 — The first release targets ADR 0020 O8a and documents measured results against it:** 500 accounts, 200
concurrent WebSocket connections, 50 messages a second at peak, and delivery within 500 ms at p95, on a stated
environment, with database size and backup and restore times measured against the O5d targets.

**P47 — Backpressure is bounded and visible.** WebSocket queues are bounded (`04` P7), database connections come
from a bounded pool, and a pool or queue at its limit is reported through an operational signal. A queue that
overflows closes the connection with the "resync required" close code, and the client resyncs over HTTP (ADR 0020
M2c).

**P48 — The frontend and backend of one release are deployed together, after a backup and any migration (revised to
ADR 0020 O8d).** The operator takes and verifies a backup, stops the backend, migrates, starts the new backend,
verifies readiness, and deploys the matching frontend. The backend reports its release version; a frontend whose
release differs shows a "please reload" banner, and nothing is refused. An older generated client keeps working
(API-2; `P4`).

**P49 — WebSocket connections are drained on shutdown.** Graceful shutdown stops accepting connections, tells clients
to reconnect, and closes them after a bounded interval (`O8c`) or when they disconnect. Committed events stay in
PostgreSQL, and a reconnecting client replays from its own cursor or resyncs (ADR 0020 M2a; RT-3).

**P50 — Upgrades are operator-initiated; there is no auto-update.** Security fixes follow the same path. An upgrade
may involve a few minutes of downtime, and releases are announced through the changelog (decided, ADR 0020 O8b).

**P51 — Rollback is package rollback plus a data restore, with a stated data-loss boundary (OPS-3).** The operator
authorizes it (ADR 0020 O8e); the documentation states the boundary before an upgrade, and the backup is verified
before migration starts. No zero-downtime upgrade is offered.

## Open risks and requirements

Risks the decided mechanisms must still be shown to meet. None is a guarantee.

### Risk 1 — The deletion ledger must actually be independent and complete

- **Fixed:** MSG-5, MSG-7, MSG-8, MSG-12, ARCH-3; mechanism `P53`, `P54` (ADR 0020 M4b, M4c).
- **Residual:** an operator who places the ledger on the database volume or lets the database host's accounts write
  it defeats MSG-7; the head-hash anchor proves coverage only as far back as the last anchor before the backup.
- **Requirements:**
  - A deletion recorded after backup B is discoverable when B is restored, even if every database copy predates it.
  - Retention covers every restorable backup (backup retention plus 7 days).
  - A truncated or broken chain is a refusal, never an empty correction set.
  - The receipt and audit record are retained in the restored database.
  - The ledger holds deletion and password-change facts only, and approves no other external store.
- **Owner:** this area, with `04` M4.

### Risk 2 — Exposure must fail closed, including when verification cannot run

- **Fixed:** MSG-8, WS-4; restore mode (`P43`; ADR 0020 M4d).
- **Requirements:**
  - Restore mode accepts no service-user HTTP request and no WebSocket upgrade; it returns `503` and readiness is
    false.
  - The gate is enforced by the backend process state, not by a UI flag or convention.
  - A missing or failed step is a refusal, never a warning followed by exposure.
  - A fresh deployment missing required configuration reports unready and refuses the affected traffic.
  - The exposure decision is logged and audited (`P34`, `P42`).
- **Owner:** this area.

### Risk 3 — The event log in backups

- **Fixed:** ARCH-7, RT-1, RT-4, RT-8; ADR 0020 M3a–d, M4g.
- **Requirements:**
  - Event rows are in backups (RT-8), body-free, and follow backup retention.
  - A restored log is never a source of deleted content or a bypass of the active store's deletion state (`04` P11).
  - A client whose cursor predates retained rows resyncs over HTTP; purges are logged, not audited.
- **Owner:** `04` M3, M4, with this area.

### Risk 4 — Proxy configuration and WebSocket correctness

- **Fixed:** OPS-2, AUTH-7, WS-3 to WS-6, AUTH-14; the proxy contract, CSP, and trusted-proxy rule (`P20`, `P20a`;
  ADR 0020 O3a, O3e, A8c, A8d, A22a–c).
- **Requirements:**
  - No supported deployment sends a password, session credential, or handshake over plain HTTP; development mode is
    loopback-only.
  - The proxy forwards `Upgrade`, `Connection`, and `Origin` unchanged; approval is configuration, never a
    forwarded header.
  - A forwarding header from a non-trusted source is never authoritative, and a client cannot mint a fresh key per
    attempt.
  - Operator documentation names the one origin to configure, states that a staging or preview host needs its own
    entry, and says split-origin is not supported.
- **Owner:** this area, with `02` A8, A22 and `05` S6.

### Risk 5 — Operator credentials and secret handling can undo the authentication design

- **Fixed:** AUTH-4, AUTH-13, ADM-8, ADM-9; `P14` to `P16`, `P52` (ADR 0020 A9a, A10a–e, O2c, O9a–i).
- **Requirements:**
  - No default or example credential is packaged, committed, or documented as usable.
  - The runtime role cannot change schema; the migration role does not serve traffic.
  - Secrets come only from named files or environment variables and are absent from artifacts, logs, error bodies,
    and crash output.
  - `admin revoke` refuses a removal that would violate ADM-9.
  - The one-time password from `reset-password` is shown only to the operator and never logged.
- **Owner:** this area, with `02` A9, A10, A19.

### Risk 6 — Package names may be unavailable

- **Fixed:** OPS-1, EXT-1; working names and trusted publishing (ADR 0020 O1a–d).
- **Requirements:**
  - No name is reserved, registered, or published as part of this specification.
  - Availability of `concord-server` and `@concord-chat/web` is confirmed at first publication; a substitute needs a
    new decision.
  - No publication credential is committed or embedded (`P5`).
- **Owner:** this area.

### Risk 7 — Audit durability and invitation storage add operational obligations

- **Fixed:** AUD-1 to AUD-5, SRV-11 to SRV-13, AUTH-14; ADR 0020 A18a–e, Q7b–d.
- **Requirements:**
  - An audit record survives a restart and is not satisfied by a log line; the action fails if its record cannot be
    written (AUD-4).
  - No artifact, backup, log, error body, crash report, metric label, or audit record contains a usable invitation
    code; only its SHA-256 digest is stored.
- **Owner:** `02` A18 and this area for audit; `01` Q7 for invitations.

## Configuration

Key names are delegated (`O2a`, `P12`) and recorded here in the change that names them. Defaults and ranges are
fixed by the cited decisions.

| Property | Policy owner | Top-level key | Default when missing | Accepted values / status |
| --- | --- | --- | --- | --- |
| Approved origin | `02` A22 | not named (`O2a`) | none; handshakes refused | one `https` origin, normalized and compared exactly; invalid stops the process (ADR 0020 A22a–c) |
| Trusted proxies | `02` A8 | not named (`O2a`) | none; startup refused outside development mode | list of IP addresses or CIDR ranges; only `X-Forwarded-For` (ADR 0020 A8c, A8d) |
| Development mode | this area | not named (`O2a`) | off | explicit on; loopback bind only, else startup refused (ADR 0020 O3d) |
| Registration rate limit | `02` A8 | not named (`O2a`) | safe default per client source, 1-hour window | configurable, never unlimited (AUTH-14; ADR 0020 A8b) |
| Sign-in rate limit | `02` A8 | not named (`O2a`) | safe defaults per client source and per username, 15-minute window | as above |
| Invitation acceptance rate limit | `01` Q7, `02` A8 | not named (`O2a`) | safe defaults per client source and per account, 15-minute window | as above |
| Invitation issuance limit | `01` Q7 | not named (`O2a`) | 20 per account per hour | configurable (ADR 0020 Q7i) |
| Session lifetime | `02` A1 | fixed | 30-day absolute, 7-day idle | AUTH-6 (not configurable) |
| Concurrent sessions per account | `02` A6 | not named (`O2a`) | 10; the 11th sign-in revokes the oldest | ADR 0020 A6a |
| Argon2id parameters | `02` A7 | not named (`O2a`) | 64 MiB, 3 iterations, parallelism 1 | never below 19 MiB and 2 iterations (ADR 0020 A7c) |
| Previous-version retention | `01` Q16 | not named (`O2a`) | 90 days | 1–3,650 days (MSG-3; ADR 0020 Q16b) |
| Backup retention | `01` Q16 | not named (`O2a`) | 90 days | 7–365 days (MSG-5; ADR 0020 O5f, Q16c) |
| Backup schedule and type | this area | operator tooling | daily `pg_dump`, custom format | or PITR meeting the same rules (ADR 0020 O5a) |
| Backup encryption key and location | this area | secret channel | none; required | operator-managed key; off the database host (ADR 0020 O5b) |
| Deletion ledger location | this area | not named (`O2a`) | none; deletions refused | separate volume or host, or write-once object storage (ADR 0020 M4b) |
| Ledger retention | this area | derived | backup retention plus 7 days | not separately configurable (ADR 0020 M4b) |
| Event-log retention | `04` M3 | not named (`O2a`) | 7 days | at least 1 day (ADR 0020 M3a) |
| Per-connection queue bound | `04` M2 | not named (`O2a`) | delegated | overflow closes with "resync required" (ADR 0020 M2c) |
| WebSocket session revalidation interval | `02` A23 | fixed | at least every 30 seconds | WS-8; ADR 0020 A23a |
| Ordinary log retention | this area | not named (`O2a`) | 30 days | configurable (ADR 0020 O7d) |
| Audit retention | `02` A18 | not named (`O2a`) | 1 year | at least 90 days (ADR 0020 A18c); storage PostgreSQL (AUD-5) |
| Database connection and pool | this area | not named (`O2a`) | none; required | runtime and migration roles (ADR 0020 O9c) |
| Secrets (database passwords, provider and agent credentials, keys) | this area | file path or variable name | none; required where used | mounted file or environment variable only (ADR 0020 O2c) |
| Instance display name | `01` Q1 | not named (`O2a`) | the instance identity | ADR 0020 Q1b |
| List page size and cap | `05` S3 | not named (`O2a`) | S3's | — |

Two requirements follow:

- A missing value for a security-relevant property never widens access or removes a limit (`P9`).
- A present but invalid value is reported and the affected feature fails closed; an invalid origin configuration
  stops the process (ADR 0020 A22c), and other values follow `O2b`.

## Errors

Operational error identifiers. Transport representation, status codes, and payloads belong to area 5, except that
restore mode answers user traffic with `503` (ADR 0020 M4d). The names are delegated (`O2d`).

| Error | Raised when | Status |
| --- | --- | --- |
| `ConfigurationInvalid` | A required value is missing or malformed, including a wildcard, non-`https`, or malformed origin entry | origin errors stop the process (ADR 0020 A22c); others per `O2b` |
| `TrustedProxyRequired` | No trusted proxy is configured outside development mode | startup refused (ADR 0020 A8d) |
| `DevelopmentModeNotLoopback` | Development mode is enabled with a non-loopback bind address | startup refused (ADR 0020 O3d) |
| `SchemaVersionMismatch` | The schema is older or newer than the package expects | serving refused (`P29`; ADR 0020 O4e) |
| `MigrationIncomplete` | A migration run stopped before the chain's recorded version | proposed (`P28`) |
| `SetupRequired` | An operation is attempted before deployment setup completed | AUTH-13; transport is area 5's |
| `SetupAlreadyComplete` | `concord setup` runs after setup completed | refused (ADR 0020 A10c) |
| `AccountNotFound` | A `concord admin` or `concord account` command names no existing username | refused, no change |
| `LastMemberAdministrator` | `concord admin revoke` would leave a server with no member administrator | refused (ADM-9) |
| `RestoreInProgress` | User HTTP or WebSocket traffic arrives in restore mode | `503` (ADR 0020 M4d) |
| `DeletionLedgerUnavailable` | The ledger cannot be written (the deletion or password change fails) or a restore cannot read it | fail closed (MSG-7, MSG-8; `P53`) |
| `RestoreVerificationFailed` | The chain is broken, does not reach past the backup point, or a named target survives the reapply | restore refused (`P54`) |
| `RestoreCorrectionsIncomplete` | Retention, session or invitation invalidation, or the M4i lock cannot be completed | restore refused (`P43`) |
| `AccountLocked` | Sign-in to an account locked by a restore (M4i) | refused until `reset-password`; transport is `02`'s |

An operational refusal changes no application state. A migration failure leaves the recorded version at the last
successful migration (`P28`); a refused restore leaves the deployment in restore mode (`P43`). Error messages and
logs never include a secret, session value, password hash, digest, or database error string containing one.

## Additional dependencies

None. The repository has no dependency manifest. This document names PostgreSQL's `pg_dump` (custom format) as the
minimum backup tool and nginx only as a shipped sample configuration (ADR 0020 O5a, O3a); it selects no build tool,
package manager, migration tool, backup product beyond that minimum, monitoring stack, log shipper, secret manager,
or container runtime. `D1` and `D2` are recorded and pinned with the change that chooses each. No pin, lockfile,
suite result, or image is claimed.

## Delegated choices

Choices DOC-2 makes the implementer's. Each must satisfy its constraint, is recorded with the implementation's pinned
dependencies, and keeps tests hermetic.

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
| ADR 0020 | The answers cited throughout | Their rationale |
| `01-product-domain.md` | Retention values, deletion scope, invitation delivery, account deactivation | Q7, Q15, Q16 detail |
| `02-authentication-and-sessions.md` | Setup gating, operator commands' account effects, rate-limit domains, session rules, password change, session ending, account lock refusal | A1, A6 to A10, A15, A18 to A23, A25, A26 |
| `03-roles-and-permissions.md` | Authorization context restored data must preserve; ADM-9 for `admin revoke` | Role catalogue and enforcement |
| `04-messaging-and-realtime.md` | Event log not the archive, event retention, tombstones, deletion entries, delivery lag, overflow | M1 to M6 |
| `05-api-surface-and-generated-types.md` | Schema artifact, committed types, additive compatibility, CI drift check, version report, no backup or audit-read route | S1, S3, S4, S6; transport shapes |
| `07-frontend-extensibility.md` | Build-time extension packaging boundary and build manifest (EXT-1 to EXT-3) | Manifest, navigation contract, distribution |
| `08-federation-boundaries-and-coherence.md` | Instance-qualified state to back up and restore | Federation protocol, discovery, trust |

## Testing

All tests run without external network access, wall-clock sleeps, or dependence on test order. Build tests run in
a temporary directory outside the repository, resolve dependencies only from a pre-populated cache or local stub
index, and never publish. Database, migration, ledger, and restore tests use a local isolated PostgreSQL and
temporary data and ledger directories; expiry uses an injected clock; proxy behaviour is tested against a
test-configured local proxy built from the shipped sample or by asserting the contract. No test writes to a real
user's data or configuration directory, calls PyPI or npm, sends email, or starts Dragonfly, Ceph S3, or a broker.
Every case below is *determinable*.

1. **T1 — Both packages build offline and contain no credential.** Given a clean checkout and a pre-populated
   cache, when both packages build, then neither makes a registry request, the backend package contains the
   application, migrations, schema artifact, and `concord` entry point, the frontend package contains prebuilt
   assets and buildable source, both carry the same release version, and a scan of artifacts and build logs finds no
   fixture value marked as a potential secret (ADR 0020 O1b, O1c).
2. **T2 — Generated TypeScript is deterministic, committed, and reproducible.** Given a schema artifact, when types
   are generated twice, then the outputs are identical and equal the committed artifact, and a changed schema
   changes the output (API-1; `D1`).
3. **T3 — CI detects drift, and runtime compatibility stays additive.** Given committed output and an unreflected
   schema change, when CI regenerates and compares, then it fails and names the drifting files. Given a client
   generated from an older additive schema, when it calls operations it knows, then they succeed (API-1, API-2).
4. **T4 — Missing origin configuration refuses handshakes.** Given no approved origin, when a handshake is
   attempted from any origin, then it is refused before upgrade (WS-4).
5. **T5 — A wildcard or malformed origin entry stops the process.** Given `*`, a subdomain pattern, an `http`
   non-loopback origin, or an origin with a path, when the backend starts, then it exits with
   `ConfigurationInvalid` (WS-6; ADR 0020 A22a–c).
6. **T6 — A listed origin approves only itself after normalization.** Given an entry `https://Example.test:443`,
   when handshakes from `https://example.test` and `https://app.example.test` are attempted, then the first is
   accepted and the second refused (WS-6; ADR 0020 A22b).
7. **T7 — The proxy preserves the upgrade and the origin.** Given the sample proxy configuration and a recording
   backend, when an upgrade is forwarded, then the backend sees the upgrade headers and the original `Origin`
   unchanged, and a forwarded-host value does not affect approval (`P20`; WS-3).
8. **T8 — No credential or invitation code reaches a URL or access log.** Given sign-in, a protected request, a
   handshake, a refused handshake, invitation issuance, and acceptance through a link, when request lines,
   referrers, and captured proxy and application access logs are inspected, then none contains the session
   credential or an invitation code, the link carries the code only after `#`, and no `Referer` carries it
   (AUTH-5; SRV-13; ADR 0020 Q7d, O7i).
9. **T9 — Validation reports unknown and invalid keys.** Given an unknown key, a malformed value, and a missing
   database connection, when validation runs, then each is reported, no access-widening default is used, and no
   secret appears in the report (`P10`, `P13`; key names `O2a`).
10. **T10 — A fresh deployment refuses registration before setup.** Given a migrated database with setup incomplete,
    when registration and the setup-status read are called, then registration is refused with `SetupRequired` and
    the status read reports incomplete without granting authority (AUTH-13).
11. **T11 — A migration chain applies once and records its version.** Given an empty database, when the chain is
    applied, then every migration is recorded in order and the version is the chain's head; when applied again, no
    migration runs twice (`P25`, `P27`; tool `D2`).
12. **T12 — A failed migration does not advance the recorded version.** Given a migration forced to fail part-way,
    when the run ends, then the recorded version is the last successful migration, `MigrationIncomplete` names it,
    and the backend refuses to serve (`P28`, `P29`).
13. **T13 — The backend refuses an older or newer schema.** Given a database one migration behind and one ahead,
    when the backend starts, then it refuses to serve with `SchemaVersionMismatch` in both cases, readiness is
    false, and no stack trace or database error string is returned (ADR 0020 O4e).
14. **T14 — A destructive change follows expand-and-contract.** Given a single-release column drop the previous
    release reads, when migration review or the schema-diff check runs, then it is rejected unless the release notes
    mark it irreversible and require a pre-upgrade backup (ADR 0020 O4c).
15. **T15 — Backup and ledger expiry use the configured retention.** Given backups aged 91 days and 89 days and the
    default retention, when the backup tooling runs with an injected clock, then the first is deleted and logged and
    the second remains; given ledger entries aged 98 and 96 days, `concord ledger prune` removes only the first; a
    retention of 6 or 366 days is rejected (ADR 0020 O5f, M4b).
16. **T16 — Restore mode is not reachable.** Given `concord restore` in progress, when an HTTP request and a
    WebSocket upgrade are attempted before every step succeeds, then both get `503` with no data or event and
    readiness is false (ADR 0020 M4d).
17. **T17 — A deletion after the backup is not exposed.** Given a backup containing a message and a later deletion
    in the ledger, when the restore runs, then the message is absent from every read before exposure and the
    receipt counts the reapplied deletion and records the sequence range (ADR 0020 M4c, O6g).
18. **T18 — A broken or short ledger refuses exposure.** Given a ledger that is missing, has a broken hash chain, or
    does not contain the head hash the restored database recorded, when the restore runs, then it fails with
    `DeletionLedgerUnavailable` or `RestoreVerificationFailed`, stays in restore mode, and reports the failing step
    without content (ADR 0020 M4c).
19. **T19 — A restored event log does not resurrect a deleted body.** Given a backup with event-log rows and a
    message deleted after it, when the restore completes and a client replays, then the deleted body is not
    obtainable from any event row or the active store, and a cursor older than 7 days of retained rows gets a resync
    (RT-4, RT-8; ADR 0020 M3a, M4g).
20. **T20 — Logs and metrics carry no secret, invitation code, or content.** Given sign-in, a failed sign-in, a
    denied action, a message send, invitation issuance and acceptance, and a forced internal error, when logs,
    health output, and metrics are inspected, then none contains a password, hash, session value, digest, invitation
    code, message body, previous version, or database error string, and the request identifier correlates the error
    to its log line (AUTH-4; SRV-13; `05` T12).
21. **T21 — Health endpoints are unauthenticated and return only a status.** Given the database unreachable, the
    schema mismatched, and restore mode active, when readiness is read without credentials, then it reports not
    ready in each case while liveness stays up, and neither response contains a version, count, configuration, or
    error string (ADR 0020 O7b).
22. **T22 — WebSocket connections are drained on shutdown.** Given an open authenticated connection, when the
    process stops, then it accepts no new connections, tells the client to reconnect, and closes within the recorded
    bound (`O8c`); after restart the client replays from its own cursor (ADR 0020 M2a).
23. **T23 — A slow consumer is bounded and visible.** Given a connection whose queue reaches its bound, when more
    events are dispatched, then the connection closes with the "resync required" close code without unbounded memory
    growth, and the overflow is observable (ADR 0020 M2c; `P47`).
24. **T24 — An upgrade backup is verified before migration.** Given an upgrade procedure, when the backup step runs,
    then `concord restore --verify-only` checks the backup against a scratch database before migration, and a failed
    check stops the upgrade (`P26`, `P48`; ADR 0020 O5c).
25. **T25 — Secret rotation is a restart and exposes no old value.** Given a database password supplied by a mounted
    file, when the file is replaced and the backend restarts, then it connects with the new value, the old value is in
    no artifact or log, and no migration runs; a secret given only inline in the configuration file is rejected
    (ADR 0020 O2c, O9b).
26. **T26 — The runtime role cannot alter the schema.** Given the runtime credential, when it attempts a schema
    change, then the database refuses; the migration credential succeeds in an isolated test database
    (ADR 0020 O9c).
27. **T27 — The ledger survives independently of the restored database and its backups.** Given a ledger in a
    separate directory where the backend's OS user may only append, and a backup taken before a later
    deletion, when the database and every backup copy are replaced, then the deletion is still discoverable and the
    restoring the database or handling its backups cannot modify or truncate the ledger, and an existing entry cannot
    be rewritten through the append-only account (MSG-7;
    ADR 0020 M4b).
28. **T28 — Each audited action writes a durable, content-free record.** Given each ADR 0020 A18a action (including
    `admin grant`, `account reset-password`, and a completed restore), when it succeeds and the process restarts, then
    one record survives with the A18e fields and actor "operator" for commands, with no content or credential; a
    refused attempt is recorded with outcome "denied" (AUD-1 to AUD-5; ADR 0020 A18a, A18e, O9h, O6i).
29. **T29 — One public origin serves frontend and API.** Given the sample TLS proxy, the frontend build, and one
    origin entry, when the frontend is fetched and an HTTP request and upgrade are made from that origin, then all
    three are served from it, the backend port is not directly reachable, the backend itself offers no TLS listener,
    and a handshake from a second origin is refused (OPS-2; ADR 0020 O3g).
30. **T30 — Revalidation at least every 30 seconds, and prompt closure on revocation.** Given an authenticated
    connection and an injected clock, when its session is revoked, then the connection closes without waiting for
    revalidation; when only the idle or absolute deadline is reached, revalidation closes it within 30 seconds with
    the same close code as a revoked session (WS-8; ADR 0020 A23a).
31. **T31 — Rollback is exercised as a restore, not a down-migration.** Given a migrated deployment, when the
    operator rolls back, then it restores the pre-upgrade backup and previous packages through `concord restore`,
    runs no down-migration, and completes every restore-mode step before exposure (OPS-3; ADR 0020 O8e).
32. **T32 — Setup creates the first instance administrator once.** Given setup incomplete, when
    `concord setup --username alice` runs with the password on stdin, then exactly one instance administrator exists,
    registration opens, and no credential is logged; a password passed as a flag or environment variable is
    rejected; a run interrupted before commit leaves no account and can be re-run; a run after completion fails with
    `SetupAlreadyComplete` (AUTH-13; ADR 0020 A10a–c).
33. **T33 — Rate limits count the trusted-proxy-established source.** Given a trusted proxy `10.0.0.1` and requests
    with `X-Forwarded-For: 198.51.100.7, 10.0.0.1` and `203.0.113.9, 10.0.0.1`, when each signs in, then they are
    counted as separate sources; a request from a non-trusted peer carrying a fresh `X-Forwarded-For` is counted as
    its socket peer and the fallback is logged; with no override each domain applies its default window (1 hour
    registration, 15 minutes sign-in and acceptance), never no limit (AUTH-14; ADR 0020 A8b, A8c).
34. **T34 — A revoked session's WebSocket closes without waiting for revalidation.** Given a connection and a clock
    advanced under 30 seconds, when the session is revoked or signed out, then the connection closes before the next
    revalidation, while a separate connection that lost a resource's access stays open and receives a
    `stream_ended` frame for that stream (WS-8, WS-9, RT-6; ADR 0020 M5c).
35. **T35 — An invitation code is stored only as a digest.** Given an issued invitation, when stored rows and a
    backup are inspected, then only the code's SHA-256 digest appears, the code is accepted once, and a modified code
    is refused (SRV-11, SRV-12; ADR 0020 Q7c).
36. **T36 — Ledger verification evidence is produced before exposure.** Given an intact ledger and a completed
    reapply, when the restore finishes, then the receipt in the restored database records each step's counts and the
    sequence range, and an audit record names the backup and the receipt; when a target an applied entry names still
    exists after reapply, the restore fails with `RestoreVerificationFailed` (ADR 0020 M4c, O6g, O6i).
37. **T37 — A known-password change revokes other sessions and keeps the current one.** Given an account on two
    sessions, each with an open WebSocket, when it changes its password with the correct current one, then the
    current session stays valid, the other no longer authenticates and its connection closes at once, and a ledger
    password-change entry names the account and time only; a change failing the policy or the current-password check
    leaves both in place (AUTH-11, WS-8; ADR 0020 A15a, M4i).
38. **T38 — An instance administrator ends a session but cannot reset a password.** Given an instance administrator
    and a target with an active session, when the administrator ends it after confirming, then it no longer
    authenticates, its connection closes, a durable audit record names actor, account, action, and time, no product
    operation sets, resets, or recovers a password, and unrelated connections stay open (AUTH-12; ADR 0020 A19a–c).
39. **T39 — A restore enforces expired edit-history retention.** Given restored versions replaced exactly 90 days
    and 89 days before the restore clock, when the restore runs with the default retention, then the first is
    removed, the second stays, and the receipt counts the removal (MSG-3; ADR 0020 Q16b).
40. **T40 — A restore invalidates every restored session and invitation.** Given a backup with an active session and
    an outstanding invitation, when the restore completes, then no pre-restore session authenticates, the invitation
    is refused, every account must sign in, and the receipt counts both invalidations (MSG-8).
41. **T41 — A restore locks accounts whose password changed after the backup (revised to ADR 0020 M4i).** Given an
    account whose password changed after the backup point, when the restore completes, then the account is locked,
    sign-in with either the old or the new password is refused with `AccountLocked`, and after
    `concord account reset-password` the one-time password signs in and requires a change; an account whose password
    did not change after the backup is not locked (MSG-12).
42. **T42 — The operator command grants and revokes instance-administrator authority subject to the invariant.**
    Given a running deployment, when `concord admin grant --username bob` runs, then Bob's next request carries the
    authority without restart; when `concord admin revoke --username bob` runs while Bob is a server's only member
    administrator, it fails with `LastMemberAdministrator` and the authority remains; a successful revoke leaves Bob's
    sessions valid; an unknown username fails with `AccountNotFound`; both are audited with actor "operator"; no
    in-product route grants or removes the authority (ADM-8, ADM-9; ADR 0020 A10d, A10e, O9f–h).
43. **T43 — An audited action fails when its audit record cannot be written.** Given an audited action and an audit
    store forced to fail, when the action runs, then it fails and reports failure, and no completed action exists
    without its record (AUD-4; `O7g`).
44. **T44 — Ledger write-before-commit and cancellation.** Given a message deletion, when the ledger append fails,
    then the deletion fails with `DeletionLedgerUnavailable` and the message remains; when the append succeeds and
    the transaction is forced to fail, then a cancellation entry follows and a later restore does not apply it; when
    the process is killed between append and commit, then startup appends a cancellation because the message still
    exists (ADR 0020 M4b).
45. **T45 — Development mode and trusted-proxy startup gates.** Given no trusted proxy and development mode off, when
    the backend starts, then it exits with `TrustedProxyRequired`; given development mode on with a non-loopback
    bind, it exits with `DevelopmentModeNotLoopback`; given development mode on with a loopback bind and an
    `http://127.0.0.1` origin, it starts and logs a warning (ADR 0020 A8d, O3d).
46. **T46 — The proxy serves the specified CSP.** Given the sample proxy configuration, when the frontend document is
    fetched, then the `Content-Security-Policy` header equals `P20a` with the deployment's `wss:` origin (ADR 0020 O3e).

## Acceptance criteria

- [ ] Both packages build from one clean checkout, offline given a prepared cache; neither artifact nor its build log
  contains a credential, test secret marker, or deployment configuration; both share one release version.
- [ ] The backend package carries the application, the migration chain, the schema artifact, and the `concord` CLI;
  the frontend package carries prebuilt assets and buildable source; generated TypeScript meets API-1.
- [ ] Publishing is a CI action through trusted publishing with provenance; no package name is reserved or published
  by this specification.
- [ ] Configuration validates as a whole; unknown and malformed values are reported; an invalid origin stops the
  process; a missing security-relevant value never widens access; secrets come only from named files or environment
  variables and are redacted in inspection output; every key is recorded in "Configuration" when named.
- [ ] Invitation codes satisfy SRV-12 and SRV-13 in every log, access log, error body, crash report, metric label,
  audit record, and backup.
- [ ] A supported deployment matches OPS-2 and the `P20` contract; the backend terminates no TLS; the CSP is `P20a`;
  the trusted-proxy rule and startup refusal hold; development mode is loopback-only.
- [ ] Sessions, cookies, CSRF, handshake, and revalidation match AUTH-6 to AUTH-8, WS-1 to WS-9, and ADR 0020
  A23a.
- [ ] Every `P52` command behaves as stated, with no default credential and no password accepted as a flag or
  environment variable.
- [ ] The runtime database role cannot change schema, and the migration role does not serve traffic.
- [ ] The migration chain is ordered, recorded, serialized, and applied once; a failed migration does not advance the
  version; the backend refuses an older or newer schema; destructive changes follow expand-and-contract; `D2` is
  recorded with pinned dependencies.
- [ ] Rollback is operator-authorized package rollback plus a restore (OPS-3).
- [ ] Logs are structured, correlated, content-free, and kept 30 days; health endpoints return only a status; delivery
  lag and queue depth are observable; metrics carry no unbounded labels; the A18a actions write A18e records kept
  1 year.
- [ ] Backups are daily, consistent, encrypted, off the database host, verified with `--verify-only`, drilled
  quarterly, and deleted after the configured retention.
- [ ] The ledger meets `P53` (write-before-commit, hash chain, append-only account, separate storage, prune) and a
  restore meets `P43` and `P54`, writing a receipt and an audit record; any failure leaves the deployment in restore
  mode; no other external durable store is introduced (ARCH-3).
- [ ] A restored event log does not resurrect deleted content.
- [ ] Measured results are documented against the O8a and O5d targets; queues and pools are bounded and visible; no
  scaling, replica, broker, shared cache, Dragonfly, or Ceph S3 assumption is introduced.
- [ ] Upgrades are operator-initiated, deploy frontend and backend of one release together after a verified backup,
  drain WebSockets, and show the version-mismatch banner; no auto-update.
- [ ] Operational failures are reported without secrets or internal detail, and a refused operation changes no state.
- [ ] `D1` and `D2` are chosen within their constraints and recorded with pinned dependencies.

## Out of scope

- Registration, sign-in, sign-out, session and CSRF mechanics, the password-change and session-ending interfaces,
  handshake refusal reporting, and close-code values (area 2; area 5).
- The role catalogue, permission names, appointment and demotion operations, the recovery mechanism, and
  live-connection enforcement (area 3).
- Event ordering, delivery, tombstones, payload details beyond RT-4, and Markdown rendering (area 4).
- HTTP paths, methods, status codes beyond restore mode's `503`, error envelopes, pagination, WebSocket frames, and
  generated type shapes (area 5); split-origin and CORS contract details (`05` S6).
- Extension points, manifest format, the navigation contract, and distribution (area 7).
- Federation protocol, discovery, identity mapping, and trust (area 8).
- File uploads, voice, video, horizontal scaling, runtime plugins, GitLab SSO, and adopting Dragonfly or Ceph S3
  (ARCH-2, ARCH-6, ARCH-7).
- Business continuity beyond the O5d targets, legal retention, and organizational incident response.
- Choosing a hosting provider, OS package, container image, production proxy product, monitoring product, or secret
  manager.

## Open questions

### Needs the user

None. Answered by ADR 0020: O1a–d, O2c, O3a, O3d, O3e, O3g, O4c, O4e, O5a–f, O6a–j, O7b, O7d, O7e (by A18c,
A18d), O7f (by A18e), O7i, O8a, O8b, O8d, O8e, O9a–c, O9e–i.

### Deferred until after the first release

None of this document's questions is deferred. ADR 0020's deferred items (A24, S1a, Q4b, E8b, F1–F12) belong to
`02`, `05`, `01`, `07`, and `08`.

### Delegated to the implementer (DOC-2)

- **D1** — OpenAPI-to-TypeScript generator, version, and command, within API-1.
- **D2** — Migration tool and whether migrations run automatically or as an explicit operator step, within OPS-3.

### Delegated by ADR 0017

Delegated under DOC-2 (ADR 0017). Each choice must meet the constraint stated with it and is recorded with the
implementation's pinned dependencies.

- **O2a** — Configuration file format, top-level key names, and source precedence, within `P8`, `P11`, `P13`.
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
  AUD-4 and AUD-5.
- **O7h** — Application and proxy access-log configuration, within SRV-13 and `P22`.
- **O8c** — WebSocket drain bound on shutdown and the client reconnect signal, within `P49` and area 4.
- **O9d** — Database role names, within ADR 0020 O9c's two-role model.

## Dev plan

Stages are sequential; each states its tests.

1. **Package skeleton and build boundary.** Package definitions with the working names and shared release version,
   the schema artifact step, committed generated TypeScript and the CI drift check (`D1`), the artifact-content
   rule, prebuilt assets plus buildable source, the frontend extension v1 build input and build manifest, and the CI
   trusted-publishing job (not run). Tests T1 to T3.
2. **Configuration and startup validation.** Single validation path, file and environment secret sources, precedence
   and unknown-key rules, redacted inspection, origin normalization and process stop, the trusted-proxy list and
   startup refusal, development mode, rate-limit defaults, and required values; keys recorded in "Configuration".
   Tests T4 to T6, T9, T33, T45.
3. **Secrets, database roles, and operator commands.** Runtime and migration roles, restart-based rotation, the
   `concord` CLI with `setup`, `admin grant|revoke`, `account reset-password|deactivate|reactivate`. Tests T10, T25,
   T26, T32, T42.
4. **Migration chain and schema contract.** Ordered chain, recorded version, serialization, failure behaviour, the
   mismatch refusal, the expand-and-contract check, and rollback-as-restore; tool and mode recorded (`D2`). Tests
   T11 to T14, T31.
5. **Deployment topology and proxy contract.** The published contract and nginx sample, single public origin, no
   backend TLS, CSP, upgrade and `Origin` pass-through, `X-Forwarded-For` handling, idle-timeout rule, fragment-only
   invitation links in access logs, prompt closure of revoked and expired sessions' connections. Tests T7, T8, T29,
   T30, T34, T37, T38, T46.
6. **Observability.** Structured correlated logs and their retention, the operational event set, status-only
   liveness and readiness, delivery-lag and queue signals, the no-content metric rule, and audit records with the
   A18e fields and retention. Tests T20, T21, T28, T43.
7. **Deletion ledger, backup, and restore mode.** Ledger writer with write-before-commit, cancellation, startup
   reconciliation, append-only account, head-hash anchoring, and prune; daily encrypted off-host backups with expiry;
   `concord restore` and `--verify-only` with the six ordered steps, receipt, audit record, and M4i locks. Tests T15
   to T19, T27, T35, T36, T39 to T41, T44.
8. **Capacity, upgrades, and acceptance.** Measurements against O8a and O5d, the joint frontend-and-backend upgrade
   with a verified backup, the version-mismatch banner, WebSocket draining and overflow closure, and the full
   acceptance pass. Tests T22 to T24 and the acceptance criteria.

Only the user's separate request starts implementation, and this document becomes `active` only when its stages are
complete and its tests pass.
