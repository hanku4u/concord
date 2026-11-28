---
status: proposed
description: Specifies first-release registration, local sign-in and sign-out, server-side cookie sessions with revoked-session WebSocket closure, signed-in known-password change, first instance-administrator bootstrap, abuse prevention with trusted-proxy rate-limit sources, the absence of self-service recovery, digest-stored invitation codes, and the durable audit rule for administrator credential, session, content-access, and recovery actions, and records the mechanics the accepted ADRs leave open.
---

# 02 Authentication and sessions

## Purpose

This document covers area 2 of the planned specification set, "Authentication and identity": open registration,
local username-and-password sign-in, sign-out, the session lifecycle over HTTP and the WebSocket handshake,
signed-in known-password change, the deployment-setup step that creates the first instance administrator, abuse
prevention, the absence of self-service recovery, and the audit of administrator actions on credentials, sessions,
content access, and recovery. It builds on ADR 0016 and `01-product-domain.md` and contradicts neither. It
authorizes no implementation (DOC-1).

Statements are **decided** (an ADR 0016 ID, cited, not restated), **proposed** (`P<n>`, this document's proposal;
the user may accept, replace, or reject each, and an implementation must not treat one as settled), or **open**
(`A<n>`, listed under "Open questions"; only the user answers those classified as needing the user).

## Confirmed requirements

The governing decisions are in ADR 0016; this document cites them and does not restate them.

- ARCH-2 (single process), ARCH-3 (PostgreSQL holds durable state; ledger exception), ARCH-4 (HTTP plus WebSocket)
- ID-1 (instance-aware identity), ID-2 (unique username, sign-in handle), ID-3 (open registration)
- ADM-6 (instance-administrator authority), ADM-8 (operator command grants and removes it), ADM-9 (member
  administrator invariant)
- SRV-11 to SRV-13 (invitation validity, digest storage, log secrecy)
- MSG-8 steps 3–5 (restore invalidates sessions and invitations), MSG-9 (post-backup password rollback unresolved),
  MSG-10 (safe rendering)
- AUD-1 to AUD-4 (audited actions, record content, durability, coupling)
- OPS-2 (single origin behind TLS proxy), DOC-2 (delegated choices)

Username rules (`01-product-domain.md` Q2), display names (Q3), identifier format (Q4), and account deletion (Q15)
stay open in `01`.

### Authentication security

- AUTH-1 (local sign-in; SSO deferred), AUTH-2 (server-side revocable session), AUTH-3 (digest only stored),
  AUTH-4 (CSPRNG, ≥128 bits), AUTH-5 (never in URLs or logs), AUTH-6 (30-day absolute, 7-day idle)
- AUTH-7 (cookie attributes), AUTH-8 (synchronizer-token CSRF), AUTH-9 (Argon2id, 12–128 characters), AUTH-10 (no
  email verification, no self-service recovery)
- AUTH-11 (known-password change revokes other sessions), AUTH-12 (administrator may end a session, never reset a
  password), AUTH-13 (setup before registration), AUTH-14 (three rate-limit domains, trusted-proxy source),
  AUTH-15 (SSO linking requires proof)
- WS-1 (handshake-time authentication), WS-2 (session cookie, no ticket), WS-3 to WS-7 (origin rules), WS-8
  (30-second revalidation; revoked session closes immediately), WS-9 (session event versus authorization event)
- RT-5, RT-6 (delivery-time authorization; lost access filters one resource)

## Scope

In scope: registration of a local account, credential storage at rest, local sign-in and sign-out, the session
lifecycle, known-password change, the bootstrap of the first instance administrator, the authentication half of
abuse prevention, the absence of self-service recovery, the audit record rule, and the constraints that keep a
later GitLab OIDC integration from forcing an identity remodel.

Out of scope: see "Out of scope".

## Terms

- **Visitor** — a client that holds no valid session.
- **Credential** — secret material proving an account's identity to this instance; in the first release, a
  password. Whether an account may hold zero or several is A12.
- **Session** — server-recognized authenticated state created by a successful sign-in and ended by sign-out,
  expiry, or revocation (AUTH-2).
- **Session credential** — the opaque value the browser holds in the session cookie (AUTH-4, AUTH-7).
- **Deployment setup** — the operator-run command-line action, once per instance before public registration
  opens, that creates the first instance administrator (AUTH-13; command shape A10, packaging area 6).
- **Bootstrap administrator** — the instance administrator deployment setup establishes.

## Registration

Registration accepts a username and a password, creates exactly one account, and needs no invitation (ID-3). It
creates no server membership and no invitation. A username already held fails with `UsernameAlreadyTaken` and
creates no account (`01-product-domain.md` journey 1, T1). Setup gating and non-promotion: AUTH-13.

### Proposed behaviour

- **P1 — Registration is atomic.** The account and its credential are both committed, or neither is.
- **P2 — Credentials are never stored or returned in recoverable form.** The password is hashed with Argon2id
  through a maintained password-hashing library and verified with that library's verification function. The
  plaintext never reaches the database, logs, error payloads, or responses. Parameters, salt, encoding, stored
  format, and rehash policy: A7.
- **P3 — Duplicate usernames are refused at commit, not only by a prior check.** Concurrent registrations for one
  username yield at most one account; the loser receives `UsernameAlreadyTaken`. The comparison rule is Q2's;
  until then the implementation must not assume case-folding.
- **P4 — A registration response carries no session material** while A4 is unanswered; auto-sign-in would need
  the user's approval.
- **P5 — A registration response never echoes the password** or any hash, salt, or internal identifier the client
  does not need.
- **P6 — Registration opens as soon as setup completes and stays open.** An operator closure would be new policy
  (A2c).

## Local sign-in

Sign-in authenticates a local account by username and password (AUTH-1) and yields a session usable for HTTP
requests and the WebSocket handshake (AUTH-2, WS-2).

### Proposed behaviour

