# Concord

Concord is a single repository for a web application, expected to serve about 500 users, not necessarily
all at once. The user requires the full specification set to be completed and reviewed before any
implementation code is written. Write specifications; wait for the user to ask for implementation after that
set is complete.

## Where decisions live

Accepted decisions are recorded in `docs/adr/`. This file carries the requirements an agent must not
contradict (see **Confirmed requirements**); the records carry the reasoning, the deferred work, and the
details they leave open. Ranger 1 reads the records that bear on a task and summarizes them in the brief, so
open a record yourself only when the brief doesn't cover it or you are proposing to change it. No record is
superseded. Later records refine earlier ones, so where two touch a topic, the higher number is more specific.

| ADR | Governs |
| --- | --- |
| `0001-first-release-architecture` | Frontend/backend integration, authentication, permissions, real-time delivery, packaging, extensibility, and anything a later federation depends on; its deferred list covers federation |
| `0002-product-domain-decisions` | Usernames, identity, servers, channels, invitations, membership (vocabulary in `docs/01-product-domain.md`) |
| `0003-authentication-security` | Sessions, cookies, WebSocket authentication, deployment setup, registration and sign-in limits, SSO account linking, administrator audit logging |
| `0004-session-credential-origin-and-cookie-hardening` | Session credential generation and entropy, approved-origin source and fail-closed rule, `Secure` and `HttpOnly` |
| `0005-credential-transport-origin-strictness-and-csrf` | Credentials and tickets never in URLs, refusing handshakes without `Origin`, explicit origin lists, CSRF defence |
| `0006-handshake-time-authentication-and-subdomain-approval` | Authenticating during the WebSocket handshake; each origin entry approves only itself |
| `0007-highest-server-role-counts-as-administrator` | Server roles, administrator status, role assignment, server-administrator checks |
| `0008-two-role-ladder-instance-administrators-and-channel-grants` | The Member/Administrator ladder, instance administrators inside servers, private-channel grants across membership changes |
| `0009-instance-administrator-server-recovery` | The zero-administrator invariant, administrator appointment, recovering a server with no administrators |
| `0010-instance-administrator-membership-deletion-ledger-and-delivery-time-authorization` | Instance-administrator authority (membership required), the deletion ledger and restore, delivery-time authorization of real-time events |
| `0011-invitation-secrecy-administrator-accountability-and-safe-markdown` | Invitation codes (generation, delivery, logging, rate limits), auditing administrator access and actions, Markdown rendering safety |
| `0012-first-release-defaults-sessions-authority-messaging-and-extensibility` | First-release defaults: session lifetime and cookies, CSRF, password hashing, setup, handshake presentation and revalidation, appointment, channel revocation, events, pagination, Markdown, API versioning, generated types, topology, migrations, the extension boundary |
| `0013-known-password-change-and-administrator-channel-access` | Signed-in known-password change in v1, distinct from reset and recovery; the non-revocable private-channel rule covering member instance administrators |
| `0014-hardening-directions-and-delegated-engineering-choices` | Closing a revoked session's WebSocket (distinct from resource filtering), trusted-proxy-aware rate-limit sources, durable audit records, digest-stored high-entropy invitation codes, ledger protection and reapply verification, delegated engineering choices, the extension v1 minimum, and documentation-contradiction correction |
| `0015-administrator-lifecycle-restore-safety-markdown-and-invitation-defaults` | Server-administrator appointment and demotion, instance-administrator appointment and removal by an operator command, session behaviour on password change and administrator session ending, audit coupling, restore pre-exposure steps, the Markdown subset and renderer choice, invitation encoding and rate-limit defaults, and delegated engineering choices within the specifications |

Where a later record changes an earlier one rather than only narrowing it:

- ADR 0010 changes one clause of ADR 0001: the deletion ledger is durable state kept outside PostgreSQL.
- ADR 0012 changes the scope of ADR 0002's private-channel creator-revocation power (the all-administrator
  visibility rule wins while the creator is a server administrator), and records ADR 0001's versioned extension
  interface as the frontend's API v1, with backend extensibility source-level only.

ADR 0015 narrows open items across `0002`, `0003`, `0011`, `0012`, `0013`, and `0014`, and applies the
zero-administrator invariant and restore gate recorded in `0009` and `0010`; it changes no clause and supersedes
nothing.

Specification and ADR conventions (filenames, numbering, frontmatter, status, review, testing, and dev-plan
rules) are in `docs/README.md`; follow them when creating or reviewing a specification.

## Current state: planning, no code

