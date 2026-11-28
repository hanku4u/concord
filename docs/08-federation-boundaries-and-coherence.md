---
status: proposed
description: Records the approved first-release foundations a later federation must preserve, the intended later capabilities and explicit non-goals, the risks, the open decisions that must be settled before any federation design, and a read-only cross-spec coherence inventory.
---

# 08 Federation boundaries and coherence

## Purpose

This document covers area 8 of the planned specification set, "Federation boundaries and coherence". It does three
things and nothing else:

1. It records, with sources, the approved first-release decisions that a later federation must preserve, and the
   narrow claim of compatibility those decisions actually make.
2. It records the federation capabilities the user intends to build later, the explicit non-goals, the risks any
   later design must face, and the decisions that must be settled before that design exists.
3. It contains a read-only inventory of contradictions, ambiguities, and implementation blockers across the
   non-superseded specifications and ADRs, so the user can see them in one place.

It does not design a federation protocol, a discovery mechanism, a trust model, an identity mapping, a transport,
an authorization model for remote entities, or a data model. It proposes no schema, API, event, configuration key,
or code. It promises no eventual compatibility beyond preserving the approved requirements listed below. A
federation implementation would need its own approved design, and ADR 0001 recommends that the security and trust
model receive a detailed specification of its own before that work starts.

Federation is not in the first release. ADR 0001 records it as later work inside one trusted corporate
environment: independently resourced departments run their own deployments, discover each other's users, exchange
direct messages, and join other departments' servers and channels. No federation protocol, discovery mechanism,
identity mapping, or trust model is approved (ADR 0001; `AGENTS.md`, "Later, not the first release").

This document builds on ADR 0001 (architecture), ADR 0002 (domain decisions), ADR 0003 to ADR 0006
(authentication and WebSocket security), ADR 0007 to ADR 0009 (roles, administrators, and recovery), ADR 0010
(instance-administrator membership, the deletion-ledger exception, and delivery-time authorization), ADR 0011
(invitation secrecy, administrator-access accountability, and safe Markdown), ADR 0012 (first-release defaults
for sessions, server authority, messaging, the API contract, deployment, and extensibility), ADR 0013
(signed-in known-password change and the administrator private-channel rule), ADR 0014 (revoked-session
connection closure, trusted-proxy rate-limit sources, durable audit, digest-stored invitation codes, the
independently protected and verifiable deletion ledger, delegated engineering choices, and the frontend
extension v1 floor), ADR 0015 (administrator appointment and demotion, operator-run instance-administrator
lifecycle, the password-change and administrator session rules, the audit coupling, restore corrections before
exposure, the restricted Markdown subset, and delegated invitation encoding and rate-limit defaults), and the
proposed `01-product-domain.md` to `07-frontend-extensibility.md`. It contradicts none of them. It applies
none of the inventory findings below as a policy decision; per `docs/README.md`, review findings are advice,
not edits. Earlier revisions recorded ADR 0010 to ADR 0014. This revision records ADR 0015 in the foundations,
risks, inventory, tests, and acceptance criteria, and reflects the completed reconciliation of `01` to `07`
with ADR 0012 to ADR 0015. It edits only this document; no ADR, other specification, or
application file is changed.

### How statements are classified

Every statement below is one of three things, and the kind is marked where it is not obvious:

- **Confirmed** — a requirement the user has approved, recorded in an accepted ADR or in an earlier proposed
  specification, quoted or closely paraphrased with the source.
- **Derived** — a consequence that follows necessarily from a confirmed decision, such as a boundary rule that
  follows from "no federation is implemented in the first release". A derived statement is not a new policy
  choice; if it is disputed, the confirmed decision it cites governs.
- **Open** — deliberately not decided. Marked `F<n>` and repeated in "Open questions". Only the user answers
  these.

This document makes no product proposals. Where a later design needs a choice, the choice is listed as an open
question rather than guessed. Naming an axis of choice in an open question is not choosing a direction.

## Scope

In scope: the v1-to-federation boundary; the approved foundations federation must preserve; the intended later
capabilities; explicit non-goals; the distinction between federation, horizontal scaling, and the event log; the
risks any later design must face; the open decisions that gate any federation work; a read-only coherence
inventory; and documentation-only checks plus conditional acceptance cases for later work.

Open in this document rather than out of scope: the federation scope and sequencing (`F1`), instance identity and
discovery (`F2`), trust and governance (`F3`), cross-instance identity mapping (`F4`), remote membership and
authorization (`F5`), cross-instance direct messages (`F6`), delivery and failure behaviour (`F7`), cross-instance
authentication and live revocation (`F8`), deletion and backup across instances (`F9`), audit and privacy (`F10`),
compatibility and versioning (`F11`), and the boundary with scaling, extensions, SSO, and operations (`F12`).

Out of scope: a federation protocol, transport, wire format, discovery protocol, trust establishment mechanism,
credential or key management, remote-entity schema, cross-instance API operation, cross-instance WebSocket event,
federation-specific configuration key, migration of existing data into a federation, merging two instances, and
implementation of any kind. Horizontal scaling, runtime plugins, GitLab SSO, file uploads, and voice or video
remain separately deferred (ADR 0001).

## Terms

| Term | Meaning |
| --- | --- |
| **Instance** | One independently operated Concord deployment: its backend process, PostgreSQL database, frontend build, accounts, servers, channels, and messages. It is the uniqueness and authorization boundary in the first release (`01-product-domain.md`, "Instance"; ADR 0001, ADR 0002). |
| **Home instance** | The instance that holds an account's record. In the first release every account is local to exactly one instance, and an account is identified together with that instance (ADR 0001; `01-product-domain.md`). |
| **Remote instance** | Any instance other than the one a request is being evaluated on. No remote instance exists as a product concept in the first release; the term is used only to describe the later boundary. |
| **Remote account** | An account whose home instance is not the instance evaluating a request. No representation, access, or authority for a remote account is approved. |
| **Host instance** | The instance that holds the resource a request or connection is evaluated against, such as the instance hosting a server or conversation. In the first release this is always the only instance. |
| **Federation** | Later exchange of users, direct messages, servers, and channels between independently resourced instances inside one trusted corporate environment (ADR 0001). It addresses organizational boundaries and data ownership, not load. |
| **Peer** | A remote instance that a deployment has some relationship with. Whether a peer relationship is configured, discovered, or otherwise established is `F2` and `F3`; no relationship type is defined here. |
| **Discovery** | Finding users, servers, or instances on another deployment. No mechanism is approved. |
| **Trust relationship** | Any basis on which one instance accepts identity, content, or authority from another. No trust model is approved; "one trusted corporate environment" is context, not a mechanism (ADR 0001). |
| **Federation transport** | Any channel that carries federation traffic between instances. None is approved. The transactional event log is explicitly not one (ADR 0001). |
| **Horizontal scaling** | Running more backend processes, replicas, caches, or brokers for one instance's load. It is separate later work and is not federation (ADR 0001). |
| **Compatibility claim** | The promise this document does and does not make about a future federation reusing v1 decisions, data, or interfaces. It is stated in "What compatibility is and is not promised". |

## Approved first-release foundations

The table traces each approved foundation federation must preserve to its source. "Left open" names what the
foundation does not settle; none of it is settled here.

