# 0007 The highest server role counts as a server administrator

- **Status:** superseded by 0016 (accepted 2026-11-27; kept for rationale)
- **Supersedes:** none

## Context

ADR 0002 settled first-release server administration in outline and left "which roles count as
server administrators" and "whether instance administrators count" open. `01-product-domain.md` records the
first as open question Q11 and `03-roles-and-permissions.md` as R1. Two confirmed requirements already depend
on that unmade mapping:

1. **The zero-administrator invariant.** A server must never exist with zero administrators, and leaving,
   removal, role removal, or demotion that would leave zero is refused until another administrator is
   appointed (ADR 0002). At creation the creator is the only member, so the invariant needs an administrator
   from the server's first instant.
2. **The creator holds the highest position.** Creation makes the creator a member and gives them the highest
   position on the server's ladder (ADR 0002). If holding the highest position did not count as administrator,
   a newly created server would have zero administrators unless a second, still-open mapping — instance
   administrator status, or a separate flag — covered it.

The user approved settling the highest position's status: the highest server role always counts as a
server-administrator role, which is what keeps the zero-administrator invariant satisfiable from creation and
at every later moment. This is the only item the approval settles.

The decision constrains the specifications and the implementation, so it is recorded here in the same change
that adds it to `AGENTS.md` and to the ADR index in `docs/README.md`.

This record is not a detailed specification. It fixes that the top of the ladder is an administrator-counting
position and leaves the rest of the role catalogue — names, permissions, which other roles count, appointment,
and ladder management — open and listed below. It authorizes no implementation; the full specification set
must be completed and reviewed first. The specifications are not edited in this change: `01-product-domain.md`
(Q11) and `03-roles-and-permissions.md` (R1) will be narrowed against this record, including their
administrator-mapping wording, in a later, separately approved specification pass.

### Relationship to ADR 0002

ADR 0002 remains accepted and is not superseded. Where it left "which roles count as server administrators"
open, this record narrows that one item; it does not rewrite its decisions, change a constraint it fixed, or
close anything else it left open. Per `docs/README.md`, accepted ADRs are not edited in place, so 0002 keeps
its wording and this record carries the refinement.

| ADR 0002 left open | This record decides | Still open |
| --- | --- | --- |
| Which roles count as server administrators (Q11, R1) | The highest position on every server's ladder always counts; a member holding it is a server administrator | Which other positions count; whether the highest is the only one; whether instance administrators count |

Everything else ADR 0002 left open is untouched by this record and stays open exactly as it recorded it: the
role catalogue, the highest role's name and permissions beyond the confirmed administrator powers, the default
member role, role assignment and its mechanism, demotion, role removal, the creator's role-loss behaviour,
whether instance administrators count as server administrators, and overrides.

## Decision

### The highest position always counts as administrator

- On every server, under every role catalogue, the highest position on the single ordered ladder (ADR 0001)
  counts as a server administrator. A member holding that position is a server administrator for every
  confirmed administrator action, whether or not any other position counts and whether or not a lower position
  is assigned to anyone.
- "Highest" means the top position of the ladder as it exists at the time of the check, whatever its name and
  whatever else it grants. If the ladder can be edited, the top position after the edit is the one that counts.
  The top position's name, its permissions beyond the administrator powers, and whether it is the same role on
  every server remain open.
- The creator holds the highest position from creation (ADR 0002), so every server has at least one
  administrator from its first instant. The zero-administrator invariant is therefore satisfiable by this
  mapping alone: a server whose only administrator holds the highest position satisfies it. Enforcing the
  invariant is unchanged — any operation that would leave zero administrators is still refused (ADR 0002).
- Counting a position as a server administrator attaches the confirmed administrator powers to it: appointing
  server administrators, removing members, seeing any private channel and managing its members, viewing
  previous versions of server messages, and deleting another member's server messages. The highest position
  therefore carries those powers on every server. ADR 0001's rule that a position includes every permission
  granted below it then puts every permission granted anywhere on the ladder at the top. A definition that
  gave the top position the administrator status while withholding one of those powers would contradict
  ADR 0002.
- Administrator status at the highest position follows from holding that position, not from
  instance-administrator status. An instance administrator who holds a lower position counts as a server
  administrator only under whatever further mapping stays open: whether that position counts, and whether
  instance-administrator status counts, are both undecided (Q11, R1).
- Rationale: the top of the ladder is the only position guaranteed to exist and to be filled at creation.
  Counting it settles the invariant without deciding the rest of the catalogue, and keeps administrator
  authority inside the ladder, so the ADR 0001 model — checks resolve against a position, and a higher
  position includes every lower permission — has a defined top instead of a second authority axis beside it.

