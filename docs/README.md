# Concord documentation

This directory holds Concord's specifications and architecture decision records. Specifications describe
intent; accepted ADRs record architecture decisions and user-approved domain decisions that later
specifications must not contradict. The repository is in a planning phase: neither authorizes application
code. The user requires the complete specification set — every area listed under "Planned specification
areas" below — to be finished and reviewed before any application code is written. Even a complete and
reviewed set is not implementation approval: implementation starts only when the user asks for it separately,
as `AGENTS.md` directs. A proposed specification may keep open questions, and a design recorded in a proposal
is still not implementation approval.

- `README.md` — this file; conventions for every document here.
- `NN-short-description.md` — specification documents, directly in this directory.
- `adr/NNNN-short-title.md` — architecture and approved domain decision records.
- `open-decisions.md` — every open item across the set, classified as needing the user or delegated to the
  implementer.

`README.md`, `open-decisions.md`, and the files under `adr/` are not specification documents; the frontmatter
rules below apply to `NN-short-description.md` files.

## Specification files

- Put spec docs directly under `docs/`, not in a subdirectory.
- Name them `NN-short-description.md`: a two-digit, zero-padded `NN` and a short hyphenated description, for
  example `01-product-domain.md`.
- `NN` is unique in this directory and increases monotonically: a new document takes one more than the
  highest number already assigned. Never renumber an existing document, and never reuse a number after a
  document is superseded or abandoned.
- Specification numbers are independent of ADR numbers. Neither sequence consumes numbers from the other.

## Architecture decision records

- ADRs live in `docs/adr/` as `NNNN-short-title.md`, four digits starting at `0001`. Each carries `Status` and
  `Supersedes` lines under its title rather than the frontmatter used by spec docs.
- `0016-consolidated-first-release-decisions.md` is the single accepted record of current decisions. Each decision
  has a stable ID (`ARCH-3`, `AUTH-6`, `ADM-9`, …). Read it before drafting; a spec must not contradict it.
- `0001` to `0015` are superseded by `0016` and kept unchanged apart from their status line, as the rationale for
  the decisions `0016` lists. Read them for why a decision was made, never for what it is.
- An ADR records a user-approved decision and is written after approval, not before. ADRs `0017` to `0027` amend
  `0016`: `0020` answers the remaining spec questions by question ID, `0021` records the pre-implementation review's
  decisions, `0022` settles four agent points left by `09` stage 1, `0023` ships the prebuilt frontend in the one
  PyPI package, `0024` answers `10` H1 to H4 for the host frontend, `0025` sets the supported browsers, `0026` adds
  the channel can-manage flag, and `0027` approves resolving an account by exact username. The next ADR is `0028`.
- A new decision names the `0016` IDs it adds or changes. In the same change, `0016` is updated: an added decision
  gets a new ID; a changed one is marked superseded by the new record, with its replacement stated in full. IDs are
  never reused or renumbered. `open-decisions.md` and the affected specs are updated in the same change.
- Specs cite decision IDs. They do not restate a decision's text or narrate how a decision was reached; that
  history belongs in the ADR.

## Open decisions

`open-decisions.md` lists every open item, keyed by the question ID the owning spec uses (`Q7a`, `A8`, `R1`, …),
in two groups:

- **Needs the user** — product, policy, security, and authority questions. Only the user answers them.
- **Delegated to the implementer** — choices delegated under DOC-2 (by ADR 0016 or a later amending record), each
  with the constraint it must meet.

A spec may make a mechanism or naming choice that DOC-2's general rule covers. It marks the choice "(delegated,
DOC-2)" where it is made, and reviewers check it with the spec. A choice that touches product, security, or
authority policy is never made this way: it goes to the user and is recorded in an ADR.

A spec's "Open questions" section uses the same groups and IDs. When the user answers a question, the answer
is recorded as an ADR, and the item is removed from `open-decisions.md` and from the spec in the same change.

## Frontmatter and status

Every spec doc starts with YAML frontmatter at the very top, before its title:

```yaml
---
status: proposed
description: One sentence describing what the document covers.
---
```

Both fields are required:

- `status` is `proposed`, `active`, or `superseded`.
  - `proposed` — under review or awaiting decisions. Unanswered open questions are allowed here.
  - `active` — implementation is complete, its tests pass, its acceptance criteria are met, and no open
    question remains unresolved.
  - `superseded` — replaced. Name the replacement with `superseded_by: NN-short-description.md`.
