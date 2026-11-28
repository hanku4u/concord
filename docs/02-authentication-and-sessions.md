---
status: proposed
description: Specifies first-release registration, local sign-in and sign-out, server-side cookie sessions with revoked-session WebSocket closure, signed-in known-password change, first instance-administrator bootstrap, abuse prevention with trusted-proxy rate-limit sources, the absence of self-service recovery, digest-stored invitation codes, and the durable audit rule for administrator credential, session, content-access, and recovery actions, and records the mechanics the accepted ADRs leave open.
---

# 02 Authentication and sessions

## Purpose

This document covers area 2 of the planned specification set, "Authentication and identity". It defines what
Concord's first release must do for open registration, local username-and-password sign-in, sign-out, the
lifecycle of an authenticated session over HTTP and the WebSocket handshake, signed-in known-password change,
the deployment-setup step that creates the first instance administrator, abuse prevention, the absence of
self-service recovery, and the audit of administrator actions on credentials, sessions, and the content-access
and recovery powers ADR 0011 adds. It builds on ADR 0001 (architecture), ADR 0002 (domain decisions), ADR 0003
(authentication security), ADR 0004 (session credential, origin, and cookie hardening), ADR 0005 (credential
transport, origin strictness, and CSRF), ADR 0006 (handshake-time authentication and explicit subdomain
approval), ADR 0010 (the deletion-ledger exception), ADR 0011 (invitation secrecy, administrator-access
accountability, and safe Markdown), ADR 0012 (first-release defaults for sessions, server authority, messaging,
the API contract, and extensibility), ADR 0013 (signed-in known-password change and administrator private-channel
access), ADR 0014 (revoked-session connection closure, trusted-proxy rate-limit sources, durable audit,
digest-stored invitation codes, and the independently protected deletion ledger), and `01-product-domain.md`,
and contradicts none of them.

It authorizes no implementation. ADR 0012 fixes the session lifetime, the cookie's attributes, the CSRF
defence's kind, Argon2id hashing with 12–128 character passwords, the absence of email verification and
self-service recovery, the operator-run CLI that creates the first instance administrator, the session cookie as
the WebSocket handshake's presentation, and at least 30-second revalidation; ADR 0013 fixes that a signed-in
account may change a password it knows; ADR 0014 fixes that a revoked or ended session's WebSocket connection is
closed without waiting for revalidation, that a rate limit counts a source established through the deployment's
trusted proxy chain, that audited actions produce durable records, and that invitation codes are high-entropy and
stored only as a digest. ADR 0015 fixes that a known-password change revokes every other session while keeping the
current one, that instance administrators are appointed and removed by an operator command, that an instance
administrator may end a session but never reset a password, that an audit record is written with its action and
the action fails if it cannot be written, and that invitation encoding and safe default thresholds are the
implementer's choice. What remains blocking is the CSRF token's mechanics, the credential's length, encoding,
and digest, the revocation mechanism, the Argon2id parameters and password-counting rule, the setup and
instance-administrator command shapes, origin configuration, an expired-only session's connection treatment and
the revocation close reporting, trusted-proxy configuration and header rule, rate-limit configuration, the
known-password change operation's mechanics, and the audit field set, storage, retention, and readers, so the
open questions here block implementation rather than decorate it.

### How statements are classified

Every statement below is one of three things, and the kind is marked:

- **Confirmed** — a requirement the user has approved, recorded in ADR 0001, ADR 0002, ADR 0003, ADR 0004,
  ADR 0005, ADR 0006, ADR 0011, ADR 0012, ADR 0013, ADR 0014, ADR 0015, or `01-product-domain.md`. Quoted or closely
  paraphrased, with the source.
- **Proposed** — this document's proposal for behaviour that follows from the confirmed requirements but that
  the user has not approved individually. Marked `P<n>`. The user may accept, replace, or reject each; an
  implementation must not treat a proposal as settled policy.
- **Open** — deliberately not decided. Marked `A<n>` and repeated in "Open questions". Only the user answers
  these.

Where a proposal depends on an open answer, the dependency is named. Nothing here may be read as choosing an
answer to an open question.

## Confirmed requirements

- Anyone who can reach a deployment may register once deployment setup has completed; registration creates an
  account and needs no invitation. Registration never grants server membership (`01-product-domain.md`,
  "Confirmed decisions"; ADR 0001, ADR 0003).
- The first release authenticates with a local username and password. GitLab SSO is deferred, not rejected;
  local sign-in and SSO are both intended to be available eventually (ADR 0001).
- A username is unique within an instance and is the account's sign-in handle. A display name need not be
  unique (`01-product-domain.md`; ADR 0002).
- Identities are instance-aware: every account is identified together with its instance, so a later federation
  layer can distinguish local from remote entities without remodelling (ADR 0001). The identifier format is
  open (`01-product-domain.md` Q4).
- An instance may have multiple instance administrators. The first is created during deployment setup by an
  operator-run command-line action, and further appointments and removals are operator-run command-line actions,
  not in-product operations (ADR 0002, ADR 0012, ADR 0015). The command's shape, flags, prompts, credential
  input, re-run behaviour, and account identification are open (`01-product-domain.md` Q6; A10).
- PostgreSQL is the source of truth for all durable state, with one approved exception: the deletion ledger
  lives in a protected store outside the database being restored and is not reconstructible from it (ADR 0010).
  Any other state kept elsewhere must be reconstructible from PostgreSQL. The first release runs one backend
  process, so in-process state need not be shared (ADR 0001; ADR 0010).
- HTTP carries request/response operations and WebSockets carry real-time chat, served by the same backend
  process (ADR 0001).
- Username normalization, constraints, case sensitivity, and mutability are open (`01-product-domain.md` Q2).
  Display-name requirements are open (Q3). Account deactivation and deletion are open (Q15).

### Authentication security (ADR 0003, ADR 0004, ADR 0005, ADR 0006, ADR 0011, ADR 0012, ADR 0013, ADR 0014)

- Sessions are server-side and revocable. A successful sign-in creates a session, and the client holds its
  credential in a browser cookie. The database stores only a digest of the credential, never the credential
  itself; a database reader therefore cannot present a stored value to authenticate as the account (ADR 0003).
  A session has a 30-day absolute lifetime from creation and a 7-day idle timeout from its last authenticated
  use; authenticated use resets only the idle window, and no lifetime slides past the absolute deadline
  (ADR 0012). The digest and revocation mechanics are A20–A21.
- The session cookie is host-only and uses the `__Host-` name prefix with `Secure`, `HttpOnly`, `SameSite=Lax`,
  `Path=/`, and no `Domain` attribute (ADR 0004, ADR 0012). The literal name after the prefix, the expiry
  attribute, and how the browser copy is refreshed are open (A1).
- A session credential is generated from a cryptographically secure random number generator with at least 128
  bits of entropy, and is independent of the account, the instance, the time, and every other predictable
  input. It is never stored verbatim and never logged (ADR 0004). Its length, encoding, and any lookup prefix
  are open (A20).
- The CSRF defence is a synchronizer token issued to the page by the server and validated server-side on a
  state-changing request; the token is not the session cookie, and JavaScript never reads the `HttpOnly` cookie
  to obtain it (ADR 0005, ADR 0012). `HttpOnly` is never dropped, relaxed, or duplicated by a script-readable
  copy of the session credential, and `SameSite=Lax` supports the defence without replacing it (ADR 0005,
  ADR 0012). The token's name, carrier, issuance, binding, rotation, lifetime, protected requests, and refusal
  are open (A1).
- Neither the session credential nor any credential or ticket the WebSocket handshake presents appears in a
  URL, query string, fragment, or any other referrer-leaking location. The handshake presents the session with
  the same session cookie the HTTP API uses; no separate handshake ticket is introduced in the first release,
  and nothing is logged (ADR 0005, ADR 0012).
- A session is bound to one instance and one account, and session state lives in PostgreSQL or is
  reconstructible from it.
- A WebSocket handshake authenticates the session: the session cookie is presented in the handshake request and
  validated before the connection is upgraded. A handshake that presents no credential, or an invalid, expired,
  or revoked one, is refused before the upgrade, and a message sent after the handshake is never an
  authentication step (ADR 0006, ADR 0012).
- An authenticated WebSocket handshake checks the request's origin against the instance's approved origins and
  is refused when the origin is not approved, even with a valid session. The approved origins come only from
  trusted, operator-controlled configuration or a trusted configured base URL, never from the request's
  `Origin`, `Host`, `X-Forwarded-Host`, `Referer`, or any other request-supplied value; when that configuration
  is missing, empty, or unusable, handshakes are refused (ADR 0004). Each approved origin is listed explicitly
  with its scheme, host, and port; wildcard entries, including subdomain patterns, are not accepted, and each
  entry approves exactly the origin it names, so a subdomain is approved only by its own entry and never by its
  parent's (ADR 0005, ADR 0006). A handshake whose `Origin` is absent, empty, the literal `null`, or not a
  single well-formed origin is refused even when the configuration is valid (ADR 0005). An open connection's
  session is revalidated against current session state at least once every 30 seconds, beside the delivery-time
  authorization area 4 records (ADR 0012). When the session is revoked or ends, every WebSocket connection
  authenticated by it is closed without waiting for that revalidation (ADR 0014); a lost resource authorization
  is a different event and stops delivery for that resource while the connection and unrelated streams continue
  (ADR 0010). An expired-only session's connection, how a closure reaches a live connection, the close code and
  reporting, receive-only treatment of an expired-only session, keepalive, and subscription re-checking are open
  (ADR 0012; A23).
- Passwords are hashed with Argon2id, and an accepted password is 12 to 128 characters; whether the count is by
  code point, byte, or grapheme, any Unicode normalisation, the Argon2id parameters, and the stored hash format
  are open (ADR 0012; A7). The first release has no email verification step and no self-service password reset
  or self-service recovery flow; whether an email address is collected at all, and how the absence of recovery
  is disclosed, are open (ADR 0012; A2, A3). A signed-in account may change a password it knows; this is a
  credential change, not recovery. On success every other session of the account is revoked while the session
  performing the change stays valid, and each revoked session's open WebSocket connection is closed without
  waiting for revalidation (ADR 0013; ADR 0014; ADR 0015). The operation, confirmation or re-authentication,
  audit, validation, errors, concurrent-session handling, and idle-window reset are open (A15).
- Deployment setup is an explicit operator action and completes before public registration opens. It is an
  operator-run command-line action that creates the first instance administrator. Registration is refused until
  setup completes and stays open without an invitation afterwards. Setup grants instance-administrator
  authority only to the account the operator creates; registration never grants it, and the first registrant is
  never promoted (ADR 0003, ADR 0012). Further appointment to and removal from instance-administrator authority
  are operator-run command-line actions, with removal refused where it would leave a server without a member
  administrator (ADR 0015). The command's name, flags, prompts, credential input, packaging, re-run and
  interrupted-run behaviour, account identification, and whether removal ends sessions are open (A10; A19). An
  operator closure of registration would be a new policy requiring explicit approval (A2), not part of the
  confirmed rule.
- Registration and sign-in are rate limited in the first release, the operator can configure both limits, and
  they are separate throttling domains. The source a limit is keyed on is established from the request as it
  arrived through the deployment's configured trusted proxy chain: a forwarding header is honoured only when it
  arrives from a configured trusted proxy, so an untrusted request cannot choose the counted source (ADR 0014).
  The implementer chooses safe default thresholds, which the operator can override (ADR 0015). Windows, keying
  beyond the client source, header names, the trusted-hop rule, configuration keys, what an absent
  configuration does, enforcement location, and the refusal response are open (A8).
- Invitation acceptance attempts are rate limited in the first release, the operator can configure that limit,
  and it is a throttling domain separate from registration and sign-in (ADR 0011). Acceptance counts the same
  trusted-proxy-established client source as the other two domains (ADR 0014). The implementer chooses safe
  default thresholds, which the operator can override (ADR 0015); windows, keying beyond the client source, the
  trusted-proxy settings, configuration keys, and the refusal response are open (A8; `01-product-domain.md` Q7).
  An invitation code is generated at high entropy from a cryptographically secure random source and stored only
  as a digest, never verbatim, so the stored form cannot be presented as an invitation (ADR 0011, ADR 0014).
  Its exact encoding is the implementer's choice (ADR 0015); the numerical entropy floor, length, digest
  algorithm, salting or peppering, lookup form, delivery, link mechanism, revocation, targeting, and reissue
  remain `01` Q7's; this document fixes only the separate acceptance limit domain and the confirmed
  generation-and-storage properties.
