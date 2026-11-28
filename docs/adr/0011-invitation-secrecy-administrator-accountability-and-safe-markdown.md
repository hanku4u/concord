# 0011 Invitation secrecy, administrator access accountability, and safe Markdown

- **Status:** superseded by 0016 (accepted 2026-11-27; kept for rationale)
- **Supersedes:** none

## Context

Three questions had been left open across the earlier records, and the user approved an answer to each:

1. **Invitation secrecy.** ADR 0002 fixed that a server invitation is single-use and valid before 24 hours from
   issuance, and left delivery, revocation, targeting, and identifier format open. `01-product-domain.md` records
   the code format and guessing prevention as Q7, `02-authentication-and-sessions.md` notes that sign-in
   throttling is not an invitation-guessing defence, and `05-api-surface-and-generated-types.md` leaves the wire
   representation open. An invitation code is a bearer value: whoever holds it can join the server, so its
   resistance to guessing and its handling in logs and links are security properties, not formatting choices.
2. **Administrator access accountability.** ADR 0002, ADR 0008, and ADR 0010 confirm the administrator powers
   that reach message content and history: instance administrators may view current direct-message contents,
   administrators may read previous versions, and server administrators may delete other members' server
   messages; ADR 0009 and ADR 0010 confirm server recovery. None of those powers carries an audit rule: ADR 0003
   audits only administrator actions on an account's credential or session, and no confirmed requirement tells
   users that administrators can read their direct messages.
3. **Markdown safety.** ADR 0002 permits Markdown or plain text and leaves the subset and sanitization open
   (`01-product-domain.md` Q14; `04-messaging-and-realtime.md` M6). The specifications propose that no
   untrusted HTML is rendered before M6, but no approved decision requires safe rendering, so a first-release
   implementation could satisfy the confirmed requirement with a renderer that passes raw HTML through.

This record fixes only those three answers. It is not a specification. It authorizes no implementation; the full
specification set must be completed and reviewed first. The specifications are not edited in this change:
`01-product-domain.md` (Q6, Q7, Q13, Q14), `02-authentication-and-sessions.md` (A8, A18), `03-roles-and-permissions.md`
(R2, R6), `04-messaging-and-realtime.md` (M6), `05-api-surface-and-generated-types.md` (invitation representation),
`06-packaging-deployment-and-operations.md` (O7), `07-frontend-extensibility.md` (P34, E5), and the coherence
inventory in `08-federation-boundaries-and-coherence.md` will be narrowed against this record in a later,
separately approved specification pass.

### Relationship to ADR 0002, ADR 0003, ADR 0005, ADR 0009, and ADR 0010

All five remain accepted and none is superseded. Each answer narrows items the earlier records left open, or adds
a requirement beside a power they already granted. No constraint any of them fixed is changed: invitations stay
single-use and 24-hour-lived, session credentials and handshake tickets still never travel in a URL, recovery
still grants no server content access, and every real-time event is still authorized against current state
immediately before delivery (ADR 0010).

| Earlier record decided or left open | This record decides | Still open |
| --- | --- | --- |
| A server invitation is single-use and valid before 24 hours from issuance (ADR 0002; Q7) | An invitation code is an unguessable bearer secret; acceptance attempts are rate limited in a domain separate from registration and sign-in (ADR 0003) | Entropy floor, length, encoding, storage form at rest, revocation, targeting, reissue, and the response when the account already holds a membership |
| Invitation delivery and identifier format are open (ADR 0002; Q7; `05`) | An invitation may be delivered as a link if Concord keeps the code out of logs and referrers; the code never appears in a log Concord writes | Whether links are offered at all, other delivery channels, the mechanism that keeps the code out of logs and `Referer` headers, and whether anything is done about browser history or proxy logs |
| Administrator actions on an account's credential or session are audited (ADR 0003; A18) | Administrator access to current DM contents, to previous message versions, to deletion of another member's server message, and to server recovery is audited | Storage, retention, readers, the full field set, whether refused attempts are recorded, and whether audit coverage extends to other actions |
| Instance administrators may view current DM contents (ADR 0002; Q6) | Users are told that administrators can access their direct messages | Where, when, and in what words the notice is shown |
| Server administrators may delete other members' server messages; previous versions are visible to administrators (ADR 0002; ADR 0010) | Each such access or deletion is audited, and the record identifies the access rather than copying the content | Whether administrators may delete direct messages, whether they may edit, and other deletion authority |
| An instance administrator can always restore a server administrator, and recovery grants no content access (ADR 0009; ADR 0010; Q6; R2, R6) | A recovery action is audited | The recovery mechanism, what it leaves behind, which account receives the restored authority, and whether it creates a membership |
| Messages may use Markdown or plain text; the subset and sanitization are open (ADR 0002; Q14; M6) | First-release rendering is safe by construction: no raw HTML is interpreted as markup, links are restricted by scheme, and the renderer is a maintained sanitizer or an allowlist renderer | The subset, link schemes and the rendering of a disallowed link, image policy, renderer library and version, rendering location, and stored form |

