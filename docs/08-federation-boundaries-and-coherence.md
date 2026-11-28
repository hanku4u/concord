---
status: proposed
description: Records the first-release constraints a later federation must preserve, the intended later capabilities and explicit non-goals, the risks, the open decisions that must be settled before any federation design, and the remaining cross-spec ambiguities.
---

# 08 Federation boundaries and coherence

## Purpose

Federation is not built in the first release (ARCH-7). This document records only:

1. the first-release constraints that must be preserved so a later federation stays possible;
2. the intended later capabilities and the explicit non-goals;
3. the risks any later design must face and the open questions F1 to F12 that gate it;
4. the cross-spec ambiguities that still need a user decision (none remain; ADR 0020), and documentation checks for
   the set.

It designs no protocol, discovery mechanism, trust model, identity mapping, transport, remote-entity schema, API,
event, configuration key, or code, and it authorizes no implementation (DOC-1). A federation implementation needs
its own approved design; ARCH-7 recommends a separate security and trust specification before that work starts.
Rationale for federation as the growth path is in ADR 0001, "Federation versus horizontal scaling as the growth
path".

## Governing decisions

ARCH-2, ARCH-3, ARCH-5, ARCH-7 (single process, PostgreSQL plus ledger, one instance, federation deferred);
ID-1, ID-2 (instance-aware identity, per-instance usernames); AUTH-2, AUTH-5, AUTH-15, WS-1 to WS-9 (instance-bound
sessions, no URL credentials, SSO linking proof, handshake and revocation); ADM-6, ADM-9, ADM-11 (member-conditioned
instance-administrator authority, invariant, recovery); ADM-14, ADM-15 (recovery scope and precondition); SRV-11 to
SRV-14 (invitation secrecy and lifetime); MSG-4 to MSG-13 (deletion, ledger and its scope, restore, rendering, outside
copies); DM-1, DM-2 (instance-local DMs, admin access disclosed); RT-1 to RT-6
(local event log, ordering, delivery-time authorization); AUD-1 to AUD-4 (audit); API-1 to API-3 (local contract);
OPS-2, OPS-3 (deployment shape, forward-only migrations); EXT-1, EXT-2, EXT-3, EXT-5 (extension boundary); AGT-1,
AGT-2, AGT-6, AGT-7, AGT-9, AGT-13, AGT-20 (backend agents and their egress); DOC-2 (delegation); and the ADR 0020 and
ADR 0021 answers cited below (local first-release answers checked against FDN-1 to FDN-20).

## Scope

In scope: the v1-to-federation boundary, the constraints to preserve, intended capabilities, non-goals, risks,
F1 to F12, the remaining cross-spec ambiguities, and documentation checks plus conditional acceptance cases.

Out of scope: a federation protocol, wire format, transport, discovery or trust mechanism, credential or key
management, remote-entity schema, cross-instance HTTP operations, WebSocket events, error identifiers, or generated
types; remote membership, roles, or authorization; data migration, instance merge, multi-tenancy, or splitting an
instance; horizontal scaling, replicas, brokers, shared caches, Dragonfly or Ceph S3 (ARCH-2); GitLab SSO (AUTH-15;
`02` A24); runtime plugins and backend extension interfaces other than the agent interface (EXT-5; AGT-2); file uploads, voice, and video (ARCH-6);
privacy, data-residency, and legal policy beyond the product's stated retention defaults.

## Terms

- **Instance** — one Concord deployment (ARCH-5); the uniqueness and authorization boundary in v1.
- **Home instance** — the instance holding an account's record. **Host instance** — the instance holding the
  resource a request is evaluated against. In v1 both are always the only instance.
- **Remote instance / remote account / peer** — any other instance, an account homed there, and an instance a
  deployment has a relationship with. None exists as a product concept in v1; no relationship type is defined
  (F2, F3).
- **Federation transport** — any channel carrying traffic between instances. None is approved; the event log is
  not one (ARCH-7).
- **Horizontal scaling** — more processes or infrastructure for one instance's load; separate later work, not
  federation (ARCH-7).

## First-release constraints to preserve

Each line is a constraint the first release must keep so federation stays possible. None adds policy; where a line
is disputed, the cited decision governs.

- **FDN-1 Instance boundary.** One instance holds its own data; v1 exchanges no data between instances
  (ARCH-5, ARCH-7).
