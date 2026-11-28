# 0006 Handshake-time authentication and explicit subdomain approval

- **Status:** superseded by 0016 (accepted 2026-11-27; kept for rationale)
- **Supersedes:** none

## Context

ADR 0003 fixed that a WebSocket connection is authenticated and its request origin checked, and left how the
handshake presents the session credential open (A16). ADR 0004 fixed that the approved origins come from trusted
operator configuration and that a missing or empty list fails closed. ADR 0005 fixed that neither the session
credential nor any handshake ticket travels in a URL, that a handshake without a usable `Origin` is refused, and
that approved origins are listed explicitly with no wildcard entries.

Two questions in that area were still unsettled, and each had a provisional reading that the user has now
settled:

1. **When the session is authenticated.** ADR 0005 listed the first message after the handshake as one candidate
   for that presentation, and `02-authentication-and-sessions.md` (A16) lists "first message" among its
   candidates too. Read that way, the handshake itself would be unauthenticated: the server accepts the
   connection, then waits for a message to decide who the connection belongs to. The user approved settling it
   the other way: the session is authenticated during the handshake, a first message is not an authentication
   step, and an unauthenticated or unauthorized handshake is refused.
2. **Whether a listed origin approves its subdomains.** ADR 0005 required every approved origin to be its own
   explicitly listed entry with no wildcard or subdomain pattern, but left "exact-versus-subdomain matching"
   open (A22). An entry for `example.com` could still have been read as approving `app.example.com`. The user
   approved that a listed origin approves only itself, and that each subdomain origin is listed explicitly.

Both constrain the specification and the implementation, so they are recorded here in the same change that adds
them to `AGENTS.md` and to the ADR index in `docs/README.md`.

This record is not a detailed specification. It fixes that authentication happens at the handshake and that
origin matching is per-origin, and leaves the mechanism — the cookie, a header, or a subprotocol token, and any
ticket protocol — open and listed below. It authorizes no implementation; the full specification set must be
completed and reviewed first. The specifications are not edited in this change:
`02-authentication-and-sessions.md` cites ADR 0003 to ADR 0005 for A16 and A22, and will be corrected against
this record, including its candidate list and acceptance wording, in a later, separately approved specification
pass.

### Relationship to ADRs 0003, 0004, and 0005

ADR 0003, ADR 0004, and ADR 0005 remain accepted and are not superseded. Where they left an item open, this
record narrows it; it does not rewrite their decisions, change a constraint any of them fixed, or close anything
they left open that is not named here. In particular, ADR 0005's exclusion of URLs from credential transport
stands unchanged and applies to every mechanism still open here. Per `docs/README.md`, accepted ADRs are not
edited in place, so 0003 to 0005 keep their wording and this record carries the refinement.

| Earlier record left open | This record decides | Still open |
| --- | --- | --- |
| The handshake's credential presentation, with a first message listed as a candidate (A16, ADR 0003, ADR 0005) | The session is authenticated during the handshake; a first message is never an authentication step; an unauthenticated or unauthorized handshake is refused before the connection is upgraded | Which handshake-time mechanism presents the credential (cookie, header, or subprotocol), whether a ticket is used, and its format, lifetime, revocation, and single-use rule |
| Whether a listed origin approves its subdomains, recorded as exact-versus-subdomain matching (A22, ADR 0004, ADR 0005) | Each entry approves exactly the origin it names; a subdomain is approved only by its own entry | Configuration keys, permitted schemes and ports, the normalisation and comparison rule, how a malformed origin is detected and reported, and whether invalid configuration stops the process |

The session digest algorithm and comparison rule, session lifetime and sliding renewal, the revocation mechanism
and its HTTP latency, the WebSocket revalidation interval and enforcement mechanism, the CSRF defence, rate
limits, deployment setup, SSO linking, and audit storage and readers are untouched by this record and stay open
exactly as ADR 0003 to ADR 0005 left them.