- **P7 — A failed sign-in creates or upgrades nothing.** No partial authentication state survives.
- **P8 — Sign-in does not disclose whether a username exists.** An unknown username and a wrong password produce
  the same error and, as far as reasonably possible, the same observable timing (A5 decides).
- **P9 — Sign-in matches the username by the rule Q2 settles.** Until then, matching is on the exact stored value
  with no trimming or case-folding, recorded as provisional in the implementation notes.
- **P10 — Session issuance does not depend on the credential type.** Sign-in verifies *a* credential and issues
  the session the same way whatever verified it, so a later OIDC flow reuses issuance. Constrains A12; decides
  nothing about OIDC.
- **P11 — A successful sign-in creates exactly one new session** (A6 decides how many may coexist) and sets only
  the session credential; it never returns the password or hash.
- **P12 — No multi-factor authentication is specified.** If wanted in the first release, it needs its own
  specification (A13).

## Sign-out

- **P13 — Sign-out ends the session used for the request.** Afterwards an HTTP request bearing it is
  unauthenticated, and every WebSocket it authenticates is closed under WS-8, whether sending or only receiving.
  Delivered content is not retracted; a lost resource authorization is the different event in WS-9.
- **P14 — Sign-out is idempotent.** Signing out with an already-ended session leaves the client signed out rather
  than returning an error that reveals whether the credential was real.
- **P15 — Whether sign-out ends the account's other sessions is A6c,** and the client must not assume either way.

## Sessions

Form, credential, lifetime, cookie, CSRF, handshake, origin, and revalidation rules are AUTH-2 to AUTH-8 and WS-1
to WS-9. A session ended by an instance administrator (AUTH-12) takes the same closure path as sign-out.

### Proposed properties

*P16 was retired when its CSPRNG and entropy content became decided (now AUTH-4).*

- **P17 — A session record carries its instance and account, and every lookup filters on both.** A session from
  another instance resolves to nothing.
- **P18 — In-process session state is a cache reconstructed from PostgreSQL, never the only copy.** A restart
  neither invalidates a valid session nor resurrects a revoked one.
- **P19 — Expiry is evaluated server-side against an injected clock,** so tests move time without sleeping and no
  client-supplied time is trusted.
- **P20 — Session credentials do not survive an authentication change.** Any credential issued to a visitor
  before sign-in stops authenticating; sign-in issues a fresh value (session-fixation defence). A known-password
  change follows P23.
- **P21 — State-changing requests carry the synchronizer token (AUTH-8) with the mechanics A1 defines.** Safe read
  requests do not require a token.
- **P22 — Session material never appears in URLs or logs** (AUTH-5). On HTTP the cookie is its only carrier; the
  handshake presents the same cookie (WS-2).
- **P23 — A known-password change does not bypass the session rules.** Its session effect is AUTH-11; the rest
  is A15.
- **P24 — A WebSocket connection is authenticated and origin-checked in the handshake** under WS-1 to WS-7, and
  revalidated and closed under WS-8 (expiry-only case A23a); message-level authorization belongs to area 3.

## Identity constraints for a later GitLab OIDC integration

Nothing here implements SSO, chooses a client library, or defines a flow (AUTH-1, AUTH-15, ID-1). An account is
the identity; how it authenticates is not.

- **P25 — An account's identity does not depend on the password.** An account must be representable without a
  local password, and adding a second authentication method must not change its instance-qualified identifier,
  username, memberships, or authored content. Row or column is a schema choice; the coupling must not exist.
  (Depends on A12.)
- **P26 — Session issuance is credential-agnostic** (P10). An OIDC flow ends by issuing a session through the same
  path, so expiry, revocation, and sign-out behave identically.
- **P27 — OIDC settings do not enter the first release's configuration surface.** No client ID, secret, issuer
  URL, scopes, or claim mapping is added now; area 6 defines them if SSO is approved.

Not asked until the user decides SSO is in a later release: auto-provisioning, SSO-only instances, GitLab group
mapping, and recovery for an SSO-only account.

## First instance administrator bootstrap

Setup and instance-administrator appointment and removal are AUTH-13 and ADM-8, subject to ADM-9.

### Proposed behaviour

- **P28 — Deployment setup is the only first-release path that creates the bootstrap administrator.**
  Registration never grants instance-administrator authority, and no route promotes the first registrant.
- **P29 — After setup, at least one instance administrator exists, can sign in, and can create a server**
  (mirrors `01-product-domain.md` T21).
- **P30 — Setup ships no credential.** No default administrator password, seeded hash, or setup secret is in the
  repository or the package. Any operator-supplied secret is provided at run time and not logged.
- **P31 — Setup is not silently repeatable.** A re-run must not create a second administrator, reset a credential,
  or grant authority to another account without an explicit, logged operator action. Refuse, ignore, or
  idempotent is A10c.
- **P32 — Bootstrap actions are logged** with enough detail to audit who gained instance-administrator authority
  and when, without passwords.

## Abuse prevention

The three rate-limit domains and the trusted-proxy source rule are AUTH-14.

### Proposed behaviour

- **P33 — Attempts can be keyed by account, the established client source, or both** as A8b settles, without the
  counter distinguishing an existing username from a missing one (P8).
- **P34 — Throttling must not let an unauthenticated party permanently deny an account access.** If lockout is
  chosen it expires without operator action or is scoped to the source rather than the account. Constrains A8;
  chooses nothing.
- **P35 — Authentication events are logged without secrets:** successful and failed sign-ins, sign-outs,
  revocations, bootstrap, and resets if any exist, with the time, the account when known, and the client source as
  AUTH-14 establishes it. Passwords, hashes, session credentials, and session digests never appear in logs.
- **P36 — Registration, sign-in, and invitation acceptance use independent counters and configuration.** No
  domain consumes another's budget.
