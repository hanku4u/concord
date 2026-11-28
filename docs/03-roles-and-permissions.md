---
status: proposed
description: Defines Concord's confirmed first-release authorization model — one ordered role ladder per server, separate instance-administrator authority, administrator invariants, audited administrator access, and confirmed actions — and records the role catalogue, privilege management, overrides, private-channel edges, and live-connection mechanics still open.
---

# 03 Roles and permissions

## Purpose

This document covers area 3 of the planned specification set, "Roles and permissions". It defines the
authorization model the confirmed decisions already require: one ordered role ladder per server, the
administrator invariants, the resource and actor vocabulary, and the scope and enforcement rules for every
action whose authority is confirmed. It also records, as explicitly open, every authorization policy the
confirmed decisions do not settle.

It builds on ADR 0001 (architecture), ADR 0002 (domain decisions), ADR 0003 to ADR 0006 (authentication
security), ADR 0007 (highest role counts as administrator), ADR 0008 (two-role ladder, instance-administrator
server status, and private-channel grant clearing), ADR 0009 (instance-administrator server recovery), ADR 0010
(instance-administrator membership, the deletion ledger exception, and delivery-time authorization), ADR 0011
(audited administrator content access, the direct-message access disclosure, invitation-code secrecy, and safe
Markdown), ADR 0012 (separate instance-administrator server authority, appointment by any Administrator, the
all-administrator rule over creator revocation, and the 30-second WebSocket session revalidation), ADR 0013
(a signed-in known-password change, and the non-revocable-creator rule covering a member instance
administrator), ADR 0014 (durable audit records, prompt closure of a revoked or ended session's WebSocket
beside the separate resource-authorization effect, a trusted-proxy-derived rate-limit source, high-entropy
invitation codes stored as digests, and delegated engineering choices within approved constraints),
`01-product-domain.md` (product and domain), and `02-authentication-and-sessions.md` (authentication and
sessions). It contradicts none of them. Where `02-authentication-and-sessions.md` leaves session lifetime,
cookie settings, origin configuration, or the enforcement of WebSocket revalidation open, this document
references those questions and does not presume their answers. Message-level authorization after
authentication belongs here, as `02-authentication-and-sessions.md` records.

This document is reconciled with ADR 0012, ADR 0013, ADR 0014, and ADR 0015. ADR 0012 and ADR 0013 settle the
instance-administrator status representation, the appointment authority, and the private-channel
creator-revocation conflict, which earlier drafts of this document recorded as open. ADR 0014 settles audit
durability, the connection effect of a revoked or ended session as distinct from a lost resource
authorization, the trusted-proxy source rule for rate limits, and the digest storage form of invitation codes;
it also delegates the mechanism for a fixed property within its stated constraints without deciding any
product, security, authority, or policy question. ADR 0015 settles server-administrator demotion, the
operator-run instance-administrator lifecycle, the known-password change's session effect, and the audit
write coupling, and delegates the invitation encoding and safe default rate-limit thresholds within the
confirmed properties. The open questions below now cover only what the records leave open. The reconciliation
changes no question's answer and no other document's status.

This document authorizes no implementation. The role catalogue, privilege management, overrides,
private-channel authorization, the remaining live-connection mechanics beyond ADR 0014's fixed closure rule,
and the audit record's storage, retention, readers, and full field set must be specified before the affected
authorization code is written, so the open questions below block implementation rather than decorate it. The
mechanism chosen for a property ADR 0014 delegates — for example, how concurrent invariant checks are
serialized — is an implementation decision within the confirmed requirement, recorded with the implementation
(ADR 0014), not an answer to an open question.

### How statements are classified

Every statement is one of three things:

- **Confirmed** — a requirement the user has approved, recorded in ADR 0001, ADR 0002, ADR 0003 to ADR 0014,
  `01-product-domain.md`, or `02-authentication-and-sessions.md`. Quoted or closely paraphrased, with the
  source.
- **Derived** — a consequence that follows necessarily from a confirmed decision, such as an enforcement
  implication or the way two confirmed rules compose. A derived statement is not a separate policy choice and
  is marked as derived where it appears; if the user rejects a derivation, the confirmed decision it cites
  governs. R1–R6 cannot contradict a derived statement without superseding the decision it follows from.
- **Open** — deliberately not decided, marked `R<n>` and repeated in "Open questions". Only the user answers
  these.

This document makes no policy proposals. The derived consequences are the enforcement implications of the
confirmed decisions, not new authority; where a choice remains, it is listed as open rather than guessed.

## Confirmed requirements

### The role ladder

- Each server has exactly one ordered ladder of roles. A role includes every permission granted to the roles
  below it on the ladder, whether or not those lower roles are assigned to any member. A permission check
  resolves against a position on the ladder, not against a set of independently assigned roles (ADR 0001).
- The first-release ladder has exactly two positions: **Member**, the lowest, and **Administrator**, the
  highest. Administrator counts as a server administrator; Member does not itself count (ADR 0007; ADR 0008).
  Administrator remains the highest and only administrator-counting ladder position, and the ladder still has
  exactly two positions (ADR 0012). Administrator includes every permission granted to Member, whether or not
  Member is assigned. The creating instance administrator automatically becomes a member and holds
  Administrator from creation, so the creator is an administrator from creation (ADR 0002; ADR 0008).
- A member other than the creator reaches the administrator-counting ladder position, Administrator, by
  appointment. Any member holding the Administrator position may appoint another server member as a server
  administrator, with no instance administrator, higher role, or separate authority required and no approval
  elsewhere (ADR 0012; ADR 0002). Because Administrator is the only administrator-counting ladder position, the
  appointment places the target at Administrator; a derived consequence of ADR 0012, and the mechanism that
  performs it is open (R2 below).
- Both positions' permissions beyond the confirmed member rights and administrator powers, whether every member
  must hold a position, ladder management, and whether permissions can be overridden are open (ADR 0008;
  `01-product-domain.md` Q11; R1–R3 below).
- Instance-administrator server status is **separate authority evaluated beside the ladder**, conditioned on a
  current membership (ADR 0012). It is not the Administrator position, it does not depend on holding it, and
  holding Administrator changes nothing about the status (ADR 0012). An account that holds
  instance-administrator authority and a current membership in a server is a server administrator there, with
  the confirmed administrator powers, automatically and without a per-server appointment (ADR 0008; ADR 0010;
  ADR 0012). Membership is a condition on the authority, not a replacement for it. A non-member instance
  administrator is not a server administrator there and gains no access to the server's channels, messages,
  history, membership, or channel grants; it retains the recovery capability below (ADR 0010). Whether
  instance administrators hold further permissions beyond the confirmed powers remains open, and R6 owns that
  question (ADR 0012; `01-product-domain.md` Q6; R6 below).
- Instance administrator is a deployment-wide authority. The first holder is created by the operator-run
  command-line setup action (ADR 0012; ADR 0003), and every later appointment to or removal from the authority
  is the same kind of operator-run command-line action, not an in-product operation by another administrator
  and not a side effect of registration (ADR 0015). Removal is subject to the member-administrator invariant:
  where the account is the only administrator who is a current member of a server, removal is refused until
  another member administrator exists (ADR 0015). The commands' names, flags, prompts, credential input,
  packaging, re-run behaviour, account identification, live-versus-stopped operation, whether removal ends the
  account's sessions, and their audit remain open (`02-authentication-and-sessions.md` A10, A19; ADR 0015). Its
  member server-administrator status is separate authority beside the ladder, not a ladder position (ADR 0012).

### Server administrators and the member-administrator invariant

- **Administrator** is the highest position on every server's ladder and counts as a server administrator;
  **Member** is below it and does not itself count (ADR 0008). A member holding Administrator is a server
  administrator for every confirmed administrator action, whatever else Administrator grants.
- The creator holds Administrator from creation, so every server has at least one administrator who is a member
  from its first instant. The member-administrator invariant is therefore satisfiable by this mapping alone;
  enforcing the invariant is unchanged (ADR 0008; ADR 0007; ADR 0002; ADR 0010).
- An account that holds instance-administrator authority and a current membership in a server is a server
  administrator there, with the confirmed administrator powers, automatically and without a per-server
  appointment (ADR 0008; ADR 0010). A non-member instance administrator is not a server administrator there and
  gains no server content access; its only server capability is the recovery guarantee below. The status is
  separate authority evaluated beside the ladder, not the Administrator position (ADR 0012). Whether instance
  administrators hold further permissions beyond the confirmed powers is open (R6 below).
- An instance administrator can always restore at least one server administrator to a server that has none, from
  inside the product, without an existing server administrator or a per-server appointment, including in a server
  the actor does not belong to (ADR 0009; ADR 0010). This is recovery defence in depth for a state that arises
  despite the invariant; it does not relax the invariant's refusal rule. Exercising recovery does not by itself
  grant server content access or membership to the acting account. The recovery mechanism, which account receives
  the restored authority, and what recovery leaves behind are open (R2 below). A recovery action is audited with
  the acting account, the affected server, the action, and the time, without copying content; the record's
  storage, retention, readers, and further fields remain open (ADR 0011; R6 below).
- Any member holding the Administrator position may appoint another server member as a server administrator
  (ADR 0012). No instance administrator, higher role, or separate authority is required, and an appointment needs
  no approval elsewhere (ADR 0012). A member instance administrator already holds the confirmed administrator
  powers, including appointment, and that path is unchanged (ADR 0010; ADR 0012). A server administrator may
  also demote a member from Administrator to Member. Demotion keeps the membership, removes the Administrator
  position, and is refused when it would leave the server without at least one administrator who is a current
  member; it is neither removal from the server nor leaving (ADR 0002; ADR 0015). The mechanism for appointment
  and demotion — the operation, its interface, whether the target accepts or is consulted, its authorization
  check, confirmation, audit, and the response when a target is not a member — is open, as are role removal and
  every hierarchy restriction except administrator-to-administrator removal (R2 below; ADR 0002; ADR 0012;
  ADR 0015).
- Only server administrators may remove members from a server, without providing a reason, subject to the
  member-administrator invariant. This is confirmed for a ladder Administrator and for a member instance
  administrator; a non-member instance administrator cannot exercise it (ADR 0010). A server administrator may
  remove another server administrator when at least one member administrator remains. Leaving is a member's own
  departure, not removal (ADR 0002).
- A server must never exist with zero member administrators. Leaving, removal from the server, role removal, or
  demotion that would leave zero member administrators is refused until another member administrator is
  appointed. Any operation that would leave zero member administrators must not succeed;
  recovery does not relax this rule (ADR 0002; ADR 0009; ADR 0010). A member instance administrator is a member
  and an administrator and can satisfy the requirement; a non-member instance administrator never can
  (ADR 0012). Which accounts count as member administrators is fixed by ADR 0010 and ADR 0012; when and how
  the check is performed, including the mechanism that prevents two concurrent operations from both succeeding,
  is an implementation decision within the requirement (ADR 0014). What happens when an account loses
  instance-administrator authority while it is the sole member administrator remains R6's (ADR 0010).

### Membership, departure, and rejoin

- Membership is the relationship between one account and one server. It grants access to the server and,
  subject to channel visibility, its channels, plus the first-release right to create channels there
  (`01-product-domain.md`, "Membership and invitation").
- An account may join multiple servers and holds at most one membership per server (ADR 0002).
- Joining an existing server is invitation-only, except for the creator's automatic membership at server
  creation. Registration never creates a membership (ADR 0002; `01-product-domain.md`).
- Leaving or removal from a server retains existing messages. Rejoining requires a new invitation and starts
  with Member, the default member role; Member's permissions are open (ADR 0008; `01-product-domain.md` Q11;
  R1 below). Direct messages are unaffected by server membership changes (ADR 0002).

### Channels and private channels

- A server must contain at least one channel for its entire existence. Creation supplies the first channel,
  named by the creator. Deleting the last channel is refused (ADR 0002).
- Every member of a server may create a channel in that server in the first release, including a private
  channel; `01-product-domain.md` records that area 3 does not remove that right. An account that is not a
  member may not create a channel there, including a non-member instance administrator, which gains no server
  content access (ADR 0002; ADR 0010; `01-product-domain.md`, "Channel").
- Non-private channels are visible to all server members, and every server member can send messages there in
  the first release (ADR 0002).
- A private channel is visible to its creator, to server members explicitly added to it, and to all server
  administrators; a member instance administrator counts here as a server administrator, and a non-member
  instance administrator does not (ADR 0002; ADR 0010). A creator who counts as a server administrator —
  through the Administrator position, member instance-administrator authority, or both — also sees every
  private channel by that status, and the channel-specific revoke power cannot remove that access for as long
  as the status holds. That is a limit on the revoke power, not a promise that no membership or status change
  can ever affect visibility; the effect of losing membership or administrator status is open (R4 below;
  ADR 0012; ADR 0013).
- **The all-administrator rule wins over creator revocation.** Every server administrator can see every private
  channel, so a creator cannot have access revoked while the creator counts as a server administrator: the
  revocation would either contradict that visibility or be a no-op, and the revoke power does not apply to such
  a creator for as long as the status holds (ADR 0012). The status has two sources in the first release, the
  Administrator position and membership-conditioned instance-administrator authority, and both are covered;
  ADR 0013 confirms the member instance administrator case. For a creator who does not count as a server
  administrator, revocation is the confirmed ordinary case (ADR 0002). What happens if the creator loses
  administrator status, whether revocation becomes available at that instant, and every other Q10 and R4 edge
  remain open (R4 below; ADR 0012; ADR 0013).
- The creator may add or remove members of a private channel while they have access; server administrators may
  do so regardless; a non-member instance administrator cannot (ADR 0002; ADR 0010).
- An explicit private-channel access grant held by an added member is cleared when that member leaves the server
  and rejoins; rejoining does not restore it, and the member must be added again by the creator while they have
  access or by a server administrator (ADR 0008). Whether removal followed by rejoin clears it, the exact
  instant it is cleared, and the creator's own entitlement after leaving and rejoining are open (R4 below).
- A server administrator may revoke a creator's access to a private channel and restore it, except that the
  revoke power does not apply to a creator who counts as a server administrator (ADR 0012; ADR 0013). A member
  instance administrator holds the restore power and, where it applies, the revoke power; a non-member instance
  administrator holds neither (ADR 0010). Restoration returns management. While access is revoked, the creator
  cannot manage the channel (ADR 0002); that state cannot arise for an administrator-creator while their status
  holds (ADR 0012).
- Everyone who can see a private channel can send messages there (ADR 0002).
- When the creator leaves the server, server administrators control the channel collectively; a member instance
  administrator participates by administrator status and a non-member instance administrator does not. No
  automatic transfer to a specific individual is required (ADR 0002; ADR 0010).
