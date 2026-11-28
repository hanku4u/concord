# 0013 Signed-in known-password change and administrator private-channel access

- **Status:** superseded by 0016 (accepted 2026-11-28; kept for rationale)
- **Supersedes:** none

## Context

Two items needed the user's answer. One was a gap in the first-release account rules; the other was a
clarification of a rule ADR 0012 had already fixed.

1. **Changing a known password.** ADR 0012 excluded email verification, self-service password reset, and
   self-service account recovery from version 1. It did not decide whether an account that is already signed in
   and still knows its password may change it; ADR 0003 left "Account recovery and self-service password change"
   open, and `02-authentication-and-sessions.md` records the second half as open question A15, noting that it is
   not the same as recovery. Without a decision, a user who knows a password has no way to rotate it in the
   product, because ADR 0012 grants no administrator credential reset either. The user approved signed-in
   known-password change for v1.
2. **Private-channel access for an administrator creator.** ADR 0002 grants every server administrator visibility
   of every private channel and gives a server administrator a revoke and restore power over the channel's
   creator. ADR 0012 changed the scope of that power: it does not apply while the creator counts as a server
   administrator, because every server administrator can see every private channel and that rule wins. ADR 0012
   also records that the status has two sources — the Administrator ladder position and membership-conditioned
   instance-administrator authority. The user confirmed that a member instance administrator is covered by the
   non-revocable-access rule for as long as that status holds.

This record states both answers and their limits. It is not a specification and it authorizes no implementation:
the full specification set must still be completed and reviewed, and the proposed specifications still need a
later, separately approved pass to be reconciled with the accepted records. No specification is edited in this
change; `02-authentication-and-sessions.md` A15, ADR 0003's open item, and the private-channel edges ADR 0012
left open are reconciled in that later pass.

## Decision

### A signed-in account may change a password it knows

In version 1, an account that is signed in and knows its current password may change it to a new one.

- This is a credential change, not account recovery. It creates no path for an account that cannot authenticate:
  an account that has lost its password still has no self-service reset or recovery, and ADR 0012's exclusion of
  both is unchanged.
- The new password is subject to the password policy ADR 0012 already fixed: Argon2id hashing and an accepted
  length of 12 to 128 characters, with the open counting, normalisation, composition, and breach-check items
  unchanged.
- The operation is open: its HTTP shape and user-interface placement, how the current and new credentials are
  presented, whether the current password must be re-entered or the account re-authenticated, the validation and
  error responses, and the wording of each error.
- Session behaviour is open. Whether a successful change ends the account's other sessions, ends the current
  session, requires a fresh sign-in, or leaves sessions untouched, and how concurrent sessions are treated, are
  not decided here (compare A6, A21). The 30-day absolute lifetime, the 7-day idle timeout, and the revocation
  mechanism ADR 0012 fixed or left open are unchanged.
- Whether the change is audited, and with which fields, retention, and readers, is open. ADR 0003's audit rule
  covers an administrator acting on an account's credential or session; it is not extended here to a user's own
  password change.
- The rest of the authentication posture is unchanged: the session stays server-side and revocable, only a digest
  is stored, the cookie keeps its approved attributes, and a state-changing request still carries the CSRF token
  (ADR 0003 to ADR 0005; ADR 0012).

### The administrator private-channel rule covers a member instance administrator

A private channel's creator cannot have their access revoked while the creator counts as a server administrator,
and a member instance administrator counts.

- An instance administrator that holds a current membership in the server is a server administrator there and
  has every confirmed server-administrator power, including seeing every private channel and managing its
  members (ADR 0008; ADR 0010; ADR 0012). The non-revocable-access rule therefore applies whether the creator
  holds the Administrator ladder position, holds instance-administrator authority with a current membership, or
  both.
- A non-member instance administrator is not a server administrator in that server, gains no access to its
  channels, messages, history, membership, or channel grants, and has no role in the private channel at all
  (ADR 0010; ADR 0012). The rule does not grant it any.
- This confirms the application of ADR 0012's decision; it changes no clause of ADR 0002 beyond the change ADR
  0012 already made. The restore power, the creator's management while access is not revoked, administrator
  control when the creator leaves, and the clearing of an added member's grant on leave and rejoin are unchanged
  (ADR 0002; ADR 0008; ADR 0012).
- What happens when a creator loses administrator status, whether revocation becomes available at that instant,
  and the remaining Q10 and R4 edges stay open (ADR 0012).

## Relationship to the earlier records

No earlier record is superseded. ADR 0003's list of open items included self-service password change; this record
narrows that item to the case the user approved. ADR 0012's exclusion of self-service reset and recovery stands in
full, and this record adds no reset or recovery path. ADR 0012's statement that a signed-in account cannot reset
its own password concerns reset — regaining access without the old password — and does not decide a change made
with a password the account still knows. The private-channel answer confirms the scope ADR 0012
already gave ADR 0002's revoke power; every record keeps its status and wording, and a reader applies them
together.