Everything else ADR 0002, ADR 0003, ADR 0005, ADR 0009, and ADR 0010 left open is untouched and stays open
exactly as they recorded it, including session lifetime and cookie settings, rate-limit thresholds, the
bootstrap and recovery mechanisms, the role catalogue, direct-message reuse and self-messaging, retention
configuration, the deletion ledger's contents and reapply procedure, delivery timing bounds, audit storage and
retention, packaging, extension points, and federation.

## Decision

### Invitation codes are unguessable single-use secrets

- An invitation code is a bearer secret. Presenting it is what admits the holder to the server, so its value
  must not be derivable from the server, the issuer, an account, the issue time, or any other predictable input.
  It is generated by a cryptographically secure random number generator. The entropy floor, length, and
  encoding are open (Q7).
- A code admits at most one membership (ADR 0002). An accepted code is no longer valid, and an account that
  already holds a membership in the server gains no second one by presenting another.
- Acceptance attempts are rate limited in the first release, configurable by the operator, and limited as a
  domain separate from registration and sign-in (ADR 0003). A limit tuned for password guessing must not consume
  registration capacity, and an invitation limit must not lock accounts out of sign-in. Thresholds, windows,
  keying, defaults, accepted values, configuration keys, and the refusal response are open (Q7; compare A8).
- An invitation code never appears in a log Concord writes. That covers application logs, access logs, error
  bodies, crash reports, metric labels, and audit records, and it holds whether the code is delivered as a link
  or as a bare value. How a deployment's proxy-level access logs are kept clear of it is area 6's.
- An invitation may be delivered as a link that carries the code in its URL. A link is permitted only on these
  terms: the code is not a session credential or a handshake ticket, and ADR 0005's exclusion of those from URLs
  is unchanged and unaffected; the invitation page and any redirect must not send the code to another origin in
  a `Referer` header; and the server must not record the request line, query string, or path containing it in a
  log. The mechanism — for example a `Referrer-Policy`, a single-use exchange that immediately replaces the URL,
  or a page that loads no third-party resource — is open (Q7).
- Whether links are offered at all, what other delivery channels exist (including out-of-band delivery), and
  whether the code is stored verbatim or as a digest are open. Revocation, targeting, reissue of expired or
  consumed codes, whether a refused acceptance consumes a code, and the response when the account already holds
  a membership remain open (Q7).
- Rationale: the confirmed single-use and 24-hour rules bound *when* a code can be used, not *who* can guess it.
  A short or sequential code is searchable long before it expires, and an acceptance path with no limit of its
  own turns the code format into a rate question the sign-in throttling never answers. A code copied into an
  access log or leaked in a `Referer` header is a working invitation for every reader, which defeats both the
  expiry and the single-use rule.

### Administrator access and recovery are audited, and DM access is disclosed

- Each of the following actions is audited:
  - an instance administrator viewing the current contents of a direct-message conversation;
  - an administrator viewing previous versions of a message — a server administrator for a server message, an
    instance administrator for a direct message (ADR 0002; ADR 0010);
  - a server administrator deleting another member's server message, which is the deletion power ADR 0002 and
    ADR 0010 confirm;
  - an instance administrator exercising server recovery under ADR 0009 and ADR 0010.
- An audit record names the acting account, the affected resource (the conversation, the message, or the
  server), the action, and the time. It identifies the access; it does not copy the conversation, the message,
  the previous version, or other content, and it contains no credential or session value (ADR 0003).
- This records powers the earlier records already grant. It grants none: whether an administrator may delete a
  direct message, whether an administrator may edit another account's message, what recovery leaves behind, and
  which account receives the restored authority are unchanged and remain open (`01` Q6, Q13; `03` R2, R6;
  ADR 0010).
- Users are told that instance administrators can access their direct messages. The notice must be available
  to an account before it relies on direct messages for privacy. Where it appears, when it is shown, and its
  exact wording are open.
