---
status: proposed
description: Specifies backend agents defined with PydanticAI and plugged in through the versioned agent interface, their channel assignment by server administrators, tag-only invocation, read-only Concord access within the tagging user's view of the tagged channel, outside-service calls with agent credentials to operator-configured endpoints, replies, disclosure, run records, threat model, and failure handling.
---

# 09 Backend agents

## Purpose

Developers define AI agents in the FastAPI backend with PydanticAI. Each agent has its own purpose and toolset,
and its main job is to fetch data and work with other services. A server administrator adds an agent to a
channel, and the agent answers only when a message tags it. This document specifies the design. It builds on
ADR 0016 as amended by ADRs 0018, 0019, 0021, and 0022, and it authorizes no implementation (DOC-1).

Statements are **decided** (an ADR 0016 ID), **proposed** (`P<n>`; the user may accept, replace, or reject each), or
**open** (`AG<n>`; ADR 0019 answered AG1 to AG14 (AGT-7 to AGT-19), and ADR 0021 answered AG15). A choice marked
"(delegated, DOC-2)" is a mechanism or name no ADR fixes; the implementer may replace it within the same constraints
and records the change.

## Governing decisions

- **The feature:** AGT-1 to AGT-4, AGT-6 to AGT-24 (AGT-5 is superseded by AGT-7); EXT-1 and EXT-5 (the agent
  interface is the one backend exception); MSG-11 and AGT-20 (provider and external-service copies are outside the
  deletion guarantee).
- **Context:** ARCH-2 (single process), ARCH-3 (PostgreSQL), RT-1 to RT-8 (events, ordering, delivery-time
  authorization, sender check, backups), SRV-4 and SRV-5 (channel visibility), ADM-4 and ADM-6 (server
  administrators), MSG-1 to MSG-13 (messages, deletion, rendering, ledger), AUD-1 to AUD-5 (audited actions,
  content-free durable records), API-1 to API-3 (contract), DOC-2 (delegated choices); ADR 0020 Q2a to Q2c and Q15c
  (username form, folding, reservation, no reuse), Q9c as revised by ADR 0021 (channel deletion), M1a (control
  streams), M6g (body length), O2c (secret channel), A18a (audited set).

## Scope

In scope:
- the agent contract and its registration;
- agent identity in channels;
- adding and removing agents;
- tag detection and the invocation flow;
- context assembly;
- tools that read Concord data, and tools that call outside services;
- replies, disclosure, run records, and failure handling;
- the threat model for agent runs;
- the amendments other specs need.

Out of scope:
- agents in direct messages (AGT-3);
- agents defined outside the backend build (AGT-1, EXT-1);
- frontend extensions that define agents (EXT-3, EXT-5);
- agents acting without a tag (AGT-4);
- agents writing Concord state (AGT-7);
- Concord-side usage limits (AGT-15);
- streaming replies (AGT-18);
- cross-instance agents (area 8; FDN-20);
- choosing or hosting models, which is the operator's job.

## Terms

- **Agent** — a PydanticAI agent wrapped in Concord's agent contract and registered at build time (AGT-1, AGT-2).
- **Channel assignment** — the record that an agent has been added to a channel (AGT-3).
- **Tag** — `@identifier` in a new message, naming an agent assigned to that channel (AGT-10, P20).
- **Tagging user** — the author of the tagging message.
- **Tagged channel** — the channel the tagging message was written in. "That same view" in AGT-7 means the tagging
  user's current view of this channel and nothing else.
- **Run** — one invocation of one agent for one tagging message.
- **Concord read facade** — the read-only service an agent tool uses to read the tagged channel as the tagging user
  (P8).
- **Service tool** — an agent tool that calls an outside service with the agent's own credentials (AGT-7).
- **Service destination** — an operator-configured endpoint a service tool may call, marked inside or external
  (AGT-20).
- **External agent** — an agent whose model provider, or any of whose service destinations, is outside the
  deployment (AGT-6, AGT-13, AGT-20).

## Model

### Agent contract and registration

**P1 — The contract (interface v1, AGT-8).** An agent definition declares:
- the interface version it targets;
- a stable identifier (P20), which is unique among agents, never reused, and reserved against usernames (AGT-9);
- a display name and a short description;
- the PydanticAI `Agent`, with its instructions and a text output type;
- the model reference, which names an operator-configured provider (P15);
- the requested context size, which is at most the operator's N (AGT-11);
- the toolset, made up of tools built on the read facade (P8) and service tools (P9);
- the service destinations its service tools use, each by a declared name, and the credential names each
  destination needs. A tool obtains a credential or an endpoint only by a declared name, through the handle
  Concord passes it (P9).

Within v1, the contract changes only additively (AGT-8). These are contract properties that registration checks
where it can and code review checks where it cannot: a tool uses only what Concord passes it (the facade, the
service handle, and its arguments); it imports no Concord persistence or service module and opens no database
connection; it is `async`, or is a plain function PydanticAI dispatches to a worker thread, and never blocks the
event loop (P19). Agents are trusted build-time code (EXT-1), so a violation is a build defect, not a runtime
attack Concord contains; the facade's own guarantees (P8) hold regardless.

