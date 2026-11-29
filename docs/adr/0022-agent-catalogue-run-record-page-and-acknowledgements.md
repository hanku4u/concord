# 0022 Agent catalogue readers, run-record page, and acknowledgement lifecycle

- **Status:** accepted, 2026-11-28
- **Supersedes:** nothing. Adds AGT-21, AGT-22, AGT-23, and AGT-24 to ADR 0016.

## Context

Carrying out `09` dev-plan stage 1 left four points no decision settled:

1. `05` now lists the registered agents so that a server administrator can choose one to add, but no record says
   who may read that list.
2. `05` exposes run-record reads under AGT-17, but no page in the first release shows them.
3. ADR 0020 Q15b lists what account deletion removes. It predates the agents' disclosure acknowledgements, so it
   does not say what happens to them.
4. An acknowledgement covers the external set the notice named (`09` P16), but nothing tied the acknowledgement
   request to the notice the user actually saw, so a change between showing and acknowledging could be covered by an
   acknowledgement of an older notice.

The user answered all four.

## Decision

- **AGT-21 — Who may list the registered agents.** Only server administrators and instance administrators may list
  the agents registered in the build. Any other account is refused with `Forbidden`.
- **AGT-22 — A run-record administration page.** The first release has a read-only administration page for agent
  run records, beside the audit page. It shows the run records for the servers the viewer administers, and an
  instance administrator sees every server's records. It uses the existing run-record reads and grants nothing
  beyond AGT-17.
- **AGT-23 — Account deletion removes acknowledgements.** Deleting an account deletes its acknowledgements of
  external agents' notices, together with its other personal state (ADR 0020 Q15b).
- **AGT-24 — An acknowledgement names the notice it covers.** The acknowledgement request carries a fingerprint of
  the provider and external service destinations the notice showed. If the agent's current external set differs,
  the backend refuses the acknowledgement with `AgentDisclosureChanged`, and the frontend shows the updated notice
  again.

## Consequences

- `03` gains a matrix row for listing the registered agents, and `05`'s agent-list row cites AGT-21.
- `07` adds the run-record page to its host agent surfaces, with a test; `09` stage 8 and `07` stage 7 build the
  page.
- `01`, `05`'s account-deletion row, and `09` add acknowledgements to what account deletion removes.
- `05` carries the fingerprint in the acknowledgement request and adds `AgentDisclosureChanged`; `09` P16 and `07`
  P50 handle the refusal.
