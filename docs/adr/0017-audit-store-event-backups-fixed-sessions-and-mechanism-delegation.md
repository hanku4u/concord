# 0017 Audit store, event rows in backups, fixed session settings, and mechanism delegation

- **Status:** accepted, 2026-11-28
- **Supersedes:** none. Adds AUD-5, RT-8, and AUTH-16 to ADR 0016 and extends DOC-2's list of delegated choices.

## Context

After the merge into ADR 0016, `docs/open-decisions.md` listed four interpretations of existing decisions for
the user to confirm (I-1 to I-4). It also listed a group of mechanism and naming choices proposed for delegation
to the implementer. The user confirmed all four interpretations and approved the delegation as a whole.

## Decision

- **AUD-5 — Audit records are stored in PostgreSQL.** This follows from ARCH-3: the only approved durable store
  outside PostgreSQL is the deletion ledger. Retention, readers, the field set, and whether refused attempts are
  recorded stay open (`02` A18c–e).
- **RT-8 — Database backups include event-log rows.** A backup is a copy of PostgreSQL state (ARCH-3), so it
  holds the event log. The open question is now only whether those rows follow the 90-day backup default or have
  a retention period of their own (`04` M3c).
- **AUTH-16 — Session lifetime and cookie attributes are not configurable.** The values in AUTH-6 and AUTH-7 are
  fixed in the product, and no operator configuration key changes them.
- **DOC-2 extension — further delegated choices.** The choices listed under "Delegated to the implementer" in
  `docs/open-decisions.md` at this record's date are delegated under DOC-2's terms: each choice must satisfy the
  constraint its specification states, it is recorded with the implementation's pinned dependencies, and a choice
  that would change a property is a new decision. That list includes the concurrency mechanism that keeps ADM-9
  and SRV-2 true under concurrent operations (former I-4). DOC-2's exclusions are unchanged and override anything
  on that list.

## Consequences

- `02` A18b, `06` O7e (storage), and `04` T35 no longer wait on an open storage question.
- `04` M3c is narrowed to the retention period of event rows in backups.
- No configuration key may be added for session lifetime or cookie attributes.
- The delegated mechanism items leave each specification's open questions and move to its delegated-choices
  list.
