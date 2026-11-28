---
status: proposed
description: Specifies first-release messaging and real-time delivery for channels and 1:1 direct messages, including the transactional event log, ordering, replay, retention, deletion boundaries, the prompt closure of a revoked session's connection beside resource-level filtering, durable audited administrator read and deletion paths, the independently protected and verifiable deletion ledger, safe Markdown rendering, and the authorization interface with roles and permissions, while recording what remains open and what is delegated to the implementer.
---

# 04 Messaging and real-time delivery

## Purpose

Area 4 of the planned specification set. It defines how a message is written, stored, edited, and deleted in a
server channel or a 1:1 direct-message conversation; how a committed change becomes a real-time event; how events
are ordered, delivered, replayed, and retained; where delivery meets the authorization decisions of
`03-roles-and-permissions.md`; and how bodies are rendered. Decisions are cited by their ADR 0016 IDs and not
restated. It builds on `01-product-domain.md`, `02-authentication-and-sessions.md`, and
`03-roles-and-permissions.md`. It authorizes no implementation (DOC-1); the open questions below block
implementation of the parts they name, and a delegated choice needs no user answer but must still be made and
recorded.

Marking: **Confirmed** cites an ADR 0016 ID or another spec. **Proposed** (`P<n>`) is this document's design, not
approved policy. **Open** (`M<n>`) is listed under "Open questions"; `Q<n>`, `A<n>`, and `R<n>` are open questions
in `01`, `02`, and `03`. **Delegated** (`D<n>`) is an implementer choice under DOC-2.

## Scope

In scope: the message lifecycle for non-private channels, private channels, and 1:1 conversations; production,
ordering, delivery, replay, and retention of real-time events; the boundary between the event log and the active
store; the effect of deletion on content, history, event records, and backups; where delivery meets authorization;
and the Markdown boundary as it affects transport and rendering.

Out of scope here (see "Out of scope" for the full list): sessions, cookies, CSRF, and origin configuration
(area 2); the role catalogue and who may act (area 3); HTTP paths, status codes, payloads, WebSocket frames, and
generated types (area 5); configuration keys, topology, and backup tooling (area 6); extension points (area 7);
federation (area 8).

## Terms

| Term | Meaning |
| --- | --- |
| **Server message** | A message posted in a server channel, private or non-private. |
| **Direct message** | A message posted in a 1:1 direct-message conversation on one instance. |
| **Active store** | The PostgreSQL tables serving current message content, previous versions within retention, channel and conversation membership, and deletion metadata. It is the data service users read. |
| **Event** | An immutable record written in the same PostgreSQL transaction as the state change it describes (RT-1). |
| **Event log** | The ordered collection of events in PostgreSQL. Internal to one deployment; not the federation transport (ARCH-7). |
| **Stream** | The unit within which events are ordered: one channel or one conversation (RT-2). Membership, role, and channel-access changes are control events, not message-stream events (M1, M5). |
| **Stream sequence** | The explicit per-stream counter of RT-2. Values are not global, and a global database sequence value is not a commit order. |
| **Commit order** | The order in which transactions become visible as committed to other sessions; not insert, sequence-value, call, or timestamp order. |
| **Dispatcher** | The component in the single backend process that reads committed events and fans them out to authorized WebSocket connections. |
| **Cursor** | A client-held position in one stream: a stream identifier and a stream sequence, meaningful only while the events it names are retained. |
| **Replay** | Sending retained events after a cursor again, in stream order. |
| **Resync** | Discarding a cursor and fetching current state and history over HTTP (RT-3). |
| **Previous version** | The content a message held before an edit (MSG-1 to MSG-3). |
| **Deletion ledger** | The durable record outside the restored database that lets a restore identify messages deleted after a backup (MSG-7, MSG-8). Its contents, storage, verification mechanism, and reapply procedure are M4. |
| **Delegated choice** | An implementer decision under DOC-2. This area has two: `D1` and `D2`. |
| **Backup** | A Concord-controlled copy of data; the only approved place deleted content may remain (MSG-5). |

## Confirmed requirements

Governing decisions in ADR 0016. This document applies them and does not restate them.

### Transport, process, and source of truth

- ARCH-2 single backend process, no broker; ARCH-3 PostgreSQL holds durable state except the ledger; ARCH-4 HTTP
  plus WebSockets; ARCH-5 one instance; ARCH-6 first-release scope; ARCH-7 event log not federation transport;
  ID-1 instance-qualified identifiers.

### Messages, history, deletion, and rendering

- MSG-1 edit window and previous versions (API error `EditWindowExpired`, `01-product-domain.md`); MSG-2
  previous-version visibility and audit; MSG-3 version retention; MSG-4 deletion from active store; MSG-5 backup
  exception; MSG-6 administrator deletion audited; MSG-7 deletion ledger; MSG-8 pre-exposure restore steps; MSG-9
  credential rollback unresolved; MSG-10 rendering policy.

### Channels, direct messages, and authorization

- SRV-4 to SRV-9 channel visibility, private channels, creator rule, grants, membership retention; ADM-4
  administrator powers; ADM-6 membership-conditioned instance-administrator status; ADM-13 status loss filters
  events; DM-1 open 1:1 conversations; DM-2 audited administrator DM view and disclosure.

### Real-time events and delivery

- RT-1 transactional event; RT-2 per-stream counter, no cross-stream order; RT-3 at-least-once, dedup, HTTP
  resync; RT-4 body-free events; RT-5 delivery-time authorization; RT-6 lost access filters the resource; RT-7
  unauthorized send writes nothing.

### WebSocket authentication and sessions

- WS-1 handshake-time authentication; WS-2 session cookie, no ticket; WS-3 to WS-7 origin rules; WS-8 30-second
  revalidation and immediate closure on revocation; WS-9 session versus authorization events; AUTH-2 revoked
  session authenticates nothing; AUTH-5 no credential in URLs; AUTH-11 and AUTH-12 sources of session revocation.

### Audit, contract, and process

- AUD-1 to AUD-4 audited actions, content-free fields, durability, written with the action; API-2 additive
  `/api/v1`; API-3 opaque cursors, per-stream resume position; EXT-3 extensions cannot bypass rendering or
  authorization; DOC-1; DOC-2 delegation.

### First-release exclusions

- File uploads, voice, and video are excluded (ARCH-6). This document defines no threads, reactions, mentions,
  presence, typing indicators, read receipts, or search; whether threads, reactions, or mentions exist is `01` Q14.

## What is fixed, proposed, open, and delegated

