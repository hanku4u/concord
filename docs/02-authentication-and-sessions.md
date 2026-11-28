---
status: proposed
description: Specifies first-release registration, local sign-in and sign-out, server-side cookie sessions with a ten-session cap and revoked-session WebSocket closure, signed-in known-password change, first instance-administrator bootstrap and the operator account commands, abuse prevention with trusted-proxy rate-limit sources, operator-assisted recovery in place of self-service recovery, digest-stored invitation codes, and the durable audit rule, with the mechanics ADR 0020 settles.
---

# 02 Authentication and sessions

## Purpose

This document covers area 2 of the planned specification set, "Authentication and identity": open registration,
local username-and-password sign-in, sign-out, the session lifecycle over HTTP and the WebSocket handshake,
signed-in known-password change, the deployment-setup step that creates the first instance administrator, abuse
prevention, the absence of self-service recovery, and the audit of administrator actions on credentials, sessions,
content access, and recovery. It builds on ADR 0016, ADR 0020, and `01-product-domain.md` and contradicts none. It
authorizes no implementation (DOC-1).

Statements are **decided** (an ADR 0016 ID or an ADR 0020 answer, cited, not restated) or **proposed** (`P<n>`,
this document's proposal; the user may accept, replace, or reject each). The question IDs (`A<n>`) survive only in
"Open questions" as the keys ADR 0020 answers.

## Confirmed requirements

The governing decisions are in ADR 0016 and ADR 0020; this document cites them and does not restate them.

- ARCH-2 (single process), ARCH-3 (PostgreSQL holds durable state; ledger exception), ARCH-4 (HTTP plus WebSocket)
- ID-1 (instance-aware identity), ID-2 (unique username, sign-in handle), ID-3 (open registration)
- ADM-6 (instance-administrator authority), ADM-8 (operator command grants and removes it), ADM-9 (member
  administrator invariant)
- SRV-11 to SRV-13 (invitation validity, digest storage, log secrecy)
- MSG-8 steps 3–5 (restore invalidates sessions and invitations), MSG-9 and MSG-12 (post-backup password changes
  are ledgered and lock the account on restore), MSG-10 (safe rendering)
- AUD-1 to AUD-5 (audited actions, record content, durability, coupling, PostgreSQL storage)
- OPS-2 (single origin behind TLS proxy), DOC-2 (delegated choices)

Username rules are ADR 0020 Q2a–c (lowercase-folded, 3–32 characters, reserved names, immutable, never reused),
display names Q3a–c, and account deletion and deactivation Q15a–c; identifier format stays with `01` Q4.

### Authentication security

- AUTH-1 (local sign-in; SSO deferred), AUTH-2 (server-side revocable session), AUTH-3 (digest only stored),
  AUTH-4 (CSPRNG, ≥128 bits), AUTH-5 (never in URLs or logs), AUTH-6 (30-day absolute, 7-day idle)
- AUTH-7 (cookie attributes), AUTH-8 (synchronizer-token CSRF), AUTH-9 (Argon2id, 12–128 characters), AUTH-10 (no
  email verification, no self-service recovery)
- AUTH-11 (known-password change revokes other sessions), AUTH-12 (administrator may end a session, never reset a
  password), AUTH-13 (setup before registration), AUTH-14 (three rate-limit domains, trusted-proxy source),
  AUTH-15 (SSO linking requires proof), AUTH-16 (lifetime and cookie fixed)
- WS-1 (handshake-time authentication), WS-2 (session cookie, no ticket), WS-3 to WS-7 (origin rules), WS-8
  (30-second revalidation; revoked session closes immediately), WS-9 (session event versus authorization event)
- RT-5, RT-6 (delivery-time authorization; lost access filters one resource)

## Scope

In scope: registration of a local account, credential storage at rest, local sign-in and sign-out, the session
lifecycle and an account's own session list, known-password change, the bootstrap of the first instance
administrator and the operator account commands, the authentication half of abuse prevention, operator-assisted
recovery, the audit record rule, and the constraints that keep a later GitLab OIDC integration from forcing an
identity remodel.

Out of scope: see "Out of scope".

## Terms

- **Visitor** — a client that holds no valid session.
- **Credential** — secret material proving an account's identity to this instance; in the first release, exactly
  one local password per account, kept in its own table (ADR 0020 A12).
- **Session** — server-recognized authenticated state created by a successful sign-in or registration and ended by
  sign-out, expiry, or revocation (AUTH-2).
- **Session credential** — the opaque value the browser holds in the session cookie (AUTH-4, AUTH-7).
- **Deployment setup** — `concord setup --username <name>`, run once per instance before public registration
  opens, which creates the first instance administrator (AUTH-13; ADR 0020 A10a).
- **Bootstrap administrator** — the instance administrator deployment setup establishes.
- **Locked account** — an account whose password changed after the restored backup's point in time; sign-in is
  refused until an operator reset (MSG-12; ADR 0020 M4i).

## Registration

Registration accepts a username, a password, and an optional display name, and nothing else (ADR 0020 A3); it
collects no email address and has no verification step (ADR 0020 A2a, A2b). It creates exactly one account, needs
no invitation (ID-3), and creates no server membership and no invitation. A username already held fails with
`UsernameAlreadyTaken` and creates no account (`01-product-domain.md` journey 1, T1); format and reserved-name
refusals are `01`'s (ADR 0020 Q2b). Setup gating and non-promotion: AUTH-13. The request must carry an `Origin`
exactly matching the approved origin (ADR 0020 A1d).

### Proposed behaviour

- **P1 — Registration is atomic.** The account, its credential, and its first session are all committed, or none
  is.
- **P2 — Credentials are never stored or returned in recoverable form.** The password is NFC-normalized and hashed
  with Argon2id (64 MiB, 3 iterations, parallelism 1, 16-byte salt, 32-byte output, PHC string; ADR 0020 A7a, A7c)
  through a maintained password-hashing library and verified with that library's verification function. The
  plaintext never reaches the database, logs, error payloads, or responses.
- **P3 — Duplicate usernames are refused at commit, not only by a prior check.** Concurrent registrations for one
  username yield at most one account; the loser receives `UsernameAlreadyTaken`. Comparison is on the
  lowercase-folded value (ADR 0020 Q2a).
- **P4 — A successful registration signs the new account in** (revised to ADR 0020 A4). It issues a session exactly
  as sign-in does (P10, P11, P20); the response carries no other session material.
- **P5 — A registration response never echoes the password** or any hash, salt, or internal identifier the client
  does not need.
- **P6 — Registration opens as soon as setup completes and stays open.** The first release has no operator switch
  to close it (ADR 0020 A2c).

## Local sign-in

Sign-in authenticates a local account by username and password (AUTH-1) and yields a session usable for HTTP
requests and the WebSocket handshake (AUTH-2, WS-2). The request must carry an `Origin` exactly matching the
approved origin (ADR 0020 A1d).

### Proposed behaviour

- **P7 — A failed sign-in creates or upgrades nothing.** No partial authentication state survives.
- **P8 — Sign-in does not disclose whether a username exists** (decided, ADR 0020 A5). Every failed sign-in gets
  the same generic `InvalidCredentials` refusal and, as far as reasonably possible, the same observable timing. A
  locked (MSG-12) or deactivated (ADR 0020 Q15a) account is refused the same way, whatever password is presented.
- **P9 — Sign-in matches the lowercase-folded username** (ADR 0020 Q2a).
- **P10 — Session issuance does not depend on the credential type.** Sign-in verifies *a* credential and issues
  the session the same way whatever verified it, so a later OIDC flow reuses issuance.
- **P11 — A successful sign-in creates exactly one new session** and sets only the session credential; it never
  returns the password or hash. An account holds at most 10 sessions; the sign-in that would create the 11th
  revokes the oldest, whose WebSocket closes under WS-8 (ADR 0020 A6a).
- **P12 — No multi-factor authentication exists in the first release** (decided, ADR 0020 A13).
- **P43 — A successful sign-in rehashes a weaker stored hash.** A hash below the configured Argon2id parameters is
  replaced in the same transaction (ADR 0020 A7c). Sign-in never applies the password policy (ADR 0020 A7d).

## Sign-out

- **P13 — Sign-out ends the session used for the request.** Afterwards an HTTP request bearing it is
  unauthenticated, and every WebSocket it authenticates is closed under WS-8, whether sending or only receiving.
  Delivered content is not retracted; a lost resource authorization is the different event in WS-9.
- **P14 — Sign-out is idempotent.** Signing out with an already-ended session leaves the client signed out rather
  than returning an error that reveals whether the credential was real.
- **P15 — Sign-out ends only the current session** (decided, ADR 0020 A6c). Ending others is the session-list
  operation (P44).

## Sessions

Form, credential, lifetime, cookie, CSRF, handshake, origin, and revalidation rules are AUTH-2 to AUTH-8 and WS-1
to WS-9. The cookie is persistent with an expiry equal to the absolute deadline and is never refreshed (ADR 0020
A1b). A request at exactly the absolute or idle deadline is refused (ADR 0020 A25). Authenticated use, which resets
the idle window, is an authenticated HTTP request or a WebSocket handshake, and a password change; event delivery
and revalidation are not (ADR 0020 A26, A15c). The stored digest is SHA-256 of the credential, looked up by digest
and compared in constant time (ADR 0020 A20b). A session ended by an instance administrator (AUTH-12) takes the same
closure path as sign-out.

### Proposed properties

*P16 was retired when its CSPRNG and entropy content became decided (now AUTH-4).*

- **P17 — A session record carries its instance and account, and every lookup filters on both.** A session from
  another instance resolves to nothing.
- **P18 — Every request reads current session state from PostgreSQL** (revised to ADR 0020 A21b). No cache may
  delay a revocation; a revoked session is refused on the next request after the revocation commits. A restart
  neither invalidates a valid session nor resurrects a revoked one.
- **P19 — Expiry is evaluated server-side against an injected clock,** so tests move time without sleeping and no
  client-supplied time is trusted.
- **P20 — Session credentials do not survive an authentication change.** Any credential issued to a visitor
  before sign-in stops authenticating; sign-in issues a fresh value (session-fixation defence). A known-password
  change follows P23.
- **P21 — State-changing requests carry the synchronizer token** (AUTH-8; ADR 0020 A1d): one CSPRNG token of at
  least 128 bits per session, stored only as its SHA-256 digest beside the session, returned in the body of the
  authenticated session-read operation, carried in a request header on every `POST`, `PUT`, `PATCH`, and `DELETE`
  (sign-out and password change included), and rotated at sign-in and at a password change. Safe read requests do
  not require it. Registration and sign-in, which have no session, require an `Origin` that exactly matches the
  approved origin under the WS-3 to WS-6 rules.
- **P22 — Session material never appears in URLs or logs** (AUTH-5). On HTTP the cookie is its only carrier; the
  handshake presents the same cookie (WS-2).
- **P23 — A known-password change does not bypass the session rules.** Its session effect is AUTH-11.
- **P24 — A WebSocket connection is authenticated and origin-checked in the handshake** under WS-1 to WS-7, and
  revalidated and closed under WS-8. A session that expires without revocation is closed by the revalidation that
  detects it, within 30 seconds, with the revoked-session close code (ADR 0020 A23a). Message-level authorization
  belongs to area 3.
- **P44 — An account can list and end its own sessions** (ADR 0020 A6b). The list shows each session's creation
  time, last use, and a coarse client description, and never a credential or digest; ending one takes the sign-out
  closure path.

## Identity constraints for a later GitLab OIDC integration

Nothing here implements SSO, chooses a client library, or defines a flow (AUTH-1, AUTH-15, ID-1). An account is
the identity; how it authenticates is not.

- **P25 — An account's identity does not depend on the password.** Credentials live in their own table (ADR 0020
  A12), so adding a second authentication method later must not change the account's instance-qualified
  identifier, username, memberships, or authored content.
