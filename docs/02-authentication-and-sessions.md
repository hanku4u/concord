---
status: proposed
description: Specifies first-release registration, local sign-in and sign-out, server-side cookie sessions with a ten-session cap and revoked-session WebSocket closure, signed-in known-password change, first instance-administrator bootstrap and the operator account commands, abuse prevention with trusted-proxy rate-limit sources, operator-assisted recovery in place of self-service recovery, digest-stored invitation codes, and the durable audit rule, with the mechanics ADR 0020 and ADR 0021 settle.
---

# 02 Authentication and sessions

## Purpose

This document covers area 2 of the planned specification set, "Authentication and identity": open registration,
local username-and-password sign-in, sign-out, the session lifecycle over HTTP and the WebSocket handshake,
signed-in known-password change, the deployment-setup step that creates the first instance administrator, abuse
prevention, the absence of self-service recovery, and the audit of administrator actions on credentials, sessions,
content access, and recovery. It builds on ADR 0016, ADR 0020, ADR 0021, and `01-product-domain.md` and
contradicts none; where ADR 0021 revises an ADR 0020 answer (A1d), ADR 0021 governs. It authorizes no implementation
(DOC-1).

Statements are **decided** (an ADR 0016 ID or an ADR 0020 answer, cited, not restated) or **proposed** (`P<n>`,
this document's proposal; the user may accept, replace, or reject each). The question IDs (`A<n>`) survive only in
"Open questions" as the keys ADR 0020 answers.

## Confirmed requirements

The governing decisions are in ADR 0016, ADR 0020, and ADR 0021; this document cites them and does not restate
them.

- ARCH-2 (single process), ARCH-3 (PostgreSQL holds durable state; ledger exception), ARCH-4 (HTTP plus WebSocket)
- ID-1 (instance-aware identity), ID-2 (unique username, sign-in handle), ID-3 (open registration)
- ADM-6 (instance-administrator authority), ADM-8 (operator command grants and removes it), ADM-9 (member
  administrator invariant; refusal `ServerRequiresAdministrator`, `01`), ADM-15 (restore-locked and deactivated
  administrators do not count for recovery)
- SRV-11 to SRV-13 (invitation validity, digest storage, log secrecy)
- MSG-8 steps 3–5 (restore invalidates sessions and invitations), MSG-9 and MSG-12 (post-backup password changes
  are ledgered and lock the account on restore), MSG-13 (instance-administrator grants and revokes, deactivation,
  reactivation, and account deletion are ledgered; write order and restore-required mode per ADR 0021), MSG-10 (safe
  rendering)
- AUD-1 to AUD-5 (audited actions, record content, durability, coupling, PostgreSQL storage)
- OPS-2 (single origin behind TLS proxy), DOC-2 (delegated choices)

Username rules are ADR 0020 Q2a–c (lowercase-folded, 3–32 characters, reserved names, immutable, never reused),
display names Q3a–c, and account deletion and deactivation Q15a–c; identifier format stays with `01` Q4.

### Authentication security

- AUTH-1 (local sign-in; SSO deferred), AUTH-2 (server-side revocable session), AUTH-3 (digest only stored),
  AUTH-4 (CSPRNG, ≥128 bits), AUTH-5 (never in URLs or logs), AUTH-6 (30-day absolute, 7-day idle)
- AUTH-7 (cookie attributes), AUTH-8 (synchronizer-token CSRF; HMAC-derived per ADR 0021 A1d), AUTH-9 (Argon2id,
  12–128 characters), AUTH-10 (no email verification, no self-service recovery)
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
- **Deployment setup** — `concord setup --username <name> --instance-identity <dns-name>`, run once per instance
  before public registration opens, which sets the immutable instance identity and creates the first instance
  administrator (AUTH-13; ADR 0020 A10a, Q1a).
- **Bootstrap administrator** — the instance administrator deployment setup establishes.
- **Locked account** — an account whose password changed after the restored backup's point in time; sign-in is
  refused with `InvalidCredentials` until an operator reset (MSG-12; ADR 0020 M4i). There is no separate
  `AccountLocked` identifier (P8). A locked administrator does not count for recovery (ADM-15).
- **One-time password** — the password `concord account reset-password` issues (ADR 0021; P38).
- **Password-change-required session** — a session created by signing in with a one-time password; it may make only
  the requests P38 lists.

## Registration

Registration accepts a username, a password, and an optional display name, and nothing else (ADR 0020 A3); it
collects no email address and has no verification step (ADR 0020 A2a, A2b). It creates exactly one account, needs
no invitation (ID-3), and creates no server membership and no invitation. A username already held fails with
`UsernameAlreadyTaken` and creates no account (`01-product-domain.md` journey 1, T1); format and reserved-name
refusals are `01`'s (ADR 0020 Q2b). Setup gating and non-promotion: AUTH-13; a registration before setup completes
is refused with `SetupRequired` and creates nothing. The request must carry an `Origin` exactly matching the approved
origin (ADR 0020 A1d).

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
- **P45 — Cheap checks run before any Argon2id work.** For registration, sign-in, password change, and
  current-password re-entry, the order is: `Origin` (where required), rate limit (P33), then input bounds and policy,
  then hashing or verification. A rate-limited or malformed request does no hashing. All Argon2id work runs in a
  bounded worker pool (default concurrency: the CPU count, at most 4); a request that waits longer than 10 seconds
  for a slot is refused as temporarily unavailable, with representation area 5's (pool size, wait, and refusal
  delegated, DOC-2). A sign-in password longer than 512 UTF-8 bytes (the most 128 code points can occupy) cannot
  match a stored hash and is refused with `InvalidCredentials` without hashing (delegated, DOC-2).

## Local sign-in

Sign-in authenticates a local account by username and password (AUTH-1) and yields a session usable for HTTP
requests and the WebSocket handshake (AUTH-2, WS-2). The request must carry an `Origin` exactly matching the
approved origin (ADR 0020 A1d).

### Proposed behaviour

- **P7 — A failed sign-in creates or upgrades nothing.** No partial authentication state survives.
- **P8 — Sign-in does not disclose whether a username exists** (decided, ADR 0020 A5). Every failed sign-in gets
  the same generic `InvalidCredentials` refusal and, as far as reasonably possible, the same observable timing. A
  locked (MSG-12) or deactivated (ADR 0020 Q15a) account, or an expired or spent one-time password (P38), is refused
  the same way, whatever password is presented. Every refusal path that has not verified the presented password
  against the account's stored hash (unknown username, locked, deactivated, expired one-time password) first runs one
  Argon2id verification against a fixed dummy hash at the configured parameters, so each refusal costs one
  verification. Refusals before hashing (P45) do not depend on the username.
- **P9 — Sign-in matches the lowercase-folded username** (ADR 0020 Q2a).
- **P10 — Session issuance does not depend on the credential type.** Sign-in verifies *a* credential and issues
  the session the same way whatever verified it, so a later OIDC flow reuses issuance.
- **P11 — A successful sign-in creates exactly one new session** and sets only the session credential; it never
  returns the password or hash. An account holds at most 10 sessions; the sign-in that would create the 11th
  revokes the oldest, whose WebSocket closes under WS-8 (ADR 0020 A6a). "Oldest" means earliest creation time, ties
  broken by session identifier. Session creation is serialized per account (the same lock as P46), so concurrent
  sign-ins at the cap leave at most 10 sessions after commit, each revoking a distinct oldest session.
- **P12 — No multi-factor authentication exists in the first release** (decided, ADR 0020 A13).
- **P43 — A successful sign-in rehashes a weaker stored hash.** A hash below the configured Argon2id parameters is
  replaced in the same transaction (ADR 0020 A7c). Sign-in never applies the password policy (ADR 0020 A7d).
- **P47 — Signing in while holding a session replaces it.** A sign-in request that presents a valid session cookie,
  for the same or another account, ends that session through the sign-out path (P13) when the new session is
  created; a failed sign-in leaves it untouched (delegated, DOC-2).