- A new server administrator may be appointed when one is needed, and any member holding Administrator may make
  that appointment (ADR 0012). On the ladder, Administrator is the only position that counts as a server
  administrator and Member does not; separately, an instance administrator counts where it holds a current
  membership, as separate authority beside the ladder (ADR 0008; ADR 0010; ADR 0012). The appointment mechanism,
  what happens if the creator loses Administrator, and the remaining instance-administrator permission questions
  are open (R2, R4, R6 below).
- Channel naming constraints, ordering, first-channel visibility, and who may rename or delete a channel other
  than the last are open (`01-product-domain.md` Q9, Q10). They are not decided here.

### Invitations

- Any server member may issue invitations in the first release; whether that remains the long-term policy is
  open (`01-product-domain.md` Q7). This is a confirmed first-release right and area 3 does not remove it.
- A server invitation is single-use and is valid before 24 hours from issuance and invalid at exactly that
  instant and after (ADR 0002). The code is an unguessable single-use secret generated at high entropy from a
  cryptographically secure random source and stored only as a digest, never verbatim; acceptance verifies the
  presented code against the stored digest (ADR 0011; ADR 0014). Acceptance attempts are rate limited in a
  domain separate from registration and sign-in, and the source a limit is keyed on is established through the
  deployment's configured trusted proxy chain rather than the socket address or an unvalidated client header
  (ADR 0011; ADR 0014). The code never appears in a log Concord writes, and a link may carry it only while logs
  and referrers stay clear of it (ADR 0011). The implementer chooses the code's exact encoding and safe default
  acceptance thresholds within those properties, subject to operator override (ADR 0015). Open: the entropy
  floor, length, digest algorithm, salting or peppering, lookup form, delivery mechanism, revocation, targeting,
  and the acceptance rate-limit windows, keying beyond the client source, configuration keys, and refusal
  response (`01-product-domain.md` Q7).

### Messages, history, and direct messages

- An author may edit and delete their own messages. Editing is allowed strictly before creation plus 24 hours
  and retains the previous version; an edit at or after that instant is refused. The UI must hide the edit
  affordance at and after 24 hours and API edits must error; the transport error representation is open
  (ADR 0002).
- Previous versions are visible only to server administrators for server messages and to instance
  administrators for direct messages; a member instance administrator holds the server-message power and a
  non-member instance administrator does not (ADR 0002; ADR 0010). A non-administrator author cannot view their
  own previous versions. History visibility grants no other access, including current server-channel content or
  edit or delete authority (ADR 0002). Each administrator view of previous versions is audited, naming the acting
  account, the message, the action, and the time without copying the version (ADR 0011); the record is durable
  (ADR 0014), while its storage, retention, readers, and further fields are open (R6 below).
- Server administrators may delete other members' server messages, including a member instance administrator; a
  non-member instance administrator cannot (ADR 0010). Each such deletion is audited, naming the acting account,
  the message, the action, and the time without copying the message body (ADR 0011); the record is durable
  (ADR 0014), while its storage, retention, readers, and further fields are open (R6 below). Whether other
  administrators may delete server messages, whether administrators may edit, and whether instance
  administrators may delete direct messages are open (`01-product-domain.md` Q13; R6 below).
- Any two registered accounts may start a 1:1 direct-message conversation, whether or not they share a server.
  No user blocking exists in the first release. Instance administrators may view current direct-message
  contents, and each such access is audited with the acting account, the conversation, the action, and the time
  without copying the conversation (ADR 0011); the record is durable (ADR 0014), while its storage, retention,
  readers, and further fields are open (R6 below). Users are told that instance administrators can access their
  direct messages (ADR 0011); the notice's placement, timing, and wording are open (R6 below). Conversation
  reuse, self-messaging, read state, and other administrator powers are open
  (ADR 0002; `01-product-domain.md` Q6, Q12).

### Instance administration

- Only instance administrators may create servers. The creating administrator automatically becomes a member,
  holds Administrator, and names the first channel (ADR 0002; ADR 0008).
- An instance may have multiple instance administrators. The first is established during deployment setup;
  the same operator-run command-line action appoints and removes further administrators, subject to the
  member-administrator invariant on removal (ADR 0003; ADR 0012; ADR 0015). The command's shape, account
  identification, live-versus-stopped operation, and whether removal ends sessions are open
  (`01-product-domain.md` Q6; `02-authentication-and-sessions.md` A10, A19).
- An instance administrator who is a current member of a server is a server administrator there, with the
  confirmed administrator powers, automatically and without a per-server appointment; a non-member instance
  administrator is not and gains no server content access (ADR 0008; ADR 0010). The status is separate authority
  evaluated beside the ladder, conditioned on membership and independent of holding Administrator (ADR 0012).
  Whether instance administrators hold further permissions beyond the confirmed powers is open (Q6; R6 below).
- An instance administrator can always restore at least one server administrator to a server that has none,
  from inside the product, without an existing server administrator or a per-server appointment, including in a
  server the actor does not belong to (ADR 0009; ADR 0010). Exercising recovery does not by itself grant server
  content access or membership. Which account receives the restored authority and what recovery leaves behind
  are open (Q6, Q11; R2 below); the recovery action is audited, while the record's storage, retention, readers,
  and further fields are open (ADR 0011; R6 below).
- What instance-administrator authority includes beyond server creation, viewing current direct-message
  contents, the membership-conditioned administrator powers, and the recovery capability is open
  (`01-product-domain.md` Q6). A non-member instance administrator has no server content access; the open
  question is which further permissions instance administrators hold in the servers where they are members
  (R6 below).

### Audited administrator access and direct-message disclosure

- Each of the following actions is audited (ADR 0011):
  - an instance administrator viewing the current contents of a direct-message conversation;
  - an administrator viewing previous versions of a message — a server administrator for a server message, an
    instance administrator for a direct message;
  - a server administrator deleting another member's server message;
  - an instance administrator exercising server recovery (ADR 0009; ADR 0010).
- An audit record names the acting account, the affected resource — the conversation, the message, or the
  server — the action, and the time. It identifies the access rather than copying the conversation, the
  message, the previous version, or other content, and it contains no credential or session value
  (ADR 0003; ADR 0011).
- The audit rule adds no authority. Whether an administrator may delete a direct message, whether an
  administrator may edit another account's message, what recovery leaves behind, and which account receives the
  restored authority remain open (`01-product-domain.md` Q6, Q13; R2, R6 below).
- Users are told that instance administrators can access their direct messages, and the notice must be
  available to an account before it relies on direct messages for privacy. Where it appears, when it is shown,
  and its exact wording are open (ADR 0011; R6 below).
- An audited action produces a durable audit record: it is written to durable storage that survives a restart
  of the process, not held only in memory, dropped as a best-effort log line, or emitted only to a stream an
  operator may not have collected (ADR 0014). The record is written as part of the audit action; if it cannot
  be written, the action fails and reports failure, so a completed audited action always has its record
  (ADR 0015).
- Audit storage technology, retention, readers, the full field set, whether refused attempts are recorded,
  whether the coupling is one database transaction or another atomic ordering, and whether audit coverage
  extends to further actions are open (`02-authentication-and-sessions.md` A18; R6 below). The requirement is
  not atomicity's mechanism but its effect: no completed action without its record (ADR 0015).

## Derived consequences

These statements are not separate user decisions. Each follows necessarily from a confirmed decision, and the
confirmed decision it cites governs if a derivation is disputed. They are listed here so that enforcement rules
are not mistaken for new policy, and R1–R6 cannot contradict them without superseding the source.

### Administrator status entails the confirmed powers

A ladder position that counts as a server administrator must carry the administrator actions the confirmed
decisions attach to that status: appointing and demoting server administrators, removing members, seeing any private channel
and managing its members, viewing previous versions of server messages, and deleting another member's server
messages (ADR 0002). ADR 0007 and ADR 0008 apply this to Administrator explicitly. A mapping that grants the
status to a position while withholding a confirmed administrator power would contradict ADR 0002.

Because a higher position includes every permission granted below it (ADR 0001), Administrator carries every
permission granted anywhere on the ladder, including those administrator powers (ADR 0007; ADR 0008).

Instance-administrator status is a second source of server-administrator counting: an instance administrator
that holds a current membership is a server administrator there with every confirmed administrator power, and
one that does not is not (ADR 0010). The status is separate authority evaluated beside the ladder, not the
Administrator position, and it does not depend on holding that position (ADR 0012). ADR 0012 leaves further
instance-administrator permissions open. This derived rule applies to both sources, because any account counted
as a server administrator must carry the confirmed powers; it does not settle the further-permission question
(R6 below).

### Administrator-only actions require administrator status

Conversely, a position that is granted an action the confirmed decisions reserve to server administrators must
count as a server administrator; otherwise the "only server administrators" wording would be contradicted. A
catalogue that gave a non-administrator position the power to remove members, for example, would either make
that position an administrator-counting one or contradict ADR 0002. R1 must map the catalogue so that the two
statements agree.

### An audit obligation records an access without enlarging it

The audit rule attaches to administrator powers the confirmed decisions already grant: viewing current
direct-message contents, viewing previous versions, deleting another member's server message, and exercising
recovery (ADR 0011). It creates no permission, grants no server content access to a non-member instance
administrator, and does not let a non-administrator author read their own previous versions. An implementation
that treated the obligation as authority, or that copied content into the record to satisfy it, would contradict
ADR 0011 and ADR 0002. Durability (ADR 0014) requires the record to be written to durable storage, but it
changes neither what the record may contain nor who may perform the access; an in-memory buffer or a
best-effort log line would not satisfy it.

### First-release member rights are floors

The confirmed decisions establish these rights for every server member, or for every account that can see the
resource, independently of which position they hold:

- Create a channel in the server, including a private channel (ADR 0002).
- Issue an invitation for the server (ADR 0002, first release).
- View non-private channels and send messages there (ADR 0002).
- Send messages in any private channel the account can see (ADR 0002).
- Edit and delete messages the account authored, in a channel or a direct-message conversation, within the
  confirmed rules (ADR 0002).

A role catalogue or override design may add capabilities, but it may not remove one of these rights without
superseding the decision that grants it. In particular, a catalogue whose lowest position lacks channel
creation, invitation issuance, or non-private posting would contradict ADR 0002, and `01-product-domain.md`
records that area 3 does not remove the channel-creation right.

Whether these rights are represented as permissions granted at the lowest ladder position or as baseline
member rights outside the ladder is open (R1). Either representation must produce the same confirmed outcome.

### Instance-administrator status is a second source of server-administrator status

Being a server administrator does not make an account an instance administrator. Separately, an instance
administrator that holds a current membership in a server is a server administrator there, and one that does not
is not and has no server content access (ADR 0010). The two sources are independent: instance-administrator
status is separate authority beside the ladder and does not depend on holding Administrator (ADR 0012). The
membership-conditioned counting is confirmed by ADR 0010 and the separation by ADR 0012; further
instance-administrator permissions stay open (`01-product-domain.md`, "Role ladder"; ADR 0002; ADR 0008;
ADR 0010; ADR 0012).

## Vocabulary

### Actors

| Term | Meaning |
| --- | --- |
| **Visitor** | A client with no valid session. Authentication of visitors belongs to `02-authentication-and-sessions.md`; a visitor is not an authorization actor for server or channel actions. |
| **Account** | An authenticated local identity on one instance. Every authorization decision starts from the account the session names. |
| **Server member** | An account holding a current membership in the server. Membership is what grants access to the server and its non-private channels. |
| **Ladder position holder** | A member at a position on a server's ordered ladder; whether a member may hold more than one position is open (R1). A higher position includes every permission granted at every lower position, assigned or not. |
| **Server administrator** | An account holding Administrator on the server, or an instance administrator that holds a current membership there. The two are independent sources; instance-administrator status is separate authority evaluated beside the ladder and does not depend on holding Administrator (ADR 0012). A non-member instance administrator is not a server administrator and has no server content access. |
| **Instance administrator** | An account holding the deployment-wide authority described in ADR 0002, ADR 0008, and `01-product-domain.md`; it is separate authority, not a ladder position (ADR 0012). It counts as a server administrator on the servers where it holds a current membership (ADR 0010). |
| **Author** | The account that created a message. |
| **Conversation participant** | An account taking part in a 1:1 direct-message conversation. |
| **Target** | The account a membership, role, or access action concerns, which may be the acting account itself. |

### Resources

| Term | Meaning |
| --- | --- |
| **Instance** | The deployment boundary. Every resource and every authority in this document is instance-qualified. |
| **Server** | A private container with a member roster, at least one channel, and one ordered role ladder. |
| **Membership** | The relationship between one account and one server; at most one per account and server. |
| **Role position** | One of the two first-release positions, Member or Administrator. Administrator carries the permissions of Member and counts as a server administrator; Member does not (ADR 0008). |
| **Channel** | A named text conversation inside one server, either non-private or private. |
| **Private-channel access grant** | The record that lets a specific server member see and send in a private channel, separately from the creator's and server administrators' confirmed access. |
| **Invitation** | A single-use, time-limited token that admits one account to one server. |
| **Message** | A text body authored by one account in one channel or direct-message conversation. |
| **Message version history** | Previous versions of an edited message, visible only under the confirmed administrator rules. |
| **Direct-message conversation** | A 1:1 conversation on one instance. |
| **WebSocket connection** | An authenticated real-time connection. Authentication happens during the handshake; every delivered event is authorized against current state immediately before delivery (ADR 0010), with R5 and area 4 owning any further checkpoint, timing, or reporting rule. |

In this document, a **server message** is a message posted in a server channel, private or non-private. A
**direct message** is a message posted in a direct-message conversation.

### Action vocabulary

The matrix below uses these verbs: **create**, **view**, **send**, **edit**, **delete**, **manage** (add or
remove private-channel members), **issue**, **accept**, **appoint**, **remove**, **leave**, **revoke**, and
**restore**. A verb used in the matrix is not a permission name; the permission catalogue and its names are
R1's.

The fact that an action does not appear in the matrix does not authorize it. The default for an action the
confirmed decisions do not mention is open (R6).

## Authorization model

### Scope

Authorization decisions are made at one of five scopes, always within one instance:

- **Instance scope** — authority that is deployment-wide: creating a server and viewing current direct-message
  contents. The actor and the resource must belong to the same instance.
- **Server scope** — actions on a server or its roster: viewing the server, creating a channel, issuing an
  invitation, appointing an administrator, removing a member, leaving, and changing a role position.
- **Channel scope** — actions on one channel: viewing, sending, managing private-channel access, renaming, and
  deleting.
- **Message scope** — actions on one message: editing, deleting, and viewing its previous versions.
- **Conversation scope** — actions on one direct-message conversation: reading current contents, sending, and
  viewing previous versions.