The repository contains `.git`, this file, `docs/README.md` (documentation conventions), the accepted ADRs
`0001`, `0002`, `0003`, `0004`, `0005`, `0006`, `0007`, `0008`, `0009`, `0010`, `0011`, `0012`, `0013`, `0014`, and
`0015` under `docs/adr/`, and the proposed specifications
`docs/01-product-domain.md` (product and domain), `docs/02-authentication-and-sessions.md` (registration,
local sign-in and sign-out, sessions, first instance-administrator bootstrap, abuse prevention, and recovery),
`docs/03-roles-and-permissions.md` (the authorization model, confirmed action matrix, and open role and
permission decisions), `docs/04-messaging-and-realtime.md` (messaging and real-time delivery, the
transactional event log, ordering, replay, retention, deletion boundaries, and the authorization interface),
`docs/05-api-surface-and-generated-types.md` (the HTTP and WebSocket contract inventory, authorization
dependencies, error and pagination conventions, versioning, privacy and deletion boundaries, and the
OpenAPI-to-TypeScript workflow), `docs/06-packaging-deployment-and-operations.md` (package build and
distribution, configuration and secrets, deployment topology, migrations, observability, backup and restore,
capacity, and upgrades), `docs/07-frontend-extensibility.md` (the trusted build-time frontend extension
boundary, API and permission limits, interface versioning, and the security, distribution, and federation
interactions), and `docs/08-federation-boundaries-and-coherence.md` (the federation boundary, the approved
first-release foundations a later federation must preserve, intended later capabilities, explicit non-goals,
risks, open decisions, and a read-only cross-spec coherence inventory). All eight planned areas now have a
proposed specification; none is `active`. Each draft was written before ADR `0012`, ADR `0013`, ADR `0014`, and
ADR `0015`. Reconciliation passes have aligned all eight with ADR `0012` to ADR `0015`, and each has had an
individual review; reconciliation with ADR `0015` is complete, so the questions that record settles are reflected in
the specifications. ADR `0014` records further approved directions — closing a
revoked session's WebSocket without waiting for revalidation while a lost resource authorization keeps filtering
only that resource, a rate-limit source established through the trusted proxy chain, durable audit records,
high-entropy invitation codes stored as digests, an independently protected and verifiable deletion ledger,
delegated engineering choices within approved constraints, a versioned manifest and one navigation contribution
point as the extension v1 floor, and correction of documentation contradictions without changing approved policy.
ADR `0015` records five more approved bundles: server-administrator appointment and demotion bounded by the
zero-administrator invariant, and instance-administrator appointment and removal by an operator command; the
known-password change ending the account's other sessions while the current one stays, administrator session ending
without password reset, and audit records written with their action and failing the action when the record cannot be
written; the restore pre-exposure steps with the unresolved post-backup credential loss; the restricted Markdown
subset with the delegated renderer choice; and the delegated invitation encoding and rate-limit defaults. It also
delegates the generator, migration tool, cursor encoding, and counter serialization within each specification's
constraints. A coordinated pass to correct previously reported objective contradictions is complete; it changed no product
policy and followed ADR `0014`'s correction direction. The independent whole-set coherence and security reviews have
run, and their objective findings were corrected in three verified passes with targeted stale-phrase checks; both
reviews confirm the substantive ADR `0015` security properties are consistently reflected and the earlier
corrections hold.
Alignment is not approval: individual reviews raised minor concerns that stay unapplied until the user asks,
substantive implementation decisions remain open, and every specification stays `proposed`. Implementation begins
only when the user asks separately, and promoting a specification to `active` follows the documented process.
It has no application code, build files, frontend or backend directories, specification documents beyond these,
tests, or dependency manifests, and no commits. Nothing builds, tests, or serves yet, so take any command, directory
name, or framework convention from the files as they appear rather than from how projects like this usually look.

When the user approves a design, record it as the next `docs/adr/NNNN-short-title.md` (0016 is next) and
update this file in the same change. Keep undecided details marked as undecided in both places.

## Confirmed requirements

These are the user's requirements. The architecture record says how they are satisfied and what remains
open. ADR `0014` and ADR `0015` delegate engineering choices within those approved constraints: where no requirement here and no
accepted decision fixes a detail, the implementer chooses it and records the choice, without changing approved
policy. If a task needs something these lines rule out, or contradicts one, say so and ask rather than
choosing a design silently.

### First release

- One repository holding both parts, in separate frontend and backend directories at the repository root.
  Neither directory exists yet; the exact directory names and the layout inside each are undecided.
- FastAPI backend, distributed as a PyPI package; PyPI is primarily a distribution and embedding
  convenience, not the only way the backend is run.