### What this does not decide

The open items are listed in full under Consequences, "Not decided by this record". In short: which other
positions count, whether instance administrators count, the highest position's name and remaining permissions,
how a member reaches it, and how the ladder is managed all stay open.

## Options considered

### Leaving the mapping entirely open

This is the position ADR 0002 recorded. At creation the creator is the only member and holds the highest
position, so with no mapping a created server either has zero administrators — which the invariant forbids —
or the invariant silently depends on instance-administrator status counting, which is itself open. A
specification could not state how creation satisfies the invariant, and a test could not assert it without
inventing the missing mapping. Leaving it open was rejected because it makes a confirmed invariant
unimplementable and leaves the highest position's authority undefined.

### A separate administrator flag per member, independent of the ladder

This would let any member be an administrator without changing their position, and would answer the creation
case by flagging the creator. But ADR 0001 resolves authorization against a position on the ladder, and a
higher position includes every lower permission; a parallel flag is a second authority axis with its own
grant, revoke, and demotion rules, its own interaction with the ladder, and no inheritance. Every check would
need to combine two sources, "higher role includes every lower permission" would stop describing authority,
and the catalogue could grant a permission that the flag then overrode. Rejected: it splits the model to
answer one question.

### Every role, or every member, counting as administrator

If membership or any position made an account a server administrator, "only server administrators may remove
members" would mean "any member may remove members", contradicting ADR 0002, and the private-channel and
message-history rules that turn on administrator status would lose the distinction they are built on.
Rejected.

### The highest position always counts

Chosen. It guarantees an administrator wherever a member holds the top position, answers creation without
touching the rest of the catalogue, and keeps authority inside the ladder. The cost is that the top position
always carries administrator powers: a catalogue cannot define a top role that is merely senior without
administrator authority, and a future decision to have one would have to supersede this record rather than
add a role below it.

## Consequences

Easier:

- Server creation satisfies the zero-administrator invariant by construction, because the creator's highest
  position is an administrator position.
- The administrator check has a defined answer for the one position that always exists, so the ladder
  evaluator, the invariant, and the removal and private-channel rules can be specified and tested before the
  rest of the catalogue is decided.
- Administrator authority stays inside the ladder, so a single position lookup answers both "what may this
  member do" and "is this member an administrator".

Harder:

- The top of the ladder now always carries administrator authority, so a catalogue that wants a top role which
  is senior without being administrative cannot have one without superseding this record. Putting such a role
  below the top does not help, because it would not outrank the top.
- The highest position necessarily grants every confirmed administrator power, including removing members and
  seeing every private channel, so appointing someone to it cannot be treated as a purely cosmetic rank.
- A specification must define "highest position" precisely enough to resolve it after a ladder edit, and the
  ladder-management mechanism is still open.

Adopted improvements, approved with this decision:

- The highest server role always counts as a server administrator.
- The creator is therefore a server administrator from creation, and the zero-administrator invariant is
  satisfiable by the highest position alone.

Prerequisites before implementing the affected areas:

- Which other positions count as administrators, whether instance administrators count, and the highest
  position's name and remaining permissions (R1) must be specified before the full administrator check and
  the role catalogue are implemented.
- The appointment mechanism and the behavior when the creator loses the highest position (R2) must be
  specified before appointment and demotion are implemented.

Deferred:

- Nothing new is deferred. The role catalogue, overrides, private-channel authorization, live-connection
  enforcement, and federation identity mapping remain deferred exactly as ADR 0001, ADR 0002, and
  `03-roles-and-permissions.md` record them.

Not decided by this record; do not infer them from it:

- Which other ladder positions count as server administrators, and whether the highest position is the only
  one.
- Whether instance administrators count as server administrators, on servers they belong to or on any server.
- The highest position's name, its permissions beyond the confirmed administrator powers, whether it is one
  fixed role on every server or configured per server, and how ladder roles are added, renamed, reordered, or
  removed.
- The default member role, the position a new or rejoining member receives, the appointment mechanism,
  demotion, role removal, whether a member may hold the highest position together with another position, and
  the creator's role-loss behavior.
- Whether the ladder can be edited and what happens to current holders when the top position changes.
- Whether overrides or build-time extensions may grant or remove administrator status.
- Everything else ADR 0001 and ADR 0002 already listed as open and this record does not name: channel naming
  and visibility, message retention and backup mechanisms, Markdown rules, direct-message conversation reuse,
  self-messaging and read state, account lifecycle, API shapes, configuration keys, packaging, and federation.