| # | Foundation | Approved statement | Source | Left open |
| --- | --- | --- | --- | --- |
| FDN-1 | Instance boundary | One deployment — an instance — holds its own accounts, servers, channels, and messages. It is the uniqueness scope for usernames and the namespace for identities. A later federation layer connects instances; the first release exchanges no data between them. | ADR 0001; ADR 0002; `01` "Instance"; `AGENTS.md`, "First release" | Instance identity format and how it is established (Q1) |
| FDN-2 | Instance-aware identity | Every account and every referenced entity is identified together with the instance that owns it, so a later federation layer can distinguish local from remote entities without remodelling. | ADR 0001; ADR 0002; `01` "Instance-aware identity"; `03` "Decision inputs" | The identifier representation (Q4); how a remote entity is represented |
| FDN-3 | Username and display-name scope | A username is unique within one instance and is the sign-in handle; a display name need not be unique. | ADR 0002; `01` "Account, username, and display name" | Normalization, case rules, constraints, mutability (Q2, Q3) |
| FDN-4 | Session binding and cross-instance refusal | A session is bound to one instance and one account. A session issued by one instance authenticates nothing on another, and an instance administrator's authority does not apply to another instance's server. The WebSocket handshake presents the session with the same session cookie, and an open connection is revalidated against current session state at least once every 30 seconds, beside each event's delivery-time authorization. When a session is revoked or ended, every open WebSocket connection authenticated by it is closed without waiting for the next revalidation, which remains the safety net; that is a session event, distinct from losing access to a resource, which filters only that resource (FDN-14). | ADR 0003; ADR 0004 to ADR 0006; ADR 0012; ADR 0014; ADR 0015; `02` P17 and T14; `03` "Scope" and T32; `05` T7 | The session credential's digest and revocation mechanism, the literal cookie name and expiry, origin configuration keys and comparison, the expiry-only connection case, the closure's propagation mechanism, close code, reason text and reporting, receive-only treatment, keepalive, subscription re-checking, and any cross-instance bound (A1, A21 to A23; F8) |
| FDN-5 | Instance-scoped authorization | Every authorization decision is made within one instance, at instance, server, channel, message, or conversation scope, against current state. A WebSocket connection adds no authority of its own. | ADR 0001; ADR 0010; `03` "Authorization model"; `04` "Authorization boundary"; `05` "Authorization" | The role catalogue, the appointment and demotion operation, overrides, private-channel edges beyond the all-administrator rule, and live-connection mechanics beyond delivery-time authorization (R1 to R6) |
| FDN-6 | Instance administrators and server-administrator counting | An instance may have multiple instance administrators; the first is established during deployment setup. An instance administrator is a server administrator only where it holds a current membership, automatically and without a per-server appointment; a non-member instance administrator is not a server administrator and gains no server content access. The status is separate authority evaluated beside the ladder, not the Administrator position, and a member instance administrator need not hold that position. Any member holding the Administrator position may appoint another server member as a server administrator, and may demote a member from Administrator to Member; a demotion is refused when it would leave the server without at least one administrator who is a current member. Instance-administrator authority is granted and withdrawn by an operator-run command-line action, subject to the same invariant. Every server must retain at least one administrator who is a current member. An instance administrator can always restore at least one server administrator to a server that has none, including a server it does not belong to, without gaining content access or membership by doing so. A recovery action is audited without copying content, and the record is durable (FDN-15). A private channel's creator cannot have access revoked while the creator counts as a server administrator, including as a member instance administrator. | ADR 0002; ADR 0003; ADR 0008; ADR 0009; ADR 0010; ADR 0011; ADR 0012; ADR 0013; ADR 0014; ADR 0015; `03` | Further instance-administrator permissions and the operator command's name, flags, prompts, credential input, packaging, re-run behaviour, live-versus-stopped operation, and account identification; the server appointment and demotion operation, interface, acceptance, confirmation, audit, and refusal; when and how the invariant and administrator counting are checked; the recovery mechanism and what it leaves behind, which account receives the restored authority, and whether the restored authority creates a membership; what happens when a private-channel creator loses administrator status (Q6, Q10, Q11; R1, R2, R4, R6) |
| FDN-7 | One deployment shape | The first release runs one backend process, one PostgreSQL database, and one public origin served through a TLS-terminating reverse proxy; the backend is reachable only through that proxy. Migrations are forward-only; rolling back a migrated release means restoring a pre-upgrade backup and previous packages, with the deletion-ledger gate reapplied. It assumes no replicas, shared cache, broker, or additional instance. Horizontal scaling is later work and separate from federation. | ADR 0001; ADR 0012; ADR 0014; ADR 0015; `06` "Deployment topology" | Proxy product and configuration, certificates, timeouts, keepalive, CSP, health checks, migration-chain version and checksum recording, serialization, expand-and-contract, and mismatch refusal, capacity targets, and upgrade policy; the migration tool and whether migrations run automatically or as an operator step are implementer choices within ADR 0014's and ADR 0015's constraints (O3, O4, O8) |
| FDN-8 | Transactional event log and delivery | A write that must produce a real-time effect records a domain event in the same transaction as the state change. Events are instance-qualified. Each channel and direct-message conversation is an ordering stream with an explicit per-stream counter, so a lower value always committed before a higher one in that stream; no order is promised across streams or between message and control streams. Delivery is at-least-once, clients deduplicate by the event's stable identifier, and a client that cannot resume resyncs current state over HTTP. Event rows carry identifiers and metadata, never a message body. How the counter is serialized against concurrent appends is an implementation choice within that ordering constraint, recorded with the implementation's pinned dependencies (ADR 0014; ADR 0015), and the rolled-back-counter treatment is part of that delegated mechanism. The log is internal to one deployment and is **not** the federation transport. | ADR 0001; ADR 0012; ADR 0014; ADR 0015; `04` Terms, P1, P2, P10; `05` P26; `06` Risk 3 | Control-event ordering, cursor durability and the replay/live handoff, slow-consumer policy, event-log retention and backups, replay refusal, reconnect behaviour, tombstones, and whether any cross-stream order is needed (M1 to M4) |
| FDN-9 | Registration, sign-in, invitations, and membership | Registration is open per instance once deployment setup completes; joining a server is invitation-only except the creator's automatic membership; invitations are single-use, valid before 24 hours from issuance, and invalid at exactly that instant. An invitation code is an unguessable single-use bearer secret generated at high entropy from a cryptographically secure random source and stored only as a digest, so the stored form cannot be presented as an invitation; acceptance verifies the presented code against that digest. Registration, sign-in, and acceptance attempts are each rate limited in the first release, configurable by the operator, as separate domains, and each counts a source established through the deployment's configured trusted proxy chain: a forwarding header is honoured only when it arrives from a configured trusted proxy, so an untrusted request cannot choose the counted source. A code never appears in a log Concord writes, and a link may carry it only if the invitation page and any redirect keep it out of `Referer` headers and the server keeps it out of logged request lines, query strings, and paths. Within those properties the implementer chooses the code's encoding and safe default rate-limit thresholds, and the operator may override the thresholds. | ADR 0001; ADR 0002; ADR 0003; ADR 0011; ADR 0014; ADR 0015; `01` "Membership and invitation"; `02` "Abuse prevention" | The invitation's numerical entropy floor, length, digest algorithm, salting or peppering and its secret, accept-side lookup form, whether links are offered, delivery channels, link mechanism, revocation, targeting, reissue, whether a refused acceptance consumes a code, and the already-member response (Q7, A8); the rate-limit header names, trusted-hop rule, configuration keys, windows, unset default, ambiguous-chain behaviour, further keying, and refusal response (A8); account lifecycle (Q15) |
| FDN-10 | Direct-message scope | A direct message is a 1:1 conversation between two distinct accounts on one instance; no third account takes part. Any two registered accounts on that instance may start one; no blocking exists. | ADR 0002; `01` "Direct message"; `04` F2; `05` "Messages, history, and direct messages" | Conversation reuse, self-messaging, read state, further administrator powers (Q6, Q12) |
| FDN-11 | Deletion, retention, and backups | Deleting a message removes current content and all previous versions from the active store. Previous versions are retained for a configurable period, 90 days by default. Deleted content may remain only in Concord-controlled backups, whose default retention is 90 days. Restored data must reapply deletions before exposure; the deletion ledger records deletion facts rather than content. It is the authority for deletions made after a backup, lives in a protected store outside the database being restored, is deliberately not reconstructible from it, must survive at least as long as any backup that could contain deleted content, and gates exposure fail-closed. Its protection is independent of the database and backup system being restored, so restoring or compromising either cannot grant write access to the ledger or discard it, and a restore must establish, not assume, that the ledger is intact and covers the needed period and that the reapply completed before exposure. Before exposure a restore also enforces expired edit-history retention, invalidates every session present in the restored data and every outstanding invitation, and so requires every account to sign in again; a password changed after the backup may revert to the earlier hash, so a superseded password can authenticate again, and safe handling of that credential rollback is explicitly unresolved. | ADR 0002; ADR 0010; ADR 0014; ADR 0015; `01` "Message retention and deletion"; `04` M4; `06` Risk 1 and P43 | Retention keys and boundaries, backup schedule and type, the ledger's storage technology and location, contents, retention enforcement, reapply order and races, verification mechanism and evidence, restore authority and audit, how retention is computed at restore time, how session and invitation invalidation are implemented and evidenced, the post-backup credential rollback, and cross-instance copies (Q16, M4, O5, O6) |
| FDN-12 | API and generated types | HTTP carries request/response operations under `/api/v1` and WebSockets carry real-time chat updates. The first release has one active contract version, and changes within it are additive, so an older generated client keeps working. The backend's OpenAPI schema is the source for frontend types; generated TypeScript is committed, deterministic, not hand-edited, and CI fails on drift. There is no federation operation and no cross-instance delivery in the first-release contract. | ADR 0001; ADR 0012; ADR 0014; ADR 0015; `05` "Actions with no first-release contract"; `05` "Dependencies on other documents" | Deprecation and retirement, the error envelope, WebSocket versioning and skew handling, generator output location, list order and invalid-cursor handling, and origin posture (S1 to S6); the generator tool, version, and command, and the cursor encoding and opacity details, are implementer choices within ADR 0014's and ADR 0015's constraints |
| FDN-13 | Extension boundary | Frontend extensions are trusted build-time code. The frontend exposes a documented, versioned public extension API whose first version is v1, and an extension declares the interface version it targets in a versioned manifest. V1 includes at least one documented navigation contribution point through which an extension adds an entry to the application's navigation. The backend has no plugin API, hook registry, manifest, dynamic loader, contributed route, permission, role, or event type, and no stable internal module API; it is extended by source changes in the operator's own build. Identifiers are opaque to extensions, and no extension may add an operation, event, role, permission, or cross-instance call. | ADR 0001; ADR 0012; ADR 0014; `07` P21, T21, E8 | The extension-point catalogue beyond the one navigation point, each point's contract, the manifest's format and fields, the navigation point's contract, import layout, compatibility rules within v1, build and verification, distribution, CSP, and whether a later extension may consume remote entities (E1 to E9) |
| FDN-14 | Delivery-time authorization | Every real-time event is authorized against current state immediately before delivery, not only at subscription. When access to a resource is removed, delivery stops for that resource's events while the connection stays open and unrelated direct messages continue. Already-delivered content is not retracted, and send authorization is unchanged. | ADR 0010; `04` P12a; `03` R5; `05` | Any bound beyond the delivery check, invalidation or cache eviction, reconnect behaviour, refusal reporting, and live DM events for instance administrators (R5, M5) |
| FDN-15 | Administrator access accountability and DM disclosure | Each instance-administrator view of current direct-message contents, each administrator view of a previous message version — a server administrator for a server message, an instance administrator for a direct message — each server-administrator deletion of another member's server message, and each instance-administrator server recovery is audited. A record names the acting account, the affected resource, the action, and the time; it identifies the access without copying content and contains no credential, session value, or invitation code. An audit record is durable: it survives a restart of the process and is not held only in memory, dropped as a best-effort log line, or emitted only to a stream an operator may not have collected. It is written as part of the action it records; if the record cannot be written, the action fails and reports failure, so a completed audited action always has its record. Users are told that instance administrators can access their direct messages, and the notice is available before an account relies on direct messages for privacy. | ADR 0003; ADR 0011; ADR 0014; ADR 0015; `01` "Administrator audit"; `02` "Administrator audit"; `03` | Audit storage, retention, readers, the full field set, the atomic mechanism that couples the record to its action, and whether refused attempts are recorded (A18; O7); the notice's placement, timing, and wording, and whether it covers administrator powers other than DM access; whether audit coverage extends to further actions (Q6, Q13) |
| FDN-16 | Safe message rendering | Messages may be Markdown or plain text. First-release rendering uses a restricted Markdown subset: ordinary formatting (emphasis and strong text), lists, blockquotes, inline and fenced code, and links; user-authored raw HTML is escaped and displayed as text, never interpreted as markup and not rejected outright; only `http`, `https`, and `mailto` links become navigable, so `javascript:`, `data:`, `vbscript:`, and every other scheme never does and a disallowed link renders as inert text; no remote image is loaded; and the renderer is a maintained sanitizer or allowlist renderer that the implementer selects and pins within that policy, accepting the security-update obligation. The policy covers every message body, including direct messages and previous versions, wherever rendering happens. | ADR 0011; ADR 0012; ADR 0015; ADR 0002; `01` "Message"; `04` M6 and P14 | The exact accepted syntax within the subset, how a disallowed link or image syntax is displayed, code highlighting, server/client rendering location, stored form, and length limits (Q14; M6; P14) |
| FDN-17 | Session lifetime, cookie, and CSRF | A session has a 30-day absolute lifetime from creation and a 7-day idle timeout from last authenticated use; authenticated use resets the idle window and never the absolute deadline. The session cookie is host-only, carries the `__Host-` prefix, and has `Secure`, `HttpOnly`, `SameSite=Lax`, `Path=/`, and no `Domain`. CSRF defence is a synchronizer token issued to the page and validated server-side; JavaScript never reads the session cookie for it, and `SameSite=Lax` does not replace it. | ADR 0003; ADR 0004; ADR 0005; ADR 0012; `02` | The literal name after the prefix, the expiry attribute and browser refresh, boundary inclusivity, which authenticated uses reset the idle window, the credential digest and revocation mechanism, the token's name, carrier, binding, rotation, lifetime, and error, and the cookie cleanup (A1, A14, A20, A21, A25, A26) |
| FDN-18 | Local credential change and recovery boundary | Passwords are hashed with Argon2id and accepted at 12 to 128 characters. A signed-in account that knows its current password may change it in v1; that is a credential change, not recovery. On success every other session of the account is revoked and the session making the change stays valid, and each revoked session's open WebSocket is closed immediately. The first release has no email verification and no self-service password reset or account recovery, and no administrator credential reset is granted; an instance administrator may end an account's session, and a session ended that way closes its WebSocket immediately. | ADR 0003; ADR 0012; ADR 0013; ADR 0015; `02` | Argon2id parameters and stored hash format, how the 12–128 range is counted and normalised, the change operation, confirmation or re-authentication, concurrent-session and idle-reset handling, audit, validation, and errors, which sessions an administrator may end and its interface and confirmation, whether an instance administrator may end another instance administrator's session, whether email is collected, and how the absence of recovery is disclosed (A2, A3, A7, A15, A19; Q13) |
| FDN-19 | Delegated engineering choices within approved constraints | Where an accepted record fixes a property or constraint and leaves the tool or mechanism open, choosing that tool or mechanism is an implementation decision: it needs no further user approval and no new ADR, provided it satisfies every constraint the approved records and specifications state, and the choice and its pinned version are recorded where the implementation records dependencies. Delegation does not move the property: a choice that would change an approved constraint is a new decision. It does not reach a product, security, authority, or policy question, a value a record has not examined, or an item a record lists as an open user decision. ADR 0012's generator, migration tool and run mode, cursor encoding, and per-stream counter serialization are the named examples; ADR 0015 delegates the invitation code's encoding and the safe default rate-limit thresholds within the properties it fixes. | ADR 0014; ADR 0015; `04` "Delegated engineering choices"; `05` "Delegated choices"; `06` "Delegated choices"; `07` "What is fixed, proposed, delegated, and open" | The choices themselves, which are the implementer's rather than user questions; the boundary between an engineering choice and a policy question; and every item ADR 0014 and ADR 0015 withhold from delegation, including the administrator appointment and demotion interface and the operator command's shape, audit retention and readers, the invitation entropy floor and digest algorithm, trusted-proxy configuration and the hop rule, and the ledger's contents and verification mechanism |

### Derived boundary rules for the first release

These follow from the confirmed decisions above; they do not add a policy.

- The first release exchanges no data between instances (FDN-1; `01` "Instance").
- No first-release route, WebSocket event, database field, configuration key, or UI element exists solely to
  prepare for federation. "Instance-aware identity" is the approved accommodation and is already required;
  anything beyond it would be an unapproved design.
- A session, an instance-administrator authority, or an authorization decision from one instance is never
  accepted by another (FDN-4, FDN-5).
- A revoked or ended session closes every open WebSocket connection authenticated by it; a lost resource
  authorization is a different event and filters only that resource while the connection and unrelated streams
  continue (FDN-4, FDN-14; ADR 0014).
- Every entity that carries an instance identifier continues to do so, and clients and extensions treat
  identifiers as opaque (FDN-2, FDN-13; `05` P3; `07` P21).
- The event log remains a single-instance delivery mechanism, never a cross-instance channel (FDN-8).
- Deletion, retention, backup, and restore rules are unchanged by the prospect of federation; no federation
  argument creates a new retention exception or a new external durable store. ADR 0010's deletion-ledger
  exception is the only external durable store approved, and it covers the ledger only. The local ledger must
  be independently protected from the database and its backups and its reapply must be verifiable before
  exposure; a restore also enforces expired edit-history retention and invalidates sessions and outstanding
  invitations before exposure (ADR 0015); none of that authorizes a peer's copy as a ledger or an external
  store (FDN-11; ADR 0002; ADR 0010; ADR 0014; ADR 0015; F9).
- The confirmed administrator-audit and direct-message-disclosure rules are first-release obligations; a
  federation layer may extend them to cross-instance access but may not remove the local rule; any audit
  record it adds must be durable and written with its action, and the action must fail if the record cannot
  be written (FDN-15; ADR 0011; ADR 0014; ADR 0015; F10).
- Every message body renders under the policy in ADR 0011, ADR 0012, and ADR 0015, including a body that
  originated on another instance; federation does not relax the restricted subset, the escaped raw HTML, the
  `http`/`https`/`mailto` navigable-link allowlist with inert disallowed links, the no-remote-image rule, or
  the pinned maintained-renderer rule (FDN-16; ADR 0011; ADR 0012; ADR 0015).
- The `/api/v1` additive-compatibility rule and the CI drift check for generated TypeScript are local
  frontend/backend rules. They do not version, guarantee, or constrain any federation interface (FDN-12;
  ADR 0012; F11).
- The local per-stream ordering, at-least-once delivery, deduplication, and HTTP-resync rules are not promoted
  into cross-instance guarantees; a federation design states its own delivery rule, and the delegated local
  counter serialization is not a cross-instance mechanism (FDN-8; ADR 0012; ADR 0014; F7).