- A later GitLab SSO sign-in never links to an existing account on a matching GitLab username alone. Linking
  requires proof that the requester controls the account, by a method still open (A24).
- An administrator action concerning an account's credential or session is audited with the actor, the
  affected account, the action, and the time, and never with passwords, hashes, session credentials, or
  digests. Each audited action produces a durable record that survives a process restart and is not held only in
  memory, dropped as a best-effort log line, or emitted only to a stream an operator may not have collected
  (ADR 0014). The record is written as part of the audited action, and the action fails if the record cannot be
  written, so a completed audited action always has its record (ADR 0015). An instance administrator may end an
  account's session but may never set, reset, or recover its password (ADR 0015; A19). The wider audit
  event set, storage, retention, readers, the full field set, and whether refused attempts are recorded remain
  open (A18). Whether an account's own known-password change is audited is open
  (ADR 0013; A15).

## Scope

In scope: registration of a local account, credential storage at rest, local sign-in and sign-out, the
lifecycle of an authenticated session, signed-in known-password change, the deployment-setup creation of the
first instance administrator, the authentication half of abuse prevention including the trusted-proxy source a
limit counts, the absence of self-service recovery, the durable audit rule for administrator credential,
session, content-access, and recovery actions, and the constraints that keep a later GitLab OIDC integration
from forcing an identity remodel.

Open in this document rather than out of scope: the CSRF token's mechanics, the literal cookie name and expiry
(A1), the credential's length and digest (A20), revocation mechanics (A21), the Argon2id parameters and
password-counting rule (A7), the setup command's shape (A10), origin configuration (A22), an expired-only
session's connection treatment and the revocation close reporting (A23), the expiry boundary and idle-reset events
(A25–A26), trusted-proxy and rate-limit settings (A8), the known-password change operation's mechanics
(A15), non-self-service recovery if any (A9), and every other item under "Open questions".

Out of scope: the role catalogue and post-authentication authorization (area 3); real-time delivery semantics
(area 4); API shapes and generated types (area 5); packaging, configuration file format, and deployment topology
(area 6); the identifier format (Q4); account deletion (Q15); and GitLab OIDC itself.

## Terms

- **Visitor** — a client that holds no valid session.
- **Credential** — the secret material that proves an account's identity to this instance: in the first
  release, a password. Whether an account may hold zero or several credentials is A12.
- **Session** — the server-recognized authenticated state created by a successful sign-in and ended by
  sign-out, expiry, or revocation.
- **Session credential** — the opaque value the client holds in a browser cookie to prove it holds a session.
  It is generated from a CSPRNG with at least 128 bits of entropy (ADR 0004); its length and encoding are A20.
  The cookie is host-only, uses the `__Host-` prefix with `Secure`, `HttpOnly`, `SameSite=Lax`, `Path=/`, and no
  `Domain` (ADR 0004, ADR 0012); the literal name and expiry are A1. Neither the credential nor any handshake
  ticket appears in a URL or a log (ADR 0005).
- **Deployment setup** — the explicit operator-run command-line action, performed once per instance before
  public registration opens, that creates the first instance administrator (ADR 0012; A10; the command's shape
  belongs to area 6).
- **Bootstrap administrator** — the instance administrator that deployment setup establishes.

## Registration

### Confirmed behaviour

Registration accepts a username and a password, creates exactly one account on the instance, and requires no
invitation. It creates no server membership and no invitation. A registration using a username already held on
the instance fails with `UsernameAlreadyTaken` and creates no account (`01-product-domain.md`, journey 1 and
T1). Registration is refused until deployment setup has completed, and stays open without an invitation once
it has. Neither setup nor registration grants instance-administrator authority to an arbitrary registrant, and
the first account to register is never promoted (ADR 0003).

### Proposed behaviour

- **P1 — Registration is atomic.** Either the account and its credential are both committed, or neither is. A
  failure at any step leaves no half-created account behind.
- **P2 — Credentials are never stored or returned in recoverable form.** The password is hashed with Argon2id
  through a maintained password-hashing library and verified with that library's verification function
  (ADR 0012). The plaintext never reaches the database, logs, error payloads, or responses. The Argon2id
  parameters, salt generation, output encoding, stored hash format, and rehash-on-sign-in policy are A7's.
- **P3 — Duplicate usernames are refused at commit, not only by a prior check.** Concurrent registrations for
  the same username yield at most one account, and the loser receives `UsernameAlreadyTaken`. The comparison
  rule is whatever Q2 settles, including case sensitivity; until then the implementation must not assume
  case-folding.
- **P4 — A registration response carries no session material** while A4 is unanswered. `01-product-domain.md`
  journey 1 describes registering and then signing in as distinct steps; auto-sign-in would need the user's
  explicit approval.
- **P5 — A registration response never echoes the password** or any hash, salt, or internal identifier the
  client does not need.
- **P6 — Registration opens as soon as setup completes and stays open.** An operator closure is not part of the
  first release; it would be a new policy requiring explicit user approval (A2).

### Open questions

- **A2 — Registration conditions.** ADR 0003 and ADR 0012 confirm setup-gating, open registration afterwards,
  and no email verification step. Still open: whether registration collects an email address at all, whether any
  other verification (an operator approval or token) is required before signing in, and whether the user wants
  an operator closure in a later release. Any addition would be a new policy requiring explicit approval; it
  cannot be added as a default, and it does not change the confirmed rule that registration is open once setup
  completes.
- **A3 — Registration inputs.** Is a display name supplied, defaulted, or absent (Q3)? Is an email address
  collected? What does the client send beyond username and password?
- **A4 — Sign-in on registration.** Does a successful registration immediately sign the account in, or must it
  sign in separately? P4 and the tests follow the answer.
- **A7 — Password hashing and the remaining policy.** Argon2id and the accepted 12–128 character range are
  confirmed (ADR 0012); open are whether the count is by code point, byte, or grapheme, any Unicode
  normalisation, composition rules, breach or common-password checks, the Argon2id parameters (memory,
  iterations, parallelism, salt generation, output encoding), the stored hash format, rehash-on-sign-in, the
  error wording, and whether the policy applies at registration, at sign-in, or both.

Username rules themselves (Q2) remain open in `01-product-domain.md`; this document references them and neither
restates nor narrows them.

## Local sign-in

### Confirmed behaviour

Sign-in authenticates a local account with its username and password (ADR 0001). A successful sign-in yields a
session whose credential is held in a browser cookie, usable for subsequent HTTP requests and for the WebSocket
handshake (ADR 0003).

### Proposed behaviour

- **P7 — A failed sign-in creates or upgrades nothing.** No partial authentication state survives a failed
  attempt.
- **P8 — Sign-in does not disclose whether a username exists.** An unknown username and a wrong password
  produce the same error and, as far as the implementation reasonably can, the same observable timing. Error
  payloads carry no distinction; A5 decides the final sign-in disclosure rule.
- **P9 — Sign-in matches the username using the rule Q2 settles.** Until Q2 is answered, matching is on the
  exact stored value with no trimming or case-folding, and that provisional choice is recorded in the
  implementation notes.
- **P10 — Session issuance does not depend on the credential type.** Sign-in verifies *a* credential for the
  account and issues the session the same way whatever verified it, so a later OIDC flow reuses session
  issuance instead of replacing it. This constrains A12; it decides nothing about OIDC.
- **P11 — A successful sign-in creates exactly one new session** (A6 decides how many may exist at once) and
  returns or sets only the session credential. It never returns the password or hash.
- **P12 — No multi-factor authentication is specified by this document.** If the user wants one in the first
  release, it needs its own specification before implementation (A13). Nothing here designs or forecloses it.

### Open questions

- **A5 — Failure disclosure.** Does the user want P8's generic failure, or is distinguishing "no such user"
  from "wrong password" acceptable? If P8 is rejected, the error wording and client behaviour must be
  specified.
- **A6 — Concurrent sessions.** May one account hold several sessions at once (several browsers, devices)? Is
  there a limit? May the account list and end them? Does sign-out end only the current session or all of them?
- **A11 — Session error disclosure.** Are "no session", "expired session", and "revoked session"
  distinguishable to the client? A client may need to know that re-authentication, not retry, is required;
  P8's reasoning argues for one unauthenticated outcome.
- **A13 — Multi-factor authentication.** Is a second factor in the first release at all?

## Sign-out

### Proposed behaviour

- **P13 — Sign-out ends the session used for the request.** Afterwards that session credential authenticates
  nothing: an HTTP request bearing it is treated as unauthenticated, and every open WebSocket authenticated by
  it is closed without waiting for the next revalidation, whether that connection is sending or only receiving
  (ADR 0014). Already-delivered content is not retracted. A lost resource authorization is not this event: it
  stops delivery for that resource while the connection and unrelated streams continue (ADR 0010). The delivery
  detail belongs to area 4; "revoked means no longer usable" belongs here.
- **P14 — Sign-out is idempotent and harmless when repeated.** Signing out with an already-ended session leaves
  the client signed out rather than returning an error that reveals whether the credential was real.
- **P15 — Whether sign-out ends the account's other sessions is A6,** and the client must not assume either way
  before it is answered.

## Sessions

A session is how a signed-in client is recognized on later requests. ADR 0003 fixes its form: a server-side,
revocable record whose opaque credential the browser holds in a cookie, with only a digest stored. ADR 0004
fixes the credential's source and entropy floor. ADR 0005 keeps the credential out of URLs, refuses handshakes
without a usable origin, forbids wildcard origins, and requires a CSRF defence that works alongside `HttpOnly`.
ADR 0006 authenticates the session during the handshake and approves each origin only for itself. ADR 0012 fixes
the 30-day absolute and 7-day idle lifetime, the host-only `__Host-` cookie with `SameSite=Lax`, the
synchronizer-token CSRF defence, the session cookie as the handshake's presentation with no ticket, and
at least 30-second revalidation. ADR 0014 keeps two events apart: a revoked or ended session's connections are
closed without waiting for revalidation, while a lost resource authorization filters only that resource and
leaves the connection and unrelated streams running. The remaining details below are open.

### Confirmed behaviour

- A successful sign-in creates a session; the client holds its credential in a browser cookie (ADR 0003).
- The session is a server-side record that can be revoked. Revocation, expiry, or sign-out ends it, and the
  credential authenticates nothing afterwards, on HTTP or on an authenticated WebSocket (ADR 0003).
- The session has a 30-day absolute lifetime from creation and a 7-day idle timeout from its last authenticated
  use. The two limits are independent and the session ends at whichever is reached first; authenticated use
  resets only the idle window, and no sliding lifetime extends a session past 30 days from creation (ADR 0012).
  Which uses count as authenticated use for the idle window, and whether an instant exactly at either deadline
  accepts or refuses, are open (A25–A26).
- The database stores only a digest of the credential, never the credential. A reader of the database cannot
  present a stored value to authenticate as the account (ADR 0003).
- A session credential is generated by a cryptographically secure random number generator with at least 128
  bits of entropy, independent of the account, the instance, the time, and every other predictable input, and
  is never logged or stored verbatim (ADR 0004).
- Every response that sets the session cookie sets `Secure` and `HttpOnly`; neither is optional (ADR 0004). The
  cookie is host-only, uses the `__Host-` prefix with `SameSite=Lax`, `Path=/`, and no `Domain` (ADR 0012).
- Neither the session credential nor any handshake ticket appears in a URL, query string, fragment, or other
  referrer-leaking location, and neither is logged (ADR 0005). The WebSocket handshake presents the session
  with the same cookie and introduces no separate handshake ticket (ADR 0012).
- The CSRF defence is a synchronizer token issued to the page by the server and validated server-side; the
  token is not the session cookie, JavaScript never reads the `HttpOnly` cookie to obtain it, and `HttpOnly` is
  never relaxed or duplicated by a script-readable copy (ADR 0005, ADR 0012). `SameSite=Lax` supports the
  defence and does not replace it (ADR 0012).
- A session is bound to one instance and one account, and session state is held in PostgreSQL or is
  reconstructible from it (ADR 0003; ADR 0001).
- A WebSocket handshake authenticates the session before the connection is upgraded: the session cookie is
  presented in the handshake request and validated there, and a handshake with no credential, or an invalid,
  expired, or revoked one, is refused. A message sent after the handshake is never an authentication step
  (ADR 0006, ADR 0012).