- **FDN-2 Instance-aware identity.** Every account and referenced entity stays identified with its owning instance
  (ID-1). The instance identity is an operator-set lowercase DNS name that never changes and is never derived from a
  request (ADR 0020 Q1a); the local identifier form is 22 base64url characters over 128 random bits (`01` Q4a,
  chosen at `03` stage 1) and remote identities are deferred (Q4b).
- **FDN-3 Username scope.** Usernames are unique per instance, case-insensitive, immutable in v1, and never
  reused (ADR 0020 Q2a, Q2c, Q15c); display names are not unique (ID-2).
- **FDN-4 Instance-bound sessions.** A session from one instance authenticates nothing on another; handshake,
  revalidation, and revoked-session closure stay local rules (AUTH-2, WS-1 to WS-9).
- **FDN-5 Instance-scoped authorization.** Every authorization decision is made within one instance against
  current state; a WebSocket adds no authority (RT-5).
- **FDN-6 Administrator authority is local and member-conditioned.** Instance-administrator authority never
  applies on another instance; administrator counting, the invariant, and recovery stay as decided (ADM-6, ADM-9,
  ADM-11).
- **FDN-7 One deployment shape; federation is not scaling.** Nothing assumes replicas, brokers, caches, or a
  second instance; neither federation nor scaling justifies the other (ARCH-2, OPS-2, OPS-3, ARCH-7).
- **FDN-8 Event log stays local.** Event rows stay instance-qualified and body-free; the log is never exposed to,
  read from, or described as a channel to another instance; local ordering, at-least-once, deduplication, and
  resync are not cross-instance guarantees. Reusing the transactional-recording pattern later is not reusing the
  log (RT-1 to RT-4, ARCH-7).
- **FDN-9 Invitation secrecy survives any later cross-instance path.** Single-use, high-entropy, digest-only,
  log- and referrer-free codes, and the separate acceptance limit keyed through the trusted proxy chain
  (SRV-11 to SRV-13, AUTH-14). Links carry the code only in the URL fragment, and the stored digest is SHA-256 of a
  128-bit code (ADR 0020 Q7b to Q7d). A verbatim peer copy of a code is not approved (F9).
- **FDN-10 DMs are 1:1 on one instance.** One reused conversation per pair of local accounts, self-messaging
  allowed, no blocking (DM-1; ADR 0020 Q12a, Q12b).
- **FDN-11 No new retention exception or external store.** The ledger exception covers the local ledger only
  and is never extended to a peer's copy; the restore gate is unchanged (ARCH-3, MSG-5, MSG-7, MSG-8). The ledger's
  added scope is MSG-12's password changes and MSG-13's channel deletion, account deletion, operator deactivation and
  reactivation, instance-administrator grants and revokes, and removal of an agent from a channel (AG15), all
  identifiers and times only; every entry, the
  anchor each ledgered transaction records, and restore-required mode (ADR 0021) stay local, and no entry names or is
  sent to a peer. The outside copies MSG-11 and AGT-20 accept (model providers, external service destinations) are
  operator-configured egress under AGT-6 and AGT-7, not a precedent for treating a peer's copy as outside the
  deletion guarantee; that is F9's to decide.
- **FDN-12 The `/api/v1` contract is local.** No federation operation or cross-instance delivery exists; the
  additive rule and drift check version no federation interface (API-1, API-2).
- **FDN-13 Extensions see opaque identifiers.** No extension adds an operation, event, role, permission, or
  cross-instance call (EXT-2, EXT-3, and EXT-5; `05` P3; `07` T21).
- **FDN-14 Delivery-time authorization.** A lost access filters only that resource; unrelated streams continue
  (RT-5, RT-6, WS-9).
- **FDN-15 Local audit and DM disclosure are never removed.** A federation layer may extend them to
  cross-instance access; any record it adds is durable and written with its action (AUD-1 to AUD-4, DM-2).
- **FDN-16 Rendering policy applies to every body,** including one originating on another instance (MSG-10).
- **FDN-17 Cookie and CSRF rules stay host-only and local** (AUTH-6 to AUTH-8, WS-7).
- **FDN-18 No recovery path appears through federation.** Local password change and administrator session
  ending stay as decided, and the only recovery is the local operator command `concord account reset-password`
  (ADR 0020 A9a), outside the product; federation adds no reset or recovery (AUTH-9 to AUTH-12).
- **FDN-19 Delegation is local.** DOC-2's delegated choices are local mechanisms; no federation mechanism,
  value, or interface is delegated.