For `02-authentication-and-sessions.md`, these decisions narrow two open questions without closing them: A16
(the presentation is a handshake-time one; the mechanism stays open) and A22 (matching is per-origin; the
comparison rule stays open).

## Decision

### The session is authenticated during the WebSocket handshake

- A WebSocket connection is authenticated as part of the handshake. The session credential, or a short-lived
  handshake ticket obtained in its place, is presented in the handshake request and validated before the
  connection is upgraded.
- A handshake that presents no credential, or a credential that is invalid, expired, or revoked, is refused.
  The connection is not established, so there is no authenticated state to reach later.
- A message sent after the handshake is never an authentication step. The server accepts no connection on the
  understanding that its first message will identify the session, and no handler waits on such a message before
  treating the connection as authenticated.
- Authentication and the origin check are both required, and both happen before the upgrade. A handshake that
  presents a valid credential from an unapproved origin is refused under ADR 0003 to ADR 0005; this record adds
  no new exception to that.
- The mechanism that presents the credential at the handshake is open (A16): the session cookie, a request
  header, or a subprotocol token, with or without a ticket obtained beforehand. Whatever it is, it obeys ADR
  0005: no credential or ticket in the URL, query string, fragment, or any other referrer-leaking location.
- How a refused handshake reports itself — the HTTP status and any error body — is open (API shapes belong to
  area 5). Credential and origin refusals share that one reporting decision.
- Rationale: the handshake is the only point where a connection can be refused before any application traffic
  reaches it, and the only one where the browser supplies authentication material on its own. A first-message
  scheme accepts the connection first and authenticates second, so an unauthenticated connection occupies server
  resources and needs its own timeout and state machine, and every refusal becomes a protocol error on an
  already-open channel. It also splits authentication across two layers: the handshake stops being the security
  boundary, and every consumer of the connection has to know whether authentication has happened yet. Doing it
  at the handshake keeps a refused connection identical to a refused HTTP request and leaves one authenticated
  state to reason about.

### A listed origin approves only itself

- An approved-origin entry approves exactly the origin it names: its scheme, host, and port. It grants nothing
  to a host that merely resembles or contains that host.
- A subdomain is approved only by an entry naming that subdomain's own origin. Listing `example.com` does not
  approve `app.example.com`, and listing `app.example.com` does not approve `example.com` or
  `staging.app.example.com`.
- This holds with ADR 0005's rule that each origin is its own entry and no wildcard or subdomain pattern is
  accepted: the entry list is the whole approved set, and there is no second, implied set beneath each entry.
- Configuration keys, the permitted schemes and ports, the normalisation applied before comparison, how a
  malformed origin is detected and reported, and whether invalid configuration stops the process are open
  (A22; configuration surface belongs to area 6).
- Rationale: implicit subdomain approval is a wildcard by another name. An operator who lists their public host
  has not thereby vouched for every host a DNS record or a future deploy can add beneath it — a shared-hosting
  sibling, a staging copy left with test accounts, or a host an attacker stands up under the same parent. It
  also makes the approved set unknowable without resolving DNS, so a test can no longer assert what the check
  accepts. Exact entries keep the approved set equal to the configuration file and keep each approval a
  deliberate act.

## Options considered

### Authentication: handshake-time, first message, or both

Authenticating on the first message is the pattern that grows out of a shared protocol, where the same
transport carries an `authenticate` frame, and it needs no credential in the handshake. It accepts an
unauthenticated connection, so it needs an authentication timeout, a per-connection state, and a policy for
what an unauthenticated connection may do before then — all of which the handshake-time choice avoids by never
creating that state. Refusals also move from the handshake into the message stream, where the client must decode
them instead of seeing a failed connection. Allowing both (a handshake credential, with a first-message fallback)
keeps the first-message path's complexity and adds a second way in, so a test must cover both and a
misconfiguration can silently fall through to the weaker one. Handshake-time authentication alone was chosen:
it refuses early, keeps one security boundary, and needs no state for a connection that has not authenticated.
The mechanism that carries the credential stays open with area 4.