- **P37 — Limits are enforced from operator configuration.** A missing setting falls back to the documented safe
  default (DOC-2), never to unlimited, and no threshold is hard-coded in place of configuration. An absent
  trusted-proxy configuration is never read as trusting every forwarding header; what it does instead is A8d.

## Account recovery and known-password change

No self-service reset or recovery exists (AUTH-10); an administrator may end sessions but never set, reset, or
recover a password (AUTH-12). A known-password change is a credential change, not recovery (AUTH-11). Account
deactivation and deletion are `01` Q15. A restore can roll a changed password back to its earlier hash (MSG-9);
this document adds no handling for it.

### Proposed behaviour

- **P38 — No recovery path bypasses proof of account control or an approved administrator authority.** Any
  authority beyond AUTH-12 would need explicit approval. Session ending is audited (AUD-1); its session effect
  follows A21.
- **P39 — An instance with no recovery mechanism says so.** The product must not imply a lost password is
  recoverable through support it does not have; the disclosure is A9b. The account stays unusable unless the user
  approves a non-self-service path (A9a).
- **P40 — Recovery never reveals account existence** to an unauthenticated requester (P8).

## Administrator audit

The audited actions, record content, durability, and coupling are AUD-1 to AUD-4. This document owns the record
content rule; tests for the audited content-access, deletion, and recovery actions belong with the areas that own
those actions (`01`, area 3, area 4). An account's own known-password change is not an administrator action under
AUD-1; whether it is audited is A15d.

### Proposed behaviour

- **P41 — The audit record is committed with the action it describes** (AUD-4). An action without its record, or a
  record for an action that did not happen, is a defect. The atomic mechanism (one transaction or another ordering)
  is delegated (A18f; ADR 0017).
- **P42 — Audit records are append-only from the application's side, if A18 approves that rule.** No application
  route edits or deletes one; disposal follows A18c. A proposal only until then.

## Cross-cutting security requirements

- **Storage.** No value a database reader could present as a session credential is stored (AUTH-3); the digest is
  A20b, the Argon2id parameters A7c.
- **Transport.** No supported deployment sends a password or session credential in clear text (OPS-2).
- **CSRF and XSS.** A session readable by injected script defeats the CSRF design, so the rendering policy
  (MSG-10; `01` Q14 for remaining display details) is a dependency of P21.
- **Revocation.** Ending a session server-side is required for sign-out, known-password change (other sessions),
  and administrator session ending; mechanism A21a, HTTP latency A21b, live-connection closure A23.
- **Least disclosure.** Sign-in errors and timing do not reveal whether a username is held (P8, A5), recovery adds
  no existence oracle (P40), and session errors follow A11. Registration's `UsernameAlreadyTaken` is the one
  decided disclosure (ID-2; `01`) and stays confined to registration.

## Errors

Transport representation, status codes, and payload shape belong to area 5. Domain-level error identifiers:

| Error | Raised when | Status |
| --- | --- | --- |
| `UsernameAlreadyTaken` | registration names a username already held on the instance | confirmed (`01-product-domain.md`) |
| `InvalidCredentials` | sign-in presents a username and password that do not authenticate an account | proposed name (A5 decides disclosure) |
| `SessionRequired` | a protected request or WebSocket handshake carries no usable session | proposed name (A11) |
| `SessionExpired` | the presented session is expired; A25 settles the exact boundary | proposed name (A11) |
| `SessionRevoked` | the presented session was ended by sign-out or revocation | proposed name (A11) |
| `SetupAlreadyCompleted` | deployment setup runs again after it completed | proposed only if A10c chooses refusal |

If A11 chooses one unauthenticated outcome, the last three session rows collapse into one. Names are identifiers,
not API field names. A refused WebSocket handshake (no usable session, unapproved origin, or unusable `Origin`) is
refused before the upgrade (WS-1, WS-5); its transport representation is area 5's. The rate-limit refusal gets no
identifier until A8 settles it.

## Configuration

Fixed by ADR 0016 and not operator-configurable (AUTH-16): the session lifetime (AUTH-6), cookie attributes
(AUTH-7), CSRF kind (AUTH-8), Argon2id and the 12–128 bounds (AUTH-9), the 30-second revalidation floor and revoked-session
closure (WS-8), audit durability and coupling (AUD-3, AUD-4), digest-only invitation storage (SRV-12), and the
no-verification and no-recovery rules (AUTH-10).

Configurable but not yet keyed (area 6 owns the surface): the three rate-limit domains' thresholds, windows, and
accepted ranges (A8; safe defaults per DOC-2), the trusted-proxy configuration (A8c, A8d), and the WebSocket
approved-origin list (WS-3, A22). No key is named here; naming a key before its policy exists would freeze a
decision nobody made. The change that names one must give each property, its top-level key, accepted values, and
the default when the file or value is missing, checked against keys other specs use. P37 forbids a hard-coded
threshold or a missing setting meaning "unlimited".

## Additional dependencies

The repository has no dependency manifest. This document selects no Argon2id library, session library, web
framework component, or OIDC client. Answers to A7, A1, and A20, and any later OIDC work, record the chosen
libraries with exact versions here and add pins once manifests exist.

## Dependencies on other documents and open questions

- `01-product-domain.md` Q1/Q4 (identifier format; P17), Q2 (username rules; P3, P9 — blocks registration and
  sign-in with A2–A4), Q3 (display names; A3), Q6 (instance-administrator authority; P28, P38, A10, A19), Q7
  (invitation entropy, digest, delivery, and policy), Q15 (account lifecycle; recovery is not deletion).
- Area 3 — authorization after authentication; server-administrator demotion.
- Area 4 — the closure path, revalidation enforcement, and delivery-time authorization (A23; RT-5, RT-6).
- Area 5 — error transport, the rejected-handshake response, and the known-password change shape (A15).
- Area 6 — setup command packaging (A10), TLS termination, rate-limit, trusted-proxy, and origin keys (A8, A22),
  cookie name and expiry (A1), log and audit handling (A18).
