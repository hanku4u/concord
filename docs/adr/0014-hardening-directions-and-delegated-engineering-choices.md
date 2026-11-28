# 0014 Hardening directions and delegated engineering choices

- **Status:** superseded by 0016 (accepted 2026-11-28; kept for rationale)
- **Supersedes:** none

## Context

The accepted records left a set of security items open and a second set of engineering choices unspecified. The
user reviewed both and approved the directions below. The security items are the connection state of a revoked
session, the source a rate limit counts, audit durability, invitation code storage, and the protection of the
deletion ledger. The engineering items are the tools and mechanisms ADR 0012 left unnamed, the minimum shape of
the frontend extension API v1, and the handling of contradictions found in the specification set.

The directions are narrower than a specification. Each one fixes a property the implementation must have and
leaves the mechanism that provides it open, because choosing a tool or a value now would settle something the
records have not examined. No numerical value is approved here: not an entropy floor, not a rate-limit threshold,
not a hop count, not a propagation interval. Where an item below is not answered, it stays open exactly as the
earlier record left it, and an implementer must not read this record as answering it.

This record changes no specification and authorizes no implementation. The specification set is still
`proposed`; the full set must be completed and reviewed, and implementation starts only on the user's separate
request. Administrator lifecycle items — appointing and removing instance administrators, the server
administrator appointment operation, and account recovery or credential reset — are not decided here and remain
open.

## Decision

### A revoked session's WebSocket connection is closed

When a session is revoked or ended, every open WebSocket connection authenticated by that session is closed. The
closure follows the revocation; the connection is not left open until the next revalidation, and it is not kept
alive on the reasoning that the next delivery would find nothing authorized.

- "Revoked or ended" means the session has been made invalid: sign-out, a revocation mechanism a specification
  defines, or administrator-initiated session termination if that is later approved. A session that has merely
  reached its absolute or idle deadline is a separate case; what its connection does stays open with ADR 0012's
  A23 item.
- The closure follows the revocation, not a delivery attempt, a client message, or the next scheduled
  revalidation. It sets no numerical interval and no propagation mechanism: "promptly" means without waiting for
  any of those.
- The 30-second revalidation ADR 0012 requires stays in force as the safety net for a revocation this path misses.
  Closing promptly does not replace it, and the revalidation interval is unchanged.
- Already-delivered content is not retracted (ADR 0010, unchanged).
- This is a session decision, not an authorization decision, and the two are separate:

  | Event | Effect on the connection |
  | --- | --- |
  | The session is revoked or ends | The connection is closed; every stream on it ends |
  | Access to a resource is lost — membership removal, loss of a role or administrator status, private-channel access revocation | Delivery stops for that resource's events; the connection stays open and unrelated streams, including direct messages, continue (ADR 0010, unchanged) |

  A session revocation is not a reason to close one server's stream and leave the rest running, and a lost
  membership is not a reason to close the socket.
- The mechanism that carries a revocation to a live connection, whether a connection is closed by the process that
  performed the revocation or by the process that holds it, the close code and any reason text, how a client is
  told apart from a network failure, whether a receive-only connection is treated the same, keepalive behaviour,
  and whether revalidation re-checks subscriptions stay open (A23; areas 4 and 5).

### A rate limit counts a source established through the trusted proxy

Registration, sign-in, and invitation acceptance are rate limited per client source, and the source is established
from the request as it arrived through the deployment's trusted proxy chain (ADR 0003; ADR 0011). A forwarding
header is honoured only when it arrives from a configured trusted proxy, and an untrusted request cannot choose
the value the limit is keyed on.

- The three domains stay separate, as ADR 0003 and ADR 0011 require. This record changes how a source is
  established in each, not whether they are separate or what their thresholds are.
- The reason is the approved topology: one TLS-terminating reverse proxy serves the frontend and API and forwards
  to a backend reachable only through it (ADR 0012). Every request therefore arrives from the proxy. A limit keyed
  on the socket address counts the whole deployment as one client and throttles everyone together, and a limit
  keyed on an unvalidated client-supplied header lets a client mint a fresh key per attempt and never reach the
  limit. Both failures make the limit decorative.
