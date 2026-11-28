---
status: proposed
description: Specifies backend agents defined with PydanticAI and plugged in through the versioned agent interface, their channel assignment by server administrators, tag-only invocation, read-only Concord access within the tagging user's view, outside-service calls with agent credentials, replies, disclosure, run records, and failure handling.
---

# 09 Backend agents

## Purpose

Developers define AI agents in the FastAPI backend with PydanticAI. Each agent has its own purpose and toolset,
and its main job is to fetch data and work with other services. A server administrator adds an agent to a
channel, and the agent answers only when a message tags it. This document specifies the design. It builds on
ADR 0016 as amended by ADRs 0018 and 0019, and it authorizes no implementation (DOC-1).

Statements are **decided** (an ADR 0016 ID), **proposed** (`P<n>`; the user may accept, replace, or reject each),
or **open** (`AG<n>`; none remain).

## Governing decisions

- **The feature:** AGT-1 to AGT-4, AGT-6 to AGT-19 (AGT-5 is superseded by AGT-7); EXT-1 and EXT-5 (the agent
  interface is the one backend exception); MSG-11 (provider copies are outside the deletion guarantee).
- **Context:** ARCH-2 (single process), ARCH-3 (PostgreSQL), RT-1 to RT-7 (events, ordering, delivery-time
  authorization), SRV-4 and SRV-5 (channel visibility), ADM-4 and ADM-6 (server administrators), MSG-1 to MSG-10
  (messages, deletion, rendering), AUD-2 and AUD-3 (content-free, durable records), API-1 to API-3 (contract),
  DOC-2 (delegated choices).

## Scope

In scope:
- the agent contract and its registration;
- agent identity in channels;
- adding and removing agents;
- tag detection and the invocation flow;
- context assembly;
- tools that read Concord data, and tools that call outside services;
- replies, disclosure, run records, and failure handling;
- the amendments other specs need.

Out of scope:
- agents in direct messages (AGT-3);
- agents defined outside the backend build (AGT-1, EXT-1);
- frontend extensions that define agents (EXT-3, EXT-5);
- agents acting without a tag (AGT-4);
- agents writing Concord state (AGT-7);
- Concord-side usage limits (AGT-15);
- streaming replies (AGT-18);
- cross-instance agents (area 8);
- choosing or hosting models, which is the operator's job.

## Terms

- **Agent** — a PydanticAI agent wrapped in Concord's agent contract and registered at build time (AGT-1, AGT-2).
- **Channel assignment** — the record that an agent has been added to a channel (AGT-3).
- **Tag** — `@identifier` in a new message, naming an agent assigned to that channel (AGT-10).
- **Tagging user** — the author of the tagging message.
- **Run** — one invocation of one agent for one tagging message.
- **Concord read facade** — the read-only service an agent tool uses to read Concord data as the tagging user
  (P8).
- **Service tool** — an agent tool that calls an outside service with the agent's own credentials (AGT-7).
- **External agent** — an agent whose model provider is outside the deployment (AGT-6, AGT-13).

## Model

### Agent contract and registration

**P1 — The contract (interface v1, AGT-8).** An agent definition declares:
- the interface version it targets;
- a stable identifier, which is unique among agents, never reused, and reserved against usernames (AGT-9);
- a display name and a short description;
- the PydanticAI `Agent`, with its instructions and a text output type;
- the model reference, which names an operator-configured provider (P13);
- the requested context size, which is at most the operator's N (AGT-11);
- the toolset, made up of tools built on the read facade (P8) and service tools (P9).

Within v1, the contract changes only additively (AGT-8).

**P2 — Registration is validated at startup.** The backend collects the registered definitions when it starts, and
the registry is in-process and immutable from then on (ARCH-2). Startup fails with `AgentRegistrationInvalid` if
any of these holds:
- two definitions share an identifier;
- an identifier equals an existing username;
- a definition targets an unsupported interface version;
- a definition names an unconfigured provider or a service credential that has not been configured.

Registration refuses any username equal to a registered agent identifier (AGT-9). An operator can list the
registered agents without network access.