- **P26 — Session issuance is credential-agnostic** (P10). An OIDC flow ends by issuing a session through the same
  path, so expiry, revocation, and sign-out behave identically.
- **P27 — OIDC settings do not enter the first release's configuration surface.** No client ID, secret, issuer
  URL, scopes, or claim mapping is added now; area 6 defines them if SSO is approved.

Not asked until the user decides SSO is in a later release: auto-provisioning, SSO-only instances, GitLab group
mapping, and recovery for an SSO-only account.

## First instance administrator bootstrap

Setup and instance-administrator appointment and removal are AUTH-13 and ADM-8, subject to ADM-9. Setup is
`concord setup --username <name>` in the backend package's CLI, against the configured database; the password is
read from a non-echoing prompt or `--password-stdin`, never a flag or environment variable (ADR 0020 A10a, A10b).
`concord admin grant --username <name>` and `concord admin revoke --username <name>` appoint and remove instance
administrators against a running deployment; removal does not end the account's sessions, because the authority is
re-evaluated on every check, and each grant or revoke is audited with "operator" as the actor (ADR 0020 A10d, A10e,
O9h).

### Proposed behaviour

- **P28 — Deployment setup is the only first-release path that creates the bootstrap administrator.**
  Registration never grants instance-administrator authority, and no route promotes the first registrant.