A WebSocket connection adds no authority of its own. It is authenticated during the handshake by the session
cookie, with no separate ticket (ADR 0006; ADR 0012; `02-authentication-and-sessions.md`), and every message or
event it carries is subject to authorization at the scope of the resource it concerns. Every delivered event is
authorized against current state immediately before delivery (ADR 0010); a subscription check, if one exists, is
not sufficient on its own. An open connection's session is also revalidated against current session state at
least every 30 seconds (ADR 0012), which is a session safety net beside the per-event authorization and not an
authorization timing bound. When the session is revoked or ended, every open connection authenticated by it is
closed without waiting for the next revalidation, and every stream on it ends; that is a session decision
(ADR 0014). A lost resource authorization is different: delivery stops for that resource's events while the
connection stays open and unaffected streams, including direct messages, continue (ADR 0010; ADR 0014). Any
additional checkpoint, authorization timing bound, invalidation mechanism, reconnect re-evaluation, or refusal
reporting is R5, and the propagation mechanism and close code for a revoked session's connection remain A23's.

### Decision inputs

A check at any scope evaluates at least:

1. The authenticated account the session names (ADR 0003; `02-authentication-and-sessions.md`).
2. The instance of the account and the instance of the resource. A session from one instance authenticates
   nothing on another (ADR 0003; `02-authentication-and-sessions.md` P17).
3. Whether the account holds a current membership in the server, where membership is required.
4. The account's current position on the server's ladder, where a ladder permission applies.
5. Whether the account currently counts as a server administrator under ADR 0007, ADR 0008, ADR 0010, and
   ADR 0012, where administrator status is required. The two sources — the Administrator position and
   membership-conditioned instance-administrator authority — are independent and both are evaluated, and the
   instance-administrator source includes the membership condition (ADR 0012).
6. Whether the account currently counts as an instance administrator, where instance authority is required.
7. For a private channel, whether the account is the creator with access, an explicitly added member, or a
   server administrator.
8. For a message, whether the account is the author, and for an edit, the message's age against the 24-hour
   boundary.
9. For a direct message, whether the account is one of the two participants.
10. Resource state that the confirmed decisions make part of the decision: the number of remaining channels,
    and the number of remaining administrators who are current members.

### Ladder evaluation

1. A capability check at position `P` passes when the capability is granted at `P` or at any position below
   `P` (ADR 0001).
2. A lower position contributes its permissions even when no member holds it (ADR 0001).
3. A member holding a higher position passes checks for every capability granted at a lower position; the
   member need not hold the lower position (ADR 0001).
4. A member at a lower position does not pass a check for a capability granted only at a higher position
   (ADR 0001).
5. A check is made against the member's current position, not against a historical assignment. A position
   change takes effect for subsequent checks; the live-connection question is R5.
6. Whether a member may hold more than one position, whether every member must hold one, and how multiple
   positions would combine if allowed, are open (R1, R2).
7. Whether an override can change the result of steps 1 to 5 is open (R3).

### Administrator status

Server-administrator status is the authority to perform the administrator actions the confirmed decisions name:
appointing server administrators, removing members, seeing any private channel and managing its members,
viewing previous versions of server messages, and deleting another member's server messages. The highest
position on every server's ladder, Administrator, always carries the status (ADR 0007; ADR 0008), and Member
does not. An instance administrator that holds a current membership also carries the status there, automatically
and with the same powers; one that does not is not a server administrator and gains no server content access
(ADR 0010). Instance-administrator status is separate authority evaluated beside the ladder, not the
Administrator position, and holding Administrator changes nothing about it (ADR 0012). Whether instance
administrators hold further permissions beyond the confirmed powers is open (R6; `01-product-domain.md` Q6).

The enforcement implications — that the status entails the confirmed powers, and that a position granted an
administrator-only action must count as an administrator — are derived consequences above.

### Current state and denial

These enforcement rules follow from the confirmed decisions and the architecture; they do not create authority
the confirmed decisions withhold.

- Every check reads the actor's current membership, position, and administrator status. A removed member or a
  demoted member fails a check that their former state would have passed. Every delivered event is authorized
  against current state immediately before delivery (ADR 0010), and an open connection's session is revalidated
  at least every 30 seconds (ADR 0012); any additional authorization timing bound, invalidation mechanism, or
  reconnect re-evaluation is R5. When the session itself is revoked or ended, its connections are closed
  without waiting for that revalidation, while a lost resource authorization only filters that resource
  (ADR 0014).
- A denied action changes no state. `01-product-domain.md` journey 8 records that refused actions are refused
  without changing state; this applies to every denial in the matrix.
- A denial is decided by the backend. Hiding or showing a control in the frontend is not an authorization
  decision, and a direct request that bypasses the frontend is refused by the same rule.
- Which error identifier a denial returns is confirmed only where `01-product-domain.md` names one. For other
  denials, the domain error is not named yet; naming it is open, and its transport belongs to area 5.

## Scope and enforcement matrix

The matrix lists the actions whose authority the confirmed decisions settle. "Administrator" means a server
administrator: a member holding Administrator, or an instance administrator that holds a current membership
there (ADR 0010; ADR 0012). "Member" means a current server member. Rows marked **open** record an action whose
authority is not decided; they are not permissions. A row that says "a server administrator" includes a member
instance administrator; a non-member instance administrator is not one and has no server content access. Its
only server capability is the recovery row below. Rows whose refusal depends on the member-administrator
invariant are confirmed only where the invariant binds; a non-member instance administrator never satisfies it
(ADR 0012). Instance-administrator server status is separate authority beside the ladder (ADR 0012); whether
instance administrators hold further permissions remains open (R6). Where the confirmed decisions audit an
action (ADR 0011), the audit record is part of the action's confirmed handling: it is durable (ADR 0014),
names the actor, the affected resource, the action, and the time and copies no content, while its storage,
retention, readers, and further fields remain open (R6).

### Instance and server actions

| Action | Confirmed authority | Scope and check | Confirmed refusal | Status |
| --- | --- | --- | --- | --- |
| Create a server | Instance administrator | Instance; actor is an instance administrator on the resource's instance | `ServerCreationForbidden` | Confirmed |
| Become a member at creation | The creating instance administrator | Server; creation grants membership automatically | None | Confirmed |
| Hold Administrator at creation | The creator | Server; creation assigns Administrator, which counts as a server administrator (ADR 0008) | None | Confirmed |
| Count as a server administrator as an instance administrator | An instance administrator that is a current member | Server; current membership and instance-administrator authority; automatic, without a per-server appointment (ADR 0010); separate authority beside the ladder, independent of holding Administrator (ADR 0012) | A non-member is not a server administrator and gains no server content access (`NotAMember` for content actions) | Membership condition and counting confirmed; representation fixed as separate authority (ADR 0012); further permissions open (R6) |
| Recover a server with no administrators | An instance administrator, member or not | Server; restore at least one server administrator to a server with none, without an existing administrator or per-server appointment (ADR 0009; ADR 0010); recovery grants no membership or content access by itself; the action is audited (ADR 0011) | Not named | Guarantee and no-content-access consequence confirmed; mechanism R2; audit durable (ADR 0014); storage, retention, readers, and further fields R6 |
| View or operate a server | A current member | Server; current membership; a non-member instance administrator is not a member and gains no access (ADR 0010) | `NotAMember` for any non-member, including a non-member instance administrator | Confirmed |
| Appoint a server administrator | Any member holding the Administrator position; a member instance administrator already holds the confirmed powers including appointment | Server; actor holds Administrator, or actor counts as a server administrator through membership-conditioned instance authority; target is a member (ADR 0012) | Not named | Authority confirmed (ADR 0012); mechanism R2 |
| Remove a member | Any server administrator, including a member instance administrator; target is a member | Server; administrator status of actor; at least one member administrator remains | `MemberRemovalForbidden`; `ServerRequiresAdministrator` when it would leave zero member administrators | Confirmed |
| Remove another server administrator | Any server administrator, including a member instance administrator | Server; at least one member administrator remains after the action | `ServerRequiresAdministrator` when it would leave zero member administrators | Confirmed |
| Leave a server | The member themselves | Server; actor is the target; at least one member administrator remains | `ServerRequiresAdministrator` when it would leave zero member administrators | Confirmed |
| Demote a member from Administrator to Member | Any member holding Administrator, including a member instance administrator | Server; actor holds Administrator or counts as a server administrator through membership-conditioned instance authority; demotion keeps the membership; at least one member administrator remains (ADR 0015) | `ServerRequiresAdministrator` when it would leave zero member administrators | Authority confirmed (ADR 0015); invariant confirmed; mechanism R2 |
| Remove a member's position other than the confirmed demotion | Open | Server; refused if it would leave zero member administrators | `ServerRequiresAdministrator` | Other role-removal edges open; invariant confirmed |
| Change the ladder, role names, or permissions | Open | Server | Not named | R1, R2 |
| Read current server-channel content as an instance administrator | An instance administrator that is a current member | Server or channel; membership grants the content access; a non-member has none (ADR 0010) | `NotAMember` for a non-member | Confirmed for the membership case; no non-member access |
| Delete a server | Open | Server | Not named | `01-product-domain.md` Q5; not an authorization rule here |

### Channel actions

| Action | Confirmed authority | Scope and check | Confirmed refusal | Status |
| --- | --- | --- | --- | --- |
| Name the first channel at creation | The creator | Server; part of server creation | None | Confirmed |
| Create a channel, non-private or private | Any server member | Server; current membership; a non-member instance administrator is not a member and has no access (ADR 0010) | `NotAMember` for any non-member | Confirmed; area 3 does not remove it |
| View a non-private channel | Any server member | Channel; current membership; a non-member instance administrator is excluded (ADR 0010) | `NotAMember` for any non-member | Confirmed |
| Send in a non-private channel | Any server member | Channel; current membership; a non-member instance administrator is excluded (ADR 0010) | `NotAMember` for any non-member; channel-access denial identifier not named | Confirmed |
| Delete the last channel | No one | Server; refused when only one channel remains | `LastChannelDeletionForbidden` | Confirmed; the mechanism preventing two concurrent deletions from leaving zero is an implementation choice within the invariant (ADR 0014) |
| Rename or delete a channel other than the last | Open | Channel | Not named | `01-product-domain.md` Q9, Q10 |
| Create a private channel | Any server member | Server; current membership; a non-member instance administrator is excluded (ADR 0010) | `NotAMember` for any non-member | Confirmed |
| View a private channel | Its creator; an explicitly added member; a server administrator | Channel; creator, access grant, or administrator status; a member instance administrator counts as a server administrator and a non-member does not (ADR 0010); a creator who counts as a server administrator sees every private channel by that status, and the channel revoke power cannot remove that access while the status holds (ADR 0012; ADR 0013) | Not named | Confirmed |
| Send in a private channel | Everyone who can see it | Channel; the same check as viewing; a member instance administrator counts and a non-member does not (ADR 0010) | Not named | Confirmed |
| Add or remove a private-channel member | The creator while they have access; any server administrator regardless, including a member instance administrator | Channel; actor is creator-with-access or server administrator; target is a server member | Not named | Confirmed |
| Revoke the creator's access | Any server administrator, including a member instance administrator, for a creator who does not count as a server administrator; no one while the creator counts as one (ADR 0012) | Channel; administrator status; and the creator is not a server administrator | Not named | Confirmed; creator status-loss transition open (R4) |
| Restore the creator's access | Any server administrator, including a member instance administrator | Channel; administrator status; restoration returns management (ADR 0002) | Not named | Confirmed |
| Manage the channel while the creator's access is revoked | The creator is refused; any server administrator may, including a member instance administrator | Channel; creator access is revoked; administrator status. This state cannot arise for a creator who counts as a server administrator while the status holds (ADR 0012) | Not named | Confirmed |
| Manage the channel after the creator leaves the server | Server administrators collectively, including a member instance administrator | Channel; administrator status; no automatic transfer | None | Confirmed |
| Let an added member add or remove others | Open; not granted by the confirmed text | Channel | Not named | R4 |
| Let a non-member instance administrator see a private channel | No one; it gains no server content access | Channel; instance-administrator authority alone is insufficient (ADR 0010) | `NotAMember` | Confirmed |
| Keep a private-channel access grant across leave and rejoin | No one; the grant is cleared | Channel; leaving and rejoining clears an explicit access grant and the member must be added again (ADR 0008) | Not named | Confirmed; removal+rejoin, exact instant, creator entitlement open (R4) |

### Invitations and membership actions

| Action | Confirmed authority | Scope and check | Confirmed refusal | Status |
| --- | --- | --- | --- | --- |
| Issue an invitation | Any server member | Server; current membership; a non-member instance administrator is not a member and has no access (ADR 0010); the code is generated at high entropy from a cryptographically secure source, stored only as a digest, is single-use, and never appears in a log Concord writes (ADR 0011; ADR 0014) | `NotAMember` for any non-member | Confirmed for the first release; the code's encoding is the implementer's choice within the fixed properties (ADR 0015); entropy, length, digest algorithm, delivery, and revocation open (Q7) |
| Accept an invitation | Any authenticated account holding a valid, unused invitation | Invitation; before issuance plus 24 hours and unused; acceptance verifies the presented code against the stored digest and grants Member (ADR 0014) | `InvitationExpired`; `InvitationAlreadyUsed` | Confirmed; not role-based; the code is an unguessable single-use secret and acceptance is rate limited in a separate domain with its source established through the trusted proxy chain (ADR 0011; ADR 0014), with the encoding and safe default thresholds the implementer's choice within the fixed properties (ADR 0015) and the remaining rate-limit windows, keying, and configuration open (Q7) |
| Rejoin after leaving or removal | A new invitation; Member | Server; valid invitation; Member | Invitation errors | Confirmed; Member's permissions R1 |

A first-time member who joins by invitation receives Member (ADR 0008); Member's permissions are open (R1). An
account that already holds a membership in the server cannot gain a second one; what an acceptance attempt
returns in that case is open (`01-product-domain.md` Q7).

### Message, history, and direct-message actions