- Vue frontend, published as a deployable npm package that the user expects to extend with added features.
- PostgreSQL is the database and the source of truth for durable data, with one approved exception: the deletion
  ledger lives in a protected store outside the database being restored and is not reconstructible from it
  (ADR 0010). No other external durable store is approved.
- One deployment: one instance holds its own accounts, servers, channels, and messages. The first release
  runs a single backend process.
- HTTP for request/response and WebSockets for real-time text chat.
- Open registration: anyone who can reach a deployment can sign up without an invitation, and registration
  creates an account. The first release signs in with a local username and password. GitLab SSO is deferred,
  not rejected: local sign-in and SSO are both intended to be available eventually. Joining an existing server
  is invitation-only.
- A username is unique within a deployment; display names need not be unique.
- An account may join multiple servers and holds at most one membership per server.
- Servers are private and invite-only, and contain channels with real-time text chat. Only instance
  administrators create servers, and the creating administrator automatically becomes a member and receives the
  highest server role, Administrator; that role's remaining permissions are undecided.
- An instance may have multiple instance administrators, with the first established during deployment setup by an
  operator-run command-line action; appointment to and removal from the authority are likewise operator-run
  command-line actions, not an in-product operation by another administrator (ADR 0012; ADR 0015). The command's
  shape, flags, prompts, credential input, and re-run behaviour are undecided. Removing the authority is subject to
  the zero-administrator invariant and is refused where it would leave a server without a member administrator.
- Server administrators may appoint other server members as server administrators and demote a member from
  Administrator to Member. Any member holding the Administrator position may appoint or demote without a higher
  authority, and a demotion is refused when it would leave the server without at least one administrator who is a
  current member (ADR 0002; ADR 0012; ADR 0015). The operation and interface, whether the target must accept an
  appointment, the confirmation step, and audit are undecided.
- The highest position on a server's role ladder always counts as a server administrator, so the creator's
  highest position makes the creator an administrator from creation. The first-release ladder has exactly two
  positions, Member (lowest) and Administrator (highest), so the Member position itself does not count as an
  administrator; what each grants beyond the confirmed rights, further position management beyond appointment and
  demotion, and whether permissions can be overridden are undecided, and a member other than the
  creator reaches Administrator by appointment from an existing Administrator (ADR 0012; ADR 0015).
- An instance administrator is a server administrator on every server where it holds a current membership,
  automatically, without a per-server appointment, and holds the confirmed server-administrator powers there. A
  non-member instance administrator is not a server administrator and gains no access to that server's channels,
  messages, history, or channel grants. The status is separate authority evaluated beside the ladder, not the
  Administrator position: a current membership conditions it, and holding the position is not required.
  Further instance-administrator permissions and what the authority includes beyond the confirmed powers are
  undecided (ADR 0010; ADR 0012).
- An instance administrator can always correct a server that has no administrators: they can restore at least one
  server administrator from inside the product, without an existing server administrator or a per-server
  appointment, including in a server they do not belong to. Exercising recovery does not by itself grant server
  content access or membership, and the capability belongs to instance-administrator authority rather than to
  server-administrator status. This is a recovery capability for a state that arises despite the
  zero-administrator invariant; it does not relax that invariant; the mechanism and what it leaves behind are
  undecided, while a recovery action is audited (ADR 0009; ADR 0010; ADR 0011).
- Only server administrators may remove members, without requiring a reason, subject to the zero-administrator
  invariant; a server administrator may remove another server administrator when at least one remains. A server
  administrator may also demote a member from Administrator to Member, under the same invariant (ADR 0015).
  Leaving is separate from removal; other role-hierarchy restrictions and other role-removal edges are undecided.
- A server must never exist without at least one administrator who is a current member of it; leaving, removal
  from the server, role removal, demotion, or any other operation that would leave no member administrator is
  refused until another member administrator is appointed. A non-member instance administrator never satisfies
  this requirement (ADR 0002; ADR 0010).
- Leaving or removal from a server retains existing messages; rejoining requires a new invitation and starts
  with the default member role, Member, whose permissions are undecided; direct messages are unaffected by
  server membership changes.
- A server must contain at least one channel from creation and must never contain zero; the creator names the
  first channel, and deleting the last channel is refused. It may contain more, with no minimum of two. Every
  server member may create a channel in the first release, including a private channel. Non-private channels are
  visible to all server members, and every server member can send messages there in the first release. A private
  channel is visible to its creator, to explicitly added server members, and to all server administrators. The
  creator may add or remove members while they have access;
  server administrators can do so regardless. An explicit access grant held by an added member is cleared when
  the member leaves the server and rejoins, so the member must be added again; whether removal followed by
  rejoin clears it the same way, and the exact instant it is cleared, are undecided (ADR 0008). A server
  administrator can revoke and restore the creator's access; restoration returns management, but the revoke power
  does not apply while the creator counts as a server administrator, because every server administrator can see
  every private channel and that rule wins (ADR 0002; ADR 0012). Everyone who can see a private channel can send
  messages there. If access is revoked, the creator cannot manage the channel until access is restored. When the
  creator leaves, server administrators control the channel collectively; no automatic transfer to a specific
  individual is required. What happens if the creator loses administrator status is undecided. Channel naming
  constraints and the first channel's visibility are undecided.