**P2 — Registration is validated at startup.** The backend collects the registered definitions when it starts, and
the registry is in-process and immutable from then on (ARCH-2). Startup fails with `AgentRegistrationInvalid` if
any of these holds:
- two definitions share an identifier;
- an identifier is outside the P20 form, or equals a reserved name (ADR 0020 Q2b) or any username ever held,
  including a deleted account's (Q2c, Q15c), compared after lowercase folding (Q2a);
- a definition targets an unsupported interface version;
- a definition names an unconfigured provider, a service destination that has not been configured for that agent,
  or a declared credential name that has not been configured.

Registration refuses any username equal to a registered or formerly registered agent identifier, with
`UsernameReserved` (AGT-9; owned by `01`). An operator lists the registered agents, with their providers, service
destinations, and inside/external classification, by `concord agents list`, which needs no network access and
prints no credential (delegated name, DOC-2).

**P3 — The agent as a participant (AGT-9).** An agent appears in a channel only through a channel assignment. Its
messages carry the agent as author and render with its display name and an "Agent" badge. Its identifier is
instance-qualified (ID-1; FDN-20).

**P21 — Identifiers are persisted and never reused.** The backend keeps one PostgreSQL row per agent identifier
ever registered, with the last registered display name (delegated mechanism, DOC-2). Startup inserts rows for new
identifiers and never deletes one, so a removed agent's identifier stays reserved against usernames and its replies
still render with that display name, the "Agent" badge, and a "removed" marker. When a definition is no longer in
the build, startup deletes its assignments, each with an `agent.unassigned` event (P4), so a later build that brings
it back needs a fresh assignment by a server administrator. Reusing an identifier for a different agent is a
contract violation the build owner must avoid; Concord cannot detect it.

### Channel assignment

**P4 — Assignment is server-administrator state (AGT-3).**
- Adding or removing an assignment writes an `agent.assigned` or `agent.unassigned` control event on the server's
  control stream in the same transaction (RT-1; ADR 0020 M1a). This follows `04`'s model for channel-level list
  and access changes rather than the channel's message stream, so assignment never takes a message counter; no
  order is promised against message events (RT-2), and the authoritative check is the write-time one in P6.
- Each delivery is authorized per subject: only current members who can currently see that channel receive it
  (RT-5).
- Adding an existing assignment, or removing an absent one, succeeds and writes no event (delegated, DOC-2).
- Adding an agent to a private channel grants no person access to it (SRV-5).
- Deleting a channel removes its assignments with the channel (ADR 0021 Q9c); the channel's deletion is the only
  event, and no separate `agent.unassigned` is written.

**P5 — Removing an assignment stops the agent's activity in that channel.** Runs that are still in flight post
nothing (P11).

### Tagging and invocation

**P6 — When a tag starts a run (AGT-10).** A newly created message starts one run for each distinct identifier it
tags (P20) that names an agent assigned to the channel at write time. A tag naming any other agent is ordinary
text. An edit never starts a run. Messages written by agents start no runs (P12).

**P20 — Tag syntax (delegated, DOC-2).**
- An agent identifier follows the username form (ADR 0020 Q2b): 3–32 characters from `a–z`, `0–9`, `.`, `_`, and
  `-`, starting with a letter or digit and not ending with `.` or `-`. It is stored lowercase.
- A tag is `@` at the start of the body or after a character that is not a letter, digit, `.`, `_`, or `-`,
  followed by the longest run of identifier characters, with trailing `.` and `-` dropped. Matching folds case, so
  `@Ticket-Bot.` tags `ticket-bot`.
- Tags are detected in the stored source text outside Markdown code spans and code blocks; `@x` inside code is
  text.

**P7 — A run is requested durably and executed after commit.** The transaction that writes the tagging message also
writes one run request per tagged agent (RT-1). The run then executes after commit, outside any database
transaction, so a slow model call never holds a lock or delays delivery. At startup, any run a crash interrupted,
and any run request still pending, is marked failed and never retried (AGT-16).

### Context and tools

**P8 — Concord reads go through a read-only facade bound to the tagging user and the tagged channel (AGT-7).**
- **Scope.** The facade's only operations read the tagged channel: its current messages (by identifier, or a page
  before a given message), its name, and the display names and usernames of those messages' authors. It has no
  operation for another channel, a direct message, a server-level list, or an account.
- **Authorization.** Every read is authorized as the equivalent HTTP read by the tagging user against current state
  at the time of the call (RT-5), and is additionally refused unless it targets the tagged channel. A refused read
  returns a content-free denial to the tool.
- **No administrator-only reads.** Even when the tagging user is a server or instance administrator, the facade
  never exposes previous versions (MSG-2), direct-message contents, audit records, run records, outstanding
  invitations (SRV-14), or any other read that only an administrator may make. Administrator reads are never
  audited through an agent because none exist.