| Action | Confirmed authority | Scope and check | Confirmed refusal | Status |
| --- | --- | --- | --- | --- |
| Send a channel message | Whoever can see the channel | Channel; visibility | See channel rows | Confirmed |
| Edit one's own message strictly before 24 hours | The author | Message; authorship; age against the injected clock | `EditWindowExpired` at or after 24 hours | Confirmed |
| Delete one's own message | The author | Message; authorship | None | Confirmed; no time limit is stated for deletion |
| Edit another account's message | Open | Message | Not named | `01-product-domain.md` Q13 |
| Delete another member's server message | Any server administrator, including a member instance administrator | Server message; administrator status; the deletion is audited with actor, message, action, and time and without copying the body (ADR 0011) | Not named | Confirmed; a non-member instance administrator has no such power (ADR 0010); audit durable (ADR 0014); storage, retention, readers, and further fields R6 |
| Delete another server administrator's server message | Ambiguous in the confirmed text | Server message | Not named | Q13, R6 |
| Delete a server message as a non-member instance administrator | Refused | Server message; instance-administrator authority alone is insufficient (ADR 0010) | `NotAMember` | Confirmed; further instance-administrator permissions remain open (Q6; R6) |
| Delete a direct message as an instance administrator | Open | Direct message | Not named | `01-product-domain.md` Q13 |
| View current channel messages | Whoever can see the channel | Channel; visibility | See channel rows | Confirmed |
| View previous versions of a server message | Any server administrator, including a member instance administrator | Server message; administrator status; the view is audited with actor, message, action, and time and without copying the version (ADR 0011) | Not named | Confirmed; a non-member instance administrator has no such power (ADR 0010); audit durable (ADR 0014); storage, retention, readers, and further fields R6 |
| View previous versions of a direct message | An instance administrator | Direct message; instance-administrator status; the view is audited with actor, message, action, and time and without copying the version (ADR 0011) | Not named | Confirmed; audit durable (ADR 0014); storage, retention, readers, and further fields R6 |
| View one's own previous versions as a non-administrator author | Refused | Message; authorship alone is insufficient | Not named | Confirmed |
| Use history access to read current content or to edit or delete | Refused | Message; history access grants no other access | Not named | Confirmed |
| Read a deleted message or its previous versions from the active store | No one | Message; current content and all previous versions are unavailable to every actor's read path; Concord-controlled backups are the only approved exception | Not named | Confirmed (ADR 0002); no cache, replica, or event-log guarantee is approved |
| Start or take part in a 1:1 direct message | Any registered account; the conversation is 1:1 | Conversation; participation | Not named | Confirmed; reuse and self-messaging Q12 |
| View current direct-message contents | A participant; an instance administrator | Conversation; participation or instance-administrator status; each instance-administrator access is audited with actor, conversation, action, and time and without copying the conversation (ADR 0011) | Not named | Confirmed; audit durable (ADR 0014); storage, retention, readers, and further fields R6 |
| Block another account from a direct message | No one; no blocking exists in the first release | Conversation | Not applicable | Confirmed |

## Open decision groups

Each group is a set of questions only the user can answer, except where a confirmed requirement fixes the
property and ADR 0014 delegates the mechanism; those notes record the boundary between the approved property and
the implementer's choice and are not questions for the user. The numbering `R<n>` is local to this document and
is independent of `01-product-domain.md`'s `Q` numbers and `02-authentication-and-sessions.md`'s `A` numbers.

### R1 — Role catalogue

The first-release ladder is fixed by ADR 0008: exactly **Member**, the lowest, and **Administrator**, the
highest, with Administrator counting as a server administrator and Member not. A member other than the creator
reaches Administrator by appointment, and any member holding Administrator may appoint (ADR 0012). The rest of
the catalogue is open:

- Both positions' permissions beyond the confirmed member rights and administrator powers.
- Whether the confirmed every-member rights are baseline rights outside the ladder or permissions granted at
  Member. Either must satisfy the derived outcomes under "Derived consequences".
- Whether every member must hold a position, and whether a member may hold Administrator together with Member
  (ADR 0008 leaves the last question open).
- Ladder management: renaming, reordering, editing, and whether permissions can be overridden.
- Whether permissions are a fixed catalogue or can be added by a build-time extension (area 7).
- Instance-administrator server status is fixed and separate, so it adds no ladder question here: separate
  authority beside the ladder, conditioned on a current membership (ADR 0012), with a member counting as a
  server administrator with the confirmed powers and a non-member having no server content access (ADR 0010).
  Appointment to and removal from the authority are the operator-run command-line actions ADR 0015 fixes, with
  only the command mechanics open; whether that authority carries permissions beyond the confirmed powers is
  R6's question, and an answer there may widen the catalogue, but the question and its ownership stay in R6
  (ADR 0012; ADR 0015; R6 below).
- Whether a member with no assigned position, if that is allowed, still holds the confirmed every-member
  rights. The confirmed text says every member, so the answer cannot be "no" for those rights without
  contradicting ADR 0002.

The two-position ladder, the Administrator check, the separate membership-conditioned instance-administrator
check, and the confirmed every-member rights can be implemented already (ADR 0008; ADR 0007; ADR 0010;
ADR 0012; ADR 0001). R1 blocks the remaining catalogue and any permission check that names a permission not
already confirmed.

### R2 — Privilege management

How a member's position is assigned, changed, and removed, and how server-administrator status is granted and
withdrawn. Most of the entry and position rules are fixed, not open: a first-time member and a rejoining
member receive Member, and the creator receives Administrator (ADR 0008); any member holding Administrator may
appoint another server member, and a member instance administrator already holds the confirmed powers including
appointment (ADR 0012; ADR 0010); a server administrator may demote a member from Administrator to Member,
keeping the membership and refusing the demotion where it would leave no administrator who is a current member
(ADR 0015); instance-administrator server status is separate authority beside the ladder, conditioned on a
current membership, and needs no ladder position (ADR 0012), with appointment and removal by operator-run
command-line action (ADR 0015). The positions' remaining permissions are R1's. Further instance-administrator
permissions and the operator command's mechanics are R6's and area 2's. Open:

- The appointment mechanism: the operation, its interface, whether the appointment is immediate or accepted,
  its authorization check, audit, the response when the target is not a member, and whether any further path —
  a further ladder assignment rule, or an automatic rule not already fixed by ADR 0012 — conveys the
  Administrator position or server-administrator status beyond creation (ADR 0002), appointment by a member
  holding Administrator (ADR 0012), and the separate membership-conditioned instance-administrator authority
  (ADR 0012). That last source is fixed. Appointment is the confirmed route for a member other than the
  creator; whether an additional route exists is the open part, and the fixed instance-administrator source is
  not one.
- The recovery mechanism ADR 0009 requires: how an instance administrator restores at least one server
  administrator to a server that has none, the interface, which account receives the restored authority, how it
  is represented, and how it reaches a server the actor does not belong to. Exercising recovery grants no
  content access or membership by itself (ADR 0010). A recovery action is audited with the acting account, the
  affected server, the action, and the time, without copying content (ADR 0011); the record's storage, retention,
  readers, and further fields are R6's. The guarantee and the no-content-access consequence are confirmed; the
  mechanism is open.
- Who may change another member's position other than by the confirmed appointment or demotion: every server
  administrator, only an administrator above the target on the ladder, or a subset. The appointment and
  demotion authorities are fixed (ADR 0012; ADR 0015); this covers the remaining position changes.
  `01-product-domain.md` Q11 leaves role-hierarchy restrictions open.
- Demotion's operation and interface, whether the target is consulted, the confirmation step, its audit, and
  how a refusal is reported. The authority — a server administrator, without a higher authority — the result —
  the target keeps the membership and falls to Member — and the member-administrator bound are fixed (ADR 0002;
  ADR 0015).
- Role removal: what happens to a member whose position is removed. Whether they fall to Member, lose
  membership, or keep a position is open; the confirmed member-administrator invariant applies to any answer.
- The creator's role loss: what happens to Administrator and to private channels the creator manages when the
  creator loses Administrator but remains a member (`01-product-domain.md` Q10).
- Whether the ladder itself can be edited: adding, removing, renaming, or reordering roles, and changing a
  role's permissions. If it can, who may do so and what happens to current holders.
- Whether a server administrator may act on their own position, including demoting themselves, subject to the
  member-administrator invariant.
- Whether hierarchy restricts administrator-to-administrator removal beyond the confirmed rule that at least
  one member administrator must remain. The confirmed rule permits an administrator to remove another when one
  remains; whether a lower administrator may remove a higher one is open.
- Whether role changes are audited. ADR 0003's audit rule covers administrator actions on an account's
  credential or session, not role changes. ADR 0011's audit rule covers direct-message contents, previous
  versions, deletion of another member's server message, and recovery, not role changes. The wider audit event
  set is `02-authentication-and-sessions.md` A18.
- A role change takes effect for the next authorization decision: every delivered event is authorized against
  current state immediately before delivery, so an event the new state forbids is not delivered (ADR 0010).
  Whether any additional bound, invalidation step, or client notification applies is R5's.

### R3 — Overrides

Whether permissions can be overridden or removed, and how an override interacts with the ladder and the
confirmed rights. Open:

- Whether overrides exist at all in the first release (ADR 0001 leaves override behaviour open).
- Whether an override is attached to a member, a channel, a server, or a combination.
- Whether overrides are additive grants, denials, or both; whether a negative permission can remove a
  capability granted by a lower position.
- The precedence between a ladder permission, a channel-level grant such as private-channel access, and an
  override.
- Whether an override may remove a confirmed first-release right. It may not without superseding ADR 0002; the
  user must decide whether to pursue such a change. The derived floors are listed under "Derived consequences".
- Whether an override may grant a confirmed administrator-only power to an account that does not count as a
  server administrator. The confirmed decisions attach those powers to administrator status; a different
  grant would be a new policy.
- Who may set an override, whether it is time-limited, and whether it is audited.
- Whether an override can affect administrator status or the member-administrator invariant. An override that
  removed the last member administrator would contradict ADR 0002 and ADR 0010.
- Whether an override survives a member leaving and rejoining.
- Whether an override can widen private-channel visibility beyond the confirmed set. R4 owns the
  private-channel question; the answer must not contradict ADR 0002.

### R4 — Private-channel interactions

How private-channel access interacts with the ladder, administrator status, and membership changes. Open:

- Whether private-channel access is a separate grant, a ladder capability, or both. The confirmed visibility
  set is the creator with access, explicitly added members, and all server administrators; any wider set is a
  new policy.
- Whether a role can grant visibility to private channels beyond that confirmed set. If the answer is yes, the
  user is widening the confirmed rule and the affected wording in ADR 0002 must be superseded rather than
  quietly reinterpreted.
- Whether an added member may add or remove other members. The confirmed text grants that management to the
  creator while they have access and to server administrators regardless; it does not grant it to an added
  member.
- Whether a server administrator can be removed from a private channel by its creator, or by another
  administrator. All server administrators can see it under the confirmed rule.
- The creator-revocation conflict is settled: no revocation applies while the creator counts as a server
  administrator, from either source of the status, the Administrator position or a current membership with
  instance-administrator authority (ADR 0012), and ADR 0013 confirms the member instance administrator case.
  What remains open is the transition: what happens when the creator loses administrator status, whether
  revocation becomes available at that instant, and what it does to channel management (ADR 0012).
- Further private-channel visibility for an instance administrator beyond the member condition is open. ADR 0010
  fixes that a member instance administrator sees a private channel as a server administrator and a non-member
  has no server content access.
- An explicit access grant held by an added member is cleared when the member leaves the server and rejoins; the
  member must be added again (ADR 0008). Whether removal followed by rejoin clears it the same way, the exact
  instant it is cleared, and whether the creator's own entitlement reattaches after leaving and rejoining are
  open.
- Whether an added member sees messages sent before they were added, and whether they see previous versions.
  Previous versions remain limited to server administrators by ADR 0002.
- What "manage" covers beyond adding and removing members: renaming, deleting, changing privacy, and ordering
  (`01-product-domain.md` Q9, Q10).
- What happens when the creator is removed from the server rather than leaving. The confirmed collective
  control rule names leaving; removal is not distinguished.
- What happens when the creator is demoted from administrator status but remains a member, and whether that
  affects their channel management. R2 owns the demotion mechanism; this group owns the channel consequence.
- Whether a private channel can be converted to a non-private channel or the reverse.
- Whether the creator's access revocation and restoration also affect messages the creator sent while they had
  access. The confirmed rules retain messages; no deletion follows from revocation.

### R5 — Permission revocation on live WebSockets

ADR 0010 fixes the delivery-time rule: every event is authorized against current state immediately before it is
delivered; a lost access stops that resource's delivery, the connection stays open, and unrelated direct messages
continue. A subscription check may exist but is not sufficient. ADR 0012 adds two fixed points: the handshake
presents the session with the same session cookie the HTTP API uses, with no handshake ticket, and an open
connection's session is revalidated against current session state at least once every 30 seconds. ADR 0014 adds
a third: when the session is revoked or ended, every connection authenticated by it is closed without waiting
for the next revalidation, while a lost resource authorization still filters only that resource (ADR 0010;
ADR 0014). The 30-second revalidation remains the safety net for a revocation this path misses and for expiry;
it sits beside the per-event authorization and does not create a timing bound for authorization changes. Still
open:

- Whether authorization is also checked at the handshake, at subscription, on every send, or at a combination,
  and how those checks differ from the delivery check. Authentication happens during the handshake (ADR 0006;
  ADR 0012).
- Whether any timing bound applies to authorization changes beyond the per-event delivery check. The 30-second
  session revalidation is fixed (ADR 0012) but is not such a bound. Whether a separate bound applies, and
  whether it is the same as the fixed session-revalidation bound or a distinct one, is open
  (`02-authentication-and-sessions.md` A23 owns the enforcement).
- How the fixed 30-second revalidation is enforced; how a revocation reaches a live connection, whether the
  revoking process or the process holding the connection closes it, and the close code and reason; refusal and
  close reporting; keepalive; and whether revalidation re-checks subscriptions (A23; ADR 0012; ADR 0014). A
  revoked or ended session's connection is closed whether it is sending or receiving. What an expired-only
  session's connection does, as distinct from a revoked or ended one, including its receive-only treatment,
  also stays open with A23.
- Whether a send refused by a lost permission is reported in a particular way, and whether send and receive are
  treated differently.
- Whether already-delivered events are retracted. ADR 0010 does not retract them; Q16's deletion scope interacts
  with any later decision.
- What happens when a member is demoted below a position required for an administrative subscription, and
  whether administrative events and history are withheld from then on; the delivery-time check suppresses any
  event the account is no longer entitled to.
- Whether a reconnect re-evaluates authorization at the handshake and what the client is told when it no longer
  qualifies for a subscription.
- How an authorization failure on a WebSocket message is reported, and whether it closes the connection. The
  transport response belongs to area 5.
- Whether a ladder change while connections are open affects them, and whether any bound for that effect is
  R5's or a separate one.
- How R5 interacts with area 4's event log, ordering, replay, and delivery guarantees. The split is: area 4
  decides what is delivered and in what order; R5 decides who is entitled to receive it after a change, with
  ADR 0010 fixing the delivery-time decision itself.

### R6 — Constraints, defaults, and enforcement edges

Cross-cutting questions the confirmed decisions leave open:

- The default for an action the confirmed decisions do not mention. Is authorization deny-by-default, or is an
  unmentioned action undefined? An implementation needs an answer before it can expose any route that is not
  in the matrix.
- What an instance administrator may see or do inside a server. ADR 0010 settles the general rule: a member
  instance administrator is a server administrator with the confirmed powers, and a non-member gains no server
  content access and keeps only recovery. ADR 0012 fixes the status as separate authority beside the ladder.
  This group owns the remaining instance-administrator questions, and no other group owns them even where an
  answer would widen the role catalogue: which further permissions instance administrators hold where they are
  members. Appointment to and removal from the authority are the operator-run command-line actions ADR 0015
  fixes, subject to the member-administrator invariant, with their command mechanics owned by `02` A10 and A19.
  Server creation and viewing current direct-message contents remain confirmed; `01-product-domain.md` Q6 carries
  the rest.