- Before the affected code ships: A1 and A20 before session issuance; A21 before revocation; A22 and A23 before
  real-time authentication; A8 before rate limits; A10 before setup and further appointments; A15 before
  credential change; A18 before any audited action; A19 before administrator session ending; `01` Q7 before
  invitation issuance.

## Testing

All tests run without external network access, wall-clock sleeps, or test-order dependence, against an isolated
test database (in-memory, or a local isolated PostgreSQL where needed) and an injected clock. No test sends email,
calls GitLab, or writes to a real user's configuration or data directory. Tests needing a running instance
complete setup through the path under test or a test-only fixture recording setup as complete (no command shape is
assumed). Rate-limit tests supply their own values. Each case is **determinable** or **blocked by A<n>**.
Registration cases assert the account outcome; request shape follows A3 and the response follows A4.

1. **T1 — Registration creates exactly one account.** Given a setup-complete instance with no `alice`, when a
   visitor registers `alice`, then one account `alice` exists and no membership or invitation was created.
   *Determinable.*
2. **T2 — Duplicate username is refused.** Given `alice`, when `alice` registers again, then
   `UsernameAlreadyTaken`, the account count is unchanged, and no second credential exists. *Determinable.*
3. **T3 — Concurrent duplicate registration commits once.** Given a fresh isolated PostgreSQL database, when two
   registrations for one username run concurrently and the uniqueness failure is handled, then a fresh
   transaction reads exactly one account. *Determinable* (mirrors `01` T14).
4. **T4 — Registration needs no invitation.** Given a setup-complete instance with no invitations, when a visitor
   registers, then the account is created. *Determinable.*
5. **T5 — Passwords are not stored or returned in plaintext.** Given a registered account, when the stored
   credential is inspected and sign-in with the original password is attempted, then the stored value is not and
   does not contain the plaintext, is Argon2id, differs between two accounts with the same password, verification
   succeeds, and no response contains the password or stored value. *Determinable* (P2, AUTH-9); parameters and
   format are A7's.
6. **T6 — Sign-in creates a usable session.** Given a registered account, when it signs in correctly, then the
   cookie authenticates a later protected request as that account and carries the AUTH-7 attributes.
   *Determinable* (P11); literal name and expiry per A1, digest per A20.
7. **T7 — Wrong password creates no session.** Given a registered account, when sign-in presents a wrong password,
   then `InvalidCredentials` and no usable session. *Determinable.*
8. **T8 — Unknown username creates no session.** Given no account `nobody`, when sign-in presents `nobody`, then it
   is refused and no session exists. *Determinable*; disclosure is T9's.
9. **T9 — Failed sign-in does not disclose username existence.** Given `alice` and no `bob`, when sign-in fails
   with `alice`/wrong password and `bob`/any password, then both produce the same error identifier and body apart
   from approved non-disclosing values. *Blocked by A5*, meaningful only if P8 is adopted. Timing is tested only as
   a documented tolerance, never a hard assertion.
10. **T10 — Sign-out ends the session.** Given a signed-in client, when it signs out and reuses the credential,
    then the request is unauthenticated; repeating sign-out is harmless. *Determinable* (P13, P14).
11. **T11 — A session is refused once either lifetime limit is passed.** Given a session created at T and an
    injected clock, a request before T + 30 days and within 7 days of last authenticated use succeeds; past either
    limit it fails with `SessionExpired` or A11's single error; authenticated use resets only the idle window.
    *Blocked by A11* (error), *A25* (exact boundary), *A26* (which uses reset idle); durations are AUTH-6.
12. **T12 — A revoked session stops authenticating.** Given a session revoked through sign-out or revocation, when
    a request arrives after the latency A21b permits, then it is refused with no side effect. *Blocked by A21b*;
    the end state is AUTH-2.
13. **T13 — A pre-authentication credential does not authenticate.** Given any credential issued to a visitor
    before sign-in, when the visitor signs in, then the old value no longer authenticates and a fresh value is
    used. *Determinable* if a pre-sign-in cookie exists; otherwise the test records that and passes (P20).
14. **T14 — Sessions are instance-scoped.** Given two isolated instances in one harness, when instance A's session
    is presented to B, then B treats the request as unauthenticated. *Determinable* (P17).
15. **T15 — An unauthenticated WebSocket handshake is refused before the upgrade.** Given no session, or an
    invalid, expired, or revoked one, when a client opens the chat WebSocket, then the handshake is rejected and no
    socket is established. *Determinable* (WS-1, P24); reporting is area 5's.
16. **T16 — A revoked session's WebSocket is closed without waiting for revalidation.** Given an authenticated
    WebSocket that receives but never sends, when its session is revoked or signed out, then the connection closes
    without waiting for revalidation, a delivery attempt, or a client message, nothing further is delivered, and
    delivered content is not retracted. *Determinable* (WS-8, P13); mechanism, close code, and reporting are A23's;
    expiry-only is T44.
17. **T17 — CSRF is refused for browser-attached credentials.** Given a cookie session, when a state-changing
    request carries the cookie but no valid synchronizer token, then it is refused and state is unchanged; with a
    valid token it succeeds. *Determinable* in structure (AUTH-8, P21); token mechanics are A1's.
18. **T18 — Deployment setup creates the first administrator.** Given a fresh instance, when the setup command
    completes, then at least one instance administrator exists, can sign in, and can create a server.
    *Determinable* at the outcome level (P29); command shape is A10's.
19. **T19 — Setup ships no credential.** Given the built package and repository, when searched for a default
    administrator password or seeded credential, then none exists and setup requires operator input.
    *Determinable* (P30).
20. **T20 — Setup does not silently repeat.** Given a completed setup, when setup runs again, then no second
    administrator is created and no credential is reset; the outcome matches A10c (refusal, no-op, or explicit
    action). *Blocked by A10c* for the expected outcome; the "no silent side effect" half is determinable (P31).
