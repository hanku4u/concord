# 0008 Two-role ladder, instance-administrator server status, and private-channel grant clearing

- **Status:** superseded by 0016 (accepted 2026-11-27; kept for rationale)
- **Supersedes:** none

## Context

ADR 0002 settled server administration in outline and left the role catalogue, the default member role, and
which roles count as server administrators open. ADR 0007 fixed that the highest position on every server's
ladder always counts as a server administrator, and left open which other positions count, whether instance
administrators count, and the highest role's name, permissions, and management. `01-product-domain.md` records
the role questions as Q11 and the private-channel edges as Q10; `03-roles-and-permissions.md` records them as R1
and R4.

Three questions were still unsettled, and the user approved an answer to each:

1. **The ladder's shape.** Which roles exist, what the default member role is, and whether more than one ladder
   position counts as a server administrator.
2. **Instance administrators.** Whether instance-administrator status makes an account a server administrator on
   a server it was not appointed on.
3. **Private-channel grants across a rejoin.** Whether an explicit private-channel access grant survives a member
   leaving the server and rejoining.

This record fixes only those three answers. It does not decide the membership, content-access, or
zero-administrator consequences of the instance-administrator answer; those are listed below as open and must not
be inferred. It authorizes no implementation; the full specification set must be completed and reviewed first.
The specifications are not edited in this change: `01-product-domain.md` (Q10, Q11) and
`03-roles-and-permissions.md` (R1, R4) will be narrowed against this record, including their administrator-mapping
and private-channel wording, in a later, separately approved specification pass.

### Relationship to ADR 0002 and ADR 0007

ADR 0002 and ADR 0007 remain accepted and are not superseded. Where they left an item open, this record narrows
that item; it does not rewrite their decisions, change a constraint either fixed, or close anything else they
left open. Per `docs/README.md`, accepted ADRs are not edited in place, so 0002 and 0007 keep their wording and
this record carries the refinement.

| Earlier record left open | This record decides | Still open |
| --- | --- | --- |
| Which roles exist and what the default member role is (ADR 0002; Q11; R1) | The first-release ladder has exactly two positions: Member, the lowest, and Administrator, the highest. Administrator is the highest position and counts under ADR 0007; the Member position does not itself count | Each role's permissions beyond the confirmed rights, ladder management, overrides, appointment, demotion, and role removal |
| Which other positions count as server administrators, and whether instance administrators count (ADR 0007; Q11; R1) | Instance administrators count as server administrators on every server, automatically, without a per-server appointment | Whether the counted account must be a member of that server; whether the status is represented by the Administrator position or by separate instance authority; whether instance administrators gain server content access; how they count toward the zero-administrator invariant; their permissions beyond the confirmed administrator powers |
| Whether a private-channel access grant survives the member leaving and rejoining the server (Q10; R4) | An explicit access grant is cleared by leaving and rejoining; the member must be added again | Whether removal followed by rejoin clears it the same way; the exact instant it is cleared; the creator's own entitlement after leaving and rejoining; the other Q10 and R4 edges |

The role hierarchy restrictions beyond administrator-to-administrator removal, role demotion, role removal for
non-sole administrators, the creator's role-loss behaviour, and the private-channel edges Q10 and R4 list that
are not named above are untouched by this record and stay open exactly as ADR 0002 and ADR 0007 left them.

## Decision

### The first-release ladder has two positions: Member and Administrator

- Every server's ladder has exactly two positions in the first release: **Member**, the lowest, and
  **Administrator**, the highest. Administrator is the highest position for ADR 0007, so a member holding it is a
  server administrator. The Member position is below it and does not itself count as a server administrator.
- The creator holds Administrator from creation (ADR 0002), so the zero-administrator invariant remains
  satisfiable by the highest-position mapping alone (ADR 0007).
- Administrator includes every permission granted to Member, whether or not any member holds Member (ADR 0001).
  The confirmed every-member rights therefore apply at Member; whether they are represented as permissions
  granted there or as baseline member rights outside the ladder remains open (R1).
- Administrator carries the confirmed server-administrator powers: appointing server administrators, removing
  members, seeing any private channel and managing its members, viewing previous versions of server messages, and
  deleting another member's server messages (ADR 0002; ADR 0007). Any further permission granted at Member and
  inherited by Administrator, and any further Administrator permission, is open.
- "Exactly two" fixes the first-release catalogue: there is no third ladder position and no second
  administrator-counting ladder position. Adding one later contradicts this record and needs a new decision that
  supersedes it. Renaming or reordering the two positions, editing the ladder, and overriding permissions remain
  open.