- **FDN-20 Agents are instance-local.** An agent is built into one instance's backend (AGT-1, AGT-2), is not an
  account (AGT-9), and acts only in that instance's channels for that instance's tagging users (AGT-7). Its
  identifier is instance-qualified like every other entity (ID-1, FDN-2) and is reserved only within that instance
  (AGT-9). Model-provider and service-tool egress (AGT-6, AGT-7, AGT-20) is operator-configured outbound traffic, not
  a federation transport: it carries no Concord session or authority, is never treated as delivering an event or
  message to a peer, and a service destination that happens to be another Concord deployment is an ordinary
  external destination under AGT-20, not a peer. The agent interface version (AGT-8) is not a federation interface version (F11).

Also derived from FDN-1: no first-release route, event, field, configuration key, or UI element exists solely to
prepare for federation. Instance-aware identity is the only approved accommodation.

### What compatibility is and is not promised

Promised: an entity's owning instance remains part of its identity (FDN-2); identifiers stay opaque to clients and
extensions (FDN-13); sessions and authority stay instance-bound (FDN-4 to FDN-6). Not promised: that any federation
reuses the v1 event envelope, event log, HTTP contract, WebSocket frames, schema, role model, or session model; that
independently upgraded instances interoperate; that any v1 deployment's data is federatable; or that any intended
capability is delivered. A later federation specification states its own compatibility rule (F11).

## Intended later capabilities

From ARCH-7; an intention, not a commitment, scope, order, or design:

- independently resourced departments, each running its own deployment and owning its data;
- discovery of each other's users (F2);
- cross-instance direct messages (F4, F6);
- joining another department's servers and channels (F4, F5).

## Explicit non-goals

No federation in v1 (no exchange, remote identity, cross-instance route or event, or peer configuration); no
protocol, transport, discovery, or trust design; no identity mapping or cross-instance authorization model; no data
migration, instance merge, or multi-tenancy; federation is not horizontal scaling; no adoption of a broker, shared
cache, or object store; federation does not replace GitLab SSO (SSO authenticates to one instance, federation
connects instances; F12); no new deletion or retention exception; no compatibility promise beyond the section
above; no privacy, residency, or legal policy. None of these forbids a later user decision.

## Risks

**Risk 1 — "Trusted corporate environment" is context, not a trust model.** A shared network does not prove a peer is
who it claims, that its users are, or that its content is unmodified. An approved answer must say how an instance
proves its identity, how trust is admitted and withdrawn, who rotates trust material (local secret rotation, ADR 0020
O9b, covers no peer), and that an unknown or revoked peer is refused fail-closed. Owner: F3, with F2, F4.

**Risk 2 — v1 surfaces assume local entities.** `01`'s account model, `03`'s actor vocabulary ("an authenticated
local identity on one instance"), `04`'s conversation stream, and `05`'s resource paths assume every entity is
local. A cross-instance DM would contradict `01`'s one-instance conversation (one per pair of local accounts,
ADR 0020 Q12a) and `04`'s per-conversation stream (I14, below); a remote server member or author would contradict
`01`'s and `03`'s actor definitions (I15, below). The later design needs a remote-entity representation that composes with FDN-2 and
amends those statements; nothing is changed now. Owner: F4, with `01` Q4b and F11; the local identity form is fixed
(ADR 0020 Q1a, Q2a to Q2c).

**Risk 3 — Remote membership and authorization are undefined.** Nothing says whether a remote account may be a
member, hold a position, be or count as an administrator under ADM-9, hold a private-channel grant, or author in
another instance's server, or which instance decides. Recovery (ADM-11) has no rule for remote or unreachable
administrators. No authority may be inferred from a peer's assertion without an approved trust rule. Owner: F5,
with F3, F4.

**Risk 4 — Live authentication and revocation across instances.** WS-8's 30-second revalidation is a local safety
net, not a cross-instance bound. Which credential a host accepts, how a home revocation reaches a host connection,
what bound applies, and fail-closed behaviour when the home instance is unreachable are all open; any answer keeps
AUTH-5, WS-3 to WS-6, and host-side delivery-time authorization. The local rules are settled and stay local
(ADR 0020 A22a to A22c, A23a, A25, A26, M5a to M5c): an expired session's socket closes within 30 seconds, and no
timing bound applies beyond the delivery check. Owner: F8.

