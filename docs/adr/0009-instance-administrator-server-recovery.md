# 0009 Instance administrators can always recover a server with no administrators

- **Status:** superseded by 0016 (accepted 2026-11-27; kept for rationale)
- **Supersedes:** none

## Context

ADR 0002 made the zero-administrator invariant a confirmed requirement: a server must never exist with zero
administrators, and leaving, removal from the server, role removal, or demotion that would leave zero is refused
until another administrator is appointed. ADR 0007 kept the invariant satisfiable from a server's first instant
by making the highest position on every ladder a server administrator. ADR 0008 then made an instance
administrator count as a server administrator on every server automatically, and recorded a conflict it did not
resolve: if a non-member instance administrator counts toward the invariant, every server has an administrator
regardless of its member roster and the refusal rule may never bind; if only instance administrators who are
members count, the invariant behaves as before. ADR 0008 left that choice, and the content-access and
representation questions beside it, open.

The invariant is a rule about operations. It refuses a change that would leave zero administrators, but it
cannot by itself deal with a server that is already in that state — after a defect, a data restore, a
migration, an interrupted operation, or any other state created outside the normal path. Such a server has no
account that may appoint an administrator, because the confirmed administrator powers belong to server
administrators. Without a defined capability, the only repair is direct database access or another out-of-band
intervention, which runs outside the product's authorization, validation, and audit.

The user approved that instance administrators must always be able to correct a server that has no
administrators, and asked for that guarantee to be recorded at this level rather than settled through further
edge cases. This record fixes the guarantee and its relationship to the invariant. It is not a specification:
the mechanism, the conditions on the recovering account, and the effect of recovery on server content are left
open below.

The specifications are not edited in this change: `01-product-domain.md` (Q6) and
`03-roles-and-permissions.md` (R1, R2, R6) will be narrowed against this record, including their
instance-administrator and invariant wording, in a later, separately approved specification pass. This record
authorizes no implementation; the full specification set must be completed and reviewed first.

### Relationship to ADR 0002, ADR 0007, and ADR 0008

All three remain accepted and none is superseded. ADR 0002's invariant is unchanged, ADR 0007's highest-position
mapping is unchanged, and ADR 0008's two-position ladder, automatic counting of instance administrators, and
private-channel grant clearing are unchanged. This record adds a capability none of them decided; where it
touches something they left open, it says so and leaves that item open.

| Earlier record decided or left open | This record decides | Still open |
| --- | --- | --- |
| The zero-administrator invariant refuses any operation that would leave zero (ADR 0002) | The refusal rule is unchanged, and recovery does not relax it; recovery is defence in depth for a state that exists despite it | Everything ADR 0002 left open about when the invariant is checked, concurrency, and administrator counting |
| An instance administrator counts as a server administrator on every server, automatically (ADR 0008; Q6) | An instance administrator can always restore at least one server administrator to a server that has none, without an existing server administrator or a per-server appointment | How the recovery operation works in a server the actor does not belong to; whether it gives access to server content; how the restored authority is represented |
| Whether a non-member instance administrator counts toward the zero-administrator invariant (ADR 0008; Q6; R1, R6) | Nothing. The guarantee holds whichever way that is decided and does not choose between them | Whether counting requires membership; whether a non-member instance administrator satisfies the invariant; whether the status is a ladder position or separate authority |
| Which roles exist, what Administrator grants, and how appointment and demotion work (ADR 0008; R1, R2) | Recovery is available independently of the ladder and of the appointment mechanism, because none of them can be relied on when the server has no administrator | The recovery mechanism and its interface; the role or record that carries restored authority; appointment, demotion, and ladder management |

Everything else ADR 0002, ADR 0007, and ADR 0008 left open is untouched by this record and stays open exactly as
they recorded it, including private-channel grant clearing, removal followed by rejoin, both roles' remaining
permissions, instance-administrator appointment and removal, and the content-access questions beside automatic
counting.

## Decision

### An instance administrator can always restore administration to a server that has none

- Whenever a server has no server administrator, an instance administrator can restore at least one from inside
  the product. The guarantee is on the outcome: after the operation the server has at least one server
  administrator, so the confirmed administrator powers can be exercised there again.
- The capability is available without an existing server administrator and without a per-server appointment made
  in advance. It belongs to instance-administrator authority rather than to a particular account, a server-side
  position, or a prior action by a member.
- It applies to every server in that state, including a server on which no account holds the Administrator
  position and a server the acting instance administrator does not belong to. A zero-administrator server is not
  a state an instance administrator has to escalate or work around.
- How the restoration happens is left to the specification: appointing an existing member to Administrator, an
  explicit recovery operation that grants administrator authority, or another defined route. Whatever route is
  chosen must work when the server is already in the zero state, which rules out any route that first requires
  an existing server administrator to act.
- Any prerequisite the specification adds — a confirmation step, a content-access check, a different entry point
  — must leave every zero-administrator server recoverable by an instance administrator. The guarantee is
  approved as "always", so a prerequisite that can make recovery unavailable contradicts this record rather than
  narrowing it.
- Recovery settles only that the acting instance administrator's own membership does not block the restoration.
  Whether they hold membership in that server before or afterwards, whether recovery creates one, and whether
  the operation gives them access to server content are open.

### The zero-administrator invariant is unchanged

- The refusal rule stays exactly as ADR 0002 records it. Leaving, removal from the server, role removal, and
  demotion that would leave zero administrators are refused until another administrator is appointed, and any
  operation that would leave zero does not succeed.
- Recovery is defence in depth for a state that exists despite that rule, not an alternative to it. A
  specification must not relax or remove a refusal check because recovery exists, and must not treat a
  reachable recovery path as making a zero-administrator state acceptable.