- An authenticated WebSocket handshake checks the request's origin against approved origins taken only from
  trusted operator-controlled configuration or a trusted configured base URL, never from the request, and
  refuses handshakes when that configuration is missing, empty, or unusable (ADR 0004). Each approved origin is
  listed explicitly with its scheme, host, and port; wildcards and subdomain patterns are not accepted, and each
  entry approves exactly the origin it names, so a subdomain needs its own entry and is never approved by its
  parent's (ADR 0005, ADR 0006). A handshake whose `Origin` is absent, empty, `null`, or not a single well-formed
  origin is refused even when the configuration is valid (ADR 0005). An open connection's session is
  revalidated against current session state at least once every 30 seconds, beside the delivery-time
  authorization area 4 records; whether an expired-only session closes the connection or has its next exchange
  refused, how a revocation reaches the live connection, the close code and reporting, receive-only treatment of
  an expired-only session, keepalive, and subscription re-checking are open (ADR 0012, ADR 0014; A23).
- When a session is revoked or ended, every open WebSocket connection authenticated by it is closed without
  waiting for the 30-second revalidation, a delivery attempt, or a client message; the revalidation stays in
  force as the safety net for a revocation that path misses (ADR 0014). A session ended by an instance
  administrator takes the same path; ADR 0015 fixes the authority, and A19 covers the operation's details.
  Already-delivered content is
  not retracted (ADR 0010). A lost resource authorization is a different event: it stops delivery for that
  resource's events while the connection stays open and unrelated streams, including direct messages, continue
  (ADR 0010; area 4). An expired-only session is a separate case (A23).

### Proposed properties

*P16 was retired by ADR 0004, which confirmed the CSPRNG source and the ≥128-bit entropy floor; its content is
now in "Confirmed behaviour". The remaining numbers are unchanged.*

- **P17 — A session record carries its instance and account, and every lookup filters on both.** That is how
  the confirmed binding is enforced rather than assumed; a session from another instance resolves to nothing.
- **P18 — In-process session state is a cache reconstructed from PostgreSQL, never the only copy.** A restart
  must neither invalidate a valid, unexpired, unrevoked session nor resurrect a revoked one; the authoritative
  record stays in PostgreSQL and is reloaded from it.
- **P19 — Expiry is evaluated server-side against an injected clock,** so tests move time without sleeping and
  no client-supplied time is trusted.
- **P20 — Session credentials do not survive an authentication change.** If the implementation issues any
  credential to a visitor before sign-in, that value must not authenticate afterwards; sign-in issues a fresh
  value (session-fixation defence). A known-password change follows P23's session rule.
- **P21 — State-changing requests carry the synchronizer token A1's mechanics define, and it works without
  JavaScript reading the `HttpOnly` session cookie.** `HttpOnly` is never relaxed or duplicated for it, and
  `SameSite=Lax` alone is not a substitute for the token (ADR 0005, ADR 0012). Safe read requests do not require
  a token.
- **P22 — Session material never appears in URLs,** query strings, fragments, or other referrer-leaking
  locations, and is never logged. On HTTP requests the cookie is its only carrier; the WebSocket handshake
  presents the same cookie, with no separate ticket (ADR 0005, ADR 0012).
- **P23 — A known-password change does not bypass the session rules.** A signed-in account may change a password
  it knows (ADR 0013). On success every other session of the account is revoked while the session performing the
  change stays valid; each revoked session's open WebSocket connection is closed without waiting for
  revalidation (ADR 0015; ADR 0014). The operation, confirmation or re-authentication, validation, errors,
  concurrent-session handling, idle-window reset, and whether the change is audited remain A15's (ADR 0013).
- **P24 — A WebSocket connection is authenticated and origin-checked in the handshake.** The session is
  validated before the upgrade, and a post-handshake message is never an authentication step (ADR 0006). The
  handshake presents the session with the same cookie (ADR 0012). The origin set comes only from explicit
  operator configuration, never the request, contains no wildcards, and approves each entry only for itself;
  missing, empty, or unusable configuration, and a missing, empty, `null`, or malformed `Origin`, refuse
  handshakes (ADR 0004–0006). The connection is revalidated at least every 30 seconds, and a revoked or ended
  session's connection is closed without waiting for that check (ADR 0012, ADR 0014; A23); message-level
  authorization belongs to area 3.

### Open questions

- **A1 — Remaining cookie settings and synchronizer-token mechanics.** The literal cookie name after the
  `__Host-` prefix, the expiry attribute, and how the browser copy is refreshed; and the token's name, carrier,
  issuance, binding, rotation, lifetime, protected requests, and refusal (ADR 0012). Lifetime, the `__Host-`
  prefix, `SameSite=Lax`, `Path=/`, no `Domain`, and `Secure`/`HttpOnly` are confirmed (ADR 0004, ADR 0012).
- **A14 — Where the session record is read and how it is cleaned up.** A PostgreSQL read per request, an
  in-process cache reconstructed from PostgreSQL and discarded at startup, or both, and how expired or revoked
  rows are removed. Memory is never the only copy (ADR 0001, ADR 0003).
- *A16 was resolved by ADR 0012 — the handshake presents the session with the same session cookie, with no
  separate handshake ticket and nothing in a URL. No question remains.*
- **A20 — Session credential length, encoding, and digest.** Length in characters, encoding, and whether the
  value embeds a lookup prefix or other structure; the digest algorithm, comparison rule, and at-rest encoding.
  The CSPRNG source and the ≥128-bit floor are confirmed (ADR 0004); the rest is open.
- **A21 — Revocation mechanism and HTTP latency.** Whether revocation deletes the row or marks it revoked, how
  cleanup interacts with it, and how soon an HTTP request presenting a revoked session is refused. ADR 0003
  requires revocation to end the session but leaves the mechanism and HTTP timing open.
- **A22 — WebSocket origin configuration.** Configuration keys, permitted schemes and ports, the normalisation
  and comparison rule, how a malformed origin is detected and reported, and whether invalid configuration stops
  the process or only refuses handshakes. Explicit enumeration with no wildcards, per-entry exact approval
  (subdomains listed separately), and refusal of missing, empty, `null`, or malformed origins are confirmed
  (ADR 0004–0006); keys belong to area 6.
- **A23 — Revocation closure and revalidation enforcement.** ADR 0014 confirms that a revoked or ended
  session's connection is closed without waiting for revalidation, whether it is sending or receiving, and the
  30-second floor is confirmed (ADR 0012). Open are the expiry-only case — whether an expired session closes its
  connection or has its next exchange refused, and if it closes whether a receive-only connection is treated the
  same — how the check is enforced, how a revocation reaches a live connection and which process performs the
  close, the close code and any reason text, how a client tells an intentional closure from a network failure,
  keepalive behaviour, and whether revalidation re-checks subscriptions.
- **A25 — Session expiry boundary.** When a request arrives exactly at the 30-day absolute deadline, or exactly
  7 days after the last authenticated use, is it accepted or refused? ADR 0012 fixes the durations and that the
  limits are independent but not whether either boundary is inclusive; neither choice may be presented as
  settled.
- **A26 — Which uses reset the idle window.** Does any authenticated HTTP request count, only a state-changing
  request, a WebSocket handshake, an event delivery, or the 30-second revalidation itself? ADR 0012 says
  authenticated use resets the idle window and never the absolute deadline but does not say which uses count;
  the answer changes how long a quiet but open client stays signed in.
- **A19 — Administrator-initiated session ending.** ADR 0015 fixes that an instance administrator may end an
  account's session, that the action is audited without secrets and the ended session's connection closes
  immediately (ADR 0003, ADR 0014), and that an instance administrator may never set, reset, or recover a
  password. Open are whether one session or all of the account's sessions may be ended, the interface and
  confirmation step, how a refusal is reported, whether another instance administrator's session may be ended,
  and the audit record's storage, retention, and readers (A18).

## Identity constraints for a later GitLab OIDC integration

GitLab SSO is deferred, not rejected (ADR 0001). Nothing here implements it, chooses a client library, or
defines a flow. These are the compatibility constraints the first release must not violate:

- **Confirmed:** identities stay instance-aware, and SSO must share the identity model rather than replace it
  (ADR 0001). An account is the identity; how it authenticates is not.
- **Confirmed:** a later SSO sign-in never links to an existing account merely because the GitLab username
  matches. Linking requires proof that the requester controls the existing account, by a method the user
  approves (ADR 0003). The method, and what happens when a match exists but proof is absent or refused, are
  open (A24).
- **P25 — An account's identity does not depend on the password.** An account must be representable without a
  local password, and adding a second authentication method later must not change the account's
  instance-qualified identifier, its username, its memberships, or its authored content. Whether a credential
  is its own row or a column is a schema decision for the implementation, but the coupling must not exist.
  (Depends on A12.)
- **P26 — Session issuance is credential-agnostic** (the same rule as P10). Whenever OIDC exists, its flow ends
  by issuing a session through the same path as password sign-in, so expiry, revocation, and sign-out behave
  identically.
- **P27 — OIDC settings do not enter the first release's configuration surface.** No client ID, secret, issuer
  URL, scopes, or claim mapping is added now; if the user later approves SSO, area 6 defines its keys.

OIDC questions this document deliberately leaves unasked and unanswered beyond A24: auto-provisioning when no
account exists; whether an instance may be SSO-only; how GitLab groups map to anything; how a recovery flow
works for an SSO-only account. None can be answered before the user decides that SSO is in a later release at
all.

## First instance administrator bootstrap

### Confirmed behaviour

An instance may have multiple instance administrators. The first is created during deployment setup by an
operator-run command-line action, and further appointments and removals are likewise operator-run command-line
actions rather than in-product operations (ADR 0002, ADR 0012, ADR 0015). The command's shape, flags, prompts,
credential input, re-run behaviour, and account identification are open (A10; `01-product-domain.md` Q6 and
T21). Deployment setup is an explicit operator action
that completes before public registration opens; registration is refused until then, and no setup or
registration path grants instance-administrator authority to an arbitrary registrant. The first registrant is
never promoted (ADR 0003, ADR 0012).

### Proposed behaviour

- **P28 — Deployment setup is the only first-release path that creates the bootstrap administrator.** The
  operator-run command creates the administrator; registration never grants instance-administrator authority,
  and no route promotes the first registrant (ADR 0012).
- **P29 — After setup completes, at least one instance administrator exists, can sign in, and can create a
  server.** That is the observable outcome of the confirmed requirement, testable without deciding the command
  shape (mirrors `01-product-domain.md` T21).
- **P30 — Setup ships no credential.** No default administrator password, seeded hash, or setup secret is
  committed to the repository or embedded in the distributed package. Any secret the operator supplies is
  provided at run time and is not logged.
- **P31 — Setup is not silently repeatable.** Re-running it must not create a second administrator, reset an
  existing credential, or grant authority to a different account without an explicit, logged operator action.
  Whether a re-run is refused, ignored, or idempotent is A10's answer; silently doing something else is not
  acceptable.
- **P32 — Bootstrap actions are logged** with enough detail to audit who gained instance-administrator
  authority and when, without logging passwords.

### Open questions

- **A10 — Bootstrap command shape and re-run behaviour.** ADR 0012 fixes an operator-run command-line action
  that creates the first instance administrator. Open: the command's name, flags, and prompts, how the operator
  supplies or sets the administrator's password, how it is packaged and invoked (area 6), what happens when it
  is interrupted and rerun, when it runs after setup completed, and when the bootstrap administrator's
  credential is lost (this meets A9). The appointment and removal command's shape, flags, prompts, credential
  input, re-run behaviour, and account identification are also open and belong with `01-product-domain.md` Q6.
  Promoting the first registrant is excluded by ADR 0003.

## Abuse prevention

ADR 0003 requires registration and sign-in to be rate limited, operator-configurable, and limited as separate
domains. ADR 0011 adds invitation acceptance as a third domain, separate from both. ADR 0014 fixes how the
counted source is established — through the deployment's configured trusted proxy chain, so a forwarding header is
honoured only from a configured trusted proxy and an untrusted request cannot choose the key. Header names, the
trusted-hop rule, the trusted-proxy configuration keys and defaults, the unset default, enforcement location,
thresholds, keying beyond the client source, and the refusal response remain open (A8).

### Confirmed behaviour

- Registration and sign-in are rate limited in the first release, and the operator can configure both limits
  (ADR 0003).
- Registration and sign-in are separate throttling domains: a limit tuned for credential guessing must not
  close open registration for everyone, and a registration limit must not lock accounts out of sign-in
  (ADR 0003).
- Invitation acceptance is rate limited in the first release, operator-configurable, and separate from
  registration and sign-in; a password-guessing limit must not consume acceptance capacity, and an acceptance
  limit must not lock accounts out of sign-in or registration (ADR 0011).