**Risk 5 — Deletion, privacy, and backups across instances.** Which instance's deletion is authoritative, what the
other stores, who sees previous versions, which instance audits that access, and which ledger covers a restore
across the boundary are open. Any answer creates no retention exception, keeps the MSG-8 gate on both sides, and
says what happens when a peer is offline at deletion time. The local ledger, restore order, and backup rules are
settled (ADR 0020 M4a to M4i, Q16b to Q16g, O5a to O5f, O6a to O6j, as revised by ADR 0021's write order, anchoring,
and restore-required mode; MSG-13) and do not span instances. MSG-11 and AGT-20 copies are not a model for a peer's
copy (FDN-11). Owner: F9.

**Risk 6 — Delivery, ordering, and partitions.** No cross-instance guarantee, ordering, replay, duplicate, or
partition rule exists, and a peer may be unreachable, slow, or replayed. Any answer states what the client sees
when a guarantee is not met and whether sends are refused, queued, or accepted, and does not promote RT-2 or RT-3
into a federation guarantee. The local answers (per-server control and per-account streams, client-held cursors,
7-day event retention, overflow close with resync; ADR 0020 M1a to M3d) are not federation guarantees. Owner: F7.

**Risk 7 — Version skew between independently operated instances.** Departments upgrade on their own schedule. No
federation interface version, minimum version, or refusal rule exists; API-2's additive rule is local and does not
become a federation rule by analogy, nor does the local frontend/backend skew banner (ADR 0020 O8d / S1c); `/api/v1`
retirement is deferred (S1a). Owner: F11.

**Risk 8 — Operations, keys, and incident response.** No federation credential, peer inventory, cross-instance
audit trail, or incident rule exists, so a compromised peer or bad trust entry is undetectable. Any answer covers
key supply and rotation, what each instance records and who reads it, containment without a code change, and that
no federation secret is packaged, committed, logged, or returned; the local secret, rotation, and audit answers
(ADR 0020 O2c, O9a, O9b, A18a to A18e) do not cover peers. Owner: F10, F3.

**Risk 9 — Abuse, safety, and privacy expectations.** Cross-instance contact widens who can reach a user while v1
has no blocking (DM-1). Which administrators may see a federated conversation, how that is disclosed and audited,
whether a user may refuse a federated relationship, and whether a deployment may refuse a peer are open. Locally,
an instance administrator views a DM only by naming both accounts, each view audited, with a permanent notice
(ADR 0020 R6b, R6e). Owner: F6, F10, F3.

## Remaining cross-spec ambiguities

None remain for the first release. I9 (how an instance administrator finds a DM) is answered by ADR 0020 R6b: the
administrator names the two accounts, with no listing or search, each view audited (DM-2), as an HTTP read with no
live events (M5d); federation multiplies it (F6). Confirmed consistencies and resolved corrections are covered by
ADR 0016, ADR 0020, ADR 0021, and checks D1 to D11, D13, and D16. I1 to I13 and I16 to I25 were entries in the earlier
inventory, retired when the set was condensed; their numbers are not reused. Former I13 (whether an extension may
show or act on remote entities) is now `07` E8b, deferred under F12.

Two contradictions arise only if federation is built. They need no decision now and change no document; the
federation stages amend the named statements (Dev plan stage 4):

- **I14 — Local-only conversations.** A cross-instance DM contradicts `01`'s one conversation per pair of local
  accounts (DM-1; ADR 0020 Q12a) and `04`'s per-conversation stream, which assumes both participants are local.
  Owner: F6, F7.
- **I15 — Local-only actors.** A remote server member, author, or administrator contradicts `01`'s account model and
  `03`'s actor definition ("an authenticated local identity on one instance"), and ADM-9's count of member
  administrators. Owner: F4, F5.

## Open questions

### Needs the user

None. ADR 0020 answers every first-release question; this document's own questions are deferred below.

### Deferred until after the first release

ADR 0020 defers F1 to F12 (with `01` Q4b and `07` E8b) to the federation specification (ARCH-7). None blocks the
first release; each gates federation design only. F11 gates a released federation interface; F12 gates any claim of
shared infrastructure, extension, or SSO interaction.

- **F1 — Federation scope and sequencing.** Which capability comes first (discovery, cross-instance DMs, remote
  server membership, or a subset), delivered together or separately, what is dropped, and whether a two-department
  pilot is the first form?
- **F2 — Instance identity and discovery.** Is the federation identity the local one (an immutable operator-set DNS
  name, ADR 0020 Q1a) or something added beside it; is discovery manual configuration, an operator directory, or
  automated, does it reveal users, servers, or only instances, and what happens when it is unavailable?
