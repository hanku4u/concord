# 0004 Session credential, origin, and cookie hardening

- **Status:** superseded by 0016 (accepted 2026-11-27; kept for rationale)
- **Supersedes:** none

## Context

ADR 0003 fixed that a session is a server-side, revocable record whose opaque credential travels in a browser
cookie, with only a digest stored, and that an authenticated WebSocket handshake checks the request's origin.
It left the credential's format, length, and generation source open, the approved-origin list and how it is
derived open, and the cookie's settings open. The proposed specification
`02-authentication-and-sessions.md` records those as A20, A22, and A1.

A security review of that draft raised three hardening gaps and the user approved closing them for the first
release:

1. The session credential's strength was unstated. The user approved high-entropy random credentials drawn
   from a cryptographically secure random generator, with at least 128 bits of entropy as the recommended
   minimum.
2. The approved WebSocket origins had no trusted source. The user approved taking them from operator-controlled
   configuration, or from a trusted configured base URL, and failing closed when that configuration is missing
   or empty rather than deriving the list from the request.
3. The session cookie's flags were unstated. The user approved making `Secure` and `HttpOnly` mandatory.

They constrain the specification and the implementation, so they are recorded here in the same change that
adds them to `AGENTS.md` and to the ADR index in `docs/README.md`.

This record is not a detailed specification. It fixes three constraints and leaves the remaining mechanics —
credential length and encoding, the digest, the origin comparison rule and configuration keys, and every cookie
setting other than `Secure` and `HttpOnly` — open and listed below. It authorizes no implementation; the full
specification set must be completed and reviewed first. The specifications are not edited in this change:
`02-authentication-and-sessions.md` cites ADR 0003 for A1, A20, and A22, and will be corrected against this
record in a later, user-approved specification pass.

The review also noted that the draft assumes an audit record is written as part of the action it describes
(P41) and is append-only from the application's side (P42). Those remain proposals in
`02-authentication-and-sessions.md`, conditional on the user's approval. This record neither approves nor
closes them.

### Relationship to ADR 0003

ADR 0003 remains accepted and is not superseded. Where it left a setting open, this record narrows it; it does
not rewrite the decision, change any constraint 0003 fixed, or close anything 0003 left open that is not named
here. Per `docs/README.md`, accepted ADRs are not edited in place, so `0003-authentication-security.md` keeps
its wording and this record carries the refinement.

| ADR 0003 left open | ADR 0004 decides | Still open |
| --- | --- | --- |
| The credential's format, length, and generation source | Generation from a CSPRNG; at least 128 bits of entropy | Length in characters, encoding, and whether the value embeds a lookup prefix (A20) |
| The approved-origin list and how it is derived | Operator-controlled configuration or a configured base URL; never the request; missing or empty fails closed | Configuration keys, accepted values, and the comparison rule (A22) |
| The cookie's name, `HttpOnly`, `Secure`, `SameSite`, domain, path, and expiry | `Secure` and `HttpOnly` are always set | Name, `SameSite`, domain, path, expiry, and the CSRF defence (A1) |

The session digest algorithm and comparison rule, session lifetime and sliding renewal, the revocation
mechanism and its HTTP latency, the WebSocket revalidation interval and enforcement mechanism, rate limits,
deployment setup, SSO linking, and audit storage and readers are untouched by this record and stay open exactly
as ADR 0003 left them.

For `02-authentication-and-sessions.md`, these decisions narrow three open questions without closing them: A1
(cookie settings: `Secure` and `HttpOnly` are fixed), A20 (a CSPRNG and an entropy floor are fixed), and A22 (the
source and the fail-closed rule are fixed).

## Decision

### Session credentials: CSPRNG output with at least 128 bits of entropy

- A session credential is generated from a cryptographically secure random number generator (CSPRNG). Its
  value is independent of the account, the instance, the time, and every other predictable input.
- It carries at least 128 bits of entropy. The user approved 128 bits as the recommended minimum; the first
  release treats that figure as the floor, and a credential below it does not meet this decision.