| Area | Confirmed | Proposed here | Open or delegated |
| --- | --- | --- | --- |
| Message write | RT-1, RT-4, RT-7 | One write path with the envelope of P2 and P4 | Content rules (Q14); wire fields (area 5) |
| Ordering | RT-2 | Dispatcher reads each stream in counter order, no global watermark (P5–P7) | M1 control events and cross-stream need; `D1` serialization |
| Delivery | RT-3, RT-5 | In-process dispatcher, bounded per-connection queue (P7, P8) | M2 cursor durability, handoff, slow consumers |
| Replay | RT-3, API-3 | `(stream, sequence)` cursor and retained-event replay (P9) | M2, M3 |
| Retention | MSG-3, MSG-5 | Event log is not the archive (P10) | M3; `01` Q16 |
| Deletion and restore | MSG-4 to MSG-9, RT-4 | Content-free deletion event (P11) | M4 |
| Authorization | RT-5, RT-6, RT-7, WS-9 | Subscription filtering may exist but is never the only gate | M5; `03` R5 |
| WebSocket session | WS-1 to WS-8 | HTTP writes, WebSocket server-to-client events (P13) | `02` A22 (origin settings), A23 (expiry-only case, closure propagation, close code, keepalive) |
| Revoked or ended session | WS-8, WS-9 | None | `02` A23 |
| Administrator content access | MSG-2, MSG-6, DM-2, AUD-1 to AUD-4 | None | `03` R6 (atomic mechanism, storage, retention, readers, field set, refused attempts) |
| Private channel access | SRV-5 to SRV-8 | None | Creator status-loss transition and grant edges (`01` Q10; `03` R4) |
| Markdown | MSG-10 | Store source text, never rendered HTML (P14) | M6; `D2` renderer |

No implementation may present an open part as settled — in particular the deletion and restore property before M4
is answered, the audit trail as complete before `03` R6 is, or any sanitizer as correct beyond its tests.

### Delegated engineering choices

Each choice is the implementer's under DOC-2, must satisfy its constraint, and is recorded with the
implementation's pinned dependencies. No M question below may be reclassified as delegated.

| # | Choice | Constraint it must satisfy | Record |
| --- | --- | --- | --- |
| D1 | How the per-stream counter is serialized against concurrent appends — a lock on the stream's control row, a counter row, a single global append lock, or another scheme — and how a rolled-back counter is treated | A lower counter value always committed before a higher one in the same stream; no order claimed across streams | RT-2; DOC-2 |
| D2 | The maintained sanitizer or allowlist renderer and its exact version | Every MSG-10 property, including receiving security updates | MSG-10; DOC-2 |

## Model

### Streams and content containers

- **P1 — A channel and a direct-message conversation are the content containers and the ordering streams
  (confirmed, RT-2).** A message belongs to exactly one channel or one conversation. A conversation is 1:1; group
  conversations are not in the first release.
- **P1 — Conversation reuse is `01` Q12.** The event model supports either answer because it orders per
  conversation record, not per account pair.
- **P1 — The event log is not the message archive.** Current messages, previous versions, and their retention
  live in the active store. Purging the log must not delete messages, and deleting a message must not be assumed
  to purge the log (M3, M4).
- **P1 — Authorization changes are control events, not message-stream events.** A membership, role, or
  private-channel access change is not inserted into every affected message stream. Its delivery and any causal
  relationship to message events are M1 and M5; no order is claimed between a control event and a message event.

### Event envelope (proposed)

**P2 — Each event carries these logical fields.** Physical names and tables are the implementer's; this is the
information the semantics require.

| Field | Purpose |
| --- | --- |
| `event_id` | Globally unique stable identifier for client deduplication (RT-3). Not an ordering value. |
| `instance_id` | The deployment the event belongs to (ID-1). |
| `stream_kind` | `channel` or `conversation` for message events; a control kind for access changes (P1). |
| `stream_id` | The channel or conversation identifier. A control stream identifier is M1's and M5's. |
| `stream_sequence` | The RT-2 counter; serialized under `D1`. Whether a control event has one is M1. |
| `event_type` | Logical name, for example `message.created`, `message.edited`, `message.deleted`. |
| `event_version` | Payload schema version, so a later client can reject or adapt to an unknown shape. |
| `occurred_at` | Server time of the change, for display and diagnosis. Not an ordering value; may tie. |
| `actor_account_id` | The account whose action produced the event, when there is one. |
| `subject` | Identifiers the event concerns: message, channel, conversation, server, or target account. |
| `payload` | Event-specific metadata. No message body (RT-4), password, session credential, or session digest. |

**P2 — Event rows are immutable after commit.** A correction is a new event. Deleting an event row is a retention
action (M3) or part of the deletion problem (M4), never a way to edit history.

### Event catalogue (proposed)

**P3 — Message lifecycle events.** At least `message.created` (accepted in a channel or conversation),
`message.edited` (current content changed, previous version retained), and `message.deleted` (current content and
versions removed from the active store).

**P3 — Message events carry identifiers and metadata only (confirmed, RT-4).** Minimum payload:

| Event | Required identifiers and metadata |
| --- | --- |
| `message.created` | message identifier, channel or conversation identifier, author, creation time, stream sequence |
| `message.edited` | message identifier, editor, edit time, stream sequence |
| `message.deleted` | message identifier, actor, deletion time, stream sequence |

Exact wire field names belong to area 5.

**P3 — Access-control and list events.** Membership, role, private-channel grant, server-recovery,
channel-creation, and conversation-creation changes need a control event if clients are to react live. Names,
payload, and delivery are M5's and area 3's; stream placement and order are M1's.

**P3 — Event names are logical.** Wire names, JSON shapes, and generated types belong to area 5. An unknown
`event_type` or higher `event_version` must be ignorable by a client without losing the rest of the stream; the
exact client rule is M2g.

### Atomic write rule