- **P29 — After setup, at least one instance administrator exists, can sign in, and can create a server**
  (mirrors `01-product-domain.md` T21).
- **P30 — Setup ships no credential.** No default administrator password, seeded hash, or setup secret is in the
  repository or the package. The operator-supplied password is provided at run time and not logged.
- **P31 — Setup is not repeatable** (decided, ADR 0020 A10c). Setup is one transaction that creates the
  administrator and marks setup complete, so an interrupted run leaves nothing and may be run again; once complete,
  a re-run is refused with `SetupAlreadyCompleted`. A lost bootstrap credential is recovered with the operator reset
  (P38) or by `concord admin grant` on another account.
- **P32 — Bootstrap actions are logged** with enough detail to audit who gained instance-administrator authority
  and when, without passwords.

## Abuse prevention

The three rate-limit domains and the trusted-proxy source rule are AUTH-14. The application enforces every limit
with in-memory sliding windows whose counters may reset on restart (ADR 0020 A8e). The operator lists trusted
proxies as IP addresses or CIDR ranges; only `X-Forwarded-For` is honoured, the client source is the rightmost
address in the chain that is not a trusted proxy, and a missing, malformed, or all-trusted header falls back to the
socket peer address and is logged (ADR 0020 A8c).

### Proposed behaviour

- **P33 — Keying follows ADR 0020 A8b.** Registration is keyed by client source over 1 hour; sign-in by client
  source and, separately, by target username over 15 minutes, refused when either is reached; invitation acceptance
  by client source and by account over 15 minutes. The username counter does not distinguish an existing username
  from a missing one (P8).
- **P34 — Throttling never denies an account access permanently** (decided, ADR 0020 A8f). There is no account
  lockout, CAPTCHA, or proof-of-work; a sliding window always drains. The restore lock (MSG-12) is not throttling.
- **P35 — Authentication events are logged without secrets:** successful and failed sign-ins, sign-outs,
  revocations, bootstrap, operator resets, and refused handshakes with their cause (ADR 0020 A11), with the time,
  the account when known, and the client source as AUTH-14 establishes it. Passwords, hashes, session credentials,
  and session digests never appear in logs.
- **P36 — Registration, sign-in, and invitation acceptance use independent counters and configuration.** No
  domain consumes another's budget; invitation issuance (ADR 0020 Q7i) is a fourth, separate domain owned by `01`.
- **P37 — Limits are enforced from operator configuration.** A missing setting falls back to the documented safe
  default (DOC-2), never to unlimited, and no threshold is hard-coded in place of configuration. Outside development
  mode the backend refuses to start when no trusted proxy is configured (ADR 0020 A8d, O3d); it never reads an
  absent configuration as trusting every forwarding header.

## Account recovery and known-password change

No self-service reset or recovery exists (AUTH-10); an instance administrator may end sessions but never set,
reset, or recover a password in the product (AUTH-12). The only recovery path is the operator command `concord
account reset-password` outside the product (ADR 0020 A9a). A known-password change is a credential change, not
recovery (AUTH-11): it is made on the account settings page, requires re-entering the current password, is
serialized per account so the last commit wins (a racing sign-in checks the hash committed first), counts as
authenticated use, rotates the CSRF token, is audited, and writes a ledger password-change entry by account and
time only (ADR 0020 A15a–e, A1d; MSG-12). Account deletion and operator deactivation are `01`'s (ADR 0020 Q15a).

### Proposed behaviour

- **P38 — Recovery is operator-assisted only** (revised to ADR 0020 A9a). `concord account reset-password` sets a
  random one-time password shown to the operator, revokes every session of the account (closing their WebSockets
  under WS-8), unlocks a restore-locked account (MSG-12), and is audited with "operator" as the actor. A sign-in
  with the one-time password permits only the password change; any other request is refused with
  `PasswordChangeRequired` until the change commits. No in-product administrator authority beyond AUTH-12 exists.
- **P39 — The absence of self-service recovery is disclosed.** The sign-up page and the account settings page both
  show the ADR 0020 A9b text.
- **P40 — Recovery never reveals account existence** to an unauthenticated requester (P8).

## Administrator audit

The audited actions, record content, durability, coupling, and storage are AUD-1 to AUD-5, extended by ADR 0020
A18a (among this area's actions: an account's own password change, instance-administrator grants and revokes,
operator resets, and administrator session ending). Each record holds an identifier, time, actor (an account or
"operator"), action, target type and identifier, server where one applies, and outcome; refused attempts at
audited administrator actions are recorded with outcome "denied" (ADR 0020 A18e). Records are kept 1 year
(configurable, at least 90 days) and read by instance administrators through a read-only page; reading is not
audited (ADR 0020 A18c, A18d). Tests for the content-access, deletion, and recovery actions belong with the areas
that own them (`01`, area 3, area 4).

Instance administrators end one or all of an account's sessions, including another instance administrator's, from
an administration page after a confirmation step (ADR 0020 A19a–c).

### Proposed behaviour

- **P41 — The audit record is committed with the action it describes** (AUD-4). An action without its record, or a
  record for an action that did not happen, is a defect. The atomic mechanism is delegated (A18f; ADR 0017).
- **P42 — Audit records are append-only from the application's side** (decided in effect by ADR 0020 A18c, A18d).
  No application route edits or deletes one; disposal is retention expiry.

## Cross-cutting security requirements

- **Storage.** No value a database reader could present as a session credential is stored (AUTH-3); the digest is
  SHA-256 (ADR 0020 A20b), the Argon2id parameters ADR 0020 A7c.
- **Transport.** No supported deployment sends a password or session credential in clear text (OPS-2); approved
  origins are `https`, with `http` only for loopback in development mode (ADR 0020 A22a).
- **CSRF and XSS.** A session readable by injected script defeats the CSRF design, so the rendering policy
  (MSG-10; ADR 0020 M6a–f) and the Content Security Policy (ADR 0020 O3e) are dependencies of P21.
- **Revocation.** Ending a session server-side is required for sign-out, the session cap, known-password change
  (other sessions), operator reset, and administrator session ending; it takes effect on the next request (P18), the
  row-handling mechanism is delegated (A21a), and live-connection closure is WS-8.
