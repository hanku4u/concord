# 0015 Administrator lifecycle, restore safety, Markdown subset, and invitation defaults

- **Status:** superseded by 0016 (accepted 2026-11-28; kept for rationale)
- **Supersedes:** none

## Context

The accepted records left decisions open that the specification set needs before it can be completed. The user
reviewed five bundles of those items and approved the decisions below: the server- and instance-administrator
lifecycle; credential and session actions with their audit coupling; the steps a restore must complete before it
exposes data; the first-release Markdown subset and how the renderer is chosen; and the invitation code's encoding
with the rate-limit defaults. The user also approved one coordinated pass to correct previously reported objective
contradictions in the documentation. That pass changes no product policy and is governed by ADR 0014's direction;
it is not a decision this record adds.

Each decision below narrows an item an earlier record left open. None changes a clause an earlier record decided,
and none is a specification. The record names the property the implementation must have and, where the user
delegated it, says that the mechanism is the implementer's choice within that property. No numerical entropy
figure, audit retention period or reader, ledger mechanism, or post-backup credential-recovery design is approved
here; where an item is not answered below, it stays open exactly as the earlier record left it.

This record changes no specification and authorizes no implementation. The specification set is still `proposed`,
and the full set must be completed and reviewed before any code is written; implementation then starts only on
the user's separate request.

## Decision

### Server administrators appoint and demote members

A server administrator — through the Administrator position or through instance-administrator authority — may
appoint another server member as a server administrator, and may demote a member from Administrator to Member.
Neither action needs a higher authority or a per-server approval (ADR 0012, unchanged for appointment).

- Demotion is subject to the zero-administrator invariant, which is unchanged: a server must never exist
  without at least one administrator who is a current member. A demotion that would leave no such administrator is
  refused until another member administrator is appointed (ADR 0002; ADR 0009; ADR 0010).
- A non-member instance administrator never satisfies the invariant. A member instance administrator is a member
  and an administrator, so it satisfies the invariant (ADR 0012).
- Demotion keeps the membership; it removes the Administrator position and leaves the Member position. It is not
  removal from the server, and it is not leaving (ADR 0002). Demoting the last Administrator-position holder is
  therefore permitted only while another administrator who is a current member remains, for example a member
  instance administrator.
- Loss of administrator status stops delivery of private-channel events the account is no longer authorized for
  and leaves the connection open, under ADR 0010's delivery-time authorization and ADR 0014's distinction; no new
  connection rule is created here.
- Open: the operation and interface for both actions, whether the target must accept an appointment or be
  consulted before a demotion, the confirmation step, audit, role-hierarchy restrictions beyond
  administrator-to-administrator removal, other role-removal edges, and the creator's role-loss transition.

### Instance administrators are appointed and removed by an operator command

Appointment to and removal from instance-administrator authority is an operator-run command-line action, not an
in-product operation by another administrator and not a side effect of registration. The first instance
administrator is created the same way at deployment setup (ADR 0012).

- The authority stays separate from the server role ladder and conditioned on a current membership, as ADR 0012
  decided; this record decides only how the authority is granted and withdrawn.
- Removal of the authority is subject to the zero-administrator invariant like any other operation that can remove
  an administrator. Where the account is the only administrator who is a current member of a server, the removal
  is refused until another member administrator exists. The invariant is not relaxed for an operator action.
- Open: the command's name, flags, prompts, credential input, packaging, and re-run or interrupted-run behaviour;
  how it identifies the account; whether it runs against a live process or a stopped deployment; whether removal
  ends that account's sessions immediately; and the audit of appointment and removal.

### A known-password change ends the account's other sessions

When a signed-in account changes a password it knows, the change succeeds only if it meets the password policy
ADR 0012 fixed, and on success every other session of that account is revoked while the session that performed
the change stays valid. The account is not signed out of the current session and does not have to sign in again
because of the change.

