---
status: proposed
description: Specifies the proposed first-release packaging, configuration, secrets, deployment topology and proxy contract, operator commands, migration, observability, backup, deletion ledger and restore mode, capacity, and upgrade surface.
---

# 06 Packaging, configuration, deployment, and operations

## Purpose

This document covers area 6 of the planned specification set, "Packaging and operations": how the one PyPI
package, carrying the backend and the prebuilt default frontend, is built and distributed, how an operator
configures an instance and supplies secrets, where TLS and WebSocket proxying sit, which operator commands exist,
how migrations and upgrades run, what an operator can observe, how backups, the deletion ledger, and restore mode
avoid exposing deleted content, and what capacity the first release targets. It applies
`docs/adr/0016-consolidated-first-release-decisions.md` and the answers in
`docs/adr/0020-answers-to-remaining-first-release-questions.md` as corrected by
`docs/adr/0021-review-decisions-and-corrections.md` (which wins over ADR 0020 M4b and M4c) and
`docs/adr/0023-single-pypi-package-with-prebuilt-frontend.md` (which wins over ADR 0020 O1a to O1c), and builds
on the proposed `01` to `05` and `09`. It authorizes no implementation or deployment (DOC-1).

The operator commands named here (`concord setup`, `concord admin grant|revoke`, `concord account …`,
`concord restore`, `concord ledger prune`) come from ADR 0020; `concord agents list` (`P57`) and
`concord frontend export` (`P62`) are this area's (delegated, DOC-2). Taking, encrypting, storing, and expiring
backups is external operator tooling, not a `concord` command (`P39`). No registry account or image is selected
here. The configuration keys, chosen at stage 2 (`O2a`), are recorded in "Configuration", and the dependency
manifests, lockfiles, and pins in "Additional dependencies".

### How statements are classified

ADR 0016 decisions are cited by ID and not restated; ADR 0020 answers are cited as "ADR 0020 <ID>" and are
accepted decisions. `P<n>` is this document's proposal; where an ADR 0020 answer fixes it, the proposal says so and
may be cited as decided. `O<n>` is a question of this document (all first-release ones are now answered), `D<n>` a
delegated choice (DOC-2). `Q`, `A`, `R`, `M`, and `S` IDs belong to `01` to `05`.

## Scope

In scope: building and distributing the one package; the configuration surface's shape, precedence, validation,
and secret handling; the deployment topology, the proxy contract, the CSP, and the TLS and WebSocket boundary; the
operator command-line surface; PostgreSQL migrations and the schema-version contract; logging, health, metrics, and
audit placement; backup scope and retention, the deletion ledger, restore mode and its pre-exposure steps; capacity;
and upgrade and rollback.

Federation and horizontal scaling are separate later work (ARCH-7); nothing here is a federation design. The full
out-of-scope list is under "Out of scope".

## Terms

| Term | Meaning |
| --- | --- |
| **Backend package** | The one PyPI package (`concord-server`, working name), carrying the FastAPI backend and the bundled frontend; PyPI is not the only way it is run (OPS-1; ADR 0020 O1a as revised by ADR 0023). |
| **Bundled frontend** | The prebuilt default Vue frontend and its build manifest, carried inside the backend package; no frontend source or build scaffold is included (ADR 0020 O1c / E1a as revised by ADR 0023). |
| **Deployment** | One instance: one backend process, its PostgreSQL database, the frontend build served to users, the deletion ledger, and the operator's configuration and secrets. |
| **Operator** | The person who controls a deployment: supplies configuration and secrets, runs the `concord` commands and migrations, takes backups, and decides when to restore or roll back. Not an in-product role. |
| **Service user** | A person or client using the running instance through its HTTP and WebSocket surface. |
| **Configuration surface** | The operator-settable properties, their keys, accepted values, defaults, and sources. |
| **Secret** | A value that grants access or authenticates: database passwords, model-provider and agent service credentials, keys, the setup password at entry, a session cookie value in transit, later SSO client secrets. Password hashes and session digests are sensitive stored data, not secrets that authenticate on their own. |
| **Migration** | A versioned schema change applied to PostgreSQL, shipped with the backend package. |
| **Backup** | A Concord-controlled copy of PostgreSQL durable state, event-log rows included (ARCH-3; MSG-5; RT-8). The deletion ledger is separate durable state, not content (MSG-7). |
| **Restore** | Bringing backup data back into a deployment with `concord restore` from a backup file. Not a product action and has no HTTP route (`05`, "Deleted content"); must pass MSG-8 before exposure. |
| **Restore mode** | The backend state while `concord restore` runs: all user HTTP and WebSocket traffic is refused with `503` and `RestoreInProgress` while the ADR 0020 M4d steps run (formerly "quarantine"). It lasts only while a restore run executes. |
| **Restore-required mode** | The backend state at startup when the ledger is ahead of the database's anchor, a restore-in-progress flag is set, or another `P55` condition holds, and after a failed restore: `503` with `RestoreRequired`, not ready, no user traffic until `concord restore` succeeds (ADR 0021; `P55`). |
| **Exposure** | The moment a deployment accepts service-user HTTP requests or WebSocket connections. A process being up is not exposure. |
| **Deletion ledger** | The external, append-only, hash-chained JSON-lines record of the MSG-12 and MSG-13 actions (MSG-7; ADR 0020 M4b; ADR 0021), kept as segments (`P53`). |
| **Ledgered action** | An action whose transaction writes a ledger entry: message, channel, server, and account deletion; password change (including an operator reset); operator deactivation and reactivation; instance-administrator grant and revoke; removing an agent from a channel (MSG-12, MSG-13; ADR 0021 AG15). |
| **Anchor** | The ledger head sequence and head hash recorded in the database by every ledgered transaction and by `concord setup` (the genesis anchor) (ADR 0021). |
| **Pending entry** | The trailing ledger entry that has neither a commit marker nor a cancellation; at most one exists at a time (ADR 0021; `P53`). |
| **Restore receipt** | The record of what a restore applied: per-step counts and the ledger sequence range, stored in the restored database (ADR 0020 M4c, O6g). |
| **Development mode** | An explicitly enabled, loopback-only mode that permits plain `http` for loopback origins (ADR 0020 O3d). Never a supported deployment. |
| **Delegated choice** | An implementation choice under DOC-2. This area owns `D1` to `D3` ("Delegated choices"). |
| **Readiness** | Whether the deployment can serve: database reachable, schema at the expected version, ledger reachable, not in restore mode or restore-required mode. |
| **Upgrade** | Installing the backend package of a new release and deploying that release's frontend, with or without a migration. |

## Governing decisions

- Architecture: ARCH-1 (repository split), ARCH-2 (one process, no broker or cache), ARCH-3 (PostgreSQL plus the
  ledger exception), ARCH-4, ARCH-5, ARCH-6 (scope), ARCH-7 (later work).
- Packaging and contract: OPS-1 (one PyPI package with the prebuilt frontend), API-1 (generated TypeScript, CI drift),
  API-2 (`/api/v1` additive), API-3 (cursor pagination), EXT-1 to EXT-3 and EXT-5 (build-time extensibility, frontend v1
  floor, backend agent interface as the only backend exception), AGT-6, AGT-11, AGT-17, AGT-19, AGT-20 (agent operator
  configuration).
- Sessions and credentials: AUTH-2 to AUTH-8, AUTH-10 to AUTH-14, ADM-8, ADM-9, ADM-15.
- Invitations: SRV-11 to SRV-14.
- Messages and restore: MSG-3, MSG-5, MSG-7, MSG-8, MSG-9 as narrowed by MSG-12, MSG-10, MSG-11, MSG-13; ADR 0021
  ledger write order, anchoring, verification, and restore-required mode.
- Real time: RT-1, RT-3, RT-4 (body-free event rows), RT-5, RT-6, RT-8 (event rows in backups).
- Audit: AUD-1 to AUD-5; DM-2 (disclosure).
- Process: DOC-1, DOC-2 (delegation), DOC-3.
- ADR 0020 answers owned here: O1a–d (O1a–c as revised by ADR 0023), O2c, O3a, O3d, O3e, O3g, O4c, O4e, O5a–f, O6a–j,
  O7b, O7d, O7i, O8a, O8b, O8d, O8e, O9a–c, O9e–i; used here: A8b–f, A9a, A10a–e, A18a–e, A22a–c, A23a, M2a, M2c, M3a–d,
  M4a–i, Q7d, Q15a, Q16b–d, G19.

### Deployment topology and transport security

OPS-2 (one public origin behind a TLS-terminating reverse proxy, one origin entry, TLS required), ARCH-2, ARCH-3,
ARCH-4, AUTH-5, AUTH-7, WS-1 to WS-9, SRV-13. Operational consequences recorded by this area:

- The proxy must pass the WebSocket upgrade and the request's `Origin` to the backend unchanged (`P20`), because
  the handshake is authenticated and origin-checked before upgrade with the session cookie (WS-1, WS-2, WS-5).
- A revoked or ended session's connections close at once and the 30-second revalidation stays as a safety net
  (WS-8); an expiry detected by revalidation closes the connection within 30 seconds with the same close code
  (ADR 0020 A23a); a lost resource authorization filters only that resource (WS-9; RT-5; RT-6).
- Access logs must not become a credential store; invitation codes travel only in the URL fragment, so proxy
  access logging is allowed, and body logging is forbidden (`P22`; ADR 0020 Q7d, O7i).
- The proxy adds `Strict-Transport-Security: max-age=31536000` and `X-Content-Type-Options: nosniff` (ADR 0021).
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

**P1 — The package builds from one clean checkout without contacting a public registry.** The backend produces
the OpenAPI schema artifact; the frontend build consumes it and produces the prebuilt assets; the package build then
includes those assets, so the frontend build runs first. Node is therefore needed to build the package, never to
install or run it (ADR 0023). Dependency resolution uses a pre-populated local cache or an operator-controlled
index. No build tool or pin is selected.

**P2 — The backend package carries everything a deployment needs to run, migrate, and operate:** application code,
schema migrations, the deterministic schema artifact (`05` P16), the bundled frontend (`P3`), and the `concord`
command-line entry point (`P52`); no test fixtures, development credentials, example secrets, or
environment-specific configuration.

**P3 — The backend package carries the prebuilt frontend assets only** (decided, ADR 0020 O1c / E1a as revised by ADR
0023): the bundled frontend and its build manifest (`07` P12), without the frontend source or a build scaffold. Which
frontend a deployment serves follows `07` P10 and `P62`. The committed generated output (`05` P17) stays in the
repository's frontend source; whether it records a schema version or hash is `05` S4's. What the source distribution
carries for the frontend is `D3`'s.

**P4 — Generated types are checked in CI, and runtime compatibility is additive.** API-1 and API-2 apply (`05`
P14, P18). The deployment does not reject a client because its generated schema differs. The generator is `D1`;
output location is `05` S4's.

**P5 — Publication is an explicit CI action, never a build side effect.** Building does not publish. The project's
CI publishes the backend package to PyPI through trusted publishing (OIDC) with provenance attestations; no
long-lived publish token exists, and nothing is published to npm (decided, ADR 0020 O1a, O1d; ADR 0023). The name is
confirmed available at first publication.

