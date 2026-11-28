# 0010 Instance-administrator membership, the deletion ledger exception, and delivery-time authorization

- **Status:** superseded by 0016 (accepted 2026-11-27; kept for rationale)
- **Supersedes:** none

## Context

Three questions had been left open across the earlier records, and the user approved an answer to each:

1. **Instance-administrator authority on servers.** ADR 0008 fixed that an instance administrator counts as a
   server administrator on every server, automatically, and recorded the conflicts that followed rather than
   resolving them: whether counting requires a current membership; what a non-member instance administrator may
   see and do; and how such an account counts toward the zero-administrator invariant. ADR 0009 then guaranteed
   that an instance administrator can always recover a server with no administrators, including a server they do
   not belong to, and left the effect of recovery on server content open. `03-roles-and-permissions.md` records
   the question as R1 and R6, and `01-product-domain.md` as Q6.
2. **Where the deletion ledger may live.** ADR 0002 requires that restored data reapply deletions before
   exposure. ADR 0001 fixed that PostgreSQL holds all durable state and that any state kept elsewhere must be
   reconstructible from PostgreSQL. `04-messaging-and-realtime.md` M4 and `06-packaging-deployment-and-operations.md`
   O6 left the ledger's design, storage, and restore gate open.
3. **When a live connection's authorization is checked.** `04` P12a proposes that delivery consults current
   authorization and that a subscription check alone is insufficient; `03` R5 and `04` M5 leave the checkpoints,
   the timing, and whether a lost permission filters delivery or closes the connection open.

This record fixes only those three answers. It is not a specification. It authorizes no implementation; the full
specification set must be completed and reviewed first. The specifications are not edited in this change:
`01-product-domain.md` (Q6, Q16), `03-roles-and-permissions.md` (R1, R5, R6), `04-messaging-and-realtime.md`
(M4, M5), `05-api-surface-and-generated-types.md` (the recovery and subscription operations), and
`06-packaging-deployment-and-operations.md` (O6) will be narrowed against this record, and the coherence inventory
in `08-federation-boundaries-and-coherence.md` re-checked, in a later, separately approved specification pass.

### Relationship to ADR 0001, ADR 0002, ADR 0008, and ADR 0009

All four remain accepted and none is superseded. Two of these answers only narrow items the earlier records left
open. The ledger answer also changes one clause of ADR 0001's source-of-truth decision. That change is stated in
full under "The deletion ledger is the one approved durable store outside PostgreSQL", and this record is the
authority for it. ADR 0001 keeps its status and wording; nothing else in its decision changes, and no other
external durable store is approved.

| Earlier record decided or left open | This record decides | Still open |
| --- | --- | --- |
| An instance administrator counts as a server administrator on every server, automatically (ADR 0008; Q6; R1) | Counting requires a current membership: an instance administrator who is a member of a server is a server administrator there with every confirmed administrator power, and a non-member instance administrator is not | Whether the status is represented by the Administrator position or by separate authority evaluated beside the ladder; whether an instance administrator holds further permissions on top of the confirmed powers |
| Whether a non-member instance administrator counts toward the zero-administrator invariant (ADR 0008; ADR 0009; R1, R6) | It does not. Every server must retain at least one administrator who is a current member, and a non-member never satisfies that requirement | When and how the invariant is checked, concurrency, and how administrator counting is computed under any representation |
| An instance administrator can always restore an administrator to a server with none, including a server they do not belong to (ADR 0009; R2) | The guarantee is unchanged, and exercising it does not grant access to server content | The recovery mechanism and interface, what it leaves behind in the server, whether it creates a membership, and whether it is audited |
| Whether recovery or instance-administrator status gives access to server content the account would not otherwise see (ADR 0008; ADR 0009; Q6; R6) | A member instance administrator reaches server content through membership and administrator status; a non-member instance administrator gains no server content access by virtue of instance-administrator authority | Whether a recovery operation shows the acting account anything about the server; whether a restored administrator must be a member |
| PostgreSQL holds all durable state, and any state kept elsewhere must be reconstructible from PostgreSQL (ADR 0001) | One exception, for the deletion ledger only: it is durable state kept outside the database being restored and is deliberately not reconstructible from it | The ledger's storage technology and location, contents, and retention enforcement |
| Restored data must reapply deletions before exposure (ADR 0002; Q16; `04` M4; `06` O6) | The ledger, not the restored database, is the authority for deletions that happened after a backup was taken; it must survive at least as long as any backup that could contain deleted content; a restore fails closed until it is reapplied | Reapply order, races, verification evidence, quarantine mechanics, who authorizes a restore, and whether it is audited |
| Subscription and delivery both consult current authorization (proposed; `04` P12a); checkpoints, timing, close-versus-filter, and retraction open (R5, M5) | Every delivered event is authorized against current state immediately before delivery; a lost access stops that resource's delivery, keeps the connection open, and leaves unrelated direct messages unaffected | Any bound beyond the delivery check, invalidation or cache-eviction mechanism, reconnect behaviour, refusal reporting, retraction of delivered content, and live DM events for instance administrators |