**P3 — The agent as a participant (AGT-9).** An agent appears in a channel only through a channel assignment. Its
messages carry the agent as author and render with an "Agent" badge. Its identifier is instance-qualified (ID-1).

### Channel assignment

**P4 — Assignment is server-administrator state (AGT-3).**
- Adding or removing an assignment writes an `agent.assigned` or `agent.unassigned` event on the channel's stream,
  in the same transaction (RT-1, RT-2).
- Only current members who can see the channel receive those events (RT-5).
- Adding an agent to a private channel grants no person access to it (SRV-5).

**P5 — Removing an assignment stops the agent's activity in that channel.** Runs that are still in flight post
nothing (P11).

### Tagging and invocation

**P6 — When a tag starts a run (AGT-10).** A newly created message starts one run for each distinct `@identifier`
in it that names an agent assigned to the channel at write time. A tag naming any other agent is ordinary text. An
edit never starts a run. Messages written by agents start no runs (P12).

**P7 — A run is requested durably and executed after commit.** The transaction that writes the tagging message also
writes one run request per tagged agent (RT-1). The run then executes after commit, outside any database
transaction, so a slow model call never holds a lock or delays delivery. At startup, any run a crash interrupted
is marked failed and never retried (AGT-16).

### Context and tools

**P8 — Concord reads go through a read-only facade bound to the tagging user (AGT-7).**
- The facade exposes read operations only. Every read is authorized as an HTTP read by the tagging user, against
  current state at the time of the call (RT-5).
- No tool gets a database session, a write operation, an internal service that skips authorization, a session
  credential, or a CSRF token. Nothing a tool does can change Concord state.

**P9 — Service tools use the agent's own credentials (AGT-7).**
- A service tool calls an outside service with credentials the operator configured for that agent. They come
  through the secret channel (`06` O9) and are handed only to that agent's tools.
- A service tool never receives the tagging user's Concord session, password, or any other Concord credential.
- Each call carries a timeout, and an error fails only that run (P16).

**P10 — Context is the tagging user's current view (AGT-11).**
- A run's input is assembled when the run starts.
- It contains the tagging message plus the last N messages in the channel that the tagging user can see, where N
  is the smaller of the operator's setting and the agent's requested size.
- Deleted messages and previous versions are never included (MSG-4; AGT-11).

### Replies

**P11 — A reply is posted only when complete, and only if it is still allowed (AGT-18).**
- When the run finishes, the backend checks three things: the agent is still assigned, the tagging message still
  exists, and the tagging user can still see the channel.
- If all three hold, the text output is posted as a new agent-authored message linked to the tagging message. It
  goes through the normal write path, takes a stream counter, emits `message.created` (RT-1 to RT-4), and renders
  under MSG-10. Agent output is untrusted text.
- If any check fails, nothing is posted, and the run is recorded as discarded.

**P12 — Agents never trigger agents.** A message authored by an agent starts no run, even if it contains a tag.

**P13 — Reply lifecycle (AGT-12).**
- A server administrator or the tagging user may delete an agent reply. Deletion follows MSG-4 and MSG-8.
- An administrator's deletion is audited as MSG-6 requires. Whether a tagging user deleting a reply is audited
  follows the general audit question (`02` A18a).
- Replies are never edited.

**P14 — The working indicator (AGT-18).** While a run is in progress, members who can see the channel receive a
transient `agent.working` signal naming the agent. The signal carries no content and is not written to the event
log. Each delivery is authorized at send time (RT-5), and a final signal clears it when the run ends.

### Providers and disclosure

**P15 — The operator configures providers.** Model providers and their credentials, and each agent's
service-tool credentials, are operator configuration. Credentials come only through the secret channel. Each
provider is marked as inside the deployment or external (AGT-6). No credential appears in a log, an error, an
event, a run record, or a prompt.

**P16 — The external badge, provider name, and first-use notice (AGT-13).**
- Agent lists and tag suggestions carry the "External" badge.
- The agent's details name the provider.
- The first time a user tags a given external agent, the client shows the notice. The user must acknowledge it
  before the message can be sent.