- Any server member may issue invitations in the first release; whether that remains the long-term policy is
  undecided.
- Server invitations are single-use and valid before 24 hours from issuance but invalid at exactly that instant
  and after. Registration stays open without an invitation; only server membership is invitation-only, except
  for the creator's automatic membership.
- An invitation code is an unguessable single-use secret generated from a cryptographically secure random
  source; acceptance attempts are rate limited as a domain separate from registration and sign-in, and the code
  never appears in a log Concord writes. An invitation may be delivered as a link only if the code is kept out
  of logs and referrers. The code is high-entropy and stored only as a digest, never in plaintext (ADR 0014). Its
  exact encoding and the safe default rate-limit thresholds are the implementer's choice within those requirements
  (ADR 0015). The entropy count and length, the digest algorithm, the link mechanism and other delivery channels,
  revocation and targeting, and the rate-limit keying, windows, configuration keys, and refusal response are
  undecided (ADR 0011; ADR 0014).
- Direct messages: any two registered users may start a 1:1 conversation without sharing a server; no user
  blocking exists in the first release. Instance administrators may view current DM contents, and each such
  access is audited; users are told that instance administrators can access their direct messages. Conversation
  reuse, self-messaging, read state, other administrator powers, the notice's placement and wording, and audit
  storage, retention, and readers are undecided (ADR 0011).
- Authors may edit and delete their own messages; edits are allowed strictly before 24 hours and retain previous
  versions. At and after 24 hours the UI must hide edit and API edits must error; previous versions are visible
  only to server administrators for server messages and instance administrators for DMs, and a non-administrator
  author cannot view them; each access to a previous version is audited (ADR 0011). Previous versions are
  retained for a configurable period, 90 days by default.
  Deleting a message removes current content and history from the active store; deleted content may remain in
  Concord-controlled backups, whose default retention is 90 days, as the only approved exception for retaining
  deleted content, and restored data must reapply deletions before exposure. The deletion ledger that makes that
  reapply possible must be independently protected, durable outside the database being restored, and must outlive
  any backup that could contain deleted content; a restore fails closed until the ledger is reapplied, and the
  reapply is verified (ADR 0010; ADR 0014). Before exposure a restore also enforces expired edit-history retention,
  invalidates every session and outstanding invitation in the restored data, and requires every account to sign in
  again; a password changed after the backup may be lost because the restored hash is the earlier one, and safe
  handling of that remains unresolved (ADR 0015). Whether operators configure the backup period or schedule, the backup
  type, and expiry enforcement are undecided.
  Independently saved recipient copies are outside Concord's control and do not approve other retention. Server
  administrators may delete other members' server messages, and each such deletion is audited (ADR 0011).
  Messages may use Markdown or plain text. First-release rendering interprets no raw HTML as markup, restricts
  links to approved schemes, and uses a maintained sanitizer or allowlist renderer (ADR 0011). The approved
  first-release subset is ordinary formatting, lists, blockquotes, code, and links; raw HTML is escaped and shown
  as text, only `http`, `https`, and `mailto` links become navigable, a link outside those schemes renders as inert
  text, and rendering makes no remote image request (ADR 0012; ADR 0015). The implementer selects and pins the
  maintained sanitizer or allowlist renderer within that policy (ADR 0015). Transport error,
  retention configuration, the ledger's contents and retention enforcement, reapply order,
  restore authority and audit, replica/cache/event-log scope, current server-channel content access, admin edit,
  other administrator server deletion, DM administrator deletion, the exact Markdown syntax, how a disallowed link
  or image syntax is displayed, rendering location, stored form, and audit storage, retention, and readers
  are undecided.
- Real-time events are ordered per channel and per direct-message conversation by an explicit per-stream counter,
  so a lower value always committed before a higher one in that stream; no order is claimed across streams
  (ADR 0012). Delivery is at-least-once: a client may see an event twice and deduplicates by the event's stable
  identifier, and a client that cannot resume resyncs current content over HTTP. Event rows carry identifiers and
  metadata, never a message body. Counter serialization, control-event ordering, cursor durability and the
  replay/live handoff, slow-consumer policy, event-log retention and backups, replay refusal, and reconnect
  behaviour are undecided.
