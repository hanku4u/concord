---
status: proposed
description: Specifies first-release messaging and real-time delivery for channels and 1:1 direct messages, including the transactional event log, ordering, replay, retention, deletion boundaries, the prompt closure of a revoked session's connection beside resource-level filtering, durable audited administrator read and deletion paths, the independently protected and verifiable deletion ledger, safe Markdown rendering, and the authorization interface with roles and permissions, applying ADR 0020's answers and ADR 0021's ledger, restore, and channel-deletion corrections, and recording what is delegated to the implementer.
---

# 04 Messaging and real-time delivery

## Purpose

Area 4 of the planned specification set. It defines how a message is written, stored, edited, and deleted in a
server channel or a 1:1 direct-message conversation; how a committed change becomes a real-time event; how events
are ordered, delivered, replayed, and retained; where delivery meets the authorization decisions of
`03-roles-and-permissions.md`; and how bodies are rendered. Decisions are cited by their ADR 0016 IDs and not
restated. It builds on `01-product-domain.md`, `02-authentication-and-sessions.md`, and
`03-roles-and-permissions.md`. It authorizes no implementation (DOC-1). ADR 0020 answers every question this
area raised, and ADR 0021 corrects its ledger and restore mechanisms; a delegated choice needs no user answer
but must still be made and recorded.

Marking: **Confirmed** cites an ADR 0016 ID or another spec. **Proposed** (`P<n>`) is this document's design, not
approved policy. `M<n>`, `Q<n>`, `A<n>`, and `R<n>` are question IDs of `04`, `01`, `02`, and `03`, answered by ADR
0020 and cited as "ADR 0020 M2a". **Delegated** (`D<n>`) is an implementer choice under DOC-2.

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
| **Deletion ledger** | The durable record outside the restored database that lets a restore reapply changes made after a backup: message, channel, server, and account deletion, password changes, operator deactivation and reactivation, instance-administrator grants and revokes, and removing an agent from a channel (MSG-7, MSG-8, MSG-12, MSG-13; ADR 0021 AG15). Format and contents are ADR 0020 M4b; write order, commit markers, cancellation, anchoring, verification, and restore-required mode are ADR 0021 (P15a, P15b); storage, the writer, and its lock are `06` P53 and P56. |
| **Ledgered action** | A state change that writes a ledger entry in its transaction (MSG-7, MSG-12, MSG-13). This area owns message and channel deletion; area 1 owns server and account deletion, area 2 password changes, deactivation, and instance-administrator grants; area 3 agent removal from a channel (ADR 0021 AG15). |
| **Pending entry** | The trailing ledger entry that has neither a commit marker nor a cancellation; at most one exists at a time (ADR 0021; `06` P53). |
| **Anchor** | The ledger head sequence and head hash recorded in the database by every ledgered transaction, plus the genesis anchor `concord setup` writes (ADR 0021). |
| **Transient frame** | A server-to-client WebSocket frame that is not an event: no event row, no stream sequence, no replay (P20). |
| **Delegated choice** | An implementer decision under DOC-2. This area has four: `D1` to `D4`. |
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
  MSG-12 password-change entries in the ledger and account lock on restore; MSG-13 wider ledger scope, with write
  order, cancellation, anchoring, and restore-required mode per ADR 0021; AGT-20 external service destinations outside
  the deletion guarantee like MSG-11.

### Channels, direct messages, and authorization

- SRV-4 to SRV-9 channel visibility, private channels, creator rule, grants, membership retention; ADM-4
  administrator powers; ADM-6 membership-conditioned instance-administrator status; ADM-13 status loss filters
  events; DM-1 open 1:1 conversations; DM-2 audited administrator DM view and disclosure; AGT-12 agent-reply
  deletion by an administrator or the tagging user; AGT-14 and AGT-18 transient agent signals (`09`).

### Real-time events and delivery

- RT-1 transactional event; RT-2 per-stream counter, no cross-stream order; RT-3 at-least-once, dedup, HTTP
  resync; RT-4 body-free events; RT-5 delivery-time authorization; RT-6 lost access filters the resource; RT-7
  unauthorized send writes nothing.

### WebSocket authentication and sessions

- WS-1 handshake-time authentication; WS-2 session cookie, no ticket; WS-3 to WS-7 origin rules; WS-8 30-second
  revalidation and immediate closure on revocation; WS-9 session versus authorization events; AUTH-2 revoked
  session authenticates nothing; AUTH-5 no credential in URLs; AUTH-11 and AUTH-12 sources of session revocation.

### Audit, contract, and process

- AUD-1 to AUD-5 audited actions, content-free fields, durability, written with the action, stored in PostgreSQL;
  API-2 additive `/api/v1`; API-3 opaque cursors, per-stream resume position; EXT-3 extensions cannot bypass
  rendering or authorization; DOC-1; DOC-2 delegation.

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
| Retention | MSG-3, MSG-5 | Event log is not the archive (P10a–P10c) | 7-day event log, uniform, purges logged (M3a–M3d); Q16b |
| Deletion and restore | MSG-4 to MSG-9, MSG-12, MSG-13, RT-4 | Content-free deletion event (P11a); ledgered write order (P15a, P15b); channel deletion (P21); cursors across restore (P19) | Tombstone, ledger, restore mode (M4a, M4d–M4g, M4i); ledger write order, commit markers, cancellation, anchoring, verification, restore-required mode (ADR 0021); Q9c revised; `D3`, `D4` |
| Authorization | RT-5, RT-6, RT-7, WS-9 | Subscription check beside the delivery gate; control events authorized against their subject (P16); dequeue-time check (P17); `stream_ended` trigger (P18) | Subscribe and reconnect checks, no timing bound, `stream_ended` (M5a–M5c); R6h |
| Agent signals | AGT-14, AGT-18 | Transient frames outside the event log (P20) | `09-backend-agents.md` P14, P19 |
| Agent messages and assignment | AGT-3, AGT-9, AGT-10, AGT-12, AGT-13, AGT-18 | Agent replies as channel messages (P22); assignment control events (P3); run requests and the disclosure check in the write transaction (P4) | `09-backend-agents.md` P4, P7, P11, P13, P16 |
| WebSocket session | WS-1 to WS-8 | HTTP writes, WebSocket server-to-client events (P13) | Origins A22a–c; expiry-only case A23a; A23b–d delegated |
| Revoked or ended session | WS-8, WS-9 | None | A23a; A23b–d delegated |
| Administrator content access | MSG-2, MSG-6, DM-2, AUD-1 to AUD-5 | None | No live DM events (M5d); DM view by naming both accounts (Q6d); A18c–e; R6k is one PostgreSQL transaction |
| Private channel access | SRV-5 to SRV-8 | None | R4d, R4e |
| Markdown | MSG-10 | Store source text, never rendered HTML (P14a) | Subset, display, frontend rendering (M6a–M6f); `D2` renderer |

No implementation may claim any sanitizer is correct beyond its tests.

### Delegated engineering choices

Each choice is the implementer's under DOC-2, must satisfy its constraint, and is recorded with the
implementation's pinned dependencies. No M question below may be reclassified as delegated.

