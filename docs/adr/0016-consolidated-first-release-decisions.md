# 0016 Consolidated first-release decisions

- **Status:** accepted, 2026-11-28
- **Supersedes:** 0001, 0002, 0003, 0004, 0005, 0006, 0007, 0008, 0009, 0010, 0011, 0012, 0013, 0014, 0015
- **Amended by:** 0017 (adds AUTH-16, RT-8, AUD-5; extends DOC-2); 0018 (adds AGT-1 to AGT-6, MSG-11; EXT-4
  superseded by EXT-5); 0019 (adds AGT-7 to AGT-19; AGT-5 superseded by
  AGT-7); 0020 (answers the remaining spec questions by question ID; adds ADM-14, MSG-12); 0021 (adds MSG-13,
  SRV-14, ADM-15 including ADM-15a, AGT-20; narrows AUTH-11 and MSG-1; revises ADR 0020 A1d, Q9c, M4b, M4c, M4i);
  0022 (adds AGT-21 to AGT-24); 0023 (supersedes OPS-1 with a revised OPS-1; revises ADR 0020 O1a, O1b, O1c / E1a);
  0024 (adds UI-1 to UI-4); 0025 (adds UI-5); 0026 (adds UI-6); 0027 (adds UI-7)

## Context

ADRs 0001 to 0015 were written as a chain: each later record narrowed items an earlier one left open, and two
changed a clause of an earlier one. To know what was decided, a reader had to apply fifteen records together. The
user approved merging them into this one record.

This record lists the end state of every decision in those fifteen records, grouped by topic. As first written it
**changed no policy and resolved no open question**. Later records (0017–0027) amend it in place, and each amended
or added entry carries that record's number in its source tag. It holds the decisions only. The superseded records
are kept unchanged apart from their status line; their context, options considered, and consequences remain the
rationale for the decisions here, and the source tag after each decision names the record to read for it.

Open items are not listed here. They are in `docs/open-decisions.md`, split into decisions that need the user and
choices delegated to the implementer.

If this record leaves out or misstates something a superseded record decided, that is a documentation defect: the
superseded record's decision still applies, and this record is corrected to match it (DOC-3).

Decision IDs are stable. Specifications cite them (for example `AUTH-6`) instead of restating the decision. A
later decision that changes one of them supersedes this record or the affected IDs explicitly.

## Decisions

### ARCH — Architecture and scope

- **ARCH-1** Concord is a modular monolith: one backend application and one frontend application in this
  repository, in separate frontend and backend directories at the repository root. Backend modules communicate
  in-process; the frontend is a separate build artifact that talks to the backend over the network. (0001)
- **ARCH-2** The first release runs a single backend process. Nothing assumes multiple backend processes or
  replicas, a shared cache, or a message broker. Dragonfly and Ceph S3 are available but not adopted; nothing may
  assume either. (0001)
- **ARCH-3** PostgreSQL holds all durable state — accounts, servers, channels, messages, roles, and the event
  log — and anything kept elsewhere must be reconstructible from it, with exactly one exception: the deletion
  ledger (MSG-7). No other external durable store is approved, and the exception does not cover replicas, caches,
  extension data, event-log archives, or anything else. A PostgreSQL backup is a copy of that state, not a second
  store. (0001; 0010; 0014)
- **ARCH-4** HTTP carries request/response operations and WebSockets carry real-time chat updates, both served by
  the same backend process. (0001)
- **ARCH-5** One deployment is one instance, holding its own accounts, servers, channels, and messages. (0001)
- **ARCH-6** First-release scope: private, invitation-only servers containing channels with real-time text chat;
  1:1 direct messages; editable and deletable messages. File uploads are deferred. Voice and video are out of
  scope. (0001)
- **ARCH-7** Later work, each separate from the first release: federation, horizontal scaling, runtime plugins,
  GitLab SSO, and file uploads. Federation means independently resourced departments inside one trusted corporate
  environment running their own deployments, discovering each other's users, exchanging direct messages, and
  joining other departments' servers and channels. No federation protocol, discovery mechanism, identity mapping,
  or trust model is approved. The event log is internal to one deployment and is not a federation transport.
  Federation is an organizational growth path, not a load one; it settles nothing about how one instance scales.
  Recommended: one department owns the later federation effort, and its security and trust model gets a
  specification of its own before that work starts. (0001; 0012)

### ID — Identity and accounts

- **ID-1** Identities are instance-aware: every account and every referenced entity is identified together with
  the instance it belongs to. (0001; 0002)
- **ID-2** A username is unique within an instance and is the account's sign-in handle. Display names need not be
  unique. (0002)
- **ID-3** Registration is open: anyone who can reach a deployment may register, which creates an account, with no
  invitation. (0001)
- **ID-4** An account may join multiple servers and holds at most one membership per server. (0002)

### AUTH — Authentication, sessions, and credentials