21. **T21 — Registration never grants instance-administrator authority.** Given a setup-complete instance, when an
    account registers, then it cannot create a server and holds no such authority. *Determinable* (P28).
22. **T22 — A known-password change disables the old password and revokes other sessions.** Given a signed-in
    account holding two other sessions, when it changes its password through the A15 operation, then the old
    password no longer signs in, the new one does, the two other sessions no longer authenticate, the changing
    session stays valid, and each revoked session's WebSocket closes without waiting for revalidation (AUTH-11,
    WS-8). *Determinable* for the session outcome; the operation shape is A15's.
23. **T23 — Registration and sign-in limits are separate and configured.** Given test-supplied limits, when the
    registration limit is exhausted, registration is refused while an existing account still signs in, and the
    reverse holds. *Determinable* once the implementer records the configuration keys and accepted range (A8g,
    delegated); the structure is AUTH-14. The third
    domain is T39.
24. **T24 — Authentication logs contain no secrets.** Given successful and failed sign-ins, when the authentication
    log is read, then it records event, time, account when known, and established client source, and contains no
    password, hash, session credential, or digest. *Determinable* (P35).
25. **T25 — An account is not coupled to a password credential.** Given an account created without a local
    password through a fixture representing a future external identity, when referenced, then it keeps the same
    instance-qualified identifier and can hold memberships and author messages. A compatibility guard, not an OIDC
    feature. *Blocked by A12*.
26. **T26 — Session credentials are stored only as digests.** Given a signed-in client, when a fresh transaction
    reads the session row, then no value equals the cookie credential, and presenting the stored digest as the
    cookie does not authenticate. *Determinable* (AUTH-3); digest and comparison are A20b.
27. **T27 — Registration is closed before setup and open after.** Given an instance without completed setup, when
    a visitor registers, then it is refused and no account exists; after setup, registration succeeds.
    *Determinable* (AUTH-13, P6).
28. **T28 — The first registrant is never promoted.** Given a setup-complete instance, when the first ordinary
    account registers, then it holds no instance-administrator authority and cannot create a server; a later
    registration is treated identically. *Determinable* (AUTH-13, P28).
29. **T29 — WebSocket origin checks use trusted configuration and fail closed.** Given a valid session, a
    handshake from an origin outside the configured set is refused before any message while an approved origin
    connects; a missing, empty, or unusable configuration refuses; an absent, empty, `null`, or malformed `Origin`
    is refused even with valid configuration; an `Origin` matching a request-supplied `Host` or `X-Forwarded-Host`
    is refused unless configured. *Determinable* (WS-3 to WS-5, P24); keys, schemes, ports, and comparison are
    A22's.
30. **T30 — Administrator session ending is audited without secrets, and password reset is refused.** Given an
    instance administrator ending another account's session, the audit record names actor, affected account,
    action, and time and contains no password, hash, session credential, or digest, and the ended session's
    WebSocket closes immediately; a request to set, reset, or recover that password is refused and no credential
    changes (AUTH-12, AUD-2, WS-8). *Determinable* for the authority boundary and record content; the operation is
    A19's.
31. **T31 — SSO never links on a username match alone.** Given an existing local account whose username matches a
    GitLab username and no proof of control, when that SSO identity signs in, then it is not linked. *Deferred* to
    the stage that adds SSO; the proof method is A24.
32. **T32 — The session cookie carries every confirmed attribute.** Given every response that sets the cookie
    (sign-in, rotation, sign-out), the `Set-Cookie` header is host-only with the `__Host-` prefix, `Secure`,
    `HttpOnly`, `SameSite=Lax`, `Path=/`, and no `Domain` (AUTH-7). *Determinable*; name suffix and expiry are A1's.
33. **T33 — Session credentials are CSPRNG output, independent of the account.** Given two sign-ins by one account
    at the same injected time, the credentials differ, neither contains the account identifier or username, and
    generation uses the CSPRNG rather than a counter, UUID, or derived value. *Determinable* (AUTH-4); the
    ≥128-bit floor is asserted once A20a fixes the encoding.
34. **T34 — Session material never appears in a URL or a log.** Given a sign-in and an authenticated handshake,
    when request lines, URL, query, fragment, `Referer`, access log, and application logs are inspected, then no
    session credential or other secret appears. *Determinable* (AUTH-5, WS-2).
35. **T35 — Wildcard origin configuration is rejected.** Given approved-origin configuration containing `*`,
    `*.example.com`, a scheme wildcard, or a port wildcard, when loaded, then the entry is rejected and never
    widens the set; a handshake the wildcard would have matched is refused. *Determinable* (WS-6); stop-or-refuse
    on invalid configuration is A22c.
36. **T36 — The synchronizer token works while the cookie stays `HttpOnly`.** Given the page-issued token and an
    `HttpOnly` cookie, a state-changing request with a valid token succeeds and without one is refused; the cookie
    is never made script-readable or duplicated, and `SameSite=Lax` is not treated as the defence.
    *Determinable* in structure (AUTH-8); mechanics are A1's.
37. **T37 — A first message is never an authentication step.** Given a handshake with no credential, when the
    client tries to supply a valid session in the first post-handshake message, then the handshake was already
    refused and no message is processed; an implementation that waits for an authentication frame fails.
    *Determinable* (WS-1).
38. **T38 — A listed origin approves only itself.** Given `https://example.com` but not `https://app.example.com`,
    a handshake from `https://app.example.com` is refused; after it is added as its own entry it is accepted, while
    `example.com` still does not accept `https://staging.app.example.com` and the subdomain entry does not accept
    `https://example.com`. *Determinable* (WS-6).
39. **T39 — Invitation acceptance has its own rate-limit domain.** Given test-supplied limits for all three
    domains, when acceptance is exhausted, registration and sign-in still succeed; when either of those is
    exhausted, acceptance still succeeds within its budget. *Determinable* once the implementer records keys, accepted
    range, and refusal (A8g, `01` Q7k and Q7l, delegated); the structure is AUTH-14.