- The header name or names, the number of trusted hops and how the chain is walked, how the trusted proxy or
  proxies are configured and named, the configuration keys and their defaults, what happens when the chain is
  ambiguous or a header is missing, whether the proxy or the application enforces each limit, and the thresholds,
  windows, keying beyond source, and refusal response stay open (A8; Q7; area 6).
- The trust boundary is configured, not assumed: a forwarding header that cannot be attributed to a configured
  trusted proxy is not authoritative, which is what source verification means here. What a deployment does when
  no trusted proxy is configured, and whether it refuses, falls back to the socket address, or fails to start,
  stays open with the rest of the configuration item.

### Audit records are durable

An action the accepted records require to be audited produces a durable audit record: a record written to durable
storage that survives a restart of the process and is not held only in memory, dropped as a best-effort log line,
or emitted only to a stream an operator may not have collected (ADR 0003; ADR 0011).

- Durability is the whole of what this record adds to the audit rule. The field set, storage technology, retention
  period, readers, whether refused attempts are recorded, whether an audited action produces a user-visible
  record, and whether further actions are covered stay open (A18; O7).
- Whether the audit record commits in the same transaction as the action it describes, in a separate append-only
  store, or by some other ordering, and what happens to the action when the audit write fails, are open. This
  record does not make the audit record and the action atomic; it requires that a record which is said to exist
  actually persists.
- An audit record still identifies the access rather than copying content, and still carries no credential,
  session value, or invitation code (ADR 0003; ADR 0011).

### Invitation codes are high-entropy and stored as a digest

An invitation code is generated at high entropy from a cryptographically secure random source and stored as a
digest, not as the code itself. Acceptance verifies the presented code against the stored digest; the code at rest
is not a usable invitation for anyone who can read the stored data or a copy of it (ADR 0011, which left the
storage form open).

- The code remains a single-use bearer secret, valid before 24 hours from issuance and invalid at exactly that
  instant (ADR 0002; ADR 0011).
- The numerical entropy floor, the length, the encoding, and the format of the code are open. "High entropy" is the
  property; any specific figure here would be a value this record has not examined.
- The digest algorithm, whether the digest is salted or peppered, where the secret for that lives, how acceptance
  looks a code up without a verbatim copy, and whether any part of the code or digest appears anywhere else are
  open. This record does not approve a particular algorithm, and the digest is not assumed to be unsalted.
- The log rule is unchanged: an invitation code never appears in a log Concord writes, including error bodies,
  crash reports, metric labels, and audit records (ADR 0011). Whether a digest may appear in a log is not decided
  here.
- Delivery channels, the link mechanism and its referrer and log handling, revocation, targeting, reissue, whether
  a refused acceptance consumes a code, and the acceptance rate limits stay open exactly as ADR 0011 recorded
  them; the rate-limit source rule above applies to the acceptance domain.

### The deletion ledger is independently protected and its reapply is verifiable

The deletion ledger ADR 0010 places outside the database being restored is independently protected, and a restore
can verify both the ledger and the reapply before exposing data.

- **Independent protection.** The ledger's protection does not depend on the database or backup system being
  restored. Restoring the database, handling its backups, or compromising either must not give write access to the
  ledger or the ability to discard it. The protection mechanism — access control, custody of keys, storage-level
  immutability, or another means — is open.
- **Verifiable.** Before a restore exposes data, the operator's procedure must be able to establish two things and
  must not proceed on a claim that has not been established: that the ledger is intact and covers the period the
  restore needs, and that the reapply of deletions to the restored data completed. ADR 0010 already requires the
  restore to fail closed until the reapply completes and left "what evidence shows the reapply completed" open;
  this record requires that such evidence exists and can be checked.
- The mechanism of verification and the evidence it produces are open: a digest chain, per-record sequence
  numbers, signed checkpoints, a reapply receipt, or another scheme. This record approves no technology.
- Fail-closed behaviour is unchanged and is not weakened: a ledger that is unavailable, incomplete, or fails
  verification keeps the restored data closed (ADR 0010).
- The ledger's storage technology and location, contents, retention period and its enforcement, the reapply order
  and races, who authorizes a restore, and whether a restore is audited stay open (ADR 0010; M4; O6).
- ADR 0010's scope is unchanged: the exception to ADR 0001's source-of-truth rule covers the deletion ledger only.
  Whatever provides the ledger's independent protection, this record approves no other external durable store.