- **AUTH-1** The first release signs in with a local username and password. GitLab SSO is deferred, not
  rejected; local sign-in and SSO are both intended to be available eventually. (0001)
- **AUTH-2** A session is a server-side, revocable record bound to one instance and one account; session state is
  held in PostgreSQL or is reconstructible from it. Sign-in creates it, and its opaque credential is carried in a
  browser cookie. Once a session is revoked, expired, or signed out, its credential authenticates nothing, on
  HTTP or on a WebSocket. (0003)
- **AUTH-3** PostgreSQL stores only a digest of the session credential, never the credential. (0003)
- **AUTH-4** The session credential is generated by a CSPRNG, carries at least 128 bits of entropy, and is
  independent of the account, the instance, the time, and every other predictable input. It is never logged and
  never stored verbatim. (0004)
- **AUTH-5** Neither the session credential nor anything the WebSocket handshake presents appears in a URL path,
  query string, or fragment, or anywhere a `Referer` header, browser history, proxy log, or server access log
  would carry it. (0005)
- **AUTH-6** A session lasts at most 30 days from creation, with a 7-day idle timeout from its last authenticated
  use. The limits are independent and the session ends at whichever comes first. Authenticated use resets the
  idle window and never the absolute deadline, so no session slides past 30 days. (0012)
- **AUTH-7** The session cookie always carries `Secure` and `HttpOnly`, which are never dropped or relaxed. It is
  host-only, with a `__Host-` prefixed name, `SameSite=Lax`, `Path=/`, and no `Domain` attribute. (0004; 0012)
- **AUTH-8** The CSRF defence is a synchronizer token that the server issues to the page through a response the
  page can read; state-changing requests present it and the server validates it. The token is not the session
  cookie. JavaScript never reads the session cookie, and `HttpOnly` is never relaxed and the credential never
  copied into a script-readable place for CSRF. `SameSite=Lax` supports the defence and does not replace it.
  (0005; 0012)
- **AUTH-9** Passwords are hashed with Argon2id. An accepted password is 12 to 128 characters long. (0012)
- **AUTH-10** Registration performs no email verification. The first release has no self-service password reset
  and no self-service account recovery: an account that loses its password has no in-product path back. (0012)
- **AUTH-11** A signed-in account may change a password it knows. The new password must meet AUTH-9. This is not
  a reset or recovery path. On success every other session of the account is revoked, and the session that made
  the change stays valid; the account is not signed out and does not have to sign in again. Each revoked
  session's WebSocket closes under WS-8. *Narrowed by 0021:* the changing session continues under a replaced
  session row and cookie, and its own WebSockets close with "session renewed" and reconnect. (0013; 0015; 0021)
- **AUTH-12** An instance administrator may end an account's session. An instance administrator may never set,
  reset, or recover an account's password, and the first release has no in-product administrator credential
  reset. The operator-run reset command outside the product (ADR 0020 A9a) is a separate path. Ending a
  session is audited (AUD-1) and closes that session's WebSocket immediately (WS-8). Ending one session does not
  close unrelated connections. (0003; 0012; 0015)
- **AUTH-13** Deployment setup is an explicit operator-run command-line action that creates the first instance
  administrator. It completes before public registration opens: registration is refused until then and open
  without an invitation afterwards. The first registrant is never promoted, and no registration grants
  instance-administrator authority. (0002; 0003; 0012)
- **AUTH-14** Registration, sign-in, and invitation acceptance are each rate limited in the first release,
  operator-configurable, and limited as three separate domains, so a limit in one never consumes or locks out
  another. The client source a limit counts is established through the deployment's configured trusted proxy
  chain: a forwarding header is honoured only when it comes from a configured trusted proxy, and an untrusted
  request cannot choose the value the limit is keyed on. The implementer chooses safe default thresholds, and the
  operator can override them. (0003; 0011; 0014; 0015)
- **AUTH-15** When GitLab SSO is added, an SSO sign-in never links to an existing account just because the
  username matches. Linking requires proof that the requester controls the account, by a method the user
  approves. The first release implements no SSO flow. (0003)
- **AUTH-16** Session lifetime (AUTH-6) and cookie attributes (AUTH-7) are fixed in the product, and no operator
  configuration key changes them. (0017)

### WS — WebSocket authentication and live sessions

- **WS-1** The session is authenticated during the WebSocket handshake, before the connection is upgraded. A
  handshake whose credential is missing, invalid, expired, or revoked is refused before the upgrade. A message
  sent after the handshake is never an authentication step, and there is no first-message fallback. (0003; 0006)
- **WS-2** The handshake presents the session with the same session cookie the HTTP API uses. The first release
  has no separate handshake ticket. (0012)
- **WS-3** Approved origins come only from trusted operator configuration or a trusted configured base URL. They
  are never derived from the request: not from `Origin`, `Host`, `X-Forwarded-Host`, `Referer`, or any other
  value the request supplies. (0004)