40. **T40 — Password length is enforced at 12 and 128 characters.** When registration or a password change submits
    fewer than 12 or more than 128 characters, it is refused; a length within range succeeds. *Determinable* for
    the bounds (AUTH-9); the counting unit and wording are A7's.
41. **T41 — Registration performs no email verification.** Given a setup-complete instance, when a visitor
    registers without supplying or confirming an email address, the account is created and can sign in.
    *Determinable* (AUTH-10); whether email is collected is A2a.
42. **T42 — No self-service reset or recovery path exists.** Given a signed-out account that lost its password,
    when every registration, sign-in, and account surface is inspected, no self-service reset or recovery route
    exists and no email is sent. *Determinable* for the absence (AUTH-10); disclosure is A9b.
43. **T43 — The WebSocket handshake presents the session cookie, not a ticket or URL value.** Given a signed-in
    client, when it opens the chat WebSocket, the session is authenticated from the HTTP session cookie, no ticket
    is issued or accepted, and no credential is in the URL. *Determinable* (WS-2, AUTH-5).
44. **T44 — An expired-only session's open WebSocket stops being honoured within 30 seconds.** Given an open
    connection whose session expires without revocation, when the injected clock passes the deadline and
    revalidation runs, no further event is delivered and the connection is closed or its later exchange refused.
    *Blocked by A23a* for close-versus-refuse; the floor is WS-8; revocation closure is T16.
45. **T45 — Rate limits count a trusted-proxy-established source.** Given configured limits and a configured
    trusted proxy, two clients behind it are counted separately; a forwarding header not attributable to a
    configured trusted proxy does not choose the source, and a client that changes it still reaches the limit.
    *Blocked by A8c* for headers, hop rule, and configuration; the property is AUTH-14.
46. **T46 — An audited action leaves a durable record, and a failed audit write fails the action.** Given an
    audited action, after a process restart the record is present through the approved audit path, names actor,
    affected account or resource, action, and time, and contains no password, hash, session value, or invitation
    code; given an audit store that rejects the write, the action fails, reports failure, and changes no state.
    *Blocked by A18* for storage, readers, and field set; durability and failed-write behaviour are AUD-3, AUD-4.
47. **T47 — An invitation is stored only as a digest.** Given an issued invitation, the stored value is not the
    code and, presented as a code, admits nothing, while the original code is accepted. *Determinable* (SRV-12);
    entropy floor, length, and digest algorithm are `01` Q7's; encoding is delegated (DOC-2).

## Acceptance criteria

- [ ] Registration without invitation works once setup completes, creates exactly one account and no membership,
  and is refused before setup; the first registrant is never promoted (T1, T4, T21, T27, T28).
- [ ] A duplicate username is refused with `UsernameAlreadyTaken` and creates no account, including under
  concurrency (T2, T3).
- [ ] Correct sign-in yields a session that authenticates later requests; a wrong password or unknown username
  yields none, and failure disclosure follows A5 (T6–T9).
- [ ] Sign-out makes the credential unusable and is idempotent (T10).
- [ ] Sessions end at AUTH-6's limits, with A25 and A26 applied once answered (T11).
- [ ] A revoked session stops authenticating within A21b's latency, and a revoked or ended session's WebSockets
  close under WS-8 while a lost resource authorization filters only that resource (WS-9) (T12, T16, T22, T30).
- [ ] Passwords meet AUTH-9, are never stored or returned in recoverable form, and no response or log contains a
  password or session credential (T5, T24, T34, T40).
- [ ] Session credentials meet AUTH-3 and AUTH-4, the cookie meets AUTH-7, and nothing session-related appears in
  a URL or log (AUTH-5) (T26, T32, T33, T34).
- [ ] The synchronizer-token CSRF defence works with the cookie `HttpOnly` (AUTH-8) (T17, T36).
- [ ] A session from one instance does not authenticate on another (T14).
- [ ] WebSocket handshakes meet WS-1 to WS-7, including origin-only-itself approval and wildcard rejection
  (T15, T29, T35, T37, T38, T43); an expired-only session stops being honoured within 30 seconds (T44).
- [ ] Setup creates a working instance administrator, ships no credential, and does not silently repeat; further
  appointment and removal follow ADM-8 and ADM-9 (T18–T20).
- [ ] No email verification and no self-service reset or recovery exist; an administrator can end a session but
  never set, reset, or recover a password (T30, T41, T42).
- [ ] A known-password change meets AUTH-11 and creates no reset or recovery path (T22).
- [ ] The three rate-limit domains are separate, operator-configurable, keyed on the AUTH-14 source, with safe
  defaults and no hard-coded threshold (T23, T39, T45).
- [ ] Every AUD-1 action writes a record meeting AUD-2 to AUD-4 (T30, T46).
- [ ] Invitation codes are stored only as digests (SRV-12) (T47).
- [ ] Every configurable value is read from configuration; the values "Configuration" lists as fixed are not
  configurable.
- [ ] A later SSO link is never made on a username match alone (AUTH-15; T31, deferred with SSO).

## Out of scope

- Username rules, display names, identifier format, account deletion (`01` Q2, Q3, Q4, Q15).
- Role catalogue, permission checks after authentication, and instance-administrator authority beyond bootstrap
  (area 3; `01` Q6, Q11).
- Real-time delivery semantics, event log, and ordering (area 4).
- API shapes, status codes, error payloads, and generated types (area 5).
- Packaging, configuration file format, setup command packaging, TLS termination, and log storage (area 6).
- GitLab OIDC implementation, discovery, claim mapping, and account linking.
- The invitation code's entropy, length, digest algorithm, delivery, revocation, and targeting (`01` Q7); this
  document covers only the acceptance rate-limit domain and the digest-storage test. Sign-in throttling is not an
  invitation-guessing defence.
- Federation identity mapping (area 8).