- The value is never logged, never placed in a URL or referrer-leaking location, and never stored verbatim;
  only its digest is stored (ADR 0003).
- Length in characters, encoding (for example hex or base64url), and whether the value embeds a lookup prefix
  or other structure are open (A20), as is the digest algorithm and the comparison rule.
- Rationale: the credential is a bearer value, so its entropy is the whole of its guessing resistance. A
  general-purpose pseudo-random source can be predicted from its seed or from earlier output, and a value
  derived from the account or the clock is guessable from data the attacker already has. 128 bits is far beyond
  what any online or offline search can reach for a single deployment while staying cheap to generate.

### WebSocket origins: trusted configuration only, and fail closed

- The instance's approved origins are a set that the operator configures, or a set derived from a canonical
  base URL the operator configures. Both are trusted, operator-controlled inputs.
- The approved list is never derived from the request: not from the `Origin` header itself, not from `Host`,
  `X-Forwarded-Host`, `Referer`, or any other request-supplied value. Reflecting the presented origin, or
  comparing it against a request header, makes the check approve whatever the caller sent and is excluded.
- When the configuration is missing, empty, or unusable, the check fails closed: handshakes are refused. An
  absent configuration never means "approve everything".
- The origin check stays in addition to cookie protection; it does not replace the CSRF defence or any cookie
  attribute (ADR 0003).
- Configuration keys, accepted values (multiple origins, wildcards, subdomains, schemes, ports), the comparison
  rule for normalising an origin, and whether a missing configuration refuses to start the process or serves
  HTTP while refusing handshakes are open (A22; configuration surface belongs to area 6). The WebSocket
  revalidation interval and enforcement mechanism remain open as well.
- Rationale: a browser attaches the session cookie to a cross-site WebSocket handshake, so the origin check is
  what separates the deployment's own frontend from a hostile page. A list read from the request is not a check
  at all, and a check that silently permits everything when unconfigured turns a deployment mistake into an
  open door. Failing closed makes the mistake visible instead.

### Session cookie: `Secure` and `HttpOnly` are always set

- Every response that sets the session cookie sets `Secure` and `HttpOnly` on it. Neither is optional, and
  neither is dropped to accommodate a deployment or a client.
- `Secure` keeps the credential off plain-HTTP requests, where a network observer could read it. `HttpOnly`
  keeps it out of reach of injected script, so an XSS flaw cannot read the session value directly. The two flags
  close different exposures and one does not substitute for the other.
- The cookie's name, `SameSite`, domain, path, expiry, and `__Host-` prefixing are open, as is the CSRF defence
  (A1).
- Rationale: the credential is long-lived and bearer-style, so anything that reads it or intercepts it in clear
  text becomes the account. The flags are cheap for the browser to enforce and cost the application nothing,
  while leaving them to a framework default or a deployment choice leaves the exposure to chance.

## Options considered

### Session credential: CSPRNG output versus UUID, counter, or derived value

A version-4 UUID is random and widely available, but carries 122 bits of entropy and spends six of them on
version and variant bits, so it sits below the approved floor unless more randomness is added. A monotonic
counter or a value derived from the account, the instance, or the issue time is compact and easy to index but
guessable from data an attacker may already hold, and it makes one leaked credential narrow the search for the
next. CSPRNG output with at least 128 bits of entropy was chosen. A self-contained signed token remains
excluded by ADR 0003's revocability rule.

### Approved origins: configured list vs request-derived vs cookie attributes only

Deriving the approved origin from the request — reflecting `Origin` or trusting `Host` — is the least
configuration and the weakest check: the caller controls those values, so the check approves every caller.
Relying on cookie attributes alone leaves the handshake unprotected when the deployment's origins and cookie
settings do not line up, and gives the application nothing it can test (ADR 0003 already excluded that).
Operator-controlled configuration, or a configured canonical base URL, was chosen. It moves the decision to the
person who knows the public origin, and it can be tested without a live deployment.