- **WS-4** If the approved-origin configuration is missing, empty, or unusable, every handshake is refused. A
  missing configuration never means that every origin is approved. (0004)
- **WS-5** A handshake is refused when its `Origin` is absent, empty, the literal `null`, or not a single
  well-formed serialized origin, even when the configuration is valid. A handshake is accepted only when the
  configuration supplies a list, the request presents exactly one well-formed origin, and that origin is on the
  list. The first release has no way to authenticate a non-browser client that sends no `Origin`. (0005)
- **WS-6** Approved origins are listed explicitly, one entry per origin naming its scheme, host, and port.
  Wildcard entries of any kind are not accepted. A configuration that contains one is invalid and never widens
  the approved set. Each entry approves exactly the origin it names, so a subdomain is approved only by its own
  entry. (0005; 0006)
- **WS-7** The origin check is required in addition to cookie attributes and the CSRF defence. `SameSite=Lax` is
  never a substitute for it. (0004; 0012)
- **WS-8** An open connection's session is revalidated against current session state at least every 30 seconds.
  This is a safety net beside the per-event authorization in RT-5, not a timing bound on authorization changes.
  When a session is revoked or ended (sign-out, revocation, an administrator ending it, or the other-session
  revocation in AUTH-11), every WebSocket it authenticates is closed straight away, without waiting for the next
  revalidation, a delivery attempt, or a client message. A session that only reached its absolute or idle
  deadline is a separate case. (0003; 0012; 0014; 0015)
- **WS-9** A session event and an authorization event are handled differently. When a session is revoked or
  ends, the connection closes and every stream on it ends. When access to one resource is lost, delivery stops
  for that resource only, under RT-6, and the connection stays open. (0014)

### ADM — Roles, administrators, and recovery

- **ADM-1** Each server has one ordered role ladder. A higher position includes every permission of the
  positions below it, whether or not anyone holds those positions, and permission checks resolve against a
  position. (0001)
- **ADM-2** The first-release ladder has exactly two positions: Member, the lowest, and Administrator, the
  highest. It has no third position and no second ladder position that counts as administrator; adding either
  needs a new decision. (0008)
- **ADM-3** The highest ladder position always counts as a server administrator. Member does not.
  Administrator includes every permission Member has. (0007; 0008)
- **ADM-4** Every server-administrator status carries all of the confirmed server-administrator powers:
  appointing server administrators, demoting an Administrator to Member, removing members, seeing every private
  channel and managing its members, viewing previous versions of server messages, and deleting another member's
  server messages. (0002; 0007; 0008; 0010; 0015)
- **ADM-5** A member who joins or rejoins by invitation receives Member. The creator receives Administrator at
  creation. Another member reaches Administrator by appointment from a server administrator (ADM-10); recovery
  can also confer it (ADM-14), and no other route exists (ADR 0020 R2g). (0008; 0012; 0020)
- **ADM-6** An instance may have several instance administrators. Instance-administrator authority is separate
  authority, evaluated beside the ladder; it is not the Administrator position and does not depend on holding
  it. An instance administrator who is a current member of a server is a server administrator there,
  automatically and without a per-server appointment, and holds every ADM-4 power. An instance administrator who
  is not a member is not a server administrator there and gains no access to that server's channels, messages,
  history, membership, or channel grants. (0002; 0008; 0010; 0012)
- **ADM-7** Only instance administrators create servers. (0002)
- **ADM-8** Instance-administrator authority is granted and removed only by an operator-run command-line action,
  the same kind of action as setup (AUTH-13). It is never an in-product operation by another administrator and
  never a side effect of registration. Removal is subject to ADM-9. (0015)
- **ADM-9** A server must never exist without at least one server administrator who is a current member. Any
  operation that would leave none is refused until another member administrator is appointed: leaving, removal,
  role removal, demotion, loss of the Administrator position, removal of instance-administrator authority, or
  anything else. A non-member instance administrator never satisfies the rule; a member instance administrator
  does. Operator actions get no exception. (0002; 0010; 0012; 0015)
- **ADM-10** Any server administrator, whether through the Administrator position or through member
  instance-administrator authority, may appoint another server member as a server administrator, and may demote
  a member from Administrator to Member. No higher authority or per-server approval is needed. Demotion keeps the
  membership; it is neither removal nor leaving. The last holder of the Administrator position can be demoted
  only while another member administrator, such as a member instance administrator, remains. (0002; 0012; 0015)
- **ADM-11** Whenever a server has no server administrator, an instance administrator can always restore at
  least one from inside the product. That holds without an existing server administrator or a prior appointment,
  on a server where nobody holds Administrator, and on a server the acting instance administrator does not
  belong to. The capability belongs to instance-administrator authority, not to server-administrator status. No
  prerequisite may make recovery unavailable, and the route cannot require an existing server administrator to
  act. Recovering a server does not by itself give the actor content access, membership, or server-administrator
  status there, except in the self-join cases ADM-14 and ADM-15 allow. Recovery is a safety net beside ADM-9, not
  a relaxation of it: refusal checks stay, and a zero-administrator state is never acceptable. Recovery is audited
  (AUD-1). (0009; 0010; 0011)