**P5a — The backend package has one release version, which the bundled frontend shares because it is part of the same
artifact; the API contract version (API-2) is separate** (decided, ADR 0020 O1b as revised by ADR 0023). No check that
two packages' versions match exists. The backend reports its release version (`P48`), and the bundled frontend's build
manifest records the same release (`07` P12). The frontend build reads that version from the single source,
`backend/src/concord/_version.py`, or from a file generated from it; `frontend/package.json` either carries no version
or one tied to that source, and a copy that diverges fails T1.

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
secret channel is the only source for a secret (`O2a`; `P14`).

**P12 — Keys are named with their policy.** The "Configuration" table lists each property, its default, and its
accepted range from ADR 0020. The implementation names the keys under `O2a` and records them in this table in the
same change, checked against keys in use. Stage 2 named them; they are listed in "Configuration".

**P13 — The surface is inspectable without exposing secrets.** An operator can see the values in effect and which
defaults applied, with secrets redacted. It never prints a secret, session value, password hash, or digest.

### Secrets and operator credentials

**P14 — Secrets are supplied at run time from mounted files or environment variables, and never committed or
packaged** (decided, ADR 0020 O2c, O9a). This covers database passwords, model-provider and agent service
credentials (AGT-6), and any keys; there is no secret-manager integration. A secret is not stored in the repository,
package, configuration file, build output, log line, error body, or crash report (AUTH-4; `02` P30). A secret value
given inline in the non-secret configuration is always rejected with `ConfigurationInvalid` and stops the process,
whatever `O2b` decides for other values; it is never used, even as a fallback. Rotating a
secret requires a restart, and the operator documentation describes the procedure (ADR 0020 O9b).

**P15 — Two database roles (decided, ADR 0020 O9c).** The runtime role may read and write data only and cannot
change schema; the migration role owns the schema and does not serve traffic. The serving process is never given
the migration credential: whichever migration mode `D2` picks, migrations run in a separate step with the migration
credential that exits before the serving process starts with the runtime credential. `concord restore`, `--verify-only`,
and `concord setup` run as operator commands with the migration credential; backups are taken with it too
(delegated, DOC-2). Role names are `O9d`.

**P16 — Setup and operator credentials are never defaulted, echoed, or logged.** `concord setup` (AUTH-13) reads the
password from a non-echoing prompt or `--password-stdin`, never a flag or environment variable (ADR 0020 A10b,
O9e). No command ships a default password or logs a credential. Database credentials and any future SSO secret are
rotatable without a schema change.

**P17 — Password hashes and session digests are sensitive stored data, not reusable secrets.** A backup contains
them, so backup access control and encryption (`P40`) cover them. The CSRF secret is a secret from the secret
channel; rotating it invalidates every CSRF token and the next session read issues fresh ones (ADR 0021 A1d). A database reader still cannot present a digest
to authenticate (AUTH-3).

### Operator commands

**P52 — The backend package's `concord` CLI is the only operator command surface,** running against the configured
database with the migration or runtime credentials as each needs; `frontend export` needs no database. Every command
below is decided by the ADR 0020 answer cited, or is this area's where the row says so; this area owns their packaging,
input handling, and refusal reporting.

| Command | Behaviour | Source |
| --- | --- | --- |
| `concord setup --username <name> --instance-identity <dns-name>` | Sets the instance identity (a lowercase DNS name; a bad value is refused with `InstanceIdentityInvalid` and nothing changes), creates the first instance administrator, marks setup complete, appends the genesis ledger entry, and records the genesis anchor in one transaction under the `P53` write order and the `P56` writer; refused if the ledger is unavailable; a run interrupted after the genesis append and before commit leaves no account and no anchor, the backend then refuses with `SetupRequired` (`P55`), and the next `concord setup` cancels the pending genesis entry and starts again (ADR 0021); a run after completion is refused with `SetupAlreadyCompleted`. Password per `P16`. | ADR 0020 Q1a, A10a–c, O9e, O9i; ADR 0021 |
| `concord admin grant --username <name>` / `revoke --username <name>` | Grants or removes instance-administrator authority; works against a running deployment; revoke is refused with `ServerRequiresAdministrator` where ADM-9 would break; revoke does not end sessions; each is audited with actor "operator" and ledgered (MSG-13). A repeated grant or revoke changes nothing and writes no entry. | ADM-8, ADM-9, MSG-13; ADR 0020 A10d, A10e, O9f–h |
| `concord account reset-password --username <name>` | Sets a one-time password of 128 bits from a CSPRNG, shown only to the operator, single-use, expiring 24 hours after issue; revokes every session, requires a change at next sign-in, clears an M4i lock, does not reactivate a deactivated account; audited and ledgered as a password change. | ADR 0020 A9a, M4i; ADR 0021 |
| `concord account deactivate --username <name>` / `reactivate --username <name>` | Deactivation blocks sign-in and ends every session; both audited and ledgered (MSG-13). | ADR 0020 Q15a; MSG-13 |
| `concord restore --backup <path>` | Loads the backup file at `<path>` (a decrypted `pg_dump` custom-format file) into the configured database and runs restore mode (`P43`). | ADR 0020 M4d; ADR 0021 |
| `concord restore --verify-only --backup <path> --scratch-database <connection>` | Checks the backup against a scratch database without exposure and without writing anything else (`P58`). | ADR 0020 O5c |
| `concord ledger prune` | Keeps the newest entry older than backup retention plus 7 days and every entry after it, removing only whole segments that hold none of those (`P53`); run as the separate ledger operator account. | ADR 0020 M4b, O5f |
| `concord audit prune` | Deletes audit records older than `retention.audit_days`, under the migration credential (the runtime role cannot delete them). Run on the operator's schedule. Logged operationally, not itself audited. Built at stage 7 | `P38`; ADR 0020 A18c (delegated, DOC-2) |
| `concord agents list` | Lists the agents registered in this build: identifier, display name, interface version, model provider, service destinations, and whether each is external (AGT-13, AGT-20); never a credential. Reads only (`P57`). | AGT-2, AGT-6, AGT-20; delegated, DOC-2 |
| `concord frontend export <dir> [--replace]` | Writes the installed package's bundled frontend, build manifest included, into `<dir>` for the proxy to serve (`P62`). Needs no database, secret, or Node; files take the operator's umask. A missing or empty `<dir>` is filled in place, so a bind mount keeps working, and a failed copy is undone. A non-empty one is refused with `ExportTargetNotEmpty` and nothing changed, unless `--replace` is given: the new release is written to a staging directory beside it and renamed into place, so files of two releases never mix; the directory itself is replaced, so the proxy serves it by path rather than holding it as a mount. The path is judged after resolving every symbolic link in it, and a second export started while one runs beside it is refused. Refusals: `FrontendNotBundled`, `ExportTargetInvalid`, `ExportFailed`. | OPS-2; ADR 0023; delegated, DOC-2 |

Flag names other than those ADR 0020 fixes are delegated (DOC-2). Every command that writes a ledgered action uses the
same ledger writer as the backend (`P56`). A lost bootstrap credential is recovered with `reset-password` or by
granting another account (ADR 0020 A10c); editing the database is never the documented path. The migration command
is `D2`'s. No `concord` command takes, encrypts, stores, or expires backups (`P39`).

### Deployment topology, TLS, and WebSocket proxying

**P18 — The supported shape is OPS-2.** PostgreSQL is reachable only by the backend, on a private interface or a
managed endpoint; no component is exposed publicly except the proxy's TLS listener. The backend never terminates
TLS (decided, ADR 0020 O3g); the operator manages certificates (ADR 0020 O3a).

**P19 — Split-origin or CORS deployment is not part of the first release (OPS-2).** Each staging or preview host is
its own origin entry.

**P20 — The proxy contract (decided, ADR 0020 O3a).** Concord publishes a proxy-agnostic contract and ships an nginx
sample configuration that meets it. The proxy:

1. terminates TLS and serves the frontend build and the CSP (`P20a`) from the one public origin, answering any GET
   path outside `/api/` that names no file in the build with `index.html`, so the host's history-mode routes and
   the `/join` invitation link load (`10` P2); the nginx sample does the same;
2. forwards `/api/v1` HTTP and the WebSocket upgrade to the backend, passing `Upgrade`, `Connection`, and `Origin`
   unchanged; the backend never trusts forwarded headers for origin approval (WS-3);
3. sets `X-Forwarded-For` by appending the peer address, and its address is in the backend's trusted-proxy list of
   IP addresses or CIDR ranges; no other forwarding header is honoured (ADR 0020 A8c);
4. keeps idle WebSockets open per `P21`;
5. exposes liveness and readiness without authentication (`P35`);
6. adds `Strict-Transport-Security: max-age=31536000` and `X-Content-Type-Options: nosniff` to every response
   (ADR 0021).

Approved origins use `https` on any port, are normalized (lowercase scheme and host, IDNA A-labels, default port
dropped) and compared exactly; a value with a path, query, fragment, userinfo, or more than one origin is malformed
(ADR 0020 A22a, A22b).

**P20a — The CSP is served by the proxy and is exactly ADR 0020 O3e:** `default-src 'self'; script-src 'self';
style-src 'self'; img-src 'self' data:; connect-src 'self' wss://<origin-host>; object-src 'none'; base-uri 'none';
form-action 'self'; frame-ancestors 'none'`. `<origin-host>` is the approved origin's host with its port when the
port is not 443, so `wss:` matches the origin exactly. Because fonts fall under `default-src 'self'`, the frontend build
emits fonts and other assets as files from the origin, never as `data:` URIs other than images. No extension may relax
it (ADR 0020 E5b); the sample configuration sets it.

**P62 — The proxy serves an exported or operator-built frontend directory (OPS-2; ADR 0023).** The proxy serves
the frontend from a directory it can read (`P20` item 1); the backend does not serve it. Without extensions, the
operator fills that directory with `concord frontend export` (`P52`), whose output is byte-for-byte the bundled
frontend and never mixes files from two releases; with extensions, the operator deploys the directory their own
build produced (`07` P10, P14). At each upgrade the operator exports or rebuilds again (`P48`). The command's name,
flags, and handling of a non-empty directory are delegated (DOC-2) within those constraints.

**P21 — Proxy timeouts do not silently kill an idle authenticated WebSocket.** The idle timeout exceeds the client
keepalive interval or is paired with a keepalive both sides implement. Values are `O3c` with area 4. A proxy
default that closes idle sockets is documented as a deployment requirement.

**P22 — Access logs contain no credential and no invitation code.** Session credentials never travel in a URL
(AUTH-5), and the deployment must not add a query parameter or path segment carrying one. Invitation links carry
the code in the URL fragment, which never reaches a server, so proxy and application access logging are allowed
(ADR 0020 Q7d, O7i). Request and response body logging is forbidden at the proxy and in the application for every
endpoint and frame, because bodies carry passwords, CSRF tokens, and message content (`P33`); the sample configuration
leaves it off and the operator documentation says it must stay off.

**P23 — Development mode is explicit and never a supported topology (decided, ADR 0020 O3d).** It requires an
explicit setting, binds only to loopback, allows plain `http` for loopback origins only, waives the trusted-proxy
startup requirement (A8d), and logs a warning at startup. Enabled with a non-loopback bind address, the process
refuses to start.

**P24 — No CDN, cache, broker, or object store is assumed (ARCH-2).** Object storage with write-once retention is
an allowed ledger location (`P53`), not an assumption; Dragonfly and Ceph S3 are not adopted.