### Missing origin configuration: fail open, warn, or fail closed

Failing open keeps a misconfigured instance usable and is exactly the hole the check exists to close; a warning
in a log that no one reads does not change that. Failing closed refuses real-time connections until the
operator supplies the list, which is the intended consequence of an incomplete configuration. Failing closed
was chosen. Whether that also stops the process is left to the specification.

### Cookie flags: mandatory, framework defaults, or `Secure` only

Framework defaults vary by version and environment, so the same code can ship a session cookie without
`HttpOnly` or without `Secure`. `Secure` alone still lets injected script read the credential, which defeats the
CSRF reasoning built on it. Mandatory `Secure` and `HttpOnly` were chosen, with the remaining attributes left
open so the lifetime and CSRF work can still choose them.

## Consequences

Easier:

- Credential strength is a number a test can assert (CSPRNG source, entropy floor) instead of an assumption
  spread across the session code.
- The origin check has one trusted input, so a hostile page cannot influence it and a missing configuration
  cannot silently open the instance.
- The session value cannot be read by script or sent over plain HTTP, which narrows what an XSS flaw or a
  network observer gains.
- Specifications have a fixed floor for three settings that previously could drift during implementation.

Harder:

- Any deployment that serves sign-in over plain HTTP cannot hold a working session cookie, because the browser
  will not send a `Secure` cookie over an insecure origin. TLS becomes a deployment requirement, and the
  termination point is area 6's to specify. Whether loopback development origins (which browsers treat
  differently) are supported is also area 6's.
- The operator must supply the approved origins (or the base URL) before real-time chat works, and a wrong list
  refuses legitimate clients. The failure must be reported clearly enough to be fixed.
- A deployment behind a reverse proxy must configure its public origin rather than infer it. Inferring from
  forwarded headers is excluded, which removes a convenience some setups rely on.
- `HttpOnly` removes any JavaScript path to the credential. The frontend must rely on cookie transport plus the
  CSRF defence that A1 still has to choose, rather than reading a token.

Adopted improvements, approved with these decisions:

- Session credentials generated by a CSPRNG with at least 128 bits of entropy.
- WebSocket approved origins taken from trusted operator configuration, with fail-closed behaviour when it is
  missing or empty.
- Mandatory `Secure` and `HttpOnly` on the session cookie.

Prerequisites before implementing the affected areas:

- The credential's length and encoding, and the digest algorithm and comparison rule (A20), must be specified
  before session issuance is implemented.
- The session lifetime, the remaining cookie settings, and the CSRF defence (A1) must be specified before
  sessions are implemented.
- The origin configuration keys, accepted values, comparison rule, and the behaviour on a missing
  configuration (A22) must be specified before real-time authentication is implemented.

Deferred:

- Nothing new is deferred. GitLab SSO, administrator-initiated credential reset and session revocation, and
  federation identity mapping remain deferred exactly as ADR 0003 records them.

Not decided by this record; do not infer them from it:

- The session credential's length in characters, encoding, any internal structure or lookup prefix, the digest
  algorithm, the comparison rule, and the at-rest encoding.
- Session lifetime: absolute duration, any idle timeout, and whether the lifetime slides; and the revocation
  mechanism and its latency.
- The cookie's name, `SameSite`, domain, path, expiry, `__Host-` prefixing, and the CSRF defence.
- Which origins an operator approves, the configuration keys and accepted values for them, the comparison rule
  that normalises an origin, and whether a missing configuration stops the process or only refuses handshakes.
- The WebSocket revalidation interval and whether revocation closes the connection or refuses its next
  exchange.
- How audit records are written: the draft's same-transaction (P41) and append-only (P42) assumptions remain
  proposals in `02-authentication-and-sessions.md`, along with audit storage, retention, and readers.

Everything ADR 0003 already listed as open and this record does not name also stays open: rate-limit settings,
the bootstrap mechanism, SSO details, account recovery, password policy, API shapes, configuration file format,
package names, and deployment topology.