- Each revoked session's open WebSocket connection is closed without waiting for revalidation (ADR 0014). This is
  the session event ADR 0014 separates from a lost resource authorization: the connection closes, and it is not
  a case where only that session's server streams stop while the socket stays open.
- This is still a change by an account that knows its password. It is not self-service reset or recovery, no email
  verification is added, and an account that has lost its password still has no in-product path (ADR 0012;
  ADR 0013).
- Open: the operation's API method, path, request and response shape, and user-interface placement; whether the
  current password is re-entered or the account re-authenticated and how a wrong current password is reported;
  validation and error responses; how concurrent sessions are treated; whether the current session's idle window
  resets; and whether a user's own password change is audited.

### Instance administrators end sessions but never reset passwords

An instance administrator may end an account's session. An instance administrator may not set, reset, or recover
an account's password, and v1 adds no administrator credential reset (ADR 0003; ADR 0012; ADR 0013).

- Ending a session is an administrator action on an account's session, so ADR 0003's audit rule covers it: the
  record names the actor, the affected account, the action, and the time, and carries no password, hash, or
  session value (ADR 0011). The record is durable and coupled to the action as the next decision states.
- A session ended this way has its open WebSocket connection closed immediately (ADR 0014). An administrator
  acting on one session does not close unrelated connections.
- Open: whether an administrator may end one session or all of an account's sessions, the interface, the
  confirmation step, how the refusal is reported, whether an instance administrator may end another instance
  administrator's session, and the audit record's storage, retention, and readers.

### An audit record is written with the action it records

For every action the accepted records require to be audited, the audit record is written as part of the action.
If the record cannot be written, the action fails and reports failure; a completed audited action therefore always
has its record.

- This settles the two items ADR 0014 left open: whether the audit record is coupled to the action it describes,
  and what happens to the action when the audit write fails. It does not extend audit coverage to any action the
  earlier records do not already require to be audited.
- Whether the coupling is one database transaction, a coordinated write, or another atomic ordering is open. The
  required behaviour is fixed: the action does not complete without its record.
- Storage technology, retention period, readers, field set, and whether refused attempts are recorded stay open
  (ADR 0003; ADR 0011; ADR 0014). This record names no reader and no retention period.

### A restore completes its corrections before any exposure

Before restored data is exposed to any user, the restore must complete all of the following against the restored
data:

1. Reapply the deletion ledger to the restored data; this gate and its fail-closed behaviour are unchanged
   (ADR 0010; ADR 0014).
2. Enforce edit-history retention, so history older than the configured retention period is not restored to
   visibility. The period is the configured one, 90 days by default (ADR 0002).
3. Invalidate every session present in the restored data, so no credential issued before the restore authenticates
   afterwards.
4. Invalidate every outstanding invitation in the restored data, so a code that was used, expired, or revoked
   after the backup cannot be accepted from the restored copy.
5. Require every account to sign in again; the invalidation in step 3 is what makes this true, and no pre-restore
   session survives it.

The reason is that a restore reverts state to the backup instant. Sessions revoked, invitations used or revoked,
and edit history that expired after the backup would otherwise become valid again, and the restored database alone
cannot know they changed.

- **Password changes after the backup may be lost.** An account that changed its password after the backup may
  have the earlier password hash restored, so a password that was superseded can authenticate again. This record
  does not decide how to handle that. No reset, forced change, notification, re-authentication, or other
  credential-recovery mechanism is approved, and a safe recovery design for it remains explicitly unresolved.
  A restore is therefore a credential rollback for every password changed after the backup; what operators do about
  it is open.
- Open: how session and invitation invalidation are implemented and evidenced; whether a restore is audited, who
  authorizes it, and how it is quarantined; the ledger's contents, storage, retention enforcement, reapply order,
  races, and verification mechanism; how the retention period is computed at restore time; and how the credential
  rollback is communicated.

### The first-release Markdown subset is restricted