- **F3 — Trust, governance, and ownership.** Who admits a peer, on what evidence and record; how is trust withdrawn
  and what happens to sessions, memberships, and content; how are federation keys issued, rotated, and revoked; who
  owns the effort and its security review (ARCH-7 recommends one department and a separate trust specification)?
  Must be answered before any protocol or discovery design is reviewed.
- **F4 — Cross-instance identity mapping.** How is a remote account represented and stored (shadow record, cached
  display, none), how are names disambiguated, how is it linked to an authentication method (credentials sit in their
  own table, ADR 0020 A12; SSO linking deferred, A24), and how is an unreachable home instance shown? Must preserve
  FDN-2 and `01` Q4b's openness.
- **F5 — Remote membership and authorization.** May a remote account be a member, hold a position, be appointed
  administrator, satisfy ADM-9, hold a private-channel grant, author, leave, and be removed; which instance decides
  each; how do ADM-11 recovery and SRV-8 grant clearing work across the boundary?
- **F6 — Cross-instance direct messages.** Is a cross-instance conversation 1:1 as in DM-1; which instance holds
  it; does the local one-per-pair rule (ADR 0020 Q12a) span instances; how do self-messaging and private read state
  (Q12b, Q12c) carry over; which instance's administrators may view contents and previous versions, and how is the
  local name-both-accounts view (R6b) extended; does no-blocking survive? Requires amending `01`, `04`, `05` (I14).
- **F7 — Delivery, ordering, replay, and partitions.** What guarantee and ordering (per conversation, per instance,
  none) does a cross-instance message have; how are duplicates and replay handled; do cursors span instances; is a
  send during a partition refused, queued, or accepted for later delivery?
- **F8 — Cross-instance authentication and live revocation.** Does the host accept the home session, a short-lived
  assertion, or a host-issued session; how is it bound; how do the handshake origin and no-URL rules apply; how
  does a home revocation reach a host connection, with what bound or none; what happens when home is unreachable?
- **F9 — Deletion, retention, backup, and restore across instances.** Where is federated content stored; whose
  deletion is authoritative and how does the other learn of it; is a peer's copy a backup, replica, cache, or a new
  category needing a decision; how does each side run the MSG-8 steps; what happens when a peer is offline?
- **F10 — Audit, privacy, abuse, and incident response.** Which cross-instance actions are audited, by which
  instance, with what fields and retention; which administrators see federated content; how is peer abuse handled;
  can a deployment refuse a peer; how is a peer compromise contained? Extends AUD-1 to AUD-4, never weakens them.
- **F11 — Versioning and upgrade order.** Is a federation interface versioned; how does a peer declare version and
  capabilities; what happens when peers differ (refusal, degraded, defined subset); is a minimum enforced; is any of
  `05` S1 (S1a deferred) or S4 (delegated) reused?
- **F12 — Boundary with scaling, extensions, SSO, and operations.** Do federation and scaling ever share
  infrastructure; may a frontend extension consume remote entities (`07` E8b, deferred; locally extensions request
  only through the host request service, ADR 0020 E8a); are SSO and federation identity ever linked, and how does that
  avoid the username-match shortcut AUTH-15 forbids; which operational duties (keys, peer inventory, monitoring,
  backup) belong to each department?

### Delegated to the implementer (DOC-2)

None. DOC-2 delegates no federation mechanism.

### Delegated by ADR 0017

None.

Answered by ADR 0016: none. Answered by ADR 0020: none of F1 to F12 (deferred above); I9 is answered by R6b.

## Testing

No application code exists. Documentation checks run now; conditional cases apply to a future implementation. A
future test is hermetic: two isolated local instances in one harness, each with its own isolated database, a
test-controlled transport stub, no DNS, no real peer, no external network, and an injected clock. No test presents
an unapproved federation mechanism as settled.

### Documentation checks (read-only over `docs/` and `AGENTS.md`; no network or build)

**Procedure.** A reviewer runs each check from the repository root after any specification or ADR change (Dev plan
stage 1). Each check names a search; the reviewer runs it with `grep -rniE '<pattern>' docs AGENTS.md` (or the
listed files), reads every hit in context, and classifies it against the check's rule. A check passes when no hit
breaks the rule; a failing hit is recorded with file and line and corrected under DOC-3 (documentation follows the
accepted record). Searches are case-insensitive; superseded ADRs `0001` to `0015` are read only for the "claims
decided" part of a rule.

1. **D1** — Every "federat" occurrence in a specification or ADR is a deferral, out-of-scope entry, dependency
   note, or this document's boundary; none approves a protocol, discovery, identity mapping, trust model, or
   transport. Search: `federat`.