- **Read-only by construction.** Each facade call runs in its own `READ ONLY` PostgreSQL transaction, so even a
  facade defect cannot write. No tool gets a database session, a write operation, an internal service that skips
  authorization, a session credential, or a CSRF token (P1). Nothing a tool does can change Concord state.

**P9 — Service tools use the agent's own credentials and only configured endpoints (AGT-7, AGT-20).**
- A service tool calls an outside service through a handle Concord passes it, which carries the agent's configured
  service destinations and the credentials the operator configured for that agent. Credentials come through the
  secret channel (ADR 0020 O2c) and are handed only to that agent's tools.
- The handle's HTTP client sends a request only to a configured destination's scheme, host, and port, under its
  configured base path, and does not follow a redirect outside that destination. A URL the model supplies is never
  called as given; a tool may pass only a path or parameters within a destination (AGT-20).
- A service tool never receives the tagging user's Concord session, password, or any other Concord credential.
- Each call carries a timeout (configuration), and an error fails only that run (P19).

**P10 — Context is the tagging user's current view of the tagged channel (AGT-11).**
- A run's input is assembled when the run starts. If the tagging message has been deleted, the agent is no longer
  assigned, or the tagging user can no longer see the channel by then, the run is discarded without a model call.
- It contains the tagging message plus the last N messages in the channel before it (lower stream counter) that the
  tagging user can see, oldest first, where N is the smaller of the operator's setting and the agent's requested
  size. Messages written after the tagging message are never included.
- Deleted messages and previous versions are never included (MSG-4; AGT-11). Earlier agent replies are ordinary
  visible messages and may be included.
- For each message the input carries the current body, the author's display name and username (or the agent's
  display name and identifier, marked as an agent), and the creation time. It carries no account identifier other
  than those names, no edit history, and no membership or role data.

### Replies

**P11 — A reply is posted only when complete, and only if it is still allowed (AGT-18).**
- When the run finishes, the reply write transaction checks four things: the agent is still assigned, the tagging
  message still exists, the tagging user's account is active (not deleted, deactivated, or restore-locked), and the
  tagging user can still see the channel. These checks take the place of RT-7's sender check, because the agent is
  not an account, and they run inside the write transaction, so nothing is written when they fail.
- An output longer than 4,000 code points (ADR 0020 M6g) is never truncated: the run fails with reason
  `reply_too_long` and nothing is posted (P19).
- If all checks hold, the text output is posted as a new agent-authored message whose reply link names the tagging
  message. It goes through the normal write path, takes a stream counter, emits `message.created` (RT-1 to RT-4),
  and renders under MSG-10. Agent output is untrusted text. If the tagging message is later deleted, the link
  resolves to its tombstone.
- If any check fails, nothing is posted, and the run is recorded as discarded.

**P12 — Agents never trigger agents.** A message authored by an agent starts no run, even if it contains a tag.

**P13 — Reply lifecycle (AGT-12).**
- A server administrator or the tagging user may delete an agent reply. Deletion follows MSG-4 and MSG-8; the
  tombstone names the agent as author.
- A deletion by a server administrator who is not the tagging user is audited as MSG-6 requires (AUD-1, AUD-4). A
  deletion by the tagging user exercises the tagging-user right and is not audited, even if that user is also an
  administrator (it is not in A18a).
- Replies are never edited; an edit attempt fails with `AgentReplyNotEditable`.

**P14 — The working indicator (AGT-18).** While a run is in progress, members who can see the channel receive a
transient `agent.working` frame naming the agent and the tagging message. The frame carries no content, takes no
stream counter, and is not written to the event log. It carries an expiry no later than the run's timeout deadline,
and the client clears the indicator at that expiry, on the transient `agent.idle` frame sent to the same
connections when the run ends (with or without a reply), or on the reply's `message.created`, whichever comes first.
`agent.idle` names the agent and the tagging message, carries no content or counter, and is not written to the
event log (`04` P20). A client that reconnects shows no indicator until it receives a new
frame. Each delivery is authorized at send time (RT-5).

### Providers and disclosure

**P15 — The operator configures providers and destinations.** Model providers and their credentials, and each
agent's service destinations and service credentials, are operator configuration. Credentials come only through
the secret channel. Each provider and each service destination is marked as inside the deployment or external
(AGT-6, AGT-20). No credential appears in a log, an error, an event, a run record, an audit record, a metric, or a
prompt.

**P16 — The external badge, names, and first-use notice (AGT-13, AGT-20, AGT-24).**
- Agent lists, the channel's agent list, and tag suggestions carry the "External" badge for an external agent, so
  every member of a channel can see which assigned agents send content outside the deployment.
- The agent's details name the provider and every service destination, each with its inside/external mark.
- The first time a user tags a given external agent, the client shows the notice. It names the external provider
  and external service destinations and says that copies sent there are not deleted when messages are deleted in
  Concord (AGT-13; MSG-11). The user must acknowledge it before the message can be sent.
- The acknowledgement is stored per user per agent together with the set of external destinations it covered. The
  notice is shown again when that set changes (a new provider or a new or reclassified external service
  destination). Deleting the account deletes its acknowledgements (AGT-23).