First-release message bodies render a restricted Markdown subset: ordinary formatting (emphasis and strong text),
lists, blockquotes, inline and fenced code, and links. The safety properties ADR 0012 fixed are unchanged.

- Raw HTML is never interpreted as markup; it is escaped and shown as text.
- Only `http`, `https`, and `mailto` links become navigable. A link whose scheme is not approved renders as inert
  text, with no navigable target.
- Images do not load. Rendering a message makes no request for a remote image.
- The renderer remains a maintained sanitizer or an allowlist renderer (ADR 0011, unchanged). The implementer
  selects it and pins its version where the implementation records dependencies, provided the selection satisfies
  this policy, its tests stay hermetic, and the security-update obligation is accepted. The selection is an
  engineering choice under ADR 0014's delegation, not a new policy.
- Open: the exact accepted syntax within this subset, how a disallowed link or an image is displayed as text, code
  highlighting, message length limits, rendering location, and the stored form.

### Invitation encoding and rate-limit defaults are the implementer's choice

Invitation codes stay high-entropy, generated from a cryptographically secure random source, single-use, valid
before 24 hours from issuance and invalid at exactly that instant, stored only as a digest, and kept out of any
log Concord writes (ADR 0002; ADR 0011; ADR 0014).

- The code's exact encoding is the implementer's choice. The numerical entropy floor and the code length stay open;
  no figure is approved here.
- Registration, sign-in, and invitation acceptance stay configurable by the operator and limited as three
  separate domains, keyed on a source established through the deployment's verified trusted proxy chain
  (ADR 0003; ADR 0011; ADR 0014). The implementer chooses safe default thresholds within those requirements, and
  the operator can override them. The configuration keys, windows, keying beyond the source, and the refusal
  response stay open.
- The digest algorithm, salting or peppering and its secret, the lookup form, delivery channels, the link
  mechanism and its referrer and log handling, revocation, targeting, and reissue stay open (ADR 0011; ADR 0014).

### Engineering choices are delegated within the specifications

The OpenAPI-to-TypeScript generator, the migration tool, the cursor encoding, and the mechanism that serializes
the per-stream counter against concurrent appends are the implementer's choice, provided the choice satisfies the
constraint the covering specification states for that item. No further approval and no new record are needed for
the choice itself (ADR 0014).

- The generator must keep the OpenAPI schema as the source, the generated TypeScript committed and not
  hand-edited, and CI regenerating it and failing on drift.
- Migrations stay forward-only; no down-migration ships; rollback is a restore of a pre-upgrade backup and
  previous packages, which must also clear the deletion-ledger gate.
- List responses paginate by a cursor that identifies a position in a defined order, never by an offset.
- A lower counter value is always committed before a higher one in the same stream, and no order is claimed across
  streams.
- A choice that would change one of those properties is a new decision recorded as a new record, not an
  implementation detail. The choice and its pinned version are recorded with the implementation's dependencies.

## Relationship to the earlier records

No earlier record is superseded, and every one keeps its status and wording. Each decision above narrows an item
an earlier record left open; none changes what an earlier record decided, so a reader applies the records
together.

- **ADR 0002.** Server membership, removal, and leaving are unchanged. Appointment gains its counterpart demotion,
  which the zero-administrator invariant bounds. The creator's role-loss transition stays open.
- **ADR 0003.** Its administrator credential and session item is narrowed: an administrator may end a session and
  may not reset a password. Its audit rule keeps its coverage and gains a coupling property; storage, retention, and
  readers stay open.
- **ADR 0009 and ADR 0010.** The recovery guarantee and the zero-administrator invariant are unchanged and are not
  relaxed for demotion, instance-administrator removal, or an operator command. Delivery-time authorization is
  unchanged: a lost resource authorization filters that resource and keeps the connection open, while a revoked
  session closes it (ADR 0014). The restore gate gains the retention and invalidation steps; the ledger's
  mechanism, contents, retention, and verification stay open.
