# Open decisions

This file lists every open item in the specification set. Decisions already made are in
`adr/0016-consolidated-first-release-decisions.md`. Each item carries the question ID its owning spec uses: `Q` =
`01`, `A` = `02`, `R` = `03`, `M` = `04`, `S` = `05`, `O` = `06`, `E` = `07`, `F` = `08`, `AG` = `09`. The spec
holds the detail. Where several specs ask the same question, the owning spec's ID comes first and the others are
given as "also".

It has three parts:

1. **Interpretations to confirm.** None remain; ADR 0017 confirmed I-1 to I-4.
2. **Needs the user.** None for the first release. ADRs 0020 and 0021 answered them all. Only the deferred
   post-release items remain.
3. **Delegated to the implementer.** Choices delegated under DOC-2, either by ADR 0016 itself or by ADR 0017's
   approval of the mechanism and naming list.

Each delegated choice is recorded with the implementation's pinned dependencies. When the user answers an item, the
answer is recorded in a new ADR, and the item is removed here and in its spec in the same change.

## 1. Interpretations to confirm

None remain. ADR 0017 confirmed all four: audit records are stored in PostgreSQL (AUD-5), database backups include
event-log rows (RT-8), session lifetime and cookie attributes are not configurable (AUTH-16), and the concurrency
mechanism for ADM-9 and SRV-2 is delegated.

## 2. Needs the user

### Before the first release

None. On 2026-11-28 the user delegated every remaining question, and ADR 0020 answers G1–G20 by question ID. G21
(agents) was settled by ADRs 0018, 0019, and 0021 (AG15). To revisit an answer, record a new ADR that names the
question ID.

### Deferred until after the first release

These are not decided. Each will be answered in the specification for its later feature (ADR 0020):

- A24 — the proof-of-control method for linking GitLab SSO, and the outcome when it is missing (AUTH-15).
- S1a — how `/api/v1` is deprecated and retired once `v2` exists.
- Q4b, E8b, F1–F12 — remote identities and federation (`08`; ARCH-7).

## 3. Delegated to the implementer (DOC-2)

This section lists the delegations that ADRs name. Specs also make smaller mechanism and naming choices, marked
"(delegated, DOC-2)" in the text, such as `04` D3 and D4, `05` D7–D9, `03` R6p, and `06`'s ledger segment format.
Those are recorded in the owning spec and are reviewed with it; they are not repeated here.

### Named in ADR 0016

- The OpenAPI-to-TypeScript generator, its version, and its command (API-1; `05` D1, `06` D1). Closed at `06` stage
  1: `openapi-typescript` 7.13.0.
- The migration tool, and whether migrations run automatically or as an operator step (OPS-3; `06` D2).
- The cursor encoding (API-3).
- The per-stream counter's serialization (RT-2; `04` D1).
- The Markdown renderer and its pinned version (MSG-10).
- The invitation code encoding (SRV-12).
- Safe default rate-limit thresholds, which the operator can override (AUTH-14; `02` A8a).
- Agent run concurrency cap and timeout defaults, and in-process run queueing (AGT-19; `09`); the pinned
  `pydantic-ai` version and provider client libraries.

### Mechanism and naming choices (ADR 0017)

ADR 0017 delegated these. Each spec states the constraint the choice must satisfy, and DOC-2's exclusions still
apply.

- **`01`:** Q4a identifier form (ID-1); Q7k invitation rate-limit key names; Q7l invitation error identifiers; Q9d
  concurrency for last-channel deletion (SRV-2); Q13a transport of `EditWindowExpired`; Q16a retention key name.
- **`02`:** A1a cookie name suffix; A1c CSRF token field or header name; A1e CSRF error identifier; A7e stored hash
  encoding; A8g rate-limit configuration keys, ranges, and refusal identifier; A14 session read path and cleanup;
  A15f password-change HTTP shape; A18f atomic coupling of audit record and action (AUD-4); A19d end-session
  refusal identifier; A20a credential length and encoding (at least 128 bits); A21a whether revocation deletes or
  marks the row; A22d origin configuration keys and malformed-origin reporting; A23b revocation propagation and
  enforcement of the 30-second check; A23c close code and reason; A23d keepalive (subscription re-checks are decided
  by ADR 0020 M5a).
- **`03`:** R1b whether member floors are stored as permissions or as baseline rights; R5c in-process revocation
  path (same as A23b and A23c); R5e refusal message shape; R6i the audit-write-failure identifier
  (`AuditWriteFailed`) and the remaining denial identifiers; R6k audit coupling (same as A18f); R6l concurrency for
  ADM-9 and SRV-2.
- **`04`:** M2b replay-to-live handoff order (RT-3); M2d queue size; M2e resync thresholds and the
  `ReplayUnavailable` name; M2g handling of unknown event types (API-2); M2h dispatcher poll interval; M4h how a
  restore carries out MSG-8 steps 2–5 (the evidence it produces stays with `06` O6g); M5e push invalidation beyond
  RT-5; M6h renderer proof tests.
- **`05`:** S1b WebSocket version signalling; S2a error envelope shape; S2b status mapping; S3a page size; S3b
  history paging direction; S3c list order and tie-break; S3d invalid-cursor response; S4a a typed fetch helper over
  the types-only output (S4b is closed at `06` stage 1); S4c schema hash recorded in the output; S4d a separate
  schema for WebSocket frames; S5a frame names; S5b close codes after the upgrade; S5c wire form of a handshake
  refusal; S6e proxy timeouts. (S6d and S6f are decided by ADR 0020 O3a and O7b.)
- **`06`:** O2a configuration format and precedence; O2b behaviour on an unknown key; O2d operational error
  identifiers; O3c proxy timeouts; O4a how migration versions and checksums are recorded; O4b migration lock; O4d
  non-transactional migrations; O4f extension migrations; O7a log format and sink; O7c metrics; O7g audit
  coupling (same as A18f); O7h access-log configuration that keeps invitation codes out of logs (SRV-13); O8c
  shutdown drain bound; O9d database role names.
- **`07`:** E2d manifest serialization and import layout; E4b build tool, package manager, and lockfile; E8c how
  an extension obtains the schema record.