- The acknowledgement request carries the fingerprint of the external set the notice showed. An acknowledgement
  whose fingerprint is not the agent's current one is refused with `AgentDisclosureChanged` and records nothing,
  and the client shows the updated notice (AGT-24; `05` carries the fingerprint, `07` P50 re-shows the notice).
- The backend checks the gate inside the message write transaction, for every tag that would start a run (P6). If
  any tagged external agent lacks a current acknowledgement from the author, the whole message is refused with
  `AgentDisclosureNotAcknowledged` and nothing is written. That way no client can skip the notice. A tag of an
  unassigned agent is text and needs none.
- Only the tagging user acknowledges. Other members' messages in the context (P10) go to the provider without
  their acknowledgement; this is the decided scope of AGT-13, and the channel's badges (first bullet) are how those
  members are told.

### Run records, logs, and failure

**P17 — Run records (AGT-17).**
- One record per run: the agent, the tagging user, the channel, the outcome (succeeded, failed with a reason
  category, or discarded), the start and end times, and the token usage.
- One record per tool call: the tool name, the outcome, and the time.
- Records are stored in PostgreSQL and never hold prompts, arguments, results, or message content. They keep
  identifiers after the referenced account or channel is deleted.
- They are deleted after the configured retention, 90 days by default.
- Instance administrators may read every record, on every server, whether or not they are members. This is an
  AGT-17 exception to the rule that a non-member instance administrator gains nothing on a server; it is limited to
  these content-free records. A server administrator may read the records for that server's channels.
- Reading records is a read through `05`, authorized per request, and returns `Forbidden` otherwise.

**P18 — Run content is not logged.** Prompts, message bodies, tool arguments, tool results, and model output never
appear in an application log, a trace, or a metric label. Logs record only the run identifier, the agent, the
channel, the outcome, and timings. In particular:
- PydanticAI, HTTP-client, and provider-library loggers are configured so that request and response bodies and
  headers are never emitted (delegated mechanism, DOC-2);
- PydanticAI's OpenTelemetry or Logfire instrumentation is off, or runs with content capture disabled;
- an exception from a provider or tool is logged by type and stack frames only, never with its message, arguments,
  or local variables, since any of them may hold content or a credential.

**P19 — Failure is isolated and shown to the tagging user (AGT-14, AGT-15).**
- Runs execute asynchronously in the backend process, under a concurrency cap and a per-run timeout (AGT-19).
  Synchronous tool code runs in a worker thread, so no tool blocks message writes or delivery.
- A provider error (including a provider usage-limit refusal), a timeout, a service-call timeout, a tool exception,
  or an overlong reply (P11) fails only that run. It never affects the write of the tagging message or event
  delivery.
- The tagging user receives a transient `agent.failed` frame on their connections, with the agent, the tagging
  message, and a reason category (`provider_error`, `usage_limit`, `timeout`, `tool_error`, `reply_too_long`,
  `interrupted`; delegated, DOC-2) and no content. Nothing is posted in the channel. The frame is not stored, so a
  tagging user who is not connected when the run fails, including at a crash-recovery startup (AGT-16), never sees
  it; their working indicator expires (P14). This is the decided transient scope of AGT-14.

### Threat model

**P22 — Threats and their handling.**

| Threat | Handling | Residual |
| --- | --- | --- |
| Prompt injection: another member's message in the context, or a service tool's result, instructs the agent | The agent's reach is bounded regardless of its instructions: Concord reads stay in the tagged channel as the tagging user (P8), Concord is never written (AGT-7), service calls go only to configured endpoints with the agent's credentials (P9), and output is untrusted text rendered under MSG-10 (P11) | Injection can steer service-tool calls, including writes, within the agent's credentials; AGT-17 decides no confirmation step. Administrators control it through assignment (AGT-3) and operators through credential scope (last row) |
| Data exfiltration through a link in a reply (for example, channel content encoded in a URL) | Rendering makes no remote image or other automatic request (MSG-10), so nothing leaves until a reader opens the link | Accepted residual: a reader who opens such a link sends what it encodes to that host |
| Exfiltration or damage through service tools | Service destinations are operator-configured and marked; content sent to an external one is disclosed (P16) and outside the deletion guarantee (AGT-20) | As for prompt injection |
| Server-side request forgery: the model supplies a URL to an internal address | Only operator-configured destinations are reachable, redirects outside them are not followed, and model-supplied URLs are never called as given (P9; AGT-20) | A configured destination is reachable by every run of that agent |
| Over-broad credentials | Recommended default: operators configure read-scoped service credentials, and grant write scope only for an agent whose purpose needs it and whose assignments administrators accept | Write-scoped credentials are reachable by anyone who can tag the agent in an assigned channel (AGT-7) |
| Cross-channel or administrator-only leakage | P8's scope and exclusions; context is the tagged channel only (P10) | None beyond the tagging user's own view |
| Credential or content in logs, traces, records, or errors | P15, P17, P18 | None intended; T21 checks |

### Backups and restore