### Engineering choices within approved constraints are the implementer's

Where an accepted record fixes a property or a constraint and leaves the tool or mechanism open, choosing that
tool or mechanism is an implementation decision. It needs no further user approval and no new record, provided the
choice satisfies every constraint the approved records and specifications state for that item.

The items this covers, from ADR 0012, are examples rather than the whole list:

| Open item | Constraint the choice must satisfy |
| --- | --- |
| The OpenAPI-to-TypeScript generator, its version, and its command | The OpenAPI schema is the source; the generated TypeScript is committed and not hand-edited; CI regenerates it and fails on drift |
| The migration tool and whether migrations are applied automatically or as an explicit operator step | Forward-only; no down-migration ships; rollback is a restore of a pre-upgrade backup and previous packages, which must also clear the deletion-ledger gate |
| The cursor's encoding and the details of its opacity | List responses paginate by a cursor that identifies a position in a defined order, never by an offset |
| How the per-stream counter is serialized against concurrent appends | A lower counter value always committed before a higher one in the same stream; no order is claimed across streams |

- The property is not delegated with the tool. An implementer may choose the generator; it may not choose offset
  pagination, a down-migration, or a global event sequence. A choice that would change an approved constraint is a
  new decision, recorded as a new record, not an implementation detail.
- The choice and its pinned version are recorded where the implementation records dependencies, following
  `docs/README.md`'s rule that a specification adding a dependency lists it with a specific version. The choice
  must also keep the tests hermetic as `docs/README.md` requires.
- The delegation does not reach a product, security, authority, or policy question, a value a record has not
  examined, or an item a record lists as an open decision for the user. The administrator lifecycle items,
  audit retention and readers, the invitation entropy floor and digest algorithm, the trusted-proxy configuration
  and hop rule, and the ledger's contents and verification mechanism are not delegated by this record, even where
  an implementer would find choosing them convenient.

### Frontend extension v1 has a minimum shape

Two parts of the frontend extension API v1 are required, not left to the catalogue: a versioned manifest, and at
least one documented navigation contribution point.

- **Manifest.** An extension ships a manifest in which it declares the interface version it targets, which is the
  declaration ADR 0012 requires. The manifest's format, its field names, its serialisation, how the host reads it,
  and what else it may declare are open.
- **One navigation contribution point.** v1 documents at least one point through which an extension contributes
  an entry to the application's navigation. The entry's label, icon, placement, ordering, visibility rules, and
  destination, and the contract an extension implements to supply them, are the point's contract to define and are
  open.
- This is a floor and not the catalogue. Additional points, the full catalogue, each point's contract, the import
  specifier and package layout, the build and verification steps, the compatibility rules within v1, the CSP
  interaction, and the distribution, install, and removal workflow stay open (E1 to E6). The `07` P23 candidate
  list stays illustrative and approves nothing.
- Trusted build-time extensibility is unchanged: the runtime loads no untrusted third-party code, and an extension
  runs with the trust of the build that included it (ADR 0001; ADR 0012). An extension still cannot bypass backend
  authorization, the generated contract, the CSRF defence, the WebSocket handshake and origin check, or the
  rendering policy.
- The backend keeps source-level extensibility only. This record adds no backend interface, manifest, hook, or
  loader (ADR 0012, unchanged).

### Documentation contradictions are corrected without changing approved policy

Where a review or check reports that a specification document contradicts an accepted record, or contradicts
another part of the approved set on a matter those records decide, the contradiction is corrected in the
documentation so that the documents agree with the accepted record.

- The correction restores the approved policy. It does not choose between two policies, resolve an open question,
  change a status, add or remove an open question, or settle a product decision.
- A contradiction that cannot be corrected without deciding something is reported to the user instead of being
  edited. A disagreement about an open question is not a contradiction and is left as it stands.
- The correction happens in a documentation pass the user approves, and it follows `docs/README.md`'s review rule
  that findings are advice applied only when the user asks. This record edits no specification and authorizes no
  implementation; the specification set stays `proposed` until the whole-set review and the user's resolutions.

## Relationship to the earlier records