- Real-time delivery authorizes every event against current state immediately before sending it, so a subscription
  check is never the only gate. When access to a resource is removed, delivery stops for that resource's events
  while the connection stays open and unaffected streams continue, including direct messages unrelated to a
  server change. Any timing bound beyond that delivery-time check, invalidation mechanism, retraction of delivered
  content, reconnect behaviour, refusal reporting, and live DM events for instance administrators are undecided
  (ADR 0010).
- Roles are one ordered ladder per server: a higher role includes the permissions of every role below it,
  whether or not those lower roles are assigned to anyone. The first release has exactly two positions, Member
  and Administrator, with Administrator highest (ADR 0008). What each grants beyond the confirmed rights, how
  positions are managed, and whether permissions can be overridden are undecided; a member reaches Administrator
  by appointment, as recorded above.
- Extensibility is trusted and build-time: operators add their own trusted code when building the packages.
  The runtime loads no untrusted third-party code. The frontend exposes a formal, documented, versioned build-time
  extension API whose first version is v1, and an extension declares the interface version it targets. The
  extension v1 floor is a versioned manifest and one documented navigation contribution point (ADR 0014). The
  remaining extension points and contracts, import layout, compatibility rules, build and verification,
  and distribution remain unrecorded. The backend has no plugin API, hook registry, manifest, dynamic loader, or
  stable internal module API; operators extend it by changing or adding source in their own build of the backend
  package, and no compatibility promise applies (ADR 0001; ADR 0012).
- The HTTP API lives under `/api/v1`. The first release has one active contract version, and changes within it are
  additive: an older generated client keeps working, and a change that cannot be expressed additively needs a new
  version. Deprecation and retirement of a version are undecided (ADR 0012). The OpenAPI schema is the source for
  generated frontend TypeScript, which is committed and not hand-edited; CI regenerates it and fails on drift.
  The generator tool, version, and command are the implementer's choice within that constraint and are pinned with
  the implementation's dependencies (ADR 0015); whether the output records a schema version or hash is undecided.
  HTTP list responses paginate by an opaque cursor rather than an offset; the cursor encoding is the implementer's
  choice within that constraint (ADR 0015). List order, page size, and invalid-cursor handling are undecided.
- A supported deployment serves the frontend and API from one public origin behind a TLS-terminating reverse
  proxy, which serves the frontend and forwards HTTP and WebSocket traffic; the backend is reachable only through
  that proxy. The approved-origin list therefore holds one explicitly configured entry for the deployment. Proxy
  product and configuration, certificates, timeouts and keepalive, loopback development mode, CSP, and health
  checks are undecided (ADR 0012).
- Migrations are forward-only: the first release ships no down-migration, and rolling back a migrated release
  means restoring a pre-upgrade backup and previous packages, which must also clear the deletion-ledger gate
  (ADR 0010; ADR 0012). The migration tool and whether migrations run automatically or as an explicit operator
  step are the implementer's choice within that forward-only constraint (ADR 0015); version and checksum recording,
  serialization, and expand-and-contract policy are undecided. Package names,
  publication identity, and publish process are undecided.
- File uploads are deferred. Voice and video are out of scope.
- Dragonfly and Ceph S3 are available to the project. Neither is adopted, and nothing may assume them.

### Authentication security

- Sessions are server-side and revocable: an opaque session credential is carried in a browser cookie, and
  PostgreSQL stores only a digest of it, never the credential. The credential is drawn from a cryptographically
  secure random generator with at least 128 bits of entropy, and the cookie always carries `Secure` and
  `HttpOnly`. Neither the session credential nor any credential or ticket the WebSocket handshake presents
  appears in a URL, query string, or other referrer-leaking location. The CSRF defence must stay effective
  without JavaScript reading the `HttpOnly` session cookie, and `HttpOnly` is never relaxed for it. Session
  lifetime is 30 days absolute from creation with a 7-day idle timeout from last authenticated use; authenticated
  use resets the idle window and never the absolute deadline, so there is no sliding past 30 days. The cookie is
  host-only with a `__Host-` prefixed name, `SameSite=Lax`, `Path=/`, and no `Domain`, alongside `Secure` and
  `HttpOnly`; the name after the prefix and the expiry attribute are undecided. The CSRF defence is a
  synchronizer token issued to the page and validated server-side, and `SameSite=Lax` does not replace it; the
  token's mechanics are undecided (ADR 0012). The credential's length and encoding and the digest algorithm are
  undecided.