2. **D2** — Every description of the event log keeps it internal to one deployment (ARCH-7; `04`, `05`, `06`).
   Search: `event log|event row|event_log` in `04`, `05`, `06`, `09`.
3. **D3** — `01`, `04`, `05` keep DMs between local accounts on one instance (one conversation per pair, self-
   messaging allowed; ADR 0020 Q12a, Q12b) with no cross-instance delivery. Search: `direct message|conversation|DM-`.
4. **D4** — `02`, `03`, `05` refuse a session or authority from another instance; no document grants an exception.
   Search: `another instance|other instance|instance boundary|cross-instance`.
5. **D5** — No specification introduces a federation, peer, discovery, or trust configuration key. Search:
   `peer|discovery|trust` in each spec's Configuration section; any hit naming a key fails.
6. **D6** — `01` to `07` and `09` each list federation or area 8 as out of scope or as a dependency. Search:
   `federat|area 8|08-` in each file's Scope, Out of scope, or dependency section; a file with no such hit fails.
7. **D7** — `04`'s event envelope (the "Event envelope" section, first P2) and `05` P26 keep events
   instance-qualified and body-free (RT-4). Search: `body-free|no message body|instance-qualified` in those
   sections.
8. **D8** — `docs/README.md` lists area 8 as proposed with this filename, names ADR 0016 as the current record of
   decisions, and names the correct next ADR number (one above the highest file in `docs/adr/`; `0022` at this
   writing); `AGENTS.md` records this document; no ADR claims federation is decided. Search: `08-federation`,
   `next ADR`, and `ls docs/adr`.
9. **D9** — ADR 0016 and `06` keep federation and horizontal scaling separate; neither justifies the other. Search:
   `scal`.
10. **D10** — `05` P3, `07` T21, and `09` keep identifiers opaque; no client or extension rule parses an instance
    from an identifier. Search: `opaque|parse`.
11. **D11** — No specification, and no line here, lists an ADR 0016, ADR 0020, or ADR 0021 decision as undecided,
    presents an item left open or deferred by them as settled or designed, or treats a DOC-2 delegated choice as a
    user question. Search: `undecided|open|needs the user|deferred` in each spec's Open questions section, compared
    with the ADR 0016 ID list. (D12, D14, and D15 were the per-ADR variants of this check for ADR 0012/0013, 0014,
    and 0015 and are folded into D11.)
12. **D13** — All nine specifications, `01` to `09`, carry `status: proposed`; none claims review completion or
    implementation approval; an open question is shown as answered only where an accepted record (ADR 0016, ADR
    0020, ADR 0021) answers it. Search: `^status:` and `approved|review complete|active`.
13. **D16** — No specification describes an agent, model provider, or service-tool destination as a federation
    channel or peer, and `09` keeps agent identifiers instance-qualified (FDN-20; AGT-9, AGT-20). Search:
    `agent.*(instance|federat|peer)|provider|service destination` in `08` and `09`.

### Conditional acceptance cases

**Owner and stage.** A case marked *determinable now* is implemented in the owning specification's test suite,
named in its "Owner" note, and runs in the dev-plan stage of that specification that builds the behaviour; this
document adds no implementation stage. The two-instance harness (two isolated PostgreSQL databases, two backends in
one test process, injected clock, no network) is built in the first stage that needs it, `02` T14's. A *blocked*
case has no owner until the named F question is answered.

1. **T1** — Given the v1 OpenAPI artifact and the WebSocket frame types in whatever form `05` S4 and S5 record them
   (a generated frame schema if S4d chooses one, otherwise the backend's frame type definitions), when inspected,
   then no operation or frame addresses another instance, names a peer, or consumes a remote log. *Determinable
   once `05`'s contract stage exists* (FDN-12). Owner: `05`, beside its CI drift check.
2. **T2** — Given two isolated instances each holding local identifier 7, when a reference qualified with the other
   instance is resolved, then it does not resolve locally. *Determinable now* (FDN-2). Owner: `01` T11.
3. **T3** — Given two isolated instances with their own databases and dispatchers, when one commits a message event
   and the other's dispatcher runs, then the second receives nothing and no code path reads the first's log.
   *Determinable now* (FDN-8). Owner: `04` T2 to T4.
4. **T4** — Given a valid session cookie and an instance-administrator authority from A, when either is presented to
   B, then B returns `SessionRequired` (category `unauthenticated`) for the session and, for a request under a valid
   B session that relies on A's authority, the refusal an ordinary B account gets under R6h (`Forbidden` for an
   action it can see, such as server creation; `NotFound` for a resource it cannot see), with no state change on
   either instance. *Determinable now* (FDN-4, FDN-5). Owner: `02` T14, `03` T32, `05` T7.