- The source each of the three limits counts is established through the deployment's configured trusted proxy
  chain: a forwarding header is honoured only when it arrives from a configured trusted proxy, and an untrusted
  request cannot choose the value a limit is keyed on (ADR 0014). The three domains stay separate; this changes
  how a source is established in each, not their thresholds.

### Proposed behaviour

- **P33 — Attempts are counted in a way that can be keyed by account, the established client source, or both**
  as A8 settles, without the counter distinguishing a username that exists from one that does not (P8).
- **P34 — Any throttling chosen must not let an unauthenticated party permanently deny an account access.** A
  lockout a stranger can trigger by guessing a username is a denial-of-service primitive; if lockout is chosen
  it must expire without operator action or be scoped to the origin rather than the account. This constrains
  A8's answer; it does not choose one.
- **P35 — Authentication events are logged without secrets:** successful and failed sign-ins, sign-outs,
  revocations, bootstrap, and, if they exist, resets, with the time, the account when known, and the client
  source as the rate-limit rules establish it, so a client-supplied header cannot forge it. Passwords, hashes,
  session credentials, and session digests never appear in logs.
- **P36 — Registration, sign-in, and invitation acceptance use independent counters and configuration.** No
  domain's limit may consume another's budget. The invitation-acceptance settings are A8's and `01` Q7's; the
  separation itself is confirmed by ADR 0011.
- **P37 — Limits are enforced from operator configuration.** A missing setting for any of the three domains
  falls back to a documented default, never to unlimited; each default and permitted range are A8's to set, and
  no threshold is hard-coded in place of them. An absent trusted-proxy configuration is A8's to settle
  (refusal, socket-address fallback, or a startup failure), but it is never read as trusting every forwarding
  header (ADR 0014).

### Open questions

- **A8 — Abuse-prevention and trusted-proxy settings.** Windows; keying by account, the
  established client source, or both; the accepted range and configuration keys for each setting; the
  refusal response; how many proxy hops are trusted and how the chain is walked; the header name or names
  honoured; how the trusted proxy or proxies are configured and named, the configuration keys, their defaults,
  and what an absent configuration does (refuse, fall back to the socket address, or fail to start); what
  happens when the chain is ambiguous or a header is missing; whether the proxy or the application enforces
  each limit; and whether lockout, CAPTCHA, proof-of-work, credential-stuffing detection, or a
  compromised-password check supplements the confirmed limits. ADR 0003 fixes that registration and sign-in
  limits exist and are configurable; ADR 0011 adds invitation acceptance as a third configurable, separately
  limited domain; ADR 0014 fixes that each domain counts a source established through the configured trusted
  proxy chain; ADR 0015 delegates safe default thresholds to the implementer, subject to operator override,
  while every setting above stays open. The invitation policy those settings serve remains `01`
  Q7's.
- **A18 — Audit and authentication-event records.** Which events beyond the actions already confirmed are
  recorded — ADR 0003's administrator credential and session actions, and ADR 0011's administrator access to
  current DM contents and previous versions, deletion of another member's server message, and server recovery —
  where records are stored, how long they are kept, who may read them, the full field set, and whether refused or
  failed attempts are also recorded. ADR 0011 fixes that the
  four added actions are audited and that each record names the acting account, the affected resource, the
  action, and the time without copying content or carrying a credential or session value; ADR 0014 fixes that
  each record is durable and survives a process restart; ADR 0015 fixes that the record is written as part of
  the action and the action fails if the record cannot be written; storage, retention, readers, and the
  remaining fields are open. It may belong to area 6's operational surface; this document requires P35's content
  rule and ADR 0003's, ADR 0011's, ADR 0014's, and ADR 0015's audit rules now.

## Account recovery and known-password change

### Confirmed behaviour

The first release has no self-service password reset and no self-service account recovery flow: an account that
loses its password has no in-product path (ADR 0012). An instance administrator may end an account's session but
may not set, reset, or recover its password; v1 adds no administrator credential reset (ADR 0015).
Registration performs no email verification step, and whether an email
address is collected at all is open (ADR 0012; A2, A3). How the absence of recovery is disclosed is open
(ADR 0012). A signed-in account may change a password it still knows; this is a credential change, not recovery,
needs no out-of-band channel, and does not create a path for a lost password (ADR 0013). Account deactivation and
deletion are a separate open question (`01-product-domain.md` Q15) and are not covered here.

### Proposed behaviour

- **P38 — No recovery path bypasses proof of account control or a specified administrator authority.** No
  self-service reset or recovery exists (ADR 0012); an instance administrator may end a session but may not
  reset, set, or recover a password (ADR 0015), and any other authority would require explicit user approval
  (Q6 currently leaves administrator authority open beyond server creation). The audited session-ending action
  is recorded under ADR 0003, and its session effect follows A21.
- **P39 — An instance with no recovery mechanism says so.** The first release has no self-service recovery
  (ADR 0012), so the product must not imply a lost password is recoverable through support it does not have; how
  that is disclosed is open. The account is unusable until the user approves a non-self-service path.
- **P40 — Recovery never reveals account existence** to an unauthenticated requester, matching P8.

### Open questions

- **A9 — Any non-self-service recovery path and disclosure.** Self-service reset and self-service recovery are
  excluded for the first release (ADR 0012), and an instance administrator may not reset a credential
  (ADR 0015). Open: whether any operator-assisted or other non-self-service recovery exists at all, and how the
  absence of recovery is disclosed. An operator-assisted reset would need a new approved administrator authority
  and an out-of-band identity check, and is a standing impersonation power; an email-based reset would need an
  address channel ADR 0012 did not approve; one-time recovery codes
  issued at registration are another candidate. None is chosen beyond the confirmed exclusion.
- **A12 — Credential model.** May an account hold zero local credentials, so a later external identity can
  authenticate it? May it hold more than one? How is an external identity linked to an existing account without
  changing the account's identity? P25 and T25 depend on the answer.
- **A15 — Known-password change mechanics.** A signed-in account may change a password it knows in v1 (ADR
  0013); on success every other session is revoked and the current session stays valid (ADR 0015). Open: the
  operation's HTTP shape and user-interface placement, how the current and new credentials are
  presented, whether the current password must be re-entered or the account re-authenticated, validation and
  error responses and wording, how concurrent sessions are treated, whether the current session's idle window
  resets, and whether the change is audited. This is not recovery and adds no reset path.

## Administrator audit

ADR 0003 fixes the audit rule for administrator actions on an account's credential or session. ADR 0011 adds
audit coverage for four administrator actions that reach content or repair a server. ADR 0014 requires each
audited action to produce a durable record, and ADR 0015 requires the record to be written as part of the action
and the action to fail if the record cannot be written. An instance administrator may end an account's session
but may not reset, set, or recover its password (ADR 0015). Whether an account's own known-password change
is audited is open (ADR 0013; A15).

### Confirmed behaviour

- An administrator action concerning an account's credential or session is audited. Each record names the
  acting administrator, the affected account, the action, and the time (ADR 0003).
- Audit records never contain passwords, password hashes, session credentials, or session digests (ADR 0003).
- Each audited action produces a durable audit record: written to durable storage that survives a restart of the
  process and not held only in memory, dropped as a best-effort log line, or emitted only to a stream an
  operator may not have collected (ADR 0014). The record is written as part of the action, and the action fails
  if the record cannot be written, so a completed audited action always has its record (ADR 0015). Storage
  technology, retention, readers, the full field set, and whether refused attempts are recorded remain open
  (A18).
- An instance administrator may end an account's session, but not set, reset, or recover a password; an action
  ending a session is audited under this rule and the ended session's connection closes immediately (ADR 0015;
  ADR 0014). Which sessions the administrator may end, the interface, confirmation, refusal reporting, whether
  another instance administrator's session may be ended, and the audit record's storage, retention, and readers
  are open (A19).
- ADR 0011 adds four audited actions: an instance administrator viewing the current contents of a direct-message
  conversation; an administrator viewing previous versions of a message, a server administrator for a server
  message and an instance administrator for a direct message; a server administrator deleting another member's
  server message; and an instance administrator exercising server recovery. Each record names the acting
  account, the affected resource — the conversation, the message, or the server — the action, and the time; it
  identifies the access and does not copy the conversation, message, previous version, or other content, and it
  contains no credential or session value (ADR 0003, ADR 0011).
- The four actions are powers ADR 0002, ADR 0009, and ADR 0010 already grant. ADR 0011 audits them and grants
  none; whether an administrator may delete a direct message, edit another account's message, or what recovery
  leaves behind is unchanged and open (`01-product-domain.md` Q6, Q13; area 3).
- Tests for those actions belong with the areas that own them (`01-product-domain.md`, area 3, and area 4); this
  document owns their record-content rule and A18's open scope.
- A signed-in account's own known-password change is not an administrator action under ADR 0003, and ADR 0013 does
  not extend that rule to it; whether the change is audited, and with which fields, retention, and readers, is
  open (A15).

### Proposed behaviour

ADR 0015 settles the coupling: the record is written as part of the action and the action fails if the record
cannot be written. Storage technology, retention, readers, the full field set, the atomic mechanism, and whether
refused attempts are recorded remain open (A18). Append-only treatment remains a proposal.

- **P41 — The audit record is committed with the action it describes.** A successful action without its audit
  record, or an audit record for an action that did not happen, is a defect; the action fails when its record
  cannot be written (ADR 0015). Whether the coupling is one transaction, a coordinated write, or another atomic
  ordering is open.
- **P42 — Audit records are append-only from the application's side, if A18 approves that rule.** No
  application route would edit or delete one; disposal would follow A18's retention answer. While A18 is
  unanswered this remains a proposal only.

## Cross-cutting security requirements

These are obligations that follow from the confirmed architecture and hold whatever the open mechanics turn out
to be; they do not choose one.

- **Storage.** Passwords are hashed with Argon2id and accepted at 12 to 128 characters (ADR 0012; P2). Session
  credentials are generated by a CSPRNG with at least 128 bits of entropy (ADR 0004), and only a digest of each
  is stored, never the credential (ADR 0003). Storing the credential itself, or any value a database reader
  could present to authenticate as the account, does not satisfy the requirement; the digest algorithm and
  comparison rule are A20's, and the Argon2id parameters are A7's.
- **Transport, origin, and cookie flags.** The credential travels in a host-only `__Host-` cookie that always
  carries `Secure`, `HttpOnly`, `SameSite=Lax`, `Path=/`, and no `Domain` (ADR 0004, ADR 0012), never in a URL,
  query string, fragment, or log (ADR 0005). A WebSocket connection is authenticated and origin-checked in the
  handshake, presenting the same session cookie with no ticket; a handshake with no credential, or an invalid,
  expired, or revoked one, is refused before the upgrade and a later message never authenticates (ADR 0006,
  ADR 0012). Its origin is checked against explicitly enumerated, operator-configured origins, each approving
  only itself, with wildcard entries rejected and missing, empty, or unusable configuration and a missing,
  empty, `null`, or malformed `Origin` refused (ADR 0004–0006; A22). An open connection is revalidated at least
  every 30 seconds (ADR 0012), and a revoked or ended session's connection is closed without waiting for that
  check (ADR 0014; A23). Whether TLS terminates at the application, a reverse proxy, or the host is
  area 6's topology; this document requires that no supported deployment sends a password or session credential
  in clear text.
- **CSRF and XSS.** Attaching the credential to browser requests requires the page-issued synchronizer token
  (ADR 0003, ADR 0012) that stays effective without JavaScript reading the `HttpOnly` cookie (ADR 0005),
  applied under P21; `SameSite=Lax` supports it and does not replace it. Message rendering interacts and is out
  of scope here: ADR 0012 confirms that first-release rendering escapes raw HTML as text, allows only `http`,
  `https`, and `mailto` links, and loads no remote image (`01-product-domain.md` Q14), because a session readable
  by injected script defeats the CSRF design. The subset, disallowed-link and image-syntax display, and renderer
  remain Q14's.
- **Revocation.** Ending a session server-side is required for sign-out, for a known-password change, and for an
  administrator ending a session (A15, A21; ADR 0015). A known-password change revokes every other session while
  keeping the current one; each revoked session's connection closes immediately (ADR 0014; ADR 0015). Sign-out
  or revocation closes every WebSocket connection authenticated by the session without waiting
  for the next revalidation (ADR 0014). The mechanism and its HTTP latency are A21's; how the closure reaches a
  live connection, the expiry-only case, and the close reporting are A23's.