- A WebSocket handshake authenticates the session and checks the request's origin. The session is authenticated
  during the handshake: a message sent after the handshake is never an authentication step, and a handshake that
  presents no valid session is refused before the connection is upgraded. Origins are taken from trusted
  operator-controlled configuration or a trusted configured base URL, never from the request, and handshakes are
  refused when that configuration is missing or empty, when the request presents no usable `Origin`, or when the
  presented origin is not approved. Approved origins are listed explicitly, wildcard entries are not accepted,
  and each entry approves only the origin it names, so a subdomain is approved only by its own entry. The
  handshake presents the session with the session cookie, and no separate handshake ticket is used. An open
  connection's session is revalidated against current session state at least every 30 seconds, beside the
  delivery-time authorization every event already gets. When the session is revoked or ends, its WebSocket is
  closed without waiting for the next revalidation; a lost resource authorization is a different event, and it
  stops delivery for that resource while the connection and its other streams continue (ADR 0014). Whether a
  revalidation failure that is not a revocation closes the connection or refuses its next exchange, how a refused
  handshake is reported, the close code a revoked session's connection carries, what counts as a malformed origin,
  the approved-origin configuration keys, permitted schemes and ports, and comparison rule, how the 30-second
  check is enforced, how a revocation reaches the open connection, and what an empty configuration does beyond
  refusing handshakes are undecided (ADR 0012; ADR 0014).
- Deployment setup is an explicit operator action that completes before public registration is open;
  registration is refused until then and stays open without an invitation afterwards. The first registrant is
  never promoted to instance administrator, and no registration grants that authority. Setup is an operator-run
  command-line action that creates the first instance administrator; its name, flags, prompts, credential input,
  packaging, and re-run behaviour are undecided (ADR 0012).
- Passwords are hashed with Argon2id and accepted at 12 to 128 characters; whether that range counts Unicode code
  points, bytes, or graphemes, and any normalisation, are undecided, as are the Argon2id parameters and the stored
  hash format (ADR 0012). Registration performs no email verification, and the first release offers no
  self-service password reset or self-service account recovery; an instance administrator may end an account's
  session but may never set, reset, or recover a password (ADR 0015). Whether an email address is collected at all
  and how the absence of recovery is disclosed are undecided.
- A signed-in account may change a password it knows in the first release. This is not self-service reset or
  recovery: an account that has lost its password still has no in-product path, and no administrator credential
  reset is granted. On success every other session of the account is revoked and the session making the change
  stays valid; each revoked session's WebSocket closes immediately (ADR 0014; ADR 0015). The operation and
  interface, whether the current password is re-entered or the account re-authenticated, whether the change is
  audited, how concurrent sessions are treated, validation, and error responses are undecided (ADR 0013;
  ADR 0015).
- Registration and sign-in are rate limited in the first release, configurable by the operator, and limited as
  separate domains. The source a limit is keyed on is established through the trusted proxy chain, so the
  deployment's proxy does not collapse every client into one source (ADR 0014). The implementer chooses safe
  default thresholds within those requirements (ADR 0015); which proxy hops are trusted, the configuration keys,
  windows, keying beyond the source, and the refusal response are undecided.
- A later GitLab SSO sign-in never links to an existing account on a matching username alone; linking requires
  proof that the requester controls the account, by a method still undecided.
- Administrator actions on an account's credential or session are audited with the actor, the affected
  account, the action, and the time, and never with passwords, hashes, or session values. Audit also covers
  administrator access to DM contents and previous versions, deletion of another member's server message, and
  server recovery; each record names the actor, the affected resource, the action, and the time and does not
  copy the content (ADR 0011). Audit records are durable (ADR 0014) and are written as part of the audited action;
  the action fails if the record cannot be written (ADR 0015). The audit record's storage, retention, readers, and
  field set remain undecided.

### Later, not the first release