- **Least disclosure.** Sign-in errors and timing do not reveal whether a username is held (P8), recovery adds no
  existence oracle (P40), and missing, expired, and revoked sessions are indistinguishable to the client (ADR 0020
  A11). Registration's `UsernameAlreadyTaken` is the one decided disclosure (ID-2; ADR 0020 A5), bounded by the
  registration rate limit.

## Errors

Transport representation, status codes, and payload shape belong to area 5. Domain-level error identifiers:

| Error | Raised when | Status |
| --- | --- | --- |
| `UsernameAlreadyTaken` | registration names a username already held on the instance | confirmed (`01-product-domain.md`) |
| `InvalidCredentials` | any failed sign-in: unknown username, wrong password, locked or deactivated account | decided disclosure (ADR 0020 A5); proposed name |
| `SessionRequired` | a protected request carries no session, or an expired or revoked one | decided single outcome (ADR 0020 A11); proposed name |
| `SetupAlreadyCompleted` | deployment setup runs again after it completed | decided refusal (ADR 0020 A10c); proposed name |
| `PasswordTooShort`, `PasswordTooLong`, `PasswordTooCommon` | registration or password change fails the policy | decided rules (ADR 0020 A7d); proposed names |
| `CurrentPasswordIncorrect` | a password change presents the wrong current password | decided check (ADR 0020 A15a); proposed name |
| `PasswordChangeRequired` | a session from an operator one-time password makes any request but the change | decided (ADR 0020 A9a); proposed name |
| `OriginNotApproved` | registration or sign-in carries no `Origin` or one not exactly approved | decided check (ADR 0020 A1d); proposed name |

`SessionExpired` and `SessionRevoked` are retired as client-visible identifiers: the cause is recorded only in the
server log (ADR 0020 A11). Names are identifiers, not API field names. A refused WebSocket handshake (no usable
session, unapproved origin, or unusable `Origin`) is refused before the upgrade with one undifferentiated refusal
(WS-1, WS-5; ADR 0020 A11); its transport representation is area 5's. The CSRF and rate-limit refusal identifiers
are delegated (A1e, A8g).

## Configuration

Fixed and not operator-configurable (AUTH-16): the session lifetime (AUTH-6), cookie attributes and expiry (AUTH-7;
ADR 0020 A1b), CSRF kind and mechanics (AUTH-8; ADR 0020 A1d), Argon2id and the 12–128 bounds (AUTH-9), the
10-session cap (ADR 0020 A6a), the 30-second revalidation floor and revoked-session closure (WS-8), audit
durability and coupling (AUD-3, AUD-4), digest-only invitation storage (SRV-12), and the no-verification and
no-self-service-recovery rules (AUTH-10).

Configurable, with defaults (area 6 owns the key names and surface):

| Setting | Default and bounds | Source |
| --- | --- | --- |
| Registration limit | sliding 1-hour window per client source; threshold delegated (A8a) | ADR 0020 A8b |
| Sign-in limit | sliding 15-minute windows per client source and per username; threshold delegated | ADR 0020 A8b |
| Invitation-acceptance limit | sliding 15-minute windows per client source and per account; threshold delegated | ADR 0020 A8b |
| Trusted proxies | explicit IP/CIDR list; required outside development mode | ADR 0020 A8c, A8d |
| Approved origin | one `https` origin; invalid configuration stops startup | WS-3; ADR 0020 A22a–c |
| Argon2id parameters | 64 MiB, 3 iterations, parallelism 1; never below 19 MiB and 2 iterations | ADR 0020 A7c |
| Common-password list | bundled, at least 10,000 entries, checked offline | ADR 0020 A7b |
| Audit retention | 1 year; at least 90 days | ADR 0020 A18c |

The change that names a key must give its accepted values and the default when the file or value is missing,
checked against keys other specs use. P37 forbids a hard-coded threshold or a missing setting meaning "unlimited".

## Additional dependencies

The repository has no dependency manifest. This document selects no Argon2id library, session library, web
framework component, common-password list source, or OIDC client; the implementer records each chosen library with
its exact version here and adds pins once manifests exist (DOC-2).

## Dependencies on other documents

- `01-product-domain.md` Q1/Q4 (identifier format; P17), Q2 and Q3 (username and display-name rules, now ADR 0020;
  P3, P9), Q6 (instance-administrator commands; P28, P38), Q7 (invitation entropy, digest, delivery, issuance
  limit), Q15 (account deletion and deactivation; recovery is not deletion).
- Area 3 — authorization after authentication; server-administrator demotion.
- Area 4 — the closure path, revalidation enforcement, and delivery-time authorization (RT-5, RT-6).
- Area 5 — error transport, the rejected-handshake response, the session-read, session-list, and password-change
  operation shapes.
- Area 6 — CLI packaging, development mode, TLS termination, configuration keys, the ledger's password-change entries
  and restore lock (ADR 0020 M4b, M4d, M4i), log and audit handling.

## Testing

All tests run without external network access, wall-clock sleeps, or test-order dependence, against an isolated
test database (in-memory, or a local isolated PostgreSQL where needed) and an injected clock. No test sends email,
calls GitLab, or writes to a real user's configuration or data directory. Tests needing a running instance
complete setup through the path under test or a test-only fixture recording setup as complete. Rate-limit tests
supply their own values. Requests to registration and sign-in carry the approved `Origin` unless the test says
otherwise. Each case is **determinable** or **deferred**.

1. **T1 — Registration creates exactly one account.** Given a setup-complete instance with no `alice`, when a
   visitor registers `alice`, then one account `alice` exists, its display name defaults to `alice`, and no
   membership or invitation was created. *Determinable.*
2. **T2 — Duplicate username is refused.** Given `alice`, when `alice` or `Alice` registers again, then
   `UsernameAlreadyTaken`, the account count is unchanged, and no second credential exists. *Determinable*
   (ADR 0020 Q2a).
3. **T3 — Concurrent duplicate registration commits once.** Given a fresh isolated PostgreSQL database, when two
   registrations for one username run concurrently and the uniqueness failure is handled, then a fresh
   transaction reads exactly one account. *Determinable* (mirrors `01` T14).
4. **T4 — Registration needs no invitation and signs in.** Given a setup-complete instance with no invitations,
   when a visitor registers, then the account is created and the response sets a session cookie that authenticates
   a later request. *Determinable* (ADR 0020 A4).