- The acknowledgement is stored per user per agent, so the notice is not shown again unless the agent's provider
  changes.
- The backend refuses a tagging message for an external agent from a user who has not acknowledged its notice,
  with `AgentDisclosureNotAcknowledged`. That way no client can skip the notice.

### Run records, logs, and failure

**P17 — Run records (AGT-17).**
- One record per run: the agent, the tagging user, the channel, the outcome (succeeded, failed, or discarded), the
  start and end times, and the token usage.
- One record per tool call: the tool name, the outcome, and the time.
- Records are stored in PostgreSQL and never hold prompts, arguments, results, or message content.
- They are deleted after the configured retention, 90 days by default.
- Instance administrators may read every record. A server administrator may read the records for that server's
  channels.
- Reading records is a read through `05`, authorized per request.

**P18 — Run content is not logged.** Prompts, message bodies, tool arguments, tool results, and model output never
appear in an application log or a metric label. Logs record only the run identifier, the agent, the channel, the
outcome, and timings.

**P19 — Failure is isolated and shown to the tagging user (AGT-14, AGT-15).**
- Runs execute asynchronously in the backend process, under a concurrency cap and a per-run timeout (AGT-19).
- A provider error (including a provider usage-limit refusal), a timeout, or a tool exception fails only that
  run. It never affects the write of the tagging message or event delivery.
- The tagging user receives a transient `agent.failed` notice. Nothing is posted in the channel.

## Flows

1. **Assign.** A server administrator adds agent X to channel C. The assignment and `agent.assigned` commit
   together (P4).
2. **First tag of an external agent.** Member M types `@x`. The client shows X's notice, and M acknowledges it
   (P16).
3. **Tag.** M's message, its event, and a run request commit together (P6, P7).
4. **Run.** After commit, `agent.working` is shown. The run assembles M's view (P10). It reads Concord data
   through the facade as M (P8) and calls the ticket system with X's credentials (P9). Each step is recorded in a
   run record (P17).
5. **Reply.** The P11 checks pass, X's reply is posted, and the working indicator clears.
6. **Failure.** The provider refuses the call because of a usage limit. M receives `agent.failed`, and nothing is
   posted (P19).
7. **Unassign or lost access during a run.** The reply is discarded (P5, P11).

## Errors

| Error | Raised when | Status |
| --- | --- | --- |
| `AgentRegistrationInvalid` | Startup finds a duplicate or reserved identifier, an unsupported interface version, or a missing provider or credential | proposed (P2) |
| `AgentNotFound` | An assignment names an agent that is not registered | proposed (P4) |
| `AgentAssignmentForbidden` | Someone who is not a server administrator tries to add or remove an agent | proposed (AGT-3) |
| `AgentDirectMessageUnsupported` | Someone tries to add an agent to a direct-message conversation | proposed (AGT-3) |
| `AgentDisclosureNotAcknowledged` | A user tags an external agent without having acknowledged its notice | proposed (P16) |
| `UsernameReserved` | A registration requests a username equal to an agent identifier | proposed (P2; AGT-9) |
| `AgentRunFailed` | A provider error, a usage-limit refusal, a timeout, or a tool exception ends a run | proposed (P19) |

Error identifiers and their transport are delegated (`05` S2a, S2b).

## Configuration

| Property | Accepted values | Default |
| --- | --- | --- |
| Model providers (P15) | Entries, each with a provider kind, a model, and an inside/external flag; credentials come only through the secret channel | None. An agent naming a provider then fails startup. |
| Service credentials per agent (P9) | Secret-channel entries, keyed by agent and service | None |
| Context size N (AGT-11) | Integer from 0 upwards | 20 |
| Run-record retention (AGT-17) | Positive duration | 90 days |
| Run concurrency cap, per-run timeout (AGT-19) | Positive integer; positive duration | Implementer's safe defaults, which the operator can override |

Key names are delegated (`06` O2a).

## Additional dependencies