- **ADR 0011.** Invitation secrecy, the log rule, audit coverage, and the safe-rendering policy are unchanged. The
  Markdown subset is now restricted and the renderer choice delegated; the code's encoding is delegated. Audit
  coverage is not extended; only its coupling is fixed.
- **ADR 0012.** Its appointment item gains demotion; its instance-administrator appointment and removal item is
  decided as an operator command; its audit, renderer, generator, migration, cursor, and counter items are
  narrowed as above. Its session lifetime, cookie, CSRF, hash, ordering, delivery, pagination, topology,
  versioning, and extension decisions are unchanged.
- **ADR 0013.** Its known-password change now has its session behaviour: other sessions end, the current one stays.
  Its audit, operation, interface, validation, and concurrent-session items stay open. Its private-channel
  confirmation is unchanged.
- **ADR 0014.** Its revoked-session closure is unchanged and now applies to the sessions this record revokes or an
  administrator ends. Its audit coupling and failed-write items are settled. Its delegated-engineering item is
  extended to the choices above; its invitation encoding and default-threshold items are delegated, with the
  numerical entropy floor still open. Its ledger, extension, and documentation-correction directions are
  unchanged.

| Earlier record decided or left open | This record decides | Still open |
| --- | --- | --- |
| Appointment by any member holding Administrator; the operation, interface, acceptance, audit, demotion, and role removal open (ADR 0012; R2) | A server administrator may appoint and demote a member; a demotion is refused when it would leave the server without an administrator who is a current member | The operation and interface, acceptance, confirmation, audit, further hierarchy restrictions, other role-removal edges, and the creator's role-loss transition |
| How further instance administrators are appointed or removed (ADR 0003; ADR 0012; A10) | An operator-run command-line action appoints and removes the authority, subject to the zero-administrator invariant | The command's name, flags, prompts, credential input, packaging, re-run behaviour, account identification, live-versus-stopped operation, session effect, and audit |
| Session revocation on a known-password change, and concurrent-session treatment (ADR 0013) | Every other session is revoked and the current session stays; each revoked connection closes immediately (ADR 0014) | The operation, interface, confirmation or re-authentication, validation, errors, concurrent-session handling, idle reset, and whether a user's own change is audited |
| Whether an administrator may reset a credential or end a session (ADR 0003; A19) | An instance administrator may end a session and may never reset a password | Which sessions, the interface, confirmation, refusal reporting, other instance administrators, and audit storage, retention, and readers |
| Whether audit commits with the action, and what happens when the audit write fails (ADR 0014; A18; O7) | The record is written with the action, and the action fails if the record cannot be written | The atomic mechanism, storage, retention, readers, field set, and refused attempts |
| Restore corrections before exposure: reapply deletions and fail closed (ADR 0010); edit-history retention, sessions, invitations, and credential rollback unaddressed | Before exposure: reapply deletions, enforce expired edit-history retention, invalidate all sessions and outstanding invitations, and require sign-in again | The mechanism and evidence, restore audit and authority, ledger contents and verification, retention computation, and safe handling of a credential changed after the backup |
| Markdown subset and image policy open; renderer maintained and safety policy fixed (ADR 0011; ADR 0012; Q14; M6) | A restricted subset of formatting, lists, quotes, code, and links; disallowed links inert; images do not load; the implementer selects and pins the sanitizer within the policy | Exact syntax, display of disallowed link and image syntax, highlighting, length limits, rendering location, and stored form |
| Invitation entropy floor, length, encoding, digest, and delivery open; rate-limit thresholds, keys, and defaults open (ADR 0011; ADR 0014; Q7; A8) | The implementer chooses the encoding and safe default thresholds, with the thresholds operator-configurable | The entropy floor, length, digest algorithm and salting, lookup form, configuration keys, windows, further keying, refusal response, delivery, link, revocation, targeting, and reissue |
| The generator, migration tool, cursor encoding, and counter serialization (ADR 0012; ADR 0014; S3; S4; O4; M1) | The implementer chooses them within the specification's stated constraints | The choices themselves |