- **ADM-12** Only server administrators may remove members, and they need give no reason. Removal is subject to
  ADM-9, and one server administrator may remove another while at least one remains. Leaving is separate from
  removal. (0002)
- **ADM-13** An account that loses server-administrator status stops receiving events for private channels it
  is no longer authorized to see, and its connection stays open (RT-6; WS-9). (0015)
- **ADM-14** Recovery can grant the Administrator position to a current member the acting instance administrator
  picks. When a server has no members at all, the acting instance administrator may make themselves its member and
  Administrator. *Widened by ADM-15 (0021):* the same self-join is allowed when members exist but none is usable.
  Those are the only cases in which recovery confers membership, and they are audited. (0020 R2c; 0021)
- **ADM-15** A deactivated or restore-locked member administrator does not count when deciding whether a server
  needs recovery. ADM-9's refusal rule still counts every member administrator. Recovery's precondition, that no
  usable member administrator exists, is read from current state and re-checked inside the recovery transaction.
  Recovery cannot grant Administrator to an unusable member; when no member is usable, the actor may self-join as
  under ADM-14; this clause is ADR 0021's ADM-15a. (0021)

### SRV — Servers, channels, membership, and invitations

- **SRV-1** Servers are private and invitation-only. The instance administrator who creates a server
  automatically becomes a member and holds Administrator. (0002)
- **SRV-2** A server contains at least one channel for its whole existence. Creation supplies the first channel,
  which the creator names. Deleting the last channel is refused. There is no minimum of two. (0002)
- **SRV-3** In the first release every server member may create a channel, including a private one. (0002)
- **SRV-4** Non-private channels are visible to all server members, and in the first release every member can send
  messages in them. (0002)
- **SRV-5** A private channel is visible to its creator (unless that access is revoked under SRV-7), to server
  members explicitly added to it, and to all server administrators. Everyone who can see it can send messages
  there. (0002)
- **SRV-6** The creator may add or remove members while the creator has access, and server administrators may do
  so at any time. While the creator's access is revoked, the creator cannot manage the channel; restoring access
  restores management. If the creator leaves, server administrators control the channel collectively, and it
  does not pass automatically to any one person. (0002)
- **SRV-7** A server administrator may revoke and restore the creator's access, except that the revoke power does
  not apply while the creator counts as a server administrator, through the Administrator position or through
  member instance-administrator authority. The rule that every administrator sees every private channel wins.
  (0002; 0012; 0013)
- **SRV-8** If an added member leaves the server and rejoins, their explicit access grant is cleared and they
  must be added again. (0008)
- **SRV-9** Leaving or being removed from a server keeps the member's existing messages. Rejoining needs a new
  invitation and starts at Member. Server membership changes do not affect direct messages. (0002)
- **SRV-10** Apart from the creator's automatic membership, joining a server is invitation-only. In the first
  release any server member may issue invitations. (0002)
- **SRV-11** An invitation is single-use and admits at most one membership: once accepted it is no longer valid,
  and an account that is already a member gains no second membership from another code. It is valid until 24
  hours after issuance and invalid at exactly that instant and afterwards. (0002; 0011)
- **SRV-12** An invitation code is a bearer secret generated by a CSPRNG at high entropy and is not derivable from
  the server, the issuer, an account, the issue time, or any other predictable input. Only a digest of it is
  stored, never the code itself, and acceptance checks the presented code against that digest. The implementer
  chooses the exact encoding. (0011; 0014; 0015)
- **SRV-13** An invitation code never appears in a log Concord writes: not in application logs, access logs, error
  bodies, crash reports, metric labels, or audit records, whether it is delivered as a link or as a bare value.
  It may be delivered as a link only when neither the invitation page nor any redirect sends the code to another
  origin in a `Referer` header, and the server does not log the request line, path, or query containing it. An
  invitation link does not weaken AUTH-5, because an invitation code is neither a session credential nor a
  handshake credential. (0011)
- **SRV-14** When a member leaves, is removed, or deletes their account, every unaccepted invitation they issued
  becomes invalid immediately. Server administrators can list a server's outstanding invitations (issuer and times,
  never the code). (0021)

### MSG — Messages, history, deletion, backup, restore, and rendering

- **MSG-1** Authors may edit and delete their own messages. An edit is allowed only before 24 hours after
  creation; at that instant and afterwards the UI hides the edit control and the API returns an error. Each edit
  keeps the previous version. An author acts only on messages they can currently see (ADR 0021 R7a). (0002; 0021)