| # | Choice | Constraint it must satisfy | Record |
| --- | --- | --- | --- |
| D1 | How the per-stream counter is serialized against concurrent appends — a lock on the stream's control row, a counter row, a single global append lock, or another scheme — and how a rolled-back counter is treated | A lower counter value always committed before a higher one in the same stream; no order claimed across streams | RT-2; DOC-2. Chosen at stage 2: a counter row per stream (`streams`), locked `FOR UPDATE` and incremented in the writing transaction, so a rollback restores it and leaves no hole. |
| D2 | The maintained sanitizer or allowlist renderer and its exact version | Every MSG-10 property, including receiving security updates | MSG-10; DOC-2. Chosen at stage 8: `markdown-it` 15.0.3, pinned exactly in `frontend/package.json`, as a parser only: its CommonMark preset with HTML, headings, reference definitions, and indented code disabled, thematic breaks shown as their source line, and a link check that admits only MSG-10's schemes, and its tokens turned into Vue nodes, never an HTML string (`frontend/src/render.ts`). Security updates arrive as a version bump with this row updated. |
| D3 | How this area's ledgered transactions call the shared ledger writer. Sequence serialization (one exclusive OS lock file for every writer), commit markers, and unknown-commit-outcome handling are no longer this area's choice: they follow ADR 0021 as `06` P53 and P56 specify (P15a) | ADR 0021 write order and commit markers; no cancellation unless rollback is certain; no "target still exists" check | MSG-13; ADR 0021; `06` P53, P56; DOC-2 |
| D4 | How a cursor names the restore epoch it belongs to (proposed: an epoch identifier inside the opaque cursor, API-3) | A cursor from before a restore, or ahead of its stream's head, is never used for replay (P19) | RT-3; API-3; DOC-2 |

## Model

### Streams and content containers

- **P1a — A channel and a direct-message conversation are the content containers and the ordering streams
  (confirmed, RT-2).** A message belongs to exactly one channel or one conversation. A conversation is 1:1; group
  conversations are not in the first release.
- **P1b — One conversation per pair, reused (ADR 0020 Q12a).** An account may also hold a conversation with
  itself (Q12b). The stream is the conversation record.
- **P1c — The event log is not the message archive.** Current messages, previous versions, and their retention
  live in the active store. Purging the log must not delete messages, and deleting a message must not be assumed
  to purge the log (ADR 0020 M3a, M4g).
- **P1d — Authorization changes are control events, not message-stream events.** A membership, role, or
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
| `stream_kind` | `channel` or `conversation` for message events; server control or account for the M1a streams (P1d). |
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
| `message.created` | message identifier, channel or conversation identifier, author (an account, or an agent for an agent reply, P22), creation time, stream sequence, and for an agent reply its reply link (P22) |
| `message.edited` | message identifier, editor, edit time, stream sequence |
| `message.deleted` | message identifier, actor, deletion time, stream sequence |

Exact wire field names belong to area 5.

**P3 — Access-control and list events.** Membership, role, private-channel grant, server-recovery, channel-creation,
channel-deletion, and agent-assignment (`agent.assigned`, `agent.unassigned`; `09` P4) changes are control events on the
server's control stream. An assignment event never takes a message stream's counter, and the startup removal of an agent
no longer in the build (`09` P21) writes `agent.unassigned` with no actor account. Conversation creation is not
server-scoped: its event goes on each participant's account stream (one event for a self-conversation), beside session
and notice events (ADR 0020 M1a). Every control and personal event is authorized against its subject before delivery
(P16). Names and payloads are area 3's and area 5's.

**P3 — Event names are logical.** Wire names, JSON shapes, and generated types belong to area 5. An unknown
`event_type` or higher `event_version` must be ignorable by a client without losing the rest of the stream; the
exact client rule is M2g.

**P22 — Agent replies are channel messages (proposed; AGT-9, AGT-12, AGT-18).** An agent reply goes through this
area's write path like any channel message (P4, P5): it takes the next stream counter in its channel and emits
`message.created`. When it is posted and which checks replace the sender check are `09` P11; its author and reply
link are represented as `05` P32 states; it is never edited (`09` P13), and its deletion follows F4.

### Atomic write rule