- Audit storage, retention, readers, the full field set, and whether refused attempts are also recorded are open
  (A18; `06` O7). The earlier records' open items stand: ADR 0004 leaves the same-transaction and append-only
  assumptions as proposals (`02` P41, P42).
- Rationale: these are the administrator powers that reach content the acting account would not otherwise see,
  or that remove content or repair a server without the members' involvement. A user cannot consent to that
  exposure without being told it exists, and an operator cannot review it without a record of who looked at
  what. Recording the access rather than the content keeps the audit trail from becoming a second copy of the
  data the deletion rules are meant to remove.

### Message bodies render as safe Markdown, never as raw HTML

- First-release rendering is safe by construction, whatever library or component implements it:
  - user-authored raw HTML is never interpreted as markup. Whether it is escaped and displayed as text or
    rejected is open;
  - links are restricted to an approved scheme list, and a link whose scheme is not approved never becomes a
    navigable link in the rendered output. The scheme list and the treatment of a disallowed link are open;
  - the renderer is either a maintained sanitizer or an allowlist renderer. "Maintained" means the component
    receives security fixes that the deployment can adopt; the library, version, and update procedure are
    open.
- The policy applies to every message body the product renders, including direct messages and previous versions,
  and it holds on both the server and the client wherever rendering happens; the rendering location is open
  (`04` M6).