**P23 — Agent state in backups.** Assignments, identifier rows (P21), acknowledgements, run requests, and run
records are PostgreSQL state and are in every backup (ARCH-3; RT-8). A restore treats them as follows:
- run requests pending in the restored data are marked failed at startup and never executed (P7; AGT-16), so a
  restore never replays a model or service call;
- acknowledgements made after the backup are lost, so those users see the notice again (the safe direction);
- run records past retention are removed by the normal retention purge before or after exposure, like any other
  record of this kind;
- agent replies are messages and follow MSG-8 and MSG-13 like any other message.

Removing an agent from a channel writes a ledger entry (MSG-13; ADR 0021 AG15), so a restore reapplies the removal
and never brings back an agent an administrator removed after the backup. New assignments made after the backup are
lost with the restore, which errs on the side of less disclosure.

## Flows

1. **Assign.** A server administrator adds agent X to channel C. The assignment and `agent.assigned` on the
   server's control stream commit together (P4).
2. **First tag of an external agent.** Member M types `@x`. The client shows X's notice naming its external provider
   and services, and M acknowledges it (P16).
3. **Tag.** M's message, its event, and a run request commit together; the write transaction checks M's
   acknowledgement (P6, P7, P16).
4. **Run.** After commit, `agent.working` is shown. The run re-checks the P10 conditions and assembles M's view of C
   (P10). It reads C through the facade as M (P8) and calls the ticket system's configured endpoint with X's
   credentials (P9). Each step is recorded in a run record (P17).
5. **Reply.** The P11 checks pass inside the write transaction, X's reply is posted with a link to M's message, and
   the working indicator clears on `agent.idle` or the reply's `message.created`.
6. **Failure.** The provider refuses the call because of a usage limit. M receives `agent.failed` with reason
   `usage_limit`, and nothing is posted (P19).
7. **Unassign, deletion, or lost access during a run.** The reply is discarded (P5, P11).

## Errors

| Error | Raised when | Owner and status |
| --- | --- | --- |
| `AgentRegistrationInvalid` | Startup finds a duplicate, malformed, reserved, or username-colliding identifier, an unsupported interface version, or a missing provider, destination, or credential | This area; proposed (P2) |
| `AgentNotFound` | An assignment or acknowledgement names an agent that is not registered | This area; proposed (P4) |
| `AgentAssignmentForbidden` | Someone who is not a server administrator tries to add or remove an agent | This area; proposed (AGT-3) |
| `AgentDirectMessageUnsupported` | Someone tries to add an agent to a direct-message conversation | This area; proposed (AGT-3) |
| `AgentDisclosureChanged` | An acknowledgement's fingerprint does not match the agent's current external set | This area; proposed (AGT-24; P16) |
| `AgentDisclosureNotAcknowledged` | A message tags an assigned external agent whose current notice its author has not acknowledged | This area; proposed (P16) |
| `AgentReplyNotEditable` | Anyone tries to edit an agent reply | This area; proposed (AGT-12; P13) |
| `Forbidden` | A non-permitted user deletes an agent reply, reads run records, or lists the registered agents | `03` (AGT-12, AGT-17, AGT-21) |
| `UsernameReserved` | A registration requests a username equal to an agent identifier | `01` (ADR 0020 Q2b; AGT-9) |
| `AgentRunFailed` | A run fails (P19 reason categories). Delivered only as the `agent.failed` frame, never as an HTTP response to the tagging message | This area; proposed (P19) |

Error identifiers and their transport are delegated (`05` S2a, S2b).

## Configuration

| Property | Accepted values | Default |
| --- | --- | --- |
| Model providers (P15) | Entries, each with a provider kind, a model, and an inside/external flag; credentials come only through the secret channel | None. An agent naming a provider then fails startup. |
| Service destinations per agent (P9, AGT-20) | Entries keyed by agent and declared destination name, each with an `https` (or, for an inside destination, `http`) base URL and an inside/external flag | None. An agent declaring a destination then fails startup. |
| Service credentials per agent (P9) | Secret-channel entries, keyed by agent, destination, and declared credential name | None |
| Context size N (AGT-11) | Integer from 0 upwards; 0 sends only the tagging message | 20 |
| Run-record retention (AGT-17) | Positive duration | 90 days |
| Run concurrency cap (AGT-19) | Positive integer | 4 (delegated, DOC-2) |
| Per-run timeout (AGT-19) | Positive duration | 120 seconds (delegated, DOC-2) |
| Per-service-call timeout (P9) | Positive duration, at most the per-run timeout | 30 seconds (delegated, DOC-2) |

Key names are delegated (`06` O2a).

## Additional dependencies

- `pydantic-ai` (AGT-1), with its version pinned by the implementer (DOC-2). Provider client libraries are added
  only for the providers the build supports; they are delegated (DOC-2; see `open-decisions.md`).

## Testing

Every test is hermetic:
- `pydantic_ai.models.ALLOW_MODEL_REQUESTS` is `False` for the whole suite, so any real model request fails the
  test.
- A network guard blocks every socket except the isolated test PostgreSQL, so any outside call fails the test.
- Agents run under `Agent.override(model=TestModel())`, or under a `FunctionModel` that scripts tool calls and
  text.