## Open questions

The prefix `A` distinguishes these from `01`'s `Q` numbers. Sub-IDs (A1a …) split compound questions; the parent
ID still refers to the whole.

Answered by ADR 0016: A16 (WS-2 — the handshake presents the session cookie, no ticket), A17 (AUTH-13 —
registration does not open before setup completes).

### Needs the user

- **A1b — Session cookie expiry attribute.** Persistent cookie with an expiry (matching the 30-day absolute limit,
  or refreshed with the idle window), or a browser-session cookie that ends when the browser closes, and how the browser copy is refreshed?
- **A1d — CSRF token mechanics.** How the synchronizer token is issued, whether it is bound to the session, when it
  rotates, its lifetime, and which requests require it (all state-changing methods, or a listed set)?
- **A2a — Email collection.** Does registration collect an email address at all (optional, required, or never)?
- **A2b — Registration verification.** Is any verification other than email (operator approval, a token) required
  before a new account can sign in, or none?
- **A2c — Registration closure.** Should a later release let an operator close open registration? (Not first
  release; new policy.)
- **A3 — Registration inputs.** Is a display name supplied at registration, defaulted, or absent (`01` Q3), and
  does the client send anything beyond username and password?
- **A4 — Sign-in on registration.** Does a successful registration sign the account in, or must it sign in
  separately?
- **A5 — Sign-in failure disclosure.** One generic failure for unknown username and wrong password (P8), or may
  they be distinguished?
- **A6a — Concurrent sessions.** May one account hold several sessions at once, and if so with what limit?
- **A6b — Session listing.** May an account list and end its own other sessions?
- **A6c — Sign-out scope.** Does sign-out end only the current session or all of the account's sessions?
- **A7a — Password length counting.** Do the 12–128 bounds count Unicode code points, bytes, or graphemes, and is
  any Unicode normalisation applied before hashing?
- **A7b — Password composition and breach checks.** Any composition rule, common-password list, or breached-password
  check beyond the length bounds?
- **A7c — Argon2id parameters.** Memory, iterations, and parallelism, and whether hashes are upgraded
  (rehash-on-sign-in) when parameters change?
- **A7d — Password policy enforcement points and wording.** Is the policy enforced at registration and
  known-password change only, or also checked at sign-in, and what does a refusal tell the user?
- **A8b — Rate-limit keying.** Key each domain by the established client source only, by account, or both?
- **A8c — Trusted-proxy configuration and hop rule.** How trusted proxies are named, how many hops are trusted and
  how the chain is walked, which forwarding header or headers are honoured, and what happens when the chain is
  ambiguous or a header is missing? (Not delegated, DOC-2.)
- **A8d — Absent trusted-proxy configuration.** With no trusted proxy configured: refuse rate-limited requests,
  fall back to the socket address, or fail to start?
- **A8e — Rate-limit enforcement location and windows.** Does the proxy or the application enforce each limit, and
  are windows fixed or sliding and of what length?
- **A8f — Supplementary abuse controls.** Is lockout, CAPTCHA, proof-of-work, or credential-stuffing detection
  added beyond the confirmed limits (subject to P34)?
- **A9a — Non-self-service recovery.** Does any operator-assisted or other non-self-service recovery exist? Options:
  none; operator-assisted reset (needs a new approved authority and an out-of-band identity check, a standing
  impersonation power); one-time recovery codes issued at registration; email reset (needs an approved address
  channel).
- **A9b — Disclosure of no recovery.** How and where is the absence of password recovery disclosed to users?
- **A10a — Setup command shape.** The setup command's name, flags, and prompts, and how it is packaged and invoked
  (administrator lifecycle; not delegated).
- **A10b — Setup credential input.** How the operator supplies or sets the bootstrap administrator's password
  (prompt, file, environment, generated one-time value)?
- **A10c — Setup re-run and interruption.** Is a re-run after completion refused, a no-op, or an explicit
  logged action; what happens after an interrupted run; and what if the bootstrap credential is lost (meets A9a)?
- **A10d — Instance-administrator appointment and removal command.** Its shape, flags, prompts, and how it
  identifies the target account (`01` Q6).
- **A10e — Removal effect on sessions.** Does removing instance-administrator authority end the account's sessions?
- **A11 — Session error disclosure.** Are "no session", "expired session", and "revoked session" distinguishable to
  the client, or one unauthenticated outcome?
- **A12 — Credential model.** May an account hold zero local credentials, or several, and how would a later
  external identity link without changing the account's identity? (P25, T25.)
- **A13 — Multi-factor authentication.** Is a second factor in the first release at all?
- **A15a — Known-password change confirmation.** Must the current password be re-entered, or the account
  re-authenticated, before the change?
- **A15b — Known-password change concurrency.** How are concurrent changes, or a change racing a sign-in on another
  session, handled?
- **A15c — Idle reset on password change.** Does the changing session's idle window reset (see A26)?
- **A15d — Known-password change audit.** Is an account's own password change audited, and with which fields?
- **A15e — Known-password change placement.** Where in the user interface the change is offered?
- **A18a — Audit event set.** Which events beyond AUD-1 are audited (for example the account's own password change,
  instance-administrator appointment and removal)?
- **A18c — Audit retention.** How long audit records are kept, and how they are disposed of? (Not delegated.)
- **A18d — Audit readers.** Who may read audit records, and through what interface? (Not delegated.)
- **A18e — Audit field set and refused attempts.** The full field set beyond AUD-2, and whether refused or failed
  attempts are also recorded?
- **A19a — Administrator session-ending scope.** May an instance administrator end one session, all of an
  account's sessions, or both?
- **A19b — Administrator session-ending interface.** The interface and confirmation step for ending a session
  (administrator lifecycle).
- **A19c — Ending another administrator's session.** May an instance administrator end another instance
  administrator's session?
- **A20b — Session credential digest.** The digest algorithm, comparison rule, and at-rest encoding for the stored
  session digest?