Everything else the earlier records left open stays open exactly as they recorded it, including the revocation
mechanism and HTTP latency, the origin and handshake configuration, recovery mechanics, audit readers, event-log
retention and replay, the ledger's contents and restore authority, package names, proxy configuration, the
extension catalogue, and federation.

## Options considered

### Server roles: appointment only, appointment and demotion, or neither

Appointment without demotion lets an administrator add authority but never withdraw it, so a mistaken or
untrusted appointment can only be corrected by removing the member from the server, which is a heavier action that
also ends their access to the server. Leaving demotion undecided keeps a confirmed management gap open. Appointment and
demotion, with demotion bounded by the existing zero-administrator invariant, was chosen: it closes the management gap
without creating a path to a server with no member administrator. The cost is a second authority-changing
operation whose interface, acceptance, and audit still have to be specified.

### Instance administrators: in-product appointment, operator command, or left open

In-product appointment would let an instance administrator mint further instance administrators, spreading the
highest authority without an operator in the loop and making a compromised account self-propagating. Leaving it
open blocks the specification. An operator-run command was chosen: it matches the setup action that creates the
first instance administrator, keeps the authority with whoever controls the deployment, and gives removal the same
path as appointment. The cost is that every appointment and removal is an operational step, and the command's
shape still has to be specified.

### Password change: keep all sessions, end all, or end the others

Keeping every session leaves a stolen or shared session alive after the account has just rotated the credential
that protects it, which defeats the point of changing it. Ending every session signs the user out of the session
they are using and invites them to reuse the old password by mistake. Ending the other sessions and keeping the
current one was chosen: the credential rotation takes effect everywhere except the session that proved the user
knows the new password. The cost is a targeted revocation path and a rule for concurrent sessions, which stays
open.

### Administrator credential actions: reset and end, end only, or neither

Allowing an administrator to reset a password would reintroduce the recovery path v1 deliberately excludes and
would let an administrator take over an account. Allowing neither leaves an operator unable to respond to a
compromised session. Ending a session without any password power was chosen: it responds to a live compromise
without creating an impersonation path. The cost is that an account locked out by a lost password still has no
in-product recovery, and the interface and scope stay open.

### Audit: best effort, or the action fails with its record

A best-effort record can be lost while the action it describes succeeds, so an audited access may have no evidence
and the rule is only decorative. Making the action fail with the record was chosen: a completed audited action
always has its record. The cost is that audit availability enters the failure path of the actions it covers, and
the atomic mechanism across stores still has to be designed.

### Restore: expose then correct, or correct before exposure

Exposing first and correcting afterwards hands users sessions, invitations, and content the restore was meant to
withdraw, and a deletion or expiry that happened after the backup silently reverses. Correcting before exposure was
chosen, extending the fail-closed gate ADR 0010 already requires. The cost is a longer, more failure-prone restore
procedure, and the credential rollback it cannot fix is left explicitly unresolved rather than papered over.

### Markdown: permissive, restricted, or no rendering

A permissive renderer turns any message into stored script execution or a remote request the reader did not
choose. No rendering loses the formatting the product expects. A restricted subset with inert unsafe syntax was
chosen, keeping ADR 0012's policy and delegating only the library. The cost is a dependency with a security-update
obligation and a subset whose exact syntax still has to be written down.

### Invitation values: fix numbers now, or delegate encoding and defaults

Fixing an entropy figure and thresholds now would spend the user's attention on values no examination has
supported and pin them before there is anywhere to record them. Leaving them open stalls implementation.
Delegating the encoding and safe default thresholds within the approved properties was chosen, consistent with
ADR 0014's delegation, while the entropy floor stays open. The cost is that a reviewer checks the chosen values
against the property rather than against a named number.

## Consequences

