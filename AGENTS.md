# Concord

Concord is a web application for about 500 users, not necessarily all at once: private, invitation-only chat
servers with channels, 1:1 direct messages, and real-time text chat. It is a single repository with a FastAPI
backend (distributed on PyPI), a Vue frontend (published on npm), and PostgreSQL. Developers can plug
PydanticAI agents into the backend, and server administrators add them to channels, where they answer when tagged.

The user requires the full specification set to be completed and reviewed before any implementation code is
written. Write specifications; wait for the user to ask for implementation after that set is complete.

## Where things live

| File | Holds |
| --- | --- |
| `docs/adr/0016-consolidated-first-release-decisions.md` | **Every accepted decision**, with stable IDs (`AUTH-6`, `ADM-9`, …); ADRs 0017 to 0021 amend it (0018 and 0019 add backend agents; 0020 answers every remaining spec question by question ID; 0021 records the review's decisions and corrections). These are the user's requirements; do not contradict them. |
| `docs/open-decisions.md` | Every open item: decisions that need the user, and choices delegated to the implementer. |
| `docs/01`–`09-*.md` | The proposed specifications. They cite decision IDs instead of restating decisions. |
| `docs/adr/0001`–`0015-*.md` | Superseded by 0016. Kept unchanged as the rationale for each decision; read them for *why*, never for *what*. |
| `docs/README.md` | Specification and ADR conventions: filenames, numbering, frontmatter, status, review, testing, dev plans. |

Ranger 1 reads the decisions that bear on a task and summarizes them in the brief. Open ADR 0016 yourself when the
brief doesn't cover a point, or when you are proposing to change a decision.

## Rules for agents

- **Decisions.** ADR 0016 is authoritative. If a task needs something it rules out, or contradicts it, say so and
  ask; never choose a design silently. Where 0016 omits or misstates something a superseded record decided, the
  superseded record applies and 0016 is corrected (DOC-3).
- **Open items.** Anything under "Needs the user" in `docs/open-decisions.md` is the user's to decide: ask before
  settling it in a specification. Items under "Delegated to the implementer" are the implementer's choice within
  the stated constraint (DOC-2), recorded with the implementation's pinned dependencies.
- **New decisions.** When the user approves a design, record it as the next `docs/adr/NNNN-short-title.md` (0022
  is next). Name the ADR 0016 IDs it adds or changes, and update ADR 0016 (superseding the affected IDs
  explicitly), `docs/open-decisions.md`, and the affected specifications in the same change.
- **No duplication.** Specifications and this file cite decision IDs; they do not copy decision text. Keep each
  rule in one place.
- **Contradictions.** When documentation and an accepted decision disagree, correct the documentation. Approved
  policy changes only through a new record (DOC-3).

## Current state: planning, no code

The repository contains documentation only: this file, `docs/README.md`, the decision record ADR 0016 with the
superseded ADRs 0001–0015 kept for rationale, the amending ADRs 0017 to 0021, `docs/open-decisions.md`, and nine
`proposed` specifications:

1. `01-product-domain.md` — product and domain model
2. `02-authentication-and-sessions.md` — registration, sign-in, sessions, setup, abuse prevention, recovery
3. `03-roles-and-permissions.md` — authorization model and action matrix
4. `04-messaging-and-realtime.md` — messaging, event log, ordering, delivery, deletion, restore boundary
5. `05-api-surface-and-generated-types.md` — HTTP and WebSocket contract, errors, pagination, generated types
6. `06-packaging-deployment-and-operations.md` — packaging, configuration, topology, migrations, backup, restore
7. `07-frontend-extensibility.md` — the trusted build-time frontend extension API v1
8. `08-federation-boundaries-and-coherence.md` — constraints that keep later federation possible
9. `09-backend-agents.md` — PydanticAI agents plugged in through a backend interface, tagged in channels

On 2026-11-28 the ADRs were merged into ADR 0016 and the specifications were condensed against it. That pass changed no
policy. ADR 0020 then answered every remaining first-release question, and ADR 0021 recorded the pre-implementation
review's decisions. Every specification stays `proposed`; none is approved for
implementation, and promoting one to `active` follows `docs/README.md`.

The repository has no application code, build files, frontend or backend directories, tests, or dependency
manifests. Nothing builds, tests, or serves yet, so take any command, directory name, or framework convention from
the files as they appear rather than from how projects like this usually look. The frontend and backend directory
names are undecided.

## Repository rules

The global agent rules in `~/.config/opencode/AGENTS.md` apply here, including the documentation pass before
every commit and the rule that commands requiring root are handed to the user to run.