- **MSG-2** Previous versions are visible only to server administrators, for server messages, and to instance
  administrators, for direct messages. An author who is not an administrator cannot see their own previous
  versions. Each view of a previous version is audited (AUD-1). Seeing previous versions gives no other access,
  such as to current content or to edit or delete. (0002; 0011)
- **MSG-3** Previous versions are kept for a configurable fixed period, 90 days by default, and are not available
  afterwards. (0002)
- **MSG-4** Deleting a message removes its current content and all previous versions from the active store.
  (0002)
- **MSG-5** Concord-controlled backups may still hold deleted content; this is the only approved exception, and
  the default backup retention is 90 days. Copies recipients saved independently are outside Concord's control
  and do not justify any other retention. (0002)
- **MSG-6** Server administrators may delete other members' server messages, and each such deletion is audited
  (AUD-1). (0002; 0011)
- **MSG-7** The deletion ledger is the durable record that lets a restore identify messages deleted after a backup
  was taken. It lives in a protected store outside the database being restored and is deliberately not
  reconstructible from it. It must last at least as long as any backup that could contain deleted content. Its
  protection is independent of that database: restoring the database, handling its backups, or compromising
  either must not give write access to the ledger or the ability to discard it. (0010; 0014)
- **MSG-8** Before restored data is exposed to any user, a restore must complete all of these steps against the
  restored data:
  1. Reapply the deletion ledger. The procedure must establish, not assume, that the ledger is intact, that it
     covers the period the restore needs, and that the reapply completed.
  2. Enforce edit-history retention (MSG-3).
  3. Invalidate every session in the restored data.
  4. Invalidate every outstanding invitation in the restored data.
  5. Require every account to sign in again, which step 3 ensures.

  If the ledger is unavailable or incomplete, or fails verification, the restore stops before exposure.
  (0002; 0010; 0014; 0015)
- **MSG-9** *Narrowed by MSG-12 (0020).* A restore rolls back any password changed after the backup, because the
  earlier hash comes back. MSG-12 settles how that is handled: affected accounts are locked until an operator reset
  (ADR 0020 A9a, M4i). No other reset, notification, or re-authentication mechanism is approved. (0015; 0020)
- **MSG-10** Message bodies may be Markdown or plain text. Rendering is safe by construction everywhere the
  product renders a body, including direct messages and previous versions, and on the server as well as the
  client:
  - Only a restricted subset renders: emphasis and strong text, lists, blockquotes, inline and fenced code, and
    links.
  - Raw HTML is escaped and shown as text. It is never interpreted, and a message containing it is not rejected.
  - Only `http`, `https`, and `mailto` links are navigable. A link with any other scheme renders as inert text.
  - Rendering never loads a remote image.
  - The renderer is a maintained sanitizer or allowlist renderer, which the implementer selects and pins, taking
    on the obligation to apply its security updates.

  (0002; 0011; 0012; 0015)
- **MSG-11** Content sent to a model provider outside the deployment (AGT-6) is outside Concord's control and
  outside the deletion guarantee in MSG-4 and MSG-8, like copies that recipients save themselves (MSG-5). This
  approves no other retention by Concord. (0018)
- **MSG-12** The deletion ledger also records password-change events, by account and time only and never with a
  hash. A restore uses them to lock every account whose password changed after the backup, until an operator resets
  it. (0020 M4i)
- **MSG-13** The ledger also records channel deletion, account deletion, operator deactivation and reactivation, and
  instance-administrator grants and revokes, and agent removals from channels, with identifiers and times only. A
  restore reapplies them all. Ledger writes, cancellation, anchoring, and restore-required mode follow ADR 0021.
  (0021)

### DM — Direct messages

- **DM-1** Any two registered accounts may start a 1:1 conversation without sharing a server. The first release has
  no user blocking. (0002)
- **DM-2** Instance administrators may view current direct-message contents, and each such view is audited
  (AUD-1). Users are told that instance administrators can access their direct messages, before an account relies
  on direct messages for privacy. (0002; 0011)

### RT — Real-time events and delivery

- **RT-1** A write that must produce a real-time effect records a domain event in the same PostgreSQL transaction
  as the state change. Delivery reads the log only after commit and never publishes ahead of it, so a crash
  between commit and delivery loses no event. (0001)
- **RT-2** Each channel and each direct-message conversation is a separate stream, and each event in a stream takes
  the next value of an explicit per-stream counter. A lower value always commits before a higher one in the same
  stream. A database sequence, identity column, or insert timestamp is not the ordering value. No order is claimed
  across streams, whether between channels, between conversations, or between a message stream and a control
  stream, and clients must not infer causality from arrival order across streams. History is read in the same
  per-stream order as delivery. An edit or delete event takes a later counter value and does not reorder the
  message. (0012)
- **RT-3** Delivery is at-least-once. An event may arrive more than once, but a committed event is never silently
  dropped for an authorized connection. Clients deduplicate by the event's stable identifier, which is not an
  ordering value. A client that cannot resume resyncs current state over HTTP and subscribes from the current end,
  so message history never depends on event-log retention. (0012)