- The Markdown subset, image policy, code highlighting, length limits, and whether the stored form is source
  text (the specifications' P14 proposal) or something else remain open (Q14; M6; `04` P14). No sanitizer
  correctness is claimed until the policy and its tests are specified.
- Rationale: message bodies are the one place where untrusted text authored by another account reaches every
  reader's browser. A renderer that passes raw HTML through turns any message into stored script execution in
  every conversation that displays it, and a permalink or image URL is a request the reader's browser makes
  without their choosing. Fixing "no raw HTML, restricted links, maintained renderer" in v1 keeps the
  first-release rendering boundary safe before the subset and library questions are answered.

## Options considered

### Invitation codes: short human-typable codes, sequential identifiers, or high-entropy secrets

A short code that is easy to read aloud or type is also the easiest to enumerate, and the acceptance endpoint is
reachable by anyone who can reach the deployment. A sequential or time-derived identifier needs no randomness but
is guessable from a single observed code. High-entropy generated codes were chosen, with the format still open
so the specification can trade length against usability. Single-use and a 24-hour life (ADR 0002) bound the
guessing window but do not replace entropy.

### Invitation acceptance limits: rely on sign-in throttling, share a limit, or a separate domain

Reusing the sign-in limit leaves acceptance unthrottled when that limit is tuned for passwords, and sharing a
counter lets invitation guessing close sign-in or registration for everyone. A third, separately configured
domain was chosen, following ADR 0003's reasoning for keeping registration and sign-in apart. Its values and
keying are open.

### Invitation delivery: bare value only, or links with a handling rule

A bare code avoids a URL entirely but forces the recipient to copy it between channels, and operators commonly
expect a link. Refusing links keeps the code out of browser history but does not by itself keep it out of logs.
Allowing links on explicit terms was chosen: a link is permitted only while the code stays out of logs and
referrers, and the mechanism that achieves that is left to the specification. This neither permits nor changes
ADR 0005's absolute exclusion of session credentials and handshake tickets from URLs.

### Administrator access: no audit, audit the access, or audit with a content copy

No audit leaves the confirmed administrator reads and deletions unaccountable and gives a user no way to learn
their direct messages may be read. Auditing with a content copy would duplicate the messages and previous
versions the deletion rules remove, and would widen every deletion guarantee. Auditing the access — actor,
resource, action, time — was chosen, matching ADR 0003's rule of recording the action without secrets. Storage,
retention, and readers stay open.

### Disclosure: silent administrator access, a general privacy policy, or an in-product notice

Relying on a general policy or on silence leaves an account unable to make an informed choice about what to send
in a direct message. An in-product notice that administrators can access direct messages was chosen; its
placement and wording are open. The notice states a confirmed power; it does not expand it.

### Markdown: raw HTML passthrough, sanitization after parsing, or safe by construction

Passing raw HTML through is the shortest path and the classic stored-XSS defect. Sanitizing after a permissive
parse works only while the sanitizer's allowlist is correct and current, and it leaves the parser's output as the
security boundary. A maintained sanitizer or an allowlist renderer, with raw HTML never interpreted and links
restricted by scheme, was chosen. The cost is a dependency that must be kept updated, a policy that must be
tested, and a subset narrower than CommonMark; the subset, library, and version remain open.

## Consequences

Easier:

- Invitation guessing has a defined defence: an unguessable code and a separate acceptance limit, instead of an
  implicit assumption that the sign-in limit covers it.
- "No invitation code in a log or referrer" is a property tests can assert against log output and request
  headers, rather than a redaction rule to maintain.
- Administrator reads of direct messages, previous versions, deletions, and recovery leave a record of who did
  what, without the record becoming a copy of the content.
- A user learns that direct messages are visible to instance administrators before relying on them.
- The first-release renderer has a policy fixed before a library is chosen: no raw HTML, restricted links,
  maintained component.

Harder:

- Invitation issuance and delivery need a secret-handling design — generation, storage, log exclusion, and, if
  links are offered, referrer handling — before invitations can ship.
- A third throttling domain needs defaults, configuration keys, and operational documentation, and it must be
  tuned without starving registration or sign-in.
- Every audited access path must write its record, and storage, retention, and readers must be specified so the
  records are neither lost nor kept forever.
- The disclosure adds a user-facing surface and must be written before direct messages are exposed.
- A maintained sanitizer or allowlist renderer adds a dependency with a security-update obligation, and its
  policy needs its own tests; choosing a less common subset may surprise users expecting fuller Markdown.

Adopted improvements, approved with these decisions:

- Invitation codes are unguessable single-use secrets generated from a cryptographically secure source, with
  acceptance rate limited as a domain separate from registration and sign-in.
- Invitation codes never appear in logs Concord writes, and a link may carry a code only when logs and referrers
  are kept clear of it.
- Administrator access to direct-message contents and previous versions, deletion of another member's server
  message, and server recovery are audited without copying content, and users are told administrators can access
  direct messages.
- First-release Markdown rendering interprets no raw HTML, restricts link schemes, and uses a maintained
  sanitizer or allowlist renderer.

Prerequisites before implementing the affected areas:

- The invitation code's entropy floor, length, encoding, storage form, delivery channels, log and referrer
  handling, and the acceptance rate-limit settings (Q7; A8 for the configuration pattern) must be specified
  before invitation issuance and acceptance are implemented.
- The audit field set, storage, retention, readers, and whether refused attempts are recorded (A18; O7) must be
  specified before any audited access or recovery action is implemented; the disclosure's placement and wording
  must be settled before direct messages are exposed.
- The Markdown subset, raw-HTML treatment, link schemes and disallowed-link rendering, image policy, renderer
  library and version, rendering location, and stored form (Q14; M6; P14) must be specified before message
  rendering is implemented.

Deferred:

- Nothing new is deferred. GitLab SSO, administrator-initiated credential reset and session revocation,
  federation identity mapping, retraction of delivered content, and the deletion ledger's external store remain
  deferred exactly as ADR 0001, ADR 0003, ADR 0005, and ADR 0010 record them.

Not decided by this record; do not infer them from it:

- The invitation code's entropy floor, length, encoding, generation parameters, and storage form; whether a
  digest is stored; whether links are offered; other delivery channels; revocation, targeting, and reissue;
  whether a refused acceptance consumes a code; the response for an account that already holds a membership; and
  whether invitation issuance is audited.
- Invitation acceptance rate-limit thresholds, windows, keying, defaults, accepted values, configuration keys,
  and the refusal response; and whether issuance is limited.
- The mechanism that keeps an invitation code out of logs and `Referer` headers, whether anything is done about
  browser history or proxy logs, and how a deployment's access logs are configured.
- Audit storage, retention, readers, the full field set, whether refused or failed attempts are recorded, whether
  records are committed with the action they describe (`02` P41) or append-only (`02` P42), whether audited
  actions produce user-visible records, and whether audit coverage extends to further administrator actions.
- Where, when, and in what words the direct-message access notice is shown, and whether it covers administrator
  powers other than DM access.
- The Markdown subset; whether raw HTML is escaped or rejected; the approved link schemes and the treatment of a
  disallowed link; the image policy; code highlighting; the renderer or sanitizer library and version; whether
  rendering happens on the server or the client; the stored form of a message body (P14); length limits; and the
  tests that prove the policy.
- Everything else ADR 0002, ADR 0003, ADR 0005, ADR 0009, and ADR 0010 already listed as open and this record
  does not name.