**P59 — Agent egress goes only to configured providers and destinations (AGT-6, AGT-20; `09` P9, P15).** Agent runs are
the backend's only outbound calls to model providers and outside services. They go from the backend process directly,
not through the reverse proxy of `P20`, which stays inbound-only, and only to the configured model providers and service
destinations (`P57`). The operator permits egress from the backend host to each of those endpoints, and to nothing else
on agents' behalf. An endpoint that cannot be reached fails only the runs that use it (`09` P19); startup validation
(`09` P2) checks configuration only and contacts no provider or destination. Whether outbound agent traffic may pass
through an operator's forward proxy, and how that is configured, is delegated (DOC-2), and `09` P9's destination check
applies to the destination's scheme, host, and port whatever the route.

### Migrations

**P25 — The backend package carries an ordered, versioned migration chain.** Each migration is applied once,
recorded in the database with an identifier and a checksum or equivalent marker, and never edited after shipping.
The database records the current schema version. Tool is `D2`; recording representation is `O4a`.

**P26 — A migration is an explicit operator step before the new backend serves traffic.** Take a verified backup,
stop the old process, apply pending migrations with the migration role, start the new backend, then expose it.
Automatic migration on start is not proposed. The mode is `D2`'s choice; this is the proposed choice, and an
automatic mode is still a separate step under the migration credential (`P15`).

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
the code, migration start and result, restore start, each restore step's result, a failed restore and its failing
step, the exposure decision, entry into restore-required mode and its cause, each startup ledger reconciliation
result, ledger prune and event-log purge results (ADR 0020 M3d), and configuration validation failure. Backup start
and result are logged by the operator's backup tooling (`P39`). A failed restore writes no audit record, because the
restored database is not yet trusted and the deployment stays in restore-required mode; its log line is the
evidence (delegated, DOC-2).
Audit records are separate (AUD-1 to AUD-5): the ADR 0020 A18a set, kept 1 year by default (configurable, at least
90 days), read by instance administrators on a read-only page and by operators in the database, with the A18e field
set and "denied" outcomes for refused attempts (ADR 0020 A18c–e). No log line or audit record carries content, a
credential or session value, or an invitation code.

**P35 — Health and readiness are separate, unauthenticated, and return only a status (revised to ADR 0020
O7b).** Liveness reports that the process runs; readiness evaluates database reachability,
schema version, restore mode, and restore-required mode but returns only ready or not ready, with no version, count, configuration, or
error string.

**P36 — Delivery lag and queue depth are observable** (`04` P7). Names, units, and form are `O7c`.

**P37 — Metrics carry no user content and no unbounded labels.** Labels may name an endpoint, outcome, event type,
or queue, not an account, channel, message, conversation, or other value that grows without bound.

**P38 — Log and audit retention are the documented defaults in "Configuration",** enforced by scheduled deletion;
neither is silently infinite. The runtime role can only append audit records (`03` stage 1), so audit pruning is an
operator command, `concord audit prune`, run under the migration credential on the operator's schedule (stage 7;
delegated, DOC-2).

**P60 — Agent runs follow the `09` P18 log rule.** Each run is logged by its run identifier, agent, channel,
outcome, and timings only, under `P33`'s correlation and retention. The backend's logging setup (`O7a`) configures
the PydanticAI, HTTP-client, and provider-library loggers so that they never emit a request or response body or
header, and logs a provider or tool exception by type and stack frames only. PydanticAI's OpenTelemetry and Logfire
instrumentation is off by default; whether an operator key enables it, with content capture always disabled, is
delegated (DOC-2). Run records are PostgreSQL data, not logs, and their retention is `agents.run_record_retention_days`
(`09` P17); metric labels follow `P37`.

### Backup, restore, and retention

**P39 — Backups cover PostgreSQL durable state, are consistent, and are taken by external operator tooling (decided,
ADR 0020 O5a, O5e).** The supported minimum is a daily `pg_dump` in custom format, run with the migration credential
(`P15`); point-in-time recovery tooling may replace it if it meets the same retention and protection rules.
Event-log rows are included (RT-8). The deletion ledger is not part of this backup (ARCH-3; MSG-7). Taking,
encrypting, storing, and expiring backups is the operator's own tooling (scheduler, `pg_dump`, encryption, storage);
Concord ships no backup command and holds no backup key. The operator documentation gives a reference procedure
that meets `P39` to `P41`.

**P40 — Backups are encrypted with an operator-managed key, stored off the database host, and reachable only by the
operator's own accounts, never by the backend's OS user or the runtime database role (decided, ADR 0020 O5b, O5e).**
The key stays in the operator's tooling; `concord restore` takes an already decrypted file (`P42`). No S3, Ceph, or
Dragonfly assumption (ARCH-2).

**P41 — Backup retention is 90 days by default, configurable from 7 to 365 days, and the operator's backup tooling
deletes older backups (decided, ADR 0020 O5f, Q16c; MSG-5).** Concord validates the configured value, because ledger
retention derives from it (`P53`), and the reference procedure reads the same value. The targets are a recovery
point within 24 hours and recovery within 4 hours (ADR 0020 O5d).

**P42 — Restore is an operator command outside the product, with no product route (decided, ADR 0020 M4f, O6h).** It
is authorized by the operator running `concord restore --backup <path>` with database access, where `<path>` is a
decrypted `pg_dump` custom-format file; no service user or instance administrator can trigger it through the API. A
server recovery (ADM-11, ADM-15) is an audited product action, not a restore. On completion the restore writes an
audit record into the restored database with target type `restore` and the receipt's identifier as its target. The
receipt holds the backup's identification, its file name and digest (ADR 0020 O6i; delegated, DOC-2). A failed
restore is logged (`P34`) and leaves the deployment in restore-required mode (`P55`).

**P43 — Restore mode never exposes deleted content, and exposure fails closed (decided, ADR 0020 M4d, O6e, O6f;
ADR 0021).** `concord restore` runs with the backend stopped or in restore mode, in which every user HTTP request and
WebSocket upgrade is refused with `503` and `RestoreInProgress` and readiness is false. It first takes the ledger
writer lock (`P56`), then resolves the pending entry, if any: against the live database when it is reachable
(`P53`), and otherwise by treating it as committed, appending its commit marker, and reapplying it in step 2, so
content is deleted rather than revealed (ADR 0021). It then sets the restore-in-progress flag next to the ledger,
loads the backup, and sets the flag in the loaded database. No user write can occur while
the steps run, in this order:

1. Verify the ledger (`P54`, checks 1 and 2).
2. Reapply, in sequence order, every committed entry after the restored database's anchored sequence (`P53`
   "Reapply"), skipping cancelled entries (MSG-8 step 1; MSG-13).
3. Enforce edit-history retention: versions whose age, measured from when a newer version replaced them, has reached
   the configured period are removed (MSG-3; ADR 0020 Q16b).
4. Invalidate every session and every outstanding invitation in the restored data, so every account must sign in
   again (MSG-8 steps 3 to 5).
5. Lock every account the ledger shows changed its password after the anchored sequence (MSG-12; ADR 0020 M4i).
6. Verify the result (`P54`, checks 3 and 4), write the restore receipt and the audit record, record the ledger's
   committed head as the database's anchor, clear the flag in the database, then clear the flag next to the ledger.

Restore mode ends only when every step succeeds. If any step fails, including a ledger that is missing, unreadable,
broken, or does not contain the restored database's anchor, the restore is refused, both flags stay set, the
deployment leaves restore mode for restore-required mode (`RestoreRequired` from then on and at every later start,
`P55`), and the failing step is reported without content.

**P44 — Backup and restore are tested by restoring (decided, ADR 0020 O5c).** Each backup is checked with
`concord restore --verify-only` (`P58`); a full restore drill runs every quarter in an isolated environment and is
discarded afterwards.

**P45 — A restored deployment does not resurrect events, content, sessions, invitations, old passwords, or undone
account and authority changes.** A backup is not a replay source (`04` P10c). Event rows carry no body (RT-4;
ADR 0020 M4g), so a restored event log cannot supply a deleted body; a client whose cursor falls outside retained
rows resyncs over HTTP (ADR 0020 M3a). A restored active store returns no deleted message or channel, no session or
invitation survives (MSG-8), a deleted account stays deleted, a deactivation or authority change made after the
backup stays in effect (MSG-13), and a password superseded after the backup can never authenticate again because the
account is locked until `concord account reset-password` (ADR 0020 M4i).

**P61 — Agent state in backups and restore (`09` P23).** Assignments, agent identifier rows, disclosure
acknowledgements, run requests, and run records are PostgreSQL state, so `P39`'s backup covers them; no agent
credential is in a backup, because credentials come only from the secret channel (`P14`). A restore treats them as
`09` P23 states: an agent removal from a channel is reapplied from the ledger in step 2 (`P53`), the first start
after the restore marks every pending run request failed before any run executes (`09` P7), and run records past
retention are removed by their normal purge, not by a restore step. No restore step calls a provider or a service
destination.

**P53 — The deletion ledger (decided, ADR 0020 M4b, O6a–c, as corrected by ADR 0021).**

- **Format:** append-only JSON lines, kept as segment files; a new segment starts at each UTC day (delegated,
  DOC-2). The hash chain runs across segments.
- **Location:** storage separate from the database and from its backups: a different volume or host, or object
  storage with write-once retention. A missing or unreachable location refuses startup (`DeletionLedgerUnavailable`).
- **Entry:** sequence number, time, action, target identifiers, for a message deletion the deleter kind the `04`
  tombstone records (author, administrator, or tagging user), and the SHA-256 of the previous entry; never content,
  a hash of a password, or a credential (MSG-13).
- **Actions:** the ledgered actions (Terms), plus three bookkeeping kinds: the genesis entry `concord setup` writes,
  a commit marker, and a cancellation.
- **Write order (ADR 0021):** under the writer lock (`P56`), a ledgered transaction (1) takes the next sequence and
  records it, with the new head hash, in the database as its anchor; (2) appends the entry and waits for a durable
  acknowledgement (fsync, or a confirmed object write); (3) commits; then appends a commit marker for that sequence
  and releases the lock. Authorization and validation finish before step 2, so a refused action writes no entry. A
  cancellation is appended only when rollback is certain (the database reported the rollback); if the commit outcome
  is unknown, the writer keeps the lock, so the backend admits no further ledgered write until the entry is resolved;
  it re-reads the database's recorded sequence on a fresh connection and appends the marker or the cancellation it
  finds; if it cannot reach the database, the backend stops and startup resolves the entry. Commit markers are ADR
  0021's mechanism for telling a crashed write from a committed one; `04` P15a applies the same order.
- **Reconciliation at startup (ADR 0021):** at most one entry can be pending, because writes are serialized. It is
  resolved against the database's recorded sequence, never by checking whether a target exists: if the database
  holds that sequence, a commit marker is appended; if not, a cancellation. Reconciliation runs only when the
  database's anchor is the pending entry or the committed entry immediately before it, and no restore-in-progress
  flag is set; otherwise the backend enters restore-required mode and `concord restore` resolves it (`P55`). The one
  exception is an interrupted setup: with no anchor in the database and no committed entry in the ledger (only
  genesis entries, each pending or cancelled, after a setup was interrupted once or more), the backend does not
  reconcile, refuses with `SetupRequired`, and the next `concord setup` appends the genesis cancellation and starts
  again (ADR 0021). A cancellation or marker naming any other entry is not accepted: verification ignores it,
  applies the entry, and reports it.
