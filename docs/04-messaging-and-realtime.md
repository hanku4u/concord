---
status: proposed
description: Specifies first-release messaging and real-time delivery for channels and 1:1 direct messages, including the transactional event log, ordering, replay, retention, deletion boundaries, the prompt closure of a revoked session's connection beside resource-level filtering, durable audited administrator read and deletion paths, the independently protected and verifiable deletion ledger, safe Markdown rendering, and the authorization interface with roles and permissions, applying ADR 0020's answers and recording what is delegated to the implementer.
---

# 04 Messaging and real-time delivery

## Purpose

Area 4 of the planned specification set. It defines how a message is written, stored, edited, and deleted in a
server channel or a 1:1 direct-message conversation; how a committed change becomes a real-time event; how events
are ordered, delivered, replayed, and retained; where delivery meets the authorization decisions of
`03-roles-and-permissions.md`; and how bodies are rendered. Decisions are cited by their ADR 0016 IDs and not
restated. It builds on `01-product-domain.md`, `02-authentication-and-sessions.md`, and
`03-roles-and-permissions.md`. It authorizes no implementation (DOC-1). ADR 0020 answers every question this
area raised; a delegated choice needs no user answer but must still be made and recorded.

Marking: **Confirmed** cites an ADR 0016 ID or another spec. **Proposed** (`P<n>`) is this document's design, not
approved policy. `M<n>`, `Q<n>`, `A<n>`, and `R<n>` are question IDs of `04`, `01`, `02`, and `03`, answered by ADR 0020
and cited as "ADR 0020 M2a". **Delegated** (`D<n>`) is an implementer choice under DOC-2.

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
| **Stream** | The unit within which events are ordered: one channel or one conversation (RT-2). Membership, role, and channel-access changes are control events on a per-server control stream; personal events (session, notice) use a per-account stream (ADR 0020 M1a). |
| **Stream sequence** | The explicit per-stream counter of RT-2. Values are not global, and a global database sequence value is not a commit order. |
| **Commit order** | The order in which transactions become visible as committed to other sessions; not insert, sequence-value, call, or timestamp order. |
| **Dispatcher** | The component in the single backend process that reads committed events and fans them out to authorized WebSocket connections. |
| **Cursor** | A client-held position in one stream: a stream identifier and a stream sequence, meaningful only while the events it names are retained. |
| **Replay** | Sending retained events after a cursor again, in stream order. |
| **Resync** | Discarding a cursor and fetching current state and history over HTTP (RT-3). |
| **Previous version** | The content a message held before an edit (MSG-1 to MSG-3). |
| **Deletion ledger** | The durable record outside the restored database that lets a restore identify messages deleted after a backup (MSG-7, MSG-8), and password-change events (MSG-12). Format, contents, verification, and reapply are ADR 0020 M4b to M4d. |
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
  credential rollback; MSG-10 rendering policy; MSG-11 model-provider copies outside the deletion guarantee;
  MSG-12 password-change entries in the ledger and account lock on restore.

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

- AUD-1 to AUD-5 audited actions, content-free fields, durability, written with the action, stored in PostgreSQL; API-2 additive
  `/api/v1`; API-3 opaque cursors, per-stream resume position; EXT-3 extensions cannot bypass rendering or
  authorization; DOC-1; DOC-2 delegation.

### First-release exclusions

- File uploads, voice, and video are excluded (ARCH-6). This document defines no threads, reactions, mentions,
  presence, typing indicators, read receipts, or search. The first release has no threads, reactions, or user
  mentions; agent tags (AGT-10, `09-backend-agents.md`) are the only tags (ADR 0020 Q14g).

## What is fixed, proposed, answered, and delegated

| Area | Confirmed | Proposed here | Answered (ADR 0020) or delegated |
| --- | --- | --- | --- |
| Message write | RT-1, RT-4, RT-7 | One write path with the envelope of P2 and P4 | HTTP-only writes (M2f); 4,000 code points (M6g); wire fields (area 5) |
| Ordering | RT-2 | Dispatcher reads each stream in counter order, no global watermark (P5–P7) | Control and personal streams, no cross-stream order (M1a, M1b); `D1` serialization |
| Delivery | RT-3, RT-5 | In-process dispatcher, bounded per-connection queue (P7, P8) | Client-held cursor (M2a); overflow closes with "resync required" (M2c); M2b, M2d delegated |
| Replay | RT-3, API-3 | `(stream, sequence)` cursor and retained-event replay (P9) | M2a, M3a; M2e delegated |
| Retention | MSG-3, MSG-5 | Event log is not the archive (P10) | 7-day event log, uniform, purges logged (M3a–M3d); Q16b |
| Deletion and restore | MSG-4 to MSG-9, MSG-12, RT-4 | Content-free deletion event (P11) | Tombstone, ledger, restore mode (M4a–M4g, M4i) |
| Authorization | RT-5, RT-6, RT-7, WS-9 | Subscription check beside the delivery gate | Subscribe and reconnect checks, no timing bound, `stream_ended` (M5a–M5c); R6h |
| WebSocket session | WS-1 to WS-8 | HTTP writes, WebSocket server-to-client events (P13) | Origins A22a–c; expiry-only case A23a; A23b–d delegated |
| Revoked or ended session | WS-8, WS-9 | None | A23a; A23b–d delegated |
| Administrator content access | MSG-2, MSG-6, DM-2, AUD-1 to AUD-5 | None | No live DM events (M5d); DM view by naming both accounts (Q6d); A18c–e; R6k delegated |
| Private channel access | SRV-5 to SRV-8 | None | R4d, R4e |
| Markdown | MSG-10 | Store source text, never rendered HTML (P14) | Subset, display, frontend rendering (M6a–M6f); `D2` renderer |

No implementation may claim any sanitizer is correct beyond its tests.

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
- **P1 — One conversation per pair, reused (ADR 0020 Q12a).** An account may also hold a conversation with
  itself (Q12b). The stream is the conversation record.
- **P1 — The event log is not the message archive.** Current messages, previous versions, and their retention
  live in the active store. Purging the log must not delete messages, and deleting a message must not be assumed
  to purge the log (ADR 0020 M3a, M4g).