5. **T5 — Passwords are not stored or returned in plaintext.** Given a registered account, when the stored
   credential is inspected and sign-in with the original password is attempted, then the stored value is a PHC
   Argon2id string with the configured parameters, does not contain the plaintext, differs between two accounts
   with the same password, verification succeeds, and no response contains the password or stored value.
   *Determinable* (P2, AUTH-9, ADR 0020 A7c).
6. **T6 — Sign-in creates a usable session.** Given a registered account, when it signs in correctly, then the
   cookie authenticates a later protected request as that account, carries the AUTH-7 attributes, and expires at
   creation + 30 days. *Determinable* (P11; ADR 0020 A1b); the name suffix is delegated (A1a).
7. **T7 — Wrong password creates no session.** Given a registered account, when sign-in presents a wrong password,
   then `InvalidCredentials` and no usable session. *Determinable.*
8. **T8 — Unknown username creates no session.** Given no account `nobody`, when sign-in presents `nobody`, then it
   is refused and no session exists. *Determinable*; disclosure is T9's.
9. **T9 — Failed sign-in does not disclose username existence.** Given `alice` and no `bob`, when sign-in fails
   with `alice`/wrong password and `bob`/any password, then both produce `InvalidCredentials` with identical bodies.
   *Determinable* (ADR 0020 A5). Timing is tested only as a documented tolerance, never a hard assertion.
10. **T10 — Sign-out ends the session.** Given a signed-in client with a second session elsewhere, when it signs
    out and reuses the credential, then the request is unauthenticated, the other session still authenticates, and
    repeating sign-out is harmless. *Determinable* (P13–P15).
11. **T11 — A session is refused at either lifetime limit.** Given a session created at T and an injected clock: a
    request at T + 30 days − 1 s within the idle window succeeds and one at exactly T + 30 days fails with
    `SessionRequired`; a request at exactly last use + 7 days fails; an authenticated HTTP request or a WebSocket
    handshake resets the idle window, event delivery and revalidation do not, and nothing extends the absolute
    deadline. *Determinable* (AUTH-6; ADR 0020 A11, A25, A26).
12. **T12 — A revoked session stops authenticating.** Given a session revoked through sign-out or revocation, when
    the next request arrives after the revocation commits, then it is refused with `SessionRequired` and no side
    effect, with no cache delay. *Determinable* (P18; ADR 0020 A21b).
13. **T13 — A pre-authentication credential does not authenticate.** Given any credential issued to a visitor
    before sign-in, when the visitor signs in, then the old value no longer authenticates and a fresh value is
    used. *Determinable* if a pre-sign-in cookie exists; otherwise the test records that and passes (P20).
14. **T14 — Sessions are instance-scoped.** Given two isolated instances in one harness, when instance A's session
    is presented to B, then B treats the request as unauthenticated. *Determinable* (P17).
15. **T15 — An unauthenticated WebSocket handshake is refused before the upgrade.** Given no session, or an
    invalid, expired, or revoked one, when a client opens the chat WebSocket, then the handshake is rejected with
    one undifferentiated refusal, no socket is established, and the cause appears only in the server log without the
    credential. *Determinable* (WS-1, P24; ADR 0020 A11).
16. **T16 — A revoked session's WebSocket is closed without waiting for revalidation.** Given an authenticated
    WebSocket that receives but never sends, when its session is revoked or signed out, then the connection closes
    without waiting for revalidation, a delivery attempt, or a client message, nothing further is delivered, and
    delivered content is not retracted. *Determinable* (WS-8, P13); mechanism and close code are delegated (A23b,
    A23c); expiry-only is T44.
17. **T17 — CSRF is refused for browser-attached credentials.** Given a cookie session, when a `POST`, `PUT`,
    `PATCH`, or `DELETE` (sign-out and password change included) carries the cookie but no valid token header, then
    it is refused and state is unchanged; with a valid token it succeeds; a safe read needs none. *Determinable*
    (AUTH-8, P21; ADR 0020 A1d).
18. **T18 — Deployment setup creates the first administrator.** Given a fresh instance, when `concord setup
    --username alice-admin` completes with a password on stdin, then at least one instance administrator exists, can
    sign in, and can create a server; a password supplied as a flag or environment variable is refused.
    *Determinable* (P29; ADR 0020 A10a, A10b).
19. **T19 — Setup ships no credential.** Given the built package and repository, when searched for a default
    administrator password or seeded credential, then none exists and setup requires operator input.
    *Determinable* (P30).
20. **T20 — Setup does not repeat.** Given a completed setup, when setup runs again, then it is refused with
    `SetupAlreadyCompleted`, no administrator is created, and no credential is reset; given a run interrupted before
    commit, no account exists and setup is still incomplete, and a second run succeeds. *Determinable* (P31;
    ADR 0020 A10c).
21. **T21 — Registration never grants instance-administrator authority.** Given a setup-complete instance, when an
    account registers, then it cannot create a server and holds no such authority. *Determinable* (P28).
22. **T22 — A known-password change disables the old password and revokes other sessions.** Given a signed-in
    account holding two other sessions, when it changes its password with the correct current password, then the
    old password no longer signs in, the new one does, the two other sessions no longer authenticate, the changing
    session stays valid with a rotated CSRF token and a reset idle window, each revoked session's WebSocket closes
    without waiting for revalidation, an audit record and a ledger password-change entry (account and time, no hash)
    exist; with a wrong current password it is refused with `CurrentPasswordIncorrect` and nothing changes.
    *Determinable* (AUTH-11, WS-8, MSG-12; ADR 0020 A15a–d, A1d).
23. **T23 — Registration and sign-in limits are separate and configured.** Given test-supplied thresholds, when the
    registration limit for a source is exhausted within 1 hour, registration is refused while an existing account
    still signs in, and the reverse holds; a sign-in limit reached for one username within 15 minutes refuses that
    username from any source, and one reached for a source refuses any username from it. *Determinable* (AUTH-14;
    ADR 0020 A8b); keys and refusal are delegated (A8g). The third domain is T39.
24. **T24 — Authentication logs contain no secrets.** Given successful and failed sign-ins, when the authentication
    log is read, then it records event, time, account when known, and established client source, and contains no
    password, hash, session credential, or digest. *Determinable* (P35).
25. **T25 — An account is not coupled to its password credential.** Given an account with its credential in the
    separate credential table, when a fixture removes that credential row, then the account keeps the same
    instance-qualified identifier, memberships, and authored messages. A compatibility guard, not an OIDC feature.
    *Determinable* (P25; ADR 0020 A12).