- **A21b — HTTP revocation latency.** How soon after revocation must an HTTP request presenting the session be
  refused (immediately, or within a stated bound)?
- **A22a — Permitted origin schemes and ports.** Which schemes and ports may an approved-origin entry use (for
  example `https` only, or `http` for loopback development)?
- **A22b — Origin normalisation and comparison.** How entries and the presented `Origin` are normalised and compared
  (case, default ports, trailing forms), and what counts as malformed?
- **A22c — Invalid origin configuration.** Does invalid approved-origin configuration stop the process at startup,
  or only refuse handshakes?
- **A23a — Expired-only session connection.** When a session reaches its absolute or idle deadline without
  revocation, is its WebSocket closed or is its next exchange refused, and is a receive-only connection treated the
  same?
- **A24 — SSO proof of control.** Which method proves control of an existing account before linking a GitLab
  identity, and what happens when a match lacks proof: refuse the sign-in, create a separate account, or report a
  collision?
- **A25 — Session expiry boundary.** Is a request exactly at the 30-day absolute deadline, or exactly 7 days after
  last authenticated use, accepted or refused?
- **A26 — Idle-reset events.** Which interactions count as authenticated use for the 7-day idle window: any
  authenticated HTTP request, only state-changing requests, a WebSocket handshake, event delivery, or the 30-second
  revalidation?

### Delegated to the implementer (DOC-2)

- **A8a — Default rate-limit thresholds.** Safe defaults for registration, sign-in, and invitation acceptance,
  operator-overridable (AUTH-14).
- Invitation code encoding (SRV-12), within `01` Q7's entropy floor and digest once set.

### Delegated by ADR 0017

Delegated under DOC-2 (ADR 0017). Each choice must meet the constraint stated with it and is recorded with the
implementation's pinned dependencies.

- **A1a — Session cookie name suffix.** The literal name after `__Host-`, within AUTH-7.
- **A1c — CSRF token name and carrier.** The token's field or header name and how the page reads it, within AUTH-8.
- **A1e — CSRF refusal identifier.** The error identifier and representation for a missing or invalid token.
- **A7e — Password hash storage format.** The encoded form of the Argon2id hash (for example the PHC string), within
  AUTH-9 and A7c's parameters.
- **A8g — Rate-limit configuration keys, accepted ranges, and refusal response.** Key names, permitted value ranges,
  and the refusal's error identifier and retry hint, within AUTH-14 and area 6's naming rules.
- **A14 — Session record reads and cleanup.** A PostgreSQL read per request, an in-process cache reconstructed from
  PostgreSQL, or both, and how expired or revoked rows are removed; memory is never the only copy (P18).
- **A15f — Known-password change operation shape.** The HTTP operation, request fields, validation error
  identifiers, and responses (with area 5), within AUTH-9 and AUTH-11.
- **A19d — Administrator session-ending refusal reporting.** The error identifier and representation for a refused
  session-ending request.
- **A20a — Session credential length and encoding.** Length, encoding, and any embedded lookup prefix, within
  AUTH-4's ≥128-bit floor.
- **A21a — Revocation mechanism.** Delete the row or mark it revoked, and how cleanup interacts, within AUTH-2.
- **A22d — Origin configuration keys and malformed-origin reporting.** Key names (area 6) and how a refused
  malformed origin is reported, within WS-3 to WS-6.
- **A23b — Revocation closure mechanism.** How the revocation reaches a live connection and which component closes
  it, within WS-8 and ARCH-2, and how the 30-second revalidation is enforced.
- **A23c — Close code and reason.** The WebSocket close code and any reason text for a revoked session, and how a
  client tells an intentional closure from a network failure.
- **A23d — Keepalive and subscription re-check.** Keepalive behaviour and whether revalidation also re-checks
  subscriptions, given that RT-5 authorizes every event.
- **A18f — Audit atomic mechanism.** One transaction, a coordinated write, or another ordering that satisfies AUD-4.

## Dev plan

Stages are provisional and gated by the open questions they touch (including `01` Q2 for username rules); area 2
cannot become `active` until every question is answered, and implementation starts only when the user asks. No
amendments to earlier specs are required.

1. Deployment setup: the operator-run command (AUTH-13) completing before registration, creating the first
   administrator, logging the action, shipping no credential, and refusing a silent rerun (P28–P32; A10).
2. Account and credential storage: setup-gated registration, atomic account and credential creation, uniqueness at
   commit, Argon2id with 12–128 characters (A7), no email verification, no membership, no session material in the
   response (P1–P6; A2–A4).
3. Sign-in and session issuance: credential verification, one server-side session per sign-in, a CSPRNG credential
   (AUTH-4) in the AUTH-7 cookie (name and expiry A1), digest storage (A20), instance and account scope, and the
   failure disclosure A5 settles (P7–P11, P17).
4. Session lifetime, sign-out, and revocation over HTTP: injected-clock AUTH-6 limits with A25 and A26, rotation on
   authentication, the synchronizer token (A1), and revocation effective at A21's latency (P13–P15, P19–P21).
5. WebSocket authentication with area 4: WS-1 to WS-7 handshake and origin checks (A22), WS-8 revalidation and
   immediate closure on revocation (A23). No path may leave a receive-only connection honouring a dead session.
6. Rate limits and records: separate counters for the three domains on the AUTH-14 source (A8), secret-free
   authentication event logs (P33–P37), and the AUD-2 to AUD-4 record rule where the audited actions live, after
   A18.
7. Known-password change: the AUTH-11 operation with the confirmation, validation, errors, and audit A15 settles;
   no reset or recovery path.
8. Non-self-service account recovery: only if A9a approves one, audited under AUD-1. No administrator credential
   reset exists (AUTH-12).
9. OIDC-compatibility guard: verify P25 and P26 and that nothing links on a username match alone (A24). No OIDC
   endpoint, configuration key, or dependency is added.