- **P1 — Authorization changes are control events, not message-stream events.** A membership, role, or
  private-channel access change is not inserted into every affected message stream. It travels on the server's
  control stream, and personal events on the account's stream; no order is promised between a control event and a
  message event (ADR 0020 M1a).

### Event envelope (proposed)

**P2 — Each event carries these logical fields.** Physical names and tables are the implementer's; this is the
information the semantics require.

| Field | Purpose |
| --- | --- |
| `event_id` | Globally unique stable identifier for client deduplication (RT-3). Not an ordering value. |
| `instance_id` | The deployment the event belongs to (ID-1). |
| `stream_kind` | `channel` or `conversation` for message events; server control or account for the M1a streams (P1). |
| `stream_id` | The channel, conversation, server (control stream), or account (personal stream) identifier. |
| `stream_sequence` | The per-stream counter, serialized under `D1`. Every stream has one, because the client's cursor is the last counter it has seen in each stream (ADR 0020 M2a). |
| `event_type` | Logical name, for example `message.created`, `message.edited`, `message.deleted`. |
| `event_version` | Payload schema version, so a later client can reject or adapt to an unknown shape. |
| `occurred_at` | Server time of the change, for display and diagnosis. Not an ordering value; may tie. |
| `actor_account_id` | The account whose action produced the event, when there is one. |
| `subject` | Identifiers the event concerns: message, channel, conversation, server, or target account. |
| `payload` | Event-specific metadata. No message body (RT-4), password, session credential, or session digest. |

**P2 — Event rows are immutable after commit.** A correction is a new event. Event rows are deleted only by the
retention purge (ADR 0020 M3a), including a deleted message's rows (M4g), never as a way to edit history.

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
channel-creation, and conversation-creation changes are control events on the server's control stream; session and
notice events go on the account's stream (ADR 0020 M1a). Names and payloads are area 3's and area 5's.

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
success; a crash between commit and delivery leaves it in the log for the dispatcher or a client resync. A client
that reconnects replays from its own cursor or resyncs (ADR 0020 M2a).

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

**P6 — No global order is claimed (confirmed, RT-2).** The product needs none (ADR 0020 M1b).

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
memory without bound. On overflow the server closes the connection with a close code meaning "resync required",
and the client resyncs over HTTP (ADR 0020 M2c); the bound is M2d. The dispatcher logs lag and queue depth.

**P8 — Delivery is at-least-once (confirmed, RT-3).** Duplicates may follow a restart, replay, or reconnect;
clients deduplicate by `event_id`. Exactly-once is not promised.

**P8 — A failed delivery attempt is retried or the connection is resynced.** The dispatcher never silently
discards an event for an authorized connection (RT-3). A connection that cannot keep up is closed with "resync
required" (ADR 0020 M2c).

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
versions follow MSG-3; event-log rows are kept 7 days, configurable to at least 1 day, the same for every event
type (ADR 0020 M3a, M3b). Purging the log does not purge messages; old content comes over HTTP, not replay. Purges
are logged operationally, not audited (M3d).

**P10 — Retention must not defeat the no-loss property.** A purge that removes an event before the delivery path
can observe it would break RT-1 and RT-3. A client whose cursor is older than retention resyncs over HTTP (ADR 0020
M3a); the log is never unbounded.

**P10 — Backups are not the event log.** Database backups include event-log rows (RT-8), which follow backup
retention and carry no body (ADR 0020 M3c). A backup is never a replay source for clients.

### Deletion and restore boundary

**P11 — Deletion removes content from the active store and emits a content-free event.** Current content and all
version rows are removed (MSG-4); `message.deleted` carries the message identifier, stream, actor, and time
(RT-4). A content-free tombstone remains: identifier, stream, counter, author, creation and deletion times, and
whether the author or an administrator deleted it, kept as long as its channel or conversation. The client shows
the "Message deleted" placeholder with author and time from it (ADR 0020 M4a, Q13e). Message identifiers are never
reused (M4e).

**P11 — Message bodies are never written into the event log (confirmed, RT-4).** Clients obtain bodies from the
active store or their own submitted value, so deletion never rewrites immutable rows and replay is never a content
archive.

**P11 — The deletion and restore obligation is limited to what is approved.** This document does not guarantee
that event-log backups, replicas, or client caches hold no deleted content. It applies MSG-7, MSG-8, and MSG-12 as
ADR 0020 M4b to M4g specify (F9). Deleting a server deletes every message in it under MSG-4 and records the
deletion in the ledger (Q5c). A replayed `message.created` never resurrects a deleted body; the active store's
deletion state governs (RT-4).

### Authorization boundary

**Delivery-time authorization (confirmed, RT-5; formerly P12a).** The dispatcher authorizes each event against
current state immediately before sending it, using `03`'s decision. A subscription check may exist but is never
the only gate. Lost access stops that resource's events while the connection and every unaffected stream,
including unrelated direct messages, continue (RT-6). Authorization is also checked at subscribe and reconnect,
so access already lost is refused early; the RT-5 check stays the gate (ADR 0020 M5a). Results are never cached
(R6j).

**P12b — Send authorization happens before any write or event (confirmed, RT-7).** A sender who cannot see the
channel or does not participate in the conversation is refused with `NotFound`, and nothing is written; `Forbidden`
applies only where the caller can see the resource but lacks the permission (ADR 0020 R6h).

**Lost access filters the affected resource (confirmed, RT-6, ADM-13; formerly P12c).** Role change, membership
removal, administrator-status loss, or private-channel revocation (the creator case only where SRV-7 lets the
revoke power apply) stops that resource's delivery. The connection stays open, a server-scoped change never stops
DM delivery, and delivered content is not retracted. The 30-second revalidation (WS-8) is a session safety net,
not a bound on authorization changes. The client receives a `stream_ended` frame naming the stream with no
reason (ADR 0020 M5c); no timing bound applies beyond the delivery check (M5b).

**A revoked or ended session closes its connections (confirmed, WS-8, WS-9).** Every connection authenticated by
the session is closed straight away, not at the next revalidation, delivery, or client message, and every stream
on it ends. This is a session event, not an authorization change: it never filters one resource and spares
another. A session that only expires is closed by the revalidation that detects it, within 30 seconds, with the same
close code (ADR 0020 A23a). Propagation, the close code value, keepalive, and subscription re-checks are delegated
(`02` A23b to A23d).