- **Reapply:** each committed entry after the anchored sequence is applied to the restored data in sequence order:
  - message deletion removes content and versions and leaves the tombstone with the recorded deleter kind (MSG-4;
    `04` P11a);
  - channel deletion deletes every message in that channel under MSG-4 and removes its assignments and grants
    (ADR 0021 Q9c);
  - server deletion applies Q5c;
  - account deletion applies Q15b and AGT-23;
  - deactivation and reactivation set the account's state, the later entry winning;
  - an instance-administrator grant or revoke sets the authority, the later entry winning;
  - an agent removal from a channel removes that assignment (ADR 0021 AG15);
  - a password change marks the account for step 5's lock.
- **Protection:** the backend appends through files opened in append-only mode, on storage where its OS user can
  append but cannot truncate, rewrite, or delete (an append-only attribute or write-once object retention). Only
  `concord ledger prune` removes data, run as a separate ledger operator account. Restoring the database or handling
  its backups gives no write or delete access to the ledger (MSG-7; ADR 0020 M4b). The restore-in-progress flag is a
  separate small file (or object) next to the ledger, not a segment; the backend's OS user may read it, and only the
  operator account that runs `concord restore` may set or clear it (delegated, DOC-2).
- **Anchoring (ADR 0021):** every ledgered transaction records the head sequence and hash (write-order step 1), and
  `concord setup` records the genesis anchor, so every backup, the first included, carries the exact point from
  which its restore reapplies. There is no periodic anchoring.
- **Retention and prune:** backup retention plus 7 days. `concord ledger prune` keeps the newest entry older than
  that cutoff and every entry after it (ADR 0021), so the anchor of any retained backup survives even when no
  ledgered action happened for longer than 7 days. It removes only whole segments every entry of which comes before
  that kept entry, never edits a segment, and never removes the segment holding the database's current anchor.
  Verification after a prune starts at the oldest retained entry.
- **Object-storage variant:** each entry (marker and cancellation included) is its own object, keyed by zero-padded
  sequence and written create-only, with compliance-mode write-once retention until the entry's time plus ledger
  retention; the confirmed write is the durable acknowledgement; a create that finds the key taken fails the write
  closed. A "segment" is one day's key prefix, and prune deletes objects whose retention has expired. The writer lock
  is still a local lock on the backend host (`P56`) (delegated, DOC-2).

If the ledger cannot be written, the ledgered action fails with `DeletionLedgerUnavailable` and its transaction rolls
back (write-before-commit).

**P54 — Ledger verification (decided, ADR 0020 O6d; checks replaced by ADR 0021).** A restore establishes that
(1) the hash chain is unbroken from the oldest retained entry to the committed head; (2) the restored database's
anchor (sequence and hash) appears in the chain; (3) after the reapply, every reapplied target is in its post-action
state: a deleted message has no content and only its tombstone remains, a deleted channel or server has no
messages, an account is deleted, locked, or deactivated as its last entry requires (or active after a later
reactivation), an authority is removed or granted as its last entry requires, and a removed agent is not assigned to that
channel; and (4) no entry is left pending.
The restore receipt records the counts from each step, the anchored sequence, and the sequence range applied, and is
stored in the restored database (ADR 0020 O6g).

**P55 — Restore-required mode is enforced at every start (decided, ADR 0021).** After configuration validation and
the schema check, and before serving, the backend reads the ledger's committed tail and both restore-in-progress
flags and compares the tail with the database's anchor. It enters restore-required mode when the ledger holds a
committed entry after the anchor, the anchor does not appear in the ledger, the database has an anchor and the
ledger is empty, a pending entry cannot be reconciled under `P53`, or either flag is set; a failed restore also
leaves it in this mode (`P43`). In that mode every user HTTP request and WebSocket upgrade gets `503` with
`RestoreRequired`, readiness is false, and only a successful `concord restore` clears it. A manual `pg_restore` or
any other replacement of the database is therefore gated. A database before setup with an empty ledger is not in
this mode, and neither is an interrupted setup (no anchor, no committed entry: only pending or cancelled genesis
entries); `SetupRequired` applies to both (AUTH-13; ADR 0021).

`RestoreInProgress` and `RestoreRequired` stay distinct: `RestoreInProgress` answers user traffic only while a
`concord restore` run is executing (restore mode, `P43`); `RestoreRequired` answers it whenever the deployment needs a
restore and none is running — after a start that met a condition above, or after a failed restore. Both are `503`
with readiness false.

**P56 — One ledger writer at a time (decided, ADR 0021: one exclusive OS lock file; its placement delegated, DOC-2).**
The backend and every `concord` command that appends to the ledger (`setup`, `admin grant|revoke`, `account
reset-password|deactivate|reactivate`, `restore` reconciliation) use the same writer: it takes an exclusive lock (a
lock file beside the ledger, held with an OS advisory lock) for the whole write order, then re-reads the tail to get
the current sequence and hash, since another writer may have appended. A writer that cannot take the lock within a
bounded wait fails with `DeletionLedgerUnavailable` and changes nothing. `concord ledger prune` and `concord restore`
take the same lock.

**P57 — Agent operations (AGT-6, AGT-11, AGT-17, AGT-19, AGT-20).** Model providers and service-tool destinations are
operator configuration; each provider and each destination is marked inside or external, and a missing mark refuses
startup rather than defaulting to inside. Service tools call only the configured endpoints. Agent credentials come
only from the secret channel (`P14`). `concord agents list` shows the build's registered agents and their external
status without a credential; registration itself and run behaviour are `09`'s.

**P58 — `concord restore --verify-only` is read-only (ADR 0020 O5c; delegated, DOC-2).** It loads the backup into the
scratch database named by `--scratch-database`, which must differ from the configured live database (else refused
with `ConfigurationInvalid`), and runs steps 1 to 6 of `P43` against it. It reads the ledger without the writer lock,
up to the tail present when it starts, and appends nothing: no marker, cancellation, or reconciliation, and a pending
entry is reported and treated as committed for the check. It sets no restore-in-progress flag, writes no receipt or
audit record outside the scratch database, never touches the live database or the running backend, and prints the
receipt counts and the pass or failing step. The scratch database is dropped at the end, whether the check passes or
fails.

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
verifies readiness, and deploys the matching frontend (`P62`). The backend reports its release version; a frontend whose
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

- **Fixed:** MSG-5, MSG-7, MSG-8, MSG-12, MSG-13, ARCH-3; mechanism `P53` to `P56` (ADR 0020 M4b; ADR 0021).
- **Residual:**
  - An operator who places the ledger on the database volume or lets the database host's accounts write it defeats
    MSG-7.
  - Anyone who can append as the backend's OS user can append a forged entry or cancellation. Only a cancellation of
    the single pending entry is accepted (`P53`), so a forgery can at most cancel a write whose commit outcome was
    never recorded; it cannot cancel a committed entry later.
  - If the process crashes after a commit but before its commit marker, and the database is replaced by a manual
    `pg_restore` of a backup taken at exactly that entry's predecessor before the backend restarts, startup cannot
    tell the entry from an aborted one and cancels it. The operator documentation therefore requires every restore to
    go through `concord restore`, which sets the flag first.
  - Audit records written after the backup are lost by a restore; the ledger restores the effect of the ledgered
    actions, not their audit records. ADR 0021 accepts this residual and does not copy audit records into the ledger;
    the restore's audit record names the backup point and the restore time, so the missing span is visible.
- **Requirements:**
  - A ledgered action recorded after backup B is discoverable and reapplied when B is restored, even if every
    database copy predates it.
  - Retention covers every restorable backup (backup retention plus 7 days).
  - A truncated or broken chain, or a missing anchor, is a refusal, never an empty correction set.
  - The receipt and audit record are retained in the restored database.
  - The ledger holds MSG-12 and MSG-13 facts by identifier and time only, and approves no other external store.
- **Owner:** this area, with `04` M4.

### Risk 2 — Exposure must fail closed, including when verification cannot run

- **Fixed:** MSG-8, WS-4; restore mode and restore-required mode (`P43`, `P55`; ADR 0020 M4d; ADR 0021).
- **Requirements:**
  - Restore mode and restore-required mode accept no service-user HTTP request and no WebSocket upgrade; they return
    `503` and readiness is false.
  - The restore-in-progress flag is persisted in the database and next to the ledger, so a crash or manual database
    replacement mid-restore cannot reach exposure.
  - The gate is enforced by the backend process state, not by a UI flag or convention.
  - A missing or failed step is a refusal, never a warning followed by exposure.
  - A fresh deployment missing required configuration reports unready and refuses the affected traffic.
  - The exposure decision is logged and audited (`P34`, `P42`).
- **Owner:** this area.

### Risk 3 — The event log in backups

- **Fixed:** ARCH-7, RT-1, RT-4, RT-8; ADR 0020 M3a–d, M4g.
- **Requirements:**
  - Event rows are in backups (RT-8), body-free, and follow backup retention.
  - A restored log is never a source of deleted content or a bypass of the active store's deletion state (`04` P11d).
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
  - The one-time password from `reset-password` carries 128 bits from a CSPRNG, is single-use, expires after 24
    hours, is shown only to the operator, and is never logged (ADR 0021).
- **Owner:** this area, with `02` A9, A10, A19.

### Risk 6 — The package name may be unavailable

- **Fixed:** OPS-1, EXT-1; working name and trusted publishing (ADR 0020 O1a–d as revised by ADR 0023).
- **Requirements:**
  - No name is reserved, registered, or published as part of this specification.
  - Availability of `concord-server` is confirmed at first publication; a substitute needs a new decision.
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

Key names were chosen at stage 2 (`O2a`, delegated, DOC-2) and are recorded below. Defaults and ranges are fixed by
the cited decisions.

- **Source and precedence (`O2a`, `P11`).** One TOML file, named by `concord … --config PATH` or else
  `$CONCORD_CONFIG`, is the only source of non-secret settings. A secret is a reference,
  `{ file = "/path" }` or `{ env = "VARIABLE" }`, never a value. An inline secret, including a password inside a
  database URL, is `ConfigurationInvalid` (`P14`).
- **Unknown keys and invalid values (`O2b`).** Both stop the process with `ConfigurationInvalid`. Every problem is
  reported at once, and a report never contains an input value (`P10`, `P13`).
- **Inspection (`P13`).** `concord config show` prints the values in effect, marks defaults, and shows each secret
  only by its source. `concord config check` validates and exits with status 2 on any problem.