### Origin matching: exact entries, implicit subdomains, or suffix matching

Implicit subdomain approval turns one entry into approval for an unbounded set the operator did not enumerate,
which is the wildcard ADR 0005 rejected, only quieter. Suffix matching on the host string is worse: it approves
`notexample.com` for an entry of `example.com` unless the comparison is written carefully, and a dot-boundary
comparison still approves the whole subtree the operator never named. Exact entries were chosen. The cost is one
entry per host, including each staging and preview host, and a subdomain deployment that forgets its own entry
fails closed and visibly instead of working by accident.

## Consequences

Easier:

- A connection that exists is authenticated, so no handler, subscription, or delivery path needs an
  "unauthenticated socket" branch.
- Refusal is uniform: a bad credential, a revoked session, and an unapproved origin all end at the handshake,
  where the response is an HTTP-shaped error rather than a protocol message.
- The approved-origin set equals the configured entries, so a test can assert exactly which hosts are accepted
  and the answer does not depend on DNS.
- Excluding the first message removes one credential presentation the specification would otherwise have had to
  define and test, and removes one more place a credential could reach a message body or a log.

Harder:

- The specification must choose a handshake mechanism that a browser can actually use. The browser `WebSocket`
  API sends cookies and names subprotocols but sets no arbitrary request header, so a header-carried credential
  needs a client that can set one, and a ticket-carried value has to reach the handshake through the cookie or
  the subprotocol list.
- Every deployment that serves the frontend from a subdomain must list each such origin, and a host added later
  is refused until it is configured.
- A ticket, if the specification chooses one, must now be fetched over HTTP before the handshake and presented
  without touching the URL, so its lifetime must cover the gap between fetch and connect, where a first-message
  scheme would have let it wait until the message arrived.
- A non-browser client cannot fall back to authenticating on its first message either: it needs the same
  handshake-time mechanism and an approved `Origin`, exactly as ADR 0005 already recorded.

Adopted improvements, approved with these decisions:

- The session is authenticated during the WebSocket handshake, and an unauthenticated or unauthorized handshake
  is refused.
- A first message is never an authentication step.
- A listed origin approves only itself; each subdomain origin is listed explicitly.

Prerequisites before implementing the affected areas:

- The handshake's presentation mechanism, whether a ticket is used, and any ticket's format, lifetime,
  revocation, and single-use rule (A16) must be specified with area 4's delivery rules before real-time
  authentication is implemented.
- The origin configuration keys, permitted schemes and ports, normalisation and comparison rule, and
  malformed-origin reporting (A22) must be specified before the origin check is implemented.
- The refusal response for a rejected handshake must be specified with area 5's API shapes before real-time
  authentication is implemented.

Deferred:

- Nothing new is deferred. GitLab SSO, administrator-initiated credential reset and session revocation, and
  federation identity mapping remain deferred exactly as ADR 0003 and ADR 0004 record them.

Not decided by this record; do not infer them from it:

- How the handshake presents the session credential: the cookie, a request header, a subprotocol token, or a
  combination; whether a ticket is used; and any ticket's format, lifetime, revocation, and single-use rule.
- The status code and error body returned when a handshake is refused, and whether the refusal distinguishes a
  missing credential from a revoked session or an unapproved origin.
- The origin configuration keys, permitted schemes and ports, the normalisation and comparison rule, how a
  malformed origin is detected and reported, and whether invalid configuration stops the process.
- Everything ADR 0003 to ADR 0005 already listed as open and this record does not name: the digest and
  comparison rule, session lifetime and sliding renewal, the revocation mechanism and its HTTP latency, the
  credential's length and encoding, the remaining cookie settings, the CSRF defence, the WebSocket revalidation
  interval and enforcement mechanism, rate-limit settings, the bootstrap mechanism, SSO details, audit
  mechanics, account recovery, password policy, API shapes, configuration file format, package names, and
  deployment topology.