**P12d — Instance administrators receive no live DM events (decided, ADR 0020 M5d).** Viewing a DM is an HTTP read
naming the two accounts, with no listing or search (DM-2; Q6d).

### Write and delivery transport (proposed)

**P13 — Writes use HTTP; WebSockets carry server-to-client events (decided, ADR 0020 M2f).** Send, edit, and delete are HTTP requests, so
authorization, CSRF, error reporting, and idempotency stay on one path (area 2; area 5). The WebSocket is not a
second write path, so a refused write cannot arrive as a protocol error on an open channel. Endpoints and payloads
are area 5's. The WebSocket carries delivery and subscriptions only.

### Markdown boundary

**P14 — Store the body as submitted source text, never as rendered HTML (decided, ADR 0020 M6f).** The frontend
renders with the pinned renderer (M6e). Storing rendered HTML would make every sanitization fix a data migration
and let a stored payload bypass a later policy. A body is at most 4,000 code points (M6g).

**P14 — The rendering policy is MSG-10 with ADR 0020 M6a to M6d.** CommonMark emphasis, strong, inline and fenced
code, bullet and ordered lists, blockquotes, inline links, and autolinks render; headings, tables, HTML, and
reference-style links render as literal text (M6a). A disallowed link renders as its literal source text (M6b).
Image syntax renders as a link labelled with the alt text when its scheme is allowed, otherwise inert, and nothing
is fetched (M6c). No syntax highlighting (M6d). The renderer is `D2`; an implementation must not widen MSG-10 or
claim a sanitizer is correct beyond its tests.

## End-to-end flows

Each step names the decision it depends on.

### F1 — Send a channel message and deliver it

1. A signed-in account submits a message for a channel it can see, over HTTP (P13; session per area 2).
2. The server authorizes the send against current visibility (`03`). A refusal changes no state and writes no
   event (RT-7).
3. The server validates the body (at most 4,000 code points, ADR 0020 M6g), and writes the source text, its initial version,
   and `message.created` in one transaction (P4), assigning the stream sequence under P5.
4. After commit, the dispatcher reads the event (RT-1) and authorizes each delivery immediately before sending
   (RT-5).
5. The sender receives the HTTP response; a duplicate arriving on its WebSocket is deduplicated by `event_id` (P8).
6. If the process crashes between commit and send, the event remains in PostgreSQL; a restarted dispatcher or a
   client replaying from its own cursor or resyncing recovers it (ADR 0020 M2a).

### F2 — Send a direct message

1. A signed-in account sends to a 1:1 conversation; the server checks participation. A third account cannot take
   part; an instance administrator may only view current contents (DM-2), with no further powers (ADR 0020 Q6d).
2. The pair's one conversation is reused, or created on first use; an account may message itself (ADR 0020 Q12a,
   Q12b). The stream is the conversation record.
3. Write and event are atomic as in F1; the sequence orders events within the conversation (P5).
4. The event goes to both participants' authorized connections, each delivery authorized immediately before
   sending (RT-5). Server membership changes do not affect this stream (SRV-9).
5. No instance administrator receives the live event (ADR 0020 M5d).

### F3 — Edit within the window

1. The author submits an edit strictly before creation plus 24 hours, measured with the injected clock.
2. The server checks authorship and the window. At or after the boundary it returns `EditWindowExpired`, changes
   nothing, writes no event; the UI already hides the control (MSG-1).
3. On success the server replaces the current body, inserts the previous body as a version, and writes
   `message.edited` in one transaction (P4).
4. The dispatcher delivers the metadata-only event (RT-4); the client fetches the new body or holds its own value.
5. A server administrator views previous versions through the history read path (area 5); a non-administrator
   author is refused (MSG-2). The view is audited under AUD-1 to AUD-5 with the ADR 0020 A18e fields, kept 1 year
   (A18c). Version retention is MSG-3: 1–3,650 days, measured from when a newer version replaced it, expiring at
   exactly the end of the period (Q16b).

### F4 — Delete a message

1. The author, or a server administrator deleting another member's server message (MSG-6; a member instance
   administrator counts, ADR 0020 R6m), requests deletion. No administrator edits another account's message, and
   instance administrators do not delete DMs (Q13c, Q13d).
2. The ledger entry is written and fsynced before the transaction commits (ADR 0020 M4b). The server authorizes,
   removes the current body and all versions, leaves the M4a tombstone, and writes `message.deleted` in the same
   transaction (P4, RT-4). If the transaction fails, a cancellation entry is appended. An administrator deletion of
   another member's message is audited under AUD-1 to AUD-5.
3. The dispatcher notifies authorized connections; clients show the "Message deleted" placeholder (Q13e). Neither
   the read path nor the history path returns content.
4. Deleted content may remain in backups until expiry (MSG-5); its event rows expire with normal retention (M4g).
   A restore follows F9.
5. An edit and a delete of one message are serialized by a lock on the message row: if the delete commits first,
   the edit gets `NotFound`; if the edit commits first, the delete then removes both versions (ADR 0020 M4e).

### F5 — Reconnect, replay, and resync

1. The client reconnects; the handshake presents the session cookie, authenticates before upgrade, and checks
   the origin (WS-1 to WS-7).
2. The client subscribes to streams it can see and presents its last cursor per stream, if any; each subscription
   is authorized, and access already lost is refused (ADR 0020 M2a, M5a).
3. Within retention, the server replays events after the cursor in order, then continues live; boundary
   duplicates are deduplicated (P8, P9).
4. If the cursor is too old, unknown, or the backlog too large, the server tells the client to resync over HTTP
   and subscribe from the current end (RT-3). A cursor older than the 7-day retention always triggers it (ADR 0020
   M3a); other thresholds are M2e.
5. Re-authorization uses current state (RT-5); a stream the client loses later ends with `stream_ended` (M5c).

### F6 — Backend restart or crash

1. The process stops with committed events in PostgreSQL; the in-memory dispatcher position is lost.
2. On restart the dispatcher reads the committed log again (RT-1). It does not replay the whole log to every
   client; clients reconnect and use F5.