| Property | Policy owner | Top-level key | Default when missing | Accepted values / status |
| --- | --- | --- | --- | --- |
| Approved origin | `02` A22 | `http.origins` | none; handshakes refused | a list of explicit `https` origins (the supported deployment has one), normalized and compared exactly; invalid stops the process (ADR 0020 A22a–c) |
| Trusted proxies | `02` A8 | `http.trusted_proxies` | none; startup refused outside development mode | list of IP addresses or CIDR ranges; only `X-Forwarded-For` (ADR 0020 A8c, A8d) |
| Development mode | this area | `development.enabled` (bind: `http.bind_host`, `http.bind_port`) | off | explicit on; loopback bind only, else startup refused (ADR 0020 O3d) |
| Registration rate limit | `02` A8 | `rate_limits.registration_per_source` (default 10) | safe default per client source, 1-hour window | configurable, never unlimited (AUTH-14; ADR 0020 A8b) |
| Sign-in rate limit | `02` A8 | `rate_limits.sign_in_per_source` (20), `rate_limits.sign_in_per_username` (10) | safe defaults per client source and per username, 15-minute window | as above |
| Invitation acceptance rate limit | `01` Q7, `02` A8 | `rate_limits.invitation_acceptance_per_source` (20), `…_per_account` (10) | safe defaults per client source and per account, 15-minute window | as above |
| Invitation issuance limit | `01` Q7 | `rate_limits.invitation_issuance_per_account` | 20 per account per hour | configurable (ADR 0020 Q7i) |
| Conversation-start limit (starting a conversation or resolving a peer) | this area (configuration owner); policy ADR 0021, `01` | `rate_limits.conversation_start_per_account` | 30 per account per hour | configurable, never unlimited; over the limit is `rate_limited` (ADR 0021) |
| Session lifetime | `02` A1 | fixed | 30-day absolute, 7-day idle | AUTH-6 (not configurable) |
| Concurrent sessions per account | `02` A6 | fixed | 10; the 11th sign-in revokes the oldest | not configurable (ADR 0020 A6a) |
| Argon2id parameters | `02` A7 | `passwords.argon2_memory_kib`, `passwords.argon2_iterations`, `passwords.argon2_parallelism` | 64 MiB, 3 iterations, parallelism 1 | never below 19 MiB and 2 iterations, never above 1 GiB, 10 iterations, or parallelism 4 (upper bounds delegated, DOC-2, as `02`); out of range stops startup (ADR 0020 A7c) |
| Previous-version retention | `01` Q16 | `retention.edit_history_days` | 90 days | 1–3,650 days (MSG-3; ADR 0020 Q16b) |
| Backup retention | `01` Q16 | `retention.backup_days` | 90 days | 7–365 days (MSG-5; ADR 0020 O5f, Q16c) |
| Backup schedule and type | this area | external operator tooling, not Concord configuration | daily `pg_dump`, custom format | or PITR meeting the same rules (ADR 0020 O5a; `P39`) |
| Backup encryption key and location | this area | external operator tooling; Concord holds no backup key | none; required | operator-managed key; off the database host (ADR 0020 O5b; `P40`) |
| Deletion ledger location | this area | `ledger.path` | none; startup refused | separate volume or host, or write-once object storage (ADR 0020 M4b; `P53`) |
| Deletion ledger variant | this area | `ledger.variant` | none; startup refused | `file` or `object` (`P53`; delegated, DOC-2) |
| CSRF secret | `02` A1 | secret channel | none; required | HMAC-SHA256 key; rotation invalidates every token (ADR 0021 A1d) |
| Ledger retention | this area | derived | backup retention plus 7 days | not separately configurable (ADR 0020 M4b) |
| Event-log retention | `04` M3 | `retention.event_log_days` | 7 days | at least 1 day (ADR 0020 M3a) |
| Per-connection queue bound | `04` M2 | `websocket.queue_bound` (default 1000) | delegated | overflow closes with "resync required" (ADR 0020 M2c) |
| WebSocket session revalidation interval | `02` A23 | fixed | at least every 30 seconds | WS-8; ADR 0020 A23a |
| Ordinary log retention | this area | `retention.log_days` | 30 days | configurable (ADR 0020 O7d) |
| Audit retention | `02` A18 | `retention.audit_days` | 1 year | at least 90 days (ADR 0020 A18c); storage PostgreSQL (AUD-5) |
| Database connection and pool | this area | `database.url`, `database.password`, `database.migration_url`, `database.migration_password`, `database.pool_size` | none; required | runtime and migration roles (ADR 0020 O9c) |
| Secrets (database passwords, provider and agent credentials, keys) | this area | file path or variable name | none; required where used | mounted file or environment variable only (ADR 0020 O2c) |
| Instance display name | `01` Q1 | `instance.display_name` | the instance identity | ADR 0020 Q1b |
| Model providers | `09` | `agents.providers.<name>` (`kind`, `model`, `location`, `credential`) | none; an agent naming one refuses startup | kind, model, inside or external mark (required); credentials from the secret channel (AGT-6, AGT-13) |
| Agent service-tool destinations | `09` | `agents.destinations.<name>` (`endpoint`, `location`, `credential`) | none; a tool naming one refuses startup | endpoint, inside or external mark (required, no default); tools call only these (AGT-20) |
| Agent context size N | `09` | `agents.context_size` | 20 | integer from 0 upwards; an agent may ask for fewer (AGT-11) |
| Agent run-record retention | `09` | `agents.run_record_retention_days` | 90 days | positive duration (AGT-17) |
| Agent run concurrency cap | `09` | `agents.concurrency` | 4 | positive integer (AGT-19; delegated, DOC-2) |
| Agent per-run timeout | `09` | `agents.run_timeout_seconds` | 120 seconds | positive duration (AGT-19; delegated, DOC-2) |
| Agent per-service-call timeout | `09` | `agents.service_call_timeout_seconds` | 30 seconds | positive duration, at most the per-run timeout (`09` P9; delegated, DOC-2) |
| List page size and cap | `05` S3 | `lists.page_size` (default 50), `lists.page_size_max` (default 200) | S3's | — |

Two requirements follow:

- A missing value for a security-relevant property never widens access or removes a limit (`P9`).
- A present but invalid value is reported and the affected feature fails closed; an invalid origin configuration
  stops the process (ADR 0020 A22c), and other values follow `O2b`.

## Errors

Operational error identifiers. Transport representation, status codes, and payloads belong to area 5, except that
restore mode and restore-required mode answer user traffic with `503` (ADR 0020 M4d; ADR 0021). The names are delegated (`O2d`).

| Error | Raised when | Status |
| --- | --- | --- |
| `ConfigurationInvalid` | A required value is missing or malformed, including a wildcard, non-`https`, or malformed origin entry, a secret given inline, a provider or destination without an inside or external mark, or a `--scratch-database` equal to the live database | origin, inline-secret, and agent-mark errors stop the process (ADR 0020 A22c; `P14`, `P57`); others per `O2b` |
| `TrustedProxyRequired` | No trusted proxy is configured outside development mode | startup refused (ADR 0020 A8d) |
| `DevelopmentModeNotLoopback` | Development mode is enabled with a non-loopback bind address | startup refused (ADR 0020 O3d) |
| `SchemaVersionMismatch` | The schema is older or newer than the package expects, was never migrated, has a shipped migration edited after shipping, or lacks a migration record (re-run `concord migrate up`) | serving refused with `503`, readiness false (`P29`; ADR 0020 O4e) |
| `DatabaseUnavailable` | The database cannot be reached when the backend starts | startup refused, so a supervisor restarts it (stage 3) |
| `AgentRegistrationInvalid` | Startup finds an invalid agent registration: a duplicate, malformed, reserved, or username-colliding identifier, an unsupported interface version, or an unconfigured provider, destination, or credential | startup refused before serving (`09` P2; name owned by `09`) |
| `MigrationIncomplete` | A migration run stopped before the chain's head; names the failed migration and the recorded version | `concord migrate up` exits 1 (`P28`) |
| `SetupRequired` | An operation is attempted before deployment setup completed, including after an interrupted setup (no anchor, no committed entry: only pending or cancelled genesis entries), which the backend does not reconcile and the next `concord setup` cancels | AUTH-13; not restore-required mode (`P53`, `P55`; ADR 0021); transport is area 5's |
| `SetupAlreadyCompleted` | `concord setup` runs after setup completed | refused (ADR 0020 A10c) |
| `InstanceIdentityInvalid` | `concord setup --instance-identity` is not a valid lowercase DNS name | refused, no change (ADR 0020 Q1a; name shared with `01`) |
| `AccountNotFound` | A `concord admin` or `concord account` command names no existing username | refused, no change |
| `ServerRequiresAdministrator` | `concord admin revoke` would leave a server with no member administrator | refused (ADM-9; name shared with `03`) |
| `RestoreInProgress` | User HTTP or WebSocket traffic arrives while a `concord restore` run is executing (restore mode) | `503` (ADR 0020 M4d; `P43`) |
| `RestoreRequired` | User HTTP or WebSocket traffic arrives in restore-required mode: a start met a `P55` condition, or a restore failed, and no restore is running | `503` until a `concord restore` succeeds (`P55`; ADR 0021) |
| `DeletionLedgerUnavailable` | The ledger location is missing or unreachable at startup, the writer lock cannot be taken, a ledgered action's append fails (the action fails), or a restore cannot read the ledger | startup refused or fail closed (MSG-7, MSG-8; `P53`, `P56`) |
| `RestoreVerificationFailed` | The chain is broken, the anchor is not in the chain, a reapplied target is not in its post-action state, or an entry is left pending | restore refused (`P54`) |
| `RestoreCorrectionsIncomplete` | Retention, session or invitation invalidation, or the M4i lock cannot be completed | restore refused (`P43`) |
| `FrontendNotBundled` | `concord frontend export` runs from an installation with no bundled frontend (a source checkout or editable install) | refused, no change (`P62`) |
| `ExportTargetNotEmpty` | `concord frontend export` names a non-empty directory without `--replace` | refused, no change (`P62`) |
| `ExportTargetInvalid` | `concord frontend export` names a path that exists and is not a directory, or one inside or containing the installed package | refused, no change (`P62`) |
| `ExportFailed` | `concord frontend export` cannot write, for example to an unwritable parent or a mount point under `--replace`, or another export into the same parent is running | refused, no change (`P62`); if undoing a failed write itself fails, the message names what is left |
| `BackupFileInvalid` | `concord restore --backup` names a file that is missing, unreadable, or not a `pg_dump` custom-format file | refused, no change (`P42`) |

Sign-in to an account locked by a restore (M4i) or deactivated is refused externally with `02`'s generic
`InvalidCredentials`; the locked or deactivated status appears only in operator logs and `concord` command output.

An operational refusal changes no application state. A migration failure leaves the recorded version at the last
successful migration (`P28`); a refused restore leaves the deployment in restore-required mode (`P43`, `P55`). Error
messages and logs never include a secret, session value, password hash, digest, or database error string containing
one.

## Additional dependencies

The dependency manifests are `backend/pyproject.toml` with `backend/uv.lock`, and `frontend/package.json` with
`frontend/package-lock.json`. The lockfiles pin every transitive version. Stages 1 and 2 added these (versions as resolved):

