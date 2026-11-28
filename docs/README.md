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

`README.md` and the files under `adr/` are not specification documents; the frontmatter rules below apply to
`NN-short-description.md` files.

## Specification files

- Put spec docs directly under `docs/`, not in a subdirectory.
- Name them `NN-short-description.md`: a two-digit, zero-padded `NN` and a short hyphenated description, for
  example `01-product-domain.md`.
- `NN` is unique in this directory and increases monotonically: a new document takes one more than the
  highest number already assigned. Never renumber an existing document, and never reuse a number after a
  document is superseded or abandoned.
- Specification numbers are independent of ADR numbers. Neither sequence consumes numbers from the other.

## Architecture decision records

- ADRs live in `docs/adr/` as `NNNN-short-title.md`, four digits starting at `0001`.
- `0001-first-release-architecture.md`, `0002-product-domain-decisions.md`,
  `0003-authentication-security.md`, `0004-session-credential-origin-and-cookie-hardening.md`,
  `0005-credential-transport-origin-strictness-and-csrf.md`,
  `0006-handshake-time-authentication-and-subdomain-approval.md`,
  `0007-highest-server-role-counts-as-administrator.md`,
  `0008-two-role-ladder-instance-administrators-and-channel-grants.md`,
  `0009-instance-administrator-server-recovery.md`,
  `0010-instance-administrator-membership-deletion-ledger-and-delivery-time-authorization.md`,
  `0011-invitation-secrecy-administrator-accountability-and-safe-markdown.md`,
  `0012-first-release-defaults-sessions-authority-messaging-and-extensibility.md`,
  `0013-known-password-change-and-administrator-channel-access.md`,
  `0014-hardening-directions-and-delegated-engineering-choices.md`, and
  `0015-administrator-lifecycle-restore-safety-markdown-and-invitation-defaults.md` are accepted; the next ADR is
  `0016`.
- Read `0001`, `0002`, `0003`, `0004`, `0005`, `0006`, `0007`, `0008`, `0009`, `0010`, `0011`, `0012`, `0013`,
  `0014`, and `0015` before drafting; a spec must not contradict an accepted ADR.
- An ADR records a user-approved architecture decision, or a product/domain decision the user wants later
  specifications to treat as fixed; it is written after approval, not before. It carries `Status` and
  `Supersedes` lines under its title, as `0001` does, rather than the frontmatter used by spec docs.
- A decision that replaces an accepted ADR is recorded as a new ADR that supersedes the old one; do not rewrite
  the accepted record's decision in place. A decision that changes one clause while the rest of the record stands
  states the change in full, names the clause and the record, keeps the earlier record's status and wording, and
  supersedes nothing; `0010` and `0012` do this, and a reader must apply the records together. An ADR that only
  narrows settings an earlier record left open, without changing what that record decided, does not supersede it:
  name the earlier record in the new ADR, keep the earlier record's status `accepted`, and leave its wording
  alone. `0004` refines `0003` this way, `0005` refines both `0003` and `0004`, `0006` refines `0003`, `0004`,
  and `0005`, `0007` refines `0002`, and `0008` refines `0002` and `0007`. `0009` adds a recovery guarantee beside
  `0002`, `0007`, and `0008` without changing what any of them decided and supersedes none of them. `0010` narrows
  open items in `0002`, `0008`, and `0009`, and changes one clause of `0001`: the rule that PostgreSQL holds all
  durable state and that anything kept elsewhere is reconstructible from it now admits one exception, the deletion
  ledger. `0010` states that exception and its scope in full, keeps `0001`'s status and wording, and supersedes
  nothing; no other external durable store is approved. `0011` narrows open items in `0002` and `0003` — invitation
  code
  secrecy, a separate acceptance rate-limit domain, the audit rule for administrator content access and
  recovery, and safe Markdown rendering — and adds audit coverage beside the powers `0002`, `0009`, and `0010`
  already grant. It supersedes nothing, and `0005`'s exclusion of session credentials and handshake tickets from
  URLs is unchanged; an invitation code is not one of those values. `0012` narrows open items across `0001` to
  `0011` — session lifetime, cookie and CSRF settings, password hashing and policy, deployment setup, handshake
  presentation and revalidation, instance-administrator representation, appointment, event ordering and delivery,
  event payloads, pagination, the Markdown scheme and image policy, API versioning, generated types, deployment
  topology, migrations, and the frontend extension interface. It changes two stated clauses rather than narrowing
  them: `0002`'s private-channel creator-revocation power no longer applies while the creator counts as a server
  administrator, and `0001`'s versioned extension interface is the frontend's, with backend extensibility
  source-level only. It keeps both records' status and wording and supersedes nothing, following `0010`'s
  treatment of the clause of `0001` it changed; a reader must apply the records together. `0013` narrows ADR
  0003's open self-service password change item — a signed-in account may change a password it knows in v1, while
  self-service reset and recovery stay excluded, and the operation, confirmation, audit, and remaining session
  behaviour were left open — and confirms that ADR 0012's exclusion of creator revocation covers a member
  instance administrator.
  It supersedes nothing. `0014` narrows open items in `0003`, `0010`, `0011`, and `0012`. It closes a revoked
  session's WebSocket connection without waiting for revalidation, while a lost resource authorization keeps
  filtering only that resource; establishes the source a rate limit counts through the deployment's trusted proxy
  chain; requires durable audit records, high-entropy invitation codes stored as digests, an independently
  protected and verifiable deletion ledger, and a frontend extension v1 with a versioned manifest and at least one
  navigation contribution point. It also delegates enumerated engineering choices to the implementer within
  approved constraints and permits reported documentation contradictions to be corrected without changing approved
  policy. Every numerical value and mechanism those items name stays open, and every earlier record keeps its
  status and wording. `0015` narrows open items in `0002`, `0003`, `0011`, `0012`, `0013`, and `0014`, and applies
  the zero-administrator invariant and restore gate recorded in `0009` and `0010`: server administrators may
  appoint and demote members, with demotion bounded by the zero-administrator invariant; further instance
  administrators are appointed and removed by an operator-run command-line action; a known-password change ends
  the account's other sessions while the current one stays; an instance administrator may end a session but may
  never reset a password; an audit record is written with the audited action and the action fails if the record
  cannot be written; a restore enforces expired edit-history retention and invalidates every session and
  outstanding invitation before exposure, while a password changed after the backup may be lost and safe recovery
  is unresolved; the Markdown subset is restricted to ordinary
  formatting, lists, quotes, code, and links, with disallowed links inert and images not loaded; and the invitation
  encoding with the safe default rate-limit thresholds is the implementer's choice. It delegates the generator,
  migration tool, cursor encoding, and counter serialization within the covering specification's constraints. It
  supersedes nothing and every earlier record keeps its status and wording.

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
answered, and only the user decides the answer.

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

The conventions stage is complete with this file. Each area has a `proposed` spec doc that keeps its open
questions until the user resolves them. Every doc above was drafted before ADR `0012`, ADR `0013`, ADR `0014`,
and ADR `0015`; reconciliation passes have aligned all eight with all four, and reconciliation with `0015` is
complete. Each has had an individual review, and the independent whole-set coherence and security reviews have
run: their objective findings were corrected in three verified passes with targeted stale-phrase checks, and both
reviews confirm the ADR `0015` security properties are consistently reflected. Alignment is not approval: those
reviews raised minor concerns that stay unapplied until the user asks, and substantive implementation decisions
remain open. The table's statuses stay `proposed` until the user's resolutions are done, so this page authorizes
no code; implementation begins only when the user asks separately, after the documented process flips a doc to
`active`.
