# 0005 Credential transport, origin strictness, and CSRF hardening

- **Status:** superseded by 0016 (accepted 2026-11-27; kept for rationale)
- **Supersedes:** none

## Context

ADR 0003 fixed that a session is a server-side, revocable record whose opaque credential travels in a browser
cookie, and that an authenticated WebSocket handshake checks the request's origin. ADR 0004 fixed the credential's
generation source and entropy floor, the trusted source of the approved origins with a fail-closed rule, and
mandatory `Secure` and `HttpOnly` on the session cookie. Between them they left open how the WebSocket handshake
presents the session credential (A16), which origin values are accepted, including wildcards and subdomains
(A22), and which CSRF defence applies (A1).

A further security review of `02-authentication-and-sessions.md` raised four gaps, and the user approved
closing them for the first release:

1. Where session material may travel was unstated for the handshake. The browser `WebSocket` API cannot set
   arbitrary request headers, so short-lived tickets passed as query parameters are a common way to authenticate
   a handshake. The user approved that neither a session credential nor a handshake ticket ever appears in a URL.
2. A handshake that presents no usable `Origin` had no rule. ADR 0003 and ADR 0004 refuse an unapproved origin
   and refuse every handshake when the approved list is missing, but neither says what happens when a request
   sends no origin at all. The user approved refusing it.
3. Wildcard approved origins were still an open accepted value. The user approved disallowing them: approved
   origins are listed explicitly.
4. The CSRF defence had no relationship to `HttpOnly`. A defence that reads the session cookie from JavaScript
   and echoes it back either forces `HttpOnly` off or pushes the same value into a second, script-readable
   channel, which undoes ADR 0004. The user approved requiring a defence that stays effective while the cookie
   remains `HttpOnly`.

They constrain the specification and the implementation, so they are recorded here in the same change that adds
them to `AGENTS.md` and to the ADR index in `docs/README.md`.

This record is not a detailed specification. It fixes four constraints and leaves the mechanics — the handshake's
presentation mechanism and any ticket protocol, the origin configuration keys and comparison rule, what counts as
a malformed origin, and the CSRF method itself — open and listed below. It authorizes no implementation; the full
specification set must be completed and reviewed first. The specifications are not edited in this change:
`02-authentication-and-sessions.md` cites ADR 0003 and ADR 0004 for A1, A16, and A22, and will be corrected
against this record — including its acceptance wording — in a later, separately approved specification pass.

### Relationship to ADRs 0003 and 0004

ADR 0003 and ADR 0004 remain accepted and are not superseded. Where they left a setting open, this record
narrows it; it does not rewrite their decisions, change a constraint either fixed, or close anything they left
open that is not named here. Per `docs/README.md`, accepted ADRs are not edited in place, so 0003 and 0004 keep
their wording and this record carries the refinement.

| Earlier record left open | This record decides | Still open |
| --- | --- | --- |
| How the handshake presents the session credential (A16, ADR 0003) | No session credential or handshake ticket appears in a URL, query string, fragment, or other referrer-leaking location | The mechanism (cookie, header, subprotocol, or first message), whether a ticket is used, and its format, lifetime, and single-use rule |
| Accepted origin values, including wildcards and subdomains (A22, ADR 0004) | Every approved origin is listed explicitly; wildcard entries are not accepted | Configuration keys, permitted schemes and ports, exact-versus-subdomain matching, the normalisation and comparison rule, and whether invalid configuration stops the process |
| The origin check's treatment of the presented origin (ADR 0003, ADR 0004) | A handshake with a missing, empty, `null`, or malformed `Origin` is refused | How a malformed origin is detected, the close code or error returned, and how the refusal is reported |
| The CSRF defence (A1, ADR 0003, ADR 0004) | The defence stays effective without JavaScript reading the `HttpOnly` session cookie; `HttpOnly` is never relaxed for it | Which defence applies, how its token is issued, carried, rotated, and validated, and the cookie's `SameSite` setting |

The session digest algorithm and comparison rule, session lifetime and sliding renewal, the revocation mechanism
and its HTTP latency, the WebSocket revalidation interval and enforcement mechanism, rate limits, deployment
setup, SSO linking, and audit storage and readers are untouched by this record and stay open exactly as ADR 0003
and ADR 0004 left them.