| Package | Version | Purpose |
| --- | --- | --- |
| `fastapi` | 0.165.0 | Backend web framework (OPS-1) |
| `click` | 8.5.1 | `concord` operator command line (`P52`) |
| `hatchling` | 1.33.0 | Backend build backend; also a dev dependency so the T1 build runs without isolation or network |
| `pytest`, `httpx` | 9.2.0, 0.29.0 | Backend tests (dev) |
| `vue` | 3.5.46 | Frontend framework (OPS-1) |
| `vite`, `@vitejs/plugin-vue`, `vue-tsc` | 8.4.0, 6.0.11, 3.3.14 | Frontend build and type check (dev) |
| `@vue/tsconfig`, `@types/node` | 0.9.1, 26.6.11 | Shared TypeScript configuration and Node types for build scripts (dev) |
| `typescript` | 5.9.3 | Pinned to 5.x because `openapi-typescript` 7.13 requires TypeScript 5 (dev) |
| `openapi-typescript` | 7.13.0, exact pin | The `D1` generator (dev) |
| `pydantic` | 2.14.4 | Configuration validation (stage 2; also FastAPI's model layer) |
| `uvicorn` | 0.55.0 | ASGI server for `concord serve` (stage 2), run with forwarded-header rewriting off |
| `websockets` | 17.4 | uvicorn's WebSocket implementation, without which `concord serve` cannot serve `/api/v1/events` (added at `10` stage 1) |
| `idna` | 3.20 | UTS 46 (IDNA 2008) origin host mapping, matching browsers rather than Python's IDNA 2003 codec (stage 2) |
| `alembic` | 1.20.1 | The `D2` migration tool (stage 3) |
| `sqlalchemy` | 2.1.9 | Database toolkit and engines (stage 3) |
| `psycopg[binary]` | 3.3.9 | PostgreSQL driver (stage 3) |
| `packaging` | 26.4 | Release-version comparison in the expand-and-contract check (stage 3) |
| `argon2-cffi` | 25.1.0 | Argon2id password hashing and verification, PHC strings (`02` P2, stage 1; ADR 0020 A7c) |

This document also names PostgreSQL's `pg_dump` (custom format) as the minimum backup tool and nginx only as a
shipped sample configuration (ADR 0020 O5a, O3a). Database tests use the `postgres:17` image, started locally with
`--pull never`.

## Delegated choices

Choices DOC-2 makes the implementer's. Each must satisfy its constraint, is recorded with the implementation's pinned
dependencies, and keeps tests hermetic.

| # | Delegated choice | Constraint the choice must satisfy | Source |
| --- | --- | --- | --- |
| D1 | OpenAPI-to-TypeScript generator, its exact version, and the command. **Chosen at stage 1:** `openapi-typescript` 7.13.0 (types only), run as `npm run api:generate` and checked by `npm run api:check` in `frontend/` | API-1: schema is the source; output committed, deterministic, not hand-edited; CI regenerates and fails on drift naming the files | DOC-2; API-1 |
| D2 | Migration tool, its invocation, and whether migrations run automatically or as an explicit operator step (`P26` proposes the explicit step). **Chosen at stage 3:** Alembic, as the explicit operator step `concord migrate up` under the migration credential; the serving process never migrates | OPS-3: forward-only, no down-migration, rollback is a restore through MSG-8 | DOC-2; OPS-3 |
| D3 | What the source distribution carries for the frontend: its source, or the prebuilt assets | A backend package built from the source distribution carries the same bundled frontend as one built from the checkout; the supported source for extension builds stays the repository at the release tag (`07` P10) | DOC-2; ADR 0023. Chosen at stage 1: the prebuilt assets, as `frontend-dist/`, never the frontend source. The package build (`backend/hatch_build.py`) builds the frontend first from a checkout and bundles its output as `concord/frontend/`; built from the source distribution it bundles `frontend-dist/`, byte for byte the same, with no Node. An editable install bundles nothing. |

The ledger segment cadence, the commit-marker entry's format, the flag file, the lock file's placement, the
object-storage layout (`P53`, `P56`; commit markers and the single lock file themselves are ADR 0021), the
`--verify-only` and `--backup` flags (`P58`, `P42`), `concord agents list` (`P57`), `concord frontend export`'s
name and flags (`P62`), forward-proxy support for agent
egress (`P59`), an agent tracing key (`P60`), the failed-restore audit rule (`P34`), and the backup credential
(`P15`) are this document's delegated choices (DOC-2), recorded with the implementation.

Owned by other areas: invitation encoding (SRV-12; `01`), safe default rate-limit thresholds (AUTH-14; `02`), the
Markdown renderer (MSG-10; `04`), cursor encoding (API-3; `05` D2), and counter serialization (RT-2; `04` D1).

## Dependencies on other documents

| Document | What this document uses | What stays there |
| --- | --- | --- |
| ADR 0016 | Every decision cited above | Rationale in the superseded records 0001 to 0015 |
| ADR 0020 | The answers cited throughout | Their rationale |
| `01-product-domain.md` | Retention values, deletion scope, invitation delivery, account deactivation | Q7, Q15, Q16 detail |
| `02-authentication-and-sessions.md` | Setup gating, operator commands' account effects, rate-limit domains, session rules, password change, session ending, `InvalidCredentials` for locked or deactivated accounts, CSRF derivation | A1, A6 to A10, A15, A18 to A23, A25, A26 |
| `03-roles-and-permissions.md` | Authorization context restored data must preserve; ADM-9 for `admin revoke` | Role catalogue and enforcement |
| `04-messaging-and-realtime.md` | Event log not the archive, event retention, tombstones and deleter kind, message and channel ledger entries, delivery lag, overflow | M1 to M6 |
| `09-backend-agents.md` | Agent configuration rows and their defaults, external classification (AGT-13, AGT-20), `AgentRegistrationInvalid`, agent egress (`P59`), the run log rule (`P60`), and agent state in backups (`P61`) | Registration, runs, tools, disclosure, run-record contents |
| `05-api-surface-and-generated-types.md` | Schema artifact, committed types, additive compatibility, CI drift check, version report, no backup or audit-read route | S1, S3, S4, S6; transport shapes |
| `07-frontend-extensibility.md` | Build-time extension packaging boundary, build manifest, and the extension-build source (EXT-1 to EXT-3; `07` P10) | Manifest, navigation contract, distribution |
| `08-federation-boundaries-and-coherence.md` | Instance-qualified state to back up and restore | Federation protocol, discovery, trust |

## Testing

All tests run without external network access, wall-clock sleeps, or dependence on test order. Build tests run in
a temporary directory outside the repository, resolve dependencies only from a pre-populated cache or local stub
index, and never publish. Database, migration, ledger, and restore tests use a local isolated PostgreSQL and
temporary data and ledger directories; append-only and write-once behaviour is exercised through a ledger storage
adapter that enforces those semantics (file and object variants), with an extra test against a real append-only
attribute only where the host allows it; expiry uses an injected clock; crashes are simulated by killing the writer at
an injected fault point; proxy behaviour is tested against a
test-configured local proxy built from the shipped sample or by asserting the contract. No test writes to a real
user's data or configuration directory, calls PyPI or npm, sends email, or starts Dragonfly, Ceph S3, or a broker.
Every case below is *determinable*. The agent rules here are tested in `09`: `AgentRegistrationInvalid` (`09` T1),
destination enforcement behind `P59` (`09` T11), the `P60` log rule (`09` T21), and `P61` (`09` T26, T27).

1. **T1 — The package builds offline, carries the bundled frontend, and contains no credential.** Given a clean checkout
   and a pre-populated cache, when the frontend and then the backend package build, then neither makes a registry
   request; the backend package contains the application, migrations, schema artifact, `concord` entry point, and the
   bundled frontend with its build manifest, and no frontend source or build scaffold; the build manifest records the
   release version from `backend/src/concord/_version.py`, and a version copy elsewhere that differs from it fails the
   test; and a scan of artifacts and build logs finds no fixture value marked as a potential secret (ADR 0020 O1b, O1c
   as revised by ADR 0023; `P1` to `P3`, `P5a`).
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
15. **T15 — Ledger prune and retention validation use the configured retention.** Given the default
    90-day backup retention (cutoff 97 days), an injected clock, and ledger segments whose newest entries are 99, 98,
    and 96 days old, when `concord ledger prune` runs as the ledger operator account, then only the 99-day segment is
    removed whole, the 98-day segment survives because it holds the newest entry older than the cutoff, no remaining
    segment is edited, and the result is logged. Given a quiet period longer than 7 days — entries 120 days old, then
    none until 5 days ago — prune keeps the newest 120-day-old entry and everything after it, and a restore of a
    retained backup anchored at that entry still verifies; a segment holding the database's anchor is never removed;
    a configured backup retention of 6 or 366 days is rejected with `ConfigurationInvalid`. Backup expiry itself is
    external operator tooling and is checked against the reference procedure, not by a Concord test (ADR 0020 O5f,
    M4b; `P39`, `P53`).
16. **T16 — Restore mode is not reachable.** Given `concord restore` in progress, when an HTTP request and a
    WebSocket upgrade are attempted before every step succeeds, then both get `503` with `RestoreInProgress` and no
    data or event, and readiness is false; once the run fails, the same requests get `RestoreRequired` instead
    (ADR 0020 M4d; `P43`, `P55`).
17. **T17 — Every ledgered action after the backup is reapplied.** Given a backup and, after it, a message deletion by
    an administrator, a channel deletion, an agent removal from a channel, an account deletion, a deactivation, an
    instance-administrator grant and a revoke, and a password change, when `concord restore --backup <file>` runs, then
    before exposure the message has only its tombstone with deleter kind "administrator", the channel's messages,
    assignments, and grants are gone, the removed agent is no longer assigned, the account is deleted and none of its
    agent acknowledgements remains (AGT-23), the deactivated account is deactivated, the authority matches the later
    entry, the changed-password account is locked, and the receipt records the anchored sequence, the range applied, and
    each count (MSG-13; ADR 0021; ADR 0020 O6g; AGT-23).
18. **T18 — A broken or short ledger refuses exposure.** Given a ledger that is missing, has a broken hash chain, or
    does not contain the restored database's anchor, when the restore runs, then it fails with
    `DeletionLedgerUnavailable` or `RestoreVerificationFailed`, both restore-in-progress flags stay set, user traffic
    then gets `RestoreRequired`, the next start enters restore-required mode, and the failing step is reported without
    content and writes no audit record (ADR 0021; `P43`, `P54`).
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
25. **T25 — Secret rotation is a restart and exposes no old value.** Given a database password supplied by
    a mounted file, when the file is replaced and the backend restarts, then it connects with the new value, the old
    value is in no artifact or log, and no migration runs; given a CSRF secret rotation, a token issued before it is
    refused and the next session read returns a fresh token; given a secret written inline in the configuration file,
    the process stops with `ConfigurationInvalid` whatever other values are present (ADR 0020 O2c, O9b; ADR 0021 A1d;
    `P14`).
26. **T26 — The runtime role cannot alter the schema.** Given the runtime credential, when it attempts a schema
    change, then the database refuses; the migration credential succeeds in an isolated test database
    (ADR 0020 O9c).
27. **T27 — The ledger survives independently of the restored database and its backups.** Given a ledger
    storage adapter that allows only append (file variant) or create-only write-once objects (object variant), and a
    backup taken before a later deletion, when the database and every backup copy are replaced, then the deletion is
    still discoverable; truncating, rewriting, or deleting a segment or object through the backend's account is refused
    by the adapter; and the database credentials grant no access to the ledger (MSG-7; ADR 0020 M4b; `P53`).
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
32. **T32 — Setup creates the first instance administrator once and writes the genesis anchor.** Given setup
    incomplete and an empty ledger, when `concord setup --username alice --instance-identity chat.example.test` runs
    with the password on stdin, then the instance identity is set, exactly one instance administrator exists,
    registration opens, the ledger holds a genesis entry with its commit marker, the database's anchor names it, and
    no credential is logged; a password passed as a flag or environment variable is rejected; an unavailable ledger
    refuses setup with `DeletionLedgerUnavailable` and creates nothing; a run killed between append and commit leaves
    no account and no anchor, the next backend start appends nothing and refuses with `SetupRequired` (not
    `RestoreRequired`), and the next `concord setup` appends a cancellation for the pending genesis entry, then a new
    genesis entry with its commit marker, and completes; `--instance-identity Chat_Example` fails with
    `InstanceIdentityInvalid` and creates nothing; a run after completion fails with `SetupAlreadyCompleted` (AUTH-13;
    ADR 0020 Q1a, A10a–c; ADR 0021).
33. **T33 — Rate limits count the trusted-proxy-established source.** Given a trusted proxy `10.0.0.1` and requests
    with `X-Forwarded-For: 198.51.100.7, 10.0.0.1` and `203.0.113.9, 10.0.0.1`, when each signs in, then they are
    counted as separate sources; a request from a non-trusted peer carrying a fresh `X-Forwarded-For` is counted as
    its socket peer and the fallback is logged; with no override each domain applies its default window (1 hour
    registration, 15 minutes sign-in and acceptance), never no limit; with no override, the 31st conversation start
    by one account within an hour is refused with `rate_limited` (AUTH-14; ADR 0020 A8b, A8c; ADR 0021).
34. **T34 — A revoked session's WebSocket closes without waiting for revalidation.** Given a connection and a clock
    advanced under 30 seconds, when the session is revoked or signed out, then the connection closes before the next
    revalidation, while a separate connection that lost a resource's access stays open and receives a
    `stream_ended` frame for that stream (WS-8, WS-9, RT-6; ADR 0020 M5c).
35. **T35 — An invitation code is stored only as a digest.** Given an issued invitation, when stored rows and a
    backup are inspected, then only the code's SHA-256 digest appears, the code is accepted once, and a modified code
    is refused (SRV-11, SRV-12; ADR 0020 Q7c).
36. **T36 — Ledger verification evidence is produced before exposure.** Given an intact ledger and a completed
    reapply, when the restore finishes, then the receipt in the restored database records each step's counts and the
    sequence range, and an audit record names the backup and the receipt; when a reapplied target is not in its
    post-action state (a deleted message still has content, a revoked authority remains) or an entry is left pending,
    the restore fails with `RestoreVerificationFailed`; a tombstone alone passes check 3 (ADR 0021; ADR 0020 O6g, O6i).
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
41. **T41 — A restore locks accounts whose password changed after the backup (revised to ADR 0020 M4i).**
    Given an account whose password changed after the backup's anchor, when the restore completes, then the account is
    locked, sign-in with the restored password is refused with `InvalidCredentials` and the response does not reveal
    the lock, the lock appears only in the operator log and `concord` output, and after
    `concord account reset-password` the one-time password signs in once and requires a change; an account whose
    password did not change after the backup is not locked (MSG-12).
42. **T42 — The operator command grants and revokes instance-administrator authority subject to the
    invariant.** Given a running deployment, when `concord admin grant --username bob` runs, then Bob's next request
    carries the authority without restart and one ledger entry with its commit marker records the grant; when
    `concord admin revoke --username bob` runs while Bob is a server's only member administrator, it fails with
    `ServerRequiresAdministrator`, the authority remains, and no ledger entry is written; a successful revoke leaves
    Bob's sessions valid and is ledgered; a repeated grant writes no entry; an unknown username fails with
    `AccountNotFound`; both are audited with actor "operator"; no in-product route grants or removes the authority
    (ADM-8, ADM-9, MSG-13; ADR 0020 A10d, A10e, O9f–h).
43. **T43 — An audited action fails when its audit record cannot be written.** Given an audited action and an audit
    store forced to fail, when the action runs, then it fails and reports failure, and no completed action exists
    without its record (AUD-4; `O7g`).
44. **T44 — Ledger write order, cancellation, and reconciliation (ADR 0021).** In an isolated PostgreSQL
    with an injected fault point: given a message deletion whose append fails, then the deletion fails with
    `DeletionLedgerUnavailable` and the message remains; given a refused deletion, then no entry is written; given an
    append that succeeds and a transaction the database reports rolled back, then a cancellation follows and a later
    restore does not apply it; given a connection lost during `COMMIT`, then no cancellation is appended, a second
    ledgered write waits on the lock and writes nothing until the entry is resolved on a fresh connection to a commit
    marker or a cancellation by the recorded sequence, and with the database unreachable the backend stops and the next
    start resolves it; given a kill between append and commit, then the next start appends a cancellation
    because the database does not hold that sequence; given a kill after commit but before the commit marker, then the
    next start appends a commit marker because the database holds the sequence, although the message's tombstone row
    still exists; given a password change killed after commit, then startup marks it committed, never cancelling it by
    target existence; a cancellation appended for an already-marked entry is ignored by verification and reported.
45. **T45 — Development mode and trusted-proxy startup gates.** Given no trusted proxy and development mode off, when
    the backend starts, then it exits with `TrustedProxyRequired`; given development mode on with a non-loopback
    bind, it exits with `DevelopmentModeNotLoopback`; given development mode on with a loopback bind and an
    `http://127.0.0.1` origin, it starts and logs a warning (ADR 0020 A8d, O3d).
46. **T46 — The proxy serves the specified CSP and transport headers.** Given the sample proxy
    configuration, when the frontend document and an API response are fetched, then the `Content-Security-Policy`
    header equals `P20a` with the deployment's `wss:` origin including a non-443 port when configured, every response
    carries `Strict-Transport-Security: max-age=31536000` and `X-Content-Type-Options: nosniff`, the built frontend
    contains no `data:` font, and the sample configuration enables no body logging (ADR 0020 O3e; ADR 0021; `P22`).
47. **T47 — Restore-required mode is entered at every start.** In an isolated PostgreSQL: given a database replaced
    by a manual `pg_restore` of a backup older than the ledger's committed head, then on start every HTTP request
    and WebSocket upgrade gets `503` with `RestoreRequired`, readiness is false, and no reconciliation cancels any
    entry; the same holds when either restore-in-progress flag is set, when the database's anchor is absent from the
    ledger, and when the database has an anchor and the ledger is empty; given a database before setup and an empty
    ledger, or no anchor and a ledger with no committed entry (a pending genesis entry, earlier cancelled genesis
    entries, or both), it starts, appends nothing, and refuses registration with `SetupRequired`; given no ledger
    location, it refuses to start with `DeletionLedgerUnavailable`; after `concord restore` succeeds, the next start
    serves (ADR 0021; `P55`).
48. **T48 — The backend and the CLI serialize ledger writes.** Given the backend deleting messages and
    `concord account reset-password` running concurrently against one ledger, when both append, then sequences are
    contiguous, the chain verifies, each writer re-read the tail after taking the lock, and each database anchor names
    its own entry; given the lock held past the bounded wait, the waiting action fails with `DeletionLedgerUnavailable`
    and changes nothing (`P56`).
49. **T49 — `--verify-only` changes nothing outside the scratch database.** Given a live database, a ledger with a
    pending trailing entry, and a backup file, when `concord restore --verify-only` runs, then it reports each step's
    counts, the ledger's bytes or objects are unchanged, no flag is set, the live database and running backend are
    unchanged, and the scratch database no longer exists afterwards; the same holds when the check fails; a
    `--scratch-database` equal to the live database is refused with `ConfigurationInvalid` (`P58`; ADR 0020 O5c).
50. **T50 — `concord restore` input and the persisted flag.** Given a missing or non-custom-format file, when
    `concord restore --backup` runs, then it fails with `BackupFileInvalid` and nothing changes; given a restore killed after
    loading the backup, then both flags remain and the next start is in restore-required mode; given a pending entry
    and a reachable live database, the restore resolves it against the live database before loading; given a pending
    message-deletion entry and an unreachable live database, the restore treats it as committed, appends its commit
    marker, and reapplies it, so the restored message has only its tombstone; given a successful restore, both flags
    are cleared, the database's anchor equals the ledger's committed head, and an audit record names the backup file
    and receipt (`P42`, `P43`; ADR 0021).
51. **T51 — The operator's one-time password follows ADR 0021.** Given an injected clock and CSPRNG, when
    `concord account reset-password` runs, then the password carries 128 bits, a ledger password-change entry is
    written, it signs in once and a second use is refused, a use at exactly 24 hours after issue is refused, and a
    deactivated account stays deactivated (ADR 0021; ADR 0020 A9a, M4i).
52. **T52 — Agent operator configuration and listing.** Given a provider or service destination without an inside or
    external mark, the backend refuses to start with `ConfigurationInvalid`; given an inside provider and an external
    service destination, `concord agents list` shows that agent as external with the provider and destination names
    and no credential; with no override, context size is 20, run-record retention 90 days, the run concurrency cap
    4, the per-run timeout 120 seconds, and the per-service-call timeout 30 seconds, and a service-call timeout above
    the run timeout is rejected; a service tool asking for an endpoint not configured is refused (AGT-11, AGT-17,
    AGT-19, AGT-20; `P57`).
53. **T53 — Fixed values and the serving credential.** Given a configuration key for the concurrent-session cap, then
    validation rejects it as unknown and the cap stays 10; given Argon2id memory of 2 GiB, 11 iterations, or
    parallelism 5, startup stops with `ConfigurationInvalid`; given a started backend, its database session runs as the
    runtime role, and with an automatic migration mode the migration step has exited before the serving process opens
    its listener (ADR 0020 A6a, O9c; `P15`).
54. **T54 — The bundled frontend is exported for the proxy.** Given the backend package installed in a temporary
    environment with no database configured and no Node executable on the path, when `concord frontend export`
    writes to an empty temporary directory, then the directory holds exactly the bundled frontend's files, byte for
    byte, including its build manifest with the package's release version. Given a directory holding another
    release's files, the command replaces them or refuses with nothing changed, as its delegated handling chooses,
    and never leaves files of both releases (ADR 0023; `P62`).

## Acceptance criteria

- [ ] The backend package builds from one clean checkout, frontend first, offline given a prepared cache; neither the
  artifact nor a build log contains a credential, test secret marker, or deployment configuration; the bundled
  frontend's build manifest records the package's release version.
- [ ] The backend package carries the application, the migration chain, the schema artifact, the `concord` CLI, and
  the bundled frontend without its source; `concord frontend export` meets `P62`; generated TypeScript meets API-1.
- [ ] Publishing is a CI action through trusted publishing to PyPI with provenance, and nothing is published to npm;
  no package name is reserved or published by this specification.
- [ ] Configuration validates as a whole; unknown and malformed values are reported; an invalid origin stops the
  process; a missing security-relevant value never widens access; secrets come only from named files or environment
  variables and are redacted in inspection output; every key is recorded in "Configuration" when named.
- [ ] Invitation codes satisfy SRV-12 and SRV-13 in every log, access log, error body, crash report, metric label,
  audit record, and backup.
- [ ] A supported deployment matches OPS-2 and the `P20` contract; the backend terminates no TLS; the CSP is `P20a`;
  the trusted-proxy rule and startup refusal hold; HSTS and `nosniff` are sent; body logging is off; development
  mode is loopback-only.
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
- [ ] The operator documentation's reference backup procedure (external tooling) takes daily, consistent,
  encrypted, off-host backups and deletes them after the configured retention; each is verified with the read-only
  `--verify-only`; drills run quarterly.
- [ ] The ledger meets `P53` and `P56` (MSG-12 and MSG-13 scope, ADR 0021 write order and commit markers,
  reconciliation by recorded sequence, per-transaction and genesis anchors, one serialized writer, segments pruned
  whole, append-only or write-once storage) and a restore meets `P43` and `P54`, writing a receipt and an audit
  record; any failure leaves the deployment in restore-required mode; every start enforces restore-required mode
  (`P55`); no other external durable store is introduced (ARCH-3).
- [ ] A restored event log does not resurrect deleted content.
- [ ] Measured results are documented against the O8a and O5d targets; queues and pools are bounded and visible; no
  scaling, replica, broker, shared cache, Dragonfly, or Ceph S3 assumption is introduced.
- [ ] Upgrades are operator-initiated, deploy frontend and backend of one release together after a verified backup,
  drain WebSockets, and show the version-mismatch banner; no auto-update.
- [ ] Operational failures are reported without secrets or internal detail, and a refused operation changes no state.
- [ ] `D1` to `D3` are chosen within their constraints and recorded with pinned dependencies; the agent
  configuration rows and `concord agents list` behave as `P57` states; agent egress, run logging, and agent state
  in backups follow `P59` to `P61`.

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

None. ADR 0021 settled the last item: audit records written after a backup are lost by its restore, an accepted residual
whose span the restore's audit record makes visible (Risk 1). Answered by ADR 0020: O1a–d (O1a–c as revised by ADR
0023), O2c, O3a, O3d, O3e, O3g, O4c, O4e, O5a–f, O6a–j, O7b, O7d, O7e (by A18c, A18d), O7f (by A18e), O7i, O8a, O8b,
O8d, O8e, O9a–c, O9e–i.