- How the confirmed member-administrator invariant is maintained when an account loses instance-administrator
  authority while it is a server's only member administrator. ADR 0010 leaves the mechanism open, including
  whether that loss is refused or the server is otherwise kept compliant; whatever the answer, no operation may
  leave a server with zero member administrators.
- Audit records for the four confirmed administrator actions: storage, retention, readers, the full field set
  beyond the acting account, affected resource, action, and time, whether refused attempts are recorded, and
  whether the coupling is one transaction or another atomic ordering. ADR 0011 fixes the four actions and that
  no content or credential is copied; ADR 0014 fixes that the record is durable; ADR 0015 fixes that the record
  is written as part of the action and the action fails if it cannot be written, while leaving the atomic
  mechanism, storage, retention, and readers open. R2 owns the recovery mechanism and what recovery leaves
  behind.
- Where, when, and in what words the direct-message access notice is shown, and whether it covers administrator
  powers other than direct-message access (ADR 0011).
- Whether an administrator may remove themselves through the removal path, as distinct from leaving. Leaving is
  separate from removal (ADR 0002); self-removal is not distinguished.
- Whether an administrator may demote themselves, subject to the member-administrator invariant. R2 owns the
  operation; this question owns the self-action edge.
- Whether a denial reveals whether a server, channel, message, or account exists. Error disclosure is open and
  area 5 owns transport; the authorization layer must not assume either answer.
- The domain identifiers for denials this document leaves unnamed, including private-channel access, history
  access, appointment, and message modification.
- Whether authorization may be cached, and if so, the maximum staleness. Every confirmed check is against
  current state; a cache must not resurrect a removed membership or a lost position. R5 owns the WebSocket
  variant.
- Whether the confirmed every-member rights apply to a member who holds no ladder position, if R1 permits such
  a member. The confirmed text says every member, so they must apply to every member.
- How an operation that would leave zero member administrators is prevented from succeeding under concurrency.
  The confirmed rule says any operation that would leave zero member administrators must not succeed (ADR 0002;
  ADR 0010); two concurrent operations must not both succeed and leave zero. The requirement is confirmed and
  is not a question for the user. The mechanism that provides it — serialization, locking, or another means —
  is an implementation decision within that requirement (ADR 0014); a mechanism that let both succeed would
  violate the requirement, and one that changed the invariant itself would be a policy change, not an
  engineering choice.
- How the last-channel invariant is preserved under concurrent deletion. The confirmed rule says a server must
  never contain zero channels; two concurrent deletions must not both succeed and leave zero. The invariant is
  confirmed; the mechanism that prevents both from succeeding is likewise an implementation decision within it
  (ADR 0014), not an open policy question.
- Which administrators "other administrators" in ADR 0002 refers to. The record permits a server administrator
  to delete "other members'" messages and separately leaves "whether other administrators may delete server
  messages" open. That may mean instance administrators, another server-administrator case, or another
  category; the boundary should be settled explicitly (`01-product-domain.md` Q13).
- Whether server deletion exists, and if it does, how it relates to the member-administrator and last-channel
  invariants. Server deletion is open (`01-product-domain.md` Q5); the invariants as written concern an
  existing server.
- Whether role, access, and removal changes are audited beyond ADR 0003's credential-and-session rule and ADR
  0011's four confirmed actions. The wider event set is `02-authentication-and-sessions.md` A18.

## Interactions with other documents

| Document | What this document uses | What stays there |
| --- | --- | --- |
| ADR 0001 | One ordered ladder; monotonic inheritance; position-based checks | Schema, storage, API, event delivery |
| ADR 0002 | Server creation, creator membership and highest position, administrator powers, the administrator invariant, channels, private channels, invitations, messages, direct messages | Nothing directly; ADR 0007, ADR 0008, ADR 0010, and ADR 0011 refine the role mapping and audit rule, and ADR 0012 changes the scope of the creator-revocation power (ADR 0013 confirms it covers a member instance administrator); this document applies them all together |
| ADR 0007 | The highest position always counts as a server administrator, so the creator is an administrator from creation and the member-administrator invariant is satisfiable | Which other positions count; ADR 0008 now fixes the two-position ladder and ADR 0010 the membership condition for instance administrators |
| ADR 0008 | The ladder is exactly Member and Administrator; Administrator counts and Member does not; private-channel grants clear on leave and rejoin | Further instance-administrator permissions; grant clearing on removal, the exact instant, and creator entitlement; ADR 0012 fixes the status as separate authority |
| ADR 0009 | An instance administrator can always restore at least one server administrator to a server with none; the invariant's refusal rule is unchanged | The recovery mechanism and what recovery leaves behind; ADR 0011 fixes that a recovery action is audited |
| ADR 0010 | Instance-administrator membership condition and the member-administrator invariant; recovery grants no content access or membership; every delivered event is authorized at delivery | Further instance-administrator permissions; the recovery mechanism; any timing bound, invalidation mechanism, or refusal reporting beyond the delivery check; ADR 0012 fixes the status representation |
| ADR 0011 | The four audited administrator actions — direct-message contents, previous versions, deletion of another member's server message, and recovery — each recorded with actor, affected resource, action, and time and without copying content; the direct-message access disclosure; ADR 0014 adds that each such record is durable, and ADR 0015 that it is written with its action | Audit storage, retention, readers, the full field set, refused attempts, and the coupling's atomic mechanism; the notice's placement, timing, and wording; invitation secrecy and Markdown, which other areas own |
| ADR 0012 | Separate membership-conditioned instance-administrator authority beside the ladder; appointment by any member holding Administrator; the Administrator position as the only administrator-counting ladder position; the all-administrator rule over creator revocation; the session cookie as the handshake credential with 30-second session revalidation beside delivery-time authorization | The appointment operation and interface; role removal; further instance-administrator permissions; how the invariant is maintained when the sole member administrator loses instance-administrator authority; the creator status-loss transition; the remaining Q10 and R4 edges; how a revocation reaches a live connection, the close code, and the expired-only case (A23; ADR 0014) |
| ADR 0013 | A signed-in known-password change, which is area 2's; and the confirmation that the non-revocable-creator rule covers a member instance administrator | The password change's operation, confirmation, audit, validation, and errors (area 2); its session effect is fixed by ADR 0015 — every other session is revoked and the session making the change stays; the creator status-loss transition (R4) |
| ADR 0014 | Durable audit records; prompt closure of a revoked or ended session's WebSocket while a lost resource authorization filters only that resource; a source established through the trusted proxy chain for rate limits; high-entropy invitation codes stored as digests; engineering choices delegated within approved constraints | Audit storage, retention, readers, and field set; the closure's propagation, close code, and the expired-only case; invitation entropy, length, and digest design; trusted-proxy keys, hops, and defaults; the chosen concurrency mechanism, which is the implementation's |
| ADR 0015 | A server administrator may appoint and demote a member, with demotion keeping the membership and bounded by the member-administrator invariant; instance-administrator appointment and removal by an operator-run command-line action; an audit record written with its action and the action failing if the record cannot be written | The appointment and demotion operation, interface, acceptance or consultation, confirmation, audit, and further hierarchy restrictions; the operator command's shape, account identification, live-versus-stopped operation, and session effect; role removal and the creator status-loss transition; the audit atomic mechanism, storage, retention, readers, and field set |
| ADR 0003 to ADR 0006 | Session authentication, handshake authentication, origin checks, bounded session revocation, and the session cookie as the handshake credential (ADR 0012) | Session lifetime, cookie settings, origin keys, revalidation enforcement and the expired-only close-versus-refuse case (`02` A1, A21, A22, A23; A16 resolved by ADR 0012); ADR 0014 closes the revoked-session half |
| `01-product-domain.md` | Domain vocabulary and confirmed decisions; Q6, Q9, Q10, Q12, Q13, Q16 remain open; Q11's ladder shape is fixed by ADR 0008, appointment by ADR 0012, and the rest of Q11 remains open | Product questions not about authorization |
| `02-authentication-and-sessions.md` | Authenticated-account input; instance-scoped sessions; handshake authentication | Registration, sign-in, sessions, bootstrap, recovery, audit mechanics |
| Area 4 (messaging and real-time delivery) | The requirement that delivered events are authorized | Event log, ordering, replay, delivery guarantees, and the transport of a refusal |
| Area 5 (API surface) | Domain error identifiers already named in `01-product-domain.md` | Status codes, payload shapes, generated types, and the identifiers this document leaves unnamed |
| Area 6 (packaging and operations) | Nothing directly | Configuration keys, defaults, audit storage, deployment topology |
| Area 7 (frontend extensibility) | Nothing directly | Whether extensions can add permissions or roles |
| Area 8 (federation boundaries) | Instance-qualified authority | Cross-instance identity and trust |

`02-authentication-and-sessions.md` P24 records that message-level authorization belongs to area 3. This
document accepts that split: authentication, session validity, handshake origin, and the session-revocation
bound are area 2's and area 4's, with the connection closure on revocation restated here from ADR 0014; who may
perform an action on a server, channel, message, or conversation is this document's.

## Errors

These are domain-level identifiers. Transport representation, status codes, and payload shape belong to area 5.

| Error | Raised when | Status |
| --- | --- | --- |
| `ServerCreationForbidden` | An account without instance-administrator authority creates a server | Confirmed (`01-product-domain.md`) |
| `NotAMember` | An account acts on a server it does not belong to, including creating a channel there; a non-member instance administrator is refused because instance-administrator authority alone grants no server content access (ADR 0010) | Confirmed (`01-product-domain.md`) |
| `MemberRemovalForbidden` | An account without member-removal authority attempts to remove a member | Confirmed (`01-product-domain.md`) |
| `ServerRequiresAdministrator` | An operation would leave a server with zero member administrators | Confirmed (`01-product-domain.md`) |
| `LastChannelDeletionForbidden` | Deleting a server's only remaining channel is attempted | Confirmed (`01-product-domain.md`) |
| `EditWindowExpired` | An edit is attempted at or after creation plus 24 hours | Confirmed (`01-product-domain.md`) |
| `InvitationExpired` | An invitation is accepted at or after issuance plus 24 hours | Confirmed (`01-product-domain.md`) |
| `InvitationAlreadyUsed` | An invitation that already produced a membership is accepted again | Confirmed (`01-product-domain.md`) |
| Private-channel access denial | An account that cannot see a private channel attempts to view, send, or manage it | Identifier not named; open (R4, R6, area 5) |
| History access denial | An account not entitled to previous versions attempts to view them | Identifier not named; open (R6, area 5) |
| Appointment denial | An account without appointment authority attempts to appoint a server administrator | Identifier not named; open (R2, area 5) |
| Message modification denial | An account other than the author attempts to edit a message, or an account other than the author or an authorized administrator attempts to delete one | Identifier not named; open (R6, area 5) |

`01-product-domain.md` records that if Q10 permits channels restricted to some members, a member without
channel access needs a separate error, and that the case is not defined while the question is open. This
document repeats that position rather than naming an identifier ahead of the decision.

An audited action must produce a durable record (ADR 0014), and the record is written as part of the action: if
it cannot be written, the action fails, reports failure, and changes no state (ADR 0015). The transport error
identifier for that failure is not named here and belongs to area 5. Whether the coupling is one database
transaction, a coordinated write, or another atomic ordering remains open (ADR 0015; R6).

## Configuration

This document names no configuration key. No authorization value is confirmed to be operator-configurable:
the two-position ladder, Administrator's administrator status, the separate membership-conditioned
instance-administrator status (ADR 0012), the rule that the private-channel revoke power does not apply to a
creator who counts as a server administrator (ADR 0012; ADR 0013), private-channel grant clearing, the recovery
guarantee, the four audited administrator actions and their durability (ADR 0014), the closure of a revoked or
ended session's WebSocket connections (ADR 0014), and the 30-second WebSocket session revalidation (ADR 0012)
are fixed (ADR 0008; ADR 0009; ADR 0010; ADR 0011), while the roles' remaining permissions, ladder management,
overrides, private-channel details, any live-connection timing or invalidation rule beyond the confirmed
delivery-time check, session revalidation, and closure on revocation, the audit record's storage, retention,
readers, and field set, and the enforcement defaults are open (R1–R6). Naming a key before its policy exists
would freeze a decision nobody made.

When the user answers any of these, the answering change must name each property, its top-level key, accepted
values, and the default used when the file or value is missing, and must check the key against names other
specs use. Area 6 owns the configuration surface. Until then, an implementation must not hard-code a role
catalogue beyond Member and Administrator, a remaining permission, an override rule, a recovery mechanism, or a
live-connection check point or timing rule beyond ADR 0010's delivery-time authorization, ADR 0012's 30-second
session revalidation, and ADR 0014's closure on revocation, in place of an unanswered default.

## Additional dependencies

None. The repository has no dependency manifest yet, and this document selects no authorization library,
policy engine, or framework component. If an answer to R1 to R6 requires one, the change that adds it must
record the exact version here and add the matching pin once the project has manifests.

## Testing

These tests run against an isolated test database or an in-memory repository, create their own instance data,
and inject the clock used for the 24-hour edit boundary. They make no external network calls, use no
wall-clock sleeps, and do not depend on test order. A test that needs concurrency runs against a local,
isolated PostgreSQL database; an in-memory fake may supplement it but does not replace it.

Tests construct the following through test-only fixtures, because the real policy is open:

- A two-position ladder, `Member < Administrator`, with test-defined capability tokens such as `cap.member` and
  `cap.admin`. No test asserts a permission beyond those tokens; the catalogue is R1's. Administrator counts as
  a server administrator and Member does not (ADR 0008).
- A test-designated server administrator for cases that need one: either a member holding Administrator or a
  member instance administrator counts. A non-member instance administrator never counts and is used only for
  the confirmed no-content-access and recovery cases (ADR 0010). The two sources are independent: the instance
  administrator does not need the Administrator position, and holding it changes nothing about the status
  (ADR 0012).
- Member is the default member position; its remaining permissions are R1's.
- A setup-complete instance and instance-administrator authority, recorded through the test harness as
  `02-authentication-and-sessions.md` does. The bootstrap mechanism is A10's.
- An audit-record store injected through the test harness, which captures one record per confirmed audited
  action. Field assertions may use an in-memory sink; the durability property is verified against the
  implementation's durable store, because ADR 0014 requires a record that survives a restart. The real storage
  technology, retention, readers, and full field set are open (ADR 0011; ADR 0014; R6); tests assert only the
  confirmed fields and the absence of copied content.

Each case is marked **determinable** (writable once the described behaviour is accepted) or **blocked by
R<n>** (not writable until that question is answered).

