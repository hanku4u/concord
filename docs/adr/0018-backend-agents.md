# 0018 Backend agents defined with PydanticAI

- **Status:** accepted, 2026-11-28
- **Supersedes:** EXT-4 in ADR 0016, replaced by EXT-5. Adds AGT-1 to AGT-6 and MSG-11.

## Context

The user asked for a new first-release feature. Developers define agents in the FastAPI backend using
PydanticAI; each agent serves its own purpose with its own set of tools. Agents can be added to chats, and they
respond only when specifically tagged. The feature appears in no earlier record or specification.

Four points needed the user's decision, because each touched an existing decision or the security model:

1. **The extension boundary.** EXT-4 ruled out any backend plugin API, hook registry, or stable internal
   interface. The user wants developers to have free rein to build their own agents, through an interface defined
   in the code that lets a new agent be plugged in. That is a deliberate exception to EXT-4, limited to agents.
2. **Placement.** Server administrators add agents to channels. Agents are not available in direct messages in
   the first release.
3. **Model providers.** Any PydanticAI provider the operator configures is allowed, including external APIs.
   Users are told which agents send content off the deployment. Copies held by a provider are outside Concord's
   deletion guarantee.
4. **Authority.** An agent sees only what the user who tagged it can see, and its tools can never do more than
   that user could.

## Decision

- **AGT-1 — Agents are defined in backend code with PydanticAI.** A developer defines an agent in the backend
  source using PydanticAI, giving it its own purpose, instructions, model, and toolset. Agents are part of the
  backend build: trusted and build-time, under EXT-1. The runtime loads no agent code from outside the build.
- **AGT-2 — A defined in-code interface plugs agents in.** The backend provides a defined, documented interface,
  made up of an agent contract and a registration point. Through it a developer adds a new agent without changing
  Concord's own code. This is the only formal backend extension interface. Whether the interface carries a
  version number and a compatibility promise across releases is open (`09` AG1).
- **EXT-5 (replaces EXT-4) — Backend extensibility is source-level, apart from the agent interface.** Except for
  the agent interface in AGT-2, the backend has none of the following: a plugin API, a hook registry, a manifest, a
  dynamic loader, contributed routes, permissions, roles, or event types, or a stable internal module API. Its
  internals carry no compatibility promise. Operators extend the backend by changing or adding source, including
  migrations, in their own build of the backend package, and they maintain those changes themselves. Any further
  backend interface needs its own decision.
- **AGT-3 — Server administrators add agents to channels.** A server administrator may add an agent to any channel
  of the server, private channels included, and may remove it. In the first release, agents cannot be added to
  direct-message conversations.
- **AGT-4 — An agent responds only when tagged.** An agent that has been added to a channel acts only on a message
  in that channel that specifically tags it. It never responds to a message that does not tag it, and it never
  posts unprompted.
- **AGT-5 — An agent works within the tagging user's view and authority.** When tagged, an agent sees only content
  the tagging user can currently see in that channel. Its tools can never do more than the tagging user could do
  in their place. An agent's toolset may narrow that authority further, and it never widens it.
- **AGT-6 — The operator configures model providers.** An agent may use any PydanticAI model provider the
  operator configures, including services outside the deployment. Users are shown which agents send content
  outside the deployment.
- **MSG-11 — Provider copies are outside the deletion guarantee.** Content sent to a model provider outside the
  deployment is outside Concord's control and outside the deletion guarantee in MSG-4 and MSG-8, in the same way
  as copies that recipients save themselves (MSG-5). This approves no other retention by Concord.

## Consequences

- Specification `09-backend-agents.md` gives the design and the remaining open questions (AG1 and onward).
- Specs 01, 03, 04, 05, 06, 07, and 08 each need a small amendment; `09`'s first dev-plan stage carries them out.
- Message content can now leave the deployment, so disclosure (AGT-6) and the deletion exclusion (MSG-11) are
  user-visible obligations.
- Agent tools act for users, so every tool action must pass through the same authorization as a request from the
  tagging user. Prompt injection is a design risk to address, not an edge case.
- Tests stay hermetic: PydanticAI's `TestModel` or `FunctionModel` stands in for real models, and setting
  `models.ALLOW_MODEL_REQUESTS = False` makes any real model request fail the test.