Everything else ADR 0001, ADR 0002, ADR 0008, and ADR 0009 left open is untouched and stays open exactly as they
recorded it, including private-channel grant clearing, removal followed by rejoin, both roles' remaining
permissions, appointment and demotion, channel naming and visibility, edit and delete authority beyond the
confirmed rules, Markdown rules, direct-message reuse, self-messaging and read state, account lifecycle, API
shapes, configuration keys, packaging, and federation.

## Decision

### Instance-administrator authority on a server follows membership

- An account that holds instance-administrator authority and is a current member of a server is a server
  administrator there. It holds the confirmed server-administrator powers in that server: appointing server
  administrators, removing members, seeing any private channel and managing its members, viewing previous
  versions of server messages, and deleting another member's server messages (ADR 0002; ADR 0007; ADR 0008).
  Membership is what carries those powers, and the account needs no per-server appointment.
- A non-member instance administrator is not a server administrator on that server. Instance-administrator
  authority by itself grants no access to the server's channels, messages, history, membership, or channel
  grants, and no confirmed administrator power applies there.
- This narrows ADR 0008's "on every server, automatically": counting is automatic for an instance administrator
  who is a member, and stops where membership stops. The source of the status is still instance-administrator
  authority rather than a per-server appointment; membership is a condition on it, not a replacement for it.
- It also resolves the three conflicts ADR 0008 recorded without deciding. Administrator status continues to
  entail the confirmed administrator powers, because a member instance administrator has both and a non-member
  has neither; the invariant binds on member administrators, so it is not defeated by an account that cannot act
  in the server; and members are removed only by administrators who are in the server.

### Every server must retain at least one administrator who is a member

- A server must never exist without at least one server administrator who is a current member of it. Leaving,
  removal from the server, role removal, demotion, loss of the Administrator position, or any other operation
  that would leave no member administrator is refused until another member administrator is appointed.
- An administrator who is not a member does not satisfy the requirement, and no server may rely on instance
  administrators elsewhere in the instance to remain administrable. ADR 0002's "zero administrators" now means
  zero administrators who are current members: this makes the membership condition explicit and narrows the
  invariant, and it does not relax it.
- The creator still satisfies it at creation: the creator is a member and holds Administrator (ADR 0002;
  ADR 0008).
- The refusal rule and the recovery guarantee stand together. Recovery (ADR 0009) repairs a server found with no
  member administrator; it does not make such a state acceptable and does not permit an operation that would
  create it.
- Whether an account losing instance-administrator authority while it is the server's only member administrator
  is refused under this rule is open, because how instance-administrator authority is obtained or lost is open
  (ADR 0002; ADR 0008).

### A non-member instance administrator keeps recovery and nothing else

- ADR 0009's guarantee is unchanged: whenever a server has no server administrator, an instance administrator
  can restore at least one from inside the product, without an existing server administrator and without a
  per-server appointment. That includes a server the acting instance administrator does not belong to.
- Exercising recovery does not by itself give the acting account access to the server's content, and does not by
  itself make the account a member or a server administrator there. What the recovered server looks like
  afterwards — which account holds the restored authority and whether the acting account gains a membership —
  is open.
- Because recovery must be possible for a non-member, the recovery capability belongs to
  instance-administrator authority rather than to server-administrator status. That separation is why a
  non-member can repair a server without being able to read it.

### The deletion ledger is the one approved durable store outside PostgreSQL

- The confirmed requirement is that restored data reapply deletions before exposure (ADR 0002). A backup taken
  before a deletion reinstates content that has since been deleted. The restored database cannot supply the
  missing fact, because the deletion happened after the backup and the restored copy predates it. A restore that
  consults only the restored database therefore cannot meet the requirement it is meant to satisfy.
- The deletion ledger — the durable record that lets a restore identify messages deleted after a backup was taken
  (`04` "Terms") — is approved to live in a protected store outside the database being restored. It must be
  durable, protected from the restore operation, and must survive at least as long as any backup that could
  contain content deleted after that backup was taken. Whether that protected store is a separate record or a
  protected copy exported from a database-resident record is a storage choice for the specification; what this
  record requires is that the information a restore needs survives independently of the database being restored.