- **RT-4** Event rows carry identifiers and metadata, never a message body. A client gets the body from the HTTP
  write result or the active store. The active store's deletion state always governs, so a replayed creation
  event never brings back a deleted body. (0012)
- **RT-5** Every event is authorized against current state immediately before it is sent to a connection. A
  subscription check, if one exists, is never the only gate. (0010)
- **RT-6** When an account loses access to a resource, through membership removal, loss of a role or
  administrator status, or private-channel revocation, delivery of that resource's events stops. The connection
  stays open and delivery continues for every resource it still has access to. A server-scoped change never stops
  direct-message delivery. This rule fixes where the decision is made; it sets no bound on how fast the change
  propagates. Content already delivered is not retracted. (0010)
- **RT-7** A sender who cannot see the target resource is refused, and no message or event is written. (0010)
- **RT-8** Database backups include event-log rows, because a backup is a copy of PostgreSQL state (ARCH-3).
  (0017)

### AUD — Audit and disclosure

- **AUD-1** These actions are audited: an administrator action on an account's credential or session, including
  ending a session; an instance administrator viewing current direct-message contents; an administrator viewing
  previous versions; a server administrator deleting another member's server message; and an instance
  administrator recovering a server. (0003; 0011; 0015)
- **AUD-2** Each audit record names the acting account, the affected account or resource, the action, and the
  time. It identifies the access and never copies content. It never contains a password, a password hash, a
  session credential or digest, or an invitation code. (0003; 0011; 0014)
- **AUD-3** Audit records are durable. They survive a process restart and are never only in memory, only a
  best-effort log line, or only on a stream the operator may not collect. (0014)
- **AUD-4** An audit record is written as part of the action it records. If the record cannot be written, the
  action fails and reports the failure. This rule adds no audited actions. (0015)
- **AUD-5** Audit records are stored in PostgreSQL (ARCH-3). (0017)

### API — HTTP contract

- **API-1** The backend's OpenAPI schema is the source for the generated frontend TypeScript. The output is
  deterministic, committed to the repository, and never edited by hand. CI regenerates it and fails on drift,
  naming the files that differ. A generated type does not promise anything about authorization at runtime. (0001;
  0012)
- **API-2** HTTP operations live under `/api/v1`. The first release has one active contract version, and changes
  within it are additive only: new operations, new optional fields, and new event types. An existing field's
  name, type, meaning, and whether it is required never change, so an older generated client keeps working. A
  change that cannot be made additively needs a new contract version, which is later work. (0012)
- **API-3** HTTP list responses paginate by an opaque cursor that marks a position in a defined order, never by an
  offset. The position for resuming a real-time event stream is per stream and is not an offset either. Every list
  read is authorized per request. (0012)

### OPS — Packaging, deployment, and migrations

- **OPS-1** *Superseded by the revised OPS-1 of 0023, stated here in full. The earlier text published the frontend
  as a separate deployable npm package and deferred names, versioning, and publication.* The backend and the
  prebuilt default frontend are distributed together as one PyPI package, mainly for distribution and embedding;
  PyPI is not the only way to run it. No npm package is published. The package name, release version, and
  publication are ADR 0020 O1a, O1b, and O1d as revised by ADR 0023. (0001; 0012; 0023)
- **OPS-2** A supported deployment serves the frontend and the API from one public origin. A reverse proxy
  terminates TLS, serves the frontend, and forwards HTTP and WebSocket traffic to the backend, which is reachable
  only through that proxy. The approved-origin list holds one explicitly configured entry for the deployment, and
  each staging or preview host still needs its own entry. Split-origin and CORS deployments are not part of the
  first release. TLS is required, because the `Secure` cookie needs it. (0004; 0012)
- **OPS-3** Migrations are forward-only, and no down-migration ships. Rolling back a release that migrated the
  schema means restoring a pre-upgrade backup with the previous packages, which loses writes made after the
  backup and must pass the MSG-8 gate. Rollback is documented as a restore, not as a reverse migration. (0010;
  0012)

### EXT — Extensibility

- **EXT-1** Extensibility is trusted and build-time: operators add their own trusted code when building the
  packages. The runtime loads no untrusted third-party code, and an extension runs with the trust of the build
  that included it. Runtime plugins are later work. (0001; 0012)
- **EXT-2** The frontend exposes a formal, documented, versioned build-time extension API, starting at v1, and an
  extension declares the interface version it targets. At a minimum, v1 has a versioned manifest in which an
  extension declares that version, and at least one documented navigation contribution point. (0012; 0014)
- **EXT-3** A frontend extension cannot bypass backend authorization, the generated contract, the CSRF defence,
  the WebSocket handshake and origin check, or the rendering policy. (0012)