3. Connected clients reconnect and re-authenticate. Their client-held cursors stay valid within retention; the
   server holds none (ADR 0020 M2a).
4. If the dispatcher cannot reach PostgreSQL it retries and reports lag; the client-visible failure is area 5's.

### F7 — Membership, role, or private-channel access changes while connected

1. The change commits under area 3's rules and produces a control event on the server's control stream, with no
   order promised against message events (P3; ADR 0020 M1a).
2. Future sends are checked against current state (RT-7): a removed member, or a creator revoked where SRV-7
   allows, is refused; a creator who counts as a server administrator cannot be revoked (SRV-7). Direct messages
   are unaffected (SRV-9).
3. Each event is authorized before delivery, so the affected account stops receiving that resource's events; the
   connection stays open and unaffected streams, including unrelated DMs, continue (RT-6, WS-9). The client gets
   `stream_ended` naming the stream with no reason (ADR 0020 M5c); no further timing bound applies (M5b), nothing
   delivered is retracted, and the connection is never closed for an authorization change; only a session
   revocation closes it (F10).
4. Removal deletes no messages. Rejoining needs a new invitation and starts at Member; a grant is cleared at the
   moment the member departs, by leaving or removal (SRV-8; ADR 0020 R4e). A creator who stops being a server
   administrator keeps creator management while access stands, and the revoke power then applies (R4d).

### F8 — Instance administrator views current direct messages

1. An instance administrator names the two accounts and reads their conversation's current contents over HTTP;
   there is no listing or search of conversations (DM-2; ADR 0020 Q6d).
2. The read creates no live subscription (M5d) and grants no send authority or previous versions beyond MSG-2.
3. The read is authorized at instance scope; a session from another instance authenticates nothing (ID-1, AUTH-2).
4. The access is audited under AUD-1 to AUD-5 (fields A18e). Users see "Instance administrators can read direct
   messages. Each access is recorded." in every DM header and acknowledge it before their first DM (ADR 0020 R6e).

### F9 — Restore a backup

1. The operator runs `concord restore` with the backend in restore mode, which refuses all user HTTP and WebSocket
   traffic with `503`; running the command with database access is the authorization (ADR 0020 M4d, M4f).
2. In order, with no user write in between: verify the ledger (hash chain unbroken; the database's recorded head
   hash appears in the chain, so the ledger reaches past the backup point); reapply deletions; enforce edit-history
   retention; invalidate every session and invitation; lock every account whose password changed after the backup
   (MSG-12); verify that no target a ledger entry names still exists (M4c, M4d).
3. Any failed step keeps restore mode on and nothing is exposed (MSG-8). Mechanics of retention and invalidation
   are M4h.
4. A locked account's sign-in is refused until an operator reset (`concord account reset-password`, A9a), so an old
   password never authenticates again (ADR 0020 M4i).
5. The restore receipt records each step's counts and the sequence range applied, and is stored in the restored
   database; a completion audit record names the backup and the receipt (O6g, M4f).

### F10 — Session revoked or ended while connected

1. A session is revoked or ends: sign-out, a revocation area 2 defines, the other-session revocation of a
   known-password change (AUTH-11), an instance administrator ending it (AUTH-12), or an 11th sign-in revoking the
   oldest session (ADR 0020 A6a). A session that only reached its deadline is closed by the revalidation that
   detects it, within 30 seconds, with the same close code (A23a).
2. Every WebSocket authenticated by that session is closed straight away, without waiting for revalidation, a
   delivery, or a client message (WS-8). Delivered content is not retracted (RT-6).
3. The closure ends every stream on the connection (WS-9) — the opposite of F7.
4. It applies whether the connection is sending or receiving. Propagation, the close code value, and keepalive are
   delegated (`02` A23b to A23d; area 5).
5. The 30-second revalidation remains the safety net for a revocation this path misses (WS-8).

## Errors

Domain-level identifiers. Transport representation, status codes, and payloads belong to area 5.

| Error | Raised when | Status |
| --- | --- | --- |
| `EditWindowExpired` | An edit is attempted at or after creation plus 24 hours | Confirmed (`01`; MSG-1) |
| `NotAMember` | Not raised by this area: it applies only when an action's *target* is not a member (for example appointment, ADR 0020 R2a). A non-member *actor*, including a non-member instance administrator, gets `NotFound` | Decided (ADR 0020 R6h) |
| `ReplayUnavailable` | A cursor is older than retained events, unknown, or beyond the backlog threshold | Proposed name (M2e, delegated) |
| `NotFound` | The caller cannot see the message, channel, private channel, or conversation it reads, sends to, subscribes to, edits, or deletes, including a non-member acting on a server; also an edit whose message was deleted first | Decided (ADR 0020 R6h, M4e) |
| `Forbidden` | The caller can see the message but may not edit or delete it (a non-author, or an administrator without the power) | Decided (ADR 0020 R6h) |
| Body too long | A body exceeds 4,000 code points | Decided limit (ADR 0020 M6g); identifier area 5. Raw HTML is escaped, not rejected (MSG-10) |
| Event-log write failure | The event cannot be written in the message transaction | The mutation fails as a whole; transport is area 5's |
| Ledger write failure | The ledger entry cannot be written and fsynced before a deletion commits | The deletion fails (ADR 0020 M4b); identifier area 5 |
| Audit write failure | The audit record for an AUD-1 action cannot be written | The action fails and reports it (AUD-4); identifier area 5 |
| Delivery backlog overflow | A connection's queue exceeds its bound | Connection closed with a "resync required" close code (ADR 0020 M2c); code value area 5 |
| `stream_ended` frame | A connection loses access to one stream | Not an error: names the stream, gives no reason; connection stays open (ADR 0020 M5c) |
| Connection closed on session revocation or expiry | The session authenticating an open connection is revoked, ends, or expires | Not an error identifier: closed immediately on revocation, at revalidation on expiry, same close code (WS-8; A23a); value delegated (A23c) |
| Restore mode | Any user HTTP or WebSocket request during a restore | `503` (ADR 0020 M4d) |