1. **T1 — Ladder inheritance is monotonic.** Given a ladder `Member < Administrator`, `cap.member` granted at
   Member, `cap.admin` granted only at Administrator, and members at Member and Administrator, when each is
   checked, then both pass `cap.member`, the Member holder fails `cap.admin`, and no real permission name is
   used. *Determinable* (ADR 0001; ADR 0008).
2. **T2 — An unassigned lower position still contributes.** Given no member holds Member and `cap.member` is
   granted only at Member, when a member holding Administrator is checked for `cap.member`, then it passes.
   *Determinable* (ADR 0001; ADR 0008).
3. **T3 — A check resolves by position, not by an assigned set.** Given a member assigned only Administrator,
   when checked for capabilities granted at Member and Administrator, then both pass. *Determinable*
   (ADR 0001).
4. **T4 — A higher-only capability is denied below it.** Given `cap.admin` granted only at Administrator, when
   a member holding Member and a non-member are checked, then both fail. *Determinable* (ADR 0001; ADR 0008).
5. **T5 — Server creation requires instance-administrator authority.** Given instance administrator A and
   ordinary account N, when N creates a server, then it fails with `ServerCreationForbidden` and no server
   exists; when A creates one, the server exists. *Determinable* (ADR 0002).
6. **T6 — Creation grants membership, Administrator, and a named first channel.** Given an instance
   administrator, when they create a server and name the first channel, then they are a member, hold
   Administrator, and the server contains that channel. *Determinable* (ADR 0002; ADR 0008).
7. **T7 — Administrator always counts as a server administrator.** Given the ladder `Member < Administrator`
   and a member holding Administrator, when administrator status is checked, then the member counts as a
   server administrator for every confirmed administrator action, whether or not Member is assigned. Given a
   newly created server, the creator holds Administrator, so the server has an administrator from creation.
   *Determinable* (ADR 0008; ADR 0007).
8. **T8 — Any Administrator appoints another member.** Given a member holding Administrator who is not the
   creator and another member, when the Administrator appoints the member through the mechanism R2 defines,
   then the member counts as a server administrator and holds Administrator, the only administrator-counting
   position (ADR 0008; ADR 0012). No instance administrator or higher authority is involved. *Blocked by R2*
   for the operation; the authority and the resulting position are confirmed by ADR 0012.
9. **T9 — A non-administrator cannot appoint an administrator.** Given an ordinary member and another member,
   when the ordinary member attempts the appointment operation, then it is refused and the target does not
   count as an administrator. *Blocked by R2* for the operation; the authority is confirmed by ADR 0012.
10. **T10 — An administrator removes an ordinary member without a reason.** Given a server administrator and
    an ordinary member, when the administrator removes the member and supplies no reason, then the member no
    longer belongs to the server. *Determinable* (ADR 0002).
11. **T11 — A non-administrator cannot remove a member.** Given two ordinary members, when one attempts to
    remove the other, then it fails with `MemberRemovalForbidden` and both remain members. *Determinable*
    (ADR 0002).
12. **T12 — An administrator removes another administrator while one remains.** Given two server
    administrators, when one removes the other, then the removed administrator no longer belongs to the server
    and the acting administrator remains. *Determinable* (ADR 0002).
13. **T13 — The last member administrator cannot leave.** Given a server with exactly one member administrator
    and no other administrator, when that administrator attempts to leave, then it fails with
    `ServerRequiresAdministrator` and they remain a member and administrator. A non-member instance
    administrator never counts toward the requirement (ADR 0010). *Determinable.*
14. **T14 — The last member administrator cannot be removed.** Given a server with exactly one member
    administrator and no other administrator, when removal from the server is attempted, then it fails with
    `ServerRequiresAdministrator` and they remain a member and administrator. *Determinable.*
15. **T15 — The last member administrator cannot lose the position or be demoted.** Given a server with exactly
    one member administrator and no other administrator, when role removal or demotion is attempted, then both
    fail with `ServerRequiresAdministrator` and they remain an administrator. *Blocked by R2* for the operations;
    the demotion refusal is confirmed by ADR 0002 and ADR 0015, and role removal's confirmation by ADR 0002 and
    ADR 0010.
16. **T16 — Replacing the sole administrator permits departure.** Given a server with one administrator and
    another member, when the administrator appoints the member and then leaves, then the leave succeeds and
    the appointed member remains an administrator. *Blocked by R2* for the appointment operation; the outcome
    is confirmed by ADR 0002 and the appointment authority by ADR 0012.
17. **T17 — Concurrent operations cannot leave zero member administrators.** Given two member administrators on a
    local, isolated PostgreSQL database, when both attempt to leave concurrently, then exactly one leave
    succeeds, the other fails with `ServerRequiresAdministrator`, one member administrator remains, and a fresh
    transaction reads the committed state. A non-member instance administrator never counts (ADR 0010).
    *Determinable* for the refusal outcome; the enforcement mechanism is an implementation decision within the
    confirmed requirement (ADR 0014).
18. **T18 — Rejoining starts at Member.** Given a former member, when they attempt to rejoin without an
    invitation, then they are denied; when they accept a new invitation, then they are a member at Member
    (ADR 0002; ADR 0008). *Determinable* at the position level; Member's remaining permissions are R1's.
19. **T19 — A member creates a channel and a non-member cannot.** Given a member, a non-member who is not an
    instance administrator, and a non-member instance administrator, when the member creates a private or
    non-private channel, then it succeeds; when each non-member attempts either, then it fails with `NotAMember`
    and creates none (ADR 0010). *Determinable* (ADR 0002; ADR 0010).
20. **T20 — Deleting the last channel is refused.** Given a server with one channel, when deletion is
    attempted, then it fails with `LastChannelDeletionForbidden` and the channel remains. *Determinable*
    (ADR 0002).
21. **T21 — Non-private channels are visible and sendable for every member.** Given a non-private channel, a
    member who is neither its creator nor an administrator, a non-member who is not an instance administrator,
    and a non-member instance administrator, when each attempts to view and send, then the member succeeds and
    each non-member is denied (ADR 0010). *Determinable* (ADR 0002; ADR 0010).
22. **T22 — Private-channel visibility follows the confirmed set.** Given a private channel, its creator, an
    explicitly added member, a test-designated server administrator, and an unadded member, when each attempts
    to view it, then the creator, added member, and administrator succeed and the unadded member is denied.
    *Determinable* (ADR 0002); a member instance administrator counts as a server administrator and a
    non-member does not (ADR 0010; ADR 0012).
23. **T23 — The creator and administrators manage private-channel access.** Given a private channel and two
    unadded members, when its creator adds one and a server administrator adds the other, then both can see
    it; when the creator removes the first and the administrator removes the second, then neither can see it.
    *Determinable* (ADR 0002).
24. **T24 — Revocation applies only to a creator who is not a server administrator.** Given a private channel
    whose creator holds neither the Administrator position nor instance-administrator authority, when an
    administrator revokes the creator's access, then the creator can no longer view, send, or manage it while
    the administrator still can; when an administrator restores access, then the creator can view, send, and
    manage again. Given a second channel whose creator holds the Administrator position, and a third whose
    creator is a member instance administrator without Administrator, when any server administrator attempts
    to revoke that creator's access, then no revocation takes effect, the creator keeps view, send, and
    management access, and the all-administrator visibility holds; how the refusal or absence of the operation
    is represented is area 5's (ADR 0012; ADR 0013).
    *Determinable* for the ordinary revocation case and the non-revocable rule; the creator status-loss
    transition remains open (R4).
25. **T25 — Everyone who can see a private channel can send.** Given a private channel, its creator, an added
    member, and a test-designated administrator, when each sends, then all succeed; an unadded member is
    denied. *Determinable* (ADR 0002).
26. **T26 — Administrators control a private channel collectively after the creator leaves.** Given a private
    channel whose creator is no longer a server member, when two server administrators independently add or
    remove members, then both succeed and both can see the channel; no transfer to a specific individual is
    required. *Determinable* (ADR 0002).
27. **T27 — Any member issues an invitation and a non-member cannot.** Given a member, a non-member who is not
    an instance administrator, and a non-member instance administrator, when each attempts to issue an invitation
    for the server, then the member succeeds and each non-member is denied with `NotAMember` (ADR 0010).
    *Determinable* (ADR 0002, first release; ADR 0010).
28. **T28 — The author edits and deletes within the confirmed rules.** Given an authored message and an
    injected clock, when the author edits at `T+23:59:59`, then the edit succeeds and the previous version is
    retained; when the author edits at exactly `T+24:00:00` or later, then it fails with
    `EditWindowExpired`; when the author deletes the message, then it is removed from the active store.
    *Determinable* (ADR 0002).
29. **T29 — A non-author ordinary member cannot delete a message, and an administrator can delete another
    member's server message.** Given an ordinary author, another ordinary member, and a test-designated ladder
    Administrator, when the other member attempts to delete the author's message, then it is refused; when the
    administrator deletes it, then it is removed from the active store. Whether any non-author may edit another
    account's message is open (Q13), so that edit half is blocked by Q13. *Determinable* (ADR 0002) for the
    ordinary-member deletion denial and the administrator deletion.
30. **T30 — Previous versions follow the confirmed administrator rules.** Given an edited server message,
    when a test-designated server administrator views its history, then the previous version is visible; when
    a non-administrator author or an ordinary member attempts to view it, then it is not. Given an edited
    direct message, when an instance administrator views its history, then the previous version is visible;
    when a server administrator who is not an instance administrator, the non-administrator author, or a
    non-participant account attempts to view it, then it is not visible. *Determinable* (ADR 0002).
31. **T31 — Direct messages are limited to participants and visible to instance administrators.** Given a
    conversation between A and B and a third account C, when A sends a message, then B can read it, C cannot
    access the conversation, and an instance administrator can view its current contents. When A leaves or is
    removed from a server, the conversation and its messages remain accessible to A and B. *Determinable*
    (ADR 0002); reuse and self-messaging are Q12.
32. **T32 — Authority does not cross an instance boundary.** Given an instance administrator on instance A and
    a server on instance B, when the administrator's authority is used against B's server, then it is refused,
    and a session issued by A does not authenticate the request on B. *Determinable* (ADR 0001, ADR 0003).
33. **T33 — A denial changes no state.** Given a non-member and a non-member instance administrator, when each
    attempts a server-scoped action, then each is refused and the server, membership, channel, and message counts
    are unchanged (ADR 0010). *Determinable* (`01-product-domain.md` journey 8; ADR 0010).
34. **T34 — A hidden client control is not an authorization decision.** Given an account to which the
    frontend would not offer an action, when the same action is requested directly, then it is refused by the
    same server-side rule. *Determinable* (the confirmed actions).
35. **T35 — Membership loss applies to the next HTTP request.** Given a member who is removed while holding a
    valid session, when they make an HTTP request for the server's content, then it is refused. *Determinable*
    (ADR 0002); the session itself remains a valid session for other instance-scoped actions until revoked
    under A21.
36. **T36 — A role or administrator-status change stops affected delivery.** Given an authenticated WebSocket
    connection and a member whose position or administrator status changes, when an event for a resource the new
    state forbids is next considered for delivery, then it is not delivered, the connection stays open, and
    events for resources whose authorization is unaffected continue. *Determinable* for the delivery-time
    filtering (ADR 0010); R5 owns any timing bound, send-refusal reporting, and reconnect behaviour.
37. **T37 — A private-channel access revocation stops that channel's delivery.** Given an open connection
    receiving a private channel's events, when the account's access is revoked, then no further event for that
    channel is delivered, the connection stays open, and unrelated streams continue. *Determinable* for the
    delivery-time filtering (ADR 0010); R5 owns any timing bound, send-refusal reporting, and reconnect
    behaviour.
38. **T38 — A membership removal stops server-scoped delivery and keeps direct messages.** Given an open
    connection for a server member, when the member is removed from the server, then server-scoped events are no
    longer delivered, the connection stays open, and direct-message events continue (ADR 0002; ADR 0010).
    *Determinable* for the delivery-time filtering; R5 owns any timing bound, refusal reporting, and reconnect
    behaviour.
39. **T39 — An action outside the matrix follows the chosen default.** Given an action the confirmed
    decisions do not mention, when an account attempts it, then the outcome matches whatever default R6
    settles. *Blocked by R6.*
40. **T40 — An override follows the chosen override model.** Given a member with a capability granted by
    their position, when an override that denies it is applied under the model R3 settles, then the check
    result matches that model and does not silently remove a confirmed first-release right. *Blocked by R3.*
41. **T41 — The ladder has exactly Member and Administrator.** Given a server, when its ladder is inspected,
    then it has exactly two positions, Member (lowest) and Administrator (highest); Administrator counts as a
    server administrator and Member does not (ADR 0008). *Determinable.*
42. **T42 — Instance-administrator server status follows membership and is separate authority.** Given an
    instance administrator who is a member of a server and holds no per-server appointment, when administrator
    status is checked, then they count as a server administrator there with the confirmed powers, whether or
    not they hold the Administrator position (ADR 0010; ADR 0012). Given another instance administrator who is
    not a member, when the same check or any server content action is attempted, then they do not count and
    are refused with `NotAMember`; recovery remains a separate capability granting neither membership nor
    content access. Further instance-administrator permissions remain open (R6). *Determinable.*
43. **T43 — Leaving and rejoining clears a private-channel grant.** Given a private channel and an added member
    with an explicit access grant, when the member leaves the server and rejoins with a new invitation, then the
    grant is cleared and the member cannot see or send until the creator while they have access, or a server
    administrator, adds them again (ADR 0008). Whether removal followed by rejoin clears it, the exact instant,
    and the creator's own entitlement after leaving and rejoining remain open (R4). *Determinable.*
44. **T44 — An instance administrator can recover a server with no administrators.** Given a server with no
    server administrators (test fixture), when an instance administrator—including a non-member—invokes the
    recovery operation the specification defines, then at least one server administrator is restored and the
    confirmed administrator powers can be exercised there again (ADR 0009; ADR 0010). Recovery does not by itself
    make the acting account a member or grant server content access, and the recovered server must end with at
    least one member administrator. The mechanism, which account receives the restored authority, and what
    recovery leaves behind remain open (R2); the audit sink records the acting account, the server, the recovery
    action, and the time (ADR 0011), while storage, retention, readers, and further fields are R6's.
    *Blocked by R2 for the operation; the outcome and audit obligation are confirmed.*
45. **T45 — Recovery does not relax the member-administrator invariant.** Given a server with exactly one member
    administrator, when leaving, removal from the server, role removal, or demotion would leave zero member
    administrators, then it is refused with `ServerRequiresAdministrator` even though recovery exists (ADR 0002;
    ADR 0009; ADR 0010). A non-member instance administrator never satisfies the invariant, so no counting
    branch is open. *Determinable* for the refusal.