- **EXT-4** *Superseded by EXT-5 (0018), which adds the agent interface as the one exception.* The backend has
  none of the following: a plugin API, hook registry, manifest, dynamic loader,
  contributed routes, permissions, roles, or event types, or a stable internal module API. Its internals carry no
  compatibility promise. Operators extend the backend by changing or adding source, including migrations, in
  their own build of the backend package, and they maintain that change themselves. A later backend interface
  would need its own decision. (0001; 0012)

- **EXT-5** Except for the agent interface in AGT-2, the backend has none of the following: a plugin API, a hook
  registry, a manifest, a dynamic loader, contributed routes, permissions, roles, or event types, or a stable
  internal module API. Its internals carry no compatibility promise. Operators extend the backend by changing or
  adding source, including migrations, in their own build of the backend package, and they maintain those changes
  themselves. Any further backend interface needs its own decision. (0018)

### AGT — Backend agents

- **AGT-1** A developer defines an agent in the backend source with PydanticAI, giving it its own purpose,
  instructions, model, and toolset. Agents are part of the trusted, build-time backend build (EXT-1); the runtime
  loads no agent code from outside the build. (0018)
- **AGT-2** The backend provides a defined, documented in-code interface, an agent contract plus a registration
  point, through which a developer adds a new agent without changing Concord's own code. It is the only formal
  backend extension interface. (0018)
- **AGT-3** A server administrator may add an agent to any channel of the server, private channels included, and
  may remove it. In the first release, agents cannot be added to direct-message conversations. (0018)
- **AGT-4** An agent added to a channel acts only on a message in that channel that specifically tags it. It never
  responds to a message that does not tag it, and it never posts unprompted. (0018)
- **AGT-5** *Superseded by AGT-7 (0019).* When tagged, an agent sees only content the tagging user can currently see
  in that channel. Its tools can never do more than the tagging user could, and an agent's toolset may narrow that
  further but never widen it. (0018)
- **AGT-6** An agent may use any PydanticAI model provider the operator configures, including services outside
  the deployment. Users are shown which agents send content outside the deployment. (0018)
- **AGT-7** When tagged, an agent sees only content the tagging user can currently see in that channel. Its tools
  may read Concord data only within that same view, and never write Concord state; the reply is the agent's only
  post. Tools may call outside services, reading and writing there with the agent's own operator-configured
  credentials, supplied through the secret channel. Anyone who can tag the agent in a channel it has been added to
  can trigger those calls, so administrators control that access through assignment (AGT-3). An agent's toolset may
  narrow all of this further. (0019)
- **AGT-8** The agent interface starts at v1, and changes within v1 are additive only. A breaking change needs a new
  interface version and release notes. (0019)
- **AGT-9** An agent is not an account. It cannot sign in, has no session, membership, or ladder position, and never
  counts toward ADM-9. It is shown by display name with an "Agent" badge. Agent identifiers are unique among
  agents and reserved, so no username may equal one. (0019)
- **AGT-10** An agent is tagged with `@identifier`. Only a newly created message starts a run, and editing a tag
  into a message never does. A message may tag several agents, and each runs once for that message. (0019)
- **AGT-11** A run sees the tagging message plus the last N messages in that channel that the tagging user can see.
  N is operator-configurable, defaults to 20, and an agent may ask for fewer. Previous versions are never
  included. (0019)
- **AGT-12** A server administrator or the tagging user may delete an agent's reply. A reply is never edited, and
  otherwise follows the same retention and deletion rules as other messages. (0019)
- **AGT-13** An external agent carries an "External" badge wherever it is listed or suggested, and its details name
  the provider. Before a user first tags a given external agent, they must acknowledge a notice that names the
  provider and says that copies sent there are not deleted when messages are deleted in Concord. (0019)
- **AGT-14** A failed run produces a transient notice for the tagging user only. Nothing is posted in the channel.
  (0019)
- **AGT-15** The first release has no Concord-side rate limit or usage budget for agent runs. The model provider
  enforces usage limits, and a provider refusal because of a limit is a failed run. (0019)
- **AGT-16** A run a crash interrupts is marked failed at startup and never retried. (0019)
- **AGT-17** Each run, and each tool call within it, gets a durable, content-free record in PostgreSQL: the agent,
  the tagging user, the channel, the tool name, the outcome, the time, and the token usage. Records are kept for 90
  days by default, and the operator can change that. Instance administrators may view every record; a server
  administrator may view the records for that server's channels. No confirmation step comes before a tool call.
  (0019)
- **AGT-18** A reply is posted only when complete. While a run is in progress, the channel shows a transient,
  content-free "working" indicator. (0019)
- **AGT-19** The run concurrency cap and timeout defaults, and the in-process queueing, are delegated under DOC-2.
  (0019)
- **AGT-20** The operator marks each service-tool destination as inside or external. An agent with an external
  provider or an external service destination is an external agent under AGT-13. Content sent to an external service
  is outside the deletion guarantee, like MSG-11. Service tools call only operator-configured endpoints. (0021)