A refused send, edit, or delete changes no state and writes no event; a failed event insert rolls back the state
change. An error must not disclose a message, channel, or conversation the account cannot see (R6h).

## Configuration

This document names no configuration key; area 6 owns the configuration surface. Defaults:

| Setting | Default and range | Source |
| --- | --- | --- |
| Previous-version retention | 90 days, 1–3,650; age from replacement, expiry at exactly the end | MSG-3; ADR 0020 Q16b |
| Event-log retention | 7 days, at least 1 day; same for every event type | ADR 0020 M3a, M3b |
| Backup retention | 90 days, 7–365 | MSG-5; ADR 0020 O5f |
| Deletion-ledger retention | Backup retention plus 7 days, enforced by `concord ledger prune` | ADR 0020 M4b |
| Audit-record retention | 1 year, at least 90 days | ADR 0020 A18c |
| Message body length | At most 4,000 code points (fixed) | ADR 0020 M6g |
| WebSocket session revalidation | At least every 30 seconds; revocation closes immediately | WS-8; A23a |
| Approved WebSocket origins | `https` on any port (`http` only for loopback in development mode); normalized then exact match; invalid configuration stops startup | WS-3 to WS-6; ADR 0020 A22a–c |

Delegated, without defaults here: the per-connection queue bound (M2d), resync thresholds (M2e), and the dispatcher
poll interval (M2h). An implementation must not use an "unlimited" event log or queue.

## Additional dependencies

None. The repository has no dependency manifest, and this document selects no WebSocket framework, dispatcher,
Markdown parser, or sanitizer. `D1` and `D2` are recorded here with an exact version when a library is chosen,
and pinned once manifests exist; the property each must satisfy is not delegated with the tool.

## Dependencies on other documents

| Document | What this document uses | What stays there |
| --- | --- | --- |
| ADR 0016 | The decisions listed under "Confirmed requirements" | Rationale lives in the superseded ADRs 0001–0015 |
| ADR 0020 | Answers to M1–M6 and to the `01`, `02`, `03`, and `06` questions cited here | Rationale for the answers |
| `01-product-domain.md` | Domain vocabulary; Q5c, Q6d, Q12, Q13, Q14g, Q16b | Product rules not about delivery |
| `02-authentication-and-sessions.md` | Authenticated account, instance-scoped session, handshake authentication, session revocation; A6a, A9a, A22, A23 | Registration, sign-in, sessions, bootstrap, recovery, closure mechanics |
| `03-roles-and-permissions.md` | Current-state authorization, action matrix, R4d, R4e, R6e, R6h, R6j, R6m | Role catalogue, private-channel details, audit field set and readers, notice wording |
| `09-backend-agents.md` | Agent tags (AGT-10) and replies, which are channel messages | Agent runs, tools, and their records |
| Area 5 (API surface) | The semantic actions, events, and errors above | Paths, status codes, payloads, frames, generated types, error transport |
| Area 6 (packaging and operations) | Confirmed defaults, configurability, the external ledger store, audit storage obligation | Configuration keys, backup tooling, topology, ledger storage choice, log and audit retention operations |
| Area 7 (frontend extensibility) | Event names and payload versioning as a possible extension surface | Whether extensions can consume or add events |
| Area 8 (federation boundaries) | Instance-qualified events; the log is not federation transport | Cross-instance delivery, identity mapping, trust |

Area 4 decides what is delivered and in what order; area 3 decides who is entitled after a change; RT-5 is the
delivery-time decision both apply, with no further timing bound (ADR 0020 M5b, R5). Area 2
authenticates the session and owns the handshake; area 4 owns what the connection subscribes to and receives.

## Testing

Tests are hermetic: no external network, no wall-clock sleeps, no order dependence. They use an isolated test
database — in-memory where possible, a local isolated PostgreSQL where transactions, locks, or concurrency are the
subject — and an injected clock for the 24-hour and retention boundaries. The deletion ledger is a file in a
temporary directory. The dispatcher is invoked explicitly or
advanced by a test-controlled poll. Audit records are captured by an injected in-memory sink for content and
field assertions; durability is proven against PostgreSQL, where audit records live (AUD-5; T35). No test
writes to real user data or configuration, sends email, calls a federation peer, or starts a broker. Every case is
**determinable**.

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
   dispatcher instance finds it and delivers or replays it to a newly subscribing client presenting its earlier
   cursor. *Determinable* (RT-1; ADR 0020 M2a).
7. **T7 — An edit before the boundary retains the previous version.** Message created at `t`, clock at
   `t + 24h - 1s`: the edit changes the body, the previous body is readable as a version, and one
   `message.edited` exists. *Determinable* (MSG-1).
8. **T8 — An edit at and after the boundary is refused.** Clock at exactly `t + 24h` and at `t + 24h + 1s`: each
   edit fails with `EditWindowExpired`, the body is unchanged, no version or event is written. *Determinable*
   (MSG-1).
9. **T9 — Previous versions follow the visibility rule.** For an edited server message, a server administrator
   succeeds and a non-administrator author and an unrelated member are refused; for a direct message only an
   instance administrator succeeds. *Determinable* (MSG-2).
10. **T10 — Previous versions expire at the configured boundary.** With 90-day retention, a version replaced at
    `r` is readable at `r + 90d - 1s` and unreadable at exactly `r + 90d`, while the message remains; a configured
    value of 0 or 3,651 days is rejected. *Determinable* (MSG-3; ADR 0020 Q16b).
11. **T11 — Deletion removes current content and history.** Given a message with two versions, when the author
    deletes it, neither the body nor either version is readable, one `message.deleted` exists, and it contains no
    body; a tombstone with the ADR 0020 M4a fields and no content remains. *Determinable* (MSG-4; RT-4; M4a).
12. **T12 — Replaying a deletion does not restore content.** Given a created, edited, and deleted message, a
    client replaying from before creation receives metadata-only events and cannot retrieve the body from the
    active store or an event row. *Determinable* (RT-4; ADR 0020 M4a).
13. **T13 — A private-channel non-member is not delivered events.** Given a private channel, a member with a
    grant, and a member without, when both subscribe, only the granted member receives the channel's events.
    *Determinable* (SRV-5; `03`).