Easier:

- A server can correct a mistaken appointment without removing the member, and a demotion cannot empty the
  administrator set.
- Instance-administrator authority moves only through the operator, on the same path that creates the first one.
- A password change actually withdraws the credential's other uses, and a compromised session can be ended.
- An audited action that completes always has its record, so the audit trail is complete for completed actions.
- A restore no longer resurfaces revoked sessions, used invitations, or expired history.
- Message rendering has a named subset and a policy a chosen library can be checked against.
- Invitation and rate-limit values can be chosen and pinned instead of blocking the set.

Harder:

- Two more authority-changing operations need an interface, a refusal path, and an audit design.
- Instance-administrator lifecycle is an operational procedure, so the deployment must document it.
- Revoking other sessions on a password change needs the same live-connection path ADR 0014 requires, now with a
  second trigger.
- Coupling audit to the action puts audit availability into every audited action's failure path.
- The restore procedure grows steps, and the credential rollback it cannot fix must be documented as a known
  limitation.
- The renderer choice carries a security-update obligation the implementer accepts.

Adopted improvements, approved with these decisions:

- Server administrators may appoint and demote members, with demotion bounded by the zero-administrator invariant.
- Instance administrators are appointed and removed by an operator-run command-line action.
- A known-password change revokes the account's other sessions and keeps the current one.
- Instance administrators may end sessions and may not reset passwords.
- An audit record is written with its action, and the action fails if the record cannot be written.
- A restore's deletion reapply, retention, session, and invitation corrections complete before exposure.
- The first-release Markdown subset is restricted, unsafe links are inert, and images do not load.
- The invitation encoding and safe default rate-limit thresholds are the implementer's choice.
- The generator, migration tool, cursor encoding, and counter serialization are delegated within the
  specifications.

Prerequisites before implementing the affected areas:

- The appointment and demotion operations, their interface, confirmation, and audit must be specified with
  areas 3 and 5 before either is implemented.
- The operator command's shape and its interaction with the zero-administrator invariant must be specified with
  areas 2 and 6 before further instance administrators are appointed.
- The other-session revocation and administrator session-ending paths must be specified with areas 2 and 4 before
  either is implemented.
- The audit coupling mechanism must be specified with area 6 before any audited action is implemented.
- The restore procedure's invalidation and retention steps must be specified with area 6 before a restore is
  described as complete.
- The Markdown subset and the pinned renderer must be specified with area 4 before message rendering ships.

Deferred:

- Every numerical value this record declines to set: the invitation entropy floor and code length, rate-limit
  thresholds and windows, and the audit retention period.
- Safe recovery of a password changed after the backup that a restore reverts.
- Audit readers, storage, retention, and field set; the ledger's mechanism and verification.
- The exact Markdown syntax, rendering location, and stored form.
- Appointment acceptance, role-hierarchy restrictions beyond this record, and the creator's role-loss transition.
- Federation, runtime plugins, file uploads, horizontal scaling, and GitLab SSO (ADR 0001, unchanged).

Not decided by this record; do not infer it from it:

- Any permission for a demotion, removal, or instance-administrator change to leave a server without an
  administrator who is a current member, or any relaxation of the invariant because an operator is acting.
- Any interface, confirmation, acceptance, or audit behaviour for appointment, demotion, or instance-administrator
  lifecycle.
- Any requirement that a promoted member consents to the appointment.
- Any password reset, credential recovery, forced change, or notification after a restore.
- Any audit storage, retention, reader set, field set, or atomic mechanism.
- Any invitation entropy figure, code length, digest algorithm, or concrete rate-limit threshold.
- Any deletion-ledger storage, protection, verification, or reapply mechanism beyond the steps already approved.
- Any Markdown library, version, exact syntax, rendering location, or stored form.
- Any generator, migration tool, cursor format, or serialization mechanism chosen on the user's behalf; only that
  the choice is the implementer's within the stated constraints.