- **AGT-21** Only server administrators and instance administrators may list the registered agents; any other
  account is refused with `Forbidden`. (0022)
- **AGT-22** The first release has a read-only administration page for agent run records, beside the audit page.
  It shows the records for the servers the viewer administers, and an instance administrator sees every server's.
  It uses the existing run-record reads and grants nothing beyond AGT-17. (0022)
- **AGT-23** Deleting an account deletes its acknowledgements of external agents' notices with its other personal
  state (ADR 0020 Q15b). (0022)
- **AGT-24** The acknowledgement request carries a fingerprint of the provider and external service destinations
  the notice showed. If the agent's current external set differs, the backend refuses with `AgentDisclosureChanged`
  and the frontend shows the updated notice again. (0022)

### UI — Host frontend

- **UI-1** The current-account read carries an additive boolean for the caller's own instance-administrator
  authority, read from the database on each request; the host uses it to offer server creation and the
  administration pages, and the server still authorizes every action. (0024)
- **UI-2** A private channel's grantees, creator, and creator-access state are readable only by its creator while
  their access stands and by server administrators of its server; any other caller is refused under R6h. (0024)
- **UI-3** The layout follows Discord-style community chat conventions (server rail, channel and conversation list,
  message view, optional member list; dense and dark-first), with a Samsung One UI-style colour scheme (light and
  dark, one blue accent, soft neutrals, rounded containers). Concord copies no other product's name, logo, artwork,
  icons, or proprietary assets. Concrete styles come from Mobbin reference research; a plain default following
  this direction stands until then. (0024)
- **UI-4** No named accessibility conformance standard is adopted; the host meets `10`'s baseline. (0024)
- **UI-5** The host supports current Chrome, Edge, Firefox, and Brave; Safari is not supported. `10`'s tests and
  manual checks target these browsers. (0025)
- **UI-6** Every channel view carries an additive boolean for whether the caller may manage the channel (a server
  administrator, or its creator while their access stands), read from current state; it never names the creator.
  (0026)
- **UI-7** Any signed-in account may resolve one exact username (after Q2a folding; no partial or bulk lookup) to the
  account's identifier, display name, and `@username`, with no content or authority; an unknown or deleted account
  gets `NotFound`, and each resolution counts against the conversation-start limit. (0027)

### DOC — How decisions and documents are handled

- **DOC-1** Implementation waits until the full specification set is complete and reviewed, and then starts only
  when the user asks for it separately. (all records)
- **DOC-2** Where a decision fixes a property and leaves the tool or mechanism open, choosing that tool or
  mechanism belongs to the implementer. It needs no further approval, provided it meets every constraint the
  decisions and specifications state for it. The choice and its pinned version are recorded where the
  implementation records dependencies, and tests stay hermetic. These are not delegated: product, security,
  authority, or policy questions; values no record has examined; and items listed as open for the user.
  Specifically not delegated: the administrator lifecycle items, audit retention and readers, the invitation
  entropy floor and digest algorithm, trusted-proxy configuration and the hop rule, and the ledger's contents and
  verification mechanism. A choice that would change a property is a new decision. These choices are explicitly
  delegated:
  - the OpenAPI-to-TypeScript generator, its version, and its command (API-1);
  - the migration tool, and whether migrations run automatically or as an explicit operator step (OPS-3);
  - the cursor encoding and the details of its opacity (API-3);
  - how the per-stream counter is serialized against concurrent appends (RT-2);
  - the Markdown renderer or sanitizer and its version (MSG-10);
  - the invitation code's exact encoding (SRV-12);
  - safe default rate-limit thresholds (AUTH-14);
  - the mechanism and naming choices listed under "Delegated to the implementer" in `docs/open-decisions.md`,
    including the concurrency mechanism that keeps ADM-9 and SRV-2 true (0017).

  (0014; 0015; 0017)
- **DOC-3** Where documentation contradicts an accepted decision, the documentation is corrected to agree with it.
  A correction does not choose between policies, resolve an open question, change a status, or add or remove an
  open question. A contradiction that cannot be fixed without deciding something goes to the user. (0014)

### ANS — Answers to specification questions

ADR 0020 answers every first-release question the specifications listed, keyed by question ID (for example,
ADR 0020 Q2a). Those answers are accepted decisions. They are not repeated here, and specifications cite them as
"ADR 0020 <ID>". Only the answers that extend an earlier decision get their own ID: ADM-14 and MSG-12. (0020)

## Consequences

- One record now states what is decided. A specification cites decision IDs and does not restate the decisions.
- The superseded records remain as rationale. Read them for why a decision was made, never for what it is.
- Every open item lives in `docs/open-decisions.md`, so the questions that need the user are no longer scattered
  across sixteen records and eight specifications.
- A future decision is recorded as ADR 0028 or later. It names the decision IDs it adds or changes, and it updates
  this record's IDs only by superseding them explicitly.