14. **T14 — Lost access stops only that resource's delivery.** Given a connected member whose added-member grant
    is revoked and who also participates in a conversation, after the revocation commits and both resources have
    events, the channel event is not delivered, the conversation event is, and the connection stays open.
    *Determinable* (RT-6; WS-9); the `stream_ended` frame is T37.
15. **T15 — A revoked session's connection is closed without waiting for revalidation.** Given an open connection
    with at least two streams, an injected clock, and revalidation not yet due, when its session is revoked or
    ends, every connection it authenticates is closed before the next revalidation, delivery, or client message,
    no further event is delivered, and no stream survives; an 11th sign-in on the account does the same to the
    oldest session's connections. *Determinable* (WS-8; ADR 0020 A6a); close code value delegated (`02` A23c).
16. **T16 — A handshake with no session, a bad origin, or no origin is refused before upgrade.** No session
    cookie; an unapproved origin; a missing, empty, `null`, or malformed `Origin`: each is refused before upgrade.
    A valid cookie from an approved `https` origin is accepted; `http` is refused outside loopback development mode.
    Every refusal looks the same to the client (ADR 0020 A11). *Determinable* (WS-1 to WS-6; A22a, A22b).
17. **T17 — A direct message survives server membership changes.** Given two accounts in a conversation, when one
    leaves or is removed from a server, the conversation remains readable and deliverable to both.
    *Determinable* (SRV-9).
18. **T18 — An unauthorized send writes nothing.** A member who cannot see a private channel and a non-participant
    in a conversation each send: each is refused with `NotFound`, no message exists, no event is written.
    *Determinable* (RT-7; ADR 0020 R6h).
19. **T19 — A slow consumer is bounded.** Given a connection whose queue reaches the bound, when another event is
    dispatched, the server closes that connection with the "resync required" close code, other connections keep
    receiving, and memory does not grow; the client then resyncs over HTTP. *Determinable* (ADR 0020 M2c; bound
    M2d).
20. **T20 — Event retention purges only the log.** With the 7-day default, an event committed at `t` is replayable
    before `t + 7d` and purged after; a cursor naming it then gets `ReplayUnavailable` and resyncs, the message is
    still readable over HTTP, the purge is logged and writes no audit record, and a configured value below 1 day is
    rejected. *Determinable* (ADR 0020 M3a, M3d).
21. **T21 — A restore completes its corrections before exposure.** Given a backup, then a message deleted after it
    with a ledger entry, edit history older than retention, a pre-restore session, an outstanding invitation, and an
    account whose password changed after the backup: `concord restore` runs in restore mode, where every user HTTP
    and WebSocket request gets `503`; the six ADR 0020 M4d steps run in order; afterwards the message is absent
    with its tombstone, expired history is unreadable, every session and invitation is invalid, the changed-password
    account's sign-in is refused under either password until an operator reset, and a receipt with per-step counts
    and the sequence range is stored and named by an audit record. With the ledger chain broken, the recorded head
    hash missing, or a target still present after reapply, restore mode stays on and nothing is exposed.
    *Determinable* (MSG-8; MSG-12; ADR 0020 M4c, M4d, M4f, M4i, O6g); mechanics M4h.
22. **T22 — Duplicate delivery is harmless.** The same event delivered twice yields one message and one edit; the
    duplicate is ignored by `event_id`. *Determinable* (RT-3); unknown-event handling M2g.
23. **T23 — Raw HTML is escaped and never becomes executable markup.** A body with raw HTML, a script element, and
    an event-handler attribute is stored and rendered: no executable markup reaches the browser, the script does
    not run, and the HTML appears as text. *Determinable* (MSG-10; ADR 0020 M6a, M6e); renderer `D2`.
24. **T24 — An instance administrator receives no live DM events.** A non-participant instance administrator
    subscribing to a conversation's events is refused and receives none of its events, while an HTTP read of the
    conversation by naming both accounts succeeds and is audited. *Determinable* (ADR 0020 M5d, Q6d).
25. **T25 — Instance-administrator server-message powers follow membership and need no ladder position.** A member
    instance administrator without Administrator views previous versions and deletes another member's server
    message: both succeed. A non-member instance administrator attempting either is refused with `NotFound`, with
    no state change and no event. *Determinable* (ADM-4; ADM-6; ADR 0020 R6h).
26. **T26 — An instance administrator's direct-message read is audited.** A non-participant instance
    administrator reads a conversation between A and B: the read succeeds and exactly one record names the
    administrator, the conversation, the read action, and the time, with no conversation text. A's own read
    writes no administrator-audit record. A refused attempt is recorded with outcome "denied". *Determinable*
    (DM-2; AUD-1; AUD-2; ADR 0020 A18e).
27. **T27 — Administrator previous-version views are audited.** A server administrator reading an edited server
    message's versions, and an instance administrator reading an edited direct message's versions, each produce
    one record naming the administrator, the message, the view action, and the time, with no copied version;
    with the audit sink forced to fail, the view fails and returns no version (AUD-4). A refused non-administrator
    author receives no version. *Determinable* (MSG-2; AUD-1 to AUD-4).
28. **T28 — A server administrator's deletion of another member's server message is audited.** The message leaves
    the active store and one record names the administrator, the message, the delete action, and the time, with
    no body; with the audit sink forced to fail, the deletion fails and the message remains. *Determinable*
    (MSG-6; AUD-1 to AUD-4).
29. **T29 — Audit records copy no content or credential.** For each audited read or deletion, the record contains
    no message body, previous version, conversation text, password, session credential, or session digest.
    Each record holds exactly the ADR 0020 A18e fields. *Determinable* (AUD-2; A18e).
30. **T30 — Only the approved link schemes become navigable.** A body with `http`, `https`, and `mailto` links and
    `javascript:`, `data:`, and `vbscript:` links renders the first three navigable and each of the last three as
    its literal source text with no navigable target. *Determinable* (MSG-10; ADR 0020 M6b).
31. **T31 — The rendering policy covers direct messages and previous versions.** A direct message and a previous
    version each containing raw HTML and a disallowed-scheme link render with the HTML escaped, no disallowed
    link navigable, and no remote image loaded. *Determinable* (MSG-10; ADR 0020 M6e); renderer `D2`.