- `description` is one sentence summarizing the document.

A document that replaces an earlier one may name it with `supersedes:`. Mark the earlier document
`superseded` and set its `superseded_by` in the same change, and confirm the named replacement exists.

Missing frontmatter defaults to `proposed`, but a review flags it. An unknown status is an error.

## Open questions

Keep unresolved questions in an "Open questions" section. A document with any unanswered question stays
`proposed`; do not flip it to `active` to get past the question. Only the user may mark a question resolved or
answered, and only the user decides the answer. The section uses the groups described under "Open
decisions". A delegated item is not an unanswered question: it is closed when the implementation records its
choice, which it does in the stage that makes it.

## Review process

Review every new or modified spec doc with the `spec-doc-review` skill before it is implemented. The review
checks, at minimum: location and filename, unique next number, frontmatter and status, description, open
questions, supersession links, named dependencies and versions, specific test cases, acceptance criteria,
configuration keys and defaults, contradictions with other non-superseded documents, dev-plan presence, and
whether the document is implementable as written.

Findings are advice, not edits. Report them to the user and apply them only when the user asks. The reviewer
does not change decisions, statuses, or questions on its own. If the document changes materially after
review, review it again. Applying review findings is still not permission to implement: the whole
specification set must be complete and reviewed first, and implementation then starts only on the user's
separate request.

## Testing and acceptance criteria

Every spec doc has a "Testing" section naming the specific cases the implementation must test; describe the
setup and expected outcome, not just "add tests". Tests are hermetic: no real network access, no wall-clock
sleeps, no dependence on test order, and no writes to real user data or configuration directories. A test that
needs any of those must say how it avoids them.

An "Acceptance criteria" section is optional. Without one, the Testing section must be strong enough to
define done. With one, every criterion must be checkable.

Once the project has dependency manifests or a lockfile, a spec that adds or changes a dependency lists it
under "Additional dependencies" (with specific versions) or "Dependency changes", consistent with those
files. The review checks that consistency; a spec must not cite pins, suite results, or framework files the
repository does not have.

## Dev plans

A spec doc longer than 250 lines needs a "Dev plan" section splitting the work into discrete, sequential
stages. Shorter docs may omit it. A spec that amends earlier specs needs a dev plan whose stage 1 carries out
the amendments, and the amended docs keep their own status until that stage completes.

Implement one stage at a time and append `**Completed YYYY-MM-DD**` to each completed stage. The final
completion step — flipping the doc to `active`, rewording "proposes" to "describes", deleting a completed
"Amendments to previous spec docs" section, and moving its test descriptions into "Testing" — waits for all
stages, passing tests, met criteria, and resolved questions.

## Configuration and errors

A spec doc that adds configuration names each property, its top-level key, the accepted values, and the
default used when the file or value is missing. Check the name against keys other specs already use. When
behavior can fail, name the error cases and the errors returned.

## Planned specification areas

The user approved this order. These are subjects, not reserved filenames: each gets the next unused `NN` when
drafting starts. Status is documentation progress only; nothing here authorizes code.

| # | Area | Status |
| --- | --- | --- |
| 1 | Product and domain model | proposed — `01-product-domain.md` |
| 2 | Authentication and identity | proposed — `02-authentication-and-sessions.md` |
| 3 | Roles and permissions | proposed — `03-roles-and-permissions.md` |
| 4 | Messaging and real-time delivery | proposed — `04-messaging-and-realtime.md` |
| 5 | API surface and generated frontend types | proposed — `05-api-surface-and-generated-types.md` |
| 6 | Packaging and operations | proposed — `06-packaging-deployment-and-operations.md` |
| 7 | Frontend extensibility | proposed — `07-frontend-extensibility.md` |
| 8 | Federation boundaries and coherence | proposed — `08-federation-boundaries-and-coherence.md` |
| 9 | Backend agents (added 2026-11-28, ADR 0018) | proposed — `09-backend-agents.md` |
| 10 | Host frontend (added 2026-11-29 at the user's request) | proposed — `10-host-frontend.md` |

Every area has a `proposed` spec. On 2026-11-28 the specs were condensed against ADR 0016, and ADRs 0020 and 0021
then answered every first-release question. Area 10 was drafted on 2026-11-29; ADR 0024 answered its H1 to H4. A
spec stays `proposed` until its implementation stages are complete and its tests pass, and the documented process
then flips it to `active`.