No earlier record is superseded and every one keeps its status and wording. Each decision above narrows an item an
earlier record left open, or records how the documentation is maintained; none changes what an earlier record
decided. A reader applies the records together.

- **ADR 0012.** The closed connection on revocation answers one half of its A23 open item; the expiry half, the
  enforcement mechanism, the close reporting, receive-only treatment, keepalive, and subscription re-checking stay
  open. The rate-limit source rule narrows the settings ADR 0012 left open. The delegated-engineering direction
  covers its generator, migration-tool, cursor-encoding, and counter-serialization items without deciding any of
  them. The extension minimum narrows E1 and E2. Its deployment topology, cookie, lifetime, revalidation interval,
  ordering, delivery, pagination, versioning, and forward-only migration decisions are unchanged.
- **ADR 0010.** Its delivery-time authorization rule is unchanged, and this record deliberately keeps the two
  events apart: a lost resource authorization filters that resource and keeps the connection; a revoked session
  closes it. Its ledger exception is unchanged in scope and fail-closed behaviour; this record adds the
  independent-protection and verifiability properties without choosing a storage or verification technology.
- **ADR 0011.** Invitation secrecy is unchanged; the storage form it left open is now a digest, with every format
  and algorithm value still open. Its audit coverage and content-free record rule are unchanged; durability is
  added beside them without deciding commit coupling, storage, retention, or readers. Its separate acceptance
  rate-limit domain is unchanged, with the source rule applied to it.
- **ADR 0003.** Its rate-limit and audit open items are narrowed by the two rules above in the same way: the
  property is fixed, the settings are not. Session revocation still ends a session, and only a digest of the
  credential is stored.
- **ADR 0001.** Its PostgreSQL source-of-truth clause and the single ledger exception are unchanged.

| Earlier record decided or left open | This record decides | Still open |
| --- | --- | --- |
| Revalidation at least every 30 seconds, and whether a revoked or expired session's connection is closed or its next exchange refused (ADR 0012; A23) | A revoked or ended session's connection is closed without waiting for revalidation or a delivery; a lost resource authorization still filters only that resource (ADR 0010) | The expiry-only case, the propagation and enforcement mechanism, the close code and reporting, receive-only treatment, keepalive, and subscription re-checking |
| Registration and sign-in limits, and a separate invitation-acceptance limit, configurable by the operator; thresholds, keying, defaults, and keys open (ADR 0003; ADR 0011; A8; Q7) | The counted source is established through the deployment's configured trusted proxy chain; a forwarding header that cannot be attributed to a trusted proxy is not authoritative | Header names, trusted-hop rule, configuration keys and defaults, the unset default, ambiguous-chain behaviour, enforcement location, thresholds, windows, further keying, and the refusal response |
| Audited administrator actions, with storage, retention, readers, field set, and refused attempts open (ADR 0003; ADR 0011; A18; O7) | An audited action produces a durable record that survives a restart | Same-transaction or append-only commit, storage, retention, readers, field set, refused attempts, and the action's fate when the audit write fails |
| Invitation code secrecy, with entropy floor, length, encoding, and verbatim-versus-digest storage open (ADR 0011; Q7) | High-entropy generation from a CSPRNG, stored as a digest | The numerical floor, length, encoding, digest algorithm, salting or peppering and its secret, lookup form, delivery, link mechanism, revocation, targeting, reissue, and rate limits |
| The ledger lives outside the restored database, must outlive backups, and a restore fails closed until reapplied; storage, contents, reapply procedure, and evidence open (ADR 0010; M4; O6) | The ledger is independently protected from the database and its backups, and the reapply is verifiable before exposure | Storage technology and location, contents, retention enforcement, reapply order and races, the verification mechanism and evidence, restore authority, and whether a restore is audited |
| The generator tool and command; the migration tool and application mode; cursor encoding; counter serialization (ADR 0012; S3; S4; O4; M1) | Choosing them is an implementation decision within the stated constraints, recorded with the implementation's pinned dependencies | The choices themselves |
| A frontend extension API v1 with the extension-point catalogue, manifest, and contracts open (ADR 0012; E1 to E6) | v1 includes a versioned manifest and at least one documented navigation contribution point | The manifest format and fields, the point's contract, further points, the catalogue, packaging, compatibility rules, build and verification, CSP, and distribution |
| Specification review reports contradictions (proposed `docs/`; `docs/README.md` review rules) | A reported contradiction with an accepted record is corrected in the documentation without changing approved policy | Any contradiction that needs a decision, and every open question the set still carries |