## Sign-out

- **P13 — Sign-out ends the session used for the request.** Afterwards an HTTP request bearing it is
  unauthenticated, and every WebSocket it authenticates is closed under WS-8, whether sending or only receiving.
  Delivered content is not retracted; a lost resource authorization is the different event in WS-9.
- **P14 — Sign-out is idempotent.** Signing out with an already-ended session leaves the client signed out rather
  than returning an error that reveals whether the credential was real. A sign-out whose cookie names a missing,
  expired, or revoked session changes no state and so is accepted without a CSRF token (none can be derived for it);
  a sign-out naming a live session requires the token (P21). Every sign-out response clears the cookie with a
  `Set-Cookie` carrying the AUTH-7 name and attributes and an expiry in the past.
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
- **P21 — State-changing requests carry the synchronizer token** (AUTH-8; ADR 0021 A1d, which replaces ADR 0020
  A1d's storage). The token is HMAC-SHA256 of the session row's identifier, never the credential, under the server
  CSRF secret; nothing about it is stored. Every session read returns the same token for a session, so every tab
  works. Validation recomputes it and compares in constant time. It is carried in a request header on every `POST`,
  `PUT`, `PATCH`, and `DELETE` (sign-out and password change included, except P14's dead-session sign-out). Safe
  read requests do not require it. Registration and sign-in, which have no session, require an `Origin` that exactly
  matches the approved origin under the WS-3 to WS-6 rules.
- **P48 — The CSRF token rotates with the session row.** Sign-in creates a new row and so a new token. A password
  change replaces the changing session's row with a new row (new identifier, new credential, new cookie) that keeps
  the original creation time and absolute deadline, so the token rotates and AUTH-6 is not extended (delegated,
  DOC-2). Every WebSocket opened under the replaced row, including the changing client's own, closes with a
  "session renewed" close code, distinct from the revoked-session code, and the client reconnects with the new
  cookie. Clients re-read the session after a password change, and after any CSRF refusal, to obtain the current
  token (ADR 0021, session replacement on password change). The CSRF secret is read through the secret channel (ADR 0020 O2c), must hold at least 32 bytes, and a
  missing or shorter secret stops startup (delegated, DOC-2). Rotating it requires a restart (ADR 0020 O9b),
  invalidates every outstanding token, and the next session read returns a fresh one.
- **P22 — Session material never appears in URLs or logs** (AUTH-5). On HTTP the cookie is its only carrier; the
  handshake presents the same cookie (WS-2). Every response that sets or clears the cookie or returns the CSRF token
  (registration, sign-in, sign-out, session read, password change) carries `Cache-Control: no-store`.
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
`concord setup --username <name> --instance-identity <dns-name>` in the backend package's CLI, against the configured
database. The identity is a lowercase DNS name, never derived from a request and never changed afterwards; a bad
value is refused with `InstanceIdentityInvalid` before anything is written (ADR 0020 Q1a; rules `01`'s). The password
is read from a non-echoing prompt or `--password-stdin`, never a flag or environment variable (ADR 0020 A10a, A10b).
`concord admin grant --username <name>` and `concord admin revoke --username <name>` appoint and remove instance
administrators against a running deployment; removal does not end the account's sessions, because the authority is
re-evaluated on every check, and each grant or revoke is audited with "operator" as the actor (ADR 0020 A10d, A10e,
O9h) and writes a ledger entry by account and time (MSG-13), appended after every check passes and before commit
(ADR 0021 ledger write order). A revoke that would leave a server without a member administrator is refused with
`ServerRequiresAdministrator` (ADM-9) and writes no ledger entry. Setup also writes the ledger's genesis anchor in
its transaction (ADR 0021; mechanism `06`'s).

### Proposed behaviour

- **P28 — Deployment setup is the only first-release path that creates the bootstrap administrator.**
  Registration never grants instance-administrator authority, and no route promotes the first registrant.
- **P29 — After setup, at least one instance administrator exists, can sign in, and can create a server**
  (mirrors `01-product-domain.md` T21).
- **P30 — Setup ships no credential.** No default administrator password, seeded hash, or setup secret is in the
  repository or the package. The operator-supplied password is provided at run time and not logged.
- **P31 — Setup is not repeatable** (decided, ADR 0020 A10c). Setup is one transaction that creates the
  administrator and marks setup complete, so an interrupted run leaves nothing in the database and may be run again
  (a genesis ledger entry left pending is cancelled by the next run, and until then the backend refuses with
  `SetupRequired`; ADR 0021, mechanism `06`'s); once complete,
  a re-run is refused with `SetupAlreadyCompleted`. A lost bootstrap credential is recovered with the operator reset
  (P38) or by `concord admin grant` on another account. If the ledger cannot be written, setup fails with
  `DeletionLedgerUnavailable` and leaves nothing.
- **P32 — Bootstrap actions are logged** with enough detail to audit who gained instance-administrator authority
  and when, without passwords.
- **P49 — Operator command outcomes are named.** The operator commands (`setup`, `admin grant`, `admin revoke`,
  `account reset-password`) report to the operator and exit non-zero on refusal: `SetupAlreadyCompleted` (setup
  re-run), `InstanceIdentityInvalid` (setup given a bad identity), `SetupRequired` (any other command before setup),
  `AccountNotFound` (no account has that username, as `06` names it; the operator may learn existence),
  `ServerRequiresAdministrator` (revoke under ADM-9), and `DeletionLedgerUnavailable` (the ledger append fails;
  nothing commits). A grant to an account that already holds the authority, or a revoke from one that does not,
  changes nothing, reports that, and writes no audit record or ledger entry. Exit codes and message text are
  delegated (DOC-2; packaging `06`).

## Abuse prevention

The three rate-limit domains and the trusted-proxy source rule are AUTH-14. The application enforces every limit
with in-memory sliding windows whose counters may reset on restart (ADR 0020 A8e). The operator lists trusted
proxies as IP addresses or CIDR ranges; only `X-Forwarded-For` is honoured, the client source is the rightmost
address in the chain that is not a trusted proxy, and a missing, malformed, or all-trusted header falls back to the
socket peer address and is logged (ADR 0020 A8c). Re-entering the current password at a password change or at
account deletion counts against the sign-in limit for that username (ADR 0021).

### Proposed behaviour

- **P50 — The forwarded chain is parsed right to left and stops at the first untrusted address.** `X-Forwarded-For`
  is consulted only when the socket peer is a trusted proxy; several header lines are joined in order. Entries are
  read from the right, skipping trusted addresses; the first entry that is a well-formed address and not trusted is
  the client source, and nothing to its left is parsed or validated, so a client-supplied prefix, well-formed or
  not, can neither choose the source nor make the header "malformed". The header is malformed (A8c fallback) only
  when an entry reached before that point is not a well-formed IPv4 or IPv6 address.

- **P33 — Keying follows ADR 0020 A8b.** Registration is keyed by client source over 1 hour; sign-in by client
  source and, separately, by target username over 15 minutes, refused when either is reached; invitation acceptance
  by client source and by account over 15 minutes. The username counter does not distinguish an existing username
  from a missing one (P8). A counter counts every attempt admitted past the limit check, whatever its outcome; an
  attempt the limit itself refuses is not counted, so the window drains (delegated, DOC-2). Current-password
  re-entry (ADR 0021) is a sign-in attempt for the username counter only.
- **P51 — Counter storage is bounded.** The username counter is keyed by the lowercase-folded username; every input
  that fails `01`'s username format shares one counter, since no account can hold it. Entries whose window has
  drained are pruned, and the table holds at most 100,000 keys per domain; at the cap, the key with the oldest last
  attempt is evicted and the eviction is logged (cap and eviction delegated, DOC-2).
- **P34 — Throttling never denies an account access permanently** (decided, ADR 0020 A8f). There is no account
  lockout, CAPTCHA, or proof-of-work; a sliding window always drains. The restore lock (MSG-12) is not throttling.
  Accepted residual risk (ADR 0021): an attacker who keeps trying can keep one username's sign-ins refused for as
  long as they continue.
- **P35 — Authentication events are logged without secrets:** successful and failed sign-ins, sign-outs,
  revocations, bootstrap, operator resets, and refused handshakes with their cause (ADR 0020 A11), with the time,
  the account when known, and the client source as AUTH-14 establishes it. Passwords, one-time passwords, hashes,
  session credentials, CSRF tokens, and session digests never appear in logs. A failed sign-in whose username matches
  no account logs no submitted username, because users sometimes type a password into that field.
- **P36 — Registration, sign-in, and invitation acceptance use independent counters and configuration.** No
  domain consumes another's budget; invitation issuance (ADR 0020 Q7i) is a fourth, separate domain owned by `01`,
  and direct-message conversation start (30 per account per hour by default, configurable; refusal
  `rate_limited`; ADR 0021) is a fifth, separate domain, also owned by `01`.
- **P37 — Limits are enforced from operator configuration.** A missing setting falls back to the documented safe
  default (DOC-2), never to unlimited, and no threshold is hard-coded in place of configuration. Outside development
  mode the backend refuses to start when no trusted proxy is configured (ADR 0020 A8d, O3d); it never reads an
  absent configuration as trusting every forwarding header.

## Account recovery and known-password change

No self-service reset or recovery exists (AUTH-10); an instance administrator may end sessions but never set,
reset, or recover a password in the product (AUTH-12). The only recovery path is the operator command
`concord account reset-password --username <name>` outside the product (ADR 0020 A9a). A known-password change is a
credential change, not recovery (AUTH-11): it is made on the account settings page, requires re-entering the current
password (rate limited, P33), is serialized per account (P46), counts as authenticated use, rotates the CSRF token
(P48), is audited, and writes a ledger password-change entry by account and time only (ADR 0020 A15a–e; ADR 0021
A1d; MSG-12). Every check (CSRF, current password, policy) runs before the ledger append, so a refused change writes
no entry; if the append fails, the change fails with `DeletionLedgerUnavailable` and nothing changes (ADR 0021 ledger
write order). Account deletion and operator deactivation are `01`'s (ADR 0020 Q15a; MSG-13).

### Proposed behaviour

- **P38 — Recovery is operator-assisted only** (revised to ADR 0020 A9a; ADR 0021). `concord account
  reset-password` sets a one-time password shown only to the operator, revokes every session of the account
  (closing their WebSockets under WS-8), unlocks a restore-locked account (MSG-12), writes a ledger password-change
  entry (M4i), and is audited with "operator" as the actor, all in one transaction; if the ledger append fails, the
  command fails with `DeletionLedgerUnavailable` and nothing changes. It does not reactivate a deactivated account,
  which stays unable to sign in (ADR 0021).
  - **One-time password rules (ADR 0021).** 128 bits from the CSPRNG, encoded as 26 characters of unpadded base32
    (encoding delegated, DOC-2); stored like any password (P2), never logged; it authenticates at most one sign-in
    and is invalid from exactly 24 hours after issue (A25's rule). A second reset replaces an unused one.
  - **Password-change-required session.** The session that sign-in creates may use only three operations: the
    session read, sign-out, and the password change, in which the one-time password is the current password
    (A15a) until it expires. Every other HTTP request is refused with `PasswordChangeRequired`, and a WebSocket
    handshake with it is refused before the upgrade with WS-1's undifferentiated refusal. The restriction ends when
    the change commits.

  No in-product administrator authority beyond AUTH-12 exists.
- **P39 — The absence of self-service recovery is disclosed.** The sign-up page and the account settings page both
  show the ADR 0020 A9b text.
- **P40 — Recovery never reveals account existence** to an unauthenticated requester (P8).
- **P46 — Password changes and session creation are serialized per account** (ADR 0020 A15b). A row lock on the
  account orders password changes, operator resets, and session creation, so the last change to commit wins and a
  racing sign-in verifies against the hash committed before it took the lock (lock mechanism delegated, DOC-2).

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
  record for an action that did not happen, is a defect. The atomic mechanism is one PostgreSQL transaction (A18f
  and `03` R6k, chosen at `03` stage 1).
- **P42 — Audit records are append-only from the application's side** (decided in effect by ADR 0020 A18c, A18d).
  No application route edits or deletes one; disposal is retention expiry.

## Cross-cutting security requirements

- **Storage.** No value a database reader could present as a session credential is stored (AUTH-3); the digest is
  SHA-256 (ADR 0020 A20b), the Argon2id parameters ADR 0020 A7c. No CSRF token or digest of one is stored (ADR 0021
  A1d).
- **Transport.** No supported deployment sends a password or session credential in clear text (OPS-2); approved
  origins are `https`, with `http` only for loopback in development mode (ADR 0020 A22a). The proxy adds
  `Strict-Transport-Security: max-age=31536000` and `X-Content-Type-Options: nosniff` (ADR 0021; contract `06`'s).
- **Restore-required mode.** While the backend is in ADR 0021's restore-required mode it refuses all user traffic,
  including registration, sign-in, and handshakes (`06`'s).
- **CSRF and XSS.** A session readable by injected script defeats the CSRF design, so the rendering policy
  (MSG-10; ADR 0020 M6a–f) and the Content Security Policy (ADR 0020 O3e) are dependencies of P21.
- **Revocation.** Ending a session server-side is required for sign-out, the session cap, sign-in replacing a held
  session (P47), known-password change (other sessions), operator reset, and administrator session ending; it takes
  effect on the next request (P18), the row-handling mechanism is delegated (A21a), and live-connection closure is
  WS-8.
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
| `SetupRequired` | registration, or an operator command other than setup, before deployment setup completes | decided refusal (AUTH-13); name shared with `06` |
| `SetupAlreadyCompleted` | deployment setup runs again after it completed (CLI only) | decided refusal (ADR 0020 A10c); proposed name, as `05` spells it |
| `PasswordTooShort`, `PasswordTooLong`, `PasswordTooCommon` | registration or password change fails the policy | decided rules (ADR 0020 A7d); proposed names |
| `CurrentPasswordIncorrect` | a password change or account deletion presents the wrong current password; counts against the per-username sign-in limit | decided check (ADR 0020 A15a, Q15a; ADR 0021); proposed name, shared with `01` |
| `InstanceIdentityInvalid` | `concord setup` is given an instance identity that is not a valid lowercase DNS name (CLI only) | ADR 0020 Q1a; name `01`'s |
| `PasswordChangeRequired` | a password-change-required session makes an HTTP request other than the session read, sign-out, or the password change (P38) | decided (ADR 0020 A9a); proposed name |
| `DeletionLedgerUnavailable` | a password change, operator reset, setup, or instance-administrator grant or revoke cannot append its ledger entry; the action fails and nothing changes | ADR 0021 ledger write order; name `06`'s |
| `ServerRequiresAdministrator` | `concord admin revoke` would leave a server without a member administrator | ADM-9; name `01`'s |
| `AccountNotFound` | an operator command names no existing username (CLI only) | name `06`'s |
| `OriginNotApproved` | registration or sign-in carries no `Origin` or one not exactly approved | decided check (ADR 0020 A1d); proposed name |

There is no `AccountLocked` identifier: a restore-locked account gets `InvalidCredentials` (P8). `SessionExpired`
and `SessionRevoked` are retired as client-visible identifiers: the cause is recorded only in the server log (ADR
0020 A11). Names are identifiers, not API field names. A refused WebSocket handshake (no usable session, unapproved
origin, or unusable `Origin`) is refused before the upgrade with one undifferentiated refusal (WS-1, WS-5; ADR 0020
A11); its transport representation is area 5's. The CSRF and rate-limit refusals are `CsrfTokenInvalid` and
`RateLimited` with `Retry-After` (A1e, A8g, chosen at `05` stage 1); a handshake from a password-change-required
session gets the same undifferentiated refusal (P38).

## Configuration

Fixed and not operator-configurable (AUTH-16): the session lifetime (AUTH-6), cookie attributes and expiry (AUTH-7;
ADR 0020 A1b), CSRF kind and mechanics (AUTH-8; ADR 0021 A1d), Argon2id and the 12–128 bounds (AUTH-9), the
bundled common-password list (ADR 0020 A7b; the first release reads only the bundled list and offers no replacement
setting), the one-time password's entropy, single use, and 24-hour expiry (ADR 0021), the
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
| Approved origins | an explicit list (WS-5, WS-6); a supported deployment configures exactly one `https` entry (OPS-2), and a staging or preview host needs its own; invalid configuration stops startup | WS-3; ADR 0020 A22a–c |
| CSRF secret | at least 32 bytes through the secret channel; missing or shorter stops startup; rotation needs a restart | ADR 0021 A1d; ADR 0020 O2c, O9b; P48 |
| Argon2id parameters | 64 MiB, 3 iterations, parallelism 1; never below 19 MiB and 2 iterations; never above 1 GiB, 10 iterations, or parallelism 4 (upper bounds delegated, DOC-2); out of range stops startup | ADR 0020 A7c |
| Hashing concurrency | CPU count, at most 4; 10-second slot wait (P45) | delegated (DOC-2) |
| Audit retention | 1 year; at least 90 days | ADR 0020 A18c |

The change that names a key must give its accepted values and the default when the file or value is missing,
checked against keys other specs use. P37 forbids a hard-coded threshold or a missing setting meaning "unlimited".

## Additional dependencies

The pins live in `backend/pyproject.toml` and `backend/uv.lock`, listed in `06` "Additional dependencies". This
document adds:

| Package | Version | Purpose |
| --- | --- | --- |
| `argon2-cffi` | 25.1.0 | Argon2id hashing and verification, PHC strings (P2; A7e; stage 1) |

The common-password list (A7b) is bundled data, not a package: `concord/data/common-passwords.txt`, the 46,146
distinct entries of 12 to 128 printable ASCII characters in SecLists' `xato-net-10-million-passwords-1000000.txt` at
commit `ba0ab41`, lowercased (MIT licence, kept beside it). Shorter entries are omitted because the length rule
already refuses them. Any OIDC client is recorded here when chosen (DOC-2).

## Dependencies on other documents

- `01-product-domain.md` Q1/Q4 (identifier format; P17), Q2 and Q3 (username and display-name rules, now ADR 0020;
  P3, P9), Q6 (instance-administrator commands; P28, P38), Q7 (invitation entropy, digest, delivery, issuance
  limit), Q15 (account deletion and deactivation; recovery is not deletion).
- Area 3 — authorization after authentication; server-administrator demotion.
- Area 4 — the closure path, revalidation enforcement, and delivery-time authorization (RT-5, RT-6).
- Area 5 — error transport, the rejected-handshake response, the session-read, session-list, and password-change
  operation shapes.
- Area 6 — CLI packaging, development mode, TLS termination and the HSTS headers, configuration keys, the ledger
  adapter, its password-change and MSG-13 entries, write order, genesis anchor, and restore-required mode (ADR 0020
  M4d, M4i; ADR 0021), the restore lock, the `SetupRequired`, `AccountNotFound`, and `DeletionLedgerUnavailable`
  names, and log and audit handling.

## Testing

All tests run without external network access, wall-clock sleeps, or test-order dependence, with an injected
clock. Anything transactional (uniqueness, serialization, audit coupling, ledger ordering, session rows) runs
against a fresh isolated PostgreSQL database; the ledger is a test storage adapter that can be made to refuse an
append and exposes its entries for inspection; secrets are test-only files. No test sends email,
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
    `PATCH`, or `DELETE` (sign-out and password change included) carries the cookie but no valid token header, or
    another session's token, then it is refused and state is unchanged; with a valid token it succeeds; a safe read
    needs none; a sign-out whose cookie names an already-revoked session succeeds without a token, changes nothing,
    and clears the cookie. *Determinable* (AUTH-8, P14, P21; ADR 0021 A1d).
18. **T18 — Deployment setup creates the first administrator.** Given a fresh instance, when `concord setup
    --username alice-admin --instance-identity chat.example.com` completes with a password on stdin, then the
    instance identity is `chat.example.com` and at least one instance administrator exists, can sign in, and can
    create a server; a password supplied as a flag or environment variable is refused; an identity such as
    `Chat.Example.com`, `https://chat.example.com`, or `bad_name` is refused with `InstanceIdentityInvalid`, leaving
    no account and setup incomplete. *Determinable* (P29; ADR 0020 A10a, A10b, Q1a).
19. **T19 — Setup ships no credential.** Given the built package and repository, when searched for a default
    administrator password or seeded credential, then none exists and setup requires operator input.
    *Determinable* (P30).
20. **T20 — Setup does not repeat.** Given a completed setup, when setup runs again, then it is refused with
    `SetupAlreadyCompleted`, no administrator is created, and no credential is reset; given a run interrupted before
    commit, or a ledger adapter that refuses the genesis anchor (failing with `DeletionLedgerUnavailable`), no
    account exists and setup is still incomplete, and a second run succeeds and leaves a genesis anchor.
    *Determinable* (P31; ADR 0020 A10c; ADR 0021).
21. **T21 — Registration never grants instance-administrator authority.** Given a setup-complete instance, when an
    account registers, then it cannot create a server and holds no such authority. *Determinable* (P28).
22. **T22 — A known-password change disables the old password and revokes other sessions.** Given a signed-in
    account holding two other sessions, when it changes its password with the correct current password, then the
    old password no longer signs in, the new one does, the two other sessions no longer authenticate, the changing
    session stays signed in through a replacement row (new cookie, same absolute deadline) with a rotated CSRF token
    and a reset idle window, each revoked session's WebSocket closes without waiting for revalidation with the
    revoked-session close code, the changing session's own WebSocket (opened under the replaced row) closes with the
    "session renewed" close code and a reconnect with the new cookie succeeds while one presenting the old cookie is
    refused, a session read then returns the rotated token, an audit
    record and a ledger password-change entry (account and time, no hash) exist; with a wrong current password it is
    refused with `CurrentPasswordIncorrect`, nothing changes, and the ledger adapter holds no new entry.
    *Determinable* (AUTH-11, WS-8, MSG-12, P48; ADR 0020 A15a–d; ADR 0021).
23. **T23 — Registration and sign-in limits are separate and configured.** Given test-supplied thresholds, when the
    registration limit for a source is exhausted within 1 hour, registration is refused while an existing account
    still signs in, and the reverse holds; a sign-in limit reached for one username within 15 minutes refuses that
    username from any source, and one reached for a source refuses any username from it. *Determinable* (AUTH-14;
    ADR 0020 A8b); the keys are `06`'s `rate_limits.*` and the refusal is `RateLimited` (A8g). The third domain is T39.
24. **T24 — Authentication logs contain no secrets.** Given successful and failed sign-ins, when the authentication
    log is read, then it records event, time, account when known, and established client source, and contains no
    password, hash, session credential, CSRF token, or digest; a failed sign-in for a username no account holds
    logs no submitted username. *Determinable* (P35).
25. **T25 — An account is not coupled to its password credential.** Given an account with its credential in the
    separate credential table, when a fixture removes that credential row, then the account keeps the same
    instance-qualified identifier, memberships, and authored messages. A compatibility guard, not an OIDC feature.
    *Determinable* (P25; ADR 0020 A12).
26. **T26 — Session credentials are stored only as digests.** Given a signed-in client, when a fresh transaction
    reads the session row, then no value equals the cookie credential, the stored value is the SHA-256 of it, and
    presenting the stored digest as the cookie does not authenticate. *Determinable* (AUTH-3; ADR 0020 A20b).
27. **T27 — Registration is closed before setup and open after.** Given an instance without completed setup, when
    a visitor registers, then it is refused with `SetupRequired` and no account exists; after setup, registration
    succeeds.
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
30. **T30 — Administrator session ending is audited without secrets, and no password-reset operation exists.**
    Given an instance administrator who confirms ending one session, and separately all sessions, of another account
    (including another instance administrator), the ended sessions stop authenticating and their WebSockets close
    immediately, and each audit record carries the A18e fields and no password, hash, session credential, or
    digest; given an account without instance-administrator authority, its attempt to end another account's session
    is refused, changes nothing, and is recorded with outcome "denied". The generated API schema contains no
    operation that sets, resets, or recovers another account's password, and the password-change operation acts only
    on the session's own account whatever identifier the request carries. *Determinable* (AUTH-12, AUD-2, WS-8;
    ADR 0020 A19a–c, A18e).
31. **T31 — SSO never links on a username match alone.** Given an existing local account whose username matches a
    GitLab username and no proof of control, when that SSO identity signs in, then it is not linked. *Deferred* to
    the stage that adds SSO; the proof method is A24.
32. **T32 — The session cookie carries every confirmed attribute.** Given every response that sets the cookie
    (registration, sign-in, password-change replacement, sign-out), the `Set-Cookie` header is host-only with the
    `__Host-` prefix, `Secure`, `HttpOnly`, `SameSite=Lax`, `Path=/`, and no `Domain`; on every response but
    sign-out its expiry equals the absolute deadline and later requests never refresh it, and sign-out's expiry is in
    the past. Each of those responses, and the session read, carries `Cache-Control: no-store`. *Determinable*
    (AUTH-7, P14, P22; ADR 0020 A1b).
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
36. **T36 — The synchronizer token works while the cookie stays `HttpOnly`.** Given a session and a test CSRF
    secret, the session-read operation returns in its body the HMAC-SHA256 of the session row's identifier under
    that secret; no table holds the token or a digest of it; two tabs on one session each read it and each succeed
    with a state-changing request in either order; a request without the header is refused; the token changes at
    sign-in and at a password change; after a restart with a rotated secret the old token is refused and the next
    session read returns a new one that works; startup with a missing or 31-byte secret is refused; and the cookie is
    never made script-readable or duplicated; `SameSite=Lax` is not treated as the defence. *Determinable* (AUTH-8,
    P21, P48; ADR 0021 A1d).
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
    acceptance still succeeds within its budget. *Determinable* (AUTH-14; ADR 0020 A8b, Q7f); the keys are `06`'s
    `rate_limits.*` and the refusal is `RateLimited` (A8g).
40. **T40 — The password policy applies at registration and change only.** When registration or a password change
    submits fewer than 12 or more than 128 code points after NFC normalization, or a password on the bundled
    common-password list, it is refused with `PasswordTooShort`, `PasswordTooLong`, or `PasswordTooCommon`; a
    decomposed string that normalizes to 12 code points is accepted; sign-in with an existing password never applies
    the policy. *Determinable* (AUTH-9; ADR 0020 A7a, A7b, A7d).
41. **T41 — Registration collects no email and verifies nothing.** Given a setup-complete instance, when a visitor
    registers with a username, password, and optional display name, the account is created and signed in; an extra
    field such as an email address is not stored. *Determinable* (AUTH-10; ADR 0020 A2a, A2b, A3).
42. **T42 — No self-service reset or recovery path exists, and its absence is disclosed.** Given the generated API
    schema and the frontend route table, when searched, then no operation or route resets or recovers a password
    without the current password, the backend has no mail-sending dependency or configuration, and rendering the
    sign-up and account settings pages shows the ADR 0020 A9b text verbatim. *Determinable* (AUTH-10, P39).
43. **T43 — The WebSocket handshake presents the session cookie, not a ticket or URL value.** Given a signed-in
    client, when it opens the chat WebSocket, the session is authenticated from the HTTP session cookie, no ticket
    is issued or accepted, and no credential is in the URL. *Determinable* (WS-2, AUTH-5).
44. **T44 — An expired-only session's open WebSocket is closed within 30 seconds.** Given an open receive-only
    connection whose session expires without revocation, when the injected clock passes the deadline and
    revalidation runs, no further event is delivered and the connection is closed with the revoked-session close
    code within 30 seconds. *Determinable* (WS-8; ADR 0020 A23a); revocation closure is T16.
45. **T45 — Rate limits count a trusted-proxy-established source.** Given configured limits and a trusted proxy
    `10.0.0.1`, two clients behind it are counted separately by the rightmost untrusted `X-Forwarded-For` address; a
    header from an untrusted peer does not choose the source, and a client that changes it still reaches the limit; a
    client that prepends `garbage, 203.0.113.9` is keyed on the address the proxy appended, not on the proxy or the
    prepended value (P50); a missing, malformed, or all-trusted header falls back to the socket peer and is logged;
    with no trusted proxy configured outside development mode, the backend refuses to start. *Determinable* (AUTH-14;
    ADR 0020 A8c, A8d).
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
    sessions, when `concord account reset-password --username <name>` runs, then both sessions stop authenticating
    and their WebSockets close, the old password fails, an audit record names "operator" as actor, and the ledger
    adapter holds one password-change entry for the account with no hash or one-time password. Given an account
    locked by a restore (fixture), sign-in with its pre-backup password is refused with `InvalidCredentials` until
    the reset, after which the one-time password signs in. Given a deactivated account, the reset succeeds and
    sign-in with the one-time password is still refused with `InvalidCredentials`. *Determinable* (P38, MSG-12;
    ADR 0020 A9a, M4i; ADR 0021).
52. **T52 — A weaker stored hash is rehashed at sign-in.** Given an account whose stored hash uses 19 MiB and 2
    iterations while 64 MiB and 3 are configured, when it signs in successfully, the stored PHC string carries the
    configured parameters and the same password still verifies; a failed sign-in leaves the hash unchanged;
    configuration below the floor is refused. *Determinable* (P43; ADR 0020 A7c).
53. **T53 — Instance-administrator grant and revoke are operator commands.** Given a running deployment, `concord
    admin grant --username bob` makes `bob` an instance administrator on his next check without a new sign-in;
    `concord admin revoke --username bob` removes the authority on the next check while his sessions stay valid,
    and is refused with `ServerRequiresAdministrator` when it would leave a server without a member administrator
    (ADM-9); each successful run writes an audit record with "operator" as actor and one ledger entry (account and
    time); a refused revoke, a repeated grant, and an unknown username (`AccountNotFound`) write no ledger entry and
    change nothing; before setup the commands fail with `SetupRequired`. *Determinable* (ADM-8, MSG-13, P49;
    ADR 0020 A10d, A10e, O9h; ADR 0021).
54. **T54 — The one-time password meets ADR 0021's rules.** Given a reset issued at T on an injected clock, the
    one-time password decodes to 16 bytes, differs across two resets of one account, and appears in no log or audit
    record; a sign-in with it at T + 24 h − 1 s succeeds, a second sign-in with it after signing out is refused with
    `InvalidCredentials`, and a sign-in with an unused one at exactly T + 24 h is refused; a second reset makes the
    first unused one fail. *Determinable* (P38; ADR 0021).
55. **T55 — A password-change-required session can do exactly three things.** Given a session from a one-time
    password, the session read and sign-out succeed, a sample of every other HTTP operation class (a read, a state
    change, the session list) is refused with `PasswordChangeRequired` and changes nothing, and a WebSocket
    handshake is refused before the upgrade with the undifferentiated refusal; a password change re-entering the
    one-time password commits, after which the replacement session makes ordinary requests and opens a handshake.
    *Determinable* (P38; ADR 0020 A9a).
56. **T56 — A ledger failure fails the ledgered action.** Given a ledger adapter set to refuse appends, a valid
    password change, an operator reset, and an `admin grant` each fail with `DeletionLedgerUnavailable`; afterwards
    the old password still signs in, the other sessions still authenticate, the authority is unchanged, and no audit
    record claims success. Given an adapter that records call order, a successful change appends its entry after
    every check and before commit. *Determinable* (P38, P49; ADR 0021 ledger write order).
57. **T57 — Password changes are serialized per account.** Given a fresh isolated PostgreSQL database and two
    sessions of one account, when two password changes run concurrently with the same correct current password,
    then the one that takes the account lock first commits, and the other, re-verifying against the hash committed
    before it took the lock, is refused with `CurrentPasswordIncorrect`, so exactly one new password signs in; a
    sign-in racing a change with the old password succeeds only if it took the lock first, and then its session is
    revoked by that change. *Determinable* (P46; ADR 0020 A15b).
58. **T58 — Concurrent sign-ins at the cap stay within it.** Given a fresh isolated PostgreSQL database and an
    account with 10 sessions created at successive injected times, when three sign-ins run concurrently, then after
    all commit the account holds exactly 10 sessions, the three earliest-created were revoked, and the three new ones
    authenticate; given two sessions with equal creation times, the one with the lower identifier is revoked first.
    *Determinable* (P11).
59. **T59 — Current-password re-entry counts against the sign-in username limit.** Given a sign-in limit of 3 per
    username and a signed-in account, when three password changes present a wrong current password, then a fourth
    re-entry and an ordinary sign-in for that username within 15 minutes are refused by the limit without hashing;
    after the injected clock passes the window, both are admitted. An account deletion with a wrong current password
    is refused with `CurrentPasswordIncorrect` and counted the same way (`01`'s test owns the operation).
    *Determinable* (P33; ADR 0021).
60. **T60 — Hashing is bounded and runs after cheap checks.** Given an instrumented hasher, a rate-limited sign-in,
    a sign-in or registration without the approved `Origin`, a registration failing the length policy, and a
    sign-in with a 513-byte password each perform no Argon2id work; given a pool of 2 held busy, a third request
    waits, and is refused as temporarily unavailable once the injected wait passes 10 seconds; configuration above
    1 GiB or 10 iterations stops startup. *Determinable* (P45; ADR 0020 A7c).
61. **T61 — Every sign-in refusal costs one verification.** Given an instrumented hasher, a sign-in for an unknown
    username, a locked account, a deactivated account, an expired one-time password, and a wrong password for an
    existing account each perform exactly one Argon2id verification at the configured parameters and return
    identical `InvalidCredentials` bodies. *Determinable* (P8).
62. **T62 — Counters count admitted attempts and stay bounded.** Given a sign-in limit of 3 per source, when 3
    attempts (one succeeding) are admitted and 5 more are refused by the limit, then the window drains at the third
    admitted attempt's time plus 15 minutes, not later; given a cap of 10 keys in a test configuration, sign-ins for
    11 distinct well-formed usernames leave 10 keys with the oldest evicted and logged; 1,000 sign-ins with
    malformed usernames create one key. *Determinable* (P33, P51).
63. **T63 — Signing in while holding a session replaces it.** Given a client holding session S1 with an open
    WebSocket, when it signs in again (as the same or another account), then S1 no longer authenticates and its
    WebSocket closes, and the new cookie authenticates; when the sign-in fails, S1 still authenticates.
    *Determinable* (P47).

## Acceptance criteria

- [ ] Registration without invitation works once setup completes, takes only username, password, and optional
  display name, signs the account in, creates no membership, and is refused before setup; the first registrant is
  never promoted (T1, T4, T21, T27, T28, T41).
- [ ] A duplicate username, compared case-insensitively, is refused with `UsernameAlreadyTaken` and creates no
  account, including under concurrency (T2, T3).
- [ ] Correct sign-in yields a session that authenticates later requests and replaces a session the request held;
  any failure yields `InvalidCredentials`, one verification's cost, and no session (T6–T9, T61, T63).
- [ ] Sign-out ends only the current session and is idempotent; an account can list and end its own sessions, and
  the 11th session revokes the oldest, also under concurrency (T10, T48, T49, T58).
- [ ] Sessions are refused at exactly AUTH-6's limits, with idle reset only by HTTP requests, handshakes, and
  password change (T11).
- [ ] A revoked session is refused on the next request, and a revoked, ended, or expired session's WebSockets close
  under WS-8 while a lost resource authorization filters only that resource (WS-9) (T12, T16, T22, T30, T44).
- [ ] Passwords meet AUTH-9 and ADR 0020 A7a–d, are rehashed when weaker, are never stored or returned in
  recoverable form, and no response or log contains a password or session credential (T5, T24, T34, T40, T52).
- [ ] Session credentials meet AUTH-3 and AUTH-4, the cookie meets AUTH-7 with the absolute-deadline expiry, and
  nothing session-related appears in a URL or log (AUTH-5) (T26, T32, T33, T34).
- [ ] The HMAC-derived synchronizer-token CSRF defence (ADR 0021 A1d) works with the cookie `HttpOnly`, stores
  nothing, works across tabs, and rotates with the session row; registration and sign-in require the approved
  `Origin` (T17, T36, T50).
- [ ] A session from one instance does not authenticate on another (T14).
- [ ] WebSocket handshakes meet WS-1 to WS-7 with the ADR 0020 A22 normalization, origin-only-itself approval, and
  startup refusal of invalid configuration (T15, T29, T35, T37, T38, T43).
- [ ] Setup creates a working instance administrator, ships no credential, and refuses a re-run; grant and revoke
  follow ADM-8, ADM-9, and MSG-13 with the P49 outcomes (T18–T20, T27, T53).
- [ ] No email verification and no self-service reset or recovery exist, and their absence is disclosed; recovery is
  the audited, ledgered operator reset with ADR 0021's one-time password and a password-change-required session
  limited to three requests; an administrator can end sessions but never set, reset, or recover a password (T30,
  T41, T42, T51, T54, T55).
- [ ] A known-password change meets AUTH-11 and ADR 0020 A15a–d, is serialized per account, fails with
  `DeletionLedgerUnavailable` when its ledger entry cannot be written, and creates no reset or recovery path (T22,
  T56, T57).
- [ ] The three rate-limit domains are separate, operator-configurable, keyed on the AUTH-14 source with the ADR
  0020 A8b windows and the P50 right-to-left parse, with safe defaults, no hard-coded threshold, bounded counters,
  rate-limited current-password re-entry, and no hashing before the cheap checks (T23, T39, T45, T59, T60, T62).
- [ ] Every audited action writes a record meeting AUD-2 to AUD-5 and ADR 0020 A18e, and every ledgered action its
  ledger entry or fails (T30, T46, T51, T53, T56).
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

Answered or revised by ADR 0021: A1d (HMAC-derived token, nothing stored), the one-time password's rules, the
current-password re-entry limit, the accepted per-username residual risk, and the MSG-13 ledger entries this area
writes.

### Deferred until after the first release

- **A24 — SSO proof of control** and what happens when a username match lacks proof; answered with GitLab SSO
  (ADR 0020).

### Delegated to the implementer (DOC-2)

- **A8a — Default rate-limit thresholds.** Safe defaults for registration, sign-in, and invitation acceptance
  within the ADR 0020 A8b windows, operator-overridable (AUTH-14). Chosen at `06` stage 2 and recorded in `06`
  "Configuration".
- Invitation code encoding (SRV-12), within ADR 0020 Q7b's 128 bits and Q7c's SHA-256 digest.

### Delegated by ADR 0017

Delegated under DOC-2 (ADR 0017). Each choice must meet the constraint stated with it and is recorded with the
implementation's pinned dependencies.

- **A1a — closed at stage 3:** `__Host-concord_session`.
- **A1c — closed at `05` stage 1:** the header is `X-CSRF-Token`, and the session read returns the token in a
  `csrf_token` field.
- **A1e — closed at `05` stage 1:** `CsrfTokenInvalid`, category `forbidden` (403).
- **A7e — closed at stage 1:** `argon2-cffi`'s PHC string (ADR 0020 A7c).
- **A8g — Rate-limit configuration keys, accepted ranges, and refusal response.** Key names, permitted value ranges,
  and the refusal's error identifier and retry hint, within AUTH-14 and area 6's naming rules. Keys and ranges
  are closed at `06` stage 2; the refusal is `RateLimited` (`rate_limited`, 429) with a `Retry-After` header,
  chosen at `05` stage 1.
- **A14 — closed at stage 5:** expired rows are deleted when presented, before the cap counts, and in a startup
  sweep; revoked rows are already gone (A21a).
- **A15f — closed at stage 8:** `POST /api/v1/account/password` with `current_password` and `new_password`,
  answered `204` with the replacement cookie.
- **A19d — closed at stage 7:** `Forbidden`, with a "denied" audit record.
- **A20a — closed at stage 3:** 32 CSPRNG bytes, base64url without padding (256 bits), no lookup prefix.
- **A21a — closed at stage 3:** revocation deletes the session row, so a revoked session is simply absent and
  cleanup removes only expired rows.
- **A22d — Origin configuration keys and malformed-origin reporting.** Key names (area 6) and how a refused
  malformed origin is logged, within WS-3 to WS-6 and ADR 0020 A11.
- **A23b — closed at stage 6:** `04` stage 7's dispatcher checks every open connection's session at each tick, so
  any process that ends a session closes its sockets within the 500 ms interval; a 30-second revalidation also
  catches expiry.
- **A23c — closed at stage 6:** close code 4001 for a revoked, ended, or expired session, 4002 for one renewed by a
  password change, and 4003 for "resync required"; no reason text.
- **A23d — closed at stage 6:** no application keepalive beyond the WebSocket protocol's own; subscribe and
  reconnect re-checks are ADR 0020 M5a's.
- **A18f — closed at `03` stage 1 (R6k):** one PostgreSQL transaction, with the record written inside the
  action's transaction.

## Dev plan

Stages are provisional; implementation starts only when the user asks, and area 2 becomes `active` only through the
documented process. No amendments to earlier specs are required.

1. Account and credential storage and setup: the account, credential, and session tables, NFC Argon2id behind the
   bounded hashing pool, and `concord setup` in one transaction with the genesis anchor (needs `06`'s ledger
   adapter), refusing a re-run, before registration opens (P2, P28–P32, P45; T18–T20). **Completed 2026-11-28.**
   Delegated choices (DOC-2): the library is `argon2-cffi` (A7e: its PHC encoding,
   `$argon2id$v=19$m=…,t=…,p=…$salt$hash`); the pool is worker threads, as many as the CPU count capped at 4, with a
   10-second wait refused as `PasswordHashingBusy` (`unavailable`); `concord setup` reads the password from a
   hidden, confirmed prompt, or from one line of standard input with `--password-stdin` (ADR 0020 A10b), refuses a
   `--password` flag, a `CONCORD_PASSWORD`, `CONCORD_SETUP_PASSWORD`, or `CONCORD_ADMIN_PASSWORD` variable, or a
   missing terminal without `--password-stdin` with `PasswordSourceRefused`, and validates the username and identity
   before asking; it uses the migration credential (`06` P15) and also refuses with `SchemaVersionMismatch` or
   `RestoreRequired` when the backend would; the bootstrap grant is audited as `instance_administrator_grant` with
   actor "operator" (P32). The instance row's existence marks setup complete, so concurrent runs create one
   administrator. Still to come: T18's sign-in is stage 4 and its server creation is `01`'s; setup checks the A7a
   length policy, and the common-password check joins at stage 3; session rows are created from stage 3 on. This is the
   `setup` command `06` stage 5 lists; that stage adds the other operator commands.
2. Rate limits and the proxy source, needed before any endpoint that hashes: the P50 parse, the three domains with
   bounded, admitted-attempt counters, and secret-free authentication logs (P33–P37, P50, P51; T23, T24, T45, T62).
   **Completed 2026-11-28.** Delegated choices (DOC-2): every domain is a sliding window of admitted-attempt times
   per key, held in an ordered table so pruning stops at the first live key, and one lock serializes each
   check-then-admit; at the cap the key with the oldest last attempt is evicted, and the 1st, 2nd, 4th, 8th, and so
   on eviction is logged with only the domain; every username that fails `01`'s format, or is reserved, shares one
   key; a refusal's `Retry-After` is the seconds until the oldest counted attempt drains, the larger when both
   sign-in counters refuse, and an admitted sign-in counts in both; an IPv4-mapped IPv6 address, forwarded or the
   peer's own, is read as IPv4; a fallback to the socket peer is logged as `source_fallback` with cause
   `forwarded_missing`, `forwarded_malformed`, or `forwarded_all_trusted`; the authentication log takes a fixed
   event and cause vocabulary, an opaque account identifier, and the source, logging a source that is not an IP
   address as `unparsed`. The windows for invitation issuance (refused with `InvitationIssuanceLimitReached`, `01`
   Q7i) and conversation start (`01`'s domains) live here too. Still to come: T23's and T24's endpoint parts
   (registration at stage 3, sign-in at stage 4) use these counters and this log; T45's startup refusal without a
   trusted proxy was tested at `06` stage 2.
3. Registration: setup-gated with `SetupRequired`, atomic, case-insensitive uniqueness at commit, policy, no email
   (P1, P3–P6; T1–T5, T27, T41). **Completed 2026-11-28.** `POST /api/v1/registrations` runs the `Origin` check, the
   registration limit, and the setup gate as dependencies before the body is validated, then the policy, then
   hashing (P45), and commits the account, credential, and first session together. Delegated choices (DOC-2): the
   common-password list is the SecLists entries listed under "Additional dependencies", compared case-folded, and
   `concord setup` now applies it too; an unknown field such as `email` is refused with `validation_failed` (`05`
   P6), so nothing extra is stored; a display name left out is stored as absent and shown as the username; the
   response is the account's identifier, username, and display name, with `Cache-Control: no-store`. Session
   issuance, which registration needs, is built here and stage 4 reuses it: A1a's cookie is
   `__Host-concord_session`, A20a's credential is 32 CSPRNG bytes, base64url without padding, and A21a's revocation
   deletes the row (the 10-session cap's revocation is the first use). A session the request already holds is
   replaced, as at sign-in (P4, P47). The refusals are published with the error envelope's model, so the generated
   types never carry the framework's own validation body; a body that is not JSON at all is refused by the framework
   before the cheap checks, uncounted but unhashed. Still to come: T4's later authenticated request uses the session
   read (stage 5); T5's sign-in is stage 4; agent identifiers (AGT-9) join the reserved usernames with `09` stage
   2's registry.
4. Sign-in and session issuance: `Origin` check, cheap checks before hashing, dummy verification, rehash, the
   serialized 10-session cap, replacement of a held session, a CSPRNG credential in the AUTH-7 cookie, SHA-256
   digest storage, instance and account scope (P7–P11, P17, P43, P45–P47; T6–T9, T58, T60, T61, T63). **Completed
   2026-11-28.** `POST /api/v1/sessions` checks the exact `Origin` before the body is read, then the sign-in limits
   for the source and the folded username, then the 512-byte bound, then runs exactly one verification: against the
   account's hash, or a fixed dummy hash made at startup with the configured parameters. No database connection is
   held while hashing: the account is read, verified, then locked and read again, and the sign-in is refused like
   any other if its hash or state changed meanwhile (P46). Delegated choices (DOC-2): the body is checked only for
   its two string fields before the limits, since the username key needs it; the 512-byte bound is measured after
   NFC; only a weaker hash is rehashed (less memory, fewer iterations, or a shorter salt or output than configured;
   parallelism never triggers one), so a stronger hash survives a lowered configuration. The cap's tie-break
   compares session identifiers by byte order (`COLLATE "C"`), so the revoked session never depends on the
   database's locale. Accepted residual: a wrong password against a not-yet-rehashed weaker hash costs less than the
   dummy verification (P8's "as far as reasonably possible"). Still to come: stage 9 replaces the blanket refusal of
   one-time credentials (no command creates one yet) with the valid, spent, and expired paths; T6's, T58's, and
   T63's later authenticated requests use the session read (stage 5); T63's WebSocket closure is stage 6; the
   busy-pool test shortens the real semaphore wait to 50 ms.
5. Session lifetime, sign-out, session list, CSRF, and revocation over HTTP: injected-clock AUTH-6 limits with the
   ADR 0020 A25 and A26 rules, the HMAC-derived token and its secret, cookie clearing, `no-store`, and per-request
   revocation (P13–P15, P18–P22, P44, P48; T10–T12, T17, T32, T36). **Completed 2026-11-28.** `GET /api/v1/session`,
   `DELETE /api/v1/session`, `GET /api/v1/account/sessions`, and `DELETE /api/v1/account/sessions/{session}` read
   the session from PostgreSQL on every request, refuse it at exactly either deadline (A25), and record each
   authenticated HTTP request as use (A26). Delegated choices (DOC-2): A14's cleanup deletes an expired row when it
   is presented, removes an account's expired rows before the cap counts, and sweeps all expired rows at startup; a
   session of an account that is not active, or is restore-locked, is refused; the CSRF secret is read once at
   startup and must hold at least 32 bytes, so rotation is a restart; the session read returns the account, the
   token, `dm_notice_acknowledged`, `password_change_required`, and the release version, and both flags are false
   until the stages that set them (`03`'s DM-access notice, stage 9); sign-out answers `204` and always clears the
   cookie; the session list shows a coarse client such as "Firefox on Linux" (migration 0005), never the raw
   `User-Agent`; ending another account's session, or one that does not exist, is `NotFound` (R6h); a session past
   either deadline is neither listed nor endable, even before cleanup removes it; a request refused for its CSRF
   token does not count as use; each refusal of a session is logged server-side as `session_refused` with cause
   `session_missing`, `session_expired`, or `account_unusable` (A11), never with the credential; a failed startup
   sweep is logged and serving continues. T4's, T6's, T58's, and T63's later requests are tested here. Still to
   come: T11's handshake reset and the WebSocket closures of P13 and P44 are stage 6; T32's and T36's
   password-change replacement is stage 8.
6. WebSocket authentication with area 4: WS-1 to WS-7 handshake and origin checks, WS-8 revalidation and immediate
   closure on revocation or expiry. No path may leave a receive-only connection honouring a dead session.
   **Completed 2026-11-29.** `/api/v1/events` authenticates in the handshake by the session cookie and the exact
   `Origin` before the upgrade (WS-1, WS-2, WS-5 to WS-7), counts the handshake as authenticated use (A26), and
   refuses a missing, invalid, expired, or ended session, an unapproved, absent, empty, `null`, or malformed origin
   (including one that only matches the request's `Host`), and a password-change-required session (P38) with one
   undifferentiated pre-upgrade refusal (an HTTP 403) (T15, T29). The closures of stages 5, 7, 8, and 9 (sign-out,
   ending a session from the list (P44), an administrator's session end, the 11th sign-in (A6a), a replacing
   sign-in, with a failed one leaving the held session and its socket (T63), password change, operator reset,
   deactivation) reach open sockets through `04` stage 7's dispatcher check, and the in-process ones are tested;
   neither event delivery nor revalidation resets the idle window (T11). See `04` stage 7's note for the close codes
   (A23b, A23c, A23d closed).
7. Audit and the operator administrator commands: the AUD-2 to AUD-5 record rule, `concord admin grant` and `revoke`
   with ledger entries and the P49 outcomes (needs `01`'s ADM-9 check) (P41, P42, P49; T30, T46, T53). **Completed
   2026-11-28.** `concord admin grant|revoke --username` run under the runtime credential; a change, its audit
   record (actor "operator"), and its ledger entry (the account) commit together through the ledger writer, and a
   no-op or refusal writes neither. `GET`, `DELETE /api/v1/accounts/{account}/sessions` and `DELETE
   /api/v1/accounts/{account}/sessions/{session}` let an instance administrator list and end another account's
   sessions, audited in the same transaction, which also reads the caller's authority under a share lock. Delegated
   choices (DOC-2): A19d's refusal is `Forbidden`; a `Forbidden` or `NotFound` refusal writes one "denied" record
   afterwards when the target is a well-formed identifier (R6p); ending all sessions of an account that holds none
   deletes nothing and records nothing; listing another account's sessions is a read and is not audited; a deleted
   account is `AccountNotFound` to the commands, and an unknown or deleted target account is `NotFound` to the
   endpoints; a no-op exits `0` and reports that nothing changed, a refusal, an unknown commit outcome, or an
   unreachable database exits `1`, and a configuration error exits `2`. Still to come: ADM-9's check finds no
   servers until `01` stage 4 builds memberships and replaces it (named in that stage), so the
   `ServerRequiresAdministrator` refusal is tested here by substituting the check; the ended sessions' WebSocket
   closure is stage 6; the administration page's confirmation step is `10`'s (P20).
8. Known-password change: current-password re-entry under the sign-in limit, per-account serialization, row
   replacement, audit, and the ledger entry before commit; no reset or recovery path (P46, P48; T22, T56, T57, T59).
   **Completed 2026-11-28.** A15f's shape: `POST /api/v1/account/password` with `current_password` and
   `new_password`, answered `204` with the replacement cookie and `no-store`; the client re-reads the session for
   its new token. The session and its CSRF token come first, then the re-entry limit for the username, then the new
   password's policy, then one verification and the new hash outside any transaction. Under the account lock the
   current password is re-verified only if another change committed meanwhile, so a racing change is refused with
   `CurrentPasswordIncorrect` (T57). One transaction then replaces the hash and clears any one-time state, ends
   every other session, replaces this session's row (same creation time and absolute deadline, idle window reset),
   and writes the audit record, committing through the ledger writer with a password-change entry (account only).
   Delegated choices (DOC-2): the changing session's row is locked too, and a session ended meanwhile, or an account
   deactivated or restore-locked meanwhile, is `SessionRequired`; refusals and successes are logged as
   `password_change_refused` and `password_changed`; a cookie's expiry is formatted in UTC whatever time zone
   PostgreSQL returns. The revoked sessions' and the replaced row's WebSocket closures (4001 and 4002) were built at
   stage 6; the change that completes an operator one-time password, including refusing an expired one as the
   current password, is stage 9; the racing sign-in that takes the lock after a change is covered by stage 4's P46
   test.
9. Operator-assisted recovery: `concord account reset-password` with ADR 0021's one-time password, the
   password-change-required session, restore-lock release, no reactivation, ledger entry, and audit (P38; T51, T54,
   T55). No in-product administrator credential reset exists (AUTH-12). **Completed 2026-11-28.** `concord account
   reset-password --username` issues the one-time password, prints it only to the operator, and in one transaction
   replaces the credential (and any unused one-time password), ends every session, clears a restore lock, and writes
   the audit record (actor "operator"), committing through the ledger writer with a password-change entry; a
   deactivated account stays deactivated. A sign-in with it spends it and creates a password-change-required session
   (migration 0006). That session may read itself, sign out, and change the password, with the one-time password as
   the current password until it expires; everything else is `PasswordChangeRequired`. The change ends the
   restriction with a replacement row. Delegated choices (DOC-2): the encoding is uppercase base32 without padding;
   an expired one-time password costs one dummy verification and is `CurrentPasswordIncorrect`; the command uses the
   runtime credential; operations that need no session (the instance read, registration, sign-in) ignore the
   restriction, and sign-in still replaces the restricted session (P47); a one-time credential must carry an expiry
   (a constraint). Still to come: the handshake refusal for a restricted session and the WebSocket closures are
   stage 6; P39's disclosure text is shown by `10`'s registration and account settings pages (its stage 4).
10. OIDC-compatibility guard: verify P25 and P26 and that nothing links on a username match alone (A24). No OIDC
    endpoint, configuration key, or dependency is added.