### Deferred until after the first release

None of this document's questions is deferred. ADR 0020's deferred items (A24, S1a, Q4b, E8b, F1–F12) belong to
`02`, `05`, `01`, `07`, and `08`.

### Delegated to the implementer (DOC-2)

- **D1** — OpenAPI-to-TypeScript generator, version, and command, within API-1.
- **D2** — Migration tool and whether migrations run automatically or as an explicit operator step, within OPS-3.
- **D3** — closed at stage 1: the source distribution carries the prebuilt assets (the D3 row).

### Delegated by ADR 0017

Delegated under DOC-2 (ADR 0017). Each choice must meet the constraint stated with it and is recorded with the
implementation's pinned dependencies.

- **O2a** — closed at stage 2: one TOML file (`--config` or `$CONCORD_CONFIG`) as the only non-secret source,
  secrets as file or environment references, and the key names in "Configuration".
- **O2b** — closed at stage 2: an unknown key or invalid value stops the process with `ConfigurationInvalid`, and
  every problem is reported at once.
- **O2d** — Operational error identifier names in "Errors".
- **O3c** — Proxy WebSocket idle-timeout and keepalive values, within `P21` and area 4's keepalive decision.
- **O4a** — closed at stage 3: Alembic's `alembic_version` holds the recorded version, and `concord_migration_log`
  records each applied revision once with the SHA-256 of its file. A shipped migration edited later makes the schema
  unservable (`SchemaVersionMismatch`).
