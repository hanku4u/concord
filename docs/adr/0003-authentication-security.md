# 0003 Authentication security decisions

- **Status:** superseded by 0016 (accepted 2026-11-27; kept for rationale)
- **Supersedes:** none

## Context

ADR 0001 fixed the first-release architecture and left the session or token mechanism, the registration
conditions beyond open access, and the password policy open. ADR 0002 fixed the product and domain decisions,
including that the first instance administrator is established during deployment setup, and left how setup
does it open. The proposed specification `02-authentication-and-sessions.md` records those gaps and related
ones as open questions, including A1, A2, A8, A10, A16, A17, and A19.

The user has now approved six security decisions for the first release: the session mechanism, the
protection of WebSocket connections, the ordering of deployment setup against public registration, rate
limiting, the rule for linking a later GitLab SSO identity to an existing account, and the auditing of
administrator actions on credentials and sessions. They constrain the specification and the implementation,
so they are recorded here in the same change that adds them to `AGENTS.md`.

This record fixes those six decisions and the constraints that follow from them. It is not a detailed
specification: session lifetime, cookie settings, WebSocket revalidation, rate-limit thresholds, recovery,
and the mechanisms behind each decision are left open and listed below. It authorizes no implementation; the
full specification set must be completed and reviewed first. Nothing here changes the decisions of ADR 0001
or ADR 0002 — where 0001 left the session mechanism open, this record chooses its form and leaves the rest
open.

For `02-authentication-and-sessions.md`, these decisions narrow several of its open questions without closing
them: A1 (the form is chosen; lifetime and cookie settings stay open), A8 (rate limits exist and are
configurable; thresholds and keying stay open), A10 (the mechanism stays open; promoting the first registrant
is excluded), A16 (the session credential is a cookie; handshake presentation stays open), A17 (registration
does not open before setup completes), and A18/A19 (the audit rule is set; the audit event set, retention,
and whether administrators may reset credentials or end sessions stay open).

## Decision

### Sessions: server-side and revocable, carried in a secure browser cookie

- A successful sign-in creates a session, and the client holds that session's credential in a browser cookie.
- The session is a server-side record that can be revoked. Revocation, expiry, or sign-out ends it: the
  credential authenticates nothing afterwards, on HTTP or on an authenticated WebSocket.
- The database stores only a digest of each session credential, never the credential itself. A reader of the
  database therefore cannot present a stored value to authenticate as the account. The digest algorithm and
  the comparison rule are open.
- A session is bound to one instance and one account, and session state is held in PostgreSQL or is
  reconstructible from it (ADR 0001).
- The credential travels in a browser cookie that must be secure. Which settings carry that — the cookie's
  name, `HttpOnly`, `Secure`, `SameSite`, domain, path, and expiry — is open, as is the CSRF defence that
  attaching a credential to browser requests requires.
- Rationale: sign-out, credential change, and response to a suspected compromise all need a session the
  server can end, which a self-contained token cannot do without a revocation list. A digest at rest keeps a
  database dump or backup from yielding live sessions.

### WebSocket: origin checks and bounded revocation

- An authenticated WebSocket handshake checks the request's origin against the instance's approved origins,
  and the connection is refused when it comes from an origin that is not approved, even if it carries a
  valid session.
- A session that expires or is revoked stops being honoured on an open WebSocket within a bounded interval.
  The delay is bounded, not indefinite.
- How the handshake presents the session credential is open (A16); that the session is authenticated and the
  origin checked is not. The approved-origin list and how it is derived are open.
- Rationale: a browser attaches the session cookie to a cross-site WebSocket handshake, so without an origin
  check a hostile page can open an authenticated chat connection in a signed-in visitor's browser. A
  revocation that never reaches an open connection would contradict "revoked means no longer usable".

### Deployment setup before public registration, never first-registrant promotion

- Deployment setup is an explicit operator action and completes before public registration is open. While
  setup has not completed, registration is refused; once it has, registration stays open without an
  invitation.
- The setup path never grants instance-administrator authority to an arbitrary registrant. An account that
  happens to register first is never promoted to instance administrator, and no registration grants that
  authority.