**P4 — A state change and its event commit or roll back together.** The message, its version rows, and the event
row are written in one transaction. Any failure rolls back all of it: no message without its event, no event
without its message, and no event for a refused action. A refusal returns an error and changes no state (`03`, "A
denied action changes no state").

**P4 — A tagging message's run requests and disclosure check share its transaction (`09` P6, P7, P16).** The
`09` P16 disclosure gate runs inside the message's write transaction, and the `09` P7 run requests are written in
it beside the message, its version, and its event, so a refusal or rollback leaves none of them. No run executes
inside the transaction.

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
connections (P16, P17). Its read position is in memory only; on restart it rebuilds or clients resync, because
PostgreSQL is the source of truth.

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

**P9 — Replay is best effort within retention.** If the position is older than the retained log, or the cursor fails
P19, the server refuses replay with the proposed domain error `ReplayUnavailable` and the client resyncs. A stream
that no longer exists is refused like one the caller cannot see, with `NotFound` (R6h). The server may also choose
resync when the backlog is too large (M2e).

**P9 — Resync is over HTTP, not the event log (confirmed, RT-3).** The client fetches current messages and state
through the normal read path, then subscribes from the current end. Endpoints are area 5's.

**P9 — Duplicates at the replay/live boundary are expected** and harmless under P8. The handoff order is M2b.

**P19 — A cursor never outlives a restore or runs ahead of its stream (proposed).** A restore rolls stream counters
back to the backup point, so a client's cursor may name a counter that has not been reached, or will be reused by a
different event. The server refuses replay with `ReplayUnavailable` when a cursor's sequence is above its stream's
committed head, or when the cursor carries a restore epoch other than the current one; the restore sets a new epoch
before exposure (part of M4h's invalidation step). The client then resyncs (RT-3). The epoch's encoding is `D4`.

### Retention and the active store

**P10a — Message history and event-log retention are separate.** Messages persist until deleted (SRV-9); previous
versions follow MSG-3; event-log rows are kept 7 days, configurable to at least 1 day, the same for every event
type (ADR 0020 M3a, M3b). Purging the log does not purge messages; old content comes over HTTP, not replay. Purges
are logged operationally, not audited (M3d).

**P10b — Retention must not defeat the no-loss property.** A purge that removes an event before the delivery path
can observe it would break RT-1 and RT-3. A client whose cursor is older than retention resyncs over HTTP (ADR 0020
M3a); the log is never unbounded.

**P10c — Backups are not the event log.** Database backups include event-log rows (RT-8), which follow backup
retention and carry no body (ADR 0020 M3c). A backup is never a replay source for clients.

### Deletion and restore boundary

**P11a — Deletion removes content from the active store and emits a content-free event.** Current content and all
version rows are removed (MSG-4); `message.deleted` carries the message identifier, stream, actor, and time (RT-4). A
content-free tombstone remains: identifier, stream, counter, author (an account, or the agent for an agent reply, `09`
P13), creation and deletion times, and who deleted it — the author, an administrator, or, for an agent reply, the
tagging user (AGT-12; the third value extends M4a's field, delegated, DOC-2) — kept as long as its channel or
conversation. The client shows the "Message deleted" placeholder with author and time from it (ADR 0020 M4a, Q13e).
Message identifiers are never reused (M4e).

**P11b — The frontend keeps bodies only in memory (decided, ADR 0020 Q16f).** No body is written to persistent
browser storage, and a deleted message's body is dropped as soon as the client receives `message.deleted` or
resyncs. There are no database replicas (ARCH-2).

**P11c — Message bodies are never written into the event log (confirmed, RT-4).** Clients obtain bodies from the
active store or their own submitted value, so deletion never rewrites immutable rows and replay is never a content
archive.

**P11d — The deletion and restore obligation is limited to what is approved.** This document does not guarantee
that event-log backups, replicas, or client caches hold no deleted content. It applies MSG-7, MSG-8, and MSG-12 as
ADR 0020 M4a and M4d to M4g and ADR 0021 specify (P15a, P15b, F9). Deleting a server deletes every message in it under
MSG-4 and records the deletion in the ledger (Q5c); deleting a channel does the same for that channel (P21). Content
sent to an external model provider or external service destination is outside the guarantee (MSG-11, AGT-20). A
replayed `message.created` never resurrects a deleted body; the active store's deletion state governs (RT-4).

**P15a — Ledgered write order (decided, ADR 0021; replaces ADR 0020 M4b's write order and cancellation rules).**
Every ledgered action this area owns (message deletion, channel deletion) runs in one transaction in this order,
holding the ledger writer's exclusive OS lock file (`06` P56) from step 3 until the commit marker is written; the
same lock serializes the backend, every `concord` command, `concord ledger prune`, and `concord restore`:
1. take the message or channel row lock (M4e) and authorize against current state (RT-7, `03`);
2. validate, remove the body and versions (or the channel's messages, P21), and write the tombstone, the event, and
   any AUD-1 audit record (AUD-4);
3. take the writer lock, re-read the ledger tail, take the next ledger sequence, and record it, with the new head
   sequence and head hash (the anchor), in the database in the same transaction (`D3`);
4. append the entry and wait for durable acknowledgement — an fsync for a file, or a confirmed write for write-once
   object storage (M4b's location rule);
5. commit;
6. append a commit marker for that sequence, then release the lock (ADR 0021 commit markers).

All authorization and validation finish before step 4, so a refused action writes no entry. A failed step 4 fails the
action with `DeletionLedgerUnavailable` (area 6) and nothing commits. Because writes are serialized, at most one entry
is pending at a time: the trailing entry with neither a commit marker nor a cancellation. A cancellation entry is
appended only when rollback is certain: the database reported the rollback, or it is confirmed not to hold the entry's
sequence. A commit whose outcome is unknown (for example, a connection lost during `COMMIT`) gets no cancellation: the
writer keeps the lock, so the backend admits no further ledgered write until the entry is resolved; it re-reads on a
fresh connection whether the database holds that sequence and appends the commit marker or the cancellation
accordingly; if it cannot read the database, the backend stops and startup resolves the entry (`06` P53). At startup
the pending entry, if any, is resolved the same way: if the database holds its sequence it gets a commit marker,
otherwise a cancellation; when the database's state cannot be matched to the ledger, the backend enters
restore-required mode instead (`06` P53, P55). No resolution ever checks whether a target still exists. A cancellation
or commit marker naming any entry other than the pending one is not accepted: verification ignores it, applies the
entry, and reports it, so a committed entry is never cancelled. The same rules govern every other area's ledgered
action (area 1, area 2, area 3, area 6). One residual risk remains, owned by area 6: a crash after commit but before
the commit marker, followed by a manual `pg_restore` of a backup taken at that entry's predecessor, makes the entry
look aborted, so every restore must go through `concord restore` (`06` Risk 1).

**P15b — Anchoring and prune (decided, ADR 0021; replaces ADR 0020 M4c's periodic anchoring).** Anchoring is per
ledgered transaction (P15a step 3), not periodic, and `concord setup` writes the genesis anchor, so every backup names
the exact sequence its restore reapplies from. `concord ledger prune` keeps the newest entry older than its cutoff
(backup retention plus 7 days) and every entry after it, so every anchor a retained backup could carry survives a
quiet period (ADR 0021); mechanism `06` P53.

**P21 — Deleting a channel (decided, ADR 0021 Q9c revised; who may delete is ADR 0020 Q9c).** One transaction, in the
P15a order, deletes every message in the channel under MSG-4 (their versions and tombstones go with the channel,
since a tombstone lasts only as long as its channel, M4a), removes the channel's agent assignments and private-channel
grants, writes the channel-deletion control event (P16), writes the A18a audit record (R6o), and writes one ledger
entry naming the channel (MSG-13). The last channel cannot be deleted (SRV-2). Connections subscribed to the channel
receive `stream_ended` (P18), and its event-log rows expire with normal retention (M4g). A restore's reapply deletes
every message in that channel and the channel itself.

### Authorization boundary

**Delivery-time authorization (confirmed, RT-5; formerly P12a).** The dispatcher authorizes each event against
current state immediately before sending it, using `03`'s decision. A subscription check may exist but is never
the only gate. Lost access stops that resource's events while the connection and every unaffected stream,
including unrelated direct messages, continue (RT-6). Authorization is also checked at subscribe and reconnect,
so access already lost is refused early; the RT-5 check stays the gate (ADR 0020 M5a). Results are never cached
(R6j).

**P16 — Control and personal events are authorized against their subject (proposed; RT-5, SRV-5).** A control event is
not delivered to every connection on the server's control stream. Each is checked against current state for its subject:
an event about the server or a non-private channel goes to current members of the server; an event about a private
channel (creation, grant change, creator revocation or restoration, agent assignment, deletion) goes only to accounts
that can see that channel at delivery, which for a deleted private channel means only current member server
administrators; an account that has just lost access learns it only through `stream_ended` (P18), never through the
event's membership details. A personal event goes only to its account's connections. An account that may not see the
subject receives nothing, so neither a private channel's existence nor its members leak (R6h).

**P17 — The RT-5 check runs when the event leaves the queue (proposed).** An event is authorized when it is taken
from a connection's queue to be written to that socket, not when it is enqueued, so a queue wait cannot carry an
event past a revocation. To bound query load the dispatcher may run one recipients query per event — the accounts
currently authorized for its subject — and apply its result to the writes performed in that same dispatch step; a
write that happens after a later queue wait re-evaluates. A result never outlives its dispatch step, so it is not
a cache (R6j) (delegated, DOC-2).

**P18 — Processing a control event re-evaluates subscriptions (proposed; ADR 0020 M5c).** When the dispatcher
processes a membership, role, grant, administrator-status, or channel-deletion control event, it re-checks every
subscription of the affected accounts (every account on the server for a role or status change) against current
state, and sends `stream_ended` for each subscribed stream no longer authorized, without waiting for that stream's
next event. A stream ends once per subscription; the connection and other streams continue (RT-6).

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

**P13 — Writes use HTTP; WebSockets carry server-to-client events (decided, ADR 0020 M2f).** Send, edit, and delete
are HTTP requests, so authorization, CSRF, error reporting, and idempotency stay on one path (area 2; area 5). The
WebSocket is not a second write path, so a refused write cannot arrive as a protocol error on an open channel.
Endpoints and payloads are area 5's. The WebSocket carries delivery, subscriptions, and transient frames only.

**P20 — Agent signals are transient frames outside the event log (proposed; AGT-14, AGT-18; `09` P14, P19).**
`agent.working`, and `agent.idle`, the frame that clears it when the run ends, travel on the channel's delivery path
to connections whose account can see the channel, and `agent.failed` on the tagging user's account delivery path to
that account's connections only. None writes an event row, takes a stream sequence, advances a cursor, or is
replayed or resynced; a frame missed while disconnected is lost. Each is authorized at send time like an event
(RT-5, P17) and carries no message content.

### Markdown boundary

**P14a — Store the body as submitted source text, never as rendered HTML (decided, ADR 0020 M6f).** The frontend
renders with the pinned renderer (M6e). Storing rendered HTML would make every sanitization fix a data migration
and let a stored payload bypass a later policy. A body is at most 4,000 code points, else `MessageTooLong` (M6g;
`01`).

**P14b — The rendering policy is MSG-10 with ADR 0020 M6a to M6d.** CommonMark emphasis, strong, inline and fenced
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
3. The server validates the body (at most 4,000 code points, else `MessageTooLong`, ADR 0020 M6g), and writes the
   source text, its initial version, and `message.created` in one transaction (P4), assigning the stream sequence
   under P5. A message that tags assigned agents also gets the disclosure check and its run requests in that
   transaction (P4; `09` P7, P16).
4. After commit, the dispatcher reads the event (RT-1) and authorizes each delivery immediately before sending
   (RT-5).
5. The sender receives the HTTP response; a duplicate arriving on its WebSocket is deduplicated by `event_id` (P8).
6. If the process crashes between commit and send, the event remains in PostgreSQL; a restarted dispatcher or a
   client replaying from its own cursor or resyncing recovers it (ADR 0020 M2a).

### F2 — Send a direct message

1. A signed-in account sends to a 1:1 conversation; the server checks participation. A third account cannot take
   part (`NotFound`); an instance administrator may only view current contents (DM-2), with no further powers (ADR
   0020 Q6d). A participant who has not acknowledged the DM-access notice is refused with
   `DirectMessageNoticeNotAcknowledged` (`03`; ADR 0020 R6e), and nothing is written.
2. The pair's one conversation is reused, or created on first use; an account may message itself (ADR 0020 Q12a,
   Q12b). The stream is the conversation record. Creation writes a conversation-creation event on each
   participant's account stream, never on a server control stream (P3).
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

1. The author, a server administrator deleting another member's server message (MSG-6; a member instance
   administrator counts, ADR 0020 R6m), or the tagging user deleting an agent's reply (AGT-12) requests deletion.
   No administrator edits another account's message, and instance administrators do not delete DMs (Q13c, Q13d).
2. In one transaction, in the P15a order: lock the message row (M4e) and authorize; remove the current body and all
   versions; leave the M4a tombstone recording who deleted it (P11a); write `message.deleted` (P4, RT-4); write the
   AUD-1 to AUD-5 record when an administrator deletes another member's message (a tagging user's deletion is not
   in the A18a set); record the ledger sequence and anchor; append the entry with durable acknowledgement; commit.
   A refusal writes no entry. A cancellation is appended only when rollback is certain; an unknown commit outcome
   is resolved by sequence, never by checking the message (P15a).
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
4. If the cursor is too old, unknown, ahead of its stream's head, from an earlier restore epoch (P19), or the
   backlog too large, the server tells the client to resync over HTTP and subscribe from the current end (RT-3). A
   cursor older than the 7-day retention always triggers it (ADR 0020 M3a); other thresholds are M2e.
5. Re-authorization uses current state (RT-5); a stream the client loses later ends with `stream_ended` (M5c).

### F6 — Backend restart or crash

1. The process stops with committed events in PostgreSQL; the in-memory dispatcher position is lost. On start,
   before serving traffic, the backend compares the ledger's committed tail with the database's anchor and checks
   the restore-in-progress flag (in the database and beside the ledger). If the ledger is ahead or the flag is set,
   it enters restore-required mode: `503` with `RestoreRequired` to all user traffic and not-ready until `concord
   restore` completes (ADR 0021; the full list of conditions is `06` P55). Otherwise it resolves the pending entry,
   if any (at most one: the trailing entry with neither a commit marker nor a cancellation), by its sequence (P15a).
   A database with no anchor whose ledger holds no committed entry (only pending or cancelled genesis entries) is an
   interrupted setup, not a restore case: the backend refuses with `SetupRequired` and the next `concord setup`
   cancels any pending genesis entry (ADR 0021; `06` P55).
2. On restart the dispatcher reads the committed log again (RT-1). It does not replay the whole log to every
   client; clients reconnect and use F5.
3. Connected clients reconnect and re-authenticate. Their client-held cursors stay valid within retention; the
   server holds none (ADR 0020 M2a).
4. If the dispatcher cannot reach PostgreSQL it retries and reports lag; the client-visible failure is area 5's.

### F7 — Membership, role, or private-channel access changes while connected

1. The change commits under area 3's rules and produces a control event on the server's control stream, with no
   order promised against message events (P3; ADR 0020 M1a). The event reaches only accounts that may see its
   subject (P16), and processing it re-evaluates affected subscriptions (P18).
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
   traffic with `503`; running the command with database access is the authorization (ADR 0020 M4d, M4f). The
   restore-in-progress flag is set in the database and beside the ledger, so a crash or a manual `pg_restore` still
   starts in restore-required mode (ADR 0021; F6). A pending ledger entry is resolved against the live database
   before loading; when the live database cannot be reached, it is treated as committed and reapplied, so content is
   deleted rather than revealed (ADR 0021; `06` P43).
2. In order, with no user write in between (M4d): verify the ledger chain and that the restored database's anchor
   appears in it; reapply every entry after the anchored sequence — message, channel, and server deletions,
   account deletion, deactivation and reactivation, instance-administrator grants and revokes, and agent removals
   from a channel (MSG-13; ADR 0021 AG15); enforce
   edit-history retention; invalidate every session and invitation and set a new restore epoch (P19); lock every
   account whose password changed after the backup (MSG-12); verify the result (ADR 0021): the hash chain, the
   anchor in the chain, every reapplied target in its post-action state (a message has no content, an account is
   deleted, locked, or deactivated, an authority is removed), and every pending entry resolved. A tombstone or a
   deleted account's row is a target in its post-action state, not a failure.
3. Any failed step exposes nothing (MSG-8): the flags stay set and the deployment answers `RestoreRequired` until a
   later `concord restore` succeeds, with `DeletionLedgerUnavailable` or the verification failure area 6 names.
   Mechanics of retention and invalidation are M4h.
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
| `ReplayUnavailable` | A cursor is older than retained events, ahead of its stream's committed head, from an earlier restore epoch (P19), or beyond the backlog threshold | Proposed name (M2e, delegated) |
| `NotFound` | The caller cannot see the message, channel, private channel, or conversation it reads, sends to, subscribes to, edits, or deletes, including a non-member acting on a server; also an edit whose message was deleted first | Decided (ADR 0020 R6h, M4e) |
| `Forbidden` | The caller can see the message but may not edit or delete it (a non-author, or an administrator without the power) | Decided (ADR 0020 R6h) |
| `MessageTooLong` | A body exceeds 4,000 code points; nothing is written | Decided (`01`; ADR 0020 M6g, Q14a). Raw HTML is escaped, not rejected (MSG-10) |
| Event-log write failure | The event cannot be written in the message transaction | The mutation fails as a whole; transport is area 5's |
| `DeletionLedgerUnavailable` | A ledgered action's entry cannot be appended with durable acknowledgement before commit, or a restore cannot read the ledger | The action fails and nothing commits; a restore stays in restore mode (`06`; P15a; ADR 0021) |
| `AuditWriteFailed` | The audit record for an AUD-1 action cannot be written | The action fails, changes no state, and reports it (AUD-4); name chosen by `03` (R6i); transport area 5's |
| `DirectMessageNoticeNotAcknowledged` | A DM send by a participant who has not acknowledged the DM-access notice; nothing is written | Name chosen by `03` (ADR 0020 R6e); transport area 5's |
| `AgentDisclosureNotAcknowledged` | A channel send tags an assigned external agent whose current notice its author has not acknowledged; nothing is written | Owned by `09` (P16); raised in this area's write transaction (P4) |
| `AgentReplyNotEditable` | An edit of an agent reply is attempted | Owned by `09` (AGT-12; P13) |
| Delivery backlog overflow | A connection's queue exceeds its bound | Connection closed with a "resync required" close code (ADR 0020 M2c); code value area 5 |
| `stream_ended` frame | A connection loses access to one stream | Not an error: names the stream, gives no reason; connection stays open (ADR 0020 M5c) |
| Connection closed on session revocation or expiry | The session authenticating an open connection is revoked, ends, or expires | Not an error identifier: closed immediately on revocation, at revalidation on expiry, same close code (WS-8; A23a); value delegated (A23c) |
| `RestoreInProgress` | Any user HTTP or WebSocket request while `concord restore` runs (restore mode) | `503`, not-ready (ADR 0020 M4d; `06`) |
| `RestoreRequired` | Any user HTTP or WebSocket request after a start that found the ledger ahead of the database's anchor, the restore-in-progress flag set, or another `06` P55 condition, or after a failed restore | `503`, not-ready, until `concord restore` succeeds (ADR 0021; `06` P55) |

A refused send, edit, or delete changes no state and writes no event; a failed event insert rolls back the state
change. An error must not disclose a message, channel, or conversation the account cannot see (R6h).

## Configuration

This document names no configuration key; area 6 owns the configuration surface. Defaults:

| Setting | Default and range | Source |
| --- | --- | --- |
| Previous-version retention | 90 days, 1–3,650; age from replacement, expiry at exactly the end | MSG-3; ADR 0020 Q16b |
| Event-log retention | 7 days, at least 1 day; same for every event type | ADR 0020 M3a, M3b |
| Backup retention | 90 days, 7–365 | MSG-5; ADR 0020 O5f |
| Deletion-ledger retention | Backup retention plus 7 days, enforced by `concord ledger prune`, which keeps the newest entry older than that cutoff and every entry after it | ADR 0020 M4b; ADR 0021 |
| Audit-record retention | 1 year, at least 90 days | ADR 0020 A18c |
| Message body length | At most 4,000 code points (fixed) | ADR 0020 M6g |
| WebSocket session revalidation | At least every 30 seconds; revocation closes immediately | WS-8; A23a |
| Approved WebSocket origins | `https` on any port (`http` only for loopback in development mode); normalized then exact match; invalid configuration stops startup | WS-3 to WS-6; ADR 0020 A22a–c |

Delegated, without defaults here: the per-connection queue bound (M2d), resync thresholds (M2e), and the dispatcher
poll interval (M2h). An implementation must not use an "unlimited" event log or queue.

## Additional dependencies

`D2` is `markdown-it` 15.0.3 (the D2 row), pinned exactly in `frontend/package.json`, the only runtime dependency
this area adds; `D1` needed no library. The property each must satisfy is not delegated with the tool.

## Dependencies on other documents

| Document | What this document uses | What stays there |
| --- | --- | --- |
| ADR 0016 | The decisions listed under "Confirmed requirements" | Rationale lives in the superseded ADRs 0001–0015 |
| ADR 0020 | Answers to M1–M6 and to the `01`, `02`, `03`, and `06` questions cited here | Rationale for the answers |
| ADR 0021 | Ledger write order, cancellation, anchoring, verification, restore-required mode; MSG-13; Q9c revised | Rationale |
| `01-product-domain.md` | Domain vocabulary; Q5c, Q6d, Q12, Q13, Q14g, Q16b | Product rules not about delivery |
| `02-authentication-and-sessions.md` | Authenticated account, instance-scoped session, handshake authentication, session revocation; A6a, A9a, A22, A23 | Registration, sign-in, sessions, bootstrap, recovery, closure mechanics |
| `03-roles-and-permissions.md` | Current-state authorization, action matrix, R4d, R4e, R6e, R6h, R6j, R6m | Role catalogue, private-channel details, audit field set and readers, notice wording |
| `09-backend-agents.md` | Agent tags (AGT-10) and replies, which are channel messages with a reply link (P22); reply deletion and agent authors on tombstones (AGT-12); assignment control events (its P4); run requests and the disclosure check in the write transaction (its P7, P16); the transient signals of its P14 and P19, carried as P20 frames | Agent runs, tools, the reply checks, and their records |
| Area 5 (API surface) | The semantic actions, events, and errors above | Paths, status codes, payloads, frames, generated types, error transport |
| Area 6 (packaging and operations) | Confirmed defaults, configurability, the external ledger store, audit storage obligation | Configuration keys, backup tooling, topology, ledger storage choice, log and audit retention operations |
| Area 7 (frontend extensibility) | Event names and payload versioning as a possible extension surface | Whether extensions can consume or add events |
| Area 8 (federation boundaries) | Instance-qualified events; the log is not federation transport | Cross-instance delivery, identity mapping, trust |

Area 4 decides what is delivered and in what order; area 3 decides who is entitled after a change; RT-5 is the
delivery-time decision both apply, with no further timing bound (ADR 0020 M5b, R5). Area 2
authenticates the session and owns the handshake; area 4 owns what the connection subscribes to and receives.

## Testing

Tests are hermetic: no external network, no wall-clock sleeps, no order dependence. Every case that writes or
reads messages, events, tombstones, ledger sequences, or audit records runs against an isolated PostgreSQL
database created for the test, never an in-memory substitute, because transactions, locks, and commit visibility
are the subject; only pure rendering cases (T23, T30, T31, T38's rendering half) run without a database. An injected
clock drives the 24-hour and retention boundaries. The deletion ledger sits behind a storage adapter: an append-only
file in a temporary directory, plus a fake write-once object store, each able to fail or delay an acknowledgement on
command; a simulated crash is a process stop between named steps. The dispatcher is invoked explicitly or
advanced by a test-controlled poll. Audit records are captured by an injected in-memory sink for content and
field assertions; durability is proven against PostgreSQL, where audit records live (AUD-5; T35). No test
writes to real user data or configuration, sends email, calls a federation peer, or starts a broker. Every case is
**determinable**. The agent rules this area states are tested in `09`: run requests sharing the tagging message's
transaction (`09` T6), the disclosure check (`09` T19), agent replies with their reply link and stream counter
(`09` T12), agent authors on tombstones (`09` T15), and assignment control events (`09` T24).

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
    in a conversation each send: each is refused with `NotFound`, no message exists, no event is written. A
    participant who has not acknowledged the DM-access notice sends: refused with `DirectMessageNoticeNotAcknowledged`,
    nothing written; after acknowledging, the same send succeeds. *Determinable* (RT-7; ADR 0020 R6h, R6e).
19. **T19 — A slow consumer is bounded.** Given a connection whose queue reaches the bound, when another event is
    dispatched, the server closes that connection with the "resync required" close code, other connections keep
    receiving, and memory does not grow; the client then resyncs over HTTP. *Determinable* (ADR 0020 M2c; bound
    M2d).
20. **T20 — Event retention purges only the log.** With the 7-day default, an event committed at `t` is replayable
    at `t + 7d - 1s` and is purged by a purge run at exactly `t + 7d` or later; a cursor naming it then gets
    `ReplayUnavailable` and resyncs, the message is still readable over HTTP, the purge is logged and writes no audit
    record, and a configured value below 1 day is rejected. *Determinable* (ADR 0020 M3a, M3d).
21. **T21 — A restore completes its corrections before exposure.** Given a backup, then a message deleted after it
    with a ledger entry, edit history older than retention, a pre-restore session, an outstanding invitation, and an
    account whose password changed after the backup: `concord restore` runs in restore mode, where every user HTTP
    and WebSocket request gets `503`; the six ADR 0020 M4d steps run in order; afterwards the message is absent
    with its tombstone, expired history is unreadable, every session and invitation is invalid, the changed-password
    account's sign-in is refused under either password until an operator reset, and a receipt with per-step counts
    and the sequence range is stored and named by an audit record; reapply starts after the restored database's
    anchored sequence, and the reapplied message's tombstone counts as its post-action state. With the ledger chain
    broken, the anchor missing from the chain, a reapplied target not in its post-action state (a message still
    holding content), or a pending entry unresolved, nothing is exposed and every later request gets `503` with
    `RestoreRequired`, while requests during the run got `RestoreInProgress`.
    *Determinable* (MSG-8; MSG-12; ADR 0020 M4d, M4f, M4i, O6g; ADR 0021); mechanics M4h.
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
    with the audit sink forced to fail, the view fails with `AuditWriteFailed` and returns no version (AUD-4). A
    refused non-administrator author receives no version. *Determinable* (MSG-2; AUD-1 to AUD-4).
28. **T28 — A server administrator's deletion of another member's server message is audited.** The message leaves
    the active store and one record names the administrator, the message, the delete action, and the time, with
    no body; with the audit sink forced to fail, the deletion fails with `AuditWriteFailed`, the message remains, and
    no ledger entry is appended (P15a). *Determinable*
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
    suppressed and an injected clock advanced 30 seconds, the revalidation finds the session invalid and closes the
    connection with the revocation close code, and no event is delivered on it after that point. A session that only
    reaches its idle deadline is closed by the next revalidation, within 30 seconds, with the revocation close code.
    *Determinable* (WS-8; ADR 0020 A23a).
35. **T35 — An audit record survives a process restart.** For an instance-administrator DM read, an administrator
    previous-version view, and a server-administrator deletion of another member's message, after the record is
    written and the process restarts, the record is present with actor, affected resource, action, and time and no
    content. *Determinable* (AUD-2 to AUD-5); the atomic mechanism is one PostgreSQL transaction (`03` R6k).
36. **T36 — An edit/delete race and the tombstone.** Two transactions on one message: when the delete commits first,
    the edit gets `NotFound` and writes nothing; when the edit commits first, the delete removes both versions. In
    both cases a content-free tombstone remains, readers see "Message deleted" with author and time, and the
    message identifier is never reissued. *Determinable* (ADR 0020 M4a, M4e, Q13e).
37. **T37 — Lost access ends the stream with `stream_ended` and is refused at subscribe.** A connected member
    removed from a private channel receives, when the dispatcher processes the grant-change control event and
    before any further event on that channel, exactly one `stream_ended` frame naming that stream and giving no
    reason (P18), and keeps its other streams and connection; re-subscribing to that channel, or presenting its
    cursor after reconnect, is refused with `NotFound`. *Determinable* (ADR 0020 M5a, M5c, R6h).
38. **T38 — Markdown subset and body length.** A body of 4,000 code points is accepted and one of 4,001 refused with
    `MessageTooLong` and nothing written. Headings, tables, and reference-style links render as literal text;
    emphasis, strong, code, lists, blockquotes, inline links, and autolinks render; `![alt](https://x)` renders as a
    link labelled `alt` with no fetch, and `![alt](javascript:x)` renders inert; no code is highlighted; the stored
    body equals the submitted source. *Determinable* (ADR 0020 M6a, M6c, M6d, M6f, M6g).
39. **T39 — Ledgered write order, commit markers, cancellation, and reconciliation.** Against isolated PostgreSQL,
    each ledger adapter, and a test lock file: (a) a deletion takes the writer lock, records its ledger sequence and
    anchor in the transaction, appends its entry (sequence, time, action, target identifiers, previous-entry SHA-256,
    no content) with durable acknowledgement, commits, then appends a commit marker and releases the lock; (b) a
    refused deletion appends nothing and takes no sequence; (c) a forced failure before commit that the database
    reports as a rollback appends a cancellation; (d) a forced ledger acknowledgement failure fails the deletion with
    `DeletionLedgerUnavailable` and the message remains; (e) a connection dropped during `COMMIT` appends no
    cancellation, a second ledgered deletion started meanwhile waits on the lock and writes nothing until the first is
    resolved, and the first resolves on a fresh connection to a commit marker when the database holds the sequence
    and to a cancellation when it does not; with the database unreachable, the backend stops and the next start
    resolves the entry; (f) a simulated crash after append and before commit leaves the sequence absent, and startup
    appends a cancellation even though the message's tombstone or row is present; (g) a crash after commit and before
    the commit marker leaves the sequence present, and startup appends a commit marker, not a cancellation; (h) after
    any run, at most one entry is pending — the trailing entry with neither marker nor cancellation; (i) a cancellation
    or commit marker naming an entry other than the pending one is ignored by verification and reported, so a
    committed entry is never cancelled; (j) a pending password-change entry (area 2) and a pending agent-removal entry
    (area 3) are resolved by the same sequence rule, never by inspecting the account or the assignment.
    *Determinable* (P15a; MSG-12; MSG-13; ADR 0021; `06` P53, P56).
40. **T40 — Control events reach only accounts that may see their subject.** On a server with members A (no grant),
    B (granted), and administrator C: creating a private channel and granting B each deliver their control event to
    the creator, B where granted, and C, and never to A; revoking the creator delivers its control event to B and C
    and `stream_ended` to the creator, who learns it only that way (P16); A's control stream shows no event naming
    the channel or its members; deleting the private channel delivers its control event only to C and `stream_ended`
    to B; a non-private channel's creation reaches all three. A personal event reaches only its account's
    connections. *Determinable* (P16; RT-5; R6h).
41. **T41 — Authorization runs at dequeue.** An event enqueued for a connection while it was authorized, with the
    queue held by the test, is not written after the account's grant is revoked and the queue released; with no
    queue wait, one dispatch step serving N connections for one event issues one recipients query, and an event
    released after a later wait issues a fresh one. *Determinable* (P17; RT-5; R6j).
42. **T42 — Cursors never cross a restore or run ahead.** A cursor whose sequence is above the stream's committed
    head is refused with `ReplayUnavailable`; after a restore, a cursor issued before it is refused even once the
    stream's head has passed its sequence, and the client resyncs and receives the post-restore events.
    *Determinable* (P19; RT-3; `D4`).
43. **T43 — Conversation creation goes on personal streams.** A's first message to B creates the conversation and
    writes one creation event on A's and one on B's account stream, none on any server control stream; a member of
    a server shared with A sees neither; a self-conversation writes one event on A's stream. *Determinable* (P3;
    ADR 0020 M1a).
44. **T44 — A tagging user's deletion of an agent reply.** The tagging user deletes an agent's reply: content and
    versions leave the active store, the tombstone records the tagging user as the deleter, a ledger entry is
    written, and no AUD-1 record is written; another member who did not tag is refused with `Forbidden`.
    *Determinable* (AGT-12; P11a; P15a).
45. **T45 — The frontend keeps bodies only in memory.** In a frontend test with an instrumented browser storage,
    after loading, editing, and deleting messages, no body appears in `localStorage`, `sessionStorage`, IndexedDB,
    or the Cache API; on `message.deleted` the deleted body is gone from the in-memory store before the next render,
    and after a resync no deleted body remains. *Determinable* (ADR 0020 Q16f).
46. **T46 — Deleting a channel.** A channel with messages, versions, tombstones, an agent assignment, and a grant is
    deleted: every message and tombstone leaves the active store, the assignment and grant are gone, one ledger
    entry names the channel, one audit record is written, and subscribers receive `stream_ended`; deleting the last
    channel is refused with nothing written; a restore from a backup taken before the deletion reapplies it, and no
    message of that channel is readable afterwards. *Determinable* (P21; ADR 0021 Q9c; MSG-13; SRV-2).
47. **T47 — Agent signals are transient.** During a run, connections of members who can see the channel receive
    `agent.working`, and the same connections receive `agent.idle` when the run ends; others receive neither; a failed
    run sends `agent.failed` only to the tagging user's connections; none of the three writes an event row or
    advances a stream sequence, and a client reconnecting with its cursor replays none of them. *Determinable* (P20;
    AGT-14, AGT-18).
48. **T48 — Restore-required mode at every start.** Starting the backend against a database whose anchor is behind
    the ledger's committed tail (as after a manual `pg_restore`), or with the restore-in-progress flag set in either
    place, yields `503` with `RestoreRequired` and not-ready for every user HTTP and WebSocket request until
    `concord restore` completes; with the anchor matching and no flag, the backend serves; with no anchor and a ledger
    holding only a pending genesis entry, the backend refuses with `SetupRequired` rather than entering
    restore-required mode, appends nothing, and the next `concord setup` cancels that entry and completes.
    *Determinable* (ADR 0021; F6; `06` P55).
49. **T49 — Every ledgered transaction anchors.** After `concord setup` the database holds the genesis anchor;
    after each ledgered deletion the database's recorded head sequence and hash equal the ledger's new head; a
    backup taken between two deletions restores with reapply starting exactly after the first. *Determinable*
    (P15a, P15b; ADR 0021).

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
- [ ] Deletion follows MSG-4, MSG-5, and ADR 0020 M4a, M4e, M4g (tombstone, row lock) with the P15a ledgered write
  order, sequence-based cancellation and reconciliation, and per-transaction anchoring (ADR 0021); channel deletion
  follows P21; restore follows MSG-7 to MSG-9, MSG-12, MSG-13, and F9 (M4d, M4f, M4i; ADR 0021 verification and
  restore-required mode at every start).
- [ ] Control and personal events reach only accounts that may see their subject (P16); the RT-5 check runs at
  dequeue (P17); processing a control event ends lost streams with `stream_ended` (P18).
- [ ] A cursor ahead of its stream's head or from an earlier restore epoch is refused (P19); conversation creation
  goes on participants' account streams (P3); agent signals are transient frames outside the event log (P20).
- [ ] Agent replies are channel messages with a reply link and an agent author on their tombstones (P11a, P22);
  assignment changes are control events (P3); a tagging message's run requests and disclosure check share its
  transaction (P4) (`09` T6, T12, T15, T19, T24).
- [ ] The frontend holds bodies only in memory and drops a deleted body on the event or resync (ADR 0020 Q16f).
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
  not delete messages (P10a; ADR 0020 M3a).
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
- Channel and server rename and who may delete (ADR 0020 Q5c, Q9c; area 1), beyond the deletion effects P11a and P21
  state.
- Agent runs and tools (`09-backend-agents.md`).

## Open questions

Answered by ADR 0016: M2's delivery guarantee (RT-3: at-least-once with `event_id` deduplication); M2's
expired-cursor outcome (RT-3: resync over HTTP); M5's retraction of delivered content (RT-6: not retracted); M5's
DM continuity (RT-6); M1's counter serialization and rolled-back counters (`D1`, RT-2 and DOC-2).

Answered by ADR 0020: M1a, M1b, M2a, M2c, M2f, M3a–M3d, M4a–M4g, M4i, M5a–M5d, M6a–M6g. ADR 0021 replaces M4b's
write order and cancellation and M4c's anchoring and verification, and revises Q9c. No question in this area needs
the user.

### Delegated to the implementer (DOC-2)

- **D1** — Per-stream counter serialization and rolled-back-counter treatment; must keep a lower counter
  committing before a higher one in a stream (RT-2).
- **D2** — Maintained sanitizer or allowlist renderer and version; must satisfy every MSG-10 property and receive
  security updates.
- **D3** — How this area's ledgered transactions call the shared writer; sequence serialization, commit markers,
  and unknown-commit-outcome handling follow ADR 0021 as `06` P53 and P56 specify (P15a).
- **D4** — Restore-epoch encoding in the cursor; must refuse every pre-restore cursor (P19).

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
  changes keep older clients working, and the rest of the stream is not lost. Closed at `10` stage 3: the host
  follows `10` P30.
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
   **Completed 2026-11-29.** Migration 0008 adds streams, events, conversations, messages, and previous versions.
   The current text lives in the message row and each replaced text in `message_versions`, so T1's "initial version"
   is the message row (P2 leaves the physical layout to the implementer). A send writes the message, takes its
   stream's next counter, and writes `message.created` in one transaction; an edit writes the version and
   `message.edited` the same way (P4). Every earlier access change now emits its P3 control event on the server's
   control stream (server, channel, private-channel access, membership, role, instance-authority, and recovery
   events), a new conversation writes `conversation.created` on each participant's account stream, once for a
   self-conversation, and acknowledging the DM-access notice writes `notice.acknowledged` on the account's stream; a
   conversation is created by `POST /api/v1/conversations`, so T43's creation happens at that start. Event types are
   logical names (`membership.joined`, `channel_access.granted`, and so on); their wire form is `05`'s. A
   conversation whose other participant deleted their account is read-only for edits as well as sends (Q15d read as
   "read-only"). Still to come: deletion and its tombstone (stage 6); agent replies (`09`); session events on the
   account stream (`02` stage 6 with stage 7); and the delivery clauses of T3 ("no connection receives it"), T17
   ("deliverable"), and T43 ("a member of a shared server sees neither"), which need the stage 3 dispatcher.
2. **Stream order and commit semantics.** RT-2: one stream per channel and per conversation, plus the per-server
   control and per-account streams (M1a), an explicit counter rather than a database sequence, no cross-stream
   claim, and the concurrent-commit tests. `D1` chosen and recorded. **Completed 2026-11-29.** Stream counter rows
   are the last locks any transaction takes, after the server, channel, invitation, membership, and account rows
   (`backend/src/concord/access.py`); T4 holds one stream's counter row and shows a second writer waits on that row,
   with no channel lock involved, and that no lower counter follows a higher one; sends and edits share-lock the
   channel, so the counter row alone orders them. T5's contiguity under concurrency is tested here; its
   delivery-order and no-watermark clauses need the stage 3 dispatcher, which reads streams in counter order.
3. **Dispatcher and live fan-out.** The in-process dispatcher, post-commit wake-up and safety-net read, per-stream
   read order, bounded queues closing with "resync required" on overflow (M2c), RT-5 delivery-time authorization
   with subscribe and reconnect checks (M5a), and RT-3 delivery. M2b, M2d, M2h delegated. **Completed 2026-11-29.**
   One dispatcher task per process (`backend/src/concord/realtime/hub.py`) wakes on a commit's notification or a 500
   ms safety net (M2h), reads the committed counter of every subscribed stream, and queues each stream's new events
   in counter order; no global watermark is read (RT-2). Each connection authorizes every event as it dequeues it
   (RT-5, P17). Delegated choices (DOC-2): M2d's queue holds 256 events, and an overflow closes the connection with
   close code 4003, "resync required" (M2c); replay and live delivery share one per-stream position, so M2b's
   handoff is the subscription's starting counter, at which live delivery continues.
4. **Replay, cursors, and resync.** The client-held `(stream, sequence)` cursor (M2a), retained-event replay, RT-3
   resync, and `ReplayUnavailable`. M2e delegated. Progress (2026-11-29): the server side is built. A `subscribe`
   frame carries the client's last counter (M2a); delivery resumes after it. Delegated choices (DOC-2): M2e's
   `ReplayUnavailable` answers a cursor ahead of the stream's head (P19), one before the oldest retained event, or
   one more than 200 events behind; the client then resyncs over HTTP. 200 events fit one replay into an empty
   256-event queue, but the queue is shared by the connection's streams, so several replays at once, or a replay on
   top of a backlog, can overflow it and close with "resync required" (M2c). A subscription to a stream that no
   longer exists is refused like a hidden one, with `NotFound` (R6h, P9), so a deleted stream and an invisible one
   look alike. Still to come: T32's client resync, with the frontend (`10` P28; channels and conversation streams
   built at `10` stage 3, conversation views at its stage 6); the restore-epoch part of P19 (`D4`), with stage 6.
5. **Retention and the active-store boundary.** MSG-3 version retention (Q16b), the 7-day event-log purge (M3a to
   M3d), and the rule that a purge deletes no message. **Completed 2026-11-29.** `backend/src/concord/retention.py`
   deletes event-log rows `retention.event_log_days` after they occurred, the same for every type, and previous
   versions `retention.edit_history_days` after a newer version replaced them, each at exactly the end of the
   period; the version read applies the same boundary, so an expired version is never served while it waits for a
   purge. A purge deletes no message, is logged operationally, and writes no audit record (M3d); a cursor before the
   oldest retained row gets `ReplayUnavailable` (stage 4). Because `occurred_at` is not monotonic in the counter and
   a purge may commit between a subscription's cursor check and the dispatcher's read, a connection whose next
   queued row is not its position plus one closes with "resync required" (4003) instead of skipping the purged rows
   (P10b). Delegated choices (DOC-2): the server runs the purge itself, once at startup before it serves and then
   every hour, not at all when it starts refusing service (restore-required or a schema mismatch), and skips a run
   while `deployment_state.restore_in_progress` is set; a failed run is logged by its type only and retried at the
   next interval; a period too long to subtract from the current time purges no event. T10 and T20 are tested, with
   the P10b gaps, the restore skip, and the failure logging.
6. **Deletion and restore.** MSG-4 deletion with the M4a tombstone, the RT-4 content-free event, the M4e row lock,
   the P15a ledgered write order with sequence-based reconciliation and per-transaction anchoring (`D3`), P21
   channel deletion, restore-required mode at every start, and the F9 restore with its six ordered steps, ADR 0021
   verification, receipt, audit, restore epoch (`D4`), and MSG-12 account lock. Administrator deletion of another
   member's message writes the AUD-1 to AUD-5 record. Progress (2026-11-29): message deletion is built: `DELETE
   /api/v1/messages/{message}` by the author, or by a server administrator for another member's server message
   (audited), in the P15a order with the M4a tombstone, `message.deleted`, and the ledger entry carrying the deleter
   kind; refusals write no ledger entry, and a refused deletion of another member's server message, the one audited
   deletion, writes a denied record (`03` R6p); an instance administrator never deletes a DM and gets `Forbidden`
   (`03`); a DM author may still delete their own messages after the other participant deleted their account, since
   Q15d stops posting and MSG-1 and MSG-4 keep deletion; the previous-version read share-locks the message row so a
   concurrent deletion cannot slip between its check and its read. The audited previous-version read for server
   messages, `GET /api/v1/messages/{message}/versions`, is built with it. Still to come: restore (F9, with `06`
   stage 8), which must also make sure no retention purge is still in flight when it sets
   `deployment_state.restore_in_progress` (stage 5 reads the flag without a lock), and the agent-reply deleter kind
   (`09`); the instance administrator's DM reads are built with stage 9.
7. **Live authorization enforcement with area 3.** Subject-scoped control and personal events (P16), dequeue-time
   RT-5 checks (P17), RT-6 resource filtering with `stream_ended` triggered by control-event processing (P18) that
   never closes the socket (M5c), transient agent frames (P20); WS-8 immediate closure on revocation, A23a expiry
   closure, and the 30-second safety net; A23b to A23d delegated. Progress (2026-11-29): delivery-time checks (P17),
   RT-6 filtering with `stream_ended` that keeps the socket open (M5c), P18's re-check of every subscription when a
   followed server's control stream moves (so a removal, revoked grant, or deleted channel ends its stream with no
   further traffic, once per subscription), subject-scoped control and personal events (P16: a private channel's
   events reach only those who can see it, and an account that lost access learns it only through `stream_ended`),
   no live DM events for a non-participant instance administrator (M5d), WS-8 closure on any ended session at the
   next dispatcher tick, whichever process ended it, the 30-second revalidation that also catches expiry (A23a), and
   the "session renewed" closure after a password change are built. Delegated choices (DOC-2): A23b's closure path
   is the dispatcher's per-tick session check; A23c's close codes are 4001 (revoked, ended, or expired) and 4002
   (renewed); A23d adds no application keepalive beyond the WebSocket protocol's own. Every commit that ends a
   session in this process (sign-out, ending a session from the list, an administrator's session end, the 11th
   sign-in, a replacing sign-in, a password change) wakes the dispatcher at once, so its sockets close before the
   next tick would; a session ended by another process or the operator CLI closes at the next tick. T15, T19, and
   T34 are tested; T34's 30-second schedule runs on the event loop's own clock, so its tests force the revalidation
   with `revalidate_now` and use the per-tick check for the missed-notification case. T22 (client deduplication) is
   built and tested by `10` stage 3 (its T14). Still to come: the agent frames (P20, `09`); T41's single recipients
   query per dispatch step (today each connection authorizes each event with its own queries); the rest of T40 (the
   grant, creator-revocation, and deleted-channel recipients) as tests; and P7's lag and queue-depth logging with
   `06` stage 7.
8. **Markdown and rendering.** MSG-10 with M6a to M6g on the frontend from stored source text, for every rendered
   body including DMs and previous versions, with bodies held only in memory (Q16f); `D2` chosen and recorded.
   **Completed 2026-11-29.** `D2` is recorded. The host renders every body through one component over
   `frontend/src/render.ts`: channel and DM messages, previous versions, and the administrator's DM view. The
   supported subset renders; headings, tables, raw HTML, reference-style links, indented code, and thematic breaks
   stay literal text; a link or image with any scheme but `http`, `https`, or `mailto` stays its source text; image
   syntax becomes a link labelled with its alt text (its alt text alone inside a link) and nothing is fetched; there
   is no highlighting. No markup string is ever built, so the CSP needs no `v-html`, and the backend renders nothing
   (M6e). T23's rendering half, T30, and `01` T43, T70, T71, and T74 are `frontend/tests/render.test.ts`, which
   mounts a DM, the administrator's DM view, and a previous version with a hostile body, and scans the source for
   HTML sinks; T31 is that mounted case. T45 is its storage test, which loads, sends, edits, and deletes with
   IndexedDB, Cache Storage, and service workers instrumented and finds no body in web storage, with the live tests
   that drop a deleted body, including after a stale resync read. M6g's length limit and the stored source text are
   stage 1's. A headless Brave run of the production build under the exact O3e policy rendered a mixed body with no
   image request and no CSP violation.
9. **Administrator audit records and the direct-message access notice.** Durable, content-free A18e records written
   with each AUD-1 action this area owns (DM view, previous-version view, administrator deletion), including denied
   attempts, the action failing if the record cannot be written, and the R6e notice. R6k is one PostgreSQL transaction.
   **Completed 2026-11-29.** `GET /api/v1/admin/direct-messages?accounts={a},{b}` returns the named pair's
   conversation and a page of its current messages to an instance administrator only, over HTTP with no live
   subscription (F8, M5d), with one record in the read's transaction. A caller without the authority gets
   `Forbidden`, and a pair with no conversation gets `NotFound`; each refusal writes denied records (`03` R6p). The
   previous-version read now covers direct messages: an instance administrator only, `Forbidden` for a participant
   who is not one, and `NotFound` for anyone else (`01` T47), audited like the server read. The administrator
   deletion's record is stage 6's, and the R6e acknowledgement and send gate are stage 1's; the notice in each DM
   header belongs to the frontend's direct-message view, not yet specified. A refused view writes one denied record
   per named account, the exception `03` R6p records.
10. **Integration and acceptance.** The session-cookie handshake and origin checks (A22a to A22c), F10, the
    30-second safety net, SRV-7's creator rule with R4d, ADM-6 authority, the end-to-end flows, and T1 to T49.
    This pass does not itself authorize implementation.