Everything else the earlier records left open stays open exactly as they recorded it, including session boundary
semantics, the revocation mechanism and HTTP latency, the origin and handshake configuration, appointment and
recovery, audit readers, event-log retention and replay, the ledger's contents and restore authority, package
names, proxy configuration, and federation.

## Options considered

### A revoked session's connection: wait for revalidation, refuse the next exchange, or close it

Waiting for the next revalidation keeps a revoked credential receiving for up to the interval, which is exactly
the exposure a revocation is meant to end; the interval exists as a safety net, not as a target. Refusing only the
next exchange leaves the connection and every open stream alive until the client happens to send or the server
happens to deliver, so a quiet client keeps a socket the server has already decided is unauthenticated. Closing on
revocation was chosen: the session is the thing every stream on the connection depends on, so once it is gone there
is no stream to keep. The cost is a propagation path from whoever revokes to whoever holds the connection, and a
client that cannot easily tell an intentional closure from a dropped network connection — both left open.

### The rate-limit source: socket address, client header, or trusted chain

Keying on the socket address in the approved single-proxy topology counts the proxy, so one client's attempts
exhaust everyone's allowance and the limit becomes an outage. Keying on whatever forwarding header arrives lets a
client set the header per attempt and evade the limit entirely, which is worse than no limit because it looks
enforced. Deriving the source through a configured trust boundary was chosen: it is the only option that both
distinguishes clients and refuses a client-chosen key. The cost is configuration the deployment must get right,
and what it does when that configuration is absent is left open with the rest of the item.

### Audit: a log line, an in-memory buffer, or a durable record

A log line routed to a stream nobody configured, or an in-memory buffer, is lost on restart and gives the operator
no basis for saying an access was recorded; ADR 0011's powers would then be audited only in name. A durable
record was chosen as the minimum. The cost is that audit writes enter the failure path of the actions they
describe, which is why commit coupling and the action's fate on a failed write are left open rather than decided
in passing.

### Invitation storage: verbatim, digest, or reversible encryption

Storing the code verbatim makes every copy of the stored data — a backup, a replica, a support export — a set of
working invitations, which defeats the single-use and expiry rules. Reversible encryption puts the same value one
key away and makes the key the single point of exposure. A digest was chosen: the stored form cannot be presented
as an invitation, and verification only needs to compare, not recover. The cost is that the code can never be
re-displayed to the issuer after creation, and that any lookup must work without a verbatim copy — both format
decisions left open.

### The ledger: same protection as the database, or independent protection with verification

A ledger under the same backup regime, credentials, and failure domain as the database shares its fate: a restore
that reverts the database may also revert the ledger that was supposed to correct it, and access that reaches the
database reaches the record of what was deleted. Independent protection was chosen, with verifiability beside it,
because ADR 0010's fail-closed gate is only as strong as the operator's ability to tell an intact ledger and a
completed reapply from an assumed one. The cost is a second thing to operate and a verification step in the
restore procedure; neither technology is chosen here.

### Engineering choices: decide each now, leave them open indefinitely, or delegate within constraints

Deciding each tool now would spend the user's attention on questions that the constraints already bound, and would
pin versions before the repository has a manifest to pin them in. Leaving them open indefinitely reads as "no
answer" and stalls implementation on questions the records have effectively answered. Delegating them within the
stated constraints was chosen: the property stays approved and reviewable, the mechanism is the implementer's, and
a choice that would change the property returns as a new record. The cost is that a reviewer must check a chosen
tool against its constraint rather than against a named dependency, and that the boundary between "engineering
choice" and "policy question" has to be read case by case.

### Extension v1: catalogue-first, a manifest and one point, or nothing until the full catalogue

Catalogue-first would require the full set of extension points to be designed before any of them can be used, which
is the largest possible commitment at the point of least information. Waiting for the full catalogue leaves v1 with
no defined shape at all. A versioned manifest plus one navigation contribution point was chosen: it is the smallest
surface that proves the versioned interface works end to end — an extension declares what it targets and visibly
changes the application — without approving points nobody has specified. The cost is that an early extension can do
very little, and that the one point's contract still has to be designed.