- How setup establishes the first instance administrator remains open (A10), as does whether it creates the
  account or promotes an account the operator registered, and the behaviour when setup is re-run. Any
  promotion is an explicit operator action, not a registration side effect. The command shape and packaging
  belong to area 6.
- Rationale: on a deployment with open registration, promoting the first registrant hands the highest
  authority on the instance to whoever reaches a fresh deployment first. Requiring setup first makes the
  bootstrap administrator a deliberate act by the operator who controls the deployment.

### Configurable registration and sign-in rate limits

- Registration and sign-in are rate limited in the first release, and the operator can configure those
  limits.
- Registration and sign-in are separate throttling domains. A limit tuned for credential guessing must not
  close open registration for everyone, and a registration limit must not lock accounts out of sign-in.
- Thresholds, windows, what the limits are keyed by (account, origin, or both), the permitted range and
  default of each setting, the configuration keys, and the refusal returned when a limit is reached are
  open (A8; configuration keys belong to area 6). So is whether lockout, CAPTCHA, proof-of-work, or a
  compromised-password check supplements the rate limits.
- Rationale: both endpoints are reachable by anyone who can reach the deployment, so both are guessing
  surfaces — passwords at sign-in and account creation at registration. Making the limits configurable lets
  an operator set them for the deployment's exposure without a code change.

### SSO identity linking: proof of account control, never a username match

- GitLab SSO remains deferred, not rejected (ADR 0001). The first release implements no SSO flow.
- When SSO is added, an SSO sign-in never links to an existing account merely because its GitLab username
  matches the account's username. Linking an external identity to an existing account requires proof that
  the requester controls that account, by a method the user approves — for example, signing in with the
  account's existing credential during the link.
- The approved proof method is open. So is what happens when a match exists and proof is absent or refused
  (refuse the sign-in, create a separate account, or report a collision), along with the SSO flow, claim
  mapping, auto-provisioning, SSO-only instances, and recovery for an SSO-only account.
- Rationale: a matching username is a string comparison, not evidence that the same person controls the
  Concord account. Auto-linking on it would let whoever controls a matching GitLab username take over an
  existing account, its memberships, and its messages.

### Audited administrator actions on credentials and sessions

- An administrator action that concerns an account's credential or session is audited. Each record names
  the acting administrator, the affected account, the action, and the time.
- Audit records never contain passwords, password hashes, session credentials, or session digests.
- This record does not grant administrator power over another account's credential or session. Whether an
  instance administrator may reset another account's credential or end another account's sessions remains
  open (A19; `01-product-domain.md` Q6). Any such action the user approves must be audited under this rule.
- Which other events are recorded, where audit records live, how long they are kept, and who may read them
  are open (A18).
- Rationale: credential resets and session revocation are the administrator actions that can take over an
  account, so they need a record of who did what. Putting secrets in that record would turn the audit trail
  into a credential store.

## Options considered

### Server-side session versus self-contained token

A signed, self-contained token avoids a database read per request but cannot be revoked without a
server-side revocation list, and storing such a token verbatim lets a database reader authenticate as the
account. A server-side session record referenced by an opaque cookie is revocable by deleting or marking one
row, and storing only a digest keeps the stored value useless to a reader. One read per request is
affordable for one backend process and about 500 users (ADR 0001). The server-side session was chosen; its
lifetime and cookie settings are not decided here.

### Revocation latency on WebSockets: immediate, bounded, or none

Revalidating the session on every WebSocket message costs a database read per message. Never revalidating
lets an ended session keep receiving messages indefinitely. A bounded revalidation interval was chosen so the
delay is finite and testable; the interval and the enforcement mechanism are open.

### WebSocket origin: check it, or rely on cookie attributes

Relying on the cookie's `SameSite` setting alone leaves the handshake unprotected when the deployment's
origins and the cookie settings do not line up, and it is not a check the application performs or can test.
An explicit origin check was chosen; the approved-origin list and how it is derived are open.

### Bootstrap: first registrant promoted, or operator setup first

Promoting the first registrant removes a setup step but gives instance-administrator authority to whoever
reaches a fresh deployment first, on an instance that accepts open registration. Operator setup first was
chosen. How setup establishes the administrator remains open; ADR 0002 already required the first
administrator to be established during deployment setup.