- Service tools talk to in-process fakes behind the P9 handle. No test reaches a provider, a network, or a real
  credential; credential tests use canary values.
- Each test uses an isolated PostgreSQL database and an injected clock.

1. **T1 — Registration is validated.** Setup: definitions and configuration per case. Action: start. Outcome:
   startup fails with `AgentRegistrationInvalid` for each of: a duplicate identifier; a malformed identifier; a
   reserved name; an identifier equal, after folding, to an existing or a deleted account's username; an
   unsupported interface version; a missing provider, destination, or declared credential. Valid agents list
   through `concord agents list` without network access and with no credential in its output. *Determinable* (P2).
2. **T2 — Agent identifiers are reserved.** Registering a username equal to a current or formerly registered agent
   identifier, in any case, fails with `UsernameReserved`. *Determinable* (AGT-9; P21).
3. **T3 — Only server administrators assign.** A server administrator can add and remove an agent. A member who
   is not an administrator, and a non-member instance administrator, are refused and change no state.
   *Determinable* (AGT-3; ADM-6).
4. **T4 — No assignment to direct messages.** The attempt fails with `AgentDirectMessageUnsupported`.
   *Determinable* (AGT-3).
5. **T5 — Untagged messages and edits start nothing.** An untagged message, and an edit that adds `@x`, create no
   run request, and the model is never called. *Determinable* (AGT-4, AGT-10).
6. **T6 — Each tagged agent runs once.** A message tagging `@x` twice and `@y` once commits with exactly two run
   requests. A forced transaction failure leaves neither the message nor the requests. *Determinable* (AGT-10;
   P7).
7. **T7 — A tag for an unassigned agent is text.** It starts no run. *Determinable* (P6).
8. **T8 — Context follows the tagging user's view of the tagged channel.** A `FunctionModel` captures its input.
   The input holds the tagging message plus at most N earlier messages, all visible to the tagging user, oldest
   first, with only the P10 metadata. It holds no deleted message, no previous version (even when an administrator
   tagged the agent), no message written after the tagging message, and nothing from another channel. An agent
   requesting fewer messages gets fewer; N = 0 gives only the tagging message. *Determinable* (AGT-11; P10).
9. **T9 — Tools cannot write Concord.** The facade offers no write operation. A write attempted inside a facade
   transaction fails as read-only, and state is unchanged. *Determinable* (AGT-7; P8).
10. **T10 — Concord reads are limited to the tagged channel as the tagging user.** Scripted tool reads of another
    channel the tagging user can see, of a private channel they cannot see, and of a direct message are denied. A
    read of the tagged channel succeeds. The tagging user is removed from the server between two reads, and the
    second read is denied. *Determinable* (AGT-7; P8).
11. **T11 — Service tools use only the agent's credentials and destinations.** A fake outside service records each
    call. The calls carry agent X's canary credential and never agent Y's, the tagging user's session, or a CSRF
    token. A scripted call to a model-supplied URL, to an unconfigured host or port, and through a redirect to
    another host is refused and recorded as a tool failure. *Determinable* (AGT-7, AGT-20; P9).
12. **T12 — Replies are ordinary, complete messages.** A successful run posts exactly one agent-authored message
    linked to the tagging message. It takes the next stream counter, emits `message.created`, and renders raw HTML
    in the output as escaped text. No partial text is ever delivered. *Determinable* (AGT-18; P11; MSG-10).
13. **T13 — Replies are discarded when no longer allowed.** If the agent is unassigned, the tagging message is
    deleted, the tagging user's account is deactivated, or the tagging user loses access before the run ends,
    nothing is posted and the run record says "discarded". If the tagging message is deleted before the run
    starts, the model is never called. *Determinable* (P10, P11).
14. **T14 — Agents do not trigger agents.** An agent reply containing `@y` starts no run. *Determinable* (P12).
15. **T15 — Reply deletion, audit, and editing.** A server administrator and the tagging user can each delete a
    reply, and another member gets `Forbidden`. The administrator's deletion writes one content-free audit record in
    the same transaction, and a forced audit-write failure leaves the reply undeleted; the tagging user's deletion
    writes none. The tombstone names the agent. Every edit attempt fails with `AgentReplyNotEditable`.
    *Determinable* (AGT-12; MSG-6; AUD-4; P13).
16. **T16 — The working indicator carries no content.** During a run, members who can see the channel receive
    `agent.working`, and others do not. The frame holds no text, no counter, and no event-log row, and its expiry is
    at most the run's timeout deadline under the injected clock. When the run ends, with or without a reply, the
    same connections receive `agent.idle` naming the agent and the tagging message, with no content, counter, or
    event-log row; a client given no `agent.idle` clears the indicator at the expiry. *Determinable* (AGT-18; P14).
17. **T17 — Failures go to the tagging user only.** A provider error, a usage-limit refusal, a run timeout and a
    service-call timeout under an injected clock, a tool exception, and a 4,001-code-point output each give the
    tagging user `agent.failed` with the matching reason and no content. Nothing is posted, and the tagging message
    stays committed. *Determinable* (AGT-14, AGT-15; P11, P19).