32. **T32 — A client that cannot resume resyncs over HTTP.** A client with no usable cursor for a channel and a
    conversation fetches each one's current messages over the read path, subscribes from the current end, and
    receives later events live. *Determinable* (RT-3; ADR 0020 M3a); other thresholds M2e.
33. **T33 — A server-administrator creator's private-channel access cannot be revoked.** A private channel whose
    creator counts as a server administrator — through Administrator in one case, through member
    instance-administrator authority without the position in the other — survives another administrator's revoke
    attempt: the creator still sees and sends. An ordinary Member creator, once revoked, no longer sees or sends.
    If the Administrator creator is then demoted while still a member, they keep management and the revoke now
    succeeds. *Determinable* (SRV-7; ADR 0020 R4d).
34. **T34 — Revalidation still catches a revocation the closure path missed.** With the revocation notification
    suppressed and an injected clock, the 30-second revalidation finds the session invalid and the connection
    stops being honoured. A session that only reaches its idle deadline is closed by the next revalidation, within
    30 seconds, with the revocation close code. *Determinable* (WS-8; ADR 0020 A23a).
35. **T35 — An audit record survives a process restart.** For an instance-administrator DM read, an administrator
    previous-version view, and a server-administrator deletion of another member's message, after the record is
    written and the process restarts, the record is present with actor, affected resource, action, and time and no
    content. *Determinable* (AUD-2 to AUD-5); the atomic mechanism is delegated (`03` R6k).
36. **T36 — An edit/delete race and the tombstone.** Two transactions on one message: when the delete commits first,
    the edit gets `NotFound` and writes nothing; when the edit commits first, the delete removes both versions. In
    both cases a content-free tombstone remains, readers see "Message deleted" with author and time, and the
    message identifier is never reissued. *Determinable* (ADR 0020 M4a, M4e, Q13e).
37. **T37 — Lost access ends the stream with `stream_ended` and is refused at subscribe.** A connected member
    removed from a private channel receives one `stream_ended` frame naming that stream and giving no reason, and
    keeps its other streams and connection; re-subscribing to that channel, or presenting its cursor after
    reconnect, is refused with `NotFound`. *Determinable* (ADR 0020 M5a, M5c, R6h).
38. **T38 — Markdown subset and body length.** A body of 4,000 code points is accepted and one of 4,001 refused with
    nothing written. Headings, tables, and reference-style links render as literal text; emphasis, strong, code,
    lists, blockquotes, inline links, and autolinks render; `![alt](https://x)` renders as a link labelled `alt`
    with no fetch, and `![alt](javascript:x)` renders inert; no code is highlighted; the stored body equals the
    submitted source. *Determinable* (ADR 0020 M6a, M6c, M6d, M6f, M6g).
39. **T39 — The ledger entry precedes the deletion commit.** A deletion appends and fsyncs its ledger entry (sequence,
    time, action, target identifiers, previous-entry SHA-256, no content) before commit; a forced transaction failure
    appends a cancellation; a simulated crash with a pending entry and a still-present target gets a cancellation at
    startup; a forced ledger write failure fails the deletion and the message remains. *Determinable* (ADR 0020
    M4b).

## Acceptance criteria

- [ ] Channel and direct messages are stored in PostgreSQL with author, stream, creation time, and initial
  version, readable by accounts that can see the channel or participate in the conversation and, for current DM
  contents, by an instance administrator; a member instance administrator reaches server content through
  membership, and a non-member gains none (ADM-6; DM-2).
- [ ] Each pair of accounts has exactly one reused conversation, and an account may message itself; no third
  account takes part; no blocking exists (DM-1; ADR 0020 Q12a, Q12b).
- [ ] Direct messages are unaffected by server membership changes (SRV-9).
- [ ] A message write, its version records, and its event commit together or not at all; a refused send, edit, or
  delete changes no state and writes no event (P4; RT-7).
- [ ] No event is delivered before commit, and a committed event survives a crash before dispatch (RT-1).
- [ ] Edits follow MSG-1: allowed strictly before creation plus 24 hours; at and after, `EditWindowExpired`, the UI
  hides the control, and nothing is written.
- [ ] Previous versions follow MSG-2 and MSG-3 with ADR 0020 Q16b's range, measurement start, and boundary.
- [ ] Deletion follows MSG-4, MSG-5, and ADR 0020 M4a, M4b, M4e, M4g (tombstone, ledger entry before commit, row
  lock); restore follows MSG-7 to MSG-9, MSG-12, and F9 (M4c, M4d, M4f, M4i).
- [ ] A member instance administrator without the Administrator position views server-message versions and deletes
  another member's server message; a non-member instance administrator is refused with `NotFound` (ADM-4; ADM-6;
  ADR 0020 R6h).
- [ ] Each administrator previous-version view, each deletion of another member's server message, and each
  instance-administrator DM view produces a durable, content-free record written with the action, and the action
  fails if the record cannot be written (AUD-1 to AUD-5; fields ADR 0020 A18e); users see the R6e notice.
- [ ] A server administrator can delete another member's server message; no administrator edits another account's
  message and instance administrators do not delete DMs (ADR 0020 Q13c, Q13d).
- [ ] Channel visibility and sending follow SRV-4 to SRV-7, including the non-revocable administrator creator.
- [ ] Every delivered event is authorized immediately before delivery; a subscription check is not the only gate
  (RT-5).
- [ ] Lost access stops that resource's delivery while the connection and unrelated DMs continue, and never closes
  the connection (RT-6; WS-9); the client gets `stream_ended`, subscriptions and reconnects are checked, and no
  timing bound or retraction is claimed (ADR 0020 M5a to M5c).
- [ ] A revoked or ended session closes every connection it authenticates straight away, without retraction, an
  expired one closes at the next revalidation, and the 30-second revalidation remains the safety net (WS-8; A23a).
- [ ] The handshake follows WS-1 to WS-7; no credential appears in a URL, referrer-leaking location, or log
  (AUTH-5).
- [ ] Message history remains readable after an event-log purge, which runs at the 7-day default; retention does
  not delete messages (P10; ADR 0020 M3a).