- **O4b** — closed at stage 3: a PostgreSQL session advisory lock serializes every migration run.
- **O4d** — How a non-transactional migration is declared, within `P28` (partial state requires restore).
- **O4f** — How build-time extension migrations join the chain, within `P32` and EXT-5.
- **O7a** — Log format, sink, and the redacted configuration-inspection output, within `P13`, `P33`.
- **O7c** — Whether a metrics backend is integrated, and metric names and units, within `P36`, `P37`.
- **O7g** — closed at `03` stage 1 (R6k): one PostgreSQL transaction, with the audit record written inside the
  action's transaction.
- **O7h** — Application and proxy access-log configuration, within SRV-13 and `P22`.
- **O8c** — WebSocket drain bound on shutdown and the client reconnect signal, within `P49` and area 4.
- **O9d** — closed at stage 3: the roles are whatever `database.url` and `database.migration_url` name, and the two
  must differ. The documentation and tests use `concord_runtime` and `concord_migrator`.

## Dev plan

Stages are sequential; each states its tests.

1. **Package skeleton and build boundary.** (Built for two packages; the ADR 0023 amendment below makes it one.)
   Package definitions with the working names and shared release version, the schema artifact step, committed
   generated TypeScript and the CI drift check (`D1`), the artifact-content rule, prebuilt assets plus buildable
   source without `data:` fonts, the frontend extension v1 build input and build manifest, and the CI
   trusted-publishing job (not run). Tests T1 to T3. **Completed 2026-11-28.** Migrations join the package at
   stage 3. T3's runtime-additivity half is exercised against more than the health operations at `05` stage 8. The
   build manifest records only the release, the host interface version, and the build list; `07` stage 2 completes
   it. T1 builds in an offline environment rather than asserting that no request was made.
   **Amendment for ADR 0023. Completed 2026-11-29.** The package build runs the frontend build first
   (`backend/hatch_build.py`, a Hatch build hook) and bundles its output, build manifest included, as
   `concord/frontend/` in the wheel, with no frontend source or scaffold; `D3` is recorded. The hook refuses a
   frontend whose manifest records another release, and an unpacked source distribution always uses its own
   `frontend-dist/`. `concord frontend export <dir> [--replace]` is built, with its directory handling in the `P52`
   row and four refusals in "Errors". `publish.yml` publishes only to PyPI, installing the frontend's dependencies
   first because the package build needs Node. `frontend/package.json` is private and carries no version: the
   frontend build reads the release from `backend/src/concord/_version.py` (`frontend/build/build-manifest.ts`), and
   a test fails if a version copy ever reappears and differs. The `-m build` tests copy the frontend beside the
   backend, build both offline, inspect the wheel and source distribution as T1 states (the source distribution's
   top-level entries included), rebuild the wheel from the source distribution with no Node on the path and compare
   the bundled files, check the release-mismatch refusal, and run T54 and the export refusals against the built wheel
   with no configuration and no Node; `ci.yml` is unchanged. Tests T1 and T54.
2. **Configuration and startup validation.** Single validation path, file and environment secret sources, the
   inline-secret refusal, precedence and unknown-key rules, redacted inspection, origin normalization and process stop,
   the trusted-proxy list and startup refusal, development mode, rate-limit defaults, fixed values, agent
   configuration rows, and required values; keys recorded in "Configuration". Tests T4 to T6, T9, T33, T45, T52
   (configuration part). **Completed 2026-11-28.** File and environment secret sources and the rejection of fixed values as unknown keys
   are tested. T4 checks the origin policy the handshake will consult; the handshake itself is `02` stage 6. T33's
   counting by trusted-proxy source is `02` stage 2; here only its defaults are checked. T52's `concord agents list`
   is stage 5, and its refusal of an unconfigured endpoint is `09`'s.
3. **Database roles and migration chain.** Runtime and migration roles, restart-based rotation, the ordered chain,
   recorded version, serialization, failure behaviour, the mismatch refusal, the expand-and-contract check, and the
   separate migration step; tool and mode recorded (`D2`). Tests T11 to T14, T25, T26, T53. **Completed 2026-11-28.** Each
   migration commits in its own transaction, so `O4d` (declaring a non-transactional migration) is not needed yet.
   Creating the two roles is the database administrator's step, documented with the operator procedures at stage 9.
   T25's CSRF-rotation part is `02` stage 5, and T53's session-cap and Argon2id parts were checked at stage 2.
   Readiness re-evaluating database reachability while serving is stage 7's.
4. **Deletion ledger writer.** Segments, file and object adapters, the ADR 0021 write order with commit markers and
   cancellation, the shared writer lock and tail re-read, startup reconciliation, per-transaction anchoring, the
   ledger location startup check, restore-required mode at every start, and prune. Tests T15, T27, T44, T47, T48.
   **Completed 2026-11-28.** Delegated choices (DOC-2): a segment is `YYYY-MM-DD.jsonl`, one canonical JSON object
   per line, and the chain hashes each line's bytes; the writer lock is `.writer.lock` and the file flag is
   `restore-in-progress`, both in the ledger directory, and the lock is taken on a read-only descriptor so the
   ledger operator account can share a lock file the backend created; the database's anchor and its
   restore-in-progress flag are single-row tables, the anchor writable by the runtime role and the flag only by the
   migration credential. The object adapter is built and tested against a test client, but no object-store client
   binding ships yet, so `ledger.variant = "object"` is refused with `ConfigurationInvalid` until stage 6 adds one
   (M4b unchanged). Still to come:
   - stage 8: T15's restore of a retained backup, T44's reporting of an ignored marker, and T47's clearing after
     `concord restore`;
   - `04`'s message deletion: T44's refused deletion writing no entry and the message remaining after a failed
     append, and T47's WebSocket upgrade refusal; `02` stage 3: T47's `SetupRequired` registration refusal; `02`'s
     password change: T44's password change killed after commit (here the writer and reconciliation are tested on
     the anchor alone);
   - stage 5: T48's `reset-password` as the CLI writer, simulated here by a second writer;
   - stage 9: T27's check that the database credentials grant no access to the ledger, a property of the
     deployment's OS accounts and storage;
   - the backend's process exit after an unreachable database follows a lost commit joins the ledgered endpoints;
     here the writer refuses every further write.
5. **Operator commands.** The `concord` CLI with `setup` (genesis anchor), `admin grant|revoke`,
   `account reset-password|deactivate|reactivate`, and `agents list`, each ledgered through stage 4's writer where
   MSG-12 or MSG-13 applies. Tests T10, T32, T42, T51, T52.
   Progress: `setup` (`02` stage 1), `admin grant|revoke` (`02` stage 7), `account reset-password` (`02` stage
   9), and `account deactivate|reactivate` (`01` stage 4) are built; `agents list` is `09`'s.
6. **Deployment topology and proxy contract.** The published contract and nginx sample, single public origin, no
   backend TLS, CSP, HSTS and `nosniff`, no body logging, upgrade and `Origin` pass-through, `X-Forwarded-For`
   handling, idle-timeout rule, fragment-only invitation links in access logs, prompt closure of revoked and expired
   sessions' connections, the ledgered password change, and the object-store ledger client: an S3-compatible
   binding for stage 4's object adapter that writes with compliance-mode Object Lock retention (`P53`), its pinned
   dependency recorded under "Additional dependencies", after which `ledger.variant = "object"` is accepted. Tests
   T7, T8, T27 (object variant), T29, T30, T34, T37, T38, T46.
7. **Observability.** Structured correlated logs and their retention, `concord audit prune` for audit retention, the
   operational event set, status-only liveness and readiness, delivery-lag and queue signals, the no-content metric
   rule, and audit records with the A18e fields and retention. Tests T20, T21, T43.
8. **Backup and restore.** The reference external backup procedure, `concord restore --backup` with the persisted
   flags, the six ordered steps with the MSG-13 reapply, receipt, audit record, M4i locks, and anchor reset,
   `--verify-only`, and rollback-as-restore. Tests T16 to T19, T28, T31, T35, T36, T39 to T41, T49, T50.
9. **Capacity, upgrades, and acceptance.** Measurements against O8a and O5d, the joint frontend-and-backend upgrade
   with a verified backup, the version-mismatch banner, WebSocket draining and overflow closure, and the full
   acceptance pass, including the ledger's OS-account separation (the database credentials and the backend's account
   cannot truncate, rewrite, or delete the ledger). Tests T22 to T24, T27 (OS accounts and credentials), and the
   acceptance criteria.

Only the user's separate request starts implementation, and this document becomes `active` only when its stages are
complete and its tests pass.