- **Audit durability.** Every audited administrator action writes a durable record that survives a process
  restart and is not only an in-memory entry or an uncollected log stream (ADR 0014). The record is written with
  the action, and the action fails if the record cannot be written (ADR 0015). The record names the
  actor, the affected account or resource, the action, and the time, and carries no password, hash, session
  value, or invitation code (ADR 0003, ADR 0011). Storage, retention, readers, and the atomic mechanism are A18's.
- **Least disclosure.** Under P8, sign-in's errors and timing do not reveal whether a username is held, and
  recovery adds no existence oracle of its own (P40); A5 settles whether the generic failure is adopted and
  session errors follow A11. Registration is the one confirmed exception: naming a held username fails with
  `UsernameAlreadyTaken`, so registration discloses that a username exists (`01-product-domain.md`; ADR 0002).
  That disclosure stays confined to registration; no other operation adds to it without a decision.

## Errors

Transport representation, status codes, and payload shape belong to area 5. Domain-level error identifiers:

| Error | Raised when | Status |
| --- | --- | --- |
| `UsernameAlreadyTaken` | registration names a username already held on the instance | confirmed (`01-product-domain.md`) |
| `InvalidCredentials` | sign-in presents a username and password that do not authenticate an account | proposed name (A5 decides disclosure) |
| `SessionRequired` | a protected request or WebSocket handshake carries no usable session | proposed name (A11) |
| `SessionExpired` | the presented session is expired; A25 settles whether an instant exactly at a boundary counts | proposed name (A11) |
| `SessionRevoked` | the presented session was ended by sign-out or revocation | proposed name (A11) |
| `SetupAlreadyCompleted` | deployment setup runs again after it completed | proposed only if A10 chooses refusal |

If A11 chooses a single unauthenticated outcome, the last three collapse into one error and the table shrinks
to match. The names above are identifiers, not API field names. `UsernameAlreadyTaken` is a deliberate,
confirmed disclosure that a username is held on the instance; it is registration's behaviour and sets no rule
for sign-in, whose failure carries no existence distinction (P8, A5). A WebSocket handshake that presents no
usable session, or a session that is invalid, expired, or revoked, is refused before the connection is upgraded,
as is one from an unapproved origin or with a missing, empty, `null`, or malformed `Origin`; its transport
representation belongs to area 5 (ADR 0006). The refusal for an exceeded rate limit is open (A8) and gets no
identifier here until the user names it.

## Configuration

The session lifetime (30-day absolute, 7-day idle), the closure of a revoked session's connections, the host-only
`__Host-` cookie with `Secure`/`HttpOnly`/`SameSite=Lax`/`Path=/`/no `Domain`, the synchronizer-token CSRF
defence, Argon2id with 12–128 characters, the 30-second WebSocket revalidation floor, the durability of audit
records and their coupling to the audited action, digest-only invitation storage, the other-session revocation
on a known-password change, and the no-email-verification and no-self-service-recovery rules are
fixed by the accepted records, not operator configuration. What remains for area 6 is: the literal cookie name
and expiry, the CSRF token's mechanics, rate-limit configuration keys, windows, keying beyond the client source,
and accepted ranges (A8), the trusted-proxy configuration, header rule, hop count, unset default, and enforcement
location (A8), the WebSocket origin keys (A22), an expired-only session's connection treatment and the revocation
close reporting (A23), the expiry boundary and idle-reset events (A25–A26), the Argon2id parameters and
password-counting rule (A7), the bootstrap and instance-administrator command inputs and re-run behaviour (A10),
any non-self-service recovery (A9), and
audit storage, retention, and readers (A18). ADR 0003 to ADR 0006, ADR 0011, ADR 0012, ADR 0014, and ADR 0015 do
fix that
registration, sign-in, and invitation-acceptance limits must each be operator-configurable and separately
limited and must count a source established through the trusted proxy chain, that the implementer chooses safe
default thresholds subject to operator override, that approved WebSocket origins come
from explicit operator-controlled configuration with each entry approving only the origin it names and no
wildcard or implied subdomain, and that the cookie attributes and
hashing algorithm are not configurable; area 6 must define the remaining keys, accepted values, and defaults
before those features ship. Naming a key before its policy exists would freeze a decision nobody made. When the
user answers any open item, the answering change must name each property, its top-level key, accepted values,
and the default used when the file or value is missing, and must check the key against names other specs use
(area 6 owns the configuration surface). P37 forbids a hard-coded threshold standing in for an unanswered
default, and forbids a missing setting silently meaning "unlimited".

## Additional dependencies

The repository has no dependency manifest yet. ADR 0012 fixes Argon2id as the password hashing algorithm, but
this document selects no Argon2id library, session library, web framework component, or OIDC client. Answers to
A7 (Argon2id parameters and stored format), A1 and A20 (CSRF and session-cookie mechanics, if a library is
used), and any later OIDC work must record the chosen libraries with exact versions here and add the matching
pins once the project has manifests.

## Dependencies on other documents and open questions

- `01-product-domain.md` Q1/Q4 (instance identity and identifier format) — session and account identifiers are
  instance-qualified in shape (P17), but their format is not decided here.
- Q2 (username rules) — used by P3 and P9; not narrowed here. Uniqueness and sign-in matching cannot be
  implemented until Q2 is answered either, so it blocks registration and sign-in along with A2, A3, and A4.
- Q3 (display names) — registration inputs (A3).
- Q6 (instance administrators) — bootstrap authority (P28), the administrator session-ending operation
  (P38, A19), and the appointment and removal command for further administrators, which ADR 0015 makes an
  operator-run action (A10).
- Q15 (account lifecycle) — out of scope; recovery (A9) is not deletion.
- Area 3 (roles and permissions) — authorization after authentication; not covered here.
- Area 4 (messaging and real-time delivery) — the approved-origin list (A22), the WebSocket session-closure
  mechanism and revalidation enforcement (A23), and the delivery-time authorization and resource filtering it
  records (ADR 0010, ADR 0014).
- Area 5 (API surface) — error transport, generated types, the rejected-handshake response (ADR 0006), and the
  known-password change operation's request/response shape.
- Area 6 (packaging and operations) — setup command shape (A10), TLS termination, rate-limit and trusted-proxy
  configuration keys and defaults (A8), cookie name and expiry (A1), other configuration keys, and log and audit
  handling.
- ADR 0012's prerequisites: the CSRF token's mechanics (A1), the credential's length, encoding, and digest
  (A20), the revocation mechanism and HTTP latency (A21), the Argon2id parameters and password-counting rule
  (A7), origin configuration (A22), an expired-only session's treatment and the closure reporting (A23),
  rate-limit settings (A8), the bootstrap command's shape (A10), and audit storage and retention (A18) before the
  affected code ships. The 30-day and 7-day lifetime, the cookie attributes, the synchronizer-token kind, Argon2id
  with 12–128 characters, no email verification, no self-service recovery, the operator-run CLI, the
  session-cookie handshake with no ticket, and the 30-second revalidation floor are confirmed and need no
  further setting.
- ADR 0013's prerequisites: the known-password change operation, its confirmation or re-authentication step,
  validation, and error responses must be specified with area 2 (**A15**)
  before credential change is implemented. That a signed-in account may change a password it knows, and that the
  change revokes every other session while keeping the current one, is confirmed (ADR 0015).
- ADR 0004's prerequisites: credential length, encoding, digest, and comparison (**A20**) before session
  issuance; the literal cookie name and expiry, and the CSRF token's mechanics (**A1**) before sessions; and
  origin configuration keys, permitted schemes and ports, comparison rule, and missing-configuration behaviour
  (**A22**) before real-time authentication. The CSPRNG source with the ≥128-bit floor, the trusted origin
  source with fail-closed behaviour, and the mandatory cookie attributes and `__Host-` prefix are confirmed.
- ADR 0005's prerequisites: origin configuration keys, permitted schemes and ports, malformed-origin detection,
  and comparison (**A22**); and the synchronizer token's issuance and validation (**A1**) before sessions.
  Excluding URLs, refusing a missing or malformed `Origin`, explicit origin enumeration with no wildcards,
  `SameSite=Lax`, and a CSRF defence compatible with `HttpOnly` are confirmed.
- ADR 0006's prerequisites: origin configuration keys, permitted schemes and ports, normalisation and
  comparison, and malformed-origin reporting (**A22**); and the refusal response for a rejected handshake with
  area 5. Authenticating during the handshake, presenting the session with the session cookie, never
  authenticating on a later message, refusing an unauthenticated or unauthorized handshake before the upgrade,
  and per-entry origin approval are confirmed; the revalidation floor is 30 seconds and a revoked or ended
  session's connection closes without waiting for it (ADR 0014; A23 fixes the expiry-only case, the enforcement,
  and the reporting).
- ADR 0011's prerequisites: the audit field set, storage, retention, and readers (**A18**)
  before any audited access or recovery action is implemented, and invitation-acceptance rate-limit
  configuration (**A8**) before invitation acceptance; ADR 0014 fixes durable records and digest-only invitation
  storage; ADR 0015 fixes that the record is written with its action and the action fails if it cannot be written,
  and delegates the code's encoding and safe default thresholds. The invitation code's entropy count, length,
  digest algorithm, delivery, and log and referrer
  handling remain `01-product-domain.md` Q7's. The audit record's fields for the four actions ADR 0011 adds —
  actor, affected resource, action, time, no content copy — are confirmed and need no further setting.
- ADR 0014's prerequisites: the closure path, close code, and the client's way of telling an intentional closure
  apart must be specified with area 4 before real-time delivery (A23); trusted-proxy configuration, its unset
  default, and the header and hop rule must be specified with areas 2 and 6 before rate limits (A8); audit
  storage, retention, readers, and the atomic mechanism must be specified before any audited action
  (A18); and the code's entropy floor and digest design must be specified with area 2 before invitation
  issuance (`01` Q7). The revoked-session closure, the trusted-proxy source rule, audit durability and its
  coupling to the action, and digest-only invitation storage are confirmed and need no further setting.
- ADR 0015's prerequisites: the instance-administrator appointment and removal command, its account
  identification and session effect, and the audit of those actions must be specified with areas 2 and 6 before
  further administrators are appointed (A10, A19); the known-password change operation and the
  administrator session-ending interface, confirmation, and refusal reporting must be specified with areas 2, 4,
  and 5 before either path is implemented (A15, A19); audit storage, retention, and readers must be specified
  with area 6 (A18); and the invitation code's entropy floor, digest design, and configuration keys must be
  specified before issuance (`01` Q7). The server-administrator demotion operation belongs to area 3.

## Testing

All tests run without external network access, without wall-clock sleeps, and without dependence on test order,
against an isolated test database (in-memory, or a local isolated PostgreSQL where the case needs one) and an
injected clock. No test sends email, calls GitLab, or writes to a real user's configuration or data directory;
the first release has no email or OIDC feature to test. Tests that need a running instance complete deployment
setup through the setup path under test, or use a test-only fixture that records setup as complete; that does
not decide the command's shape (A10). Rate-limit tests supply their own configured values, so no default is
assumed (A8). Each case is marked **determinable** (writable once the described behaviour is accepted) or
**blocked by A<n>** (not writable until that question is answered). Registration cases assert the account
outcome; their request shape follows A3 and whether the response signs in follows A4.

1. **T1 — Registration creates exactly one account.** Given an instance that has completed deployment setup and
   has no account `alice`, when a visitor registers `alice` with a password, then one account named `alice`
   exists and no server membership or invitation was created. *Determinable.*
2. **T2 — Duplicate username is refused.** Given an account `alice`, when a visitor registers `alice` again,
   then it fails with `UsernameAlreadyTaken`, the account count is unchanged, and no second credential exists.
   *Determinable.*