Federation is a later goal within one trusted corporate environment: independently resourced departments run
their own deployments, discover each other's users, exchange direct messages, and join other departments'
servers and channels. No federation is built in the first release, and no protocol, discovery mechanism,
identity mapping, or trust model is finalized. Treat federation as a source of questions ("would this choice
block federation?") and check ADR 0001's deferred list before assuming a design.

Horizontal scaling, runtime plugins, and GitLab SSO are also later work, each separate from the first release.

### Undecided details

The architecture record lists what it leaves open: schema and migrations, package names and configuration,
registration conditions beyond open access, the role catalogue and override behavior, edit history and
authority beyond the author, event log retention and delivery, extension points, deployment topology, and
federation. ADR 0003 adds: session lifetime, idle timeout, and sliding renewal; the cookie's name, `SameSite`,
domain, path, and expiry; the CSRF defence; the session digest algorithm and revocation mechanism; the WebSocket
revalidation interval and enforcement mechanism; the bootstrap mechanism and its re-run behaviour;
rate-limit thresholds, windows, keying, defaults, accepted values, configuration keys, and refusal response;
the SSO proof-of-control method and what a username match without proof does; audit event set beyond the
administrator actions above, storage, retention, and readers; account recovery and self-service password
change. ADR 0004 narrows three of those items without adding others: what stays open is the credential's
length and encoding, the digest and comparison rule, the approved-origin configuration keys, accepted values,
and comparison rule, what an empty origin list does beyond refusing handshakes, and the cookie settings other
than `Secure` and `HttpOnly`. ADR 0005 narrows four more without adding others: what stays open is how the
WebSocket handshake presents the session credential, whether a ticket is used, and its format, lifetime, and
single-use rule; what counts as a malformed origin and the close code or error returned; the approved-origin
configuration keys, permitted schemes and ports, and the comparison rule, and whether invalid configuration
stops the process; and which CSRF defence applies, how its token is issued and validated, and the cookie's
`SameSite`. ADR 0006 narrows two more without adding others: the session is authenticated during the handshake,
so what stays open is which handshake-time mechanism presents it — the cookie, a request header, or a
subprotocol token — whether a ticket is used, and its format, lifetime, and single-use rule; and, with each
approved origin approving only itself, what stays open is the configuration keys, permitted schemes and ports,
the normalisation and comparison rule, how a malformed origin is detected and reported, and whether invalid
configuration stops the process. ADR 0007 narrows one more without adding others: the highest position on a
server's ladder always counts as a server administrator, while which other positions count, whether instance
administrators count, and the highest role's name, permissions, and management stayed open at that point.
ADR 0008 narrows three more: the first-release ladder is exactly Member and Administrator with Administrator
highest; an instance administrator counts as a server administrator on every server; and an explicit
private-channel access grant is cleared by leaving and rejoining. What stayed open after ADR 0008 was whether a
non-member instance administrator counts and whether membership is required, whether the status is a ladder
position or separate authority, whether instance administrators gain server content access, how they count
toward the zero-administrator invariant, both roles' remaining permissions and management, whether removal
followed by rejoin clears a grant, and the instant a grant is cleared. ADR 0009 narrows nothing: it records a
recovery guarantee beside the invariant, and what stayed open with it was the recovery mechanism, how recovery
works in a server the actor does not belong to, whether it grants content access, and whether a recovery action is
audited; ADR 0011 later fixed that a recovery action is audited. ADR 0010 narrows four more: an instance
administrator is a server administrator only where it holds a
current membership and a non-member keeps only the recovery capability; every server must retain at least one
administrator who is a member; the deletion ledger may be durable outside the database being restored and gates
exposure until it is reapplied; and each real-time event is authorized at delivery, with a lost access filtering
that resource rather than closing the connection. What stays open after ADR 0010 is whether instance-administrator
server status is a ladder position or separate authority, further instance-administrator permissions, the
recovery mechanism and what it leaves behind, the ledger's storage, contents, retention enforcement, reapply
order and verification, restore authority and audit, and any timing bound or invalidation mechanism beyond the
delivery-time check. ADR 0011 narrows five more: an invitation code is an unguessable single-use secret generated
from a cryptographically secure source, acceptance is rate limited in a separate domain, and the code never
appears in a log Concord writes; a link may carry the code only if logs and referrers are kept clear of it;
administrator access to DM contents and previous versions, deletion of another member's server message, and
server recovery are audited; users are told instance administrators can access DMs; and first-release Markdown
rendering interprets no raw HTML, restricts link schemes, and uses a maintained sanitizer or allowlist renderer.
What stayed open after ADR 0011 was the invitation code's entropy floor, length, encoding, storage form, delivery
channels, link mechanism, revocation and targeting, and the acceptance rate-limit settings; audit storage,
retention, readers, and field set; the DM-access notice's placement and wording; and the Markdown subset, link
schemes, image policy, renderer and version, rendering location, and stored form.
ADR 0012 narrows the largest remaining set. It fixes the 30-day absolute and 7-day idle session lifetime, the
host-only `__Host-` cookie with `SameSite=Lax`, the page-issued synchronizer-token CSRF defence, Argon2id with
12–128 character passwords, no email verification or self-service recovery, and an operator CLI setup that creates
the first instance administrator; the session cookie as the handshake credential with 30-second revalidation;
separate membership-conditioned instance-administrator authority, appointment by any member holding Administrator,
and the all-administrator rule over creator revocation; per-stream ordering from an explicit counter, at-least-once
delivery with deduplication and HTTP resync, body-free event rows, and cursor pagination; escaped raw HTML with
`http`/`https`/`mailto` links and no remote images; `/api/v1` with additive changes only, committed generated
TypeScript with a CI drift check, a single-origin TLS reverse proxy, and forward-only migrations; and a formal
frontend extension API v1 with source-level-only backend extensibility. It changes two stated clauses rather than
narrowing them: ADR 0002's creator-revocation power does not apply while the creator counts as a server
administrator, and ADR 0001's versioned extension interface is the frontend's, with no backend interface. What
stays open after ADR 0012 is the session credential's digest and the revocation mechanism, the CSRF token's
mechanics, the cookie's name and expiry, Argon2id parameters and how the password length is counted or normalised,
the origin configuration keys and refusal reporting, how a revalidation failure other than revocation is
handled, the appointment operation and its audit, the creator's role-loss transition, counter serialization and
control-event ordering,
cursor durability and event-log retention, tombstones and ledger contents, the Markdown subset and renderer,
generator tooling, the error envelope and WebSocket versioning, proxy and migration configuration, package names,
and the extension-point catalogue. ADR 0013 narrows one more: a signed-in account may change a known password in
v1, while the operation, whether the current password is re-entered or the account re-authenticated, audit,
validation, and errors stayed open, and session revocation on change was settled by ADR 0015; it also confirms that
ADR 0012's non-revocable private-channel rule covers a member instance administrator. ADR 0014 narrows several more
without adding others: a revoked or ended session's WebSocket closes without waiting for the next revalidation
while a lost resource authorization filters only that resource and leaves the connection open; rate-limit sources
are established through
the trusted proxy chain; audit records are durable; invitation codes are high-entropy and stored as digests; the
deletion ledger is independently protected and its reapply is verified; engineering choices within the approved
constraints are delegated; the frontend extension v1 floor is a versioned manifest plus one documented navigation
contribution point; and documentation contradictions are corrected without changing approved policy. What stays
open after ADR 0014 is the invitation code's entropy count, length, and encoding, the audit record's transaction
boundary, storage, retention, and readers, which proxy hops are trusted, and the close code used for a revoked
session's connection and how a revocation reaches it.
ADR 0015 narrows the remaining set: a server administrator may appoint and demote members, with demotion subject to
the zero-administrator invariant; instance administrators are appointed and removed by an operator command; a
known-password change ends the account's other sessions and keeps the current one; an instance administrator may
end a session but not reset a password; an audit record is written with its action and the action fails if the
record cannot be written; a restore enforces expired edit-history retention and invalidates all sessions and
outstanding invitations before exposure, while a password changed after the backup may be lost and safe recovery is
unresolved; the Markdown subset is restricted with inert disallowed links and no remote images; the invitation
encoding and safe default rate-limit thresholds are delegated; and the generator, migration tool, cursor encoding,
and counter serialization are delegated within their specifications. What stays open after ADR 0015 is the
appointment and demotion interface, acceptance, confirmation, and audit; the operator command's shape and account
identification; the password-change operation, confirmation, concurrent sessions, and audit; which sessions an
administrator may end and the audit storage, retention, and readers; the audit field set; the restore mechanism,
evidence, authority, and credential-rollback handling; the exact Markdown syntax and display details; the invitation
entropy floor, length, digest algorithm, delivery, revocation, and rate-limit keys and windows; and role-hierarchy
restrictions beyond this record and the creator's role-loss transition.
The product specification adds: instance identity and identifier formats, username and display-name rules, what
instance-administrator authority includes beyond the confirmed powers, deployment-setup command shape, invitation
policy and revocation, the server-administrator appointment and demotion operations and interfaces, whether a
target accepts an appointment, role-hierarchy restrictions beyond administrator-to-administrator removal, other
role-removal edges, creator role-loss behavior, the default member role's permissions, the Administrator role's
permissions beyond the confirmed administrator powers and its management, channel naming constraints and
visibility, direct-message conversation reuse, self-messaging, read state, and other administrator powers, transport
representation of the late-edit error, retention configuration and boundary, backup operator
configuration/schedule/type and expiry enforcement, safe handling of a credential changed after a backup, the
ledger's contents and reapply order, replica/client-cache/event-log scope, independently saved recipient copies,
current server-channel content access, admin edit, other administrator server deletion, DM administrator deletion,
the exact Markdown syntax, disallowed-link and image-syntax display, rendering location and stored form, and account
lifecycle including message handling on account deletion. Ask before settling any of them in a specification.

## Repository rules

The global agent rules in `~/.config/opencode/AGENTS.md` apply here, including the documentation pass before
every commit and the rule that commands requiring root are handed to the user to run.

When documentation and an accepted decision disagree, correct the documentation; approved policy changes only
through a new record (ADR `0014`).