46. **T46 — Deleted messages and versions are unavailable from the active store.** Given a deleted message with
    at least one previous version, when the author, an ordinary member, a ladder Administrator, and an instance
    administrator attempt to read its current content or previous versions from the active store, then none
    sees them; Concord-controlled backups remain the only approved exception, and no cache, replica, or
    event-log guarantee is approved. *Determinable* (ADR 0002).
47. **T47 — Concurrent last-channel deletions cannot leave zero channels.** Given a server with exactly two
    channels and no other channels, when two deletions are attempted concurrently on a local, isolated
    PostgreSQL database, then at least one fails with `LastChannelDeletionForbidden` and at least one channel
    remains. *Determinable*; the mechanism that prevents both from succeeding is an implementation decision
    within the confirmed at-least-one-channel invariant (ADR 0014).
48. **T48 — An instance administrator's direct-message access is audited.** Given a conversation between A and B
    and an instance administrator who is not a participant, when the administrator views the conversation's
    current contents, then the read succeeds and exactly one audit record names the administrator, the
    conversation, the view action, and the time, and carries no conversation text (ADR 0011). Given A reading the
    same conversation, no such administrator-audit record is written. *Determinable* (ADR 0011); whether a
    refused read is recorded remains R6's.
49. **T49 — Viewing previous versions is audited under the confirmed administrator rules.** Given an edited
    server message, when a test-designated server administrator views its previous versions, then one audit
    record names the administrator, the message, the view action, and the time, with no copied version. Given an
    edited direct message, when an instance administrator views its previous versions, then the same record
    shape is written for that message. Given a non-administrator author whose request is refused, the refusal
    changes no state and leaves the refused-attempt question to R6. *Determinable* (ADR 0011).
50. **T50 — Deleting another member's server message is audited.** Given a server administrator and a message
    authored by another member, when the administrator deletes it, then one audit record names the
    administrator, the message, the delete action, and the time, and carries no message body. Given the author
    deleting their own message, no administrator-deletion record is written. *Determinable* (ADR 0011).
51. **T51 — Audit records copy no content and no credential.** Given each of the four audited actions, when its
    record is inspected, then it contains no message body, previous version, conversation text, password,
    session credential, session digest, or handshake ticket (ADR 0003; ADR 0011). *Determinable* for the
    forbidden fields; the full field set and storage are R6's.
52. **T52 — The direct-message access notice states the confirmed power.** Given an authenticated account that
    can open a direct-message conversation, when it reaches the product's notice surface, then a notice stating
    that instance administrators can access direct messages is available before the account relies on the
    conversation for privacy (ADR 0011). *Blocked by R6* for placement, timing, and exact wording; the obligation
    and the statement are confirmed.
53. **T53 — A member instance administrator appoints without the Administrator position.** Given a member
    instance administrator who does not hold Administrator and another server member, when the instance
    administrator appoints the member through the mechanism R2 defines, then the appointment succeeds and the
    target counts as a server administrator (ADR 0010; ADR 0012). *Blocked by R2* for the operation; the
    authority is confirmed.
54. **T54 — Holding the Administrator position changes nothing about instance authority.** Given a member
    instance administrator, when the test fixture grants them the Administrator position and later removes it,
    then administrator status and every confirmed administrator power are unchanged at each step, and the status
    is still evaluated from the two independent sources (ADR 0012). *Determinable*; positions are set through the
    test fixture, not the open R2 operation.
55. **T55 — Creator non-revocability covers both administrator sources.** Given private channels whose creators
    respectively hold only the Administrator position, only instance-administrator authority with a current
    membership, and both, when a server administrator attempts to revoke each creator's access, then no
    revocation takes effect and each creator keeps visibility, send, and management access (ADR 0012; ADR 0013).
    Given a creator with neither source, the same attempt revokes access as in T24. *Determinable.*
56. **T56 — Audit records survive a restart of the audit store.** Given an isolated database and the
    implementation's durable audit store, when each of the four confirmed audited actions is performed and the
    store is then closed and reopened, then each record is still present with the actor, affected resource,
    action, and time, and no copied content; a buffer that loses records when the store is reopened does not
    satisfy it. *Blocked by R6* for the storage technology, which the user has not chosen; durability itself is
    confirmed by ADR 0014, and the test is written against whichever store R6 settles.
57. **T57 — Revoking a session closes its connection without waiting for revalidation.** Given an open
    authenticated WebSocket connection, an injected clock at a point before the next 30-second revalidation,
    and a session that is revoked or ended, when the revocation is performed, then the connection is closed,
    every stream on it ends, and the closure occurs without advancing the clock, waiting for a delivery attempt,
    or waiting for a client message. Given instead a lost resource authorization (T36–T38), the connection stays
    open and only that resource's delivery stops. The propagation mechanism, close code, and what an
    expired-only session's connection does remain open (A23; ADR 0014). *Determinable* for the closure and its
    separation from resource filtering.
58. **T58 — A server administrator demotes an administrator to Member while another member administrator
    remains.** Given a server with two member administrators, when one demotes the other through the operation
    R2 defines, then the target keeps the membership, holds Member rather than Administrator, and no longer
    counts as a server administrator, while the acting administrator remains. Given a server whose only member
    administrator would be demoted, the attempt fails with `ServerRequiresAdministrator` and the position is
    unchanged. *Blocked by R2* for the operation; the authority, result, and invariant bound are confirmed by
    ADR 0015.
59. **T59 — An audited action fails when its record cannot be written.** Given the durable audit store is made
    to refuse a write, when each confirmed audited administrator action is attempted, then the action fails,
    reports failure, changes no state, and leaves no completed action without its record; when the store
    accepts the write, the action succeeds with exactly one record. *Determinable* for the coupling and
    fail-closed behaviour (ADR 0015); the atomic mechanism, storage, retention, readers, and field set remain
    R6's.

## Acceptance criteria

- [ ] Each server has exactly one ordered role ladder with exactly two positions, Member (lowest) and
  Administrator (highest); a higher position includes every permission granted at every lower position,
  whether or not the lower position is assigned.
- [ ] A permission check resolves against the member's current position, not against a set of independently
  assigned roles.
- [ ] The creating instance administrator becomes a member, holds Administrator, and names the first channel.
- [ ] Administrator counts as a server administrator and Member does not (ADR 0008).
- [ ] A newly created server has at least one administrator from creation, because the creator holds
  Administrator, which counts as a server administrator (ADR 0008).
- [ ] An instance administrator who is a current member of a server is a server administrator there, with the
  confirmed administrator powers, automatically and without a per-server appointment; a non-member instance
  administrator is not and gains no server content access (ADR 0010). The status is separate authority beside
  the ladder, independent of holding the Administrator position (ADR 0012); whether further permissions exist
  remains open (R6).
- [ ] An instance administrator can restore at least one server administrator to a server with none, from
  inside the product, without an existing administrator or per-server appointment; recovery does not by itself
  grant server content access or membership, and it does not relax the member-administrator invariant
  (ADR 0009; ADR 0010).
- [ ] Only instance administrators create servers, and an ordinary account's attempt is refused with
  `ServerCreationForbidden`.
- [ ] Any member holding the Administrator position can appoint another server member as a server
  administrator, with no instance administrator or higher authority required; a member instance administrator
  already holds the confirmed powers, including appointment. The appointment operation, interface, and
  acceptance remain R2's (ADR 0012).
- [ ] A server administrator can demote a member from Administrator to Member; the target keeps the membership
  and falls to Member, and a demotion that would leave no member administrator is refused with
  `ServerRequiresAdministrator`. The demotion operation, interface, confirmation, and audit remain R2's
  (ADR 0015).
- [ ] Holding the Administrator position changes nothing about an account's instance-administrator server
  status, and the two sources of server-administrator status are evaluated independently (ADR 0012).
- [ ] Only server administrators remove members, without requiring a reason, and a non-administrator's
  attempt is refused with `MemberRemovalForbidden`; a member instance administrator holds the authority and a
  non-member instance administrator does not (ADR 0010).
- [ ] A server administrator can remove another server administrator when at least one member administrator
  remains; a non-member instance administrator never counts (ADR 0010).
- [ ] A server never exists with zero member administrators; leaving, removal, role removal, or demotion that
  would leave zero is refused with `ServerRequiresAdministrator`, and no non-member instance administrator
  satisfies the requirement (ADR 0010).
- [ ] Any operation that would leave zero member administrators does not succeed, including under concurrent
  attempts; the mechanism that provides this is an implementation choice within the requirement (ADR 0014).
- [ ] Leaving or removal retains existing messages; rejoining requires a new invitation and starts at Member.
- [ ] Every server member can create a channel, including a private channel; a non-member—including a non-member
  instance administrator—is refused with `NotAMember` (ADR 0010).
- [ ] A server contains at least one channel throughout its existence, and deleting the last channel is
  refused with `LastChannelDeletionForbidden`; the mechanism preventing two concurrent deletions from leaving
  zero is an implementation choice within that invariant (ADR 0014).
- [ ] Non-private channels are visible to all server members, and every server member can send there.
- [ ] A private channel is visible to its creator, to explicitly added members, and to all server
  administrators, including a member instance administrator; a non-member instance administrator has no access
  (ADR 0010; ADR 0012).
- [ ] A creator cannot have private-channel access revoked while the creator counts as a server administrator,
  whether through the Administrator position, membership-conditioned instance-administrator authority, or both;
  the all-administrator visibility rule wins, and ADR 0013 confirms the member instance administrator case.
  What happens when the creator loses administrator status remains open (R4; ADR 0012).
- [ ] An explicit private-channel access grant is cleared when the added member leaves the server and rejoins;
  the member must be added again (ADR 0008). Whether removal followed by rejoin clears it, the exact instant,
  and the creator's own entitlement after leaving and rejoining remain open (R4).
- [ ] A server administrator can revoke and restore the access of a creator who does not count as a server
  administrator; while revoked, the creator cannot manage the channel, and restoration returns management. That
  state cannot arise for an administrator-creator while the status holds (ADR 0012).
- [ ] The creator manages private-channel access while they have access, and server administrators manage it
  regardless.
- [ ] Everyone who can see a private channel can send there.
- [ ] When the creator leaves, server administrators control the private channel collectively, with no
  automatic transfer.
- [ ] Any server member can issue an invitation in the first release; the code is generated at high entropy
  and stored only as a digest, never verbatim, and acceptance verifies against that digest (ADR 0011;
  ADR 0014). Acceptance is rate limited in a separate domain with its source established through the
  trusted proxy chain (ADR 0011; ADR 0014), and the implementer chooses the code's encoding and safe default
  thresholds within those properties, subject to operator override (ADR 0015). The entropy floor, length,
  digest algorithm, delivery, link mechanism, and rate-limit windows, keying, configuration keys, and refusal
  response remain open (Q7).
- [ ] An author can edit a message strictly before 24 hours and delete their own message; an edit at or after
  24 hours fails with `EditWindowExpired`, and the UI hides the edit affordance.
- [ ] Editing retains the previous version.
- [ ] Previous versions are visible only to server administrators for server messages and to instance
  administrators for direct messages; a member instance administrator holds the server-message power and a
  non-member instance administrator does not (ADR 0010); a non-administrator author cannot view their own
  previous versions, and history access grants no other access.
- [ ] Each administrator view of previous versions — a server administrator for a server message, an instance
  administrator for a direct message — is audited with the acting account, the message, the action, and the
  time, and the record copies no version content (ADR 0011).
- [ ] A server administrator, including a member instance administrator, can delete another member's server
  message; a non-member instance administrator cannot (ADR 0010). Each such deletion is audited with the acting
  account, the message, the action, and the time, and the record copies no message content (ADR 0011).
- [ ] A deleted message exposes neither its current content nor any previous version from the active store to
  any actor's read path; Concord-controlled backups remain the only approved exception, and no cache, replica,
  or event-log guarantee is approved.
- [ ] Any two registered accounts can start a 1:1 direct-message conversation, no blocking exists, a third
  account cannot access it, and an instance administrator can view its current contents. Each such
  instance-administrator access is audited with the acting account, the conversation, the action, and the time,
  and the record copies no conversation content (ADR 0011).
- [ ] Each server recovery is audited with the acting account, the affected server, the action, and the time, and
  recovery still confers no membership or server content access (ADR 0009; ADR 0010; ADR 0011).
- [ ] Each confirmed audited action produces a durable audit record that survives a restart of the process
  rather than living only in memory or as a best-effort log line (ADR 0014); the record is written as part of the
  action, and the action fails if the record cannot be written (ADR 0015); the storage technology, retention,
  readers, full field set, refused attempts, and the coupling's atomic mechanism remain open (R6).
- [ ] Audit records for the four confirmed actions contain no password, session credential, session digest,
  handshake ticket, message body, previous version, or conversation text (ADR 0003; ADR 0011).
- [ ] Users are told that instance administrators can access their direct messages, through a notice available
  before an account relies on direct messages for privacy; its placement, timing, and wording remain open
  (ADR 0011; R6).
- [ ] Audit storage, retention, readers, the full field set, whether refused attempts are recorded, and the
  coupling's atomic mechanism are not fixed by the implementation before R6 and area 6 settle them (ADR 0011;
  ADR 0015); durability and the write-with-the-action coupling are fixed (ADR 0014; ADR 0015).
- [ ] Server membership changes do not affect direct messages.
- [ ] Every authorization decision is scoped to one instance, and authority from one instance does not apply
  to another.
- [ ] A denied action changes no state.
- [ ] A client-side affordance is not an authorization decision; a direct request is refused by the same
  server-side rule.
- [ ] Every delivered event is authorized against current state immediately before delivery; a role change,
  membership removal, or access revocation stops that resource's delivery while the connection stays open and
  unrelated direct messages continue (ADR 0010; ADR 0014). The handshake presents the session cookie, with no
  ticket, and an open connection's session is revalidated at least every 30 seconds as a safety net beside that
  check (ADR 0012). When the session is revoked or ended, its open connections are closed without waiting for
  the next revalidation, and every stream on them ends (ADR 0014); what an expired-only session's connection
  does, the propagation mechanism, and the close code remain open (R5; A23). Any additional check point,
  authorization timing bound, send-refusal reporting, or reconnect rule beyond those remains open (R5).
- [ ] No permission name, remaining role detail, override rule, or configuration key is fixed by the
  implementation before the corresponding R question is answered; the Member/Administrator ladder,
  Administrator's administrator status, the separate membership-conditioned instance-administrator authority,
  appointment and demotion by a server administrator, operator-command appointment and removal of
  instance-administrator authority, the rule that the private-channel revoke power does not apply to a creator
  who counts as a server administrator, private-channel grant clearing, the recovery guarantee, the four audited
  administrator actions and their durability and write-with-the-action coupling, the closure of a revoked or
  ended session's connections, and the 30-second session revalidation are fixed by ADR 0008, ADR 0009, ADR 0010,
  ADR 0011, ADR 0012, ADR 0013, ADR 0014, and ADR 0015 and are not open mappings. Any further instance-administrator permissions and the audit record's
  storage, retention, readers, and full field set remain open. The mechanism for the concurrent invariants is an
  implementation choice within the fixed requirements, not an open policy question (ADR 0014).