### Rate limits: fixed defaults, configurable limits, or none

None leaves both endpoints open to unlimited guessing. Fixed values can be wrong for a deployment's exposure
and cannot be corrected without a release. Configurable limits were chosen; the values, keying, and
configuration keys are open.

### SSO linking: username match, separate accounts, or proof of control

Linking on a username match is the least work for the user and the most dangerous: it converts control of a
GitLab username into control of a Concord account. Refusing every match avoids that but leaves existing
accounts unreachable through SSO. Requiring proof of account control was chosen; the proof method and the
outcome when proof is absent are open.

### Audit: none, audit without secrets, audit with full detail

An audit record containing a credential or session value would itself be a credential store, so auditing
without secrets was chosen. Whether to audit at all was settled by the user's decision that these actions
are audited; the event set, storage, retention, and readers are open.

## Consequences

Easier:

- Sign-out, credential change, and compromise response can end a session by acting on one server-side
  record.
- A database dump or backup does not hand over live sessions.
- The bootstrap administrator is a deliberate operator act, not a race on a fresh deployment.
- Operators tune registration and sign-in limits for their deployment instead of waiting for a release.
- A later SSO integration has a fixed linking rule, so it cannot silently take over an account.
- Administrator actions on accounts have an audit path that does not itself hold secrets.

Harder:

- Every authenticated HTTP request reads the session record, and every WebSocket connection must be
  revalidated within the chosen interval.
- The operator must complete setup before the deployment accepts registrations, which adds a step to
  bringing up an instance and belongs in area 6's operations.
- Two configurable throttling domains need defaults, key naming, and operational documentation.
- SSO linking will need a proof-of-control flow rather than a username match.
- Audit records add storage, retention, and access rules to operate.

Adopted improvements, approved with these decisions:

- Opaque server-side sessions referenced by a browser cookie, with only a digest stored.
- WebSocket origin checks and bounded revocation of open connections.
- Setup before public registration, with no first-registrant promotion.
- Configurable, separate registration and sign-in rate limits.
- Proof of account control before any SSO account link.
- Auditing of administrator credential and session actions without secrets.

Prerequisites before implementing the affected areas:

- The session lifetime, cookie settings, CSRF defence, digest algorithm, and revocation mechanism must be
  specified before sessions are implemented.
- The WebSocket revalidation interval and origin rule must be specified with area 4's delivery rules before
  real-time authentication is implemented.
- The rate-limit thresholds, keying, defaults, and configuration keys must be specified before throttling is
  implemented; so must the bootstrap mechanism before the setup path is implemented.
- SSO work must specify its linking flow before any SSO code is written.

Deferred:

- GitLab SSO itself, including its flow, claim mapping, and provisioning.
- Administrator-initiated credential reset and session revocation, until the user approves that authority.
- Federation identity mapping.

Not decided by this record; do not infer them from it:

- Session lifetime: absolute duration, any idle timeout, and whether the lifetime slides; also the
  revocation mechanism and its latency for HTTP.
- Cookie name, attributes, and settings (`HttpOnly`, `Secure`, `SameSite`, domain, path, expiry), and the
  CSRF defence.
- The session credential's format, length, generation source, and the digest algorithm and comparison rule;
  where session state lives and how it is cleaned up.
- The WebSocket revalidation interval, whether revocation closes the connection or refuses the next
  exchange, and how approved origins are configured or derived.
- The exact bootstrap mechanism, how the operator supplies the administrator's credential, setup re-run
  behaviour, and the command's shape.
- Rate-limit thresholds, windows, keying, defaults, accepted values, configuration keys, the refusal
  response, and whether lockout, CAPTCHA, proof-of-work, or breach checks supplement them.
- The SSO proof-of-control method, the outcome when a username match lacks proof, and every other SSO
  detail.
- The audit event set beyond administrator credential and session actions, audit storage, retention, and
  readers.
- Account recovery and self-service password change; password policy and hashing; the credential model and
  whether an account may hold no local password or several credentials; multi-factor authentication;
  whether session errors are distinguishable; administrator authority beyond these auditing rules.
- API shapes, status codes, error payloads, configuration file format, package names, and deployment
  topology.