5. **T5** — Given an instance administrator on A who holds an ordinary account on B, and a server on B where that
   account is not a member, when it attempts a server action there, then B returns `NotFound` (R6h) with no state
   change. *Determinable now* (FDN-6). Owner: `03` T32.
6. **T6** — Given accounts on A and B, when they start and use a conversation, then the agreed participant, owner,
   authorization, deletion, and admin-visibility rules hold. *Blocked by F4, F5, F6, F7, F8, F9.*
7. **T7** — Given an account on A and a server on B, when the account accepts a B invitation and exchanges channel
   messages, then the agreed remote membership, authorship, role, and invariant rules hold. *Blocked by F3, F4,
   F5, F8, F9.*
8. **T8** — Given F2's discovery answer, when a local user finds a remote account, then only what F2 approves is
   revealed and no membership, authority, or content access is created. *Blocked by F2, F3, F4.*
9. **T9** — Given a peer outside the trust set or with withdrawn trust, when it attempts an exchange, then it is
   refused fail-closed with no state change. *Blocked by F3.*
10. **T10** — Given a user whose home session is revoked while connected to a host, when the agreed interval
    passes, then the host stops honouring the connection as F8 settles, or the agreement states no bound is
    promised. *Blocked by F8*; the local rules are WS-8 and ADR 0020 A23a, M5b.
11. **T11** — Given a message deleted on its authoritative instance after a peer backup, when the peer restores and
    exposes data, then the deleted content is not exposed before the approved reapply, the MSG-8 steps complete,
    and the test states which ledger spans the instances. *Blocked by F9*; the local restore is ADR 0020 M4b to M4d
    as revised by ADR 0021.
12. **T12** — Given two instances on versions F11 deems incompatible, when they attempt an exchange, then the
    result is F11's refusal or defined subset, never a silent partial success. *Blocked by F11.*
13. **T13** — Given a server with one usable member administrator, a member instance administrator, and a
    non-member instance administrator, when each attempts an ADM-4 power, then the member instance administrator
    succeeds as a server administrator, and the non-member is refused with `NotFound` (R6h), gains no content
    access, and its recovery attempt is refused because a usable member administrator exists (ADM-15).
    *Determinable now* (ADM-6, ADM-11, ADM-15; ADR 0020 R1a, R6h). Owner: `03` T42, T44.
14. **T14** — Given a connection receiving a server channel's events and an unrelated DM, when the account loses
    access to the server resource, then that resource's later events are not delivered, the connection stays open,
    the DM stream continues, and delivered content is not retracted. *Determinable now* (RT-5, RT-6; `04`
    "Authorization boundary"). Owner: `04` T14.
15. **T15** — Given a federated conversation or previous version served by a host, when an authorized administrator
    views it, then the instance F10 designates writes a durable, content-free record with actor, resource, action,
    and time, written with the action (AUD-1 to AUD-4), and the test states which instance holds it. *Blocked by
    F9, F10.*
16. **T16** — Given a connection authenticated by a session, when that session is revoked, ended, or revoked by a
    known-password change elsewhere, then every WebSocket it authenticates closes without waiting for
    revalidation; given a second connection that loses only a server resource, then only that resource's delivery
    stops and the connection and other streams continue. *Determinable now* (WS-8, WS-9, AUTH-11). Owner: `04`
    T15, `03` T57.
17. **T17** — Given a server with members whose only member administrator is deactivated or restore-locked, and a
    non-member instance administrator, when it runs recovery picking a current member, then that member holds
    Administrator, the actor gains no membership, content access, or server-administrator status, the recovery is
    audited, and with an injected concurrent operator reactivation of that administrator committed first, recovery is
    refused by the in-transaction re-check (ADM-11, ADM-14, ADM-15; ADR 0020 R2c). *Determinable now* (isolated
    PostgreSQL). Owner: `03` T44.
18. **T18** — Given a server with no members, when a non-member instance administrator runs recovery, then it may
    make itself the server's member and Administrator, that is audited, and it is the only fixture in which
    recovery confers membership (ADM-14). *Determinable now*. Owner: `03` T44, `01` T62.