- `pydantic-ai` (AGT-1), with its version pinned by the implementer (DOC-2). Provider client libraries are added
  only for the providers the build supports.

## Testing

Every test is hermetic:
- `pydantic_ai.models.ALLOW_MODEL_REQUESTS` is `False` for the whole suite, so any real model request fails the
  test.
- Agents run under `Agent.override(model=TestModel())`, or under a `FunctionModel` that scripts tool calls and
  text.
- Service tools talk to in-process fakes. No test reaches a provider, a network, or a real credential.
- Each test uses an isolated database and an injected clock.

1. **T1 — Registration is validated.** Startup fails with `AgentRegistrationInvalid` for each of these: a duplicate
   identifier, an identifier equal to an existing username, an unsupported interface version, and a missing
   provider or credential. Valid agents list without network access. *Determinable* (P2).
2. **T2 — Agent identifiers are reserved.** Registering a username equal to an agent identifier fails with
   `UsernameReserved`. *Determinable* (AGT-9).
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
8. **T8 — Context follows the tagging user's view.** A `FunctionModel` captures its input. The input holds the
   tagging message plus at most N earlier messages, all visible to the tagging user. It holds no deleted message,
   no previous version (even when an administrator tagged the agent), and nothing from another channel. An agent
   requesting fewer messages gets fewer. *Determinable* (AGT-11; P10).
9. **T9 — Tools cannot write Concord.** The facade offers no write operation. A tool that tries to reach a write
   path, a database session, or a credential fails, and state is unchanged. *Determinable* (AGT-7; P8).
10. **T10 — Concord reads are limited to the tagging user.** Scripted tool reads of a private channel the tagging
    user cannot see, and of a direct message, are denied. A read of the tagging user's own accessible channel
    succeeds. The tagging user is removed from the server between two reads, and the second read is denied.
    *Determinable* (AGT-7; P8).
11. **T11 — Service tools use only the agent's credentials.** A fake outside service records each call. The calls
    carry agent X's configured credential and never agent Y's, the tagging user's session, or a CSRF token.
    *Determinable* (AGT-7; P9).
12. **T12 — Replies are ordinary, complete messages.** A successful run posts exactly one agent-authored message.
    It takes the next stream counter, emits `message.created`, and renders raw HTML in the output as escaped text.
    No partial text is ever delivered. *Determinable* (AGT-18; P11; MSG-10).
13. **T13 — Replies are discarded when no longer allowed.** If the agent is unassigned, the tagging message is
    deleted, or the tagging user loses access before the run ends, nothing is posted and the run record says
    "discarded". *Determinable* (P11).
14. **T14 — Agents do not trigger agents.** An agent reply containing `@y` starts no run. *Determinable* (P12).
15. **T15 — Reply deletion and editing.** A server administrator and the tagging user can each delete a reply,
    and another member cannot. Every attempt to edit a reply is refused. *Determinable* (AGT-12).
16. **T16 — The working indicator carries no content.** During a run, members who can see the channel receive
    `agent.working`, and others do not. The signal holds no text and no event-log row. *Determinable* (AGT-18;
    P14).
17. **T17 — Failures go to the tagging user only.** A provider error, a usage-limit refusal, a timeout under an
    injected clock, and a tool exception each give the tagging user `agent.failed`. Nothing is posted, and the
    tagging message stays committed. *Determinable* (AGT-14, AGT-15; P19).
18. **T18 — No retry after a crash.** A run request that a simulated crash interrupts is marked failed at startup,
    the model is not called again, and the tagging user is notified. *Determinable* (AGT-16).
19. **T19 — The disclosure gate is enforced by the backend.** A tag of an external agent from a user who has not
    acknowledged its notice fails with `AgentDisclosureNotAcknowledged`, and after acknowledgement the tag
    succeeds. A change of provider requires a new acknowledgement. Internal agents need none. *Determinable*
    (AGT-13; P16).