- **Effect on ADR 0001, in full.** ADR 0001 fixed that PostgreSQL holds all durable state and that any state kept
  elsewhere must be reconstructible from PostgreSQL. This record approves exactly one exception: the deletion
  ledger is durable state kept outside the database being restored, and it is deliberately not reconstructible
  from it. The direction is reversed — the ledger corrects the restored data rather than being rebuilt from it.
  Every other part of ADR 0001's rule stands: accounts, servers, channels, messages, roles, and the event log
  remain PostgreSQL's durable state, and this record approves no other external durable store. A PostgreSQL
  backup is a copy of that state, not a second store under this exception.
- **The exception's scope.** It covers the deletion ledger and the retention relationship stated above. It does
  not license replicas, caches, extension data, event-log archives, or any other state to live outside the
  database, and it does not change the rule that state elsewhere must be reconstructible from PostgreSQL for
  anything but the ledger.
- **Fail closed.** A restore must not expose restorable data to service users until the ledger has been
  reapplied to the restored data and that reapply has completed. If the ledger is unavailable, incomplete, or
  cannot be verified, the restore stops short of exposure. `06` proposes `DeletionLedgerUnavailable` for that
  case; the identifier remains area 6's to name.
- **Retention relationship, not a schedule.** "At least as long as any backup that could contain deleted
  content" fixes the relationship between the ledger and the backups. How the required period is derived, whether
  the operator configures it, and what enforces expiry are open, as are the backup type, schedule, and period
  (ADR 0002; `01` Q16; `06` O5, O6).

### Each real-time event is authorized before it is delivered

- Authorization for a real-time event is checked against current state immediately before that event is
  delivered to a connection. An event the account is not entitled to receive at that moment is not sent.
- A subscription check, if a specification keeps one, is not sufficient on its own. Subscription-time filtering
  may exist, but it cannot be the only gate, because access can change while the connection is open.
- When access to a resource is removed — membership removal, loss of a role or administrator status,
  private-channel access revocation — delivery stops for that resource's events. The connection stays open, and
  delivery continues for every resource whose authorization is unaffected.
- A server-scoped access removal must not stop direct-message delivery. Direct messages are unaffected by server
  membership changes (ADR 0002), and one stream losing authorization does not close the connection that carries
  the others.
- This record fixes where the decision is made — at delivery, per event, against current state — and not how
  quickly anything else notices. It does not fix a propagation interval, a push-based invalidation step, a
  cache-eviction rule, or a bound within which other state must catch up, and it must not be described as
  providing one. Session validity keeps its own bound from ADR 0003; this record concerns authorization changes,
  not session expiry or revocation.
- Already-delivered content is not retracted by this record.
- Send authorization is unchanged: a sender who cannot see the resource is refused, and no message or event is
  written (`04` P12b).

## Options considered

### Instance administrators: count every one with full powers, count with powers withheld, or count members

Counting every instance administrator as a server administrator with the confirmed powers, including on servers
they do not belong to, gives every instance administrator read and management access to every server's channels,
private channels, and history. ADR 0009 considered and rejected that shape, and the approved direction is
narrower. Counting non-members but withholding the powers would break the rule that administrator status entails
the confirmed administrator powers (`03` "Administrator status entails the confirmed powers"), and would leave
the invariant satisfied by an account that can read nothing and manage nothing in the server — the conflict
ADR 0008 recorded. Membership-scoped counting was chosen: the powers follow the membership that already justifies
seeing a server, the non-member case keeps only the recovery guarantee, and the invariant counts administrators
who can actually act.

### The invariant: count any administrator, or require a member administrator

Allowing a non-member instance administrator to satisfy the invariant would mean removing the last member
administrator could succeed, leaving a server whose only administrators cannot see it and whose members have no
administrator inside it. The refusal rule would stop binding exactly where it protects the server. Requiring at
least one member administrator was chosen; it states the invariant in terms of administrators who are in the
server, which is what ADR 0002's removal and departure rules were written to protect.

### The ledger: inside the restored database, rebuilt from the restored event log, or outside the restore

A ledger stored only in the database is restored together with the data it is supposed to correct, so it carries
no record of deletions made after the backup; it is the restored database's own memory, which is the thing that
is wrong. Rebuilding the deletions from an event log restored with the same backup has the same defect unless
the log is also kept outside the restore, and whether the log carries deletion records at all is still M4's
question and not approved here. Keeping the ledger in a protected store outside the database being restored, and
refusing exposure until it is reapplied, was chosen. The cost is one more durable store to operate and protect,
and a second retention obligation that must be reasoned about alongside backup retention.

### Live authorization: subscription only, delivery plus filtering, or closing the connection