**P4 — A state change and its event commit or roll back together.** The message, its version rows, and the event
row are written in one transaction. Any failure rolls back all of it: no message without its event, no event
without its message, and no event for a refused action. A refusal returns an error and changes no state (`03`, "A
denied action changes no state").

**P4 — Nothing is published before commit (RT-1).** The dispatcher reads only rows a separate connection sees as
committed, never uncommitted rows or an in-memory copy of the change.

**P4 — A committed event is not lost by a crash (RT-1).** The event is in PostgreSQL before the client sees
success; a crash between commit and delivery leaves it in the log for the dispatcher or a client resync. Whether a
particular connected client receives it without reconnecting or replaying is M2.

### Commit order and per-stream sequence

**A database sequence, identity column, or insert-time timestamp does not establish commit order (RT-2).** A
transaction can allocate a lower value and commit after one that allocated a higher value; a reader advancing a
single watermark to the highest value seen can skip the late commit permanently. No component may treat "the
highest global sequence I have seen" as "everything up to here is committed."

**P5 — Serialized counter assignment (rule RT-2; mechanism `D1`).** Illustrative candidate, not adopted: a lock
on the stream's control row held until commit or rollback, the next counter assigned only after acquiring it, and
multi-stream transactions acquiring locks in a deterministic order (for example ascending stable identifier) to
avoid deadlock. A counter row, a single global append lock, or another scheme is equally available if it meets
the constraint.

**P5 — The consequence.** If event A has a lower counter than event B in one stream, A committed before B, so a
reader can read each stream in counter order and use the highest committed counter as a safe position. A counter
consumed by a rolled-back transaction leaves a hole unless the allocator restores it (a database sequence does
not; a stream-row counter can); whether it is restored or a reader may skip it is part of `D1`.

**P5 — The message row carries its creation stream sequence**, so history uses the same order as delivery. An
edit or delete event takes a later sequence and does not reorder the message (RT-2).

**P6 — No global order is claimed (confirmed, RT-2).** Whether the product needs any cross-stream order is M1b.

**P6 — A single global append lock is a serialization choice, not a global order claim.** It satisfies RT-2, is
allowed under `D1` if acceptable at this scale, and must never be cited as a commit watermark.

**P6 — `occurred_at` and `event_id` are not substitutes for order.** They are for display, diagnosis, and
deduplication.

### Dispatcher and fan-out (proposed)

**P7 — One dispatcher reads committed events and fans them out.** It runs in the single backend process, reads
each stream in order up to the highest committed sequence it can see, and sends each event to authorized
connections. Its read position is in memory only; on restart it rebuilds or clients resync, because PostgreSQL is
the source of truth.

**P7 — Wake-up and safety net.** After commit the writing path may signal the dispatcher in-process; a periodic
read of the log covers a missed signal, crash, or restart. No broker, shared cache, or Dragonfly is used (ARCH-2).

**P7 — Fan-out is per connection and bounded.** Each connection has a queue; a slow connection must not grow
memory without bound. The overflow policy is M2c and the bound is M2d. The dispatcher logs lag and queue depth.

**P8 — Delivery is at-least-once (confirmed, RT-3).** Duplicates may follow a restart, replay, or reconnect;
clients deduplicate by `event_id`. Exactly-once is not promised.

**P8 — A failed delivery attempt is retried or the connection is resynced.** The dispatcher never silently
discards an event for an authorized connection (RT-3). Retry bounds and what the client is told are M2.

### Cursors, replay, and resync

**P9 — A cursor is `(stream_id, stream_sequence)`.** A client that has seen through `s` asks for events after `s`
and receives retained events in order. A cursor is not an event identifier and implies no global position.

**P9 — Replay is best effort within retention.** If the position is older than the retained log, or the stream no
longer exists, the server refuses replay with the proposed domain error `ReplayUnavailable` and the client
resyncs. The server may also choose resync when the backlog is too large (M2e).

**P9 — Resync is over HTTP, not the event log (confirmed, RT-3).** The client fetches current messages and state
through the normal read path, then subscribes from the current end. Endpoints are area 5's.

**P9 — Duplicates at the replay/live boundary are expected** and harmless under P8. The handoff order is M2b.

### Retention and the active store

**P10 — Message history and event-log retention are separate.** Messages persist until deleted (SRV-9); previous
versions follow MSG-3; event-log retention is M3. Purging the log does not purge messages; old content comes over
HTTP, not replay.

**P10 — Retention must not defeat the no-loss property.** A purge that removes an event before the delivery path
can observe it would break RT-1 and RT-3. M3 must choose retention long enough for the approved delivery and
replay behaviour; this document does not assume an unbounded log.

**P10 — Backups are not the event log.** Database backups include event-log rows (RT-8); whether those rows
follow the backup period is M3c and area 6. A backup is never a replay source for clients.

### Deletion and restore boundary

**P11 — Deletion removes content from the active store and emits a content-free event.** Current content and all
version rows are removed (MSG-4); `message.deleted` carries the message identifier, stream, actor, and time
(RT-4). Whether a minimal tombstone remains to make repeated deletion and replay deterministic is M4a.

**P11 — Message bodies are never written into the event log (confirmed, RT-4).** Clients obtain bodies from the
active store or their own submitted value, so deletion never rewrites immutable rows and replay is never a content
archive.

**P11 — The deletion and restore obligation is limited to what is approved.** This document does not guarantee
that event-log backups, replicas, or client caches hold no deleted content. It applies MSG-7 and MSG-8; the
tombstone, event-log treatment, reapply order, verification, restore authority, and audit are M4. A replayed
`message.created` never resurrects a deleted body; the active store's deletion state governs (RT-4).

### Authorization boundary

**Delivery-time authorization (confirmed, RT-5; formerly P12a).** The dispatcher authorizes each event against
current state immediately before sending it, using `03`'s decision. A subscription check may exist but is never
the only gate. Lost access stops that resource's events while the connection and every unaffected stream,
including unrelated direct messages, continue (RT-6). Anything beyond that is M5.

**P12b — Send authorization happens before any write or event (confirmed, RT-7).** A sender who cannot see the
channel or does not participate in the conversation is refused and nothing is written. The refusal identifier is
`03` R6's and area 5's.

**Lost access filters the affected resource (confirmed, RT-6, ADM-13; formerly P12c).** Role change, membership
removal, administrator-status loss, or private-channel revocation (the creator case only where SRV-7 lets the
revoke power apply) stops that resource's delivery. The connection stays open, a server-scoped change never stops
DM delivery, and delivered content is not retracted. The 30-second revalidation (WS-8) is a session safety net,
not a bound on authorization changes. Any further checkpoint, bound, invalidation, or reporting is M5.

**A revoked or ended session closes its connections (confirmed, WS-8, WS-9).** Every connection authenticated by
the session is closed straight away, not at the next revalidation, delivery, or client message, and every stream
on it ends. This is a session event, not an authorization change: it never filters one resource and spares
another. Open in `02` A23: the expiry-only case (including receive-only treatment), how the revocation reaches the
live connection, the close code and reason text, how the client tells an intentional closure from a network
failure, keepalive, and whether revalidation re-checks subscriptions. No close code or propagation mechanism is
chosen here.

**P12d — Instance-administrator live access to direct messages is open (M5d; `01` Q6).** The confirmed power is to
view current DM contents (DM-2).

### Write and delivery transport (proposed)

**P13 — Writes use HTTP; WebSockets carry server-to-client events.** Send, edit, and delete are HTTP requests, so
authorization, CSRF, error reporting, and idempotency stay on one path (area 2; area 5). The WebSocket is not a
second write path, so a refused write cannot arrive as a protocol error on an open channel. Endpoints and payloads
are area 5's. A WebSocket write path, if required (M2f), needs its own refusal, idempotency, authorization, and
ordering rules.

### Markdown boundary

**P14 — Store the body as submitted source text, never as rendered HTML.** Rendering happens at read or display
time. Storing rendered HTML would make every sanitization fix a data migration and let a stored payload bypass a
later policy. Approval of this stored form is M6f; rendering location is M6e.

**P14 — The rendering policy is MSG-10; the remaining mechanics are M6.** The renderer is `D2`. Until M6 is
answered, an implementation must not widen MSG-10 — for example by interpreting user-authored HTML, making a
disallowed-scheme target navigable, loading a remote image, or selecting a renderer that receives no security
updates — and must not claim a sanitizer is correct beyond its tests.

## End-to-end flows

Each step names the decision it depends on; a step marked open is not implementable as a guarantee until its
question is answered.

### F1 — Send a channel message and deliver it

1. A signed-in account submits a message for a channel it can see, over HTTP (P13; session per area 2).
2. The server authorizes the send against current visibility (`03`). A refusal changes no state and writes no
   event (RT-7).
3. The server validates the body (M6; size and content policy Q14) and writes the message, its initial version,
   and `message.created` in one transaction (P4), assigning the stream sequence under P5.
4. After commit, the dispatcher reads the event (RT-1) and authorizes each delivery immediately before sending
   (RT-5).
5. The sender receives the HTTP response; a duplicate arriving on its WebSocket is deduplicated by `event_id` (P8).
6. If the process crashes between commit and send, the event remains in PostgreSQL; a restarted dispatcher or a
   client resync recovers it (M2 decides the client-visible recovery).

### F2 — Send a direct message

1. A signed-in account sends to a 1:1 conversation; the server checks participation. A third account cannot take
   part; an instance administrator's confirmed power is to view current contents (DM-2), further powers `01` Q6.
2. Whether the conversation is reused or created is Q12. The stream is the conversation record.
3. Write and event are atomic as in F1; the sequence orders events within the conversation (P5).
4. The event goes to both participants' authorized connections, each delivery authorized immediately before
   sending (RT-5). Server membership changes do not affect this stream (SRV-9).
5. Whether an instance administrator receives the live event is M5d.

### F3 — Edit within the window

1. The author submits an edit strictly before creation plus 24 hours, measured with the injected clock.
2. The server checks authorship and the window. At or after the boundary it returns `EditWindowExpired`, changes
   nothing, writes no event; the UI already hides the control (MSG-1).
3. On success the server replaces the current body, inserts the previous body as a version, and writes
   `message.edited` in one transaction (P4).
4. The dispatcher delivers the metadata-only event (RT-4); the client fetches the new body or holds its own value.
5. A server administrator views previous versions through the history read path (area 5); a non-administrator
   author is refused (MSG-2). The view is audited under AUD-1 to AUD-4; mechanism, storage, retention, readers,
   and field set are `03` R6. Version retention is MSG-3; its key and boundary are Q16.

### F4 — Delete a message

1. The author, or a server administrator deleting another member's server message (MSG-6), requests deletion.
   Other administrator cases are Q13.
2. The server authorizes, removes the current body and all versions from the active store, and writes
   `message.deleted` in the same transaction (P4, RT-4). An administrator deletion of another member's message is
   audited under AUD-1 to AUD-4 (`03` R6 for the open parts).
3. The dispatcher notifies authorized connections; clients remove the message. Neither the read path nor the
   history path returns it.
4. Deleted content may remain in backups until expiry (MSG-5). A restore follows MSG-7 and MSG-8; the ledger's
   contents, storage, and verification, event-log treatment, purge timing, reapply order and races, restore
   authority, and audit are M4.
5. If a delete and an edit race, P5 serializes them within the stream; which wins and what the loser sees is M4e.

### F5 — Reconnect, replay, and resync

1. The client reconnects; the handshake presents the session cookie, authenticates before upgrade, and checks
   the origin (WS-1 to WS-7).
2. The client subscribes to streams it can see and presents its last cursor per stream, if any.
3. Within retention, the server replays events after the cursor in order, then continues live; boundary
   duplicates are deduplicated (P8, P9).
4. If the cursor is too old, unknown, or the backlog too large, the server tells the client to resync over HTTP
   and subscribe from the current end (RT-3). The exact trigger is M2e and M3.
5. Re-authorization uses current state (RT-5). What the client is told when it no longer qualifies is M5c and
   area 5.

### F6 — Backend restart or crash

1. The process stops with committed events in PostgreSQL; the in-memory dispatcher position is lost.
2. On restart the dispatcher reads the committed log again (RT-1). It does not replay the whole log to every
   client; clients reconnect and use F5.
3. Connected clients reconnect and re-authenticate. Whether their cursors remain valid, and any server-held
   per-client position, are M2a.
4. If the dispatcher cannot reach PostgreSQL it retries and reports lag; the client-visible failure is M2 and
   area 5.

### F7 — Membership, role, or private-channel access changes while connected

1. The change commits under area 3's rules and may produce a control event (P3); its stream and order are M1, its
   delivery M5.
2. Future sends are checked against current state (RT-7): a removed member, or a creator revoked where SRV-7
   allows, is refused; a creator who counts as a server administrator cannot be revoked (SRV-7). Direct messages
   are unaffected (SRV-9).
3. Each event is authorized before delivery, so the affected account stops receiving that resource's events; the
   connection stays open and unaffected streams, including unrelated DMs, continue (RT-6, WS-9). No further bound,
   invalidation, reconnect rule, or report is promised (M5), nothing delivered is retracted, and the connection is
   never closed for an authorization change; only a session revocation closes it (F10).
4. Removal deletes no messages. Rejoining needs a new invitation and starts at Member; a grant is cleared on leave
   and rejoin (SRV-8), with removal-plus-rejoin and the exact instant open in `03` R4.

### F8 — Instance administrator views current direct messages

1. An instance administrator reads a conversation's current contents through the normal read path (DM-2).
2. The read creates no live subscription and grants no send authority or previous versions beyond MSG-2. Live
   subscription is M5d and `01` Q6.
3. The read is authorized at instance scope; a session from another instance authenticates nothing (ID-1, AUTH-2).
4. The access is audited under AUD-1 to AUD-4; the open audit parts are `03` R6. Users are told under DM-2; the
   notice's placement, timing, and wording are `03` R6.

### F9 — Restore a backup

1. An operator restores Concord-controlled data. Before restored data is exposed to any user, every MSG-8 step
   completes against it.
2. Deletions are reapplied from the ledger (MSG-7); the procedure establishes, not assumes, that the ledger is
   intact, covers the needed period, and that the reapply completed. Unavailable, incomplete, or unverifiable:
   the restore stops before exposure.
3. Edit-history retention is enforced, every restored session and outstanding invitation is invalidated, and
   every account must sign in again (MSG-8).
4. A password changed after the backup reverts to its earlier hash; handling is unresolved and no mechanism is
   approved (MSG-9; M4i).
5. Open (M4 and area 6): the ledger's storage, contents, and retention enforcement; reapply order against
   concurrent writes; the verification mechanism and evidence; how retention is computed and invalidation
   implemented (M4h); quarantine; restore authority; and whether a restore is audited. No procedure may be
   described as satisfying MSG-8 until those are specified.

### F10 — Session revoked or ended while connected

1. A session is revoked or ends: sign-out, a revocation area 2 defines, the other-session revocation of a
   known-password change (AUTH-11), or an instance administrator ending it (AUTH-12). A session that only reached
   its absolute or idle deadline is the separate expiry case (`02` A23).
2. Every WebSocket authenticated by that session is closed straight away, without waiting for revalidation, a
   delivery, or a client message (WS-8). Delivered content is not retracted (RT-6).
3. The closure ends every stream on the connection (WS-9) — the opposite of F7.
4. It applies whether the connection is sending or receiving. Propagation, close code and reason text, how the
   client tells it from a network failure, and keepalive are A23 and area 5's.
5. The 30-second revalidation remains the safety net for a revocation this path misses (WS-8).

## Errors

Domain-level identifiers. Transport representation, status codes, and payloads belong to area 5.

| Error | Raised when | Status |
| --- | --- | --- |
| `EditWindowExpired` | An edit is attempted at or after creation plus 24 hours | Confirmed (`01`; MSG-1) |
| `NotAMember` | A non-member acts on a server or channel where membership is required | Confirmed (`01`; ADM-6): a member instance administrator counts as a server administrator; a non-member instance administrator is refused |
| `ReplayUnavailable` | A cursor is older than retained events, unknown, or beyond the backlog threshold | Proposed name (M2e) |
| Message modification denial | A non-author, or an unauthorized administrator, attempts an edit or delete | Identifier open (`03` R6; area 5) |
| Channel or private-channel access denial | An account that cannot see a channel reads, sends, or subscribes | Identifier open (`03` R4, R6; area 5) |
| Conversation access denial | A non-participant reads or sends in a conversation | Identifier open (`03` R6; area 5) |
| Event-log write failure | The event cannot be written in the message transaction | The mutation fails as a whole; transport is area 5's |
| Audit write failure | The audit record for an AUD-1 action cannot be written | The action fails and reports it (AUD-4); identifier open (`03` R6; area 5) |
| Delivery backlog overflow | A connection's queue exceeds its bound | Identifier and behaviour open (M2c) |
| Connection closed on session revocation | The session authenticating an open connection is revoked or ends | Not an error identifier: the server closes the connection (WS-8); close code and reporting are `02` A23 and area 5 |
| Markdown or content rejection | The body violates an approved content rule | Identifier open (M6g; Q14). Raw HTML is escaped, not rejected (MSG-10) |

A refused send, edit, or delete changes no state and writes no event; a failed event insert rolls back the state
change. An error must not disclose a message, channel, or conversation the account cannot see; whether denials
disclose existence is `03` R6.

## Configuration

This document names no configuration key; area 6 owns the configuration surface. Confirmed values whose keys,
accepted values, measurement start, and boundary treatment are open:

- Previous-version retention: configurable, 90 days default (MSG-3; `01` Q16).
- Backup retention: 90 days default (MSG-5; `01` Q16; area 6).
- Audit records: required, durable, written with the action (AUD-1 to AUD-4); storage, retention, readers, and
  atomic mechanism open (`03` R6; area 6).
- WebSocket session revalidation: at least every 30 seconds; closure on revocation is immediate (WS-8);
  enforcement and the expiry-only case open (`02` A23).
- Deletion ledger: protected and verifiable (MSG-7, MSG-8); mechanism, evidence, and enforcement open (M4; area 6).
- Approved WebSocket origins: WS-3 to WS-6; keys and values open (`02` A22).

Without defaults here: event-log retention and replay window (M3a), per-connection queue bound and backlog and
resync thresholds (M2d, M2e), and dispatcher poll interval (M2h). An implementation must not hard-code a
different retention, an "unlimited" event log, or a backlog bound in place of an unanswered default.

## Additional dependencies

None. The repository has no dependency manifest, and this document selects no WebSocket framework, dispatcher,
Markdown parser, or sanitizer. `D1` and `D2` are recorded here with an exact version when a library is chosen,
and pinned once manifests exist; the property each must satisfy is not delegated with the tool.

## Dependencies on other documents

| Document | What this document uses | What stays there |
| --- | --- | --- |
| ADR 0016 | The decisions listed under "Confirmed requirements" | Rationale lives in the superseded ADRs 0001–0015 |
| `01-product-domain.md` | Domain vocabulary; Q6, Q10, Q12, Q13, Q14, Q15, Q16 | Product questions not about delivery |
| `02-authentication-and-sessions.md` | Authenticated account, instance-scoped session, handshake authentication, session revocation; A22, A23 | Registration, sign-in, sessions, bootstrap, recovery, closure mechanics |
| `03-roles-and-permissions.md` | Current-state authorization, action matrix, R4, R5, R6 | Role catalogue, overrides, private-channel details, live-connection rules, audit storage and retention, notice wording |
| Area 5 (API surface) | The semantic actions, events, and errors above | Paths, status codes, payloads, frames, generated types, error transport |
| Area 6 (packaging and operations) | Confirmed defaults, configurability, the external ledger store, audit storage obligation | Configuration keys, backup tooling, topology, ledger storage choice, log and audit retention operations |
| Area 7 (frontend extensibility) | Event names and payload versioning as a possible extension surface | Whether extensions can consume or add events |
| Area 8 (federation boundaries) | Instance-qualified events; the log is not federation transport | Cross-instance delivery, identity mapping, trust |

Area 4 decides what is delivered and in what order; area 3 decides who is entitled after a change; RT-5 is the
delivery-time decision both apply, and R5 and M5 meet at the remaining timing and reporting boundary. Area 2
authenticates the session and owns the handshake; area 4 owns what the connection subscribes to and receives.

## Testing

Tests are hermetic: no external network, no wall-clock sleeps, no order dependence. They use an isolated test
database — in-memory where possible, a local isolated PostgreSQL where transactions, locks, or concurrency are the
subject — and an injected clock for the 24-hour and retention boundaries. The dispatcher is invoked explicitly or
advanced by a test-controlled poll. Audit records are captured by an injected in-memory sink for content and
field assertions; durability is proven against PostgreSQL, where audit records live (AUD-5; T35). No test
writes to real user data or configuration, sends email, calls a federation peer, or starts a broker. Each case is
**determinable** or **blocked by** the named question.

1. **T1 — A message and its event commit together.** Given an authorized member in a channel, when a send
   succeeds, exactly one message, its initial version, and one `message.created` are visible in a fresh
   transaction; when a forced failure occurs after the event insert, neither exists. *Determinable* (P4; RT-1).
2. **T2 — Nothing is delivered before commit.** Given an uncommitted transaction holding a `message.created`,
   when the dispatcher runs from a second connection, the event is not delivered; after commit it is delivered at
   least once in the controlled run. *Determinable* (P4).
3. **T3 — A rolled-back event is never delivered.** Given a transaction that inserts an event then rolls back,
   the dispatcher finds no event and no connection receives it. *Determinable* (P4).
4. **T4 — Per-stream order survives concurrent commits.** Given two transactions appending to one channel, the
   first delaying commit, the second cannot be assigned a lower counter; after both resolve, a reader sees the
   first's event before the second's and no lower counter after a higher one. *Determinable* (RT-2); mechanism
   `D1`.
5. **T5 — A late commit is not skipped by a global watermark.** Given two streams and an interleaving where a
   lower insert-time value commits after a higher one, every committed event is delivered in its stream's counter
   order, no cursor advances across an unresolved event, and no global "highest value seen" is used as a commit
   watermark. *Determinable* (RT-2); mechanism `D1`.
6. **T6 — A crash after commit does not lose the event.** Given a committed event and a stopped dispatcher, a new
   dispatcher instance finds it and delivers or replays it to a newly subscribing client. *Determinable* (RT-1;
   client-visible recovery M2).
7. **T7 — An edit before the boundary retains the previous version.** Message created at `t`, clock at
   `t + 24h - 1s`: the edit changes the body, the previous body is readable as a version, and one
   `message.edited` exists. *Determinable* (MSG-1).
8. **T8 — An edit at and after the boundary is refused.** Clock at exactly `t + 24h` and at `t + 24h + 1s`: each
   edit fails with `EditWindowExpired`, the body is unchanged, no version or event is written. *Determinable*
   (MSG-1).
9. **T9 — Previous versions follow the visibility rule.** For an edited server message, a server administrator
   succeeds and a non-administrator author and an unrelated member are refused; for a direct message only an
   instance administrator succeeds. *Determinable* (MSG-2).
10. **T10 — Previous versions expire at the configured boundary.** Given a version older than the configured
    retention and an injected clock, after the boundary the version is unreadable while the message remains.
    *Blocked by `01` Q16* (key, value, measurement start, boundary); the test shape is fixed.
11. **T11 — Deletion removes current content and history.** Given a message with two versions, when the author
    deletes it, neither the body nor either version is readable, one `message.deleted` exists, and it contains no
    body. *Determinable* (MSG-4; RT-4); tombstone and ledger contents M4.
12. **T12 — Replaying a deletion does not restore content.** Given a created, edited, and deleted message, a
    client replaying from before creation receives metadata-only events and cannot retrieve the body from the
    active store or an event row. *Determinable* (RT-4); tombstone and reapply M4.
13. **T13 — A private-channel non-member is not delivered events.** Given a private channel, a member with a
    grant, and a member without, when both subscribe, only the granted member receives the channel's events.
    *Determinable* (SRV-5; `03`).
14. **T14 — Lost access stops only that resource's delivery.** Given a connected member whose added-member grant
    is revoked and who also participates in a conversation, after the revocation commits and both resources have
    events, the channel event is not delivered, the conversation event is, and the connection stays open.
    *Determinable* (RT-6; WS-9); further rules M5.
15. **T15 — A revoked session's connection is closed without waiting for revalidation.** Given an open connection
    with at least two streams, an injected clock, and revalidation not yet due, when its session is revoked or
    ends, every connection it authenticates is closed before the next revalidation, delivery, or client message,
    no further event is delivered, and no stream survives. *Determinable* (WS-8); close code, propagation, and
    client distinction `02` A23 and area 5.
16. **T16 — A handshake with no session, a bad origin, or no origin is refused before upgrade.** No session
    cookie; an unapproved origin; a missing, empty, `null`, or malformed `Origin`: each is refused before upgrade.
    A valid cookie from an approved origin is accepted. *Determinable* (WS-1 to WS-6); configuration values and
    refusal reporting `02` A22.
17. **T17 — A direct message survives server membership changes.** Given two accounts in a conversation, when one
    leaves or is removed from a server, the conversation remains readable and deliverable to both.
    *Determinable* (SRV-9).
18. **T18 — An unauthorized send writes nothing.** A member who cannot see a private channel and a non-participant
    in a conversation each send: each is refused, no message exists, no event is written. *Determinable* (RT-7).
19. **T19 — A slow consumer is bounded.** Given a connection whose queue reaches the bound, when another event is
    dispatched, the implementation takes the approved overflow action without unbounded memory growth. *Blocked
    by M2c* (and M2d for the bound).
20. **T20 — Event retention purges only the log.** Given an event older than the approved retention and a message
    still in the active store, after the purge at the boundary the event is unavailable for replay and the message
    is readable over HTTP. *Blocked by M3a*.
21. **T21 — A restore completes its corrections before exposure.** Given a backup containing a message deleted
    after the backup with a ledger recording the deletion, edit history older than retention, a pre-restore
    session, and an outstanding invitation used or revoked after the backup, when the approved restore runs, then
    before any exposure the deletion is reapplied and verified by checkable evidence, expired history is not
    visible, every restored session and outstanding invitation is invalidated so every account must sign in
    again; the restore does not reach exposure if the ledger is unavailable, incomplete, fails verification, or
    the reapply cannot be shown complete. A password changed after the backup may revert, and no handling path is
    exercised (MSG-9). *Blocked by M4b, M4c, M4d* for the ledger and verification, and by `06` O6g for the evidence
    that retention and invalidation completed (how they are implemented is delegated, M4h); the steps and the fail-closed gate are MSG-8.
22. **T22 — Duplicate delivery is harmless.** The same event delivered twice yields one message and one edit; the
    duplicate is ignored by `event_id`. *Determinable* (RT-3); the wider client protocol M2.
23. **T23 — Raw HTML is escaped and never becomes executable markup.** A body with raw HTML, a script element, and
    an event-handler attribute is stored and rendered: no executable markup reaches the browser, the script does
    not run, and the HTML appears as text. *Determinable* (MSG-10); exact syntax and location M6, renderer `D2`.
24. **T24 — An instance administrator's live DM access follows the answer.** A non-participant instance
    administrator subscribing to a conversation's events is accepted or refused per the answer. *Blocked by M5d
    and `01` Q6*.
25. **T25 — Instance-administrator server-message powers follow membership and need no ladder position.** A member
    instance administrator without Administrator views previous versions and deletes another member's server
    message: both succeed. A non-member instance administrator attempting either is refused with no state change
    and no event. *Determinable* (ADM-4; ADM-6).
26. **T26 — An instance administrator's direct-message read is audited.** A non-participant instance
    administrator reads a conversation between A and B: the read succeeds and exactly one record names the
    administrator, the conversation, the read action, and the time, with no conversation text. A's own read
    writes no administrator-audit record. *Determinable* (DM-2; AUD-1; AUD-2); refused-read recording `03` R6.
27. **T27 — Administrator previous-version views are audited.** A server administrator reading an edited server
    message's versions, and an instance administrator reading an edited direct message's versions, each produce
    one record naming the administrator, the message, the view action, and the time, with no copied version;
    with the audit sink forced to fail, the view fails and returns no version (AUD-4). A refused non-administrator
    author receives no version; refused-attempt recording is `03` R6. *Determinable* (MSG-2; AUD-1 to AUD-4).
28. **T28 — A server administrator's deletion of another member's server message is audited.** The message leaves
    the active store and one record names the administrator, the message, the delete action, and the time, with
    no body; with the audit sink forced to fail, the deletion fails and the message remains. *Determinable*
    (MSG-6; AUD-1 to AUD-4).
29. **T29 — Audit records copy no content or credential.** For each audited read or deletion, the record contains
    no message body, previous version, conversation text, password, session credential, or session digest.
    *Determinable* (AUD-2); full field set `03` R6.
30. **T30 — Only the approved link schemes become navigable.** A body with `http`, `https`, and `mailto` links and
    `javascript:`, `data:`, and `vbscript:` links renders the first three navigable and each of the last three as
    inert text with no navigable target. *Determinable* (MSG-10); display of a disallowed link M6b.
31. **T31 — The rendering policy covers direct messages and previous versions.** A direct message and a previous
    version each containing raw HTML and a disallowed-scheme link render with the HTML escaped, no disallowed
    link navigable, and no remote image loaded, wherever rendering happens. *Determinable* (MSG-10); syntax,
    display, and location M6, renderer `D2`.
32. **T32 — A client that cannot resume resyncs over HTTP.** A client with no usable cursor for a channel and a
    conversation fetches each one's current messages over the read path, subscribes from the current end, and
    receives later events live. *Determinable* (RT-3); the trigger that makes a cursor unusable M2e and M3.
33. **T33 — A server-administrator creator's private-channel access cannot be revoked.** A private channel whose
    creator counts as a server administrator — through Administrator in one case, through member
    instance-administrator authority without the position in the other — survives another administrator's revoke
    attempt: the creator still sees and sends. An ordinary Member creator, once revoked, no longer sees or sends.
    *Determinable* (SRV-7); status-loss transition `03` R4.
34. **T34 — Revalidation still catches a revocation the closure path missed.** With the revocation notification
    suppressed and an injected clock, the 30-second revalidation finds the session invalid and the connection
    stops being honoured. *Determinable* (WS-8); enforcement and the expiry-only case `02` A23.
35. **T35 — An audit record survives a process restart.** For an instance-administrator DM read, an administrator
    previous-version view, and a server-administrator deletion of another member's message, after the record is
    written and the process restarts, the record is present with actor, affected resource, action, and time and no
    content. *Determinable* (AUD-2 to AUD-5); the atomic mechanism is delegated (`03` R6k).

## Acceptance criteria

- [ ] Channel and direct messages are stored in PostgreSQL with author, stream, creation time, and initial
  version, readable by accounts that can see the channel or participate in the conversation and, for current DM
  contents, by an instance administrator; a member instance administrator reaches server content through
  membership, and a non-member gains none (ADM-6; DM-2).
- [ ] A conversation is between exactly two distinct accounts; no third account takes part; no blocking exists
  (DM-1).
- [ ] Direct messages are unaffected by server membership changes (SRV-9).
- [ ] A message write, its version records, and its event commit together or not at all; a refused send, edit, or
  delete changes no state and writes no event (P4; RT-7).
- [ ] No event is delivered before commit, and a committed event survives a crash before dispatch (RT-1).
- [ ] Edits follow MSG-1: allowed strictly before creation plus 24 hours; at and after, `EditWindowExpired`, the UI
  hides the control, and nothing is written.
- [ ] Previous versions follow MSG-2 and MSG-3; the retention key, values, measurement start, and boundary are
  settled before completion (`01` Q16).
- [ ] Deletion follows MSG-4 and MSG-5; restore follows MSG-7 to MSG-9; the ledger's contents, storage,
  verification, and the remaining M4 items are settled before the deletion or restore property is claimed.
- [ ] A member instance administrator without the Administrator position views server-message versions and deletes
  another member's server message; a non-member instance administrator is refused (ADM-4; ADM-6).
- [ ] Each administrator previous-version view, each deletion of another member's server message, and each
  instance-administrator DM view produces a durable, content-free record written with the action, and the action
  fails if the record cannot be written (AUD-1 to AUD-4); users are told under DM-2. Open parts are `03` R6.
- [ ] A server administrator can delete another member's server message; Q13's cases are not implemented as if
  decided.
- [ ] Channel visibility and sending follow SRV-4 to SRV-7, including the non-revocable administrator creator.
- [ ] Every delivered event is authorized immediately before delivery; a subscription check is not the only gate
  (RT-5).
- [ ] Lost access stops that resource's delivery while the connection and unrelated DMs continue, and never closes
  the connection (RT-6; WS-9); no further bound, invalidation, reconnect rule, refusal report, or retraction is
  claimed before M5 and `03` R5 settle.
- [ ] A revoked or ended session closes every connection it authenticates straight away, without retraction, and
  the 30-second revalidation remains the safety net (WS-8); A23's mechanics are settled before completion.
- [ ] The handshake follows WS-1 to WS-7; no credential appears in a URL, referrer-leaking location, or log
  (AUTH-5).
- [ ] Message history remains readable after an event-log purge; retention does not delete messages (P10).
- [ ] Ordering follows RT-2: no component treats a global sequence, identity value, timestamp, or `event_id` as a
  commit order or watermark; `D1` is chosen and recorded.
- [ ] Delivery is at-least-once with `event_id` deduplication and HTTP resync (RT-3); M1, M2, and M3 are settled
  before ordering, delivery, and resume are called complete.
- [ ] No event row carries a body (RT-4); event-log backups, replicas, and caches remain M4 and `01` Q16.
- [ ] Rendering satisfies MSG-10 for every body, including DMs and previous versions; `D2` is chosen and recorded;
  M6 is settled before completion, and P14 is not treated as approved by this criterion.
- [ ] No presence, typing, read-receipt, reaction, thread, mention, upload, voice, video, or federation feature is
  introduced by this area.

## Out of scope

- Registration, sign-in, sessions, session lifetime, cookie name and expiry, CSRF, and origin configuration
  (area 2; A1, A21, A22, A23).
- The role catalogue, permission names, appointment, demotion, overrides, private-channel authorization details,
  and the default for unmentioned actions (area 3; R1 to R6).
- HTTP paths, status codes, error payloads, WebSocket frame formats, generated types, and the transport form of
  `EditWindowExpired` (area 5).
- Packaging, configuration keys and defaults, topology, backup tooling and schedules, operational log retention,
  and audit storage, retention, and readers (area 6).
- The DM-access notice's placement, timing, and wording (`03` R6).
- Frontend extension points and whether extensions add or consume events (area 7).
- Federation protocol, discovery, identity mapping, and cross-instance delivery (area 8).
- File uploads, voice, video, horizontal scaling, runtime plugins, and GitLab SSO (ARCH-6; ARCH-7).
- Presence, typing indicators, read receipts, reactions, threads, mentions, search, notifications, and push;
  threads, reactions, and mentions are `01` Q14.
- Conversation reuse, self-messaging, read state, and other administrator powers (`01` Q6, Q12).
- Administrator edit, other administrator server-message deletion, and instance-administrator DM deletion
  (`01` Q13).
- Account deactivation, deletion, and message handling on account deletion (`01` Q15).
- Channel rename, deletion of a non-last channel, and server deletion (`01` Q5, Q9, Q10).

## Open questions

Only the user resolves part-1 questions. This document stays `proposed` while any is unanswered.

Answered by ADR 0016: M2's delivery guarantee (RT-3: at-least-once with `event_id` deduplication); M2's
expired-cursor outcome (RT-3: resync over HTTP); M5's retraction of delivered content (RT-6: not retracted); M5's
DM continuity (RT-6); M1's counter serialization and rolled-back counters (`D1`, RT-2 and DOC-2).

### 1. Needs the user

**M1 — Ordering mechanics**

- **M1a** — Where are control events (membership, role, private-channel access) ordered — appended to each affected
  message stream or in a separate control stream — and is any causal order promised between a control event and a
  later message event (for example, a membership change observed before the next message in that stream)?
- **M1b** — Does the product need any order across streams beyond RT-2's per-stream rule? (RT-2 claims none.)

**M2 — Delivery and resume mechanics**

- **M2a** — Where is the replay cursor held: only by the client, per connection, or per account on the server?
  (Affects multi-tab, reload, second-device behaviour, and whether server state needs its own retention.)
- **M2c** — On per-connection queue overflow, does the server disconnect and require resync, or drop and mark the
  cursor stale? (Blocking the dispatcher stalls every connection; RT-3 forbids silent loss.)
- **M2f** — Is a WebSocket write path required, or are sends, edits, and deletes HTTP-only as P13 proposes?

**M3 — Event-log retention**

- **M3a** — What is the event log's retention model (time, size, hybrid, or indefinite for v1), its default, and is
  it operator-configurable? It must not purge an event before delivery can observe it (RT-1, RT-3).
- **M3b** — Is retention per event type (for example, deletion events kept longer than message events)?
- **M3c** — Event-log rows are in Concord backups (RT-8). Do they follow the 90-day backup default or a period of their own?
- **M3d** — Is an event-log purge audited?

**M4 — Event-versus-deletion and the ledger**

- **M4a** — Does a deletion leave a content-free tombstone in the active store, what does it contain, and how long
  is it kept?
- **M4b** — What does the deletion ledger record, which storage technology and location holds it, is it a separate
  record or a protected export of a database-resident one, and how is its retention enforced (MSG-7)? Not delegated
  (DOC-2).
- **M4c** — Which mechanism verifies the ledger's integrity and coverage and the reapply's completion, and what
  evidence does it produce (digest chain, per-record sequence numbers, signed checkpoints, reapply receipt, other)?
  Not delegated (DOC-2).
- **M4d** — Is a restore performed into quarantine, and in what order is the ledger reapplied against concurrent
  new writes?
- **M4e** — How are an edit/delete race and a deletion followed by re-creation resolved, and what does the losing
  side see?
- **M4f** — Who may authorize a restore, and is a restore audited?
- **M4g** — On message deletion, are the message's metadata event-log rows purged, kept until ordinary retention,
  or scrubbed from backups?
- **M4i** — How is a password changed after a backup, and reverted by restore, handled safely (MSG-9 approves no
  mechanism)?

**M5 — Live authorization beyond the delivery check (area-4 side of `03` R5)**

- **M5a** — Is authorization also checked at subscription (and at reconnect subscription) in addition to the RT-5
  delivery check and RT-7 send check?
- **M5b** — Does any timing bound apply to authorization changes beyond the per-event delivery check? (WS-8's
  30 seconds is a session net, not this bound.)
- **M5c** — What is the client told when a send is refused for lost permission, or when a subscription no longer
  qualifies (live or at reconnect), given `03` R6's existence-disclosure question?
- **M5d** — Does an instance administrator receive live DM events, and if so does that need a separate subscription
  (P12d; `01` Q6)?

**M6 — Markdown mechanics beyond MSG-10 (with `01` Q14)**

- **M6a** — Which spellings and constructs within the MSG-10 subset are accepted (a subset narrower than
  CommonMark is acceptable but may surprise users)?
- **M6b** — How is a link with a disallowed scheme displayed: plain text, a visible warning, or another inert form?
- **M6c** — How is Markdown image syntax displayed: alt text, a plain link, or nothing? (No remote image either
  way.)
- **M6d** — Is code highlighted, and if so by what component?
- **M6e** — Does rendering happen on the server, the client, or both? (MSG-10 must hold wherever it happens.)
- **M6f** — Is the body stored as unrendered source text, as P14 proposes?
- **M6g** — Is there a body-length limit, and what is it?

### 2. Delegated to the implementer (DOC-2)

- **D1** — Per-stream counter serialization and rolled-back-counter treatment; must keep a lower counter
  committing before a higher one in a stream (RT-2).
- **D2** — Maintained sanitizer or allowlist renderer and version; must satisfy every MSG-10 property and receive
  security updates.

### 3. Delegated by ADR 0017

Delegated under DOC-2 (ADR 0017). Each choice must meet the constraint stated with it and is recorded with the
implementation's pinned dependencies.

- **M2b** — Replay/live handoff order (subscribe-then-replay or replay-then-subscribe, and the meaning of "from
  now"); constraint: no committed event silently dropped for an authorized connection, duplicates deduplicated by
  `event_id` (RT-3).
- **M2d** — Per-connection queue bound value; constraint: bounded memory, overflow handled per M2c.
- **M2e** — Resync thresholds (how old, unknown, or large a cursor triggers refusal) and the refusal identifier
  name (`ReplayUnavailable` proposed); constraint: RT-3 resync, M3a retention.
- **M2g** — Client handling of an unknown `event_type` or higher `event_version`; constraint: API-2 additive
  changes keep older clients working, and the rest of the stream is not lost.
- **M2h** — Dispatcher poll interval for the safety-net read; constraint: P7, hermetic tests via a controlled poll.
- **M4h** — How a restore computes expired edit history and implements session and invitation invalidation;
  constraint: MSG-8 steps 2–5 complete before exposure.
- **M5e** — Whether to add push invalidation or cache eviction beyond the delivery check; constraint: the RT-5
  check stays the gate, and nothing is described as a timing bound unless M5b approves one.
- **M6h** — Renderer proof tests beyond T23, T30, and T31; constraint: they exercise every MSG-10 property.

## Dev plan

Stages are provisional; each is gated by the open questions it names. Implementation starts only when the user
asks (DOC-1), and this document cannot become `active` until every open question above is answered.

1. **Message and event model.** Content containers, message and version records, the P2 envelope, P3 lifecycle
   events, and the P4 atomic write path (state and event in one transaction, no event for a refusal, nothing
   published before commit, forced failure rolling both back). Content rules beyond a text body are Q14's.
2. **Stream order and commit semantics.** RT-2: one stream per channel and per conversation, an explicit counter
   rather than a database sequence, no cross-stream claim, and the concurrent-commit tests. `D1` chosen and
   recorded; control-event ordering from M1.
3. **Dispatcher and live fan-out.** The in-process dispatcher, post-commit wake-up and safety-net read, per-stream
   read order, bounded queues, RT-5 delivery-time authorization with an optional subscription check that is not
   the only gate, and RT-3 delivery. Cursor durability, handoff, and overflow from M2; additional live-change
   rules from M5.
4. **Replay, cursors, and resync.** The `(stream, sequence)` cursor, retained-event replay, RT-3 resync, and the
   out-of-retention refusal. Durability, handoff, trigger, and backlog threshold from M2 and M3.
5. **Retention and the active-store boundary.** MSG-3 version retention (key and boundary from Q16), event-log
   retention and purge (M3), the rule that a purge deletes no message, and reconciliation with RT-1 and RT-3.
6. **Deletion and restore.** MSG-4 deletion, the RT-4 content-free event, the M4a tombstone, and the MSG-7/MSG-8
   restore gate with quarantine-and-reapply failing closed until the reapply is verified, plus retention
   enforcement and session and invitation invalidation before exposure; MSG-9 stays unresolved. Administrator
   deletion of another member's message writes the AUD-1 to AUD-4 record. This stage cannot be completed as a
   deletion guarantee until M4 is answered.
7. **Live authorization enforcement with area 3.** RT-5 and RT-6 resource filtering that never closes the socket;
   WS-8 immediate closure on revocation and the 30-second safety net, with A23's choices. Further checkpoints,
   timing, invalidation, reconnect, and reporting from M5 and `03` R5.
8. **Markdown and rendering.** MSG-10 for every rendered body, including DMs and previous versions, plus M6's
   syntax, display, highlighting, length, location, and stored form; `D2` chosen and recorded. P14 is a proposal.
9. **Administrator audit records and the direct-message access notice.** Durable, content-free records written
   with each AUD-1 action this area owns (DM view, previous-version view, administrator deletion), the action
   failing if the record cannot be written, and the DM-2 notice. Storage, atomic mechanism, retention, readers,
   field set, refused attempts, and notice placement and wording are `03` R6 and area 6; the stage cannot complete
   before they are answered.
10. **Integration and acceptance.** The session-cookie handshake and origin checks (A22), F10 with A23's choices,
    the 30-second safety net, SRV-7's creator rule, ADM-6 authority, the end-to-end flows, and the determinable
    tests. Blocked tests stay blocked until their question is answered. This pass does not itself authorize
    implementation.