18. **T18 — No retry after a crash.** A run request that a simulated crash interrupts, and one still pending, are
    marked failed at startup, the model is not called again, and a connected tagging user receives
    `agent.failed` with reason `interrupted`. *Determinable* (AGT-16).
19. **T19 — The disclosure gate is enforced by the backend.** A message tagging an external agent from a user who
    has not acknowledged its notice fails with `AgentDisclosureNotAcknowledged` and writes nothing, even when it
    also tags an acknowledged agent; after acknowledgement the tag succeeds. A change of provider, and an added
    external service destination, each require a new acknowledgement. Internal agents, and tags of unassigned
    agents, need none. An agent with only an external service destination is external. After the user deletes their
    account, none of its acknowledgements remains. An acknowledgement carrying the fingerprint of an earlier
    external set, after an external destination is added, is refused with `AgentDisclosureChanged`, records
    nothing, and the tag still fails; one carrying the current fingerprint succeeds. *Determinable* (AGT-13, AGT-20,
    AGT-23, AGT-24; P16).
20. **T20 — Run records are content-free and scoped.** After runs with tool calls, the records hold only the
    AGT-17 fields. An instance administrator, including a non-member, can read all of them. A server administrator
    can read only their own server's records. A member gets `Forbidden`. Records older than the retention period are
    removed under an injected clock. *Determinable* (AGT-17; P17).
21. **T21 — Nothing sensitive leaves through logs, traces, or records.** With canary credentials and canary message
    text, the captured logs (including PydanticAI, HTTP-client, and provider-library loggers), any trace export,
    metrics, event rows, run records, audit records, error bodies, and `agent.failed` frames contain no prompt,
    body, tool argument or result, model output, or credential; a tool exception whose message holds a canary is
    logged without it. The model input captured by a `FunctionModel` contains no credential. *Determinable* (P15,
    P18).
22. **T22 — Tag syntax.** `@X` and `@x.` tag `x`; `a@x` and `@x` inside a code span or code block do not; a
    message tagging an unknown identifier starts nothing. *Determinable* (P20).
23. **T23 — Removed agents.** Setup: X assigned to C, with a reply. Action: start without X's definition. Outcome:
    X's assignments are deleted with `agent.unassigned` events, X's reply still renders with its display name and a
    "removed" marker, and X's identifier still refuses registration. *Determinable* (P21).
24. **T24 — Assignment events follow the control-stream model.** Adding and removing an assignment write one control
    event each on the server's control stream, delivered to members who can see the channel and not to others (a
    private channel's non-grantees); a repeated add writes no event. Deleting the channel removes its assignments.
    *Determinable* (P4; M1a; Q9c).
25. **T25 — Tools never block delivery.** A scripted synchronous tool that sleeps for the run timeout does not delay
    a concurrent message write or its delivery to another connection. *Determinable* (P19).
26. **T26 — Restore does not replay runs.** Setup: a backup holding a pending run request. Action: restore and
    start. Outcome: the request is marked failed, no model or service call is made, and acknowledgements made after
    the backup are absent. *Determinable* (P23).
27. **T27 — A removal survives a restore.** Setup: an agent assigned to a channel, then a backup, then the agent is
    removed (ledger entry written). Action: restore that backup. Outcome: after the reapply the agent is not
    assigned to the channel, and tags for it start no run. *Determinable* (MSG-13; ADR 0021 AG15).

## Acceptance criteria

- [ ] Agents implement interface v1 and are validated at startup, and their identifiers are reserved and never
      reused (T1, T2, T23).
- [ ] Only server administrators assign agents, only to channels, with control-stream events (T3, T4, T24).
- [ ] Only tags in new messages start runs, once per agent, and agents never trigger agents (T5 to T7, T14, T22).
- [ ] Context and Concord reads stay within the tagging user's current view of the tagged channel, never include
      administrator-only reads, and tools never write Concord (T8 to T10).
- [ ] Service tools use only the agent's own credentials and configured destinations (T11).
- [ ] Replies are complete, rendered, and authorized; they are discarded when no longer allowed; and they can be
      deleted, with administrator deletion audited, but never edited (T12, T13, T15).
- [ ] The working indicator and failure notices carry no content, failures reach only the tagging user, and tools
      never block delivery (T16 to T18, T25).
- [ ] External agents are disclosed, and the backend enforces the acknowledgement (T19).
- [ ] Run records are content-free, retained, and scoped; logs, traces, and records carry no content or
      credential (T20, T21).
- [ ] A restore never replays a run (T26).
- [ ] The whole suite runs with `ALLOW_MODEL_REQUESTS = False` and the network guard.

## Open questions

### Needs the user

None. ADR 0019 answered AG1–AG14 (AGT-7 to AGT-19). ADR 0021 answered AG15 (assignment removals are ledgered).

### Delegated to the implementer

- The pinned `pydantic-ai` version and the provider client libraries (DOC-2).
- The run concurrency cap and timeout defaults (proposed above), and the in-process queueing and dispatch of runs
  (AGT-19).