| Earlier record decided or left open | This record decides | Still open |
| --- | --- | --- |
| Account recovery and self-service password change (ADR 0003); A15 in `02-authentication-and-sessions.md`; no self-service reset, recovery, or administrator credential reset in v1 (ADR 0012; A19) | A signed-in account that knows its current password may change it in v1; this is a credential change, not recovery, and no reset or recovery path is added | The operation and interface, current-password confirmation or re-authentication, session revocation on change, audit, validation, error responses, and the change's placement in the API and UI |
| A server administrator may revoke and restore a private channel creator's access (ADR 0002; Q10, R4); the revoke power does not apply while the creator counts as a server administrator, and instance-administrator status is separate authority conditioned on membership (ADR 0012; ADR 0008; ADR 0010) | The non-revocable-access rule applies to a creator who is a member instance administrator; a non-member instance administrator is outside the rule and gains no access | The creator's status-loss transition and every other Q10 and R4 edge (ADR 0012, unchanged) |

Everything else the earlier records left open stays open exactly as they recorded it, including the password
hashing parameters and stored format, rate-limit settings, audit storage and retention, administrator credential
and session actions (A19), how further instance administrators are appointed or removed, further
instance-administrator permissions, and federation.

## Options considered

### Password change: no self-service change, known-password change, or a reset flow

Leaving password change undecided means a user cannot rotate a credential they still know, and v1 offers no
administrator reset, so the only route would be an operator action outside the product that ADR 0012 did not
approve. A full self-service reset needs an out-of-band identity channel — typically email — that ADR 0012
excluded and ADR 0003 left open. Known-password change was chosen: it uses only the credential the user already
possesses, needs no new channel, and does not weaken the rule that a lost password is unrecoverable. The cost is a
new authenticated state-changing operation, a decision about what happens to live sessions, and a policy for
whatever confirmation step the specification chooses.

### Private-channel rule: any instance administrator, ladder administrators only, or member instance administrators

Applying the rule to any instance administrator would let a non-member see or manage a server's private channel,
which contradicts ADR 0010's membership condition. Restricting it to holders of the Administrator ladder position
would contradict ADR 0008, ADR 0010, and ADR 0012, which make a member instance administrator a server
administrator. Covering member instance administrators was chosen: it follows the existing membership-conditioned
status, keeps non-members out, and grants no new authority. The cost is that the creator's protection ends when
either source of administrator status ends, and the transition at that moment remains to be specified.

## Consequences

Easier:

- A user who knows a password can rotate it without waiting for a recovery feature v1 does not have.
- The support story distinguishes a known-password change from a lost-password case, so the latter stays an
  acknowledged gap rather than an accidental promise.
- The private-channel rule is unambiguous for both sources of server-administrator status, and the two records
  that establish them no longer need to be read against each other to answer the creator-revocation question.

Harder:

- A new authenticated state-changing operation enters the credential surface, and its confirmation, validation,
  and error behaviour must be specified and tested.
- The session-revocation question now has a concrete trigger: a password change while other sessions are live.
- `02-authentication-and-sessions.md` A15 and ADR 0003's open item still read as open until the separately
  approved reconciliation pass, so a reader who stops at those documents will not see this decision.

Adopted improvements, approved with these answers:

- A signed-in account may change a password it knows in version 1.
- The non-revocable private-channel access rule covers a creator who is a member instance administrator.

Prerequisites before implementing the affected areas:

- The password-change operation, its confirmation or re-authentication step, its validation and error responses,
  and its session-revocation behaviour must be specified with area 2 before credential change is implemented.
- The private-channel rule is already a prerequisite of ADR 0012 for authorization and private-channel access;
  the creator's status-loss transition stays open with Q10 and R4.

Deferred:

- Self-service password reset and self-service account recovery (ADR 0012, unchanged).
- Administrator-initiated credential reset or session revocation (ADR 0003, unchanged; A19).
- Federation, runtime plugins, file uploads, horizontal scaling, and GitLab SSO (ADR 0001, unchanged).

Not decided by this record; do not infer it from it:

- The password-change operation's API method, path, request and response shape, user-interface placement, and
  whether it is a dedicated operation or part of an account update.
- Whether the current password must be re-entered, whether the account is re-authenticated, whether the CSRF token
  alone is the confirmation, and how a wrong current password is reported.
- Whether a successful change revokes other sessions, the current session, or none; whether re-authentication is
  required; and how concurrent sessions are treated.
- Whether a password change is audited, and audit storage, retention, readers, and field set.
- Any validation beyond ADR 0012's Argon2id and 12–128 character policy, and the wording of errors.
- The creator's behaviour when administrator status is lost, and every other private-channel edge ADR 0012 left
  open.
