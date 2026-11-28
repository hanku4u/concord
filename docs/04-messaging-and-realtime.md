---
status: proposed
description: Specifies first-release messaging and real-time delivery for channels and 1:1 direct messages, including the transactional event log, ordering, replay, retention, deletion boundaries, the prompt closure of a revoked session's connection beside resource-level filtering, durable audited administrator read and deletion paths, the independently protected and verifiable deletion ledger, safe Markdown rendering, and the authorization interface with roles and permissions, while recording what remains open and what is delegated to the implementer.
---

# 04 Messaging and real-time delivery

## Purpose

This document covers area 4 of the planned specification set, "Messaging and real-time delivery". It defines
how a message is written, stored, edited, and deleted in a server channel or a 1:1 direct-message conversation;
how a committed change becomes a real-time event; how that event is ordered, delivered, replayed, and retained;
where message delivery meets the authorization decisions in `03-roles-and-permissions.md`; and how message
bodies are rendered under the restricted Markdown policy ADR 0011, ADR 0012, and ADR 0015 fix. It builds on ADR 0001
(architecture), ADR 0002 (product and domain decisions), ADR 0003 to ADR 0006 (authentication and WebSocket
security), ADR 0007 to ADR 0010 (roles, administrators, recovery, the deletion ledger, and delivery-time
authorization), ADR 0011 (audited administrator content access, the direct-message access disclosure, and safe
Markdown), ADR 0012 (per-stream ordering from an explicit counter, at-least-once delivery with deduplication and
HTTP resync, body-free event rows, cursor pagination, escaped raw HTML with an `http`/`https`/`mailto` link
allowlist and no remote images, and the session cookie with 30-second revalidation as the WebSocket handshake and
session model), ADR 0013 (the signed-in known-password change, which is area 2's, and the confirmation that the
non-revocable-creator rule covers a member instance administrator), ADR 0014 (immediate closure of a revoked or
ended session's WebSocket connection beside resource-level filtering, durable audit records, the independently
protected deletion ledger whose reapply is verified before exposure, and the delegation of engineering choices
within approved constraints), ADR 0015 (appointment and demotion of server administrators, the operator-run
instance-administrator lifecycle, the known-password change ending the account's other sessions, administrator
session ending without a password reset, an audit record written with its action, the restore's pre-exposure
retention and invalidation steps, the restricted Markdown subset with an implementer-selected pinned renderer,
and the delegated invitation encoding and rate-limit defaults), and the proposed
`01-product-domain.md`, `02-authentication-and-sessions.md`, and
`03-roles-and-permissions.md`. It contradicts none of them.

This document is reconciled with ADR 0012, ADR 0013, ADR 0014, and ADR 0015. ADR 0012 fixes the per-stream
ordering rule, at-least-once delivery with client deduplication and HTTP resync, the body-free event row, the
session-cookie handshake with no ticket and revalidation at least every 30 seconds, separate
instance-administrator authority conditioned on a current membership, the private-channel creator rule, and
restricted Markdown in which raw HTML is escaped and displayed as text, only `http`, `https`, and `mailto` links
are navigable, and no remote image is loaded. ADR 0013 confirms that the non-revocable-creator rule covers a
member instance administrator. ADR 0014 fixes that a revoked or ended session's connection is closed promptly
rather than awaited on the next revalidation while a lost resource authorization keeps the connection and filters
only that resource, that an audited administrator action produces a durable record, that the deletion ledger's
protection is independent of the restored database and its backups and its reapply can be verified before
exposure, and that the mechanism serializing the per-stream counter is an implementation choice within the fixed
ordering constraint. ADR 0015 fixes that an audit record is written with the action and the action fails if it
cannot be written, that a restore enforces expired edit-history retention and invalidates sessions and
outstanding invitations before exposure, that the Markdown subset is ordinary formatting, lists, blockquotes,
code, and links with the renderer selected and pinned by the implementer, and that invitation encoding and
rate-limit defaults are the implementer's choice. Those outcomes are stated as fixed, and the open questions
below cover only the mechanics the records leave open — the close code and propagation path, the expiry-only
session case, retention, cursor durability, revalidation enforcement, appointment and recovery, the ledger's
verification mechanism, the exact Markdown syntax and display, the audit atomic mechanism, storage, retention,
and readers, and the creator status-loss transition. The reconciliation removes from M1 and M5 the parts ADR 0014
settles or delegates, and from M6 the subset and renderer choice ADR 0015 settles; it answers no other M question,
and no other document's status changes.

It authorizes no implementation. ADR 0001 requires the event log's retention, replay, and the mechanics of
ordering and delivery to be specified before chat delivery is implemented; ADR 0012 fixes the ordering rule, the
delivery guarantee, and the body-free event row, but leaves retention, cursor durability, and the restart and
reconnect behaviour open, and ADR 0014 delegates the counter's serialization to the implementer within the fixed
ordering constraint. ADR 0003 requires the WebSocket origin rule to be specified with this area before real-time
authentication is implemented; ADR 0005 and ADR 0006 require the handshake's credential presentation to be
settled with this area, which ADR 0012 does by choosing the session cookie. ADR 0014 requires the closure path,
the close code, and the client's way of telling an intentional closure apart from a network failure to be
specified with this area before real-time delivery is implemented. The open questions below therefore block
implementation rather than decorate it; a delegated engineering choice needs no user answer but still has to be
made and recorded.

### How statements are classified

Every statement below is one of four things, and the kind is marked:

- **Confirmed** — a requirement the user has approved, recorded in an accepted ADR or `01-product-domain.md`.
  Quoted or closely paraphrased, with the source.
- **Proposed** — this document's proposal for behaviour that follows from the confirmed requirements but that
  the user has not approved individually. Marked `P<n>`, or `P<n><letter>` where one proposal has separately
  testable parts such as `P5`. An implementation must not treat a proposal as settled policy. Where ADR 0012 has
  since fixed part of a proposal, the confirmed part is stated as confirmed and the remaining part stays
  marked proposed and open.
- **Open** — deliberately not decided. Marked `M<n>` and repeated in "Open questions". Only the user answers
  these. `Q<n>`, `A<n>`, and `R<n>` refer to open questions in `01-product-domain.md`,
  `02-authentication-and-sessions.md`, and `03-roles-and-permissions.md`; they are not renumbered here.
- **Delegated** — a property or constraint an accepted record fixes while leaving the tool or mechanism open,
  which ADR 0014 makes the implementer's choice. It needs no user answer and no new record, provided the choice
  satisfies every stated constraint, and it is recorded with the implementation's pinned dependencies. Marked
  `D<n>` here. Delegation does not reach a product, security, authority, or policy question, a value no record
  has examined, or an item a record lists as open for the user.

Where a proposal depends on an open answer, the dependency is named. Nothing here may be read as choosing an
answer to an open question, and a delegated choice may not be read as changing an approved property.

## Scope

In scope: the message lifecycle for non-private channels, private channels, and 1:1 direct-message
conversations; the production, ordering, delivery, replay, and retention of real-time events; the boundary
between the event log and the active message store; the effect of deletion on current content, history, event
records, and backups; the point at which delivery meets authorization; and the Markdown boundary as it affects
transport and rendering.