Checking only at subscription lets an account whose access was revoked keep receiving events until it
reconnects; a revocation would then be advisory. Closing the connection whenever any access is lost satisfies
the server-scoped case but stops direct messages, which ADR 0002 keeps independent of server membership.
Checking each event at delivery and stopping only the affected resource's delivery was chosen. The cost is an
authorization decision per delivered event, and a client that must be told which stream stopped.

## Consequences

Easier:

- The administrator check has one rule: instance-administrator authority plus current membership. The
  membership, content-access, and invariant-counting conflicts ADR 0008 recorded no longer have to be carried as
  unresolved contradictions.
- Removing the last member administrator is plainly refused, so a server cannot be left administrable only from
  outside itself.
- A restore has a defined authority to reapply deletions against, so the deletion guarantee can be specified
  instead of being blocked on where the ledger lives.
- A delivered event no longer depends on the subscription decision that preceded it, so a revocation cannot be
  outrun by an event already queued for that resource.

Harder:

- One more durable store must be run, protected, and kept for at least as long as the backups it guards; how that
  retention is implemented is still open. Its unavailability now stops a restore rather than degrading it.
- ADR 0001's source-of-truth rule now has an exception that every later specification must apply narrowly;
  reviewers must reject any other external store offered under the same justification.
- Per-event authorization adds a decision on the delivery path, and the dispatcher must be able to tell "this
  resource is no longer authorized" from "this connection is finished", so that it filters rather than closes.
- Membership becomes load-bearing for administrator status, so membership changes and administrator checks must
  be evaluated against the same current state.

Adopted improvements, approved with this decision:

- An instance administrator who is a member of a server holds the confirmed server-administrator powers there;
  a non-member instance administrator does not, and gains no server content access.
- Every server must retain at least one administrator who is a current member.
- A non-member instance administrator keeps ADR 0009's recovery guarantee without gaining server content access.
- The deletion ledger may live in a protected store outside the database being restored, must outlive any backup
  that could contain deleted content, and gates exposure: a restore fails closed until the ledger is reapplied.
- Every real-time event is authorized against current state before delivery; a lost access stops that
  resource's delivery while the connection and unrelated direct messages continue.

Prerequisites before implementing the affected areas:

- The representation of instance-administrator server status, the recovery mechanism, and when and how the
  invariant is checked (R1, R2, R6) must be specified before the administrator check, the invariant, and recovery
  are implemented.
- The ledger's contents, storage, reapply procedure, verification, and exposure gate (M4; O6) must be specified
  before any restore procedure is described as satisfying the deletion requirement, and before deletion is
  implemented.
- How the delivery-time check is implemented, the client's notification that a stream stopped, and reconnect
  behaviour (R5; M5) must be specified before live delivery is implemented.

Deferred:

- Nothing new is deferred. Retraction of delivered content, invalidation mechanisms, event retention, replay
  windows, audit storage, extension points, and federation identity mapping remain deferred exactly as ADR 0001,
  ADR 0003, ADR 0008, ADR 0009, `03-roles-and-permissions.md`, `04-messaging-and-realtime.md`, and
  `06-packaging-deployment-and-operations.md` record them.

Not decided by this record; do not infer them from it:

- Whether instance-administrator server status is represented by assigning the Administrator position or by
  separate authority evaluated beside the ladder, and whether a member instance administrator must also hold
  the position.
- Whether instance administrators hold further permissions on top of the confirmed administrator powers, and
  every remaining Member and Administrator permission.
- The recovery mechanism and interface, which account receives the restored authority, what recovery leaves
  behind in the server, whether it creates a membership, and whether a recovery action is audited.
- Whether losing instance-administrator authority while it is the only member administrator is refused under
  the invariant.
- When and how the invariant is checked, how concurrent operations are handled, and how administrator counting
  is computed.
- The ledger's storage technology and location, its contents, and how its retention is enforced.
- The reapply order against concurrent writes, how a deletion and a later re-creation or a race with an edit are
  resolved, and what evidence shows the reapply completed.
- How a restore is quarantined and gated, who may authorize a restore, and whether a restore is audited.
- Whether event-log rows and event-log backups are in scope for deletion, and whether an event carries a message
  body.
- Replicas, client caches, purge timing, and independently saved recipient copies.
- Any propagation interval, invalidation mechanism, or timing bound for a live authorization change, and whether
  already-delivered content is retracted.
- Reconnect re-evaluation, how a refusal is reported to the client, and whether an instance administrator
  receives live direct-message events.
- Everything else ADR 0001, ADR 0002, ADR 0008, ADR 0009, and the specifications already listed as open and this
  record does not name.