- Invitation secrecy survives any later cross-instance invitation path: an approved path preserves an
  unguessable single-use code, digest-only storage at rest, the separate acceptance limit with its
  trusted-proxy-established source, log and referrer exclusion, and the implementer-chosen encoding and safe
  default thresholds within those properties, while delivery and link mechanisms stay open. How a peer stores
  any code it handles is F9's to answer; a verbatim peer copy is not approved by ADR 0014 (FDN-9; ADR 0011;
  ADR 0014; ADR 0015; F5, F9).
- Delegated engineering choices remain implementation choices within local constraints; no federation
  mechanism, value, protocol, discovery rule, trust model, identity mapping, or cross-instance interface is
  delegated (FDN-19; ADR 0014; F1 to F12).
- Horizontal scaling is neither implemented nor implied by federation (FDN-7).

## Intended later capabilities

ADR 0001 records the intention, not a commitment, a scope, an order, or a design:

- **Independently resourced departments.** Each department runs its own deployment and owns its own data. This is
  the reason federation was chosen as the growth path (ADR 0001, "Federation versus horizontal scaling as the
  growth path").
- **Discovery of each other's users.** Department A's users can find department B's users. No discovery
  mechanism is approved (`F2`).
- **Cross-instance direct messages.** A user on one instance exchanges 1:1 messages with a user on another.
  Nothing in the approved model says how a remote account participates (`F4`, `F6`).
- **Joining another department's servers and channels.** A user on one instance becomes a member of a server
  hosted on another and exchanges channel messages there. Nothing in the approved model says how remote
  membership, authorship, roles, or administrator status work (`F4`, `F5`).

No capability above is approved for a release, ordered, sized, or promised. A later decision may narrow, defer,
or drop one. The list exists so the open questions have a subject.

## Explicit non-goals

These are this document's non-goals and the boundaries of the recorded intention. They do not forbid a later
user decision; such a decision would be recorded separately.

- **No federation in the first release.** No instance exchange, no remote identity, no cross-instance route or
  event, no peer configuration.
- **No protocol, transport, discovery, or trust design.** This document does not choose a mechanism for any of
  them and does not recommend one.
- **No cross-instance identity mapping.** How a remote account is named, represented, or displayed is undecided.
- **No cross-instance authorization model.** Whether a remote account can hold membership, a ladder position,
  administrator status, or content access is undecided.
- **No data migration or instance merge.** Federation is not a merge of two instances into one, and it is not a
  migration of existing accounts or servers.
- **No multi-tenancy.** One instance remains one deployment with its own database; federation does not put several
  departments in one database.
- **No horizontal scaling.** Federation is not a load-balancing, replication, or sharding strategy (see
  "Federation is not horizontal scaling").
- **No broker, shared cache, or object-store adoption.** Dragonfly and Ceph S3 remain available but unadopted;
  neither the event log nor federation may assume them (ADR 0001).
- **No replacement for GitLab SSO.** SSO authenticates a person to one instance; federation connects instances.
  They are separate deferred works and neither decides the other (`F12`; ADR 0003).
- **No new deletion or retention exception.** Cross-instance copies do not become an approved place deleted
  content may remain (FDN-11).
- **No compatibility promise.** Nothing here guarantees that a future protocol, schema, API, event envelope, or
  session model will reuse the v1 shape unchanged (see "What compatibility is and is not promised").
- **No privacy, residency, or legal policy.** Data-residency, cross-border, and organizational policy questions
  are outside this specification and the product's current decisions.

## What compatibility is and is not promised

ADR 0001 approved one accommodation: identities are instance-aware "so a later federation layer can distinguish
local from remote entities without remodelling". This document reads that narrowly.

**Promised (confirmed):**

- An entity's owning instance remains part of its identity, so a later layer can tell a local entity from a
  remote one (FDN-2).
- The identifier representation stays open (Q4), and clients and extensions treat identifiers as opaque
  (`05` P3; `07` P21), so the wire form can change without breaking those consumers' assumptions.
- A session and an authority remain instance-bound, so a later layer starts from "local versus remote" rather
  than from an undifferentiated namespace (FDN-4, FDN-5).

**Not promised (derived):**

- That a future federation protocol will reuse the v1 event envelope, event log, HTTP contract, WebSocket frames,
  database schema, role model, or session model unchanged.
- That two independently upgraded instances will interoperate, or that a given v1 deployment's data will be
  federatable.
- That any of the intended capabilities will be delivered, in any order, or with any particular semantics.
- Backward or forward compatibility of any federation interface with v1 data, beyond the instance-qualified
  identity requirement above.

Any stronger claim would be a new decision the user has not made. A later federation specification must state its
own compatibility and versioning rule (`F11`).

## Two distinctions that must not be lost

### The event log is not a federation transport

ADR 0001 states it directly: "The event log is internal to one deployment in the first release; it is not the
federation transport." `04` repeats it in its terms, P1, and P10, and `05` and `06` repeat it where delivery and
operations are described.

Derived consequences:

- An event row is a local delivery record. Its `instance_id` (`04` P2; `05` P26) identifies the owning instance;
  it does not address a destination, carry a peer identity, authenticate a sender, or establish trust.
- Per-stream ordering, at-least-once delivery, replay, and retention (M1 to M4) are local-delivery questions;
  the ordering and delivery rules ADR 0012 fixes are local, and none of them becomes a cross-instance guarantee
  because the log exists.
- A federation layer may reuse the pattern of transactional event recording, or may not. Reusing the pattern is
  not reusing the log, and no decision here says either.
- No implementation may expose the event log to another instance, treat another instance's log as a source, or
  describe the log as "the federation bus".

### Federation is not horizontal scaling

ADR 0001 chose federation because departments need independently resourced instances and their own data
ownership; it "addresses organizational boundaries, not load". Horizontal scaling addresses load and remains a
separate, later option. Choosing federation did not settle how one instance scales, and scaling an instance does
not federate it.

Derived consequences:

- Federation does not imply multiple backend processes, replicas, a shared cache, a broker, or a load balancer
  (ADR 0001; `06`).
- Horizontal scaling does not imply data exchange between instances, shared identity, or cross-instance
  authorization.
- A future design may need both, but each needs its own decision. `F12` records the boundary question.

## Risks and requirements

Each risk states the confirmed requirement, why it is not satisfied today, and what any approved answer must
provide. None is a guarantee, and no implementation may present one as settled.

### Risk 1 — "Trusted corporate environment" is context, not a trust model

- **Confirmed:** federation is intended inside one trusted corporate environment (ADR 0001).
- **Not satisfied:** no trust model, peer admission rule, credential, key, revocation, or governance is approved.
  A shared corporate network does not establish that a given instance is who it claims to be, that its users are
  who they claim to be, or that its content is unmodified.
- **Requirements any approved answer must provide:**
  - How an instance establishes its identity to a peer, and how a peer decides to accept it.
  - How trust is withdrawn, and what happens to existing relationships, sessions, and content when it is.
  - Who operates the trust material and how it is rotated, consistent with `06` O9's secret handling.
  - Fail-closed behaviour: an unknown, unverifiable, or revoked peer is refused, never treated as trusted by
    omission.
- **Owner:** `F3`, with `F2`, `F4`, and `06` O9.

### Risk 2 — Identity assumptions are baked into v1 surfaces

- **Confirmed:** identities are instance-aware, the identifier format is open, and clients and extensions must
  treat identifiers as opaque (FDN-2; Q4; `05` P3; `07` P21).
- **Not satisfied:** no v1 document fixes a format, and several surfaces already assume an entity is local:
  `01`'s account model, `03`'s actor vocabulary, `04`'s conversation stream, and `05`'s resource paths. A later
  design that assumes "every account is local" would force the remodelling ADR 0001 tried to avoid.
- **Requirements any approved answer must provide:**
  - A representation for a remote entity that composes with the instance-qualified identity rather than
    replacing it.
  - Client-visible behaviour when an entity's home instance is unreachable.
  - No v1 surface is changed now to anticipate the format; the requirement is that the format, when chosen,
    can be added without contradicting FDN-2.
- **Owner:** `F4`, with Q1, Q4, and `F11`.

### Risk 3 — Remote membership and authorization are undefined

- **Confirmed:** every authorization decision is instance-scoped and reads current membership, ladder position,
  and administrator status (FDN-5); instance-administrator server status is separate authority evaluated beside
  the ladder, an instance administrator is a server administrator only where it is a current member, and a
  non-member gains no server content access (FDN-6; ADR 0010; ADR 0012). Any member holding the Administrator
  position may appoint another server member and demote a member from Administrator to Member, subject to the
  member-administrator invariant (ADR 0012; ADR 0015).
- **Not satisfied:** the local membership rule is decided (ADR 0010), but nothing says whether a remote account
  can be a server member, hold a ladder position, be a server administrator, satisfy the member-administrator
  invariant, hold a private-channel grant, or author a message in another instance's server. Nothing says which
  instance is authoritative for such a decision.
- **Requirements any approved answer must provide:**
  - Which instance decides authorization for content hosted on it, and which inputs it accepts from a peer.
  - How the member-administrator invariant and ADR 0009's recovery guarantee behave when some administrators may
    be remote or absent, consistent with the member-only counting ADR 0010 fixes.
  - How removal, leaving, rejoin, and private-channel grant clearing work across an instance boundary.
  - That no authority is inferred from a peer's assertion without an approved trust rule.
- **Owner:** `F5`, with `F3` and `F4`.

### Risk 4 — Live authentication and revocation across instances

- **Confirmed:** a session is authenticated during the WebSocket handshake using the session cookie, is bound to
  one instance and one account, and an open connection is revalidated against current session state at least
  every 30 seconds (ADR 0003, ADR 0006; ADR 0012; FDN-4). A revoked or ended session's connection is closed
  without waiting for that revalidation, which remains the safety net (ADR 0014; FDN-4). Locally, each event is
  authorized against current state immediately before delivery, a lost access filters that resource's delivery,
  and the connection and unrelated direct messages continue (ADR 0010; FDN-14).
- **Not satisfied:** no cross-instance authentication or revocation exists. Whether a remote user's connection is
  authenticated by their home instance, by the host instance, or by both; how a revocation at home reaches a
  host; and what bound applies are all open (A23, R5, M5). The 30-second revalidation is a local WebSocket
  safety net, not a cross-instance bound, and the HTTP revocation latency remains open (A21). No bound for a
  cross-instance effect is approved.
- **Requirements any approved answer must provide:**
  - Which session or assertion the host instance accepts, and how it is bound to the account and instance.
  - That no credential or ticket appears in a URL, and that handshake origin rules still apply (ADR 0004,
    ADR 0005).
  - A revocation rule with a stated bound, or an explicit statement that no bound is promised.
  - That an event delivered to a remote participant is authorized at delivery on the host, and that a lost
    access filters that resource without closing the connection or stopping unrelated direct messages.
  - Fail-closed behaviour when the home instance cannot be reached for revalidation.
- **Owner:** `F8`, with A22, A23, A25, A26, R5, and M5.

### Risk 5 — Deletion, privacy, and backups across instances

- **Confirmed:** deletion removes current content and all previous versions from the active store; deleted
  content may remain only in Concord-controlled backups with a 90-day default; restored data must reapply
  deletions before exposure. The deletion ledger lives outside the database being restored, must outlive any
  backup that could contain deleted content, is independently protected from the database and its backups,
  gates exposure fail-closed, and its reapply must be verifiable before exposure; before exposure a restore
  also enforces expired edit-history retention and invalidates sessions and outstanding invitations (FDN-11;
  ADR 0010; ADR 0014; ADR 0015). Each administrator view of a previous version and each server-administrator
  deletion of another member's server message is audited without copying content, the record is durable, and
  it is written with the action (FDN-15; ADR 0011; ADR 0014; ADR 0015).
- **Not satisfied:** no cross-instance deletion or retention rule exists. If a message is authored on one
  instance and delivered to another, which instance's deletion applies, what the other stores, how history and
  previous versions are exposed, which administrators may read them, which instance records the audit of that
  access, and which instance's ledger covers a restore across the boundary are all open (Q16, M4, O6). The
  local ledger's location, durability, and fail-closed gate are fixed by ADR 0010, and the local access audit is
  fixed by ADR 0011; the cross-instance owners are not.
- **Requirements any approved answer must provide:**
  - A rule for where federated content is stored and which instance's deletion is authoritative.
  - No new retention exception; any copy outside the active store must fit the approved backup rule or be
    explicitly decided, and the ledger exception may not be extended to a peer's copy.
  - Restore and reapply behaviour on both sides, with the same fail-closed exposure gate (`06` P43; ADR 0010).
  - A statement of what happens when a peer is offline at deletion time.
- **Owner:** `F9`, with Q16, M4, O5, and O6.

### Risk 6 — Delivery, ordering, and partitions

- **Confirmed:** delivery reads the local log after commit and never publishes ahead of it. Within a stream, an
  explicit per-stream counter orders events and a lower value always committed before a higher one; no global or
  cross-stream order is promised. Delivery is at-least-once with client deduplication by stable event identifier
  and HTTP resync, and event rows carry no message body; serializing the per-stream counter is a delegated
  implementation choice within the ordering constraint (ADR 0001; ADR 0012; ADR 0014; `04` M1, M2; FDN-8).
- **Not satisfied:** no federation delivery guarantee, ordering rule, replay rule, duplicate policy, or partition
  behaviour exists. A remote instance may be unreachable, slow, or replayed; nothing says what a user sees.
- **Requirements any approved answer must provide:**
  - What guarantee, if any, a cross-instance message has, and what the client is told when it is not met.
  - How duplicates and out-of-order arrival are handled, and whether a cursor spans instances.
  - Behaviour during a partition, including whether sends are refused, queued, or accepted with later delivery.
  - That no local event-log ordering, at-least-once, deduplication, or resync rule is silently promoted into a
    federation guarantee.
- **Owner:** `F7`, with M1 to M3.

### Risk 7 — Version skew between independently operated instances

- **Confirmed:** the backend and frontend are separate artifacts that may be deployed apart. HTTP lives under
  `/api/v1`, the first release has one active contract version whose changes are additive, and the OpenAPI schema
  is the source for committed generated TypeScript checked for drift in CI (ADR 0001; ADR 0012; FDN-12).
- **Not satisfied:** no federation interface version, minimum-version rule, deprecation rule, or refusal
  behaviour exists. Departments upgrade on their own schedule, so two peers may run different releases
  indefinitely.
- **Requirements any approved answer must provide:**
  - Whether a federation interface is versioned at all, and how a peer declares what it supports.
  - What happens when peers are incompatible: refusal, degraded capability, or a defined subset.
  - That the v1 additive-compatibility rule and the generated-TypeScript drift check are local
    frontend/backend rules and do not become a federation rule by analogy (`05` S1, S4).
- **Owner:** `F11`.

### Risk 8 — Operations, key management, and incident response

- **Confirmed:** one deployment, one database, operator-supplied secrets, backup and restore are operator
  procedures, and no secret is logged (ADR 0001; ADR 0003; `06` P14, P42). Administrator access to content and
  server recovery are audited locally, audit records are durable, and an audit record is written with its
  action, which fails if the record cannot be written (FDN-15; ADR 0011; ADR 0014; ADR 0015). Rate limits
  count a source established through the deployment's configured trusted proxy chain (ADR 0014; FDN-9).
- **Not satisfied:** no federation credential, key, peer inventory, federation audit trail, abuse-handling
  process, or incident-response rule exists. A compromised peer or a misconfigured trust entry is not detectable
  under current decisions.
- **Requirements any approved answer must provide:**
  - How federation credentials and keys are supplied, rotated, and revoked, consistent with `06` O9.
  - What each instance records about cross-instance actions, consistent with ADR 0011's local audit rule, and
    who may read it (A18, O7).
  - How a suspected peer compromise is contained without a code change.
  - That no federation secret is packaged, committed, logged, or returned by an API.
- **Owner:** `F10`, `F3`, with A18, O7, and O9.

### Risk 9 — Abuse, safety, and privacy expectations

- **Confirmed:** any two registered accounts on one instance may start a direct message, and no user blocking
  exists in the first release (FDN-10). Users are told that instance administrators can access their direct
  messages (FDN-15; ADR 0011). First-release message rendering is safe by construction: a restricted Markdown
  subset, raw HTML escaped and shown as text, only `http`/`https`/`mailto` links navigable with disallowed links
  inert, no remote image loaded, and a maintained sanitizer or allowlist renderer selected and pinned by the
  implementer (FDN-16; ADR 0011; ADR 0012; ADR 0015).
- **Not satisfied:** cross-instance messages and membership widen who can contact a user, and no blocking,
  reporting, rate limit, or instance-level admission rule exists for federation. Instance administrators' DM
  visibility and the notice are confirmed for an instance's own direct messages; which administrators may see a
  federated conversation, and how that is disclosed or audited, are open. A body from a peer reaches the
  confirmed renderer once it arrives, but no federation-specific content policy, length limit, or failure
  behaviour exists.
- **Requirements any approved answer must provide:**
  - Whether a user may refuse or leave a federated relationship, and whether the first-release "no blocking"
    rule still applies unchanged.
  - Which instance's administrators can see a cross-instance conversation's current contents and history, under
    what authority, and how that access is audited and disclosed.
  - How abuse originating from a peer is handled, and whether a deployment can refuse a peer.
- **Owner:** `F6`, `F10`, with Q6, Q12, and `F3`.

## Read-only cross-spec coherence inventory

This inventory is diagnostic. It records what the current documents say, with section references and, where
useful, `file:line` snapshots, so the user can decide what to do. It applies none of its findings as a policy
amendment. Earlier revisions changed `01`, `02`, `03`, and this document to replace stale wording with facts
ADR 0010 fixes, and `06` was aligned with ADR 0010 as I10 records; I19 records ADR 0011, I20 to I23 recorded
ADR 0012 and ADR 0013, and I24 recorded ADR 0014. This revision records ADR 0015, and the reconciliation of
`01` to `07` with ADR 0012 to ADR 0015 (I25), in this document. The inventory records those alignments rather
than authoring them. Following `docs/README.md`, review findings are advice, not edits. Line numbers are a
snapshot of this draft and will drift as documents change; the section names and quoted text are the durable
reference.
"Contradiction" means two non-superseded statements cannot both hold as written. "Ambiguity" means the documents
permit more than one reading and an implementation would have to guess. "Blocker" means a confirmed requirement
cannot be implemented without an answer that no document provides. A boundary that will need a later amendment
is marked as such; it is not a current contradiction while federation is explicitly excluded.

### Confirmed consistencies to preserve

| # | Finding | Sources | Status |
| --- | --- | --- | --- |
| I1 | The event log is consistently described as internal and not the federation transport. | ADR 0001:58; `04` "Terms" (`Event log`) and "Transport, process, and source of truth"; `05` "Transport, schema, and packaging"; `06` "Deployment topology and transport security" and "Data, migrations, and operations" | Consistent; preserve |
| I2 | A session or authority from one instance is consistently refused on another. | ADR 0003:44-45; `02` "Local sign-in" and "Sessions" (P17); `03` "Vocabulary" (`Actors`); `05` "Authorization" | Consistent; preserve |
| I3 | Direct messages are consistently 1:1 and instance-local. | ADR 0002:107-111; `01` "Direct message"; `04` "Terms" (`Direct message`) and "Streams and content containers"; `05` "Messages, privacy, and deletion" | Consistent for v1; requires a later amendment to federate (I14) |
| I4 | Federation and horizontal scaling are consistently kept separate. | ADR 0001:124-129; `06` "Scope" and "Deployment topology and transport security" | Consistent; preserve |
| I5 | No non-superseded document approves a federation protocol, discovery mechanism, identity mapping, or trust model; every mention is a deferral, an out-of-scope entry, or a dependency note. | ADR 0001:19-20, 111-114; `01` "Out of scope"; `03` "Out of scope" and "Interactions with other documents"; `04` "Out of scope"; `05` "Scope" and "Actions with no first-release contract"; `06` "Scope" and "Out of scope"; `07` "Authority, sessions, and content" and "Scope" | Consistent; no approval exists |
| I6 | Identifiers are consistently instance-qualified and opaque to clients and extensions. | ADR 0001:68-70; `01` "Instance-aware identity" and "Open questions" (Q4); `05` P3; `07` "Interactions with other areas" and E8 | Consistent; preserve |
| I7 | The event envelope is consistently instance-qualified and carries no message body, as ADR 0012 fixes. | `04` "Event envelope (proposed)"; `05` P26; ADR 0012 "Event rows carry no message body" | Consistent with FDN-2 and FDN-8; preserve |

### Ambiguities and contradictions

| # | Finding | Sources | Kind | Effect |
| --- | --- | --- | --- | --- |
| I8 | ADR 0010 resolves the membership, content-access, and invariant-counting parts of ADR 0008's ambiguity: a member instance administrator holds the confirmed powers, a non-member gains no server content access, and only member administrators count toward the invariant. ADR 0012 resolves the representation: instance-administrator server status is separate authority evaluated beside the ladder, not the Administrator position, and any member holding the Administrator position may appoint another server member and demote a member from Administrator to Member. `03`'s matrix and acceptance criteria now state that only server administrators remove members and that a member instance administrator holds that authority, so the earlier ladder-only removal wording no longer appears. What remains is further instance-administrator permissions, the operator command's shape, the server appointment and demotion operation, interface, acceptance, confirmation, audit, and refusal, and when and how the invariant is checked. | ADR 0008 "Instance administrators count as server administrators on every server"; ADR 0010 "Instance-administrator authority on a server follows membership" and "Every server must retain at least one administrator who is a member"; ADR 0012 "Server authority, appointment, and private-channel access"; ADR 0015 "Server administrators appoint and demote members" and "Instance administrators are appointed and removed by an operator command"; `03` "Server administrators and the member-administrator invariant", "Instance and server actions", "Acceptance criteria" | Ambiguity narrowed by ADR 0010, ADR 0012, and ADR 0015; further permissions, the interface and acceptance, and invariant-check timing remain | The confirmed member-conditioned administrator check, separate authority, appointment and demotion authority, operator-run lifecycle, and member-only counting are implementable; the full catalogue still waits on further permissions and operation mechanics, and federation inherits the residual ambiguity |
| I9 | `01` lists "instance administrators may view current DM contents" as a confirmed decision and Q6 leaves other powers open, while `04` F8 treats that power as an HTTP read that does not create a live subscription, and `05` adds no conversation-discovery operation and explicitly leaves discovery open. The three are compatible, but the confirmed read is usable only once conversation discovery is settled. | ADR 0002:107-111; `01` "Confirmed decisions" and "Open questions" (Q6); `04` F8; `05` "Messages, history, and direct messages" | Ambiguity | A DM administration feature cannot be scoped without deciding discovery and live access; federation multiplies the question (I14) |
| I10 | Resolved in the `06` alignment with ADR 0010 and ADR 0011. `06` P42 previously said who may authorize a restore is open and cited ADR 0009's recovery-audit question. ADR 0009 concerns recovery of a zero-administrator server, not restore authorization; O6 carries the restore side, and ADR 0011 confirms that a server recovery is audited while leaving a restore's audit open. P42 now assigns the restore authorization and restore-audit question to `O6` and distinguishes the audited recovery action from a restore whose audit remains open. | `06` P42; ADR 0009 "Prerequisites before implementing the affected areas" and "Not decided by this record"; ADR 0011 "Administrator access and recovery are audited, and DM access is disclosed" | Resolved cross-reference correction; recovery audit is no longer open | No remaining behavioural effect; restore audit remains `O6`'s |
| I11 | "No blocking exists" is confirmed for DMs, but nothing states what happens to a federated conversation when a user or an instance wants to stop it; `F6` and `F9` would need to qualify or confirm the rule. | ADR 0002:107-111; `01` "Direct message"; ADR 0001:103-105 | Boundary; not a current contradiction | A federation design must decide whether the v1 no-blocking rule survives |
| I12 | `01` says the first release has no federation (`01` "Out of scope") while also recording federation as a later goal (`ADR 0001`:103-105). This is a deliberate boundary, but a reader could mistake the out-of-scope entry for a rejection of federation. | ADR 0001:103-114; `01` "Out of scope"; `03` "Out of scope"; `05` "Scope" | Boundary wording | No contradiction; this document records the distinction so it is not lost |
| I13 | `07`'s extension API must treat identifiers as opaque and must not add cross-instance calls (`07` P21, E8), but no document says whether a future extension may display or act on remote entities. E8 leaves it open. | `07` "Interactions with other areas" and E8; `05` P3 | Ambiguity | A federation-aware extension surface needs a new decision; it is not derivable |
| I14 | A cross-instance direct message would contradict `01`'s "between two distinct accounts on one instance" and "direct messages are instance-local", and `04`'s per-conversation stream assumes one instance's conversation record. | `01` "Direct message"; `04` "Terms" (`Direct message`) and "Streams and content containers"; ADR 0002:107-111 | Future contradiction if federation is implemented without amending these statements | The later federation pass must amend or qualify `01`, `04`, and `05`; this document does not |
| I15 | A remote server member or author would contradict `01`'s account model ("a person's identity on an instance") and `03`'s actor vocabulary ("an authenticated local identity on one instance"), which assume every actor is local to the evaluating instance. | `01` "Account, username, and display name" and "Instance-aware identity"; `03` "Vocabulary" (`Actors`) | Future contradiction if federation is implemented without an amendment | The later pass must define a remote-actor representation and amend these statements; not done here |
| I16 | If a remote account could hold Administrator, `01`/`03`'s zero-administrator invariant and ADR 0009's recovery guarantee would need a counting and reachability rule; ADR 0009 says recovery holds "whichever way" the non-member question is decided, but says nothing about remote administrators. | ADR 0002:41-43; ADR 0008:131-140; ADR 0009:57-95; `03` "Server administrators and the member-administrator invariant" | Boundary; not a current contradiction | Federation must not silently change how administrators are counted or recovered |
| I17 | ADR 0010 changes one clause of ADR 0001: the deletion ledger may live outside the restored database and is deliberately not reconstructible from it. A non-superseded document that repeats "PostgreSQL holds all durable state" without that exception is stale. `04`, `05`, and `06` state the exception, and `02` now states it in its "Confirmed requirements" bullet; the earlier reference to a `02` "Deployment topology" bullet was wrong because `02` has no such section. | ADR 0001 "PostgreSQL is the source of truth"; ADR 0010 "The deletion ledger is the one approved durable store outside PostgreSQL"; `02` "Confirmed requirements"; `04` "Transport, process, and source of truth"; `05` "Transport, schema, and packaging"; `06` "Backup, restore, and retention" | Stale wording corrected; consistent with ADR 0010 | No unqualified repetition of the all-durable-state rule remains in the reviewed specifications; any future document must state the exception, and no other external durable store is approved |
| I18 | ADR 0010 decides the live-authorization question left open by `03` R5 and `04` M5: each event is authorized against current state immediately before delivery, a lost access filters that resource, the connection and unrelated direct messages continue, send authorization is unchanged, and delivered content is not retracted. What remains open is any bound beyond the check, invalidation or cache eviction, client notification, reconnect behaviour, refusal reporting, and live DM events for instance administrators. | ADR 0010:139-158; `03` R5; `04` "Authorization boundary" and M5; `06` "Deployment topology and transport security" | Ambiguity narrowed by ADR 0010; residual mechanics open | An implementation can proceed once the residual mechanics are specified; no current statement contradicts the filter-not-close rule |
| I19 | ADR 0011 narrows open items across `01` to `07`: invitation-code secrecy, the separate acceptance rate-limit domain, log and referrer handling, audit coverage for administrator direct-message access, previous versions, deletion of another member's server message, and server recovery, the direct-message access disclosure, and safe Markdown rendering. Those documents now state the confirmed rules; this document's FDN-6, FDN-9, FDN-15, and FDN-16 record them, and I10 records the recovery-audit correction. Residual mechanics remain open: the invitation's entropy floor, length, digest algorithm and salting or peppering, lookup form, delivery, link mechanism, and the rate-limit keys, windows, and refusal response; audit storage, retention, readers, field set, the atomic mechanism, and refused attempts; notice placement and wording; the exact accepted syntax, disallowed-link and image-syntax display, highlighting, length limits, rendering location, and stored form. ADR 0014 narrows invitation storage to a digest and audit durability (I24); ADR 0015 fixes the restricted subset, the audit write coupling, and the restore corrections, and delegates the invitation encoding and safe default thresholds (I25). | ADR 0011; ADR 0014; ADR 0015; `01` "Administrator audit" and "Message"; `02` "Administrator audit"; `03`; `04` M6 and P14; `05` "Invitation secrecy"; `06` P42; `07` | Ambiguity narrowed by ADR 0011, ADR 0014, and ADR 0015; residual mechanics open | A local implementation can satisfy the confirmed rules; federation inherits the residual questions, adds cross-instance audit and invitation variants, and requires a remote body to render under the same policy (F6, F9, F10; FDN-16) |
| I20 | ADR 0012 narrows the session, cookie, CSRF, password, and setup items left open by ADR 0003 to ADR 0006 and `02`/`05`: 30-day absolute and 7-day idle session lifetime with idle-only renewal; the host-only `__Host-` cookie with `Secure`, `HttpOnly`, `SameSite=Lax`, `Path=/`, and no `Domain`; a page-issued synchronizer token as the CSRF defence; Argon2id with 12–128 character passwords; no email verification, self-service reset, or self-service recovery; operator CLI setup; the session cookie as the handshake credential; and revalidation at least every 30 seconds. `02` and `05` now state those rules. Residual mechanics remain open: the literal cookie name and expiry, boundary inclusivity, the credential digest and revocation mechanism, the token's mechanics, Argon2id parameters and length counting, the setup command's shape, origin configuration keys and comparison, the expiry-only connection case, closure propagation and close code, receive-only treatment, keepalive, subscription re-checking, and failed-revalidation handling other than revocation. ADR 0014 fixes that a revoked or ended session's connection is closed without waiting for revalidation, while a lost resource authorization filters only that resource (I24). | ADR 0012 "Sessions, cookies, CSRF, and account credentials" and "WebSocket handshake presentation and session revalidation"; ADR 0014; `02` "Confirmed requirements"; `05` "Confirmed requirements" | Ambiguity narrowed by ADR 0012; residual mechanics open | The confirmed local lifetime, cookie, CSRF-mechanism, hashing-algorithm, recovery-boundary, setup, handshake-presentation, and revalidation rules are implementable; the residual mechanics still block a complete authentication implementation, and federation inherits them plus its own cross-instance question (F8) |
| I21 | ADR 0012 narrows the messaging, contract, deployment, and extensibility items left open by ADR 0001 and `04` to `07`: per-stream ordering from an explicit counter with no cross-stream order; at-least-once delivery with stable-identifier deduplication and HTTP resync; event rows carrying identifiers and metadata but no body; cursor pagination; escaped raw HTML with only `http`/`https`/`mailto` navigable and no remote image load; `/api/v1` with one active additive contract version; committed deterministic generated TypeScript with a CI drift check; one public origin behind a TLS-terminating reverse proxy; forward-only migrations; a formal frontend extension API v1 with an extension-declared interface version; and backend source-level extensibility only. `04` to `07` now state those rules. Residual mechanics remain open: control-event ordering, cursor durability and replay/live handoff, slow-consumer and retention policy; list order and invalid-cursor handling; the error envelope and WebSocket versioning; generator output location; proxy, certificate, timeout, CSP, and health-check configuration; migration-chain version and checksum recording, serialization, expand-and-contract, and mismatch refusal; and the extension-point catalogue and contracts. The rolled-back-counter treatment belongs to the delegated counter serialization, and ADR 0014 makes the generator, migration tool and run mode, cursor encoding, and counter serialization implementation choices within the approved constraints, not open user questions (FDN-19; I24). | ADR 0012 "Messaging, ordering, delivery, and rendering", "API contract, generated types, deployment, and migrations", and "Extensibility"; ADR 0014; `04` "Delegated engineering choices"; `05` "Delegated choices"; `06` "Delegated choices"; `07` "What is fixed, proposed, delegated, and open" | Ambiguity narrowed by ADR 0012 and ADR 0014; residual mechanics open | The confirmed local ordering, delivery, event-payload, pagination, rendering, contract, generated-type, deployment, migration, and extension rules are implementable; none is a federation guarantee, and a federation interface still needs its own design and versioning rule (F7, F11, F12) |
| I22 | ADR 0013 narrows ADR 0003's open self-service password-change item and confirms ADR 0012's private-channel rule: a signed-in account that knows its current password may change it in v1, while self-service reset and recovery stay excluded; the private-channel creator-revocation power does not apply while the creator counts as a server administrator, including as a member instance administrator. `02` and `05` now state the known-password change; `03` and `05` state the private-channel coverage. Residual mechanics remain open: the change operation, confirmation or re-authentication, concurrent-session and idle-reset handling, audit, validation, and errors; and what happens when the creator loses administrator status. ADR 0015 fixes that every other session is revoked while the current one stays, and each revoked connection closes immediately (I25). | ADR 0013 "A signed-in account may change a password it knows" and "The administrator private-channel rule covers a member instance administrator"; ADR 0015 "A known-password change ends the account's other sessions"; ADR 0012; `02` A15; `03`; `05` | Ambiguity narrowed by ADR 0013 and ADR 0015; residual mechanics open | The confirmed local password-change capability and creator-access rule are implementable; the residual mechanics still block a complete implementation, and federation neither gains a recovery path nor changes the local private-channel rule |
| I23 | The reconciliation of `01` to `08` with ADR 0012 to ADR 0015 is present: `01` to `07` state the confirmed rules and retain residual questions, this revision applies the same reconciliation to `08`, and every one of the eight specification documents remains `proposed`. No document claims review completeness or implementation approval, and the set is not implementation-ready. `docs/README.md`'s status table lists all eight as `proposed`, its ADR list accepts ADR 0015 and names `0016` next, and its closing paragraph states that reconciliation passes have aligned all eight with ADR 0012 to ADR 0015 with reconciliation with `0015` complete, that each has had an individual review, and that the independent whole-set coherence and security reviews have run, their objective findings were corrected in three verified passes, and both reviews confirm the ADR 0015 security properties and the earlier corrections hold. `AGENTS.md`'s current-state paragraph records the same status, keeps every specification `proposed` with alignment distinguished from approval, and names `0016` as the next record. Both files agree with this revision and neither is edited here. | `docs/README.md` "Planned specification areas"; `AGENTS.md` "Current state"; `01` to `08` frontmatter, "Open questions", and ADR 0014 and ADR 0015 references | Documentation status; reconciliation prose current | The specification set still gates implementation and no document claims readiness; both status passages record the completed ADR 0015 reconciliation and the review corrections, so no prose correction remains |
| I24 | ADR 0014 narrows session, rate-limit, audit, invitation, ledger, extension, and documentation items. It fixes that a revoked or ended session's WebSocket closes without waiting for revalidation while a lost resource authorization filters only that resource; that registration, sign-in, and invitation acceptance each count a source established through the configured trusted proxy chain; that audited actions produce durable records; that invitation codes are high-entropy and stored as digests; that the deletion ledger is independently protected from the database and its backups and its reapply is verifiable before exposure; that frontend extension v1 includes a versioned manifest and at least one documented navigation contribution point; and that engineering choices within fixed constraints are the implementer's. `01` to `07` now state these rules; FDN-4, FDN-9, FDN-11, FDN-13, FDN-15, and FDN-19 record them; and I19 to I21 are adjusted for the items this record closes. Residual mechanisms and values that remain user questions: the expiry-only connection case, closure propagation and close code, receive-only treatment, keepalive, and subscription re-checking; trusted-proxy header names, hop rule, configuration keys, windows, ambiguous-chain behaviour, and refusal response; audit storage, retention, readers, field set, atomic mechanism, and refused attempts; invitation entropy floor, length, digest design, delivery, link, revocation, targeting, and acceptance settings; ledger technology, contents, reapply order, verification mechanism and evidence, restore authority and evidence, and whether restore is audited; and the manifest format and navigation contract. The generator, migration tool, cursor encoding, and counter serialization are delegated to the implementer within ADR 0014's constraints, not user questions. ADR 0015 fixes the audit coupling, delegates the invitation encoding and safe default thresholds, and adds the restore corrections (I25). | ADR 0014; ADR 0015; `02` "Authentication security", "Sessions", "Abuse prevention", "Administrator audit"; `03` "Audited administrator access and direct-message disclosure", R5; `04` "Confirmed requirements", M1, M4, F10; `05` "Confirmed requirements", "Delegated choices"; `06` "Risk 7", O6, "Delegated choices"; `07` "Confirmed requirements", "What is fixed, proposed, delegated, and open", E2 | Ambiguity narrowed by ADR 0014; residual mechanisms open | The confirmed local properties are implementable and reviewable; the residual mechanisms that remain user questions, and every cross-instance variant, still block a complete implementation; the delegated choices do not wait on the user. ADR 0014's six prerequisites remain outstanding except where ADR 0015 settles one: the closure path and close code, trusted-proxy configuration and hop rule, the audit atomic mechanism, invitation digest design, ledger protection and verification mechanism, and the manifest and navigation contract |
| I25 | ADR 0015 narrows the administrator, credential, restore, Markdown, and invitation items left open by ADR 0002, ADR 0003, ADR 0011, ADR 0012, ADR 0013, and ADR 0014. It fixes server-administrator appointment and demotion under the member-administrator invariant, operator-run instance-administrator appointment and removal, other-session revocation on a known-password change with the current session kept, administrator session ending without any password reset, an audit record written with its action and the action failing when it cannot be written, the restore's pre-exposure retention and session and invitation invalidation, the restricted Markdown subset with an implementer-selected pinned renderer, and the delegation of the invitation encoding and safe default rate-limit thresholds. `01` to `07` now state these rules; FDN-6, FDN-9, FDN-11, FDN-15, FDN-16, FDN-18, and FDN-19 record them; and I8, I19, I22, and I24 are adjusted for the items this record closes or delegates. Residual open items stay with their owners: further instance-administrator permissions and the operator command's shape; the appointment and demotion interface, acceptance, confirmation, and audit; the password-change operation and audit; which sessions an administrator may end; the audit atomic mechanism, storage, retention, readers, and field set; the restore mechanism, evidence, authority, and post-backup credential rollback; the exact Markdown syntax and display; the invitation entropy floor, digest design, delivery, and rate-limit keys and windows; and every federation question. | ADR 0015; `01`; `02` "Administrator audit" and open questions; `03`; `04` M6 and F8 to F10; `05`; `06` O6; FDN-6, FDN-9, FDN-11, FDN-15, FDN-16, FDN-18 | Ambiguity narrowed by ADR 0015; residual mechanics open | The confirmed local administrator lifecycle, session, audit-coupling, restore, Markdown, and delegation rules are implementable and reviewable; the residual mechanics and every cross-instance variant still block a complete implementation, and ADR 0015 settles no `F` question |

These block implementation today, with or without federation. Federation inherits each and adds its own.

| # | Blocker | Owner questions | Why it blocks |
| --- | --- | --- | --- |
| B1 | Identifier format and instance identity | Q1, Q4 | No remote entity can be named or distinguished without them; the approved opacity requirement constrains the shape |
| B2 | Username and display-name rules | Q2, Q3 | A remote account's display and uniqueness semantics depend on them |
| B3 | Further instance-administrator permissions, the operator command's shape, the appointment and demotion operation and audit, invariant-check timing, and the recovery mechanism | Q6, Q11; R1, R2, R6; ADR 0008; ADR 0010; ADR 0012; ADR 0015 | Separate authority, operator-run appointment and removal, appointment and demotion authority, the member-conditioned check, and member-only counting are fixed; further permissions, operation mechanics, check timing, and recovery remain open |
| B4 | Role catalogue and the appointment and demotion operation | R1 to R3, R6; ADR 0002; ADR 0008; ADR 0012; ADR 0015 | Any member holding Administrator may appoint and demote under the invariant, but the operation, acceptance, confirmation, audit, and remaining catalogue are still open; the recovery mechanism is B3's |
| B5 | Live authorization and revalidation mechanics beyond the fixed decisions: expiry-only handling, closure propagation and reporting, invalidation, client notification, and reconnect | R5, M5, A23; ADR 0010; ADR 0012; ADR 0014 | Delivery-time filtering, revalidation at least every 30 seconds, and prompt closure on revocation are fixed (FDN-4, FDN-14); the remaining mechanics and any cross-instance bound are unspecified |
| B6 | Session credential digest and revocation mechanism, CSRF token mechanics, cookie name and expiry, password parameters and counting, origin keys, failed-revalidation handling other than revocation, the expiry boundary and idle-reset events, and rate-limit keys, windows, refusal, and trusted-proxy header, hop, and configuration | A1, A7, A8, A14, A21 to A23, A25, A26; ADR 0012; ADR 0014; ADR 0015 | Lifetime, cookie attributes, CSRF mechanism type, hashing algorithm, handshake presentation, revalidation interval, prompt closure on revocation, the trusted-proxy source rule, and delegated default thresholds are fixed; these residual items still block complete authentication |
| B7 | Deletion ledger contents, storage, reapply order and races, verification mechanism and evidence, restore authority and audit, and cross-instance copies | Q16, M4, O6; ADR 0010; ADR 0014 | The ledger's location, durability, gate, outside-restore exception, independent protection, and verified-reapply requirement are fixed; the mechanism and cross-instance rule are not |
| B8 | Event-log retention, replay/live handoff, cursor durability, and control-event ordering | M1 to M3; ADR 0012; ADR 0014 | Per-stream ordering, at-least-once delivery, deduplication, HTTP resync, body-free events, and the delegated counter serialization are fixed; these residual delivery mechanics still block a complete implementation |
| B9 | Error envelope, WebSocket versioning, generator output location, list order and invalid-cursor handling, deprecation, and origin posture | S1 to S6; ADR 0012; ADR 0014 | `/api/v1`, additive compatibility, cursor pagination, committed generated TypeScript with a CI drift check, and the delegated generator and cursor encoding are fixed; the contract still needs these residual decisions |
| B10 | Proxy and certificate configuration, timeouts, CSP, health checks, migration-chain version and checksum recording, serialization, expand-and-contract, and mismatch refusal, secrets, backup, restore, and capacity | A10; O1 to O9; ADR 0012; ADR 0014 | Operator CLI setup, single-origin TLS, forward-only migrations, and the delegated migration tool and run mode are fixed; a supported deployment still needs these residual decisions |
| B11 | Federation scope, discovery, trust, identity mapping, remote membership, federation delivery, cross-instance revocation, cross-instance deletion, federation audit, federation versioning | F1 to F12 | No federation design can be reviewed, let alone implemented |
| B12 | Audit storage, retention, readers, field set, atomic mechanism, and refused attempts | A18, O7; ADR 0011; ADR 0014; ADR 0015 | Durability, the content-free record, and the write-with-the-action coupling are fixed; the atomic mechanism and storage are not, and the residual record design still blocks a complete implementation |

## Open questions

Only the user resolves these. The prefix `F` distinguishes them from `Q`, `A`, `R`, `M`, `S`, `O`, and `E` in
the other documents. Where a question restates another document's question, it does so only to define this area's
dependency and does not answer it. ADR 0012 to ADR 0015 settle no `F` question: they decide local
first-release defaults, confirm local rules, narrow local open items, and delegate engineering choices within
those constraints, and every cross-instance question remains open. This document stays `proposed` while any remains unanswered.

| # | Question | Blocks any federation design? |
| --- | --- | --- |
| F1 | Federation scope and sequencing: which intended capability is pursued, in what order, and what is explicitly dropped | yes |
| F2 | Instance identity and discovery: how an instance is named, how another instance finds it, and how that relates to Q1 and Q4 | yes |
| F3 | Trust, governance, and ownership: who admits a peer, how trust is withdrawn, who owns federation resources and the trust model | yes |
| F4 | Cross-instance identity mapping: how a remote account is represented, displayed, and resolved, including its relationship to A12 and A24 | yes |
| F5 | Remote membership and authorization: which instance decides, whether a remote account may be a member, hold a position, count as an administrator, or hold a private-channel grant | yes |
| F6 | Cross-instance direct messages: participants, conversation ownership, reuse, read state, administrator visibility, and whether no-blocking survives | yes |
| F7 | Delivery, ordering, replay, duplicates, and partition behaviour across instances | yes |
| F8 | Cross-instance authentication and live revocation: what the host accepts, how revocation propagates, and whether any bound is promised | yes |
| F9 | Deletion, retention, backup, and restore across instances, including which instance is authoritative | yes |
| F10 | Audit, privacy, abuse handling, and incident response across instances | yes |
| F11 | Versioning, compatibility, and upgrade order for any federation interface | yes before a released interface |
| F12 | Boundary with horizontal scaling, frontend extensions, GitLab SSO, and operations | no for the boundary; yes before claiming a shared-infrastructure, extension, or SSO interaction |

### F1 — Federation scope and sequencing

What an answer must settle: which of the intended capabilities (discovery, cross-instance DMs, joining another
department's servers, or a subset) is the first target; whether they are delivered together or separately; what
is explicitly out; and whether a pilot between two named departments is the intended first form. No ordering or
scope is proposed here.

### F2 — Instance identity and discovery

What an answer must settle: how an instance is identified (configured, generated, derived, or another basis);
whether that identity is the same as Q1's instance identity; whether discovery is manual configuration, an
operator-curated directory, or an automated mechanism; whether discovery reveals users, servers, or only
instances; and what a deployment does when discovery is unavailable. Every mechanism named here is an axis, not a
proposal.

### F3 — Trust, governance, and ownership

What an answer must settle: who may admit a peer, on what evidence, and with what record; how trust is withdrawn
and what happens to existing sessions, memberships, and content; how federation credentials or keys are issued,
rotated, and revoked; who owns the federation effort and its security review (ADR 0001 recommends a single
department and a separate security and trust specification); and how the trust model fails closed. This question
must be answered before any protocol or discovery design is reviewed.

### F4 — Cross-instance identity mapping

What an answer must settle: how a remote account is represented to a local user and in local storage; whether a
remote account needs a local shadow record, a cached display, or no local record; how usernames and display names
from another instance are disambiguated; how a remote account is linked to an authentication method (A12, A24);
and how an unreachable home instance is displayed. The answer must preserve FDN-2 and Q4's openness.

### F5 — Remote membership and authorization

What an answer must settle: whether a remote account can be a server member at all; if so, whether it can hold a
ladder position, be appointed a server administrator, satisfy the member-administrator invariant, hold a
private-channel grant, author messages, and be removed or leave; which instance is authoritative for each
decision; how ADR 0009's recovery guarantee behaves when administrators may be remote or unreachable; and how
private-channel grant clearing and rejoin work across the boundary. The local representation is fixed — separate
member-conditioned instance-administrator authority, appointment and demotion by a server administrator subject
to the invariant, operator-run instance-administrator appointment and removal, and member-only counting
(ADR 0010; ADR 0012; ADR 0015) — but whether any of it applies to a remote account is open. No answer
may infer authority from a peer's assertion without F3.

### F6 — Cross-instance direct messages

What an answer must settle: whether a cross-instance conversation is 1:1 in the same sense as FDN-10; which
instance holds the conversation record and the messages; whether one conversation per account pair spans
instances; whether self-messaging across instances is possible; what read state means across instances; which
instance's administrators may view current contents and previous versions; and whether the first-release
no-blocking rule survives or is qualified. The answer will require amending or qualifying `01`, `04`, and `05`
(I14), which this document does not do.

### F7 — Delivery, ordering, replay, and partitions

What an answer must settle: what guarantee a cross-instance message has; whether ordering is per conversation,
per instance, or none; how duplicates and replay are handled; whether cursors span instances; what a client sees
during a partition or a peer outage; and whether a send is refused, queued, or accepted with later delivery. The
answer must not promote the local per-stream counter, at-least-once delivery, stable-identifier deduplication, or
HTTP resync (FDN-8; ADR 0012) into federation guarantees.

### F8 — Cross-instance authentication and live revocation

What an answer must settle: whether the host instance accepts the user's home session, a short-lived assertion,
or a host-issued session; how that credential is bound to the account and instance; how the handshake's origin
and no-URL rules apply (ADR 0004, ADR 0005); how a home-instance revocation reaches an open connection on the
host; what bound applies or whether none is promised; and what happens when the home instance cannot be reached.
The answer must preserve the local delivery-time authorization rule (ADR 0010; FDN-14), the cookie handshake, the
local revalidation at least every 30 seconds (ADR 0012; FDN-4), and the local rule that a revoked or ended session's
connection closes promptly while a lost resource authorization filters only that resource (ADR 0014; FDN-4,
FDN-14), and remain compatible with A22, A23, A25, A26, R5, and M5, or explicitly supersede a constraint.

### F9 — Deletion, retention, backup, and restore across instances

What an answer must settle: where federated content is stored; which instance's deletion is authoritative and
how the other instance learns of it; what happens to previous versions and administrator history access; whether
a peer's copy is a Concord-controlled backup, a replica, a client cache, or a new category requiring an explicit
decision; how a restore on either side reapplies deletions and completes the retention, session, and invitation
corrections before exposure (Q16, M4, O6), given that ADR 0010 and ADR 0014 already fix the local ledger's
outside-restore location, durability, independent protection, verifiable reapply, and fail-closed gate, and
ADR 0015 fixes the pre-exposure corrections; and what happens when a peer is offline at deletion time. No new
retention exception may be created by implication, and the ledger exception may not be extended to a peer's copy.

### F10 — Audit, privacy, abuse, and incident response

What an answer must settle: which cross-instance actions are audited, by which instance, with what fields, and
for how long (A18, O7); which administrators may see federated content and history; how abuse from a peer is
handled; whether a deployment can refuse a peer; and how a suspected peer compromise is contained. The confirmed
local audit rule — administrator access to direct-message contents and previous versions, deletion of another
member's server message, and server recovery (ADR 0003; ADR 0011), with durable records written with their
action (ADR 0014; ADR 0015) — is not reopened; the answer must extend it to cross-instance access rather than
weaken it.

### F11 — Versioning, compatibility, and upgrade order

What an answer must settle: whether a federation interface is versioned; how a peer declares its version and
capabilities; what happens when peers differ; whether a minimum version is enforced; how a protocol change is
rolled out across independently operated departments; and whether any part of `05` S1 or S4 is reused or
replaced. The answer must state its own compatibility promise; the `/api/v1` additive rule and generated-type
drift check are local and make none for federation (ADR 0012).

### F12 — Boundary with scaling, extensions, SSO, and operations

What an answer must settle: whether federation and horizontal scaling ever share infrastructure; whether a
frontend extension may consume remote entities (E8), given that v1's versioned manifest and one navigation
contribution point are fixed locally (ADR 0014) and say nothing about remote entities; whether SSO and federation
identity are ever linked and, if so, how that avoids the username-match shortcut ADR 0003 forbids; and which
operational responsibilities (keys, peer inventory, monitoring, backup) belong to each department. No
shared-infrastructure, extension, or SSO decision is implied by federation.

## Testing

No application code exists. The checks below are documentation checks that can be run now, and conditional
acceptance cases for a future federation implementation. Every future test must be hermetic: two isolated local
instances in one harness, each with its own isolated database, a test-controlled transport stub, no DNS, no real
peer, no external network, and an injected clock. A test that cannot meet that must say how it avoids the
constraint. No test may present an unapproved federation mechanism as settled.

### Documentation checks (run now and after any specification change)

These are read-only checks over `docs/` and `AGENTS.md`. They need no network and no build.

1. **D1 — No document approves a federation design.** Search every non-superseded specification and ADR for
   "federation" and "federat"; every occurrence is a deferral, an out-of-scope entry, a dependency note, or this
   document's boundary statement. No document states a protocol, discovery mechanism, identity mapping, trust
   model, or transport as approved. *Determinable now.*
2. **D2 — The event log is never described as a federation transport.** Every place that describes the log as a
   delivery mechanism also keeps it internal to one deployment (ADR 0001; `04`; `05`; `06`). *Determinable now;
   mirrors I1.*
3. **D3 — Direct messages remain instance-local in every v1 statement.** `01`, `04`, and `05` say a direct
   message is between two accounts on one instance and do not claim cross-instance delivery. *Determinable now;
   mirrors I3.*
4. **D4 — No authority crosses an instance boundary.** `02`, `03`, and `05` each state that a session or
   authority from one instance is refused on another, and no document grants a cross-instance exception.
   *Determinable now; mirrors I2.*
5. **D5 — No federation configuration key exists.** Every specification's "Configuration" section either names
   no key or names only keys owned by an answered policy; no document introduces a federation, peer, discovery,
   or trust key. *Determinable now.*
6. **D6 — Every document's boundary list names federation or area 8.** `01` to `07` each list federation or area
   8 as out of scope or as a dependency. *Determinable now.*
7. **D7 — Events stay instance-qualified and content-free.** `04` P2 and `05` P26 include an instance identifier
   and exclude a message body, consistent with ADR 0012's body-free event rows. *Determinable now; mirrors I7.*
8. **D8 — The index table and ADR list are accurate.** `docs/README.md` lists area 8 as proposed with this
   filename and every area as proposed; its ADR list includes ADR 0015 as accepted and names 0016 as next;
   `AGENTS.md` records this document; and no ADR claims federation is decided. The reconciliation prose in
   `docs/README.md` and `AGENTS.md` records the ADR 0015 reconciliation as complete, matching I23, and is not
   treated as an index-table error. *Determinable now.*
9. **D9 — Federation is not described as horizontal scaling.** ADR 0001 and `06` keep the two separate, and no
   document uses one to justify the other. *Determinable now; mirrors I4.*
10. **D10 — Identifiers stay opaque to clients and extensions.** `05` P3 and `07` P21 require opacity, and no
    document adds a client rule that parses an instance from an identifier. *Determinable now; mirrors I6.*
11. **D11 — ADR 0011 is reflected and its mechanisms stay open.** No non-superseded specification, and no
    foundation or inventory row here, lists recovery audit, invitation-code secrecy, the direct-message access
    disclosure, or safe Markdown rendering as undecided; each states ADR 0011's confirmed rule, and FDN-6,
    FDN-9, FDN-15, FDN-16, I10, I19, and I25 agree. ADR 0014 fixes digest-only invitation storage and audit
    durability; ADR 0015 fixes the restricted Markdown subset, the audit write coupling, and the delegation of the
    invitation encoding and safe default thresholds. The mechanisms those records leave open — the invitation's
    entropy floor, length, digest algorithm and salting or peppering, lookup form, delivery and link handling,
    rate-limit keys, windows, and refusal response; audit storage, retention, readers, field set, atomic
    mechanism, and refused attempts; notice placement and wording; exact Markdown syntax, disallowed-link and
    image-syntax display, highlighting, length limits, rendering location, and stored form — remain open and are
    not designed. *Determinable now; mirrors I19, I24, and I25.*
12. **D12 — ADR 0012 and ADR 0013 are reflected and their mechanisms stay open.** No non-superseded
    specification, and no foundation or inventory row here, lists the session lifetime, cookie attributes, CSRF
    mechanism type, Argon2id algorithm, no-email-verification and no-self-service-recovery rules, CLI setup,
    cookie handshake, 30-second revalidation, separate instance-administrator authority, appointment by a member
    holding Administrator, per-stream ordering, at-least-once delivery, body-free events, `/api/v1` and additive
    compatibility, committed generated TypeScript with a CI drift check, single-origin TLS, forward-only
    migrations, the frontend extension API v1, source-level-only backend extensibility, escaped raw HTML, the
    `http`/`https`/`mailto` navigable-link allowlist, no remote images, signed-in known-password change, or the
    creator-revocation exclusion as undecided. FDN-4, FDN-6 to FDN-8, FDN-12, FDN-13, FDN-16 to FDN-18, I8, and
    I20 to I22 agree. The mechanics those records left open, as I20 to I22 now qualify them, remain open except
    where ADR 0014 delegates or ADR 0015 fixes or delegates a choice (D14; D15); they are not designed here.
    *Determinable now; mirrors I20 to I22.*
13. **D13 — The set is still proposed and implementation-gated.** All eight specification documents carry
    `status: proposed`; no document is `active`, claims review complete, or claims implementation approval; and
    the open questions in `01` to `08` remain unanswered unless the user has recorded an answer. *Determinable
    now; mirrors I23.*
14. **D14 — ADR 0014 is reflected and its mechanisms stay open.** No non-superseded specification, and no
    foundation or inventory row here, lists as undecided the prompt closure of a revoked or ended session's
    connection, the separation of that closure from resource filtering, the trusted-proxy-established rate-limit
    source, audit durability, digest-only invitation storage, the ledger's independent protection and verifiable
    reapply, the frontend extension v1 floor of a versioned manifest and one navigation contribution point, or the
    delegation of engineering choices within fixed constraints. FDN-4, FDN-9, FDN-11, FDN-13, FDN-15, FDN-19, and
    I24 agree. The mechanisms and values ADR 0014 leaves open to the user — the expiry-only connection case and
    closure reporting, trusted-proxy configuration and the hop rule, audit storage and the atomic mechanism,
    invitation digest design, ledger technology and verification, and the manifest and navigation contracts —
    remain open and are not designed, except where ADR 0015 fixes or delegates one (D15). The generator, migration
    tool, cursor encoding, and counter serialization are delegated to the implementer within ADR 0014's
    constraints and are not user questions. *Determinable now; mirrors I24.*
15. **D15 — ADR 0015 is reflected and its mechanisms stay open.** No non-superseded specification, and no
    foundation or inventory row here, lists as undecided server-administrator appointment and demotion under the
    member-administrator invariant, operator-run instance-administrator appointment and removal, other-session
    revocation on a known-password change with the current session kept, administrator session ending without a
    password reset, the audit record written with its action and the action failing when it cannot be written,
    the restore's pre-exposure retention and session and invitation invalidation, the restricted Markdown subset
    with an implementer-selected pinned renderer, or the delegation of the invitation encoding and safe default
    rate-limit thresholds. FDN-6, FDN-9, FDN-11, FDN-15, FDN-16, FDN-18, FDN-19, I8, I19, I22, and I25 agree. The
    mechanisms and values ADR 0015 leaves open to the user — the further instance-administrator permissions and
    operator command shape; the appointment and demotion interface, acceptance, confirmation, and audit; the
    password-change operation, concurrent sessions, idle reset, and audit; which sessions may be ended; the audit
    atomic mechanism, storage, retention, readers, and field set; the restore mechanism, evidence, authority, and
    post-backup credential rollback; the exact Markdown syntax and display; and the invitation entropy floor,
    digest design, delivery, and rate-limit keys and windows — remain open and are not designed. *Determinable
    now; mirrors I25.*

### Conditional acceptance cases (future implementation)

Each case is marked **determinable now** (a v1 negative test that should pass today) or **blocked by F<n>**.

1. **T1 — The v1 contract has no cross-instance operation.** Given the first-release OpenAPI artifact and
   WebSocket schema, when their operations and events are inspected, then none addresses another instance,
   names a peer, or consumes a remote log. *Determinable now* (FDN-12; `05` "Actions with no first-release
   contract").
2. **T2 — An instance-qualified reference from another instance does not resolve.** Given two isolated instances
   each holding local identifier 7, when a reference qualified with the other instance is resolved, then it does
   not resolve locally. *Determinable now* (FDN-2; `01` T11).
3. **T3 — No event crosses instances.** Given two isolated instances with their own databases and dispatchers,
   when one instance commits a message event and the other's dispatcher runs, then the second instance receives
   nothing, and no code path reads the first instance's log. *Determinable now* (FDN-8; `04` T2 to T4, adapted).
4. **T4 — A session or authority from one instance is refused on another.** Given a session and an
   instance-administrator authority from instance A, when either is used against instance B, then B treats the
   request as unauthenticated and refuses the authority. *Determinable now* (FDN-4, FDN-5; `02` T14; `03` T32;
   `05` T7).
5. **T5 — Instance-administrator authority does not cross.** Given an instance administrator on A and a server
   on B, when the administrator attempts a server action on B, then it is refused and no state changes.
   *Determinable now* (FDN-5; `03` T32).
6. **T6 — A federated direct message between two instances.** Given accounts on A and B, when one starts a
   conversation with the other and both exchange messages, then the agreed participants, conversation owner,
   authorization, deletion, and admin-visibility rules hold. *Blocked by F4, F5, F6, F7, F8, F9.*
7. **T7 — A user joins a server hosted on another instance.** Given an account on A and a server on B, when the
   account accepts a B invitation and exchanges channel messages, then the agreed remote membership,
   authorship, role, and invariant rules hold. *Blocked by F3, F4, F5, F8, F9.*
8. **T8 — Discovery finds a remote user without granting authority.** Given a discovery answer from F2, when a
   local user finds a remote account, then discovery reveals only what F2 approves and creates no membership,
   authority, or content access. *Blocked by F2, F3, F4.*
9. **T9 — An unknown or revoked peer is refused.** Given a peer not in the approved trust set, or one whose
   trust was withdrawn, when it attempts a federation exchange, then the exchange is refused fail-closed and no
   state changes. *Blocked by F3.*
10. **T10 — Revocation reaches a remote open connection within the agreed rule.** Given a user whose home session
    is revoked while connected to a host instance, when the agreed interval passes, then the host stops honouring
    the connection as F8 settles, or the agreement states that no bound is promised. *Blocked by F8, with A23,
    R5, M5.* ADR 0014 fixes the local rule that a revoked session's connection closes promptly; the cross-instance
    bound and propagation path remain F8's.
11. **T11 — A deletion is not resurrected across instances.** Given a message deleted on its authoritative
    instance after a peer backup was taken, when the peer restores and exposes its data, then the deleted
    content is not exposed before the approved reapply runs, the restore completes the edit-history retention
    and session and invitation invalidation steps, and the test states which ledger spans the instances.
    *Blocked by F9, with Q16, M4, O6.* ADR 0010 and ADR 0014 fix the local ledger's independence, verifiable
    reapply, and fail-closed gate; ADR 0015 fixes the pre-exposure corrections; which instance's ledger covers a
    cross-instance restore remains F9's.
12. **T12 — Mismatched peers do not silently interoperate.** Given two instances on versions the agreed
    compatibility rule does not consider compatible, when they attempt a federation exchange, then the behaviour
    is the refusal or defined subset F11 settles, never a silent partial success. *Blocked by F11.*
13. **T13 — A member instance administrator acts; a non-member does not.** Given an instance administrator who
    is a current member of a server and another who is not, when each attempts the confirmed administrator
    powers on that server, then the member is treated as a server administrator there and the non-member is
    refused, gains no server content access, and can still use the recovery guarantee without gaining
    membership or content access. *Determinable now* (ADR 0010; FDN-6; `03` R1, R6).
14. **T14 — A lost access filters delivery without closing the connection.** Given an open connection receiving
    a server channel's events and an unrelated direct message, when the account loses access to the server
    resource, then subsequent events for that resource are not delivered, the connection stays open, the
    unrelated direct-message stream continues, and already-delivered content is not retracted. *Determinable
    now* (ADR 0010; ADR 0014; FDN-14; `04` P12a).
15. **T15 — A cross-instance administrator content access is audited.** Given a federated conversation or a
    previous message version served by a host instance, when an administrator with the confirmed authority views
    it, then the instance that F10 designates writes a record naming the actor, the affected resource, the
    action, and the time, without copying content or carrying a credential or session value, and the test
    states which instance holds the record. *Blocked by F9, F10.* ADR 0011 fixes the local record's fields and
    its no-content rule; ADR 0014 requires the record to be durable; ADR 0015 requires it to be written with the
    action and the action to fail if it cannot be written; the cross-instance owner is F10's.
16. **T16 — A revoked session's connection closes while a lost resource authorization does not.** Given an open
    connection authenticated by a session, when the session is revoked or ended, or when a known-password change
    revokes that other session, then every WebSocket connection authenticated by it is closed without waiting for
    the next revalidation; and given a second open connection that loses only access to a server resource, when
    that access is lost, then only that resource's delivery stops, the connection stays open, and unrelated
    streams continue. *Determinable now* (ADR 0014; ADR 0015; FDN-4, FDN-14; `04` F10).

## Acceptance criteria

- [ ] The document traces every approved v1 foundation it relies on to a named ADR or specification, and every
  derived boundary rule cites the confirmed decision it follows from.
- [ ] The intended later capabilities and the explicit non-goals are stated, and no protocol, transport,
  discovery mechanism, identity mapping, trust model, schema, API, event, or configuration key is designed.
- [ ] The document states that the event log is not a federation transport and that federation is not horizontal
  scaling, with the sources for both.
- [ ] Live-authentication, deletion/privacy, and identity uncertainties are recorded as risks and open
  questions, not resolved. The local member-administrator counting, delivery-time authorization, and
  deletion-ledger exception are recorded as approved foundations, while their residual mechanics and every
  cross-instance variant remain open.
- [ ] The document records ADR 0011's confirmed invitation secrecy, administrator audit, direct-message
  disclosure, and safe-Markdown rules as foundations, keeps the mechanisms ADR 0011 leaves open open, and states
  that federation inherits rather than relaxes them.
- [ ] The document records ADR 0012's confirmed local session, cookie, CSRF, ordering, delivery, event-payload,
  contract, deployment, migration, and extension defaults, and ADR 0013's known-password change and
  private-channel confirmation, as foundations; keeps the residual mechanics those records leave open open; and
  states that none of them is a federation guarantee.
- [ ] The document records ADR 0014's confirmed prompt closure of a revoked or ended session's connection beside
  resource filtering, trusted-proxy-established rate-limit sources, durable audit records, digest-stored
  high-entropy invitation codes, the independently protected and verifiable deletion ledger, the frontend
  extension v1 floor, and delegated engineering choices as foundations; keeps the mechanisms and values ADR 0014
  leaves open open; and states that federation neither inherits a closed cross-instance rule from them nor
  relaxes them.
- [ ] The document records ADR 0015's confirmed server-administrator appointment and demotion under the
  member-administrator invariant, operator-run instance-administrator appointment and removal, other-session
  revocation on a known-password change with the current session kept, administrator session ending without a
  password reset, the audit record written with its action, the restore's pre-exposure retention, session, and
  invitation corrections, the restricted Markdown subset with an implementer-selected pinned renderer, and the
  delegated invitation encoding and rate-limit defaults as foundations; keeps the mechanisms and values ADR 0015
  leaves open open; and states that federation neither inherits a closed cross-instance rule from them nor
  relaxes them.
- [ ] The inventory records ADR 0010's, ADR 0011's, ADR 0012's, ADR 0013's, ADR 0014's, and ADR 0015's effect on
  the earlier ambiguities, including that recovery audit, separate instance-administrator authority, server
  appointment and demotion, operator-run instance-administrator lifecycle, session lifetime and cookie
  attributes, CSRF mechanism type, per-stream ordering, at-least-once delivery, body-free events, `/api/v1`
  additive compatibility, generated-TypeScript drift checking, single-origin TLS, forward-only migrations,
  frontend extension API v1, the restricted Markdown subset and link/image policy, prompt session-revocation
  closure, trusted-proxy rate-limit sources, durable audit with its write coupling, digest-only invitation
  storage, the ledger's independent protection and verifiable reapply, and the extension v1 floor are confirmed,
  while the mechanisms those records leave open and the delegated choices are not presented as settled, and
  confirms that every reviewed repetition of ADR 0001's source-of-truth rule states the deletion-ledger
  exception.
- [ ] Open questions F1 to F12 are substantive, name what an answer must settle, and present no default as
  approved; ADR 0012 to ADR 0015 answer none of them.
- [ ] The compatibility section states only the approved instance-awareness requirement and explicitly makes no
  further compatibility promise.
- [ ] Documentation checks D1 to D15 are specific and runnable read-only; conditional tests are marked
  determinable or blocked by a named F question; every future test is hermetic.
- [ ] The cross-spec coherence inventory cites section references and, where useful, `file:line` snapshots,
  distinguishes consistencies, ambiguities, contradictions, and blockers, and states that no policy amendment is
  applied.
- [ ] The inventory records that the ADR 0010 alignment touched `01`, `02`, `03`, `06`, and this document, that
  ADR 0011 is reflected across `01` to `07` as I19 records, that ADR 0012 and ADR 0013 are reflected across `01`
  to `07` as I20 to I23 record, that ADR 0014 is reflected across `01` to `07` as I24 records, and that ADR 0015
  is reflected across `01` to `07` and this document as I25 records; this revision edits only this document, no
  ADR or application file is edited, `docs/README.md` and `AGENTS.md` list ADR 0010 to ADR 0015 and the proposed
  set, and I23 records that their reconciliation prose matches ADR 0015.
- [ ] No application code, dependency, configuration key, migration, or ADR is added; the repository still has no
  manifest.
- [ ] The document has a dev plan, and no stage authorizes implementation before the user asks separately.

## Out of scope

- A federation protocol, wire format, transport, discovery protocol, trust establishment, credential or key
  management, or remote-entity schema.
- Cross-instance HTTP operations, WebSocket events, error identifiers, or generated types.
- Remote membership, remote roles, remote administrator status, or cross-instance authorization.
- Cross-instance direct-message, channel, or history semantics.
- Data migration, instance merge, multi-tenancy, or splitting an instance.
- Horizontal scaling, replicas, brokers, shared caches, Dragonfly, or Ceph S3 adoption (ADR 0001).
- GitLab SSO and its identity linking (ADR 0003; `02` A24).
- Runtime plugins and backend extension interfaces (`07`; ADR 0001).
- File uploads, voice, and video (ADR 0001).
- Privacy, data-residency, legal retention, and organizational policy beyond the product's stated retention
  defaults.

## Configuration

This document names no configuration key. No federation setting is approved, and a key would freeze a decision
nobody made. The configuration surface's format, namespace, precedence, and secret handling belong to area 6
(`06` O2, O9). Any future federation key must be named, valued, defaulted, and checked against the keys already in
use in the change that answers the relevant `F` question; naming one earlier is not permitted.

| Property | Policy owner | Top-level key | Default when missing | Status |
| --- | --- | --- | --- | --- |
| Federation peers, discovery, or trust material | F2, F3, F10 | not named | none; no federation | open |
| Federation interface version | F11 | not named | none; no federation | open |
| Federation credentials or keys | F3, F10; `06` O9 | not named | none; no federation | open |

## Errors

This document defines no runtime error identifier, because no federation behaviour exists. Any future federation
refusal must be named by the change that approves it, must not borrow or reinterpret an existing domain
identifier, and must use area 5's transport (`05` S2) without disclosing more than `03` R6 allows. No identifier
is invented here.

## Additional dependencies

None. The repository has no dependency manifest, and this document selects no protocol library, discovery client,
cryptography library, or transport. Any future federation work must record its exact dependencies in the change
that approves it and pin them once the project has manifests. No pin, lockfile, command, or suite result is
claimed.

## Dependencies on other documents

| Document | What this document uses | What stays there |
| --- | --- | --- |
| ADR 0001 | Instance-aware identity, one-deployment shape, transactional event log, federation as later work, the recommendation for a separate trust specification, the federation-versus-scaling distinction | Any federation protocol, discovery, identity mapping, or trust decision |
| ADR 0002 | Instance boundary, username scope, DM scope, deletion and retention defaults | Retention keys, backup configuration, ledger mechanism |
| ADR 0003 to ADR 0006 | Session binding, cross-instance refusal, handshake authentication, origin rules, no-URL credentials, bounded revocation | Residual authentication mechanics: credential digest, revocation mechanism, CSRF token mechanics, cookie name and expiry, origin keys, failed-revalidation handling, the expiry boundary and idle-reset uses (A25, A26), and any cross-instance bound; ADR 0014's prompt revocation closure and trusted-proxy source rule are recorded with ADR 0014 |
| ADR 0007 to ADR 0009 | Administrator status, two-position ladder, instance-administrator counting, recovery guarantee | Recovery mechanism, what it leaves behind, and which account receives the restored authority |
| ADR 0010 | Member-scoped instance-administrator authority, recovery without content access, deletion-ledger exception and fail-closed restore, delivery-time authorization | Ledger contents and storage, invariant check timing, further permissions, live-delivery mechanics; ADR 0014 adds the ledger's independent protection and verifiable reapply |
| ADR 0011 | Invitation-code secrecy, the separate acceptance rate limit, log and referrer handling, administrator access audit for DM contents and previous versions, deletion of another member's server message, and server recovery, the DM access disclosure, safe Markdown rendering | The invitation's entropy floor, length, digest design, delivery and link mechanism, revocation, targeting, and rate-limit keys, windows, and refusal (Q7; A8); audit storage, retention, readers, field set, atomic mechanism, and refused attempts (A18; O7); notice placement and wording; exact Markdown syntax, disallowed-link and image-syntax display, highlighting, length limits, rendering location, stored form (Q14; M6). ADR 0014 fixes digest-only storage and audit durability; ADR 0015 fixes the subset and the write coupling and delegates the encoding and default thresholds |
| ADR 0012 | Session lifetime, cookie attributes, CSRF mechanism type, Argon2id and the 12–128 length, no email verification or self-service recovery, CLI setup, cookie handshake and 30-second revalidation, separate instance-administrator authority, appointment by a member holding Administrator, per-stream ordering, at-least-once delivery and deduplication, body-free events, `/api/v1` additive compatibility, committed generated TypeScript with a CI drift check, single-origin TLS, forward-only migrations, frontend extension API v1, source-level-only backend extensibility, escaped raw HTML, the `http`/`https`/`mailto` link allowlist, and no remote images | Credential digest and revocation, CSRF token mechanics, cookie name and expiry, password parameters and counting, origin keys, failed-revalidation handling, the expiry boundary and idle-reset uses (A25, A26), appointment and demotion operation and audit, control-event ordering, cursor durability and replay/live handoff, retention, error envelope and WebSocket versioning, generator output location, proxy and migration configuration, and the extension-point catalogue; ADR 0014 delegates the generator, migration tool and run mode, cursor encoding, and counter serialization; ADR 0015 decides demotion and the operator-run instance-administrator lifecycle |
| ADR 0013 | Signed-in known-password change, and the private-channel creator-revocation exclusion for a member instance administrator | Password-change operation, confirmation, concurrent-session and idle-reset handling, audit, validation, and errors; what happens when a private-channel creator loses administrator status; ADR 0015 fixes other-session revocation with the current session kept |
| ADR 0014 | Prompt closure of a revoked or ended session's connection beside resource-level filtering, trusted-proxy-established rate-limit sources, durable audit records, digest-stored invitation codes, the independently protected and verifiable deletion ledger, the frontend extension v1 floor of a versioned manifest and one navigation contribution point, and delegated engineering choices within fixed constraints | The prerequisites ADR 0014 leaves for the affected areas, except where ADR 0015 settles one: closure path and close code, trusted-proxy configuration and hop rule, audit atomic mechanism, invitation digest design, ledger protection and verification mechanism, and the manifest and navigation contract; the delegated choices themselves, which are the implementer's; no federation question |
| ADR 0015 | Server-administrator appointment and demotion under the zero-administrator invariant; operator-run instance-administrator appointment and removal; other-session revocation on a known-password change with the current session kept; administrator session ending without a password reset; the audit record written with its action; the restore's pre-exposure retention and session and invitation invalidation; the restricted Markdown subset with an implementer-selected pinned renderer; delegated invitation encoding and safe default rate-limit thresholds | The further instance-administrator permissions and operator command shape; the appointment and demotion interface, acceptance, confirmation, and audit; the password-change operation and audit; which sessions may be ended; the audit atomic mechanism, storage, retention, readers, and field set; the restore mechanism, evidence, authority, and post-backup credential rollback; the exact Markdown syntax and display; the invitation entropy floor, digest design, delivery, and rate-limit keys and windows; no federation question |
| `01-product-domain.md` | Instance and identity vocabulary, invitation and audit rules, Markdown boundary, DM scope, out-of-scope list, Q1, Q4, Q6, Q7, Q11, Q14, Q16 | Product questions not about federation |
| `02-authentication-and-sessions.md` | Session binding, instance-scoped sessions, handshake constraints, known-password change, A12, A15, A18, A23, A24, A25, A26 | Residual authentication mechanics and all A questions |
| `03-roles-and-permissions.md` | Instance-scoped authorization, actor vocabulary, cross-instance refusal, separate instance-administrator authority, appointment by an Administrator, R1 to R6 | Role catalogue, appointment operation, overrides, live enforcement |
| `04-messaging-and-realtime.md` | Event log not transport, instance-qualified and body-free events, per-stream ordering, at-least-once delivery, deletion boundaries, prompt session-revocation closure beside resource filtering, the delegated counter serialization, M1 to M6 | Residual delivery mechanics, retention, ledger contents and verification |
| `05-api-surface-and-generated-types.md` | No federation operation, opaque identifiers, `/api/v1` additive contract, generated-TypeScript drift check, delegated generator and cursor encoding, S1 to S6 | Error envelope, WebSocket versioning, generator output location, list order and invalid-cursor handling, deprecation, API shapes |
| `06-packaging-deployment-and-operations.md` | One deployment, single-origin TLS, forward-only migrations, delegated migration tool and run mode, secrets, backup and restore, O1 to O9 | Configuration keys, proxy configuration, migration-chain recording, backup mechanism |
| `07-frontend-extensibility.md` | Opaque identifiers, no cross-instance calls, extension API v1, the versioned manifest and navigation contribution point floor, source-level-only backend extensibility, E8 | Extension-point catalogue, the manifest's format and fields, the navigation point's contract, further contracts, compatibility within v1 |

## Dev plan

This document authorizes no implementation. Its dev plan is documentation work: resolving the open questions,
then writing the design documents those answers require. Stages are provisional and sequential. Implementation
starts only when the user asks for it separately, and this document cannot become `active` until every open
question above is answered.

1. **Freeze the boundary.** Keep this document's foundations, non-goals, distinctions, and inventory current as
   the other specifications are reviewed. Re-run documentation checks D1 to D15 after any specification change.
   No code.
2. **Resolve scope, discovery, and the scaling boundary (F1, F2, F12).** Record the user's answers as new ADRs
   (0016 is next; ADR 0014 and ADR 0015 are accepted and answer no `F` question) and update `AGENTS.md` in the
   same change. No
   design beyond the answer. No code.
3. **Resolve trust, ownership, and identity mapping (F3, F4).** If ADR 0001's recommendation is followed, this
   stage produces the separate security and trust specification before any protocol design, recorded as its own
   ADR and document. It must satisfy Risk 1's requirements. No code.
4. **Resolve remote membership, authorization, DMs, and delivery (F5, F6, F7, F8).** Record the decisions as
   ADRs, then write the amendment pass that qualifies `01` to `05` where they assume a local actor, session, or
   conversation (I14, I15). The amended documents keep their own status until that stage completes. No code.
5. **Resolve deletion, audit, and incident response (F9, F10).** Record the decisions as ADRs and reconcile them
   with Q16, M4, O5, O6, A18, O7, and O9; no new retention exception may be introduced, and ADR 0010's
   outside-restore ledger exception, with ADR 0014's independent protection and verifiable reapply, may not be
   extended to a peer's copy. No code.
6. **Write the federation design and its versioning rule (F11).** A separate approved specification, with its own
   testing and acceptance criteria, covering only what the user approved in stages 2 to 5. It must state its own
   compatibility promise. No code until that specification is approved.
7. **Final acceptance pass.** Re-run D1 to D15, confirm no other document was silently amended, confirm no
   federation mechanism is presented as approved, and confirm the specification set remains the gate for
   implementation. Only the user's separate request starts any code.