## Out of scope

- Authentication mechanics, registration, sign-in, sessions, handshake presentation (ADR 0012;
  `02-authentication-and-sessions.md` A16), origin configuration, and the session-revocation bound
  (`02-authentication-and-sessions.md` A1, A21, A22, A23). The confirmed closure of a revoked or ended session's
  connections is restated above (ADR 0014); its propagation, close code, and the expired-only case stay with
  area 2 and area 4.
- Real-time delivery semantics, event log, ordering, replay, and delivery guarantees (area 4). R5 covers only
  the remaining live-connection mechanics beyond ADR 0010's confirmed delivery-time authorization, ADR 0012's
  session revalidation, and ADR 0014's closure on revocation.
- API shapes, status codes, error payloads, and generated frontend types (area 5).
- Packaging, configuration keys, defaults, audit storage, retention, and readers, and deployment topology
  (area 6). The four audited actions, their confirmed fields, and their durability are in scope above (ADR 0011;
  ADR 0014); the full field set beyond actor, affected resource, action, and time is R6's.
- Frontend extension points and whether extensions can add permissions or roles (area 7).
- Federation protocol, discovery, identity mapping, and cross-instance authority (area 8).
- Channel naming constraints, ordering, first-channel visibility, and rename or delete authority for channels
  other than the last (`01-product-domain.md` Q9, Q10).
- Invitation entropy floor, length, digest algorithm, salting or peppering, lookup, delivery, link mechanism,
  revocation, targeting, and rate-limit windows, keying, configuration keys, and refusal response
  (`01-product-domain.md` Q7). The code's high-entropy generation, digest storage, single-use rule, separate
  acceptance limit with a trusted-proxy source, and log exclusion are fixed by ADR 0011 and ADR 0014, and the
  implementer chooses the encoding and safe default thresholds within those properties (ADR 0015), as restated
  above.
- Account lifecycle, deactivation, and deletion (`01-product-domain.md` Q15).
- Markdown subset, renderer and version, rendering location, and how disallowed link or image syntax is
  displayed (`01-product-domain.md` Q14; area 4 M6). The rendering policy itself is fixed by ADR 0012: raw HTML
  is escaped and shown as text, only `http`, `https`, and `mailto` links become navigable, and no remote image
  is loaded; ADR 0011's no-raw-HTML and maintained-sanitizer rule stands with it.
- Message retention, backup, and deletion-reapply mechanics (`01-product-domain.md` Q16). The deletion ledger's
  independent protection and verifiable reapply are ADR 0014's and area 6's; this document adds no role or
  authorization consequence to them.
- Server naming, creation limits, and server deletion (`01-product-domain.md` Q5).

## Open questions

Only the user resolves these. The prefix `R` distinguishes them from `01-product-domain.md`'s `Q` numbers and
`02-authentication-and-sessions.md`'s `A` numbers. This document is `proposed` while any remains unanswered.

| # | Question | Blocks implementation? |
| --- | --- | --- |
| R1 | Role catalogue: remaining permissions for Member and Administrator, ladder management, whether every member holds a position, whether extensions can add permissions | yes (remaining permissions) |
| R2 | Privilege management: the appointment and demotion operation, acceptance or consultation, confirmation, and audit, any further path that conveys administrator status, role removal, ladder editing, creator role loss, recovery mechanism | yes (the appointment and demotion operation, remaining position changes, recovery) |
| R3 | Overrides: existence, attachment, precedence, whether confirmed rights can be removed | yes if overrides are in the first release; the existence question must be answered either way |
| R4 | Private-channel interactions: access model, removal+rejoin clearing, exact instant, creator entitlement, creator status-loss transition, added-member management, further instance-administrator visibility, "manage" scope | yes (private-channel authorization beyond the confirmed set) |
| R5 | Live-WebSocket permission mechanics beyond the delivery-time check, the 30-second session revalidation, and the confirmed closure of a revoked or ended session's connection (ADR 0014): additional send checks, any authorization timing bound, retraction, reconnect, refusal reporting, the closure's propagation and close code, what an expired-only session's connection does, and revalidation enforcement | yes with area 4 and A23 |
| R6 | Constraints: default for unmentioned actions, further instance-administrator permissions, how the invariant is maintained when the sole member administrator loses instance-administrator authority, audit storage/retention/readers/field set, the coupling's atomic mechanism, and refused attempts for the four confirmed actions while durability and write-with-the-action coupling are fixed, the direct-message access notice's placement and wording, self-actions, caching, the "other administrators" message-deletion ambiguity | yes (default-deny, cross-cutting enforcement, and the audit record's shape before audited actions are implemented) |

1. **R1 — Role catalogue.** The ladder is fixed at Member and Administrator (ADR 0008), appointment by any
   member holding Administrator is fixed (ADR 0012), and an instance administrator's server status is fixed as
   separate authority conditioned on a current membership (ADR 0012; ADR 0010). Open: the two positions'
   remaining permissions, ladder management, whether every member must hold a position, and whether a member may
   hold both positions. Further instance-administrator permissions and how that authority is appointed or
   removed are R6's, not this group's. See "R1 — Role catalogue".
2. **R2 — Privilege management.** How a member's position is assigned at invitation and rejoin is fixed at
   Member, with the creator at Administrator (ADR 0008); a server administrator may appoint another member and
   may demote a member from Administrator to Member, keeping the membership, with demotion refused where it
   would leave no member administrator (ADR 0012; ADR 0015). Open are the appointment and demotion operation,
   interface, acceptance or consultation, confirmation, authorization check, audit, and the response when the
   target is not a member; whether any further path conveys administrator status beyond creation, appointment,
   and the separate membership-conditioned instance-administrator authority; who may change a member's position
   other than by appointment or demotion, or remove a position; what role removal does to a member; what happens
   when the creator loses Administrator; whether the ladder is editable and by whom; the ADR 0009 recovery
   mechanism and its conditions; whether role changes are audited. See "R2 — Privilege management".
3. **R3 — Overrides.** Whether overrides exist, what they attach to, whether they are grants, denials, or
   both, how they take precedence over the ladder, whether they can remove a confirmed first-release right,
   whether they can grant an administrator-only power to a non-administrator, who sets them, and whether they
   survive leave and rejoin. See "R3 — Overrides".
4. **R4 — Private-channel interactions.** Whether access is a separate grant or a ladder capability; whether
   visibility can be widened beyond the confirmed creator, added members, and administrators; whether an added
   member may manage others; whether an administrator can be removed from a private channel; any further
   instance-administrator visibility beyond the member condition; whether removal followed by rejoin clears a
   grant, the exact instant, and the creator's own entitlement after leaving and rejoining; what happens when
   the creator loses administrator status, whether revocation becomes available at that instant, and its effect
   on channel management (the revocation conflict itself is settled: ADR 0012; ADR 0013); visibility of earlier
   messages and previous versions; what "manage" includes; what happens on creator removal, demotion, or
   privacy change. See "R4 — Private-channel interactions".
5. **R5 — Permission revocation on live WebSockets.** The delivery-time check is fixed: every event is
   authorized against current state immediately before delivery, a lost access stops that resource's delivery,
   the connection stays open, and unrelated direct messages continue (ADR 0010). The handshake presents the
   session cookie and an open connection's session is revalidated at least every 30 seconds (ADR 0012), which is
   a session safety net, not an authorization timing bound. When the session is revoked or ended, its
   connections are closed without waiting for that revalidation (ADR 0014). Still open: whether checks also
   happen at the handshake, subscription, or send; any authorization timing bound beyond the delivery check;
   retraction of delivered events; reconnect behaviour; how a refusal is reported; how the closure reaches a
   live connection and what close code it uses; what an expired-only session's connection does; and the
   revalidation's enforcement (A23). See "R5 — Permission revocation on live WebSockets".
6. **R6 — Constraints and enforcement edges.** The default for actions outside the matrix; any further
   permissions for instance administrators (the status is fixed as separate authority by ADR 0012); how the
   member-administrator invariant is maintained when the sole member administrator loses instance-administrator
   authority (ADR 0010 leaves the mechanism open); the audit record for the four confirmed administrator actions
   — storage, retention, readers, the full field set beyond the actor, affected resource, action, and time,
   whether refused attempts are recorded, and the coupling's atomic mechanism — while the audited actions
   themselves, the no-content-copy rule, durability, and write-with-the-action coupling are fixed (ADR 0011;
   ADR 0014; ADR 0015); the direct-message
   access notice's placement, timing, and wording; self-removal and self-demotion; whether denials disclose
   resource existence; whether authorization may be cached and for how long; the "other administrators"
   message-deletion ambiguity; whether server deletion exists; and whether role, access, and removal changes are
   audited. The mechanism for the member-administrator and last-channel invariants under concurrency is an
   implementation decision within the fixed requirements (ADR 0014), not a question here. See "R6 — Constraints,
   defaults, and enforcement edges".

## Dev plan

Stages are provisional. R1 gates the real catalogue and every check that names a role; R2 gates the appointment
and demotion operations, ladder editing, and the recovery mechanism; R3 gates overrides; R4 gates private-channel
authorization beyond the confirmed set; R5 gates the remaining live-connection mechanics beyond ADR 0010's
delivery-time check, ADR 0012's session revalidation, and ADR 0014's closure on revocation; R6 gates the default
for unmentioned actions, the cross-cutting policy edges, and the storage, retention, readers, field set, and
atomic mechanism of the audit records the confirmed actions require. Durability and write-with-the-action
coupling (ADR 0014; ADR 0015) and the concurrency mechanism within the confirmed invariants are not policy gates:
the first two are fixed, and the second is the implementer's choice within the requirement. Implementation starts only when the user asks for it separately, and this document
cannot become `active` until every open question above is answered.

1. Ladder model and evaluator: the two positions Member and Administrator, monotonic inheritance,
   unassigned lower positions, position-based checks, and test-defined capability tokens. No permission
   beyond the confirmed rights is fixed. This stage covers the confirmed ladder semantics only (ADR 0001;
   ADR 0008).
2. Membership and server administration: creation grants membership and Administrator, which counts as a
   server administrator (ADR 0008), so creation satisfies the member-administrator invariant; an instance
   administrator counts where it holds a current membership, as separate authority beside the ladder and
   independent of the Administrator position (ADR 0012), and a non-member does not and has no server content
   access (ADR 0010); only instance administrators create servers; only server administrators remove
   members without a reason; administrator-to-administrator removal while one member administrator remains; the
   member-administrator invariant for leaving, removal, role removal, and demotion; enforcement of the
   invariant under concurrency by a mechanism chosen within the requirement (ADR 0014); the ADR 0009 recovery
   guarantee, including for a non-member, without relaxing the refusal rule, without granting membership or
   content access, and with the confirmed durable recovery audit (ADR 0010; ADR 0011; ADR 0014); rejoin starts at
   Member. Further instance-administrator permissions remain open (R6).
   The appointment and demotion *operations* remain gated by R2, though their authority — any member holding
   Administrator may appoint, and a server administrator may demote to Member subject to the invariant — is
   fixed (ADR 0012; ADR 0015); ladder editing remains gated by R2; the recovery audit record's storage,
   retention, readers, and further fields are R6's.
3. Channel authorization: at least one channel, the last-channel refusal, creation by every member including
   private channels, non-private visibility and posting for all members, the confirmed private-channel
   visibility set, creator and administrator management, revoke and restore for a creator who is not a server
   administrator, the all-administrator rule that makes an administrator-creator's access non-revocable
   (ADR 0012; ADR 0013), collective control after creator departure, clearing an explicit access grant when an
   added member leaves and rejoins (ADR 0008), and denial without state change. The creator status-loss
   transition remains gated by R4, and the mechanism preventing concurrent last-channel deletions from leaving
   zero is an implementation choice within the confirmed invariant (ADR 0014), not a policy gate.
4. Invitation authority and membership entry: any member issues an invitation in the first release; a
   non-member, including a non-member instance administrator, is refused (ADR 0010); the code is high-entropy
   and stored only as a digest (ADR 0014), while acceptance remains area 2's and `01-product-domain.md` Q7's; a
   first-time member and a rejoin both receive Member (ADR 0008).
5. Message and history authorization: author edit and delete within the 24-hour rule, the administrator's
   deletion of another member's server message, previous-version visibility for server and direct messages,
   the non-administrator author's exclusion, history granting no other access, direct-message participants,
   and instance-administrator viewing of current direct-message contents. The audit obligations for these
   administrator reads and the administrator deletion are stage 8's (ADR 0011). Administrator edit, other
   administrator deletion, and instance-administrator direct-message deletion remain open (Q13, R6).
6. Enforcement surfaces: HTTP operations authorize against current state; every decision is instance-scoped;
   denials change no state; client affordances are not authorization. Every delivered WebSocket event is
   authorized against current state immediately before delivery, so a lost access filters that resource's
   delivery while the connection and unaffected direct messages continue (ADR 0010; ADR 0014). The handshake
   presents the session cookie and an open connection's session is revalidated at least every 30 seconds beside
   that check (ADR 0012); when the session is revoked or ended, its connections are closed without waiting for
   that revalidation, while a lost resource authorization only filters the resource (ADR 0014). The closure's
   propagation and close code, the expired-only case, and the revalidation's enforcement are A23's and area 4's.
   Any additional checkpoint, timing bound, send-refusal reporting, retraction, or reconnect rule is R5's;
   authentication and handshake origin remain `02-authentication-and-sessions.md`'s.
7. Catalogue and privilege integration: once R1 to R6 are answered, fill in the remaining Member and
   Administrator permissions, ladder management, the appointment operation and demotion, overrides, further
   instance-administrator permissions, the recovery mechanism, private-channel details, the default for
   unmentioned actions, configuration keys, and the remaining live-connection mechanics beyond ADR 0010's
   delivery-time check, ADR 0012's session revalidation, and ADR 0014's closure on revocation, including any
   authorization bound. This stage also reconciles the derived floors with the catalogue and must not remove a
   confirmed first-release right without superseding the decision that grants it.
8. Administrator audit records and the direct-message access notice: the four confirmed audited actions — an
   instance administrator viewing current direct-message contents, an administrator viewing previous versions,
   a server administrator deleting another member's server message, and server recovery — each writing a durable
   record (ADR 0014) naming the actor, the affected resource, the action, and the time and copying no content
   (ADR 0011); and a notice telling users that instance administrators can access direct messages. The record is
   written as part of its action, and the action fails if it cannot be written (ADR 0015). The record's storage,
   retention, readers, full field set, atomic coupling mechanism, and refused-attempt behaviour, and the
   notice's placement and wording, remain R6's and area 6's; this stage cannot be completed before they are
   answered.
