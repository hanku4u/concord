# 0019 Backend agent details

- **Status:** accepted, 2026-11-28
- **Supersedes:** AGT-5 in ADR 0016 (ADR 0018), which AGT-7 replaces. Adds AGT-7 (replacing AGT-5) and AGT-8 to AGT-19.

## Context

ADR 0018 introduced backend agents and left questions AG1 to AG14 open in `09-backend-agents.md`. The user
answered all of them. The answer on tools changes AGT-5. The user explained that agents are meant mainly to fetch
data and to work with other services: they read and write purely on the backend, not in Concord's chat. AGT-5 said
an agent's tools can never do more than the tagging user could. That rule cannot apply to an outside service, so
AGT-7 replaces it. The new rule separates reading Concord's data from calling outside services.

## Decision

- **AGT-7 (replaces AGT-5) — The agent's view, Concord reads, and outside services.**
  - When tagged, an agent sees only content the tagging user can currently see in that channel.
  - Agent tools may read Concord's data, but only what the tagging user can currently see. They never write
    Concord's state; the agent's reply is the only thing an agent posts.
  - Agent tools may call outside services, reading and writing there with the agent's own credentials. The
    operator configures those credentials through the secret channel.
  - Anyone who can tag an agent in a channel it has been added to can trigger those calls. Administrators control
    that access by choosing which agents go in which channels (AGT-3).
  - An agent's toolset may narrow any of this further.
- **AGT-8 — The agent interface is versioned.** The agent interface (AGT-2) starts at v1. Within v1, changes are
  additive only, so an existing agent keeps working across releases. A breaking change needs a new interface
  version and release notes.
- **AGT-9 — An agent is a separate kind of participant.** An agent is not an account. It cannot sign in. It has no
  session, membership, or ladder position, and it never counts toward ADM-9. It is shown by its display name with
  an "Agent" badge. Agent identifiers are unique among agents and reserved, so no username may equal one.
- **AGT-10 — How agents are tagged.** A user tags an agent with `@identifier`. Only a newly created message starts a
  run; editing a tag into an existing message starts nothing. A message may tag several agents, and each tagged
  agent runs once for that message.
- **AGT-11 — The context window.** A run sees the tagging message plus the last N messages in that channel that the
  tagging user can see. N is operator-configurable, with a default of 20, and an agent may ask for fewer. Previous
  versions are never included.
- **AGT-12 — Reply lifecycle.** An agent's reply may be deleted by a server administrator or by the user who tagged
  the agent. A reply is never edited. Otherwise it follows the same retention and deletion rules as any other
  message.
- **AGT-13 — Disclosure of external agents.** An agent that uses a provider outside the deployment carries an
  "External" badge wherever it is listed or suggested, and its details name the provider. Before a user first tags
  a given external agent, they see a notice that they must acknowledge. The notice names the provider and says
  that copies sent there are not deleted when messages are deleted in Concord (MSG-11). This refines AGT-6.
- **AGT-14 — Failures are shown to the tagging user only.** When a run fails, the tagging user gets a transient
  notice saying the agent could not answer. Nothing is posted in the channel.
- **AGT-15 — Concord sets no usage limits.** The first release has no Concord-side rate limit or usage budget for
  agent runs; usage limits are enforced by the model provider. When a provider refuses a call because of a limit,
  the run fails under AGT-14.
- **AGT-16 — No retry after a crash.** A run that a crash interrupts is marked failed at startup and is never
  retried. The tagging user gets the AGT-14 notice and may tag the agent again.
- **AGT-17 — Run records.** Each run, and each tool call within it, is recorded durably in PostgreSQL. A record
  holds the agent, the tagging user, the channel, the tool name, the outcome, the time, and the token usage. It
  never holds prompts, arguments, results, or message content. Records are kept for 90 days by default, and the
  operator can change that. Instance administrators may view every record; a server administrator may view the
  records for that server's channels. No confirmation step comes before a tool call.
- **AGT-18 — Replies are posted only when complete.** A reply is posted once it is complete. While a run is in
  progress, the channel shows a transient "Agent X is working" indicator, which carries no content.
- **AGT-19 — Delegated choices.** The implementer chooses safe, operator-overridable defaults for the run
  concurrency cap and the per-run timeout, and chooses how runs are queued and dispatched inside the single backend
  process (ARCH-2). These choices fall under DOC-2.

## Consequences

- Agents never write to Concord's chat state, so prompt injection cannot make an agent delete, post, or change
  anything in Concord beyond its own reply. It can still steer the agent's calls to outside services. Those calls
  are bounded by the agent's own credentials and by which channels it has been added to, and they are recorded
  under AGT-17.
- AGT-17 lets an instance administrator see content-free run metadata for servers they are not a member of. The
  metadata covers which agent ran, who tagged it, and in which channel. This is a narrow, deliberate exception
  beside ADM-6, and it grants no access to channels, messages, or membership.
- Reserving agent identifiers means a newly built agent whose identifier matches an existing username cannot
  register. Spec `09` makes that a startup failure.
- `09-backend-agents.md` is updated to these decisions. Its questions AG1 to AG14 are closed.