3. **T3 — Concurrent duplicate registration commits once.** Given a fresh isolated PostgreSQL database, when two
   registrations for the same username are attempted concurrently and the uniqueness failure is handled, then a
   fresh transaction reads exactly one account for that username. *Determinable* (mirrors
   `01-product-domain.md` T14's approach).
4. **T4 — Registration needs no invitation.** Given an instance that has completed deployment setup and has no
   invitations, when a visitor registers, then the account is created. *Determinable.*
5. **T5 — Passwords are not stored or returned in plaintext.** Given a registered account, when the stored
   credential is inspected and a sign-in with the original password is attempted, then the stored value is not
   the plaintext and does not contain it, the stored format is Argon2id as ADR 0012 fixes it, two accounts with
   the same password have different stored values, verification succeeds, and no registration or sign-in response
   contains the password or stored value. *Determinable* (P2; ADR 0012); the parameters and stored format are
   A7's.
6. **T6 — Sign-in creates a usable session.** Given a registered account, when it signs in with the correct
   password, then the session cookie authenticates a subsequent protected request as that account and carries the
   confirmed cookie attributes. *Determinable* (P11; ADR 0003, ADR 0012), with the literal name and expiry per A1
   and the digest per A20.
7. **T7 — Wrong password creates no session.** Given a registered account, when sign-in presents a wrong
   password, then it is refused with `InvalidCredentials` and no session is usable afterwards. *Determinable.*
8. **T8 — Unknown username creates no session.** Given an instance with no account `nobody`, when sign-in
   presents `nobody`, then it is refused and no session exists. *Determinable*; the disclosure rule is T9's.
9. **T9 — Failed sign-in does not disclose username existence.** Given an account `alice` and no account `bob`,
   when sign-in fails with `alice`/wrong password and with `bob`/any password, then both produce the same error
   identifier and the same response body apart from values the user has approved as non-disclosing. *Blocked by
   A5* and meaningful only if P8 is adopted. The timing half of P8 is tested only as a documented tolerance,
   never as a hard assertion, because hermetic timing assertions are flaky.
10. **T10 — Sign-out ends the session.** Given a signed-in client, when it signs out and reuses the same session
    credential, then the request is treated as unauthenticated; repeating sign-out is harmless (P14).
    *Determinable* (P13).
11. **T11 — A session is refused once either lifetime limit is passed.** Given a session created at T and an
    injected clock, when a request arrives before T + 30 days and within 7 days of the last authenticated use,
    it succeeds; once the 30-day absolute deadline or the 7-day idle window is passed, it fails with
    `SessionExpired` or the single unauthenticated error A11 chooses, and authenticated use before then resets
    only the idle window. *Blocked by A11* for the error, by A25 for whether a request exactly at a boundary is
    accepted, and by A26 for which uses reset the idle window; the 30-day and 7-day durations are confirmed
    (ADR 0012).
12. **T12 — A revoked session stops authenticating.** Given a signed-in client whose session is revoked through
    the sign-out or revocation path, when a request arrives after the latency A21 permits, then it is refused
    and causes no side effect. *Blocked by A21* for the HTTP latency; the end state is confirmed by ADR 0003.
13. **T13 — A pre-authentication credential does not authenticate.** Given any credential the implementation
    issues to a visitor before sign-in, when the visitor signs in, then the pre-authentication value no longer
    authenticates and a fresh value is used. *Determinable* if the implementation issues a pre-sign-in cookie;
    if it issues none, the test records that and passes trivially (P20).
14. **T14 — Sessions are instance-scoped.** Given two isolated instances in one test harness, when a session
    issued by instance A is presented to instance B, then B treats the request as unauthenticated.
    *Determinable* (P17).
15. **T15 — An unauthenticated WebSocket handshake is refused before the upgrade.** Given no session, or an
    invalid, expired, or revoked one, when a client opens the chat WebSocket, then the handshake is rejected
    before the connection is upgraded and no socket is established. *Determinable* (ADR 0003, ADR 0006,
    ADR 0012; P24); the refusal reporting is area 5's.
16. **T16 — A revoked session's WebSocket is closed without waiting for revalidation.** Given an authenticated
    WebSocket that receives messages but sends none, when its session is revoked or signed out, then the
    connection is closed without waiting for the 30-second revalidation, a delivery attempt, or a client
    message, no further message is delivered through it, and already-delivered content is not retracted.
    *Determinable* (ADR 0014; P13, P24); the propagation mechanism, close code, and reporting are A23's, and
    the expiry-only case is T44.
17. **T17 — CSRF is refused for browser-attached credentials.** Given a cookie-based session, when a
    state-changing request carries the session cookie but no valid synchronizer token, then it is refused and
    state is unchanged; a request with a valid token succeeds. *Determinable* in structure (ADR 0012; P21); the
    token's name, carrier, issuance, and refusal are A1's.
18. **T18 — Deployment setup creates the first administrator.** Given a fresh instance, when the operator-run
    deployment setup command completes, then at least one instance administrator exists, can sign in, and can
    create a server. *Determinable* at the outcome level (ADR 0012; P29); the command's shape is A10's.
19. **T19 — Setup ships no credential.** Given the built package and the repository, when they are searched for
    a default administrator password or seeded credential, then none exists, and setup requires operator-
    provided input. *Determinable* (P30).
20. **T20 — Setup does not silently repeat.** Given a completed setup, when setup runs again, then no second
    instance administrator is created and no existing credential is reset; the observed outcome matches
    whatever A10 approves (refusal, no-op, or explicit action). *Blocked by A10* for the expected outcome; the
    "no silent side effect" half is determinable now (P31).
21. **T21 — Registration never grants instance-administrator authority.** Given a setup-complete instance, when
    an account registers, then it cannot create a server and holds no instance-administrator authority.
    *Determinable* (P28).
22. **T22 — A successful known-password change leaves the old password unable to sign in and revokes other
    sessions.** Given a signed-in account that knows its current password and holds two other sessions, when it
    changes the password through the operation A15 defines, then the old password no longer signs in, the new one
    does, the two other sessions no longer authenticate, the session that made the change stays valid, and each
    revoked session's open WebSocket is closed without waiting for revalidation (ADR 0015; ADR 0014). The
    operation's confirmation or re-authentication, validation, errors, concurrent-session handling, idle reset,
    and whether the change is audited remain open (A15). *Determinable* for the session outcome fixed by ADR
    0015; the operation shape is A15's.
23. **T23 — Registration and sign-in limits are separate and configured.** Given test-supplied registration
    and sign-in limits, when the registration limit is exhausted, then registration is refused while an existing
    account can still sign in, and the reverse holds when the sign-in limit is exhausted. *Blocked by A8* for the
    keys, defaults, and accepted range; the structure is fixed by ADR 0003. The third domain, invitation
    acceptance, is T39.
24. **T24 — Authentication logs contain no secrets.** Given successful and failed sign-ins, when the
    authentication log is read, then it records the event, time, account when known, and the established client
    source, and contains neither the password, the password hash, nor any session credential or digest.
    *Determinable* (P35).
25. **T25 — An account is not coupled to a password credential.** Given an account created without a local
    password through a test fixture representing a future external identity, when it is referenced, then it
    keeps the same instance-qualified identifier and can hold memberships and author messages. This is a
    compatibility guard for a later OIDC integration, not an OIDC feature. *Blocked by A12*, because it requires
    the user to allow an account with no local password.
26. **T26 — Session credentials are stored only as digests.** Given a signed-in client, when a fresh transaction
    reads the session row, then it contains no value equal to the cookie credential, and presenting the stored
    digest value as the cookie credential does not authenticate. *Determinable* (ADR 0003); the digest algorithm
    and comparison rule are A20's.
27. **T27 — Registration is closed before setup and open after.** Given an instance whose deployment setup has
    not completed, when a visitor registers, then it is refused and no account is created; when setup then
    completes, a registration succeeds. *Determinable* (ADR 0003, P6).
28. **T28 — The first registrant is never promoted.** Given a setup-complete instance with its bootstrap
    administrator, when the first ordinary account registers, then it holds no instance-administrator authority
    and cannot create a server; a later registration is treated identically. *Determinable* (ADR 0003, P28).
29. **T29 — WebSocket origin checks use trusted configuration and fail closed.** Given a valid session and a
    handshake whose origin is not in the operator-configured approved set, when the client attempts to connect,
    then the connection is refused before any message is exchanged, while an approved origin with the same
    session connects. Given a missing, empty, or unusable origin configuration, the handshake is refused. Given
    a handshake with an absent, empty, `null`, or malformed `Origin`, it is refused even when the configuration
    is valid. A handshake whose `Origin` matches a request-supplied `Host` or `X-Forwarded-Host` is still refused
    unless the operator configured that origin. *Determinable* (ADR 0004, ADR 0005, P24); the configuration
    keys, permitted schemes and ports, and comparison rule are A22's.
30. **T30 — Administrator session ending is audited without secrets, and password reset is refused.** Given an
    instance administrator ending another account's session, when the audit record is read, then it names the
    actor, the affected account, the action, and the time, and contains no password, password hash, session
    credential, or session digest; the ended session's WebSocket closes immediately (ADR 0015; ADR 0014). Given a
    request to set, reset, or recover that account's password, it is refused and no credential changes
    (ADR 0015). Which sessions an administrator may end, the interface, confirmation, and refusal reporting
    remain open (A19). *Determinable* for the authority boundary and record content; the operation is A19's.
31. **T31 — SSO never links on a username match alone.** In an implementation that supports SSO, given an
    existing local account whose username matches a GitLab username and no proof of control, when that SSO
    identity signs in, then it is not linked to the existing account. *Deferred*: the first release implements
    no SSO flow, so this test is written in the stage that adds SSO; the proof method is A24.
32. **T32 — The session cookie carries every confirmed attribute.** Given every response that sets the session
    cookie — sign-in, rotation, and sign-out — when the `Set-Cookie` header is read, then it is host-only with
    the `__Host-` prefix, `Secure`, `HttpOnly`, `SameSite=Lax`, `Path=/`, and no `Domain` (ADR 0004, ADR 0012);
    the literal name after the prefix and the expiry attribute are A1's.
33. **T33 — Session credentials are CSPRNG output, independent of the account.** Given two sign-ins by the same
    account at the same injected time, when the two credentials are compared, then they differ, neither contains
    the account identifier or username, and the generation path is the CSPRNG rather than a counter, UUID, or
    value derived from account data. The ≥128-bit entropy floor is asserted once A20 fixes the encoding; the
    independence and generator checks are *determinable* now (ADR 0004).
34. **T34 — Session material never appears in a URL or a log.** Given a sign-in and an authenticated WebSocket
    handshake that presents the session with the cookie, when the request lines, URL, query string, fragment,
    `Referer`, access log, and application logs are inspected, then neither the session credential nor any other
    secret appears in any of them. *Determinable* (ADR 0005, ADR 0012).
35. **T35 — Wildcard origin configuration is rejected.** Given approved-origin configuration containing `*`,
    `*.example.com`, a scheme wildcard, or a port wildcard, when it is loaded, then the wildcard entry is
    rejected as invalid and never widens the approved set; a handshake from a host the wildcard would have
    matched is refused. Whether invalid configuration stops the process or only refuses handshakes is A22's.
    *Determinable* (ADR 0005).
36. **T36 — The synchronizer token works while the cookie stays `HttpOnly`.** Given the page-issued synchronizer
    token and a session cookie that keeps `HttpOnly`, when a state-changing request presents a valid token it
    succeeds, and when it does not it is refused; at no point is the cookie made script-readable or duplicated
    into another channel, and `SameSite=Lax` is not treated as the defence. *Determinable* in structure
    (ADR 0005, ADR 0012); the token's mechanics are A1's.
37. **T37 — A first message is never an authentication step.** Given a WebSocket handshake that presents no
    credential, when the client attempts to supply a valid session value in the first post-handshake message,
    then the handshake was already refused, no connection exists, and no message is processed. An
    implementation that accepts the socket and waits for an authentication frame fails the test. *Determinable*
    (ADR 0006).
38. **T38 — A listed origin approves only itself.** Given approved origins containing `https://example.com` but
    not `https://app.example.com`, when a handshake presents `https://app.example.com`, then it is refused.
    After `https://app.example.com` is added as its own entry, the same handshake is accepted, while the
    `example.com` entry still does not accept `https://staging.app.example.com` and the subdomain entry does not
    accept `https://example.com`. *Determinable* (ADR 0006).
39. **T39 — Invitation acceptance has its own rate-limit domain.** Given test-supplied registration, sign-in, and
    invitation-acceptance limits, when the invitation-acceptance limit is exhausted, then acceptance is refused
    while registration and an existing account's sign-in still succeed; when either of those limits is
    exhausted, invitation acceptance still succeeds within its own budget. *Blocked by A8 and `01` Q7* for the
    keys, defaults, accepted range, and refusal response; the separate-domain structure is confirmed by ADR 0011.
40. **T40 — Password length is enforced at 12 and 128 characters.** Given the confirmed policy, when registration
    or a password change submits a password shorter than 12 characters or longer than 128, then it is refused;
    an accepted length within the range succeeds. Whether the bounds count code points, bytes, or graphemes, and
    the exact error wording, are A7's. *Determinable* for the bounds (ADR 0012).
41. **T41 — Registration performs no email verification.** Given a setup-complete instance, when a visitor
    registers without supplying or confirming an email address, then the account is created and can sign in
    without an email confirmation step (ADR 0012). Whether an email address is collected at all remains A2/A3's.
42. **T42 — No self-service reset or recovery path exists.** Given a signed-out account that has lost its
    password, when any registration, sign-in, or account surface is inspected for a self-service reset or
    recovery route, then none exists and no email is sent (ADR 0012); the absence is disclosed as A9 settles.
    *Determinable* for the absence; disclosure wording is open.
43. **T43 — The WebSocket handshake presents the session cookie, not a ticket or URL value.** Given a signed-in
    client, when it opens the chat WebSocket, then the session is authenticated from the same session cookie the
    HTTP API uses, no separate ticket is issued or accepted, and no credential appears in the URL (ADR 0012;
    ADR 0005). *Determinable.*
44. **T44 — An expired-only session's open WebSocket stops being honoured within 30 seconds.** Given an open
    authenticated connection whose session expires and is not revoked, when the injected clock passes the
    deadline and the 30-second revalidation runs, then no further event is delivered through it and the
    connection is closed or its later exchange refused. *Blocked by A23* for close-versus-refuse and the
    enforcement mechanism; the 30-second floor is fixed (ADR 0012), and revocation closure is T16.
45. **T45 — Rate limits count a trusted-proxy-established source.** Given configured registration, sign-in, and
    invitation-acceptance limits and a configured trusted proxy, when two clients behind that proxy attempt the
    same domain, then they are counted separately; when a request presents a forwarding header that cannot be
    attributed to a configured trusted proxy, then the header does not choose the counted source and a client
    that changes it still reaches the limit. *Blocked by A8* for header names, the hop rule, configuration keys,
    and enforcement location; the property is fixed by ADR 0014.
46. **T46 — An audited action leaves a durable record, and a failed audit write fails the action.** Given an
    approved audited action, when the process is restarted and the record is read through the approved audit
    path, then the record is present, names the actor, the affected account or resource, the action, and the
    time, and contains no password, hash, session value, or invitation code. Given an audit store that rejects the
    write, the action fails, reports failure, and changes no state (ADR 0015). *Blocked by A18* for storage,
    retention, readers, and the field set; durability and the failed-write behaviour are fixed by ADR 0014 and
    ADR 0015.
47. **T47 — An invitation is stored only as a digest.** Given an issued invitation, when the stored data is
    inspected and the stored value is presented as an invitation code, then the stored value is not the code and
    authenticates nothing, while the original code is accepted. *Determinable* for the property (ADR 0014); the
    entropy floor, length, digest algorithm, salting, and lookup form are `01` Q7's; the encoding is delegated
    (ADR 0015).

## Acceptance criteria

- [ ] Anyone who can reach an instance can register without an invitation once deployment setup has completed,
  and registration creates exactly one account and no server membership.
- [ ] A duplicate username is refused with `UsernameAlreadyTaken` and creates no account.
- [ ] Sign-in with the correct username and password yields a session that authenticates later requests; a wrong
  password or unknown username yields none.
- [ ] Signing out makes the session credential unusable for later requests, and repeating sign-out is harmless.
- [ ] A session ends at the 30-day absolute limit or the 7-day idle limit, whichever is reached first, with
  authenticated use resetting only the idle window; whether a request exactly at a boundary is accepted (A25)
  and which uses reset the idle window (A26) remain open.
- [ ] A revoked session stops authenticating within the latency A21 permits, and a signed-out or revoked
  session's open WebSocket connections are closed without waiting for the next revalidation (ADR 0014).
- [ ] Passwords are never stored or returned in recoverable form, are hashed with Argon2id and accepted at 12 to
  128 characters, and no response or log contains a password or session credential.
- [ ] Sessions are server-side and revocable; the database stores only a digest, and the stored value cannot
  authenticate as the cookie credential.
- [ ] Session credentials are CSPRNG output with at least 128 bits of entropy, independent of the account, the
  instance, and the time; the session cookie is host-only with the `__Host-` prefix, `Secure`, `HttpOnly`,
  `SameSite=Lax`, `Path=/`, and no `Domain`.
- [ ] WebSocket origins come only from trusted operator configuration, and missing, empty, or unusable
  configuration refuses handshakes; an origin taken from the request is never accepted. Approved origins are
  enumerated explicitly, wildcard entries are rejected, and a missing, empty, `null`, or malformed `Origin` is
  refused.
- [ ] Neither the session credential nor any handshake ticket appears in a URL, query string, fragment,
  `Referer`, access log, or application log; the WebSocket handshake presents the same session cookie and
  introduces no separate ticket (ADR 0012).
- [ ] The synchronizer-token CSRF defence works while the session cookie remains `HttpOnly`; the cookie is never
  relaxed or duplicated for it, and `SameSite=Lax` does not replace it.
- [ ] A session issued by one instance does not authenticate on another.
- [ ] An unauthenticated WebSocket handshake is refused, and a handshake from an unapproved origin is refused
  even with a valid session. The handshake authenticates the session before the upgrade using the session
  cookie; a missing, invalid, expired, or revoked session is refused, and a post-handshake message never
  authenticates.
- [ ] A listed origin approves only itself; a subdomain is refused unless its own origin is listed.
- [ ] A revoked or ended session's open WebSocket is closed without waiting for the 30-second revalidation,
  while a lost resource authorization stops only that resource's delivery and leaves the connection and
  unrelated streams running (ADR 0010, ADR 0014); an expired-only session stops being honoured within 30
  seconds (ADR 0012; the close-versus-refuse choice remains A23's).
- [ ] Failed sign-in's disclosure follows A5: if the generic failure is adopted, it does not reveal whether a
  username exists, and registration's `UsernameAlreadyTaken` remains the one confirmed account-existence
  disclosure named here.
- [ ] Registration is refused until deployment setup completes and open afterwards; the first registrant is
  never promoted.
- [ ] Deployment setup is an operator-run command-line action that creates at least one working instance
  administrator and ships no credential (ADR 0012); further appointment and removal are operator-run command-line
  actions subject to the invariant, and the command's shape remains open (ADR 0015; A10).
- [ ] Registration never grants server membership or instance-administrator authority.
- [ ] Registration performs no email verification and the first release offers no self-service password reset or
  self-service recovery (ADR 0012); an instance administrator may end a session but never set, reset, or recover a
  password (ADR 0015); how the absence of recovery is disclosed remains A9's.
- [ ] A signed-in account can change a password it knows, the old password stops signing in, every other session
  is revoked while the current one stays valid, each revoked session's WebSocket closes immediately, and the
  change creates no reset or recovery path (ADR 0013; ADR 0014; ADR 0015); the operation, confirmation,
  validation, errors, and audit remain A15's.
- [ ] Registration, sign-in, and invitation acceptance are rate limited as separate, operator-configurable
  domains, each counting a client source established through the deployment's configured trusted proxy chain,
  so an untrusted forwarding header cannot choose the counted source (ADR 0014); the implementer chooses safe
  default thresholds subject to operator override (ADR 0015).
- [ ] Administrator session ending is audited with the actor, the affected account, the action,
  and the time, and never with passwords, hashes, session credentials, or digests; the record is written as part
  of the action and the action fails if it cannot be written (ADR 0014; ADR 0015).
- [ ] Administrator access to current DM contents and previous versions, deletion of another member's server
  message, and server recovery are audited with the actor, the affected resource, the action, and the time,
  without copying content or a credential or session value (ADR 0011); each record is durable and is written with
  its action, which fails if the record cannot be written (ADR 0014; ADR 0015), while
  storage, retention, readers, the atomic mechanism, and the full field set remain open (A18).
- [ ] An invitation code is generated at high entropy from a cryptographically secure random source and stored
  only as a digest, so the stored value is not a usable invitation (ADR 0011, ADR 0014); the encoding is the
  implementer's choice (ADR 0015), while the entropy floor,
  length, digest algorithm, salting, and lookup form remain `01` Q7's.
- [ ] Every remaining configurable value this document leaves to area 6 is read from configuration; the
  confirmed cookie attributes, Argon2id, 12–128 character bounds, session lifetime, and 30-second revalidation
  floor are fixed rather than configurable, and no threshold is hard-coded in place of a configurable value.
- [ ] A later SSO link is never made on a matching username alone; it requires proof of account control (deferred
  with SSO).

## Out of scope

- Open in this document rather than out of scope: the CSRF token's mechanics and cookie name/expiry (A1), the
  credential's length, encoding, and digest (A20), revocation mechanics (A21), the Argon2id parameters and
  password-counting rule (A7), WebSocket origin configuration (A22), an expired-only session's connection
  treatment and the revocation close reporting (A23), the expiry boundary and idle-reset events (A25–A26),
  trusted-proxy and rate-limit settings (A8), the setup command's shape (A10), the known-password change
  operation (A15), any non-self-service recovery and its disclosure (A9), audit record mechanics (A18), and the
  rest of "Open questions".
- Username rules (`01-product-domain.md` Q2), display names (Q3), identifier format (Q4), account deletion
  (Q15).
- Role catalogue, permission checks after authentication, and instance-administrator authority beyond bootstrap
  (area 3; `01-product-domain.md` Q6, Q11).
- Real-time delivery semantics, event log, and ordering (area 4).
- API shapes, status codes, error payloads, and generated frontend types (area 5).
- Packaging, configuration file format, setup command shape, TLS termination, and log storage (area 6).
- GitLab OIDC implementation, discovery, claim mapping, and account linking.
- The invitation code's entropy count, length, encoding, digest algorithm, delivery, revocation, targeting, and
  the remainder of guessing prevention (`01-product-domain.md` Q7); this document records the confirmed
  properties — high-entropy generation from a CSPRNG, digest-only storage (ADR 0014), and a configurable
  acceptance throttling domain separate from registration and sign-in, counting a trusted-proxy-established
  source (ADR 0011, ADR 0014; A8) — and that sign-in throttling is not an invitation-guessing defence.
- Federation identity mapping (area 8).

## Open questions

Only the user resolves these. The prefix `A` distinguishes them from `01-product-domain.md`'s `Q` numbers.
A17 was resolved by ADR 0003 — registration does not open before setup completes — and A16 by ADR 0012 — the
handshake presents the session with the session cookie and no ticket. Both are no longer listed; the remaining
numbers are unchanged. A25 and A26 record session-boundary decisions no accepted record has made.

| # | Question | Blocks implementation? |
| --- | --- | --- |
| A1 | Cookie name/expiry and synchronizer-token mechanics (lifetime and attributes are fixed) | yes (ADR 0012) |
| A2 | Whether registration collects an email address, any other verification, and a future operator closure | yes for verification |
| A3 | Registration inputs, including display name and email address | yes for the registration operation |
| A4 | Sign-in on registration or separate sign-in | yes for the registration response |
| A5 | Whether failure distinguishes unknown username from wrong password | yes for sign-in |
| A6 | Concurrent sessions, limits, listing, sign-out scope | no |
| A7 | Argon2id parameters, stored format, and password-counting and composition rules | yes for credential storage |
| A8 | Rate-limit keys, windows, accepted ranges, refusal, and trusted-proxy header/hop/configuration for registration, sign-in, and invitation acceptance (default thresholds are the implementer's, operator-overridable) | yes for throttling |
| A9 | Any non-self-service recovery path and how the confirmed absence is disclosed (an administrator may not reset a password) | no, if P39 is honoured |
| A10 | Setup and instance-administrator appointment/removal command shape, account identification, credential input, rerun behaviour, and interrupted runs | yes for the setup path |
| A11 | Whether session errors are distinguishable | yes for session error responses |
| A12 | Credential model: zero or many credentials, external-identity linking | yes for P25/T25 |
| A13 | Multi-factor authentication in the first release | no |
| A14 | Where the session record is read from and how it is cleaned up | no |
| A15 | Known-password change operation, confirmation, validation, errors, concurrent-session handling, idle reset, and audit (other-session revocation is fixed) | yes for credential change |
| A18 | Audit event set beyond confirmed actions, storage, retention, readers, full field set, atomic mechanism, and refused attempts (coupling and failed-write behaviour are fixed) | yes for audited access and recovery actions (ADR 0011) |
| A19 | Administrator session ending: one session or all, interface, confirmation, refusal reporting, whether another instance administrator's session may be ended, and audit storage/retention/readers (authority to end and the exclusion of password reset are fixed) | no |
| A20 | Credential length, encoding, lookup prefix; digest algorithm and comparison | yes (ADR 0004 prerequisite) |
| A21 | Revocation mechanism and HTTP revocation latency | yes (ADR 0003 prerequisite) |
| A22 | Origin keys, schemes/ports, normalisation/comparison, malformed detection, invalid-config behaviour | yes (with area 4) |
| A23 | Revocation closure propagation, close code and reporting, expiry-only case, and revalidation enforcement (30-second floor and revocation closure fixed) | yes (with area 4) |
| A24 | SSO proof-of-control method and outcome when a match lacks proof | yes before any SSO code |
| A25 | Whether a request exactly at the absolute or idle deadline is accepted | yes for the expiry boundary |
| A26 | Which authenticated uses reset the idle window | yes for idle-timeout behaviour |

*A16 was resolved by ADR 0012 — the handshake presents the session with the session cookie and no separate
ticket, and nothing travels in a URL. The remaining numbers are unchanged.*

1. **A1 — Cookie name, expiry, and synchronizer-token mechanics.** The literal cookie name after the
   `__Host-` prefix, the expiry attribute, and how the browser copy is refreshed; and the token's name, carrier,
   issuance, binding, rotation, lifetime, protected requests, and refusal (ADR 0012). Lifetime, the `__Host-`
   prefix, `SameSite=Lax`, `Path=/`, no `Domain`, and `Secure`/`HttpOnly` are confirmed (ADR 0004, ADR 0012).
2. **A2 — Registration conditions.** ADR 0012 excludes an email verification step. Still open: whether
   registration collects an email address at all, whether any other verification (operator approval or token) is
   required before signing in, and whether the user wants an operator closure as a future policy. ADR 0003 fixes
   setup gating and open registration afterwards; a closure would need explicit approval and is not part of the
   first release.
3. **A3 — Registration inputs.** Is a display name supplied, defaulted, or absent (Q3)? Is an email address
   collected? What else does the client send? The registration operation's request model waits for this, which
   is why it blocks the operation while the account outcome does not.
4. **A4 — Sign-in on registration.** Does registering sign the account in, or is sign-in a separate step? The
   registration response depends on the answer, so the operation is not final until it is given.
5. **A5 — Failure disclosure.** Is one generic failure required, or may the response distinguish an unknown
   username from a wrong password? Sign-in's response shape and error identifiers wait for this; registration's
   confirmed `UsernameAlreadyTaken` is unaffected.
6. **A6 — Concurrent sessions.** Several at once? A limit? Listing and ending them? Does sign-out end one or
   all?
7. **A7 — Password hashing and the remaining policy.** Argon2id and the accepted 12–128 character range are
   confirmed (ADR 0012). Open: whether the bounds count code points, bytes, or graphemes, any Unicode
   normalisation, composition rules, breach or common-password checks, the Argon2id parameters, the stored hash
   format, rehash-on-sign-in, the error wording, and where the policy is enforced.
8. **A8 — Rate-limit and trusted-proxy settings.** Thresholds and windows; keying by account, the established
   client source, or both; accepted range, default, and configuration keys; the refusal response; how many proxy
   hops are trusted and how the chain is walked; the forwarding header name or names honoured; how the trusted
   proxy or proxies are configured and named, their keys and defaults, what an absent configuration does, and
   what happens when the chain is ambiguous or a header is missing; whether the proxy or the application
   enforces each limit; and whether lockout, CAPTCHA, proof-of-work, or breach checks supplement the confirmed
   limits — for registration, sign-in, and invitation acceptance, each a separate configurable domain counting a
   trusted-proxy-established source (ADR 0003, ADR 0011, ADR 0014). The invitation policy the acceptance limit
   serves remains `01-product-domain.md` Q7's.
9. **A9 — Any non-self-service recovery and disclosure.** Self-service reset and self-service recovery are
   excluded (ADR 0012), and an instance administrator may never set, reset, or recover a password (ADR 0015).
   Open: whether any operator-assisted or other non-self-service recovery exists, how the absence is disclosed,
   and, if operator-assisted, which approved authority performs it.
10. **A10 — Bootstrap command shape and re-run behaviour.** ADR 0012 fixes an operator-run CLI action that
    creates the first administrator. Open: the command's name, flags, prompts, credential input, packaging, what
    happens when it is interrupted or rerun, and when it runs after setup completed. Promoting the first
    registrant is excluded by ADR 0003.
11. **A11 — Session error disclosure.** Distinguish absent, expired, and revoked sessions, or one unauthenticated
    outcome? The read-current-account response and the session error identifiers wait for the answer.
12. **A12 — Credential model.** May an account have no local password, or several credentials? How would a later
    external identity link without changing the account's identity?
13. **A13 — Multi-factor authentication.** Is a second factor in the first release at all?
14. **A14 — Session record reads and cleanup.** A PostgreSQL read per request, an in-process cache reconstructed
    from PostgreSQL and discarded at startup, or both, and how expired or revoked records are removed? Memory is
    never the only copy.
15. **A15 — Known-password change mechanics.** A signed-in account may change a password it knows (ADR 0013);
    on success every other session of the account is revoked while the session making the change stays valid,
    and each revoked session's connection closes (ADR 0015). Open: the operation's HTTP shape and UI placement,
    how the current and new credentials are presented, whether the current password is re-entered or the account
    re-authenticated, validation and error responses and wording, how concurrent sessions are treated, whether
    the current session's idle window resets, and whether the change is audited.
16. *A16 is resolved by ADR 0012 — the handshake presents the session with the session cookie and no separate
    ticket, and no credential travels in a URL. No question remains.*
17. *A17 is resolved by ADR 0003 — registration does not open before setup completes. No question remains.*
18. **A18 — Audit and authentication-event records.** Which events beyond the actions already confirmed are
    recorded — ADR 0003's administrator credential and session actions and ADR 0011's administrator access to
    current DM contents and previous versions, deletion of another member's server message, and server
    recovery — where, for how long, readable by whom, the full field set, and whether refused attempts are also
    recorded. ADR 0011 fixes the record rule for the four added actions (actor, affected resource, action, time;
    no content copy, credential, or session value); ADR 0014 fixes that each record is durable and survives a
    process restart; ADR 0015 fixes that the record is written as part of the action and the action fails if the
    record cannot be written. Storage, retention, readers, the remaining fields, and whether the coupling is one
    transaction or another atomic mechanism stay open.
19. **A19 — Administrator session ending.** ADR 0015 fixes that an instance administrator may end an account's
    session, that the action is audited without secrets and the ended session's connection closes immediately
    (ADR 0003, ADR 0014), and that the administrator may never set, reset, or recover a password. Open: whether
    one session or all of the account's sessions may be ended, the interface, the confirmation step, how a
    refusal is reported, whether another instance administrator's session may be ended, and the audit record's
    storage, retention, and readers.
20. **A20 — Credential length, encoding, and digest.** Length in characters, encoding, and whether the value
    embeds a lookup prefix or other structure; the digest algorithm, comparison rule, and at-rest encoding. The
    CSPRNG source and the ≥128-bit floor are confirmed (ADR 0004).
21. **A21 — Revocation mechanism and HTTP latency.** Whether revocation deletes the row or marks it revoked, how
    cleanup interacts with it, and how soon an HTTP request presenting a revoked session is refused.
22. **A22 — WebSocket origin configuration.** Configuration keys, permitted schemes and ports, the normalisation
    and comparison rule, how a malformed origin is detected and reported, and whether invalid configuration
    stops the process or only refuses handshakes. Trusted source, fail-closed, explicit enumeration with no
    wildcards, per-entry exact approval (each subdomain listed separately), and refusal of missing, empty,
    `null`, or malformed origins are confirmed (ADR 0004–0006); keys belong to area 6.
23. **A23 — Revocation closure, revalidation enforcement, and an expired-only session.** The 30-second
    revalidation floor (ADR 0012) and the closure of a revoked or ended session's connection without waiting for
    it, whether the connection is sending or receiving (ADR 0014), are confirmed. Open: whether an expired-only
    session closes its connection or has its next exchange refused, and if it closes whether a receive-only
    connection is treated the same, how the check is enforced, how a revocation reaches a live connection and
    which process performs the close, the close code and any reason text, how a client tells an intentional
    closure from a network failure, keepalive, and whether revalidation re-checks subscriptions.
24. **A24 — SSO proof of control.** Which method proves control of an existing account before linking a GitLab
    identity, and what happens when a username match lacks proof: refuse the sign-in, create a separate account,
    or report a collision.
25. **A25 — Session expiry boundary.** Is a request that arrives exactly at the 30-day absolute deadline, or
    exactly 7 days after the last authenticated use, accepted or refused? ADR 0012 fixes the durations and the
    idle-then-absolute precedence but not whether either boundary is inclusive. Neither choice may be presented
    as settled, and T11 follows the answer.
26. **A26 — Idle-reset events.** Which authenticated interactions count as "authenticated use" for the 7-day
    idle window: any authenticated HTTP request, only a state-changing request, a WebSocket handshake, an event
    delivery, or the 30-second revalidation? ADR 0012 says such use resets the idle window and never the
    absolute deadline, but not what counts; T11 and the session lifetime follow the answer.

## Dev plan

Stages are provisional. A1, A20, A21, A22, A23, A8, A10, A15, A18, and A24 gate the stages they touch, as do
A2, A3, and A4 for registration, A5 for sign-in, A11 for session error responses, A25 and A26 for the expiry
boundary and idle-reset events, A7 for the Argon2id parameters and password counting, and
`01-product-domain.md` Q2 for username rules; implementation starts only when the user asks for it separately, and
area 2 cannot become `active` until every open question above is answered. Amendments to earlier specs are not
required by this document.

1. Deployment setup: the operator-run command-line action ADR 0012 fixes, completing before public registration,
   creating the first administrator, logging the action, shipping no credential, and refusing a silent rerun;
   the command's name, flags, prompts, and credential input come from A10.
2. Account and credential storage: registration refused until setup completes, atomic account and credential
   creation, uniqueness refused at commit, Argon2id hashing with the 12–128 character policy (ADR 0012; A7
   supplies the parameters), no email verification, no membership created, no session material in the response,
   and the registration conditions and inputs A2, A3, and A4 settle.
3. Sign-in and session issuance: credential verification, one server-side session per successful sign-in, a
   credential generated by a CSPRNG with at least 128 bits of entropy (ADR 0004), the host-only `__Host-` cookie
   with `Secure`, `HttpOnly`, `SameSite=Lax`, `Path=/`, no `Domain`, and no URL carriage (ADR 0005, ADR 0012), with
   its literal name and expiry from A1, only a digest stored per A20, instance and account scope, and the
   failure disclosure A5 settles.
4. Session lifetime, sign-out, and revocation over HTTP: injected-clock 30-day absolute and 7-day idle limits
   (ADR 0012) with the boundary A25 settles and the idle-reset uses A26 settles, rotation on authentication, the
   page-issued synchronizer token while the cookie is `HttpOnly` (ADR 0005, ADR 0012; A1 supplies its mechanics),
   sign-out and revocation made effective for later requests, and the latency A21 sets.
5. WebSocket authentication with area 4: the session is authenticated during the handshake from the session
   cookie, with no separate ticket and nothing in a URL, and a post-handshake message is never an authentication
   step; an unauthenticated or unauthorized handshake is refused before the upgrade (ADR 0005, ADR 0006,
   ADR 0012). Origins come from explicit operator configuration where each entry approves only itself, and
   missing, empty, or unusable configuration and a missing, empty, `null`, or malformed `Origin` are refused
   (ADR 0004–0006; A22). The connection shares the HTTP session and revalidates at least every 30 seconds as a
   safety net; a revoked or ended session's connection is closed without waiting for that check (ADR 0014), and
   A23 settles the expiry-only case, the propagation mechanism, and the close reporting. No path may leave a
   receive-only connection honouring a dead session.
6. Rate limits: separate registration, sign-in, and invitation-acceptance counters, each counting a source
   established through the configured trusted proxy chain (ADR 0014), with the settings, defaults, header and hop
   rule, and refusal A8 settles, plus secret-free authentication event records. The record rule for ADR 0011's
   four audited actions is implemented where those actions live, and each record is durable and written with
   its action (ADR 0014, ADR 0015); A18 settles their storage, retention, readers, and remaining fields first.
7. Known-password change: the authenticated operation ADR 0013 confirms, whose session effect ADR 0015 fixes
   (every other session ends, the current one stays), with the current-password confirmation or
   re-authentication, validation and errors, and audit A15 settles. It creates no reset or recovery path.
8. Non-self-service account recovery: only if A9 is approved, with the action audited per ADR 0003 and
   ADR 0014. No administrator credential reset exists (ADR 0015); an administrator may only end sessions.
9. OIDC-compatibility guard: verify P25 and P26 hold (an account without a local password, credential-agnostic
   session issuance) and that nothing can link on a username match alone (A24). No OIDC endpoint, configuration
   key, or dependency is added.