- The tag syntax (P20), the identifier persistence and removed-agent handling (P21), idempotent assignment (P4),
  the failure reason categories (P19), the logging mechanism (P18), and the command name `concord agents list`
  (P2).
- Error identifiers and their transport (`05` S2a, S2b), and configuration key names (`06` O2a).

## Amendments to previous spec docs

Dev-plan stage 1 applied every amendment below; the amended documents keep their own status.

### Already applied

- **`01`:** agent tags (AGT-10) are the only tags and are separate from user mentions (ADR 0020 Q14g); agent
  identifiers are reserved usernames and `UsernameReserved` is `01`'s error (Q2b; AGT-9); Administrator includes
  managing agents (AGT-3); the agent, agent-identifier (P21), channel-assignment, disclosure-acknowledgement (P16),
  and run-record entities ("Agents" in the domain model); an agent reply as a message an agent writes; account
  deletion removes acknowledgements (AGT-23).
- **`02`:** nothing needed; registration refusals for reserved names are `01`'s.
- **`03`:** matrix rows for adding and removing an agent (server administrators) and deleting an agent reply
  (server administrators and the tagging user); agents are not actors; the run-record read rows (instance
  administrators for every server, member or not; a server administrator for their server; P17) recorded as the
  AGT-17 exception to the non-member instance-administrator rule; an administrator's deletion of an agent reply is
  audited under MSG-6 and the tagging user's is not (P13); an agent acts with the tagging user's authority (P8);
  rows for listing the registered agents (AGT-21) and a channel's agents, acknowledging a notice, and the send gate
  (P16); the run-record page (AGT-22).
- **`04`:** agent tags are the only tags; agent runs and tools are owned here; the transient, counter-free
  `agent.working`, `agent.idle`, and `agent.failed` frames outside the event log (`04` P20; P14, P19);
  `agent.assigned` and `agent.unassigned` as control events on the server's control stream (P4; `04` P3, P16);
  agent replies on the write path (P11; `04` P22); agent authors on tombstones (P13; `04` P11a); and the run request
  and the disclosure check in the atomic write rule (P7, P16; `04` P4).
- **`05`:** operations to list registered agents (AGT-21) and a channel's agents (each entry carrying the agent
  details of P16), add and remove an assignment, acknowledge an external agent's notice with its fingerprint
  (AGT-24; reported in the current-account read), and read run records; the agent author and reply link (`05`
  P32); the AGT-12 authority on the message-delete row and `AgentReplyNotEditable` on the edit row; the
  `agent.working`, `agent.idle`, and `agent.failed` frames (`05` P33); the agent error identifiers; and `concord
  agents list` in the out-of-band list.
- **`06`:** model-provider and agent service credentials are secrets delivered through the secret channel; the
  agent configuration rows (providers, service destinations, context size, run-record retention, concurrency cap,
  run and service-call timeouts) and `concord agents list` (`06` P57); `AgentRegistrationInvalid` among startup
  failures; agent egress to providers and services (`06` P59); the run log rule with library-logger and tracing
  configuration (P18; `06` P60); and backups and restore of agent state (P23; `06` P61).
- **`07`:** frontend extensions cannot define agents (EXT-5); the host agent surfaces (`07` P50): agent replies with
  the "Agent" badge and "removed" marker, the "External" badge in agent lists, the channel's agent list, and tag
  suggestions, the provider and destination names in agent details, the first-use notice and its re-display
  (AGT-24), the working indicator, and failure notices; and the run-record page (`07` P51; AGT-22).
- **`08`:** agents are instance-local and their identifiers instance-qualified (FDN-20).

## Dev plan

1. **Amendments.** Apply the amendments above to `01` and `03` to `07`. **Completed 2026-11-28.** ADR 0022's AGT-21
   to AGT-24 were applied in the same change to `01`, `03`, `05`, `06`, `07`, and this document.
2. **Contract and registry.** Build interface v1, startup validation, identifier persistence, username reservation,
   `concord agents list`, and provider, destination, and credential configuration (P1, P2, P15, P20, P21; T1, T2,
   T23).
3. **Assignment.** Add channel assignment, its control events, and its operations (P4, P5; T3, T4, T24).
4. **Tagging and runs.** Add tag detection, durable run requests, after-commit execution, and crash handling (P6,
   P7, P20; T5 to T7, T18, T22, T26).
5. **Facade, tools, and context.** Build the read-only facade, the service handle with destination enforcement, and
   context assembly (P8 to P10; T8 to T11, T25).
6. **Replies and signals.** Add reply posting, the discard checks, loop prevention, reply deletion and its audit,
   and the working and failure frames (P11 to P14, P19; T12 to T17).
7. **Disclosure, records, and logging.** Add the disclosure gate, run records, and the log and tracing rules (P16
   to P18; T19 to T21).
8. **Frontend.** Implement the `07` amendments: badges, the channel's agent list, tag suggestions, agent details,
   the first-use notice and acknowledgement, the working indicator with expiry, failure notices, and the run-record
   page (AGT-22), against the `05` operations and frames.