26. **T26 — Session credentials are stored only as digests.** Given a signed-in client, when a fresh transaction
    reads the session row, then no value equals the cookie credential, the stored value is the SHA-256 of it, and
    presenting the stored digest as the cookie does not authenticate. *Determinable* (AUTH-3; ADR 0020 A20b).
27. **T27 — Registration is closed before setup and open after.** Given an instance without completed setup, when
    a visitor registers, then it is refused and no account exists; after setup, registration succeeds.
    *Determinable* (AUTH-13, P6).
28. **T28 — The first registrant is never promoted.** Given a setup-complete instance, when the first ordinary
    account registers, then it holds no instance-administrator authority and cannot create a server; a later
    registration is treated identically. *Determinable* (AUTH-13, P28).
29. **T29 — WebSocket origin checks use trusted configuration and fail closed.** Given a valid session, a
    handshake from an origin outside the configured set is refused before any message while the approved origin
    connects, including after normalization (`HTTPS://Example.COM:443` matches `https://example.com`); an absent,
    empty, `null`, or malformed `Origin` (path, query, fragment, userinfo, or several origins) is refused; an
    `Origin` matching a request-supplied `Host` or `X-Forwarded-Host` is refused unless configured. *Determinable*
    (WS-3 to WS-5, P24; ADR 0020 A22b).
30. **T30 — Administrator session ending is audited without secrets, and password reset is refused.** Given an
    instance administrator who confirms ending one session, and separately all sessions, of another account
    (including another instance administrator), the ended sessions stop authenticating and their WebSockets close
    immediately, and each audit record carries the A18e fields and no password, hash, session credential, or
    digest; an in-product request to set, reset, or recover that password is refused, recorded with outcome
    "denied", and no credential changes. *Determinable* (AUTH-12, AUD-2, WS-8; ADR 0020 A19a–c, A18e).
31. **T31 — SSO never links on a username match alone.** Given an existing local account whose username matches a
    GitLab username and no proof of control, when that SSO identity signs in, then it is not linked. *Deferred* to
    the stage that adds SSO; the proof method is A24.
32. **T32 — The session cookie carries every confirmed attribute.** Given every response that sets the cookie
    (registration, sign-in, rotation, sign-out), the `Set-Cookie` header is host-only with the `__Host-` prefix,
    `Secure`, `HttpOnly`, `SameSite=Lax`, `Path=/`, no `Domain`, and an expiry equal to the absolute deadline that
    later requests never refresh. *Determinable* (AUTH-7; ADR 0020 A1b).
33. **T33 — Session credentials are CSPRNG output, independent of the account.** Given two sign-ins by one account
    at the same injected time, the credentials differ, neither contains the account identifier or username, and
    generation uses the CSPRNG rather than a counter, UUID, or derived value; the ≥128-bit floor is asserted from the
    recorded encoding (A20a). *Determinable* (AUTH-4).
34. **T34 — Session material never appears in a URL or a log.** Given a sign-in and an authenticated handshake,
    when request lines, URL, query, fragment, `Referer`, access log, and application logs are inspected, then no
    session credential or other secret appears. *Determinable* (AUTH-5, WS-2).
35. **T35 — Wildcard or invalid origin configuration stops startup.** Given approved-origin configuration
    containing `*`, `*.example.com`, a scheme or port wildcard, an `http` origin outside development mode, or a
    malformed entry, when the backend starts, then it refuses to start. *Determinable* (WS-6; ADR 0020 A22a, A22c).
36. **T36 — The synchronizer token works while the cookie stays `HttpOnly`.** Given a session, the session-read
    operation returns the token in its body, the stored value is its SHA-256, a state-changing request with the
    token header succeeds and without it is refused, the token changes at sign-in and at a password change, and the
    cookie is never made script-readable or duplicated; `SameSite=Lax` is not treated as the defence.
    *Determinable* (AUTH-8; ADR 0020 A1d).
37. **T37 — A first message is never an authentication step.** Given a handshake with no credential, when the
    client tries to supply a valid session in the first post-handshake message, then the handshake was already
    refused and no message is processed; an implementation that waits for an authentication frame fails.
    *Determinable* (WS-1).
38. **T38 — A listed origin approves only itself.** Given `https://example.com` but not `https://app.example.com`,
    a handshake from `https://app.example.com` is refused; after it is added as its own entry it is accepted, while
    `example.com` still does not accept `https://staging.app.example.com` and the subdomain entry does not accept
    `https://example.com`. *Determinable* (WS-6).
39. **T39 — Invitation acceptance has its own rate-limit domain.** Given test-supplied thresholds for all three
    domains, when acceptance is exhausted for a source or an account within 15 minutes, registration and sign-in
    still succeed and the refused attempt does not consume the code; when either other domain is exhausted,
    acceptance still succeeds within its budget. *Determinable* (AUTH-14; ADR 0020 A8b, Q7f); keys and refusal are
    delegated (A8g).
40. **T40 — The password policy applies at registration and change only.** When registration or a password change
    submits fewer than 12 or more than 128 code points after NFC normalization, or a password on the bundled
    common-password list, it is refused with `PasswordTooShort`, `PasswordTooLong`, or `PasswordTooCommon`; a
    decomposed string that normalizes to 12 code points is accepted; sign-in with an existing password never applies
    the policy. *Determinable* (AUTH-9; ADR 0020 A7a, A7b, A7d).
41. **T41 — Registration collects no email and verifies nothing.** Given a setup-complete instance, when a visitor
    registers with a username, password, and optional display name, the account is created and signed in; an extra
    field such as an email address is not stored. *Determinable* (AUTH-10; ADR 0020 A2a, A2b, A3).
42. **T42 — No self-service reset or recovery path exists, and its absence is disclosed.** Given a signed-out
    account that lost its password, when every registration, sign-in, and account surface is inspected, no
    self-service reset or recovery route exists and no email is sent, and the sign-up and account settings pages
    show the ADR 0020 A9b text. *Determinable* (AUTH-10, P39).
43. **T43 — The WebSocket handshake presents the session cookie, not a ticket or URL value.** Given a signed-in
    client, when it opens the chat WebSocket, the session is authenticated from the HTTP session cookie, no ticket
    is issued or accepted, and no credential is in the URL. *Determinable* (WS-2, AUTH-5).
44. **T44 — An expired-only session's open WebSocket is closed within 30 seconds.** Given an open receive-only
    connection whose session expires without revocation, when the injected clock passes the deadline and
    revalidation runs, no further event is delivered and the connection is closed with the revoked-session close
    code within 30 seconds. *Determinable* (WS-8; ADR 0020 A23a); revocation closure is T16.