19. **T19** — Given an instance with an external agent whose provider and service destinations are test stubs, and a
    second isolated instance, when the agent runs, then the only outbound calls go to the configured stubs, no
    request reaches the second instance, the run record names only local entities with instance-qualified
    identifiers, and nothing about the run is sent to the second instance. *Determinable now* (FDN-20; AGT-7, AGT-9, AGT-17, AGT-20). Owner: `09`.
20. **T20** — Given an instance whose ledger has recorded a channel deletion, an account deletion, an operator
    deactivation, an instance-administrator revoke, and an agent's removal from a channel after a backup, when a second isolated instance is present
    in the harness and the first restores, then reapply covers every MSG-13 entry, no ledger entry or anchor is
    read from or written to the second instance's store, and the second instance's state is unchanged (FDN-11;
    MSG-13; ADR 0021 anchoring). *Determinable now* (isolated PostgreSQL, write-once ledger adapter). Owner: `06`.

## Acceptance criteria

- [ ] Every constraint FDN-1 to FDN-20 cites the ADR 0016 IDs it depends on and adds no policy.
- [ ] Intended capabilities and non-goals are stated; no protocol, transport, discovery, identity mapping, trust
  model, schema, API, event, or configuration key is designed.
- [ ] The event log is stated not to be a federation transport, and federation not to be horizontal scaling.
- [ ] Risks 1 to 9 and F1 to F12 record the federation uncertainties without resolving them or presenting a
  default as approved.
- [ ] The compatibility section promises only instance-aware identity, opacity, and instance-bound authority.
- [ ] The ambiguity section holds only findings that need a user decision (none after ADR 0020 R6b).
- [ ] Checks D1 to D11, D13, and D16 are runnable read-only by the stated procedure; T1 to T20 are marked
  determinable (with an owner) or blocked by a named F
  question; every future test is hermetic.
- [ ] No application code, dependency, configuration key, migration, or ADR is added.

## Configuration

None. No federation setting is approved, and naming a key would freeze an undecided choice. Federation peers,
discovery, or trust material (F2, F3, F10), the federation interface version (F11), and federation credentials or
keys (F3, F10) have no key and no default other than "no federation". Any future key is named, valued,
defaulted, and checked against existing keys in the change that answers the relevant F question; the configuration
surface's format belongs to `06`, and secrets come only from mounted files or environment variables (ADR 0020 O2c,
O9a).

## Errors

None. No federation behaviour exists. A future federation refusal is named by the change that approves it, does not
reuse an existing domain identifier, uses `05`'s transport (S2, delegated), and discloses no more than ADR 0020 R6h
allows (`NotFound` where the caller cannot see the resource).

## Additional dependencies

None. No protocol, discovery, cryptography, or transport library is selected; future federation work pins its own.

## Dev plan

Documentation work only; stages are sequential and provisional, and no stage authorizes code. This document cannot
become `active` until F1 to F12, deferred by ADR 0020, are answered.

1. **Freeze the boundary.** Keep FDN-1 to FDN-20, the non-goals, and the ambiguity section current; re-run D1 to D11,
   D13, and D16 after any specification change.
2. **Resolve scope, discovery, and the scaling boundary (F1, F2, F12)** as new ADRs (`0022` or later, per
   `docs/README.md`), each written only after the user approves the decision, naming the ADR 0016 IDs it adds or
   changes, and updating ADR 0016 and `AGENTS.md` in the same change.
3. **Resolve trust, ownership, and identity mapping (F3, F4).** Following ARCH-7's recommendation, produce the
   separate security and trust specification before any protocol design; it must meet Risk 1.
4. **Resolve remote membership, authorization, DMs, and delivery (F5 to F8)** as ADRs, then amend `01` to `05`
   where they assume a local actor, session, or conversation (I14, I15). Amended documents keep their status until
   the stage completes.
5. **Resolve deletion, audit, and incident response (F9, F10)** as ADRs, reconciled with the local answers in ADR 0020
   (M4a to M4i, O5 to O7, O9, A18) and ADR 0021 (ledger scope MSG-13, write order, anchoring, restore-required
   mode); no new retention exception, the ledger exception is not extended to a peer, and MSG-11 and AGT-20 are not
   precedents for a peer's copy (FDN-11).
6. **Write the federation design and its versioning rule (F11)** as a separate specification covering only what
   stages 2 to 5 approved, with its own compatibility promise, testing, and acceptance criteria.
7. **Final acceptance pass.** Re-run the documentation checks, confirm no other document was silently amended and
   no federation mechanism is presented as approved. Only the user's separate request starts code.