## Consequences

Easier:

- A revocation takes effect on the live channel the user is actually using, instead of waiting for a timer.
- The two connection events are named separately, so an implementation does not have to guess whether a lost
  membership closes a socket or filters a stream.
- Rate limiting can be enforced meaningfully behind the approved single-proxy topology.
- An operator can point at a persisted audit record, an invitation stored only as a digest, and a restore whose
  reapply was checked rather than assumed.
- Implementation is no longer blocked on tool choices the constraints already bound, and the frontend has a
  smallest working extension shape to build against.

Harder:

- Session revocation needs a path to live connections, which is a new mechanism to specify and test.
- The rate-limit source rule adds configuration that must be right: a misconfigured deployment either throttles
  every client as one or cannot attribute a source at all.
- Durability puts audit writes into the failure path of audited actions, and the open commit-coupling question has
  to be answered before those actions are implemented.
- Digest storage removes any ability to re-display an invitation code, and adds a lookup and digest design that a
  verbatim store did not need.
- Independent ledger protection is a second protected store to operate, and its verification must be exercised in
  the restore procedure or it will be discovered during an incident.
- Delegation shifts review effort from "is this the approved tool" to "does this tool meet the constraint", which
  is a judgement a reviewer has to make and record.

Adopted improvements, approved with these directions:

- A revoked session's WebSocket connection closes without waiting for revalidation, while a lost resource
  authorization still filters only that resource.
- Rate limiting counts a source established through the deployment's trusted proxy chain.
- Audited actions produce durable records.
- Invitation codes are high-entropy and stored as digests.
- The deletion ledger is independently protected and its reapply is verifiable, with the restore still failing
  closed.
- Engineering choices inside approved constraints belong to the implementer and are recorded with the
  implementation's pinned dependencies.
- Frontend extension v1 includes a versioned manifest and at least one documented navigation contribution point.
- Reported documentation contradictions are corrected without changing approved policy.

Prerequisites before implementing the affected areas:

- The closure path, the close code, and the client's way of telling an intentional closure apart must be specified
  with area 4 before real-time delivery is implemented.
- Trusted-proxy configuration, its unset default, and the header and hop rule must be specified with areas 2
  and 6 before rate limits are implemented.
- The audit commit rule and the action's behaviour when the audit write fails must be specified before any audited
  action is implemented.
- The code format, entropy floor, and digest design must be specified with area 2 before invitation issuance is
  implemented.
- The ledger's protection and verification must be specified with area 6 before the restore procedure is written.
- The manifest and the navigation point's contract must be specified with area 7 before any extension point is
  exposed.

Deferred:

- Every numerical value this record declines to set: entropy floor, code length, rate-limit thresholds and
  windows, trusted-hop counts, revalidation mechanics, and retention periods.
- Administrator lifecycle: appointing and removing instance administrators, the server-administrator appointment
  operation, account recovery, and administrator credential reset or session termination (ADR 0003; ADR 0009;
  ADR 0010; ADR 0012; ADR 0013).
- Federation, runtime plugins, file uploads, horizontal scaling, and GitLab SSO (ADR 0001, unchanged).

Not decided by this record; do not infer it from it:

- Any numerical entropy floor, code length, code encoding, digest algorithm, salting, or pepper for invitation
  codes.
- Any audit storage, retention period, reader set, field set, or whether audit and action commit together.
- Any header name, hop count, trusted-proxy configuration key, threshold, window, or refusal response for rate
  limiting, or that the proxy rather than the application enforces a limit.
- Any close code, reason text, propagation mechanism, or interval for closing a revoked session's connection, or
  what an expired-only session's connection does.
- Any storage technology, protection mechanism, verification scheme, or evidence format for the deletion ledger,
  or that the protection introduces a second approved external store.
- Any generator, migration tool, cursor format, or serialization mechanism as the chosen one; only that the choice
  is the implementer's within the constraints.
- Any manifest field, format, or additional extension point, or that a navigation entry may contribute a route,
  permission, or backend behaviour.
- Any change to an approved product policy, and any resolution of an open question, under the documentation
  correction direction.