- [ ] Ordering follows RT-2: no component treats a global sequence, identity value, timestamp, or `event_id` as a
  commit order or watermark; `D1` is chosen and recorded.
- [ ] Delivery is at-least-once with `event_id` deduplication and HTTP resync (RT-3), with the M1a streams,
  client-held cursors (M2a), and overflow closing with "resync required" (M2c).
- [ ] No event row carries a body (RT-4); event-log rows in backups follow backup retention (ADR 0020 M3c).
- [ ] Rendering satisfies MSG-10 and ADR 0020 M6a to M6g for every body, including DMs and previous versions, on the
  frontend from stored source text; `D2` is chosen and recorded.
- [ ] No presence, typing, read-receipt, reaction, thread, user-mention, upload, voice, video, or federation feature
  is introduced by this area (ADR 0020 Q14g).

## Out of scope

- Registration, sign-in, sessions, session lifetime, cookie name and expiry, CSRF, and origin configuration
  (area 2; A1, A21, A22, A23).
- The role catalogue, permission names, appointment, demotion, overrides, private-channel authorization details,
  and the default for unmentioned actions (area 3; R1 to R6).
- HTTP paths, status codes, error payloads, WebSocket frame formats, generated types, and the transport form of
  `EditWindowExpired` (area 5).
- Packaging, configuration keys and defaults, topology, backup tooling and schedules, operational log retention,
  and audit storage, retention, and readers (area 6).
- The DM-access notice's implementation (ADR 0020 R6e; area 3).
- Frontend extension points and whether extensions add or consume events (area 7).
- Federation protocol, discovery, identity mapping, and cross-instance delivery (area 8).
- File uploads, voice, video, horizontal scaling, runtime plugins, and GitLab SSO (ARCH-6; ARCH-7).
- Presence, typing indicators, read receipts, reactions, threads, mentions, search, notifications, and push (ADR
  0020 Q14g).
- Last-read position storage and display (ADR 0020 Q12c; areas 1 and 5).
- Account deactivation and deletion; a deleted account's messages stay, attributed to "Deleted account" (ADR 0020
  Q15a, Q15b; area 1).
- Channel and server rename and deletion rules (ADR 0020 Q5c, Q9c; area 1), beyond the message deletion and ledger
  entry P11 states.
- Agent runs and tools (`09-backend-agents.md`).

## Open questions

Answered by ADR 0016: M2's delivery guarantee (RT-3: at-least-once with `event_id` deduplication); M2's
expired-cursor outcome (RT-3: resync over HTTP); M5's retraction of delivered content (RT-6: not retracted); M5's
DM continuity (RT-6); M1's counter serialization and rolled-back counters (`D1`, RT-2 and DOC-2).

Answered by ADR 0020: M1a, M1b, M2a, M2c, M2f, M3a–M3d, M4a–M4g, M4i, M5a–M5d, M6a–M6g. No question in this area
needs the user.

### Delegated to the implementer (DOC-2)

- **D1** — Per-stream counter serialization and rolled-back-counter treatment; must keep a lower counter
  committing before a higher one in a stream (RT-2).
- **D2** — Maintained sanitizer or allowlist renderer and version; must satisfy every MSG-10 property and receive
  security updates.

### Delegated by ADR 0017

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
  constraint: MSG-8 steps 2–5 complete before exposure, in ADR 0020 M4d's order.
- **M5e** — Whether to add push invalidation or cache eviction beyond the delivery check; constraint: the RT-5
  check stays the gate, and nothing is described as a timing bound (ADR 0020 M5b approves none).
- **M6h** — Renderer proof tests beyond T23, T30, and T31; constraint: they exercise every MSG-10 property.

## Dev plan

Stages are provisional. Implementation starts only when the user asks (DOC-1), and promotion to `active` follows
`docs/README.md`.

1. **Message and event model.** Content containers, one reused conversation per pair including self-conversations
   (Q12a, Q12b), message and version records, the P2 envelope, P3 lifecycle events, and the P4 atomic write path.
2. **Stream order and commit semantics.** RT-2: one stream per channel and per conversation, plus the per-server
   control and per-account streams (M1a), an explicit counter rather than a database sequence, no cross-stream
   claim, and the concurrent-commit tests. `D1` chosen and recorded.
3. **Dispatcher and live fan-out.** The in-process dispatcher, post-commit wake-up and safety-net read, per-stream
   read order, bounded queues closing with "resync required" on overflow (M2c), RT-5 delivery-time authorization
   with subscribe and reconnect checks (M5a), and RT-3 delivery. M2b, M2d, M2h delegated.
4. **Replay, cursors, and resync.** The client-held `(stream, sequence)` cursor (M2a), retained-event replay, RT-3
   resync, and `ReplayUnavailable`. M2e delegated.
5. **Retention and the active-store boundary.** MSG-3 version retention (Q16b), the 7-day event-log purge (M3a to
   M3d), and the rule that a purge deletes no message.
6. **Deletion and restore.** MSG-4 deletion with the M4a tombstone, the RT-4 content-free event, the M4e row lock,
   the M4b ledger written before commit, and the F9 restore mode with its six ordered steps, receipt, audit, and
   MSG-12 account lock. Administrator deletion of another member's message writes the AUD-1 to AUD-5 record.
7. **Live authorization enforcement with area 3.** RT-5 and RT-6 resource filtering with `stream_ended` that never
   closes the socket (M5c); WS-8 immediate closure on revocation, A23a expiry closure, and the 30-second safety net;
   A23b to A23d delegated.
8. **Markdown and rendering.** MSG-10 with M6a to M6g on the frontend from stored source text, for every rendered
   body including DMs and previous versions; `D2` chosen and recorded.
9. **Administrator audit records and the direct-message access notice.** Durable, content-free A18e records written
   with each AUD-1 action this area owns (DM view, previous-version view, administrator deletion), including denied
   attempts, the action failing if the record cannot be written, and the R6e notice. R6k delegated.
10. **Integration and acceptance.** The session-cookie handshake and origin checks (A22a to A22c), F10, the
    30-second safety net, SRV-7's creator rule with R4d, ADM-6 authority, the end-to-end flows, and T1 to T39.
    This pass does not itself authorize implementation.