- A member who joins by invitation receives Member, the default member role ADR 0002 refers to, and a rejoining
  member starts there too. The creator receives Administrator at creation. How a member other than the creator
  reaches Administrator is open (R2).
- Instance administrators counting as server administrators is a second source of administrator status, not a
  third ladder position; it is decided in the next section.

### Instance administrators count as server administrators on every server

- An account holding instance-administrator authority counts as a server administrator on every server,
  automatically, without a per-server appointment.
- This answers ADR 0007's open question in the affirmative: instance administrators do count. It also answers
  ADR 0002's "whether instance administrators count" in the same way.
- The exact scope approved is automatic counting on every server. This record does not decide, and must not be
  read to decide:
  - whether the counted account must hold a current membership in that server, and therefore whether a
    non-member instance administrator counts;
  - whether the status is represented by assigning the Administrator ladder position or by evaluating
    instance-administrator authority separately beside the ladder;
  - whether an instance administrator gains access to server content they would not otherwise see, including
    current channel content and private channels;
  - whether a non-member instance administrator counts toward the zero-administrator invariant, and whether a
    server may satisfy that invariant through a non-member instance administrator;
  - what other permissions instance administrators hold on top of the confirmed server-administrator powers;
  - how an account obtains or loses instance-administrator authority, whether such actions are audited, and how
    they are appointed or removed.
- `01-product-domain.md` Q6 and `03-roles-and-permissions.md` R1 and R6 remain open on those points.

### A private-channel access grant is cleared by leaving and rejoining

- An explicit private-channel access grant held by an added member does not survive the member leaving the
  server and later rejoining. Rejoining does not restore the grant, and the member must be added again by the
  creator while the creator has access, or by a server administrator.
- This answers `03-roles-and-permissions.md` R4's "whether an access grant survives the member leaving and
  rejoining the server" and the matrix row "Keep a private-channel access grant across leave and rejoin": it does
  not survive.
- The grant is the `Private-channel access grant` defined in `03-roles-and-permissions.md`: the record that lets
  a specific server member see and send in a private channel, separately from the creator's and server
  administrators' confirmed access.
- This record does not decide:
  - whether removal from the server followed by a rejoin clears a grant in the same way; leaving and removal are
    separate under ADR 0002, and this record addresses leaving;
  - the exact instant the grant is cleared — at departure, when a new invitation is accepted, or when the rejoin
    completes;
  - whether the creator's own entitlement under ADR 0002 reattaches after the creator leaves and rejoins;
  - whether a server administrator's visibility is affected; that visibility comes from administrator status,
    not from an access grant;
  - message and history retention across departure; ADR 0002 retains existing messages independently.

### Consequences that are open and conflict with existing rules until settled

The instance-administrator decision does not settle membership, and the existing rules assume a member-centred
server. These conflicts are recorded, not resolved:

- **Administrator powers versus membership-scoped access.** ADR 0002 attaches the confirmed administrator powers
  to server-administrator status, and `03-roles-and-permissions.md` records the derived rule that a status
  counting as administrator must carry them. Counting instance administrators on every server therefore appears
  to give a non-member instance administrator the powers to remove members, see any private channel and manage its
  members, view previous versions of server messages, and delete another member's server messages in a server
  they do not belong to. But `01-product-domain.md` Q6 and `03-roles-and-permissions.md` R4 and R6 leave an
  instance administrator's access to server content they would not otherwise see open, and `01` records that only
  members read or operate a server apart from the open instance-administrator exception. A decision that instance
  administrators count without gaining that content access would contradict the "administrator status entails the
  confirmed powers" rule; it needs an explicit user decision, not an inference from this record.
- **The zero-administrator invariant.** ADR 0002 requires a server never to have zero administrators and refuses
  leaving, removal, role removal, or demotion that would leave zero. If a non-member instance administrator
  counts, every server has an administrator regardless of its member roster, so the invariant may never bind on
  member administrators and removing the last member administrator could succeed. If only instance administrators
  who are also members count, the invariant behaves as before. This record does not choose between them.
- **Member removal by a non-member.** "Only server administrators may remove members" (ADR 0002). If non-member
  instance administrators count, they may remove members from servers they do not belong to. `01` treats what an
  instance administrator may do inside a server they do not belong to as open, while stating that removing server
  members is server-administrator-only. If a non-member instance administrator counts as a server administrator,
  that open statement must be narrowed explicitly; this record does not narrow it.

## Options considered

### Ladder shape: two positions, a richer catalogue, or a flat administrator flag