45. **T45 — Rate limits count a trusted-proxy-established source.** Given configured limits and a trusted proxy
    `10.0.0.1`, two clients behind it are counted separately by the rightmost untrusted `X-Forwarded-For` address; a
    header from an untrusted peer does not choose the source, and a client that changes it still reaches the limit;
    a missing, malformed, or all-trusted header falls back to the socket peer and is logged; with no trusted proxy
    configured outside development mode, the backend refuses to start. *Determinable* (AUTH-14; ADR 0020 A8c,
    A8d).
46. **T46 — An audited action leaves a durable record, and a failed audit write fails the action.** Given an
    audited action, after a process restart the record is present in PostgreSQL, carries the A18e fields, and
    contains no password, hash, session value, or invitation code; given an audit store that rejects the write, the
    action fails, reports failure, and changes no state. *Determinable* (AUD-3 to AUD-5; ADR 0020 A18e).
47. **T47 — An invitation is stored only as a digest.** Given an issued invitation, the stored value is the SHA-256
    of the code, and presented as a code it admits nothing, while the original code is accepted. *Determinable*
    (SRV-12; ADR 0020 Q7b, Q7c); encoding is delegated (DOC-2).
48. **T48 — The eleventh session revokes the oldest.** Given an account with 10 sessions created at successive
    injected times, one holding an open WebSocket, when it signs in again, then the oldest session no longer
    authenticates and its WebSocket closes, the other nine and the new one authenticate, and the account holds 10.
    *Determinable* (P11; ADR 0020 A6a).
49. **T49 — An account lists and ends its own sessions.** Given an account with three sessions, the session list
    shows three entries with creation time, last use, and a client description and no credential or digest; ending
    one from another session makes it unauthenticated and closes its WebSocket; another account's session cannot be
    listed or ended. *Determinable* (P44; ADR 0020 A6b).
50. **T50 — Registration and sign-in require the approved `Origin`.** Given valid inputs, a registration or sign-in
    request with no `Origin`, `null`, or an unapproved origin is refused with `OriginNotApproved` and creates no
    account or session; with the approved origin it succeeds. *Determinable* (P21; ADR 0020 A1d).
51. **T51 — Operator reset is the only recovery and unlocks a restore-locked account.** Given an account with two
    sessions, when `concord account reset-password` runs, then both sessions stop authenticating and their
    WebSockets close, the old password fails, an audit record names "operator" as actor, and a sign-in with the
    one-time password is refused every request except the password change with `PasswordChangeRequired` until the
    change commits. Given an account locked by a restore (fixture), sign-in with its pre-backup password is refused
    with `InvalidCredentials` until the reset, after which the same flow applies. *Determinable* (P38, MSG-12;
    ADR 0020 A9a, M4i).
52. **T52 — A weaker stored hash is rehashed at sign-in.** Given an account whose stored hash uses 19 MiB and 2
    iterations while 64 MiB and 3 are configured, when it signs in successfully, the stored PHC string carries the
    configured parameters and the same password still verifies; a failed sign-in leaves the hash unchanged;
    configuration below the floor is refused. *Determinable* (P43; ADR 0020 A7c).
53. **T53 — Instance-administrator grant and revoke are operator commands.** Given a running deployment, `concord
    admin grant --username bob` makes `bob` an instance administrator on his next check without a new sign-in;
    `concord admin revoke --username bob` removes the authority on the next check while his sessions stay valid,
    and is refused when it would leave a server without a member administrator (ADM-9); each run writes an audit
    record with "operator" as actor. *Determinable* (ADM-8; ADR 0020 A10d, A10e, O9h).

## Acceptance criteria

- [ ] Registration without invitation works once setup completes, takes only username, password, and optional
  display name, signs the account in, creates no membership, and is refused before setup; the first registrant is
  never promoted (T1, T4, T21, T27, T28, T41).
- [ ] A duplicate username, compared case-insensitively, is refused with `UsernameAlreadyTaken` and creates no
  account, including under concurrency (T2, T3).
- [ ] Correct sign-in yields a session that authenticates later requests; any failure yields `InvalidCredentials`
  and no session (T6–T9).
- [ ] Sign-out ends only the current session and is idempotent; an account can list and end its own sessions, and
  the 11th session revokes the oldest (T10, T48, T49).
- [ ] Sessions are refused at exactly AUTH-6's limits, with idle reset only by HTTP requests, handshakes, and
  password change (T11).
- [ ] A revoked session is refused on the next request, and a revoked, ended, or expired session's WebSockets close
  under WS-8 while a lost resource authorization filters only that resource (WS-9) (T12, T16, T22, T30, T44).
- [ ] Passwords meet AUTH-9 and ADR 0020 A7a–d, are rehashed when weaker, are never stored or returned in
  recoverable form, and no response or log contains a password or session credential (T5, T24, T34, T40, T52).
- [ ] Session credentials meet AUTH-3 and AUTH-4, the cookie meets AUTH-7 with the absolute-deadline expiry, and
  nothing session-related appears in a URL or log (AUTH-5) (T26, T32, T33, T34).
- [ ] The synchronizer-token CSRF defence works with the cookie `HttpOnly`, and registration and sign-in require the
  approved `Origin` (T17, T36, T50).
- [ ] A session from one instance does not authenticate on another (T14).
- [ ] WebSocket handshakes meet WS-1 to WS-7 with the ADR 0020 A22 normalization, origin-only-itself approval, and
  startup refusal of invalid configuration (T15, T29, T35, T37, T38, T43).
- [ ] Setup creates a working instance administrator, ships no credential, and refuses a re-run; grant and revoke
  follow ADM-8 and ADM-9 (T18–T20, T53).
- [ ] No email verification and no self-service reset or recovery exist, and their absence is disclosed; recovery is
  the audited operator reset; an administrator can end sessions but never set, reset, or recover a password (T30,
  T41, T42, T51).
- [ ] A known-password change meets AUTH-11 and ADR 0020 A15a–d and creates no reset or recovery path (T22).
- [ ] The three rate-limit domains are separate, operator-configurable, keyed on the AUTH-14 source with the ADR
  0020 A8b windows, with safe defaults and no hard-coded threshold (T23, T39, T45).
- [ ] Every audited action writes a record meeting AUD-2 to AUD-5 and ADR 0020 A18e (T30, T46, T51, T53).
- [ ] Invitation codes are stored only as SHA-256 digests (SRV-12) (T47).
- [ ] Every configurable value is read from configuration; the values "Configuration" lists as fixed are not
  configurable.