For `02-authentication-and-sessions.md`, these four decisions narrow three open questions without closing them:
A1 (the CSRF defence must work with `HttpOnly`), A16 (the handshake's presentation excludes URLs), and A22
(wildcards are disallowed and a handshake without a usable origin is refused).

## Decision

### No session credential or handshake ticket in a URL

- The session credential travels only in the session cookie on HTTP requests (ADR 0003, ADR 0004). It never
  appears in a URL: not in the path, the query string, the fragment, or any other location a browser, proxy, or
  server records.
- Whatever the WebSocket handshake presents to authenticate the session (A16) is subject to the same rule. A
  short-lived ticket is one candidate for that presentation; if the specification chooses one, the ticket value
  never appears in the handshake URL. It is never a query parameter or path segment, and it is never logged.
- The credential, and any ticket, are never placed anywhere that a `Referer` header, browser history, proxy log,
  or server access log would carry them.
- The presentation mechanism, any ticket's format and lifetime, and whether a ticket is single-use are open
  (A16; the decision belongs with area 4).
- Rationale: URLs are recorded by the browser, every proxy on the path, and the server's own access log, and they
  leak onward through `Referer` and through users pasting links. The credential is bearer-style, so one recorded
  copy is a working session for whoever reads the log. Keeping it in the cookie and out of the URL makes
  "a session value in a log" impossible by construction rather than by redaction.

### Refuse a handshake without a usable `Origin`

- An authenticated WebSocket handshake whose `Origin` header is absent, empty, the literal `null`, or not a
  single well-formed serialized origin is refused. It is refused even when the approved-origin configuration is
  present and valid.
- This refusal is separate from, and in addition to, the refusals ADR 0003 and ADR 0004 already require: an
  origin that is not on the approved list is refused, and every handshake is refused when the approved list is
  missing, empty, or unusable.
- The three rules compose: a handshake is accepted only when the configuration supplies an approved list, the
  request presents exactly one well-formed origin, and that origin is on the list.
- How a malformed origin is detected, the close code or error returned, and whether the refusal is reported to
  the operator are open (A22).
- Rationale: an approval check answers "is this origin on the list?" A request that presents nothing to compare
  cannot be approved, and the tempting shortcut — treating a missing `Origin` as "no browser restriction
  applies" so that non-browser clients keep working — turns a stripped header, an old client, or a crafted
  request into a bypass of the only check that separates the deployment's frontend from a hostile page. One
  explicit rule keeps the check total.

### Approved origins are listed explicitly; no wildcards

- Each approved origin is configured as its own entry, naming its scheme, host, and port. There is no wildcard
  entry: no `*`, no `*.example.com` or other subdomain pattern, no scheme or port wildcard, and no entry that
  approves every origin.
- A subdomain is approved only by listing that subdomain's origin explicitly. The `null` origin is refused at
  the handshake under the rule above, so it is not an accepted configured value.
- Configuration that contains a wildcard entry is invalid. Whether invalid configuration stops the process or
  only refuses handshakes is open (A22; configuration surface belongs to area 6), but it never widens the
  approved set.
- Configuration keys, the permitted schemes and ports, whether an entry matches only its exact origin, and the
  normalisation and comparison rule are open (A22).
- Rationale: a wildcard converts one configuration shortcut into approval for every origin beneath it, including
  a compromised sibling subdomain, a stale staging host, or a hostile host on a shared parent domain. The
  approved list exists to name the origins the operator actually trusts, and enumeration keeps it that size.

### The CSRF defence works without JavaScript reading the `HttpOnly` cookie

- The CSRF defence must be effective while the session cookie keeps `HttpOnly` (ADR 0004). It must not require
  JavaScript to read the session cookie.
- `HttpOnly` is never dropped, relaxed, or duplicated by a script-readable copy of the session credential in
  order to make a CSRF defence work.
- A defence meets this rule if it works with a value JavaScript can obtain without reading the session cookie —
  such as a separate token the server issues to the page — or with no page-readable token at all, such as an
  origin or fetch-metadata check, or a combination of these. Which one applies is open (A1).
- The cookie's `SameSite` setting stays open (A1). A setting there may support the chosen defence, but it is not
  a substitute for one: it is browser behaviour the application cannot observe, test, or rely on across clients,
  the same reasoning ADR 0003 used for relying on cookie attributes for the origin check.
- Rationale: `HttpOnly` was approved so an injected script cannot read the credential. A double-submit scheme
  that reads the session cookie from JavaScript and echoes it either forces `HttpOnly` off or hands the same
  value to script through a second channel, so the CSRF defence would silently undo the cookie hardening it is
  supposed to accompany. Requiring the defence to work without that read keeps both properties.

## Options considered

### Handshake credential presentation: URL ticket vs header, subprotocol, or first message

A ticket in the query string is the common workaround because the browser `WebSocket` API cannot set arbitrary
request headers, and it is the easiest to implement. It is also recorded in browser history, proxy logs, server
access logs, and `Referer` headers, which turns every log reader into a potential session holder. A value in a
request header, a subprotocol token, the first message after the handshake, or the cookie itself avoids that,
at the cost of a mechanism the specification must define and of accepting that a browser-driven handshake cannot
set a custom header. Excluding URLs was chosen; which of the remaining mechanisms applies stays open with area 4.

### Missing `Origin`: implicitly unapproved, exempt, or explicitly refused

A naive allowlist comparison already refuses a missing origin, but implementations that want non-browser clients
to work tend to special-case the absence as "not a browser, skip the check", and proxies and old clients can drop
the header. Exempting absence therefore creates a bypass that looks like support. Treating it implicitly is the
same outcome as refusal but leaves the rule unstated, so a later implementation can quietly reintroduce the
exemption. An explicit refusal was chosen, with the cost that a non-browser client without an origin needs a
separately approved mechanism, which the first release does not have.

### Origin values: wildcards, regular expressions, or explicit enumeration

A wildcard or a regular expression makes a large set of hosts one configuration line, and an over-broad pattern
is easy to write and hard to notice. Each also approves hosts the operator did not consider — a decommissioned
subdomain, a shared-hosting sibling, or a host an attacker can stand up under a parent domain. Explicit
enumeration was chosen. It costs an entry per origin, including staging and preview hosts, and it makes a
mistyped origin a visible failure rather than a silent widening.

### CSRF: double-submit from the session cookie, a separate token, or `SameSite` only

Double-submit validation that reads the session cookie needs JavaScript access to a value `HttpOnly` exists to
hide. `SameSite` alone is a browser default that varies by client and cannot be asserted by the application.
A separate token issued to the page, or a check that needs no page-readable token, keeps `HttpOnly` intact and
remains testable. Working without JavaScript access to the session cookie was chosen; the specific method and
token mechanics stay open.

## Consequences

Easier:

- "Session material never appears in a log or a URL" is a property tests can assert against the request line and
  the access log, instead of a redaction rule to maintain.
- Handshake refusal has one total rule: missing configuration, missing or malformed origin, and unapproved
  origin all refuse, so no branch silently approves.
- Configuration can reject a wildcard entry when it loads, so an over-broad origin list fails visibly.
- The CSRF choice is narrowed to mechanisms compatible with `HttpOnly`, so the frontend never needs a
  JavaScript path to the session credential.

Harder:

- A browser-driven handshake cannot use a custom header, so the specification must choose among the cookie, a
  subprotocol token, and a first message, and define how each is validated.
- Operators must enumerate every origin, including staging and preview hosts. A wildcard they could have written
  in one line is now an invalid entry that must be expanded.
- The first release has no way to authenticate a non-browser WebSocket client that cannot send `Origin`; adding
  one needs its own approved mechanism.
- The CSRF defence needs its own token issuance, transport, rotation, and validation, or a fetch-metadata check,
  rather than the shorter double-submit read of the session cookie.
- Any choice of a query-string ticket is now excluded and must be made with area 4's delivery rules instead.

Adopted improvements, approved with these decisions:

- Session credentials and handshake tickets never travel in URLs.
- Handshakes with a missing, empty, `null`, or malformed origin are refused.
- Approved origins are enumerated explicitly, with wildcards disallowed.
- The CSRF defence must stay effective without JavaScript reading the `HttpOnly` session cookie.

Prerequisites before implementing the affected areas:

- The handshake's presentation mechanism, and any ticket's format, lifetime, and single-use rule (A16), must be
  specified with area 4's delivery rules before real-time authentication is implemented.
- The origin configuration keys, permitted schemes and ports, malformed-origin detection, and the normalisation
  and comparison rule (A22) must be specified before the origin check is implemented.
- The CSRF method, its token issuance and validation, and the cookie's `SameSite` setting (A1) must be specified
  before sessions are implemented.

Deferred:

- Nothing new is deferred. GitLab SSO, administrator-initiated credential reset and session revocation, and
  federation identity mapping remain deferred exactly as ADR 0003 and ADR 0004 record them.

Not decided by this record; do not infer them from it:

- How the handshake presents the session credential, whether a ticket is used, and any ticket's format, lifetime,
  revocation, and single-use rule; how a handshake is authenticated when the browser cannot set a header.
- The origin configuration keys, the permitted schemes and ports, whether an entry matches only an exact origin,
  how a malformed origin is detected and reported, and the normalisation and comparison rule.
- Whether invalid origin configuration stops the process or only refuses handshakes; the refusal response and
  close codes.
- Which CSRF defence applies, how its token is generated, issued, carried, rotated, and validated, and the
  cookie's `SameSite` setting.
- Everything ADR 0003 and ADR 0004 already listed as open and this record does not name: the digest and
  comparison rule, session lifetime and sliding renewal, the revocation mechanism and its HTTP latency, credential
  length and encoding, the remaining cookie settings, the WebSocket revalidation interval and enforcement
  mechanism, rate-limit settings, the bootstrap mechanism, SSO details, audit mechanics, account recovery,
  password policy, API shapes, configuration file format, package names, and deployment topology.