20. **T20 — Run records are content-free and scoped.** After runs with tool calls, the records hold only the
    AGT-17 fields. An instance administrator can read all of them. A server administrator can read only their own
    server's records. A member reads none. Records older than the retention period are removed under an injected
    clock. *Determinable* (AGT-17; P17).
21. **T21 — Nothing sensitive is logged.** The captured logs contain no prompt, body, tool argument or result,
    model output, or credential. *Determinable* (P15, P18).

## Acceptance criteria

- [ ] Agents implement interface v1 and are validated at startup, and their identifiers are reserved (T1, T2).
- [ ] Only server administrators assign agents, and only to channels (T3, T4).
- [ ] Only tags in new messages start runs, once per agent, and agents never trigger agents (T5 to T7, T14).
- [ ] Context and Concord reads stay within the tagging user's current view, and tools never write Concord (T8 to
      T10).
- [ ] Service tools use only the agent's own credentials (T11).
- [ ] Replies are complete, rendered, and authorized; they are discarded when no longer allowed; and they can be
      deleted but never edited (T12, T13, T15).
- [ ] The working indicator and failure notices carry no content, and failures reach only the tagging user (T16 to
      T18).
- [ ] External agents are disclosed, and the backend enforces the acknowledgement (T19).
- [ ] Run records are content-free, retained, and scoped; logs carry no content (T20, T21).
- [ ] The whole suite runs with `ALLOW_MODEL_REQUESTS = False`.

## Open questions

### Needs the user

None. ADR 0019 answered AG1 to AG14.

### Delegated to the implementer

- The pinned `pydantic-ai` version and the provider client libraries (DOC-2).
- The run concurrency cap and timeout defaults, and the in-process queueing and dispatch of runs (AGT-19).
- Error identifiers and their transport (`05` S2a, S2b), and configuration key names (`06` O2a).

## Amendments to previous spec docs

These are made in dev-plan stage 1. Until then, the amended documents keep their current text and status.

- **`01`:** add the agent, channel-assignment, and run-record entities. Note that agent tags (AGT-10) are separate
  from user mentions (Q14g), and that agent identifiers are reserved against usernames (Q2b).
- **`02`:** registration refuses a username reserved by an agent (`UsernameReserved`).
- **`03`:** add matrix rows for adding and removing an agent (server administrators), deleting an agent reply
  (server administrators and the tagging user), and reading run records (instance administrators for all, a
  server administrator for their server). Agent Concord reads are authorized as the tagging user.
- **`04`:** add the `agent.assigned` and `agent.unassigned` events, agent-authored messages, the run request in the
  atomic write rule, and the transient `agent.working` and `agent.failed` signals.
- **`05`:** add operations to list registered agents, list a channel's agents, add and remove an assignment,
  acknowledge an external agent's notice, and read run records. Add the author representation for agent messages.
- **`06`:** add provider configuration, provider and service credentials in the secret channel, network egress to
  external providers and services, run-record retention, and the run log rule (P18).
- **`07`:** show agent replies with the "Agent" badge, the "External" badge, the provider name, the first-use
  notice, tag suggestions, the working indicator, and failure notices. Frontend extensions cannot define agents.
- **`08`:** record that agents are local to an instance and that their identifiers are instance-qualified.

## Dev plan

1. **Amendments.** Apply the amendments above to `01` to `08`.
2. **Contract and registry.** Build interface v1, startup validation, username reservation, and provider and
   credential configuration (P1, P2, P15; T1, T2).
3. **Assignment.** Add channel assignment, its events, and its operations (P4, P5; T3, T4).
4. **Tagging and runs.** Add tag detection, durable run requests, after-commit execution, and crash handling (P6,
   P7; T5 to T7, T18).
5. **Facade, tools, and context.** Build the read facade, service-tool credentials, and context assembly (P8 to
   P10; T8 to T11).
6. **Replies and signals.** Add reply posting, the discard checks, loop prevention, reply deletion, and the working
   and failure signals (P11 to P14, P19; T12 to T17).
7. **Disclosure, records, and logging.** Add the disclosure gate, run records, and the log rule (P16 to P18; T19 to
   T21).