- [ ] A later SSO link is never made on a username match alone (AUTH-15; T31, deferred with SSO).

## Out of scope

- Username format, display names, identifier format, account deletion and deactivation (`01`; ADR 0020 Q2, Q3,
  Q15).
- Role catalogue, permission checks after authentication, and instance-administrator authority beyond bootstrap
  and the operator commands (area 3; `01` Q6, Q11).
- Real-time delivery semantics, event log, and ordering (area 4).
- API shapes, status codes, error payloads, and generated types (area 5).
- Packaging, configuration file format, CLI packaging, development mode, TLS termination, the ledger and restore
  procedure, and log storage (area 6).
- GitLab OIDC implementation, discovery, claim mapping, and account linking.
- Invitation delivery, revocation, targeting, and the issuance limit (`01` Q7); this document covers only the
  acceptance rate-limit domain and the digest-storage test. Sign-in throttling is not an invitation-guessing
  defence.
- Federation identity mapping (area 8).

## Open questions

The prefix `A` distinguishes these from `01`'s `Q` numbers. Sub-IDs (A1a …) split compound questions; the parent
ID still refers to the whole.

Answered by ADR 0016: A16 (WS-2 — the handshake presents the session cookie, no ticket), A17 (AUTH-13 —
registration does not open before setup completes).

Answered by ADR 0020: A1b, A1d, A2a–c, A3, A4, A5, A6a–c, A7a–d, A8b–f, A9a, A9b, A10a–e, A11, A12, A13, A15a–e,
A18a, A18c–e, A19a–c, A20b, A21b, A22a–c, A23a, A25, A26.

### Deferred until after the first release

- **A24 — SSO proof of control** and what happens when a username match lacks proof; answered with GitLab SSO
  (ADR 0020).

### Delegated to the implementer (DOC-2)

- **A8a — Default rate-limit thresholds.** Safe defaults for registration, sign-in, and invitation acceptance
  within the ADR 0020 A8b windows, operator-overridable (AUTH-14).
- Invitation code encoding (SRV-12), within ADR 0020 Q7b's 128 bits and Q7c's SHA-256 digest.

### Delegated by ADR 0017

Delegated under DOC-2 (ADR 0017). Each choice must meet the constraint stated with it and is recorded with the
implementation's pinned dependencies.

- **A1a — Session cookie name suffix.** The literal name after `__Host-`, within AUTH-7.
- **A1c — CSRF token name.** The header name and the session-read response field, within AUTH-8 and ADR 0020 A1d.
- **A1e — CSRF refusal identifier.** The error identifier and representation for a missing or invalid token.
- **A7e — Password hash storage format.** Settled as a PHC string by ADR 0020 A7c; only the library's exact
  encoding remains.
- **A8g — Rate-limit configuration keys, accepted ranges, and refusal response.** Key names, permitted value ranges,
  and the refusal's error identifier and retry hint, within AUTH-14 and area 6's naming rules.
- **A14 — Session cleanup.** How expired or revoked rows are removed; every request reads PostgreSQL (P18; ADR 0020
  A21b).
- **A15f — Known-password change operation shape.** The HTTP operation and request fields (with area 5), within
  AUTH-9, AUTH-11, and the error names above.
- **A19d — Administrator session-ending refusal reporting.** The error identifier and representation for a refused
  session-ending request.
- **A20a — Session credential length and encoding.** Length, encoding, and any embedded lookup prefix, within
  AUTH-4's ≥128-bit floor.
- **A21a — Revocation mechanism.** Delete the row or mark it revoked, and how cleanup interacts, within AUTH-2.
- **A22d — Origin configuration keys and malformed-origin reporting.** Key names (area 6) and how a refused
  malformed origin is logged, within WS-3 to WS-6 and ADR 0020 A11.
- **A23b — Revocation closure mechanism.** How the revocation reaches a live connection and which component closes
  it, within WS-8 and ARCH-2, and how the 30-second revalidation is enforced.
- **A23c — Close code and reason.** The WebSocket close code, shared by revoked and expired sessions (ADR 0020
  A23a), any reason text, and how a client tells an intentional closure from a network failure.
- **A23d — Keepalive and subscription re-check.** Keepalive behaviour; subscribe and reconnect re-check
  authorization (ADR 0020 M5a), and RT-5 authorizes every event.
- **A18f — Audit atomic mechanism.** One transaction, a coordinated write, or another ordering that satisfies AUD-4
  in PostgreSQL (AUD-5).

## Dev plan

Stages are provisional; implementation starts only when the user asks, and area 2 becomes `active` only through the
documented process. No amendments to earlier specs are required.

1. Deployment setup and operator commands: `concord setup` completing in one transaction before registration,
   creating the first administrator, logging the action, shipping no credential, and refusing a re-run; `concord
   admin grant` and `revoke` (P28–P32; T18–T20, T53).
2. Account and credential storage: setup-gated registration, atomic account, credential, and session creation,
   case-insensitive uniqueness at commit, NFC Argon2id with the 12–128 and common-password policy, no email (P1–P6).
3. Sign-in and session issuance: `Origin`-checked credential verification, rehash, one server-side session per
   sign-in with the 10-session cap, a CSPRNG credential in the AUTH-7 cookie, SHA-256 digest storage, instance and
   account scope, and generic failure (P7–P11, P17, P43).
4. Session lifetime, sign-out, session list, and revocation over HTTP: injected-clock AUTH-6 limits with the
   ADR 0020 A25 and A26 rules, rotation on authentication, the synchronizer token, and per-request revocation
   (P13–P15, P18–P21, P44).
5. WebSocket authentication with area 4: WS-1 to WS-7 handshake and origin checks, WS-8 revalidation and immediate
   closure on revocation or expiry. No path may leave a receive-only connection honouring a dead session.
6. Rate limits and records: separate sliding-window counters for the three domains on the AUTH-14 source,
   secret-free authentication event logs (P33–P37), and the AUD-2 to AUD-5 record rule where the audited actions
   live.
7. Known-password change: the AUTH-11 operation with current-password re-entry, serialization, audit, and ledger
   entry; no reset or recovery path.
8. Operator-assisted recovery: `concord account reset-password` with forced change and restore-lock release,
   audited (P38). No in-product administrator credential reset exists (AUTH-12).
9. OIDC-compatibility guard: verify P25 and P26 and that nothing links on a username match alone (A24). No OIDC
   endpoint, configuration key, or dependency is added.