A richer catalogue defers the whole role model to a later decision and adds positions whose permissions,
management, and interaction with the invariant must all be specified before the administrator check can be
implemented. A flat administrator flag detached from the ladder would answer who is an administrator without a
catalogue, but ADR 0001 resolves authorization against a position and makes a higher position include every lower
permission; a parallel flag is a second authority axis with its own grant, revoke, and demotion rules. The
two-position ladder was chosen: it names the top position ADR 0007 already requires, defines the default member
role, and keeps the catalogue small enough to specify. The cost is that an intermediate role cannot be added
without superseding this record.

### Instance administrators: automatic counting, membership-only appointment, or not counting

Not counting would leave ADR 0007's question open and keep a second, parallel administrator mapping undecided
while the administrator check is specified. Counting only instance administrators who hold the Administrator
position would make the answer depend on a per-server appointment rather than automatic authority, and the
"automatically" wording would not describe it. Automatic counting on every server was chosen. What it does not
settle — membership, content access, and the invariant — is listed above rather than assumed, because "counts as
an administrator on every server" does not by itself say whether a non-member is counted, what such an
administrator may see, or whether a server can rely on one to satisfy the invariant.

### Private-channel grants: persist across rejoin, or clear

Persisting a grant across departure and rejoin would let access outlive the membership that justified it and
survive the new invitation a rejoin requires; a member could return with private-channel access nobody granted
again. Clearing the grant was chosen. The cost is that a rejoin needs an explicit re-addition and the code must
decide when the clear happens and how removal is treated.

## Consequences

Easier:

- The ladder evaluator has two named positions, so the highest-position check and the default member role can be
  specified and tested without waiting for a larger catalogue.
- Administrator status has two defined sources — the Administrator position and instance-administrator authority
  — so the check has a shape even while the membership and content-access rules remain open.
- A rejoin cannot silently restore private-channel access, so the access set after a rejoin does not depend on
  history the inviting member may not know about.

Harder:

- The membership, content-access, and zero-administrator consequences of counting instance administrators must be
  decided before the administrator check and the invariant can be implemented; until then they conflict as
  recorded above.
- The two-position ladder cannot gain an intermediate role without superseding this record.
- Grant clearing needs a defined instant and a decision on removal, or two code paths will disagree about when a
  member still sees a channel.

Adopted improvements, approved with these decisions:

- The first-release ladder is exactly Member and Administrator, with Administrator highest and the only
  administrator-counting ladder position.
- An instance administrator counts as a server administrator on every server.
- An explicit private-channel access grant is cleared by leaving and rejoining; the member must be added again.

Prerequisites before implementing the affected areas:

- Whether a non-member instance administrator counts, whether the status is a ladder position or separate
  authority, whether instance administrators gain server content access, and how they count toward the
  zero-administrator invariant (Q6; R1, R6) must be specified before the administrator check, the invariant, and
  the private-channel access check are implemented.
- Both positions' permissions beyond the confirmed rights and the ladder's management (R1, R2) must be specified
  before the role catalogue and appointment are implemented.
- The exact instant a private-channel grant is cleared, and whether removal followed by rejoin behaves the same
  (R4), must be specified before private-channel access is implemented.

Deferred:

- Nothing new is deferred. The role catalogue detail, overrides, private-channel authorization, live-connection
  enforcement, and federation identity mapping remain deferred exactly as ADR 0001, ADR 0002, ADR 0007, and
  `03-roles-and-permissions.md` record them.

Not decided by this record; do not infer them from it:

- Whether a non-member instance administrator counts as a server administrator, and whether counting requires a
  current membership.
- Whether instance-administrator server status is represented by the Administrator position or by separate
  authority evaluated beside the ladder.
- Whether instance administrators may read current server-channel content or private channels they would not
  otherwise see, and whether the confirmed administrator powers apply to them in servers they do not belong to.
- Whether a non-member instance administrator satisfies the zero-administrator invariant, and how the invariant
  counts administrators under any representation.
- Both roles' permissions beyond the confirmed member rights and administrator powers, whether every member must
  hold a position, whether positions can be renamed or reordered, and whether permissions can be overridden.
- The appointment, demotion, and role-removal mechanisms, the creator's role-loss behaviour, and the
  role-hierarchy restrictions beyond administrator-to-administrator removal.
- Whether removal followed by rejoin clears a private-channel grant, the instant a grant is cleared, and the
  creator's entitlement after leaving and rejoining.
- How an account obtains or loses instance-administrator authority, and whether those actions are audited.
- Everything else ADR 0001, ADR 0002, ADR 0007, and `03-roles-and-permissions.md` already listed as open and this
  record does not name: channel naming and visibility, message retention and backup mechanisms, Markdown rules,
  direct-message conversation reuse, self-messaging and read state, account lifecycle, API shapes, configuration
  keys, packaging, and federation.