Open in this document rather than out of scope: the control-event and cross-stream parts of the ordering
mechanism (M1; the counter's serialization is a delegated implementation choice), resume and slow-consumer
behaviour (M2), event-log retention (M3), the event-versus-deletion boundary, the ledger's contents, storage, and
verification mechanism, and its reapply procedure (M4), the live-authorization questions beyond the confirmed
delivery-time check and the session-closure mechanics (M5; A23), and the remaining Markdown mechanics beyond the
fixed rendering policy (M6). The ordering rule, at-least-once delivery, HTTP resync, the body-free event row, the
session-cookie handshake with 30-second revalidation, separate instance-administrator authority, the
private-channel creator rule, and the restricted Markdown policy are fixed by ADR 0012 and are not open here.
ADR 0014 adds four directions — the prompt closure of a revoked or ended session's connection beside
resource filtering, durable audit records, the ledger's independent protection with a verifiable reapply, and
the delegated counter serialization — and they are not open here either. ADR 0015 fixes the audit
write-with-the-action coupling, the restore's pre-exposure retention and invalidation steps, the restricted
Markdown subset, and the pinned renderer choice, and they are not open here. The product questions Q6, Q12,
Q13, Q14, and Q16 remain open in `01-product-domain.md` in the parts ADR 0010 to ADR 0015 do not settle; this
document depends on them where named.

Out of scope: registration, sign-in, sessions, session lifetime, the cookie's name and expiry, CSRF, and origin
configuration (area 2); the role catalogue and who may perform an action (area 3); HTTP paths, status codes,
error payloads, WebSocket frame shapes, and generated frontend types (area 5); packaging, configuration keys,
deployment topology, and backup tooling (area 6); frontend extension points (area 7); federation (area 8); file
uploads, voice, video, horizontal scaling, runtime plugins, and GitLab SSO (ADR 0001's deferred list). ADR 0012
fixes the handshake's credential presentation and the revalidation interval, which this document applies.

## Terms

| Term | Meaning |
| --- | --- |
| **Server message** | A message posted in a server channel, private or non-private. |
| **Direct message** | A message posted in a 1:1 direct-message conversation on one instance. |
| **Active store** | The PostgreSQL tables that serve current message content, previous versions within their retention, channel and conversation membership, and deletion metadata. It is the data service users read. |
| **Event** | An immutable record written in the same PostgreSQL transaction as the state change it describes, so that a committed change has a corresponding committed record. |
| **Event log** | The ordered collection of events in PostgreSQL. It is internal to one deployment and is not the federation transport (ADR 0001). |
| **Stream** | The unit within which events are ordered: one channel or one direct-message conversation (ADR 0012). Membership, role, and channel-access changes are not message streams; their delivery and ordering are a control concern (M1, M5; ADR 0010). |
| **Stream sequence** | The explicit per-stream counter ADR 0012 fixes: within a stream, a lower value always committed before a higher one. Values are not global, and a global database sequence value is not a commit order (see "Commit order and per-stream sequence"). |
| **Commit order** | The order in which PostgreSQL transactions become visible as committed to other sessions. It is not insert order, sequence-value order, application call order, or timestamp order. |
| **Dispatcher** | The component in the single backend process that reads committed events from the event log and fans them out to authorized WebSocket connections. |
| **Cursor** | A client-held position in one stream, expressed as a stream identifier and a stream sequence. A cursor is meaningful only while the events it names are retained. |
| **Replay** | Sending retained events after a cursor again, in stream order. |
| **Resync** | Discarding a cursor and fetching current state and history over HTTP because replay is unavailable, expired, or inappropriate. |
| **Previous version** | The content a message held before an edit. Previous versions are retained for a configurable fixed period, 90 days by default, and are then no longer available (ADR 0002). |
| **Deletion ledger** | The durable record that lets a restore identify messages deleted after a backup was taken. ADR 0010 approves it as the one durable store outside the database being restored: it must be protected from the restore, must survive at least as long as any backup that could contain deleted content, and a restore fails closed until it is reapplied. ADR 0014 adds that its protection must not depend on the database or backup system being restored and that the operator's procedure can establish, before exposure, both that the ledger is intact and covers the period the restore needs and that the reapply completed; the verification mechanism and evidence are open. Its storage technology, contents, retention enforcement, and reapply procedure remain part of M4. |
| **Delegated choice** | An implementation decision ADR 0014 permits where an accepted record fixes a property and leaves the mechanism open. It must satisfy the fixed constraint, is recorded with the implementation's pinned dependencies, and is not an open question for the user. This area has two: the per-stream counter's serialization (`D1`) and the renderer library and version (`D2`). |
| **Backup** | A Concord-controlled copy of data. Deleted content may remain in backups until they expire; the default backup retention is 90 days and this is the only approved exception (ADR 0002). |

## Confirmed requirements

### Transport, process, and source of truth

- HTTP carries request/response operations and WebSockets carry real-time chat updates, served by the same
  backend process (ADR 0001).
- The first release runs one backend process and does not assume multiple processes, replicas, a shared cache,
  or a message broker. Horizontal scaling is later work (ADR 0001).
- PostgreSQL holds all durable state, including messages, previous versions, deletion state, and the event
  log, with one approved exception: the deletion ledger is durable state kept outside the database being
  restored and is deliberately not reconstructible from it (ADR 0001; ADR 0010). Every other copy kept
  elsewhere must be reconstructible from PostgreSQL, and the exception does not license a replica, a cache, an
  event-log archive, or any other external store. Dragonfly and Ceph S3 are available but not adopted, and
  nothing here assumes either.
- The event log is internal to one deployment and is not the federation transport (ADR 0001).

### Transactional event log

- A write that must produce a real-time effect records a domain event in the same PostgreSQL transaction as
  the state change it describes (ADR 0001).
- Delivery reads that log after commit and never publishes ahead of it, so a crash between commit and delivery
  does not lose the event (ADR 0001).
- ADR 0001 itself decides no retention, ordering guarantee, consumer offset, replay rule, or delivery guarantee.
  ADR 0012 later fixes per-stream ordering from an explicit counter, at-least-once delivery with client
  deduplication and HTTP resync, and body-free event rows; the mechanics it leaves open are M1 to M4 here, with
  the counter's serialization chosen by the implementer under ADR 0014, and must be settled before chat delivery
  is implemented.

### Messages, edits, history, and deletion

- A message is a text body written by one account in one channel or one direct-message conversation, recorded
  with the time it was written (ADR 0002; `01-product-domain.md`).
- An author may edit and delete their own messages. Editing is allowed strictly before creation plus 24 hours
  and retains the previous version; an edit at or after that instant is refused. The UI must hide the edit
  affordance at and after 24 hours, and API edits must error with `EditWindowExpired`; the transport
  representation of that error is open (`01-product-domain.md`).
- Previous versions are visible only to server administrators for server messages and to instance
  administrators for direct messages. A non-administrator author cannot view their own previous versions.
  History visibility grants no other access, including current server-channel content or edit or delete
  authority (ADR 0002). Each administrator view of previous versions is audited with the acting account, the
  message, the action, and the time, and the record copies no version content (ADR 0011). A record for an audited
  action is durable, surviving a process restart and not held only in memory or emitted only as a best-effort log
  line (ADR 0014), and it is written as part of the action, which fails if the record cannot be written
  (ADR 0015). The coupling's atomic mechanism, storage, retention, readers, and further fields remain open
  (`03-roles-and-permissions.md` R6).
- Previous versions are retained for a configurable fixed period, 90 days by default, and are then no longer
  available. The configuration key, accepted values, measurement start, and boundary treatment are open
  (`01-product-domain.md` Q16).
- Deleting a message removes its current content and all previous versions from the active store. Deleted
  content may remain in Concord-controlled backups; the default backup retention is 90 days, and this is the
  only approved exception. On restoration, message deletions must be reapplied before restored data is exposed
  to service users, from a ledger that survives independently of the restored database (ADR 0002; ADR 0010;
  `01-product-domain.md` Q16).
- The deletion ledger is approved as a protected store outside the database being restored: it must be
  durable, protected from the restore operation, and must survive at least as long as any backup that could
  contain content deleted after that backup was taken. A restore must not expose data until the ledger has been
  reapplied and verified, and fails closed if the ledger is unavailable, incomplete, or cannot be verified
  (ADR 0010). The ledger's protection must be independent of the database and backup system being restored —
  restoring, handling, or compromising either must not give write access to the ledger or the ability to discard
  it — and the operator's procedure must be able to establish, before exposure, both that the ledger is intact
  and covers the period the restore needs and that the reapply completed, rather than proceeding on a claim
  (ADR 0014). The ledger's storage technology and location, its contents, retention enforcement, the verification
  mechanism and evidence, the reapply order against concurrent writes, restore authority, and audit remain open
  (`01-product-domain.md` Q16; M4). Replicas, client caches, transactional event-log records, purge
  timing, and races remain open. Independently saved recipient copies are outside Concord's direct control and
  do not approve any other retention (ADR 0002).
- Server administrators may delete other members' server messages. Each such deletion is audited with the
  acting account, the message, the action, and the time, and the record copies no message body (ADR 0011). The
  record is durable (ADR 0014) and written as part of the action, which fails if it cannot be written (ADR 0015);
  the coupling's atomic mechanism, storage, retention, readers, and further fields remain open
  (`03-roles-and-permissions.md` R6). Whether
  other administrators may delete server messages, whether administrators may edit, and whether instance
  administrators may delete direct messages are open (`01-product-domain.md` Q13).
- Messages may use Markdown or plain text. First-release rendering uses a restricted Markdown subset covering
  ordinary formatting (emphasis and strong text), lists, blockquotes, inline and fenced code, and links. In that
  subset, user-authored raw HTML is escaped and displayed as text — never interpreted as markup and not rejected
  outright; a link becomes navigable only when its scheme is `http`, `https`, or `mailto`, and a link outside
  those schemes renders as inert text with no navigable target; no remote image is loaded and rendering makes no
  request for one; and the renderer is a maintained sanitizer or an allowlist renderer (ADR 0011; ADR 0012;
  ADR 0015). The policy applies to every message body the product renders, including direct messages and
  previous versions, at the server and the client wherever rendering happens. The exact accepted syntax, how a
  disallowed link or image syntax is displayed, code highlighting, length limits, the rendering location, and the
  stored form remain open (`01-product-domain.md` Q14; M6); the renderer library and its exact version are the
  implementer's choice under `D2`, pinned with the implementation's dependencies (ADR 0015).
- Leaving or removal from a server retains existing messages; direct messages are unaffected by server
  membership changes (ADR 0002).

### Channels, direct messages, and authorization

- Non-private channels are visible to all server members, and every server member can send messages there in
  the first release. A private channel is visible to its creator while that access is not revoked, to
  explicitly added server members, and to all server administrators; everyone who can see a private channel can
  send messages there (ADR 0002). A creator who counts as a server administrator — through the Administrator
  position or through member instance-administrator authority — cannot have that access revoked while the
  status holds, because every server administrator can see every private channel (ADR 0012; ADR 0013). The
  revoke and restore power continues to apply to a creator who is not a server administrator; what happens when
  the creator loses administrator status is open (`01-product-domain.md` Q10; `03-roles-and-permissions.md`
  R4).
- Any two registered accounts may start a 1:1 direct-message conversation, whether or not they share a
  server. No user blocking exists in the first release. Instance administrators may view current direct-message
  contents, and each such access is audited with the acting account, the conversation, the action, and the time,
  without copying the conversation (ADR 0011). The record is durable (ADR 0014) and written as part of the
  access, which fails if the record cannot be written (ADR 0015); the coupling's atomic mechanism, storage,
  retention, readers, and further fields remain open (`03-roles-and-permissions.md` R6). Users are told that
  instance administrators can access their direct
  messages, through a notice available before an account relies on direct messages for privacy; its placement,
  timing, and wording are open (`03-roles-and-permissions.md` R6; ADR 0011). Conversation reuse, self-messaging,
  read state, and other administrator powers are open (`01-product-domain.md` Q6, Q12).
- A WebSocket connection adds no authority of its own. Every message or event it carries is authorized at the
  scope of the resource it concerns, against current state (`03-roles-and-permissions.md`, "Authorization
  model"). Every delivered event is authorized against current state immediately before delivery, a
  subscription check is not sufficient on its own, a lost access stops that resource's delivery, the
  connection stays open, and unrelated direct messages continue (ADR 0010). A revoked or ended session is the
  session case and closes the connection promptly (ADR 0014). Beyond the confirmed 30-second session
  revalidation (ADR 0012) and that closure, any additional checkpoint, timing bound, invalidation mechanism,
  reconnect rule, refusal report, or retraction is R5 and M5.
- A server message is visible to accounts that can access the channel; a direct message is visible to the
  conversation's participants and, for current contents, an instance administrator (`01-product-domain.md`).
- An instance administrator reaches server content only through a current membership: where it is a member it
  counts as a server administrator with the confirmed powers, and a non-member instance administrator gains no
  server content access (ADR 0010). That server status is separate authority evaluated beside the ladder, not
  the Administrator position, and it is conditioned on a current membership; a member instance administrator
  does not need the position, and holding it changes nothing about the status (ADR 0012). Further
  instance-administrator permissions are open (`01-product-domain.md` Q6; `03-roles-and-permissions.md` R1, R6);
  appointment to and removal from the authority are operator-run command-line actions, subject to the invariant
  on removal, with their command mechanics area 2's (ADR 0015).
- An explicit private-channel access grant held by an added member is cleared when the member leaves the server
  and rejoins, so the member must be added again (ADR 0008). Whether removal followed by rejoin clears it and
  the exact instant are open (`03-roles-and-permissions.md` R4).
- Previous-version visibility grants no current content access, no edit authority, and no delete authority
  (ADR 0002).

### WebSocket authentication and origin

- A WebSocket handshake authenticates the session during the handshake and presents it with the same session
  cookie the HTTP API uses; no separate handshake ticket is introduced. A handshake that presents no
  credential, or an invalid, expired, or revoked one, is refused before the connection is upgraded. A message
  sent after the handshake is never an authentication step (ADR 0006; ADR 0012).
- The handshake checks the request's origin against the instance's approved origins. Origins come only from
  trusted, operator-controlled configuration or a trusted configured base URL, never from the request; a
  missing, empty, or unusable configuration fails closed. Every approved origin is listed explicitly, no
  wildcard or subdomain pattern is accepted, and each entry approves only itself. A handshake with a missing,
  empty, `null`, or malformed `Origin` is refused (ADR 0003 to ADR 0006; ADR 0012).
- No session credential appears in a URL, query string, fragment, or other referrer-leaking location, and it is
  not logged (ADR 0005). With no handshake ticket in the first release, there is no ticket to leak (ADR 0012).
- An open connection's session is revalidated against current session state at least once every 30 seconds, as
  a safety net beside the per-event delivery-time authorization (ADR 0012). When a session is revoked or ended,
  every open WebSocket connection authenticated by it is closed promptly — without waiting for the next
  revalidation, a delivery attempt, or a client message — and the revalidation stays in force only as the safety
  net for a revocation that path misses (ADR 0014). Losing access to a resource is the other event and does not
  close the connection; delivery stops for that resource and the connection's other streams continue (ADR 0010;
  ADR 0014). A session that has merely reached its absolute or idle deadline is a separate case: what its
  connection does is A23. The close code and reason text, how the closure reaches a live connection, how a client
  distinguishes an intentional closure from a network failure, receive-only treatment of the expiry-only case,
  keepalive, and whether revalidation re-checks subscriptions remain A23 and area 5's.

### First-release exclusions

- File uploads are deferred; voice and video are out of scope (ADR 0001).
- This specification does not define threads, reactions, mentions, presence, typing indicators, read receipts,
  or search. Whether threads, reactions, or mentions exist at all is open in `01-product-domain.md` Q14; this
  document does not add them.

## What is fixed, proposed, open, and delegated

| Area | Confirmed | Proposed here | Open |
| --- | --- | --- | --- |
| Message write | Message, previous version, and event share one transaction; no event for a refused action; no publish before commit; event rows carry identifiers and metadata, never a message body (ADR 0012) | A single write path with the event envelope in P2 and P4 | Nothing at the transaction boundary itself; content rules remain Q14 and exact wire fields are area 5's |
| Ordering | Each channel and each direct-message conversation is a stream; an explicit per-stream counter orders it, and a lower value in a stream always committed before a higher one; no order is claimed across streams (ADR 0012); the counter's serialization is the implementer's choice within that constraint (ADR 0014) | The dispatcher reads each stream in counter order and never uses a global watermark | M1: control-event ordering and any cross-stream need; the rolled-back-counter treatment is documented with the delegated mechanism (`D1`) |
| Delivery | At-least-once over WebSockets; a client may see an event twice and deduplicates by its stable identifier; a client that cannot resume resyncs current content over HTTP (ADR 0012) | In-process dispatcher with a bounded per-connection queue (P7, P8) | M2: cursor durability, replay/live handoff, backlog and slow-consumer policy |
| Replay | A client that cannot resume resyncs current content over HTTP (ADR 0012) | `(stream, sequence)` cursor and retained-event replay (P9) | M2 and M3: cursor durability, retention window, replay refusal and threshold, replay/live handoff |
| Retention | Previous versions 90 days default; backups 90 days default; only backup exception | Event log is not the message archive (P10) | M3: event retention, purge, replay window; Q16: version keys and boundaries |
| Deletion | Current content and history leave the active store; backups may remain; the deletion ledger is a protected store outside the restored database, independently protected from that database and its backups, and a restore reapplies deletions and verifies them before exposure and fails closed until then; before exposure the restore also enforces expired edit-history retention and invalidates sessions and outstanding invitations; event rows carry no message body (ADR 0012; ADR 0014; ADR 0015) | A content-free deletion event (P11) | M4: tombstone form, ledger contents and storage, the verification mechanism and evidence, the reapply procedure, event-log backups, how retention is computed and invalidation implemented, and safe handling of a credential changed after the backup; ADR 0010 and ADR 0014 fix the external protected store, the independent protection, the verifiable reapply, and the fail-closed gate, and ADR 0015 fixes the retention and invalidation steps |
| Authorization | Current-state checks; WebSocket adds no authority; every delivered event authorized immediately before delivery; a lost access filters the resource and keeps the connection; session revalidated at least every 30 seconds (ADR 0010; ADR 0012; ADR 0014) | Subscription filtering may exist but is not the only gate | M5 and R5: additional checkpoints, any bound beyond the delivery check, invalidation, reconnect, refusal reporting, retraction |
| WebSocket session | The handshake presents the session cookie, with no separate ticket, authenticates it and checks the origin before upgrade, and an open connection is revalidated at least every 30 seconds (ADR 0012) | P13's one-direction transport: HTTP writes, WebSocket server-to-client events | A22: origin keys, schemes and ports, comparison rule, refusal reporting; A23: expiry-only behaviour, enforcement mechanism, keepalive |
| Revoked or ended session | Every open connection authenticated by a revoked or ended session is closed promptly, without waiting for the next revalidation, a delivery, or a client message; revalidation stays as the safety net; already-delivered content is not retracted (ADR 0012; ADR 0014) | None | A23: how the closure reaches the live connection, close code and reason text, telling an intentional closure from a network failure, receive-only treatment of the expiry-only case, keepalive, subscription re-check |
| Administrator content access | Instance-administrator direct-message views, administrator previous-version views, and server-administrator deletion of another member's server message are audited with actor, affected resource, action, and time, copy no content, produce a durable record (ADR 0011; ADR 0014), and are written with the action, which fails if the record cannot be written (ADR 0015) | None | The coupling's atomic mechanism, storage, retention, readers, field set, and refused attempts; whether coverage extends to further actions |
| Private channel access | The creator sees it while access is not revoked; a creator counting as a server administrator cannot be revoked; explicitly added members and all server administrators see it; everyone who can see it can send (ADR 0002; ADR 0012; ADR 0013) | None | The creator status-loss transition, and remaining Q10 and R4 edges (area 3) |
| Markdown | Restricted subset of ordinary formatting, lists, blockquotes, code, and links; raw HTML escaped and displayed as text; only `http`, `https`, and `mailto` links navigable, others inert; no remote image loaded; maintained sanitizer or allowlist renderer (ADR 0011; ADR 0012; ADR 0015) | Store source; never store rendered HTML (P14) | M6: exact syntax, disallowed-link and image-syntax display, code highlighting, rendering location, stored form, length limits; the renderer library and its exact version are the implementer's (`D2`; ADR 0015) |

### Unsolved boundaries at a glance

Each entry names what is fixed and what remains open. No implementation may present an unapproved part as
settled:

- **Event-versus-deletion and the ledger's contents (M4).** Whether an event carries a message body is fixed:
  it does not (ADR 0012). Open are what a deletion leaves behind in the active store, the ledger's contents and
  storage choice, the verification mechanism and the evidence it produces, how a restore reapplies it, and
  whether event-log rows and event-log backups are scrubbed. ADR 0010 fixes the ledger's external protected
  store, its survival obligation, and the fail-closed exposure gate; ADR 0014 adds that its protection is
  independent of the restored database and its backups and that the reapply is verifiable before exposure; ADR
  0015 adds that expired edit-history retention is enforced and sessions and outstanding invitations invalidated
  before exposure. The reapply procedure, the verification mechanism, and how retention and invalidation are
  implemented remain unapproved.
- **Concurrent commit ordering (M1).** Per-stream ordering from an explicit counter, with a lower value in a
  stream committing before a higher one and no cross-stream order claimed, is fixed (ADR 0012). Serializing the
  counter is not open: ADR 0014 makes the mechanism the implementer's choice within that constraint (`D1`), and
  the rolled-back-counter treatment is documented with it. What remains open is where control events are ordered
  and whether any causal order between a control event and a message event is promised, and whether the product
  needs any cross-stream order. A database sequence, identity value, or timestamp is not commit order.
- **Live authorization and session closure (M5, with `03` R5; A23).** ADR 0010 fixes the per-event
  delivery-time check, filtering of the affected resource, and continuity of the connection and unrelated
  direct messages. ADR 0012 fixes session revalidation at least every 30 seconds as a separate safety net, and
  ADR 0014 fixes that a revoked or ended session's connection is closed promptly instead of at the next
  revalidation, while a lost resource authorization still only filters its resource. No additional
  authorization bound, invalidation mechanism, reconnect rule, refusal report, or retraction rule is approved.
  The expiry-only session case, how the closure reaches the live connection, the close code and its reporting,
  and whether revalidation re-checks subscriptions are A23.
- **Administrator audit records (`03` R6; area 6).** ADR 0011 fixes the four audited actions and that each record
  names the actor, the affected resource, the action, and the time without copying content; ADR 0014 fixes that
  each such record is durable, surviving a process restart and not held only in memory or as a log line; ADR
  0015 fixes that the record is written as part of the action and the action fails if it cannot be written.
  The coupling's atomic mechanism, storage, retention, readers, the full field set, and whether refused attempts
  are recorded are open; no implementation may present the audited trail as complete until they are answered.
- **Markdown choices beyond the confirmed rendering policy (M6, with `01` Q14).** ADR 0011 and ADR 0012 fix the
  safety policy, and ADR 0015 fixes the subset as ordinary formatting, lists, blockquotes, code, and links:
  raw HTML is escaped and displayed as text, only `http`, `https`, and `mailto` links become navigable, a
  disallowed link is inert, no remote image is loaded, and the renderer is a maintained sanitizer or an
  allowlist renderer for every body, including direct messages and previous versions. Still unapproved: the
  exact accepted syntax, how a disallowed link or image syntax is displayed, code highlighting, length limits,
  the rendering location, the stored form, and the tests that prove the policy; the renderer library and its
  exact version are the implementer's choice under `D2`, pinned with the implementation's dependencies. No
  sanitizer is guaranteed correct by this document.
- **Event retention, replay, and resume (M2, M3).** The at-least-once guarantee, deduplication by the stable
  event identifier, and HTTP resync are fixed (ADR 0012). Open are the event log's retention and replay window,
  cursor durability, the replay/live handoff, the backlog bound, and the slow-consumer policy. The confirmed
  no-loss property of ADR 0001 does not settle them.

### Delegated engineering choices

ADR 0014 makes the tool or mechanism an implementation decision where an accepted record fixes the property or
constraint and leaves that mechanism open. A delegated choice is not an open question: no user answer is pending
for it, and none of the M questions below may be reclassified as delegated. Each choice is made by the
implementer, must satisfy the constraint beside it, and is recorded where the implementation records
dependencies, with an exact version where a library is involved.

| # | Choice | Constraint it must satisfy | Record |
| --- | --- | --- | --- |
| D1 | How the per-stream counter is serialized against concurrent appends — a lock on the stream's control row, a counter row, a single global append lock, or another scheme — and how a rolled-back counter is treated | A lower counter value always committed before a higher one in the same stream; no order is claimed across streams | ADR 0012; ADR 0014 |
| D2 | The specific maintained sanitizer or allowlist renderer and its exact version | The restricted subset of formatting, lists, quotes, code, and links; raw HTML escaped and displayed as text; only `http`, `https`, and `mailto` links navigable; disallowed links inert; no remote image loaded; a renderer that receives security updates | ADR 0011; ADR 0012; ADR 0014; ADR 0015 |

Not delegated, and therefore still questions for the user: where control events are ordered and whether a causal
order is promised (M1), event retention and resume (M2, M3), the ledger's contents and verification mechanism
(M4), live authorization beyond the confirmed checks (M5), the session-closure propagation, close code, and
reporting (A23), audit storage, the coupling's atomic mechanism, retention, and readers (`03` R6), and the
Markdown display choices within the fixed subset (M6). ADR 0015 fixes the audit write-with-the-action coupling,
the restricted Markdown subset, and the invitation encoding and default rate-limit delegation, leaving the
invitation entropy floor, audit retention and readers, the trusted-proxy configuration and hop rule, and the
ledger's contents and verification mechanism unapproved.

## Model

### Streams and content containers

- **P1 — A channel and a direct-message conversation are the content containers and the ordering streams
  (confirmed, ADR 0012).** A message belongs to exactly one channel or exactly one conversation, never both. A
  direct-message conversation is 1:1; group conversations are not in the first release.
- **P1 — Whether an existing conversation between two accounts is reused or a new one is created is Q12.**
  The event model supports either because it orders events per conversation record, not per account pair.
- **P1 — The event log is not the message archive.** Current messages, previous versions, and their
  retention live in the active store. The event log exists to describe changes and to feed delivery and
  replay. Purging the event log must not delete messages, and deleting a message must not be assumed to purge
  the log (M3, M4).
- **P1 — Authorization changes are control events, not message-stream events.** A membership, role, or
  private-channel access change is not inserted into every affected message stream. Its delivery, and any
  causal relationship to message events, is M5. This document claims no order between a control event and a
  message event.

### Event envelope (proposed)

**P2 — Each event carries the following logical fields.** Physical column names, table names, and migration
tooling remain undecided (ADR 0001); this is the information the semantics require.

| Field | Purpose |
| --- | --- |
| `event_id` | A globally unique, stable identifier used by clients to deduplicate deliveries. It is not an ordering value. |
| `instance_id` | The deployment the event belongs to. Every event is instance-qualified. |
| `stream_kind` | `channel` or `conversation` for message events; a control kind for access changes (P1). |
| `stream_id` | The channel or conversation identifier. A control stream identifier is M1's and M5's. |
| `stream_sequence` | The explicit per-stream counter (ADR 0012): within a stream, a lower value always committed before a higher one. How it is serialized is the implementer's choice (`D1`); whether a control event has one is M1. |
| `event_type` | The logical event name, for example `message.created`, `message.edited`, or `message.deleted`. |
| `event_version` | The schema version of the payload, so a later client can reject or adapt to an unknown shape. |
| `occurred_at` | The server time of the state change, for display and diagnosis. It is not an ordering value and may tie. |
| `actor_account_id` | The account whose action produced the event, when there is one. |
| `subject` | Identifiers the event concerns: message, channel, conversation, server, or target account, as applicable. |
| `payload` | Event-specific metadata. It contains no message body (ADR 0012). It never contains a password, session credential, or session digest. |

**P2 — Event rows are immutable after commit.** A correction is a new event, never an update to an existing
event row. Deleting an event row is a retention action (M3) or part of the deletion problem (M4), not a way to
edit history.

### Event catalogue (proposed)

**P3 — Message lifecycle events.** The first release needs at least:

- `message.created` — a message was accepted in a channel or conversation.
- `message.edited` — a message's current content changed and a previous version was retained.
- `message.deleted` — a message's current content and previous versions were removed from the active store.

**P3 — Message events carry identifiers and metadata only (confirmed, ADR 0012).** The payload needs at least:

| Event | Required identifiers and metadata |
| --- | --- |
| `message.created` | message identifier, channel or conversation identifier, author, creation time, stream sequence |
| `message.edited` | message identifier, editor, edit time, stream sequence |
| `message.deleted` | message identifier, actor, deletion time, stream sequence |

The body is never in the event (ADR 0012). Exact wire field names belong to area 5.

**P3 — Access-control and list events.** Membership, role, private-channel grant, server-recovery,
channel-creation, and conversation-creation changes need a control event if clients are to react to them in real
time. Their event names, payload, and delivery are M5's and area 3's; whether they share a message stream and how
they are ordered is M1's. This document does not settle them.

**P3 — Event names are logical.** Wire names, JSON shapes, and generated types belong to area 5. An unknown
`event_type` or a higher `event_version` must be ignorable by a client without losing the rest of the stream;
whether that is a hard compatibility rule is part of M2's client protocol.

### Atomic write rule

**P4 — A state change and its event commit or roll back together.** The write path inserts or updates the
message and its version rows and inserts the event row in one PostgreSQL transaction. If any step fails, the
whole transaction rolls back: no message without its event, no event without its message, and no event for a
refused action. A refusal returns an error and changes no state (`03-roles-and-permissions.md`, "A denied
action changes no state").

**P4 — Nothing is published before commit.** The dispatcher reads only rows that a separate connection can
see as committed. It must not read uncommitted rows from the writing transaction, and it must not publish an
in-memory copy of a state change before the transaction commits.

**P4 — A committed event is not lost by a process crash.** The event is in PostgreSQL before the client sees a
successful write. A crash between commit and delivery leaves the event in the log; the dispatcher or a client
resync recovers it. This is the confirmed no-loss property of ADR 0001. It does not by itself promise that a
particular connected client receives the event without reconnecting or replaying; that is M2.

### Commit order and per-stream sequence

ADR 0012 fixes the ordering rule: each channel and each conversation is a stream, ordered by an explicit
per-stream counter, and a lower value in a stream always committed before a higher one. ADR 0014 delegates the
mechanism that implements it to the implementer (`D1`): the choice needs no further user approval provided it
satisfies that constraint, and it is recorded with the implementation.

**A database sequence, identity column, or insert-time timestamp does not establish commit order.** A
transaction can allocate a lower value and commit after a transaction that allocated a higher value. A reader
that advances a single watermark to the highest value it has seen can skip the late commit permanently,
because the lower value may become visible later. That is why ADR 0012 requires an explicit per-stream counter
rather than an ordinary sequence, and no component may treat "the highest global sequence I have seen" as
"everything up to here is committed."

**P5 — Serialized counter assignment (the rule is fixed by ADR 0012; the mechanism is the implementer's under
`D1`).**
One illustrative candidate, which no record adopts: a lock on the stream's control row held until commit or
rollback, with the transaction assigning the next counter only after acquiring the lock, and a transaction that
appends to more than one stream acquiring the stream locks in a deterministic order such as ascending stable
identifier so concurrent multi-stream transactions cannot deadlock. A counter row, a single global append lock,
or another scheme is equally available if it satisfies the constraint. The choice and its reasoning belong with
the implementation.

**P5 — The consequence.** For events written by different transactions in one stream, if event A has a lower
counter than event B, A's transaction committed before B was allowed to be assigned its counter, so A
committed before B. A reader can therefore read each stream in counter order and use the highest committed
counter in that stream as a safe position. A counter consumed by a rolled-back transaction leaves a hole if the
chosen allocator does not restore it (a database sequence does not; a stream-row counter can). Whether the
counter is restored or a reader may skip the hole after seeing a higher counter is part of `D1` and is
documented with the chosen mechanism; the confirmed ordering rule holds either way.

**P5 — The message row carries its creation stream sequence.** The message records the same stream sequence as
its `message.created` event, so channel and conversation history use the same order as delivery. An edit or
delete event has a later stream sequence and does not reorder the message.

**P6 — No global order is claimed (confirmed, ADR 0012).** Events in different channels, different
conversations, or a message stream and a control stream have no promised relative order. A client must not use
arrival order across streams to infer causality. Whether the product needs any cross-stream order is M1.

**P6 — A single global append lock would be a serialization choice, not a global order claim.** It would still
satisfy the confirmed per-stream rule, and it would not create a promised order across streams. It is one of the
mechanisms `D1` allows the implementer to choose if it is acceptable at this scale, and an implementation must
not cite a global sequence as a commit watermark either way.

**P6 — `occurred_at` and `event_id` are not substitutes for order.** Server clocks can tie or move, and an
identifier's lexical order says nothing about commit order. They are for display, diagnosis, and
deduplication.

### Dispatcher and fan-out (proposed)

**P7 — One dispatcher reads committed events and fans them out.** It runs in the single backend process. It
reads events per stream in stream order, up to the highest committed sequence it can see, and sends each event
to the connections authorized to receive it. It keeps its read position in memory only; on restart it can
rebuild or let clients resync, because PostgreSQL is the source of truth.

**P7 — Wake-up and safety net.** After a successful commit, the writing path may signal the dispatcher
in-process. A periodic read of the log is the safety net for a missed signal, a crash, or a restart. The
periodic read is not a delivery guarantee by itself; it is how the dispatcher notices committed work. No
broker, shared cache, or Dragonfly is used.

**P7 — Fan-out is per connection and bounded.** Each connection has a queue. A slow connection must not grow
memory without bound. The policy when the queue fills — disconnect and require resync, drop events and mark
the cursor stale, or block — is M2. The dispatcher logs lag and queue depth so an operator can see a stalled
delivery path.

**P8 — Delivery is at-least-once (confirmed, ADR 0012).** The dispatcher may deliver an event more than once
after a restart, a replay, or a reconnect boundary, and a client deduplicates by the event's stable identifier
(`event_id`). Exactly-once delivery is not promised: it would require durable per-client acknowledgement and
transaction coordination the first release does not need.

**P8 — A failed delivery attempt is retried or the connection is resynced.** The dispatcher must not silently
discard an event for an authorized connection without the policy M2 approves. Whether a retry is bounded, and
what the client is told, is M2.

### Cursors, replay, and resync

**P9 — A cursor is `(stream_id, stream_sequence)`.** A client that has seen events through sequence `s` in a
stream asks for events after `s`. The server returns retained events in that stream in order. A cursor is not
an event identifier and does not imply a global position.

**P9 — Replay is best effort within retention.** If the requested position is older than the retained event
log, or the stream no longer exists, the server refuses replay and tells the client to resync. The exact
refusal is a proposed domain error, `ReplayUnavailable`; its transport representation belongs to area 5. The
server may also choose resync instead of replay when the backlog is too large, subject to M2.

**P9 — Resync is over HTTP, not over the event log (confirmed, ADR 0012).** The client fetches current messages
and the channel or conversation state through the normal read path, then subscribes from the current end. What
makes a resync happen — an expired, unknown, or oversized cursor — is M2 and M3. This keeps message history
independent of event-log retention (P10). The exact endpoints belong to area 5.

**P9 — Duplicates at the replay/live boundary are expected.** A client that replays and then subscribes may
see the same event twice. Deduplication by `event_id` (P8) makes that harmless. No exactly-once handoff
between replay and live delivery is promised until M2 settles it.

### Retention and the active store

**P10 — Message history and event-log retention are separate.** Current messages persist in the active store
until deleted; leaving or removal from a server retains them (ADR 0002). Previous versions persist for their
configured period, 90 days by default (ADR 0002). The event log's retention is a delivery concern and is M3.
Purging the log does not purge messages; a client that needs old content uses HTTP, not replay.

**P10 — The no-loss property must be reconciled with event retention.** ADR 0001 says a crash between commit
and delivery does not lose the event. A retention policy that purges an event before the delivery path can
observe it would defeat that property. M3 must choose a retention long enough for the approved delivery and
replay behaviour, or explicitly limit the property; this document does not assume an unbounded log.

**P10 — Backups are not the event log.** The confirmed backup retention (90 days default) covers
Concord-controlled backups of durable state. Whether the event log is included in those backups, and whether
its rows are subject to the same expiry, is M4 and area 6. A backup is not a replay source for clients.

### Deletion and restore boundary

**P11 — Deletion removes content from the active store and emits a content-free event.** The confirmed
outcome is that current content and all previous versions are no longer available from the active store
(ADR 0002). The event describing the deletion contains the message identifier, stream, actor, and time, and no
body (ADR 0012). The message's current content and its version rows are removed. A minimal
tombstone may remain to make repeated deletion and replay deterministic; whether that tombstone exists, what it
contains, and how long it is kept is M4.

**P11 — Message bodies are not written into the event log (confirmed, ADR 0012).** `message.created` and
`message.edited` carry identifiers and metadata, and a client obtains the body from the active store or from
its own submitted value. This keeps deletion from having to rewrite immutable log rows and keeps a log replay
from being a content archive. Inline bodies are not an available alternative.

**P11 — The deletion and restore obligation is limited to what is approved.** This document does not
guarantee that event-log backups, replicas, or client caches contain no deleted content; the event rows
themselves carry identifiers and metadata only (ADR 0012). It records the confirmed requirements that
restored data must reapply deletions before exposure and that the ledger recording deletions made after a
backup is kept outside the database being restored, must outlive any backup that could contain deleted
content, and gates exposure: a restore fails closed until the ledger is reapplied and verified (ADR 0002;
ADR 0010). ADR 0014 adds that the ledger's protection is independent of the restored database and its backups
and that the reapply must be verifiable before exposure. The tombstone, event-log deletion and backups, reapply
order, the verification mechanism and evidence, restore authority, and audit remain M4. A replayed
`message.created` must not be used to resurrect a deleted body; the
active store's deletion state governs.

### Authorization boundary

**Delivery-time authorization (confirmed, ADR 0010; formerly P12a).** The
dispatcher authorizes each event against current state immediately before sending it, and an event the account
is not entitled to receive at that moment is not sent. A subscription check may exist but is not sufficient on
its own, because access can change while the connection is open. The authorization decision itself is
`03-roles-and-permissions.md`'s. When access to a resource is removed, delivery stops for that resource's
events, the connection stays open, and delivery continues for every resource whose authorization is unaffected,
including unrelated direct messages. Any additional checkpoint, timing bound, invalidation mechanism, reconnect
rule, or refusal report is R5 and M5.

**P12b — Send authorization happens before any write or event.** A sender who cannot see the channel or does
not participate in the conversation is refused, and no message or event is written. The refusal identifier for
channel or conversation access is not named here; `03-roles-and-permissions.md` R6 and area 5 own it.

**Lost access filters the affected resource (confirmed consequence, ADR 0010; formerly P12c).** A role change,
membership removal, or private-channel revocation that removes access — the creator case only where the revoke
power applies (ADR 0012) — stops delivery for that resource's
events, because every event is re-authorized at delivery (ADR 0010). The connection stays open, and delivery
continues for every resource whose authorization is unaffected; a server-scoped change does not stop
direct-message delivery. This document does not promise any additional bound beyond the delivery-time check,
does not retract already-delivered content, and does not settle an invalidation mechanism, reconnect
re-evaluation, or how a refusal is reported (R5, M5). The only other confirmed bound in this area is session
revalidation at least once every 30 seconds (ADR 0012); its enforcement, the expiry-only case, and the
session-closure reporting are A23, and it is a safety net, not a bound on authorization changes (ADR 0010).

**A revoked or ended session is a different event and closes its connections (confirmed, ADR 0014).** When a
session is revoked or ended, every open WebSocket connection authenticated by it is closed promptly — not at the
next revalidation, not on the next delivery, and not when the client next sends — because the session every
stream on the connection depends on is gone. That is a session decision, not an authorization decision: a lost
resource authorization keeps the connection and filters one resource (above), and a session revocation closes the
socket rather than one server's stream. The revocation half of the old A23 choice is therefore settled; what
stays open is the expiry-only case (a session that merely reached its absolute or idle deadline, including its
receive-only treatment), how a revocation reaches a live connection, the close code and reason text, how the
client tells an intentional closure from a network failure, keepalive, and whether revalidation re-checks
subscriptions. No close code or propagation mechanism is chosen here.

**P12d — Instance-administrator live access to direct messages is open.** The confirmed power is to view
current DM contents (ADR 0002). Whether an instance administrator receives live DM events, and whether that
requires a membership or a separate subscription, is not decided here.

### Write and delivery transport (proposed)

**P13 — Writes use HTTP; WebSockets carry server-to-client events.** A message send, edit, or delete is an HTTP
request with an ordinary request/response result, so authorization, CSRF handling, error reporting, and
idempotency stay on one path (area 2; area 5). The authenticated WebSocket connection carries committed events
from the server to the client and is not a second write path. The dispatcher therefore has one direction to
reason about. A refused write cannot arrive as a protocol error on an already-open channel.

The actual endpoints, methods, status codes, and payloads belong to area 5. If area 5 or the user requires a
WebSocket write path, that path needs its own refusal, idempotency, authorization, and ordering rules; this
document does not assume one, and M2 records the question.

### Markdown boundary

**P14 — Store the body as submitted text, not as rendered HTML.** The proposal is that the active store keeps
the source text and that rendering happens at read or display time. ADR 0012 records source text as the
candidate stored form but does not adopt this proposal; whether source text is stored is M6. Storing rendered
HTML would make every future sanitization fix a data migration and would let a stored payload bypass a later
policy. Whether the server or the client renders is M6.

**P14 — The rendering policy and subset are fixed; the remaining mechanics are M6.** ADR 0011, ADR 0012, and
ADR 0015 fix the boundary: the supported subset is ordinary formatting, lists, blockquotes, inline and fenced
code, and links; user-authored raw HTML is escaped and displayed as text, never interpreted as markup and not
rejected outright; a link becomes navigable only when its scheme is `http`, `https`, or `mailto`, and any other
scheme renders as inert text rather than a navigable link; no remote image is loaded and rendering makes no
request for one; and the renderer is a maintained sanitizer or an allowlist renderer, for every message body
including direct messages and previous versions, wherever rendering happens. What remains open is the exact
accepted syntax, how a disallowed link or image syntax is displayed, code highlighting, length limits, whether
the server or the client renders, the stored form, and the tests that prove the policy (`01-product-domain.md`
Q14; M6). The renderer library and its exact version are the implementer's choice under `D2`, recorded with its
pin; the constraint above is not. Until those are approved, an
implementation must not widen the confirmed boundary — for example by interpreting user-authored HTML as markup,
by turning a disallowed-scheme target into a navigable link, by loading a remote image, or by selecting a
renderer that receives no security updates — and must not claim a sanitizer is correct beyond its tests.

## End-to-end flows

The flows below describe the intended end-to-end behaviour. Each step names the decision it depends on; a step
marked open is not implementable as a guarantee until the named question is answered.

### F1 — Send a channel message and deliver it

1. A signed-in account submits a message for a channel it can see. Writes use HTTP request/response under
   P13; the session is authenticated by area 2. The specific endpoint is area 5's.
2. The server authorizes the send against current channel visibility (`03-roles-and-permissions.md`). A
   refusal changes no state and writes no event.
3. The server validates the body under the content rules (M6; size and content policy are Q14). It writes the
   message, its initial version, and `message.created` in one transaction (P4), assigning the stream sequence
   under P5.
4. The transaction commits. The dispatcher reads the committed event after commit (confirmed) and authorizes
   each delivery against current state immediately before sending it (confirmed, ADR 0010; see "Authorization
   boundary").
5. The sender receives the HTTP response. If the same event also arrives on the sender's WebSocket, the
   client deduplicates by `event_id` (P8). No exactly-once promise is made.
6. If the process crashes between step 4's commit and the send, the event remains in PostgreSQL. A restarted
   dispatcher or a client resync recovers it (confirmed no-loss; M2 decides the client-visible recovery).

### F2 — Send a direct message

1. A signed-in account submits a direct message to a 1:1 conversation. The server checks that the account is a
   participant; a third account cannot take part, and an instance administrator's confirmed power is to view
   current contents, with any further power open in Q6.
2. Whether the conversation already exists or is created is Q12. The event stream is the conversation record.
3. The write and event are atomic as in F1. The stream sequence orders events within that conversation (P5).
4. The event goes to the two participants' authorized connections, each delivery authorized against current
   state immediately before sending it (ADR 0010). Server membership changes do not affect this stream
   (ADR 0002).
5. Whether an instance administrator receives the live event, rather than reading current contents over HTTP,
   is Q6 and P12d's open point.

### F3 — Edit within the window

1. The author submits an edit strictly before creation plus 24 hours, measured with the injected clock.
2. The server authorizes authorship and the time window. At or after the boundary it returns
   `EditWindowExpired`, makes no state change, writes no event, and the UI must already hide the affordance
   (ADR 0002).
3. On success, the server replaces the current body, inserts the previous body as a version, and writes
   `message.edited` in one transaction (P4).
4. The dispatcher delivers the edit event. The event carries metadata only (ADR 0012), so a client fetches the
   new body from the active store or holds its own submitted value.
5. A server administrator views previous versions through the history read path (area 5); a non-administrator
   author is refused. History visibility grants no current content access (ADR 0002). The administrator's view
   is audited with the actor, the message, the action, and the time, and the record copies no version
   (ADR 0011). The record is durable (ADR 0014) and written as part of the action, which fails if it cannot be
   written (ADR 0015); the coupling's atomic mechanism, storage, retention, readers, and further fields are open
   (`03-roles-and-permissions.md` R6).
   Version retention is 90 days by default; the configurable period and boundary are Q16.

### F4 — Delete a message

1. The author, or a server administrator deleting another member's server message, requests deletion. Whether
   other administrator cases are permitted is Q13.
2. The server authorizes the deletion and removes the current body and all previous versions from the active
   store. It writes `message.deleted` in the same transaction (P4). The event carries no body (ADR 0012). When a
   server administrator deletes another member's server message, the deletion is audited with the actor, the
   message, the action, and the time, and the record copies no body (ADR 0011). The record is durable (ADR 0014)
   and written as part of the action, which fails if it cannot be written (ADR 0015); the coupling's atomic
   mechanism, storage, retention, readers, and further fields are open (`03-roles-and-permissions.md` R6).
3. The dispatcher notifies authorized connections; clients remove the message from their view. The HTTP read
   path no longer returns it and the history path no longer returns its versions.
4. Deleted content may remain in backups until they expire (90 days default). Restoring a backup must reapply
   deletions from the ledger before exposure; the ledger is kept outside the database being restored,
   independently protected from it and its backups, must outlive any backup that could contain deleted content,
   and the restore fails closed until it is reapplied and the reapply verified (ADR 0002; ADR 0010; ADR 0014).
   The ledger's contents, storage, and verification mechanism, the event-log treatment, the purge timing, the
   reapply order and races, restore authority, and audit are M4; this document does not claim they are solved.
5. If the delete and an edit race, P5 serializes them within the stream, but which one wins and what the loser
   sees is M4's policy. No outcome is promised here.

### F5 — Reconnect, replay, and resync

1. The client reconnects. The handshake presents the session cookie and authenticates it before the upgrade, and
   checks the origin (ADR 0003 to ADR 0006; ADR 0012).
2. The client subscribes to the streams it can see and presents its last cursor per stream, if it has one.
3. If the cursor is within retention, the server replays events after it in stream order, then continues
   live. Duplicates at the boundary are possible; the client deduplicates (P8, P9).
4. If the cursor is older than retention, unknown, or the backlog is too large, the server tells the client to
   resync. The client fetches current history over HTTP and subscribes from the current end. The exact trigger
   and refusal are M2 and M3.
5. Re-authorization at reconnect uses current state. What the client is told when it no longer qualifies for a
   subscription is M5 and area 5.

### F6 — Backend restart or crash

1. The process stops with committed events in PostgreSQL and an in-memory dispatcher position that is lost.
2. On restart, the dispatcher reads the committed log again. Events are not lost from the log (ADR 0001). It
   does not replay the entire log to every client automatically; clients reconnect and use F5.
3. Clients that were connected must reconnect and re-authenticate. Whether their cursors are still valid is
   M2; whether the server retains any per-client position is not decided.
4. If the dispatcher cannot reach PostgreSQL, it retries and reports lag. The client-visible failure mode is
   M2 and area 5.

### F7 — Membership, role, or private-channel access changes while connected

1. The change commits under area 3's rules. It may produce a control event (P3), but its stream and ordering
   are M1's and its delivery is M5's.
2. Future sends are checked against current state. A removed member's send is refused; a private-channel
   creator whose access has been revoked while the revoke power applied has their send refused; a creator who
   counts as a server administrator cannot be revoked while the status holds (ADR 0002; ADR 0012). Direct
   messages are unaffected (ADR 0002).
3. Every delivered event is authorized immediately before delivery, so a removed member, or a private-channel
   creator whose access has been revoked while the revoke power applied, stops receiving that resource's
   events; the connection stays open, and delivery continues for unaffected resources, including unrelated
   direct messages (ADR 0010; ADR 0014). The separate 30-second session revalidation (ADR 0012) is a session
   safety net, not a bound on authorization changes. No additional authorization bound, invalidation mechanism,
   reconnect rule, or refusal report is promised; those are R5 and M5. No already-delivered event is retracted as
   a guarantee. An implementation must not describe the change as bounded beyond the per-event check, and must
   not close the connection for it: a lost resource authorization is not a session revocation, and only the
   latter closes the socket (ADR 0014; F10).
4. Removing a member does not delete their messages. Rejoining requires a new invitation and starts at Member;
   an explicit private-channel grant is cleared on leave and rejoin (ADR 0008), with the exact instant and
   removal+rejoin treatment open in `03-roles-and-permissions.md` R4.

### F8 — Instance administrator views current direct messages

1. An instance administrator reads a conversation's current contents through the normal read path. This is a
   confirmed power (`01-product-domain.md` Q6).
2. That read is an HTTP read and does not by itself create a live subscription, does not grant send authority,
   and does not grant previous versions beyond the confirmed history rule. Whether a live subscription is
   allowed is Q6 and M5.
3. The read is authorized at instance scope; a session from another instance authenticates nothing here.
4. The access is audited with the acting account, the conversation, the action, and the time, and the record
   copies no conversation content (ADR 0011); the record is durable (ADR 0014) and written as part of the
   access, which fails if it cannot be written (ADR 0015). The coupling's atomic mechanism, storage, retention,
   readers, and further fields are open (`03-roles-and-permissions.md` R6). The notice telling accounts that
   instance administrators can access direct messages is available under the confirmed disclosure (ADR 0011);
   its placement, timing, and wording are open (`03-roles-and-permissions.md` R6).

### F9 — Restore a backup

1. An operator restores Concord-controlled data. Before restored data is exposed to any user, the restore must
   complete every correction ADR 0015 requires against the restored data (ADR 0002; ADR 0010; ADR 0015).
2. The restore reapplies message deletions before exposure (ADR 0002). The deletion ledger is approved as a
   protected store outside the database being restored: it must be durable, protected from the restore, and must
   survive at least as long as any backup that could contain content deleted after that backup was taken. A
   restore must not expose restorable data until the ledger has been reapplied and the reapply verified; if the
   ledger is unavailable, incomplete, or cannot be verified, the restore fails closed (ADR 0010).
3. The ledger's protection is independent of the database and backup system being restored, and the procedure
   must be able to establish before exposure both that the ledger is intact and covers the period it needs and
   that the reapply completed (ADR 0014). A ledger that fails either check keeps the restored data closed.
4. The restore enforces edit-history retention, so history older than the configured retention period is not
   restored to visibility; it invalidates every session and every outstanding invitation present in the restored
   data; and it requires every account to sign in again (ADR 0015). A password changed after the backup may be
   reverted to its earlier hash, and safe handling of that credential rollback remains unresolved; no reset,
   forced change, notification, or re-authentication path is approved (ADR 0015).
5. The ledger's storage technology and location, its contents, retention enforcement, the reapply order against
   concurrent writes, the verification mechanism and the evidence it produces, how retention is computed at
   restore time, how session and invitation invalidation are implemented and evidenced, quarantine mechanics,
   restore authority, and whether a restore is audited are M4 and area 6's. No restore procedure may be
   described as satisfying the confirmed requirement until those are specified; the external protected store,
   independent protection, the verifiable reapply, the fail-closed gate, and the retention and invalidation
   steps are already fixed.

### F10 — Session revoked or ended while connected

1. A session is revoked or ends: sign-out, the revocation mechanism area 2 defines, or an administrator-initiated
   termination if one is later approved (ADR 0014). A session that has merely reached its absolute or idle
   deadline is the separate expiry case.
2. Every open WebSocket connection authenticated by that session is closed promptly, without waiting for the next
   30-second revalidation, the next delivery, or a client message (ADR 0014). Already-delivered content is not
   retracted (ADR 0010).
3. The closure does not filter one resource or leave other streams running: the session every stream depends on
   is gone (ADR 0014). It is the opposite of F7, where a lost resource authorization keeps the socket open.
4. The closure applies whether the connection is sending or receiving; receive-only treatment belongs only to
   the expiry-only case (step 5; ADR 0014). How the revocation reaches the live connection, the close code and
   reason text, how the client tells an intentional closure from a network failure, and keepalive are A23 and
   area 5's; no close code is chosen here.
5. The 30-second revalidation remains in force as the safety net for a revocation this path misses (ADR 0012;
   ADR 0014). An expiry-only session's connection is A23's open case.

## Errors

These are domain-level identifiers. Transport representation, status codes, and payload shape belong to area 5.

| Error | Raised when | Status |
| --- | --- | --- |
| `EditWindowExpired` | An edit is attempted at or after creation plus 24 hours | Confirmed (`01-product-domain.md`) |
| `NotAMember` | A non-member acts on a server or channel where membership is required | Confirmed (`01-product-domain.md`; ADR 0010): a member instance administrator counts as a server administrator there, and a non-member instance administrator is refused |
| `ReplayUnavailable` | A cursor is older than retained events, unknown, or beyond the approved backlog | Proposed name (M2, M3) |
| Message modification denial | An account other than the author, or an unauthorized administrator, attempts an edit or delete | Identifier not named; open (`03-roles-and-permissions.md` R6, area 5) |
| Channel or private-channel access denial | An account that cannot see a channel attempts to read, send, or subscribe | Identifier not named; open (`03-roles-and-permissions.md` R4, R6, area 5) |
| Conversation access denial | A non-participant attempts to read or send in a direct-message conversation | Identifier not named; open (`03-roles-and-permissions.md` R6, area 5) |
| Event-log write failure | The event cannot be written in the message transaction | The mutation fails as a whole; the transport error is area 5's |
| Delivery backlog overflow | A connection's queue exceeds the approved bound | Identifier and behaviour open (M2) |
| Connection closed on session revocation | The session authenticating an open connection is revoked or ends | Not an error identifier: the server closes the connection promptly (ADR 0014); close code, reason text, and how the client distinguishes it from a network failure are open (A23, area 5) |
| Markdown or content rejection | The body violates the approved content or Markdown policy | Identifier open until M6 and Q14; escaped raw HTML, the `http`/`https`/`mailto` link allowlist, no remote images, the restricted subset, and a maintained renderer are confirmed by ADR 0011, ADR 0012, and ADR 0015 |

A refused send, edit, or delete changes no state and writes no event. A failed event insert rolls back the
state change. The error returned to the client must not disclose a message, channel, or conversation the
account cannot see; whether denials disclose resource existence is `03-roles-and-permissions.md` R6.

## Configuration

This document names no configuration key. The following values are confirmed defaults or confirmed
requirements, but their keys, accepted values, measurement start, and boundary treatment are not decided here:

- Previous-version retention: a configurable fixed period, 90 days by default (ADR 0002; Q16).
- Backup retention: 90 days by default, the only approved exception to deletion (ADR 0002; Q16).
- Administrator audit-record retention, readers, storage, and the coupling's atomic mechanism: required for the
  four confirmed actions, values and mechanism open (`03-roles-and-permissions.md` R6; area 6; ADR 0011); each
  record is durable (ADR 0014) and written with its action, so the action fails if the record cannot be written
  (ADR 0015).
- WebSocket session revalidation: at least once every 30 seconds as the safety net; a revoked or ended session's
  connection is closed promptly rather than at the next revalidation (ADR 0012; ADR 0014). The expiry-only case,
  the closure's propagation, the close code and reason text, and the enforcement mechanism are open (A23).
- Deletion-ledger protection and verification: independent of the database and backups being restored, with a
  reapply that can be verified before exposure; the mechanism, evidence, and enforcement are open (ADR 0014;
  M4; area 6).
- Approved WebSocket origins: operator-controlled, explicit, no wildcards, fail closed (ADR 0004 to ADR 0006;
  A22).

The event log's retention, replay window, dispatcher poll interval, per-connection queue bound, backlog
threshold, and resync threshold are all open (M2, M3) and have no default here. Area 6 owns the configuration
surface. An implementation must not hard-code a different retention, an "unlimited" event log, or a
backlog bound in place of an unanswered default.

## Additional dependencies

None. The repository has no dependency manifest yet, and this document selects no WebSocket framework, event
dispatcher, Markdown parser, or sanitizer. The delegated choices `D1` and `D2` are made by the implementer under
ADR 0014 and ADR 0015, and recorded here with an exact version when a library is chosen; the property each must
satisfy stays as stated above and is not delegated with the tool. If any other answer requires a dependency, the change that adds
it must record the exact version here and add the matching pin once the project has manifests.

## Dependencies on other documents

| Document | What this document uses | What stays there |
| --- | --- | --- |
| ADR 0001 | HTTP plus WebSockets, one process, PostgreSQL as source of truth with the ADR 0010 deletion-ledger exception, transactional event log, no broker | Schema, packaging, deployment topology, horizontal scaling; no other external durable store |
| ADR 0002 | Message creation, edit window, previous versions, deletion and backup rules, channel and DM visibility, membership retention | Role catalogue, administrator appointment, channel naming, account lifecycle |
| ADR 0003 to ADR 0006 | Handshake-time authentication, origin checks before upgrade, no URL credential, and the session cookie presented at the handshake with revalidation at least every 30 seconds (ADR 0012) | Session lifetime, the cookie's name and expiry, CSRF, origin keys (A22), the expiry-only session case, closure propagation, close code, and revalidation enforcement (A23) |
| ADR 0007 to ADR 0010 | Administrator status and the confirmed powers that touch message history and deletion; membership-conditioned instance-administrator status as separate authority; the member-administrator invariant; recovery without content access; delivery-time authorization; the deletion ledger's external protected store and fail-closed restore | Role catalogue, appointment and recovery mechanisms, further permissions, the creator status-loss transition, ledger contents, verification mechanism, and reapply procedure, audit storage and retention |
| ADR 0011 | The safe-rendering boundary — no raw HTML interpreted as markup, restricted link schemes, maintained sanitizer or allowlist renderer; the audit obligation for instance-administrator direct-message reads, administrator previous-version views, and deletion of another member's server message; the direct-message access disclosure | The exact Markdown syntax within the subset ADR 0015 fixes, disallowed-link and image-syntax display, rendering location, stored form, length limits (the renderer library and version are `D2`); the audit record's durability is added by ADR 0014 and its write-with-the-action coupling by ADR 0015, so its storage, atomic mechanism, retention, readers, and field set stay here; the notice's placement and wording |
| ADR 0012 | The session cookie handshake and 30-second revalidation, separate instance-administrator authority, the private-channel creator rule, per-stream ordering, at-least-once delivery with deduplication and HTTP resync, body-free event rows, and restricted Markdown | Retention (M2, M3) and control-event ordering (M1; counter serialization is `D1`), the expiry-only session case and closure mechanics (A23), appointment and recovery mechanisms, the creator status-loss transition, the exact Markdown syntax and display (M6) |
| ADR 0013 | A signed-in known-password change, which is area 2's, and the confirmation that the non-revocable-creator rule covers a member instance administrator | The password change's operation, confirmation, audit, validation, and errors (area 2); its session effect is fixed by ADR 0015 — every other session is revoked and the session making the change stays; the creator status-loss transition |
| ADR 0014 | Prompt closure of a revoked or ended session's connection beside resource-level filtering, durable audit records, the deletion ledger's independent protection with a verifiable reapply, and the delegated counter serialization | A23's expiry-only case, including its receive-only treatment, propagation, close code, reporting, keepalive, and subscription re-check; the audit record's atomic mechanism, storage, retention, and readers (the coupling and failed-write behaviour are fixed by ADR 0015); the ledger's contents and verification mechanism; the `D1` and `D2` choices themselves |
| ADR 0015 | Server-administrator appointment and demotion bounded by the zero-administrator invariant; operator-run instance-administrator appointment and removal; other-session revocation on a known-password change; administrator session ending without a password reset; the audit record written with its action, failing the action when it cannot be written; the restore's pre-exposure retention and session and invitation invalidation steps; the restricted Markdown subset with an implementer-selected pinned renderer; the delegated invitation encoding and rate-limit defaults | Appointment and demotion interface, acceptance, confirmation, and audit; the operator command's shape; the password-change operation and audit; which sessions may be ended; the audit atomic mechanism, storage, retention, readers, and field set; the restore mechanism, evidence, authority, and credential-rollback handling; the exact Markdown syntax and display; the invitation entropy floor, digest, delivery, and rate-limit keys and windows |
| `01-product-domain.md` | Domain vocabulary, confirmed message and DM decisions, Q6, Q12, Q13, Q14, Q16, in the parts ADR 0010 to ADR 0013 and ADR 0015 leave open | Product questions not about delivery |
| `02-authentication-and-sessions.md` | Authenticated account, instance-scoped session, handshake authentication, session revocation | Registration, sign-in, sessions, bootstrap, recovery, audit mechanics |
| `03-roles-and-permissions.md` | Current-state authorization model, action matrix, R5, R6, including the ADR 0010 membership condition and invariant, and the ADR 0011 audit obligations and disclosure | Role catalogue, overrides, private-channel details, additional live-connection rules, audit storage and retention, notice wording |
| Area 5 (API surface) | The semantic actions and proposed events above | Paths, status codes, payloads, WebSocket frames, generated types, error transport |
| Area 6 (packaging and operations) | The confirmed defaults, required configurability, the external ledger store, and the audit-record storage and retention obligation above | Configuration keys, backup tooling, deployment topology, ledger storage choice, log retention operations, audit storage and retention |
| Area 7 (frontend extensibility) | Event names and payload versioning as a possible extension surface | Whether extensions can consume or add events |
| Area 8 (federation boundaries) | Instance-qualified events and the explicit statement that the log is not federation transport | Cross-instance delivery, identity mapping, trust |

The split with area 3 is: area 4 decides what is delivered and in what order; area 3 decides who is entitled
to receive it after a change, and ADR 0010 fixes the delivery-time decision both areas apply. R5 and M5 meet at
the remaining timing and reporting boundary. The split with area 2 is: area 2 authenticates the session and owns
the handshake; area 4 owns what the authenticated connection subscribes to and receives.

## Testing

All tests run without external network access, without wall-clock sleeps, and without dependence on test
order. They use an isolated test database — in-memory where the case allows, and a local isolated PostgreSQL
where transaction, lock, or concurrency behaviour is the subject — and an injected clock for the 24-hour and
retention boundaries. The dispatcher is invoked explicitly by the test, or advanced by a test-controlled
poll, so no timing assumption stands in for a commit or a delivery. Audit records are captured through an
injected in-memory sink for the content and field assertions; the durability ADR 0014 requires is proven against
the configured durable store once that store is specified, so T35 stays blocked until then
(`03-roles-and-permissions.md` R6; ADR 0011). No test writes to a real user's data or configuration directory;
no test sends email, calls a federation peer, or starts a broker. Each case is marked **determinable** (writable
once the described behaviour is accepted) or **blocked by the named question** (not writable until it is
answered), using `M`, `A`, or `Q` as the source names it.

1. **T1 — A message and its event commit together.** Given an authorized member in a channel, when a send
   succeeds, then exactly one message, its initial version, and one `message.created` event are visible in a
   fresh transaction; when a forced failure occurs after the event insert, then neither the message nor the
   event exists. *Determinable* (P4; ADR 0001).
2. **T2 — Nothing is delivered before commit.** Given a transaction that has inserted a `message.created`
   event but has not committed, when the dispatcher is run from a second connection, then the event is not
   delivered; after the transaction commits, the dispatcher delivers it at least once in the test's controlled
   run. *Determinable* (P4).
3. **T3 — A rolled-back event is never delivered.** Given a transaction that inserts an event and then rolls
   back, when the dispatcher reads the stream, then the event is absent and no connection receives it.
   *Determinable* (P4).
4. **T4 — Per-stream order survives concurrent commits.** Given two transactions that append to the same
   channel, the first delaying its commit, when the second attempts to append, then it cannot be assigned a
   lower counter than the first's; after both resolve, a reader sees the first transaction's event before the
   second's, and no event with a lower counter appears after a higher one in that stream. *Determinable*
   (ADR 0012) for the ordering outcome; how the counter is serialized is the implementer's choice (`D1`).
5. **T5 — A late commit is not skipped by a global watermark.** Given two streams and an interleaving in which
   a lower insert-time value commits after a higher one, when the dispatcher reads each stream, then every
   committed event is delivered in its stream's counter order and no cursor advances across an unresolved
   event. The test asserts that no global "highest value seen" is used as a commit watermark. *Determinable*
   (ADR 0012) for the per-stream outcome and the no-global-watermark rule; the serialization mechanism is the
   implementer's choice (`D1`).
6. **T6 — A crash after commit does not lose the event.** Given a committed event and a stopped dispatcher,
   when a new dispatcher instance reads the log, then the event is available and is delivered or replayed to a
   newly subscribing client. *Determinable* (ADR 0001; the client-visible recovery is M2).
7. **T7 — An edit before the boundary retains the previous version.** Given a message created at time `t` and
   an injected clock at `t + 24h - 1s`, when the author edits it, then the current body changes, the previous
   body is readable as a version, and one `message.edited` event exists. *Determinable* (ADR 0002).
8. **T8 — An edit at and after the boundary is refused.** Given the same message and an injected clock at
   exactly `t + 24h` and at `t + 24h + 1s`, when the author edits, then each attempt fails with
   `EditWindowExpired`, the current body is unchanged, no version is added, and no event is written.
   *Determinable* (ADR 0002).
9. **T9 — Previous versions follow the visibility rule.** Given an edited server message, when a server
   administrator, a non-administrator author, and an unrelated member request its previous versions, then the
   administrator succeeds and the other two are refused; the same test for a direct message succeeds only for
   an instance administrator. *Determinable* (ADR 0002; the instance-administrator DM rule is confirmed).
10. **T10 — Previous versions expire at the configured boundary.** Given a previous version older than the
    configured retention and an injected clock, when the retention boundary passes, then the version is no
    longer readable while the current message remains. *Blocked by Q16* for the key, value, measurement start,
    and boundary; the test shape is fixed.
11. **T11 — Deletion removes current content and history from the active store.** Given a message with two
    previous versions, when its author deletes it, then neither the current body nor either version is
    readable, and one `message.deleted` event exists. The event contains no body (ADR 0012). *Determinable*
    (ADR 0002; ADR 0012); the tombstone form and the ledger's contents remain M4.
12. **T12 — Replaying a deletion does not restore content.** Given a message that was created, edited, and
    deleted, when a client replays retained events from before creation, then it receives metadata-only events
    and cannot retrieve the deleted body from the active store or from an event row. *Determinable* (ADR 0012):
    event rows carry no body; the tombstone and the ledger's reapply remain M4.
13. **T13 — A private-channel non-member is not delivered events.** Given a private channel, a member with an
    access grant, and a member without one, when both subscribe, then the granted member receives the channel's
    events and the other does not. *Determinable* (ADR 0002; `03-roles-and-permissions.md`).
14. **T14 — Lost access stops only that resource's delivery.** Given a connected member whose private-channel
    access grant as an added member is revoked and who also participates in a direct-message conversation, when
    the revocation commits and the dispatcher next has events for both resources, then the channel event is not
    delivered, the conversation event is delivered, and the connection stays open. *Determinable* (ADR 0002;
    ADR 0010); any additional checkpoint, timing bound, invalidation, reconnect, or retraction rule is R5 and
    M5.
15. **T15 — A revoked session's connection is closed without waiting for revalidation.** Given an open
    authenticated connection with at least two streams, an injected clock, and the 30-second revalidation not
    yet due, when its session is revoked or ends, then every connection authenticated by that session is closed
    promptly — before the next revalidation, delivery, or client message — no further event is delivered, and no
    stream on it is kept alive. *Determinable* (ADR 0014). The close code, reason text, how the closure reaches
    the connection, and how the client distinguishes it from a network failure are A23 and area 5's.
16. **T16 — A handshake with no session, a bad origin, or no origin is refused before upgrade.** Given a
    handshake with no session cookie, with an unapproved origin, and with a missing, empty, or malformed
    `Origin`, when each is attempted, then each is refused before the connection is upgraded; a valid session
    cookie from an approved origin is accepted. *Determinable* (ADR 0003 to ADR 0006; ADR 0012); origin
    configuration values and refusal reporting are A22.
17. **T17 — A direct message survives server membership changes.** Given two accounts in a 1:1 conversation,
    when one leaves or is removed from a server, then messages in the conversation are still readable and
    deliverable to both participants. *Determinable* (ADR 0002).
18. **T18 — An unauthorized send writes nothing.** Given a member who cannot see a private channel and a
    non-participant in a conversation, when each attempts to send, then each is refused, no message exists, and
    no event is written. *Determinable* (ADR 0002; `03-roles-and-permissions.md`).
19. **T19 — A slow consumer is bounded.** Given a connection whose queue reaches the approved bound, when
    another event is dispatched, then the implementation takes the approved action — disconnect and require
    resync, drop with a stale cursor, or block — without unbounded memory growth. *Blocked by M2*.
20. **T20 — Event retention purges only the log.** Given an event older than the approved event retention and
    a message that is still in the active store, when the retention purge runs at the boundary, then the event
    is unavailable for replay while the message remains readable over HTTP. *Blocked by M3*.
21. **T21 — A restore completes its corrections before exposure.** Given a backup containing a message deleted
    after the backup with a ledger that records the deletion, an edit history older than the configured
    retention, a session issued before the restore, and an outstanding invitation used or revoked after the
    backup, when the approved restore procedure runs, then before any user is exposed the deletion is reapplied
    and verified by evidence the procedure can check, expired history is not restored to visibility, and every
    restored session and outstanding invitation is invalidated so every account must sign in again; the restore
    does not reach exposure if the ledger is unavailable, incomplete, fails verification, or the reapply cannot
    be shown to have completed. A password changed after the backup may be reverted to its earlier hash, and no
    reset, forced change, notification, or re-authentication path is approved to handle it. *Blocked by M4* for
    the reapply procedure and the verification mechanism and by area 6 for how retention and invalidation are
    implemented and evidenced; the pre-exposure steps and the fail-closed gate are confirmed by ADR 0010,
    ADR 0014, and ADR 0015, while the credential rollback stays explicitly unresolved.
22. **T22 — Duplicate delivery is harmless.** Given the same event delivered twice to a client, when the
    client applies both, then the rendered state contains one message and one edit, and the duplicate is
    ignored by the stable event identifier (`event_id`). *Determinable* (ADR 0012); the wider client protocol,
    including the replay/live handoff, remains M2.
23. **T23 — Raw HTML is escaped and never becomes executable markup.** Given a body containing raw HTML, a
    script element, and an event-handler attribute, when it is stored and rendered under the policy, then no
    executable markup reaches the browser, the script does not run, and the raw HTML appears as text.
    *Determinable* (ADR 0011; ADR 0012; ADR 0015) for the outcome; the exact accepted syntax and the rendering
    location remain M6, and the renderer library and version are `D2`.
24. **T24 — An instance administrator's live DM access follows Q6.** Given an instance administrator who is
    not a participant, when they subscribe to a conversation's events, then the subscription is accepted or
    refused according to Q6 and M5. *Blocked by Q6 and M5*.
25. **T25 — Instance-administrator server-message powers follow membership and need no ladder position.**
    Given one instance administrator who is a current member of a server and holds no Administrator position,
    and one who is not a member, when the member views a server message's previous versions and deletes
    another member's server message, then both actions succeed; when the non-member attempts either, then each
    is refused with no state change and no event. *Determinable* (ADR 0002; ADR 0008; ADR 0010; ADR 0012).
26. **T26 — An instance administrator's direct-message read is audited.** Given a conversation between A and B
    and an instance administrator who is not a participant, when the administrator reads the conversation's
    current contents over HTTP, then the read succeeds and exactly one audit record names the administrator, the
    conversation, the read action, and the time, and carries no conversation text (ADR 0011). Given A reading
    the same conversation, no such administrator-audit record is written. *Determinable* (ADR 0011); whether a
    refused read is recorded remains `03-roles-and-permissions.md` R6's.
27. **T27 — Administrator previous-version views are audited.** Given an edited server message, when a server
    administrator reads its previous versions, then one audit record names the administrator, the message, the
    view action, and the time, with no copied version. Given an edited direct message, when an instance
    administrator reads its previous versions, then the same record shape is written for that message. The record
    is written with the view, so the view fails if the record cannot be written (ADR 0015); its durability is
    ADR 0014's, and its atomic mechanism, storage, retention, and readers are R6's. Given a non-administrator
    author whose request is refused, no version is returned and the refused-attempt question remains R6's.
    *Determinable* (ADR 0011; ADR 0014; ADR 0015).
28. **T28 — A server administrator's deletion of another member's server message is audited.** Given a server
    administrator and a message authored by another member, when the administrator deletes it, then the message
    leaves the active store and one audit record names the administrator, the message, the delete action, and
    the time, and carries no message body (ADR 0011). *Determinable* (ADR 0011); the record is durable (ADR 0014)
    and written with the deletion, which fails if the record cannot be written (ADR 0015); its atomic mechanism,
    storage, retention, readers, and further fields are R6's.
29. **T29 — Audit records copy no content or credential.** Given each audited read or deletion, when its record
    is inspected, then it contains no message body, previous version, conversation text, password, session
    credential, or session digest (ADR 0003; ADR 0011). *Determinable* for the forbidden
    fields; the full field set and storage are R6's.
30. **T30 — Only the approved link schemes become navigable.** Given a body containing `http`, `https`, and
    `mailto` links and links whose scheme is `javascript:`, `data:`, or `vbscript:`, when it is rendered, then
    the first three become navigable and none of the last three does, each rendering as inert text with no
    navigable target; exactly how an inert link is displayed is M6. *Determinable* (ADR 0011; ADR 0012;
    ADR 0015) for navigability and inertness; the display of a disallowed link remains M6.
31. **T31 — The rendering policy covers direct messages and previous versions.** Given a direct message and a
    previous version that each contain raw HTML and a disallowed-scheme link, when each is rendered, then the
    HTML is escaped as text, no disallowed link is navigable, and no remote image is loaded, wherever the
    rendering happens. *Determinable* (ADR 0011; ADR 0012; ADR 0015) for the policy; the exact accepted syntax,
    the display choices, and the rendering location remain M6, and the renderer library and version are `D2`.
32. **T32 — A client that cannot resume resyncs over HTTP.** Given a connected client that presents no usable
    cursor for a channel and for a conversation, when it must resubscribe, then it fetches each resource's
    current messages over the normal read path and subscribes from the current end, and subsequent events
    arrive live. *Determinable* (ADR 0012) for the resync path; the trigger that makes a presented cursor
    unusable is M2 and M3's.
33. **T33 — A server-administrator creator's private-channel access cannot be revoked.** Given a private channel
    whose creator counts as a server administrator — through the Administrator position in one case and through
    member instance-administrator authority without the position in the other — when another server
    administrator attempts to revoke the creator's access, then the creator still sees the channel and can send
    there. Given a creator who is an ordinary Member, when a server administrator revokes, then the creator no
    longer sees the channel and cannot send. *Determinable* (ADR 0002; ADR 0010; ADR 0012; ADR 0013); what
    happens when the creator loses administrator status is open (`03` R4).
34. **T34 — Revalidation still catches a revocation the closure path missed.** Given an open authenticated
    connection whose revocation notification the test suppresses, and an injected clock, when the 30-second
    revalidation runs, then the session is found invalid and the connection stops being honoured, so a missed
    closure is still caught. *Determinable* (ADR 0012; ADR 0014) for the safety net; how the failed check is
    enforced and how an expiry-only session's connection is treated are A23.
35. **T35 — An audit record survives a process restart.** Given each audited action of ADR 0011 — an
    instance-administrator direct-message read, an administrator previous-version view, and a
    server-administrator deletion of another member's server message — when the audit record is written and the
    process is restarted, then the record is still present and readable with its actor, affected resource,
    action, and time, and it carries no content. *Blocked by `03` R6* for the durable store and its atomic
    mechanism; the durability, the write-with-the-action coupling, and the content-free shape are confirmed by
    ADR 0011, ADR 0014, and ADR 0015.

## Acceptance criteria

- [ ] A channel message and a direct message are stored in PostgreSQL with their author, stream, creation
  time, and initial version, and are readable by accounts that can see the channel or participate in the
  conversation, and, for current direct-message contents, by an instance administrator; a member instance
  administrator reaches server content through membership and administrator status, and a non-member gains no
  server content access (ADR 0010).
- [ ] A 1:1 direct-message conversation is between exactly two distinct accounts; no third account takes part,
  an instance administrator may view current contents under the confirmed rule, and no blocking exists in the
  first release.
- [ ] Direct messages are unaffected by server membership changes.
- [ ] A message write, its version records, and its event commit in one transaction, or none of them does.
- [ ] A refused send, edit, or delete changes no state and writes no event.
- [ ] No event is delivered before its transaction commits.
- [ ] A committed event is not lost by a crash between commit and dispatch; a restarted dispatcher or a client
  resync can recover it (ADR 0001).
- [ ] An author can edit strictly before creation plus 24 hours; at and after that instant the API returns
  `EditWindowExpired`, the UI hides the edit affordance, and no version or event is written.
- [ ] An edit retains the previous version, and previous versions are visible only to server administrators
  for server messages and instance administrators for direct messages; a non-administrator author is refused,
  and history access grants no other access.
- [ ] Previous versions are retained for a configurable fixed period with a 90-day default and are then no
  longer available; the key, accepted values, measurement start, and boundary handling are settled before
  implementation is called complete (Q16).
- [ ] Deleting a message removes its current content and all previous versions from the active store.
- [ ] Deleted content may remain in Concord-controlled backups with a 90-day default, as the only approved
  exception; the deletion ledger is a protected store outside the database being restored, its protection is
  independent of that database and its backups, it must outlive any backup that could contain deleted content,
  and restored data reapplies deletions before exposure, with the reapply verified and the restore failing closed
  until then (ADR 0010; ADR 0014); the ledger's contents, storage, and verification mechanism remain M4.
- [ ] Before any exposure, a restore also enforces edit-history retention so history older than the configured
  period is not restored to visibility, invalidates every session and every outstanding invitation present in
  the restored data, and requires every account to sign in again (ADR 0015). A password changed after the backup
  may be reverted to its earlier hash; safe handling of that credential rollback remains unresolved and no reset,
  forced change, notification, or re-authentication path is approved (ADR 0015); how retention is computed and
  how invalidation is implemented and evidenced remain area 6's and M4's.
- [ ] A member instance administrator without the Administrator position exercises the confirmed
  server-administrator message powers, including viewing a server message's previous versions and deleting
  another member's server message; a non-member instance administrator has no server content access and is
  refused (ADR 0010; ADR 0012).
- [ ] Each such administrator view of previous versions and each deletion of another member's server message is
  audited with the acting account, the message, the action, and the time, the record copies no content, the
  record is durable — it survives a process restart and is not only a memory buffer or a log line (ADR 0011;
  ADR 0014) — and it is written as part of the action, which fails if the record cannot be written (ADR 0015).
  The coupling's atomic mechanism, storage, retention, readers, and further fields remain open (`03` R6).
- [ ] Each instance-administrator view of current direct-message contents is audited with the acting account,
  the conversation, the action, and the time, the record copies no conversation content, the record is durable
  (ADR 0011; ADR 0014) and written as part of the view, which fails if it cannot be written (ADR 0015). Users
  are told that instance administrators can access their direct messages
  through a notice available before they rely on direct messages for privacy; its placement and wording remain
  open (`03` R6).
- [ ] Audit records for the confirmed actions contain no message body, previous version, conversation text,
  password, session credential, or session digest (ADR 0003; ADR 0011).
- [ ] A server administrator can delete another member's server message; the open administrator cases (Q13)
  are not implemented as if decided.
- [ ] A non-private channel is visible to every server member and accepts their messages; a private channel is
  visible to its creator while access is not revoked, to explicitly added members, and to all server
  administrators; everyone who can see it can send there. A creator who counts as a server administrator
  cannot have that access revoked while the status holds, and the revoke and restore power applies to a creator
  who is not a server administrator (ADR 0002; ADR 0012; ADR 0013).
- [ ] A WebSocket connection adds no authority; every delivered event is authorized against current state
  immediately before delivery, a subscription check is not the only gate, and a denied action changes no state
  (ADR 0010).
- [ ] A lost access stops that resource's delivery while the connection stays open and unrelated direct
  messages continue (ADR 0010); no additional authorization timing bound, invalidation mechanism, reconnect
  rule, refusal report, or retraction is claimed before R5 and M5 settle. The separate 30-second session
  revalidation is ADR 0012's and is not an authorization bound; a lost resource authorization never closes the
  connection (ADR 0014).
- [ ] A revoked or ended session closes every WebSocket connection authenticated by it promptly, without waiting
  for the next revalidation, a delivery, or a client message, and already-delivered content is not retracted
  (ADR 0014); the 30-second revalidation remains the safety net for a revocation that path misses (ADR 0012).
  The expiry-only case, the closure's propagation, the close code and reason text, and how the client tells an
  intentional closure from a network failure remain A23 and area 5's.
- [ ] The WebSocket handshake presents the session cookie with no separate ticket, authenticates the session
  and checks the origin before upgrade, refuses a missing or invalid session and a missing, empty, `null`,
  malformed, or unapproved origin, and never accepts a post-handshake message as authentication (ADR 0003 to
  ADR 0006; ADR 0012).
- [ ] No session credential appears in a URL, query string, fragment, referrer-leaking location, or log, and no
  separate handshake ticket exists (ADR 0005; ADR 0012).
- [ ] An open connection's session is revalidated against current session state at least every 30 seconds as the
  safety net; whether the expiry-only case closes the connection or refuses its next exchange, and the
  enforcement mechanism, are A23 (ADR 0012; ADR 0014).
- [ ] The event log is not the message archive: message history remains readable after an event-log purge, and
  event-log retention does not delete messages.
- [ ] Each channel and each direct-message conversation is a stream ordered by an explicit per-stream counter,
  and a lower counter in a stream always committed before a higher one (ADR 0012). No component treats a global
  database sequence, identity value, timestamp, or `event_id` as a commit order or a global watermark, and no
  global total order is promised across streams.
- [ ] Delivery is at-least-once; a client deduplicates repeated deliveries by the stable event identifier, and a
  client that cannot resume fetches current content over HTTP and subscribes from the current end (ADR 0012).
- [ ] Counter serialization is chosen by the implementer under `D1` and recorded with the implementation, and
  the choice keeps a lower counter committing before a higher one in the same stream; control-event ordering,
  cursor durability, the replay/live handoff, event-log retention, the replay window, and the backlog and
  slow-consumer policy are settled before ordering, delivery, and resume are called complete (M1, M2, M3).
- [ ] Deleting a message leaves no body in the event log: event rows carry identifiers and metadata only
  (ADR 0012). Whether event-log backups, replicas, or client caches could retain deleted content, and how the
  reapply treats them, remains M4; the ledger's external protected store, its independent protection, the
  verifiable reapply, and the fail-closed restore gate are confirmed by ADR 0010 and ADR 0014.
- [ ] Markdown bodies are rendered under the fixed policy: the subset is ordinary formatting, lists, blockquotes,
  inline and fenced code, and links; raw HTML is escaped and displayed as text and never interpreted as markup;
  only `http`, `https`, and `mailto` links become navigable and a disallowed link is inert text; no remote image
  is loaded; and the renderer is a maintained sanitizer or an allowlist renderer for every message body,
  including direct messages and previous versions, wherever rendering happens (ADR 0011; ADR 0012; ADR 0015).
  The exact accepted syntax, disallowed-link and image-syntax display, code highlighting, length limits,
  rendering location, and stored form remain M6 (Q14); the renderer library and its exact version are the
  implementer's (`D2`); P14's source-text storage is not approved by this criterion.
- [ ] No presence, typing, read-receipt, reaction, thread, mention, upload, voice, video, or federation
  feature is introduced by this area.

## Out of scope

- Registration, sign-in, sessions, session lifetime, the cookie's name and expiry, CSRF, and origin
  configuration (area 2; A1, A21, A22, A23). ADR 0012 fixes the handshake's credential presentation, which this
  document applies.
- The role catalogue, permission names, appointment, demotion, overrides, private-channel authorization
  details, and the default for unmentioned actions (area 3; R1 to R6). This document applies those decisions
  but does not make them.
- HTTP paths, status codes, error payloads, WebSocket frame formats, generated frontend types, and the
  transport representation of `EditWindowExpired` (area 5).
- Packaging, configuration keys and defaults, deployment topology, backup tooling and schedules,
  operational log retention, and audit-record storage, retention, and readers (area 6). The confirmed audit
  obligation for the administrator actions above, and the prohibition on copying content into a record, are
  specified here (ADR 0011).
- The direct-message access notice's placement, timing, and exact wording (`03` R6; ADR 0011); the obligation
  that users are told is specified above.
- Frontend extension points and whether extensions can add or consume events (area 7).
- Federation protocol, discovery, cross-instance identity mapping, and cross-instance delivery (area 8).
- File uploads, voice, video, horizontal scaling, runtime plugins, and GitLab SSO (ADR 0001).
- Presence, typing indicators, read receipts, reactions, threads, mentions, search, notifications, and push
  delivery. Threads, reactions, and mentions are open in `01-product-domain.md` Q14 and are not added here.
- Conversation reuse, self-messaging, read state, and other administrator powers (`01-product-domain.md` Q6,
  Q12).
- Administrator edit, other administrator deletion of server messages, and instance-administrator deletion of
  direct messages (`01-product-domain.md` Q13).
- Account deactivation, deletion, and message handling on account deletion (`01-product-domain.md` Q15).
- Channel rename, deletion of a channel other than the last, and server deletion (`01-product-domain.md` Q5,
  Q9, Q10).

## Open questions

Only the user resolves these. The prefix `M` distinguishes them from `Q`, `A`, and `R` in the other documents.
This document is `proposed` while any remains unanswered. Where a question restates another document's
question, it does so only to define this area's dependency and does not answer it.

| # | Question | Blocks implementation? |
| --- | --- | --- |
| M1 | Ordering mechanics beyond the delegated serialization: where control events are ordered and whether any causal order between a control event and a message event is promised, and whether any cross-stream order is needed. Per-stream ordering is fixed (ADR 0012); serializing the counter, including the rolled-back-counter treatment, is the implementer's choice (`D1`; ADR 0014) | yes (control-event and cross-stream ordering) |
| M2 | Resume mechanics: cursor durability; the replay/live handoff; backlog and slow-consumer policy; the resync threshold. At-least-once delivery, deduplication by the stable event identifier, and HTTP resync are fixed (ADR 0012) | yes (client protocol and dispatcher) |
| M3 | Event-log retention: duration or size, default, purge, replay window, relation to backups, and what happens to an expired cursor | yes (operations and replay) |
| M4 | Event-versus-deletion and the ledger: tombstones, the approved external ledger's contents and storage choice, the verification mechanism and evidence, event-log deletion and backups, reapply order, restore authority, how retention is computed and session and invitation invalidation implemented, and races. Event rows carry no message body (ADR 0012); the ledger is independently protected and its reapply verifiable before exposure (ADR 0014); the pre-exposure retention and invalidation steps are fixed (ADR 0015) | yes (deletion consistency claim) |
| M5 | Live authorization beyond the confirmed delivery-time check: additional checkpoints, any bound, invalidation, send-versus-receive reporting, retraction, reconnect reporting (the area-4 side of R5). A revoked or ended session's connection closes promptly while lost access filters the resource (ADR 0014); the expiry-only case and the closure mechanics are A23 | yes (additional live-enforcement rules) |
| M6 | Markdown mechanics beyond ADR 0011, ADR 0012, and ADR 0015's fixed policy: exact accepted syntax within the restricted subset, disallowed-link display, image-syntax display, code, rendering location, storage form, length limits, and proof tests. The subset is fixed and the renderer library and its exact version are the implementer's (`D2`; ADR 0015) | yes (the remaining rendering mechanics) |

### M1 — Ordering mechanics

ADR 0012 fixes the ordering rule: each channel and each direct-message conversation is a stream, ordered by an
explicit per-stream counter, and a lower value in a stream always committed before a higher one. No order is
claimed across streams. The problem is real: a PostgreSQL sequence or identity value is allocated at insert
time, not commit time, so a lower value can commit after a higher one, and a reader that advances a single
watermark to the highest value it has seen can
skip the late commit permanently. This document assumes no monotonic database sequence equals transaction commit
order, and no implementation may do so.

Serializing the counter is no longer a user question: ADR 0014 makes the mechanism an implementation choice
(`D1`) that must keep a lower value committing before a higher one in the same stream. The rolled-back-counter
treatment follows that mechanism and is documented with it. What remains for the user:

- **Control events.** Whether membership, role, and access changes share a message stream or use a stream of
  their own, and whether any causal order between a control event and a message event is promised (M5).
- **Cross-stream need.** Whether the product needs any order across streams beyond the fixed per-stream rule.

Questions: Should control events be appended to each affected stream, or kept separate, and must a membership
change be observed before a later message event in the same conversation? Is any cross-stream order needed? M1
blocks control-event ordering and any cross-stream order promise; it does not block the fixed per-stream ordering
outcome, and it no longer covers counter serialization or a global append lock, which are `D1`'s.

### M2 — Delivery and resume mechanics

ADR 0012 fixes at-least-once delivery, client deduplication by the stable event identifier, and HTTP resync
when a client cannot resume; ADR 0001 fixes durability. The open choices, with the fixed outcome recorded where
it bears on them:

- **Guarantee — fixed.** At-least-once is confirmed; a client may receive an event twice and deduplicates it by
  the stable event identifier (ADR 0012). Exactly-once is not promised and needs no durable per-client
  acknowledgement in the first release.
- **Cursor durability.** Is the cursor held only by the client, stored per connection, or stored per account?
  Multi-tab use, a page reload, and a second device all interact with this. A client-held cursor needs no
  server state and survives a backend restart; a server-held cursor needs its own retention and consistency
  rules.
- **Replay/live handoff.** A client that replays and then subscribes can see duplicates or a gap at the
  boundary. The order of subscribe and replay, and the meaning of "from now", must be defined.
- **Backlog and slow consumers.** What queue bound applies, and on overflow does the server disconnect,
  drop with a stale cursor, or block the dispatcher? A blocked dispatcher would stall every connection, so it
  is unlikely, but it must be chosen rather than assumed.
- **Resync trigger.** How old, unknown, or large a cursor must be before the server refuses replay and tells
  the client to fetch history over HTTP? Is `ReplayUnavailable` the right identifier? The resync itself is
  fixed (ADR 0012); its trigger is not.
- **Write transport.** This document proposes HTTP for sends, edits, and deletes, and WebSockets for
  server-to-client events (P13). Is a WebSocket send path required? If it is, its authorization, refusal, and
  idempotency are additional decisions, not a free consequence of delivery.

Questions: Must a reconnect be gap-free, or is resync acceptable? How is the replay/live handoff ordered? Is the
cursor per stream, per connection, or per account? What happens to a slow client? What is the maximum backlog?
When exactly does the server refuse replay and require resync? What does the client do when it receives an
unknown `event_type` or a higher `event_version`? M2 blocks cursor durability, the handoff, the resync
threshold, the client protocol, and T19; the at-least-once guarantee and deduplication by the stable event
identifier are fixed by ADR 0012.

### M3 — Event-log retention

The event log is a delivery mechanism, not the message archive (P10), but its retention still has to be
chosen. Alternatives:

- **Time-based.** Keep events for a fixed period and purge older rows on a schedule. It is easy to explain and
  test with an injected clock, but a fixed period may be longer than a low-traffic instance needs and a busy
  one may lose replay coverage early.
- **Size-based.** Keep the newest N bytes or rows. It bounds storage but makes the replay window depend on
  traffic and is harder to reason about for an operator.
- **Hybrid.** A time floor with a size ceiling, purging whichever bound is reached first. It bounds both, at
  the cost of two settings.
- **Indefinite.** Never purge in the first release. It preserves replay and simplifies the no-loss property, but
  it grows without bound and keeps message metadata forever. Under ADR 0012 event rows carry no body, so an
  indefinite log retains metadata, not content.

Questions: What is the retention value or default, and is it operator-configurable? Is retention per event
type — for example, deletion tombstones longer than message events? Does purging the event log require a
corresponding cursor invalidation? Are event-log rows included in backups, and if so do they follow the
90-day backup default or their own period? Does an operator need an audit record of a purge? How does the
chosen retention reconcile with ADR 0001's no-loss property? M3 blocks P10, replay, and T20.

### M4 — Event-versus-deletion and the ledger's contents

The confirmed requirements are that deletion removes current content and all previous versions from the active
store, that deleted content may remain only in Concord-controlled backups with a 90-day default, and that
restored data must reapply deletions before exposure (ADR 0002). ADR 0010 fixes the shape of the ledger: it is
the one approved durable store outside the database being restored, it is protected from the restore, it must
survive at least as long as any backup that could contain content deleted after that backup was taken, and a
restore fails closed until it is reapplied. ADR 0014 fixes that its protection does not depend on the database or
backup system being restored and that the operator's procedure can establish, before exposure, that the ledger is
intact and covers the needed period and that the reapply completed. ADR 0015 fixes the further pre-exposure steps:
expired edit-history retention is enforced, every session and outstanding invitation in the restored data is
invalidated, and every account must sign in again, while a password changed after the backup may be reverted to
its earlier hash, and safe handling of that credential rollback remains unresolved. The fixed outcomes are recorded
first; the rest remain open:

- **Event payload — fixed.** Event rows carry identifiers and metadata, never a message body (ADR 0012). The
  consequence stands: deleting a message does not have to rewrite immutable event rows, and a replay cannot
  serve the body, so a client fetches it from the active store. Inline bodies are not an available option.
- **Tombstone and ledger contents.** Does a deletion leave a content-free tombstone in the active store? What
  exactly does the ledger record, where is it stored, is it a separate record or a protected copy exported from
  a database-resident one, and how is its retention enforced? ADR 0010 fixes that the information a restore
  needs survives independently of the database, and ADR 0014 fixes that its protection is independent too; they
  choose neither the storage technology nor the contents.
- **Restore procedure and verification.** ADR 0010 fixes that a restore fails closed until the ledger is
  reapplied to the restored data, and ADR 0014 requires checkable evidence that the ledger is intact and that the
  reapply completed. ADR 0015 fixes that, before exposure, expired edit-history retention is enforced and every
  session and outstanding invitation is invalidated so every account must sign in again, with the credential
  rollback left unresolved. Still open: whether the restore is done into quarantine, the order of reapply against
  concurrent new writes, how a deletion and a later re-creation or a race with an edit are resolved, the
  verification mechanism and the evidence it produces — a digest chain, per-record sequence numbers, signed
  checkpoints, a reapply receipt, or another scheme — how retention is computed at restore time, how session and
  invitation invalidation are implemented and evidenced, who authorizes a restore, and whether it is audited.
- **Event-log deletion and backups.** Are event-log rows containing metadata purged on message deletion, kept
  until ordinary retention, or scrubbed from backups? The rows themselves carry no body (ADR 0012), so the body
  cannot be recovered from them, but the retention and backup treatment remains open. The confirmed "active
  store" wording does not by itself settle the event log, and ADR 0010's exception covers the ledger, not
  event-log archives.
- **Replicas, caches, and races.** `01-product-domain.md` Q16 leaves replicas, client caches, purge timing, and
  races open. This document does not close them. Already-delivered events in a client cache are not retracted
  by a guarantee here.

Questions: Is a content-free tombstone acceptable, and for how long? What are the ledger's contents, storage
choice, and retention enforcement? What is the order of reapply against concurrent writes, and what is the race
policy between edit and delete? Which verification mechanism and evidence prove the ledger and the reapply before
exposure, how is expired edit-history retention computed at restore time, how are session and invitation
invalidation implemented and evidenced, who may authorize a restore, and is it audited? Are event-log rows and
event-log backups purged, kept, or scrubbed? What happens to a password changed after the backup, which the
restore may revert? M4 blocks the reapply procedure, the verification mechanism, the tombstone form, the
retention and invalidation implementation, the event-log retention treatment, and T21; the body-free event row is
fixed by ADR 0012, so T12 is writable against it, and the ledger's external protected store, its independent
protection, the required verifiability, the fail-closed exposure gate, and the pre-exposure retention and
invalidation steps are fixed by ADR 0010, ADR 0014, and ADR 0015. No implementation may claim the deletion or
restore property is fully satisfied until the remaining M4 items are answered.

### M5 — Live authorization beyond the delivery check

`03-roles-and-permissions.md` R5 owns the policy; this question records the delivery side that remains after
ADR 0010. The delivery-time decision is fixed: every delivered event is authorized against current state
immediately before delivery; a lost access stops that resource's delivery; the connection stays open; unrelated
direct messages continue; a subscription check is not sufficient. ADR 0014 adds the session side: a revoked or
ended session closes its connections promptly and that is a session event, not an authorization change, so it
does not filter one resource or spare another. Neither the revocation closure nor the resource filtering is open
here; the expiry-only session case and the closure mechanics are A23's. What remains open:

- **Additional checkpoints.** Whether authorization is also checked at the handshake, at subscription, on every
  send, or at a combination, and how those checks differ from the confirmed delivery check.
- **Timing and any bound beyond the delivery check.** ADR 0010 fixes the per-event check and does not provide a
  propagation interval. ADR 0012 adds a separate safety net: an open connection's session is revalidated at
  least every 30 seconds, and ADR 0014 keeps it as the net for a revocation the closure path misses. That
  revalidation is not a bound on authorization changes. Whether any other bound applies is open.
- **Send versus receive and refusal reporting.** Whether a send refused by a lost permission is reported
  differently, and how an authorization failure on a WebSocket message is reported; area 5 owns transport.
- **Retraction.** Are already-delivered events retracted, or does the client keep what it has? ADR 0010 does
  not retract them; retraction interacts with deletion and client caches (M4).
- **Reconnect.** Does a reconnect re-evaluate authorization at the handshake and subscription? What is the
  client told when it no longer qualifies?
- **Invalidation.** Whether any push-based invalidation or cache-eviction step exists beyond the delivery
  check. ADR 0010 does not require one, and this document must not describe one as approved.
- **DM continuity.** Fixed, not open: a server-scoped change does not stop direct-message delivery, and a lost
  server resource does not close the connection (ADR 0010).

Questions: What additional checkpoints, if any? What bound, if any, applies beyond the per-event delivery
check? How is a refusal reported, given area 5's transport ownership? Are already-delivered events retracted?
Does a reconnect re-evaluate, and what is the client told? M5 blocks T24 and any additional live-authorization
rule beyond T14's confirmed outcome and the ADR 0014 session closure; it does not answer R5, and the expiry-only
session case stays A23's.

### M6 — Markdown mechanics beyond the confirmed rendering policy

ADR 0011, ADR 0012, and ADR 0015 fix the rendering policy, and it is not open here: the subset is ordinary
formatting (emphasis and strong text), lists, blockquotes, inline and fenced code, and links; raw HTML is escaped
and displayed as text, never interpreted as markup and not rejected outright; only `http`, `https`, and `mailto`
links become navigable, and a disallowed link is inert; no remote image is loaded; and the renderer is a
maintained sanitizer or an allowlist renderer, for every message body including direct messages and previous
versions, wherever rendering happens. What remains open:

- **Exact syntax within the subset.** Which spellings and constructs inside the fixed subset — ordinary
  formatting, lists, blockquotes, inline and fenced code, and links — are accepted. A subset narrower than
  CommonMark is acceptable and may surprise users who expect fuller Markdown.
- **Disallowed-link display.** How a link whose scheme is not approved is shown — as plain text, a visible
  warning, or another non-navigable form. It never becomes a navigable link.
- **Image-syntax display.** Whether Markdown image syntax renders as its alt text, a plain link, or nothing. No
  remote image is fetched either way (ADR 0012).
- **Code highlighting.** Whether code is highlighted, and by what component.
- **Renderer library and version.** This is the delegated choice `D2`: the implementer picks the maintained
  sanitizer or allowlist renderer and its exact version, satisfying the policy above and the adoption of its
  security fixes, and records it under "Additional dependencies" with a pin when the project has manifests. No
  user answer is pending for the library itself; the constraint is not delegated (ADR 0015).
- **Rendering location.** Whether the server, the client, or both render. The policy must hold wherever
  rendering happens, so a client-only renderer is not a way to avoid it.
- **Stored form.** P14 proposes storing source text and never storing rendered HTML; ADR 0012 records source
  text only as the candidate stored form and does not adopt the proposal. Whether the user approves it is open
  (`01-product-domain.md` Q14).
- **Length limits and proof tests.** Any body-length limit and the tests that prove the subset and the
  sanitization or allowlist policy are enforced.

The policy alternatives are settled, not merely narrowed: raw-HTML passthrough, an open or broader scheme list,
and remote images are excluded (ADR 0011; ADR 0012; ADR 0015) and are not available to a renderer choice.

Questions: Which spellings and constructs within the fixed subset are accepted? How is a disallowed link
displayed? How is image syntax rendered? Is code highlighted, and by what? Does rendering happen on the server,
the client, or both? Is source text stored unrendered (P14)? What length limits and tests prove the policy? M6
blocks the exact accepted syntax, the display choices, the rendering location, the stored form, the length
limits, and the proof tests; the subset is fixed by ADR 0015, and the renderer library and its version are
`D2`'s, not M6's. The fixed outcomes — the restricted subset, escaped raw HTML, the `http`/`https`/`mailto`
allowlist with inert disallowed links, and no remote image — are writable now, so T23, T30, and T31 are
determinable for those outcomes while the display and location mechanics remain M6's.

## Dev plan

Stages are provisional. ADR 0012 fixes the per-stream ordering rule, at-least-once delivery with deduplication,
HTTP resync, the body-free event row, the session-cookie handshake with 30-second revalidation, separate
instance-administrator authority, the private-channel creator rule, and restricted Markdown. ADR 0014 adds the
prompt closure of a revoked or ended session's connection beside resource filtering, durable audit records, the
ledger's independent protection with a verifiable reapply, and the delegated counter serialization (`D1`); it also
requires the closure path, the close code, and the client's way of telling an intentional closure apart to be
specified with this area before real-time delivery is implemented. ADR 0015 fixes the audit record written with
its action and the action failing when the record cannot be written, the restore's pre-exposure retention and
invalidation steps, the restricted Markdown subset, and the pinned renderer choice. M1 gates control-event
ordering and any cross-stream order; M2 gates resume, the replay/live handoff, and slow-consumer policy; M3 gates
retention and the replay window; M4 gates deletion consistency and restore; M5 gates live enforcement with area 3;
M6 gates the remaining Markdown mechanics. The confirmed audit obligation for administrator reads and deletions is
gated by the audit record's atomic mechanism, storage, retention, readers, and field set (`03` R6; area 6), not by
whether records are durable or coupled to their action, which ADR 0014 and ADR 0015 fix. Implementation starts
only when the user asks for it separately, and this document cannot become `active` until every open question
above is answered.

1. **Message and event model.** Channel and conversation content containers, message and version records, the
   event envelope, the message lifecycle event names, and the atomic write path: state and event in one
   transaction, no event for a refusal, nothing published before commit, and a forced failure rolling both
   back. Content rules beyond the confirmed text body remain Q14's.
2. **Stream order and commit semantics.** The confirmed per-stream counter (ADR 0012): one stream per channel
   and per conversation, a lower counter committing before a higher one, an explicit counter rather than an
   ordinary database sequence, no cross-stream order claim, and the concurrent-commit tests. The serialization
   mechanism and the rolled-back-counter treatment are chosen and recorded under `D1`; control-event ordering
   comes from M1.
3. **Dispatcher and live fan-out.** The in-process dispatcher, the post-commit wake-up and safety-net read,
   per-stream read order, bounded per-connection queues, the confirmed delivery-time authorization from
   ADR 0010 with an optional subscription check that is not the only gate, and the confirmed at-least-once
   delivery with deduplication by the stable event identifier (ADR 0012). Cursor durability, the replay/live
   handoff, and overflow behaviour come from M2; the additional live-change checkpoints, timing, and reporting
   come from M5.
4. **Replay, cursors, and resync.** The `(stream, sequence)` cursor, retained-event replay, the confirmed HTTP
   resync when a client cannot resume (ADR 0012), and the refusal when a cursor is outside retention. Cursor
   durability, the replay/live handoff, the resync trigger, and the backlog threshold come from M2 and M3.
5. **Retention and the active-store boundary.** Previous-version retention with the 90-day default (Q16's key
   and boundary), event-log retention and purge (M3), the rule that a log purge does not delete messages, and
   the reconciliation of retention with ADR 0001's no-loss property.
6. **Deletion and restore.** Deletion removing current content and all versions from the active store, the
   content-free deletion event (ADR 0012), the tombstone M4 settles, and the ADR 0010 restore gate:
   the deletion ledger is a protected store outside the database being restored, independently protected from
   that database and its backups, it must outlive any backup that could contain deleted content, and a
   quarantine-and-reapply restore fails closed until the ledger is reapplied and the reapply is verified by
   checkable evidence (ADR 0010; ADR 0014). Before exposure the restore also enforces expired edit-history
   retention, invalidates every session and every outstanding invitation in the restored data, and requires
   every account to sign in again (ADR 0015); a password changed after the backup may be reverted and its safe
   handling remains unresolved. A server administrator's deletion of another member's server message writes the
   confirmed ADR 0011 audit record with the actor, message, action, and time and no body, written with the action
   and failing it if the record cannot be written (ADR 0015); its atomic mechanism, storage, and retention are
   `03` R6's. The ledger's contents, storage, and verification mechanism remain M4, as do how retention is
   computed and how invalidation is implemented and evidenced; this stage cannot be completed as a deletion
   guarantee until they are answered.
7. **Live authorization enforcement with area 3.** The confirmed delivery-time check and resource filtering
   from ADR 0010: a lost access stops that resource's delivery, the connection stays open, and unrelated
   direct messages continue, and it never closes the socket. The ADR 0014 session rule: a revoked or ended
   session's connection is closed promptly, without waiting for the next revalidation, a delivery, or a client
   message. The separate session revalidation at least every 30 seconds (ADR 0012) stays as the safety net, with
   A23's expiry-only case, close code, and propagation choice. Additional checkpoints, timing, invalidation,
   reconnect, reporting, and retraction come from R5 and M5. The authorization decisions themselves remain area
   3's.
8. **Markdown and rendering.** The confirmed policy — the restricted subset of ordinary formatting, lists,
   blockquotes, inline and fenced code, and links, raw HTML escaped and displayed as text, only `http`, `https`,
   and `mailto` links navigable with disallowed links inert, no remote image loaded, and a maintained sanitizer
   or allowlist renderer for every rendered body, including direct messages and previous versions (ADR 0015) —
   plus the exact accepted syntax, disallowed-link and image-syntax display, code highlighting, length limits,
   rendering location, and stored form M6 settles; the renderer library and its exact version are chosen and
   recorded under `D2`. Source-text storage is P14's proposal and is not adopted by ADR 0012; no parser or
   sanitizer is selected here.
9. **Administrator audit records and the direct-message access notice.** A durable record for each
   instance-administrator direct-message read, each administrator previous-version view, and each
   server-administrator deletion of another member's server message, naming the actor, the affected conversation
   or message, the action, and the time and copying no content (ADR 0011; ADR 0014), written as part of the
   action so the action fails if the record cannot be written (ADR 0015); and the notice telling users that
   instance administrators can access direct messages. The coupling's atomic mechanism, storage, retention,
   readers, the full field set, and refused attempts remain `03` R6's and area 6's; the notice's placement and
   wording are `03` R6's. This stage cannot be completed before they are answered.
10. **Integration and acceptance.** The session-cookie handshake with no ticket and the origin checks from
    area 2 (A22), the session-closure flow F10 with A23's expiry-only, close-code, and propagation choices, the
    30-second session revalidation as the safety net, the private-channel creator rule, separate
    instance-administrator authority, the full end-to-end flows, and the determinable tests above. Open-gated
    tests stay marked blocked until their question is answered. This is the final acceptance pass for the
    stages the user authorizes; it does not itself authorize implementation.