- This record does not decide whether a non-member instance administrator counts toward the invariant, nor
  whether the invariant counts administrators by membership. The guarantee is recorded independently of that
  answer and holds under either. If the invariant binds on member administrators, recovery is the route out of a
  zero state the refusal rule cannot prevent in every circumstance. If it does not bind because a non-member
  instance administrator counts, recovery still applies to any server found without an administrator, including
  one whose stored state disagrees with the counting rule.
- Recovery changes nothing about what the invariant is checked against, when it is checked, or how concurrent
  operations are handled; those stay open as ADR 0002 and `03-roles-and-permissions.md` record them.

### What this does not decide

The open items are listed in full under Consequences, "Not decided by this record". In short: the recovery
mechanism and interface, how the operation works in a server the actor does not belong to, whether recovery gives
access to server content, the account that receives the restored authority and how it is represented, whether a
non-member instance administrator counts toward the invariant, whether recovery is audited, and every other item
ADR 0008 left open.

## Options considered

### Rely on the invariant alone, with no recovery capability

The invariant refuses operations that would leave zero administrators, so a server in the zero state has no
account that may appoint one. Repair would then mean direct database access or another out-of-band step, which
bypasses authorization and validation, leaves no product-level record, and depends on operator access the
specifications do not describe. A confirmed requirement that such a server can be corrected cannot rest on an
undocumented manual step. Rejected.

### Make every server always carry an instance administrator, so a zero state cannot exist

This is the "a non-member instance administrator counts toward the invariant" branch ADR 0008 left open.
Adopting it here would answer that open question as a side effect, conflate prevention with recovery, and still
not help when stored state disagrees with the counting rule or when a server exists without a reachable
administrator. Rejected as a way to satisfy this requirement; the counting question stays open.

### Grant instance administrators general access to every server's content

An instance administrator with content access could also restore administration. But this settles the
content-access question ADR 0008 left open and gives every instance administrator access to every server's
channels and messages for ordinary work. The approved requirement is narrower: the ability to correct a server
with no administrators. Rejected.

### A guaranteed recovery capability beside the unchanged invariant

Chosen. It answers the requirement directly, keeps prevention intact, and does not depend on the counting,
membership, or content-access answers that are still open. The cost is that recovery is a second path to
administrator authority, with its own authorization, validation, and eventual audit rules, and it must be
specified before the administrator check and appointment flows can be implemented.

## Consequences

Easier:

- A server that ends up with no administrators can be repaired from inside the product, without an operator
  touching the database or creating an administrator by hand.
- The requirement does not have to wait for ADR 0008's counting question. Recovery is defined as a capability
  that holds either way, so no server is unrecoverable while that question stays open.
- Specifying appointment no longer needs a proof that the invariant can never be violated in practice. The
  refusal rule stays narrow and testable, and recovery covers the states it cannot.

Harder:

- Recovery is an escalation path: the specification must define who may invoke it, what it changes, and how it
  is recorded, or it becomes an unaudited route around the role model.
- Two paths now lead to administrator authority — ordinary appointment and recovery — and they must agree on
  what a server administrator is, or the checks will disagree about the same account.
- Because recovery works in servers the actor does not belong to, its interaction with the open membership and
  content-access questions must be stated explicitly rather than decided by whatever those answers turn out to
  be.

Adopted improvements, approved with this decision:

- An instance administrator can always restore at least one server administrator to a server that has none,
  without an existing server administrator or a per-server appointment.
- The zero-administrator refusal rule is unchanged; recovery is defence in depth for a state that exists
  despite it.

Prerequisites before implementing the affected areas:

- The recovery mechanism, its authorization, and its interaction with membership and content access (Q6;
  R1, R2, R6) must be specified before the administrator check, the invariant, and appointment are implemented.
- Whether a recovery action is audited, and where that record is kept, must be settled together with the rest of
  the audit set ADR 0003 leaves open.

Deferred:

- Nothing new is deferred. The role catalogue detail, overrides, private-channel authorization, live-connection
  enforcement, audit storage, and federation identity mapping remain deferred exactly as ADR 0001, ADR 0002,
  ADR 0007, ADR 0008, and `03-roles-and-permissions.md` record them.

Not decided by this record; do not infer them from it:

- The recovery mechanism: its interface, whether it appoints an existing member to Administrator or grants
  authority directly, which account receives the authority, and what role or record represents it afterwards.
- How a recovery operation reaches a server the acting instance administrator does not belong to, what it leaves
  behind there — a membership, an authority record, or neither — and what the acting account may do in that
  server afterwards.
- Whether recovery gives the acting instance administrator access to server content, private channels, or
  message history, and whether the confirmed administrator powers apply to them in that server afterwards.
- Whether a non-member instance administrator counts toward the zero-administrator invariant, and how the
  invariant counts administrators under any representation.
- Whether instance-administrator server status is represented by the Administrator position or by separate
  authority evaluated beside the ladder.
- Whether a recovery action is audited, with what fields, and for how long the record is kept.
- Both roles' permissions beyond the confirmed member rights and administrator powers, the appointment,
  demotion, and role-removal mechanisms, ladder management, and the creator's role-loss behaviour.
- Whether removal followed by rejoin clears a private-channel grant, and the instant a grant is cleared.
- How an account obtains or loses instance-administrator authority.
- Everything else ADR 0001, ADR 0002, ADR 0007, ADR 0008, and `03-roles-and-permissions.md` already listed as
  open and this record does not name: channel naming and visibility, message retention and backup mechanisms,
  Markdown rules, direct-message conversation reuse, self-messaging and read state, account lifecycle, API
  shapes, configuration keys, packaging, and federation.
