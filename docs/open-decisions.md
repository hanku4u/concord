# Open decisions

This file lists every open item in the specification set. Decisions already made are in
`adr/0016-consolidated-first-release-decisions.md`. Each item carries the question ID its owning spec uses:
`Q` = `01`, `A` = `02`, `R` = `03`, `M` = `04`, `S` = `05`, `O` = `06`, `E` = `07`, `F` = `08`,
`AG` = `09`. The spec holds
the detail. Where several specs ask the same question, the owning spec's ID comes first and the others are given
as "also".

It has three parts:

1. (Interpretations to confirm: none remain. I-1 to I-4 were confirmed in ADR 0017.)
2. **Needs the user.** Decisions that only the user makes, grouped into topics so each topic can be settled in a
   single conversation.
3. **Delegated to the implementer.** Choices delegated under DOC-2, either by ADR 0016 itself or by ADR 0017's
   approval of the mechanism and naming list.

Each delegated choice is recorded with the implementation's pinned dependencies. When the user answers an item, the answer is recorded in a new ADR, and the item is removed here and in its spec
in the same change.

## 1. Interpretations to confirm

None remain. ADR 0017 confirmed all four: audit records are stored in PostgreSQL (AUD-5), database backups include
event-log rows (RT-8), session lifetime and cookie attributes are not configurable (AUTH-16), and the concurrency
mechanism for ADM-9 and SRV-2 is delegated.

## 2. Needs the user

### Before the first release

**G1 Identity and names**
- Q1a — How is the instance identity established (configured, generated, or derived from the URL), and what is
  its format? Q1b — Does an instance have a display name?
- Q2a — Are usernames case-sensitive, and how are they normalized? Q2b — What lengths, characters, and reserved
  names are allowed? Q2c — Can a username change, and is the old one released?
- Q3a — Is a display name required, and does it default to the username? Q3b — What constraints apply, and who
  may change it? Q3c — How does the UI tell apart accounts that share a display name? (also A3: what
  registration collects)

**G2 Registration and sign-in**
- A2a — Does registration collect an email address: never, optionally, or required? A2b — Is any verification
  other than email needed before first sign-in? A2c — May an operator later close open registration?
- A4 — Does registration sign the new account in? A5 — Is there one generic sign-in failure, or are an unknown
  username and a wrong password told apart?
- A11 — Can a client tell no session, an expired session, and a revoked session apart? (also S5d: does a refused
  handshake reveal its cause?)
- A13 — Is multi-factor authentication in the first release?

**G3 Sessions**
- A1b — Is the cookie persistent, with an expiry tied to the 30-day or idle limit, or a session cookie? A1d — How
  is the CSRF token issued, is it bound to the session, how does it rotate, how long does it live, and which
  requests carry it?
- A6a — How many concurrent sessions may an account hold, if there is a limit? A6b — May an account list and end
  its own sessions? A6c — Does sign-out end one session or all of them?
- A20b — Which digest algorithm and comparison rule protect stored session credentials? A21b — How quickly must
  HTTP refuse a revoked session?
- A25 — Is a request at exactly the 30-day or 7-day deadline accepted? A26 — What counts as authenticated use
  that resets the idle window?
- A23a — When a session only expires and is not revoked, is its WebSocket closed or its next exchange refused?
  (also R5d)

**G4 Passwords, recovery, and credentials**
- A7a — Is the 12–128 length counted in code points, bytes, or graphemes, and is the password normalized? A7b — Do
  composition, common-password, or breached-password checks apply? A7c — What are the Argon2id parameters, and
  are hashes rehashed on sign-in? A7d — Where is the policy enforced, and what does a refusal say?
- A9a — Is there any recovery path that is not self-service: none, operator reset, recovery codes, or email?
  A9b — How are users told there is no recovery?
- A12 — May an account have zero local credentials, or several?
- A15a — Must the current password be re-entered to change it? A15b — How are concurrent password changes
  handled? A15c — Does a change reset the idle window? A15d — Is a user's own change audited? A15e — Where is it in
  the UI?

**G5 Rate limiting and proxy trust**
- A8b — Is each limit keyed by client source, by account, or both? A8e — Does the proxy or the application
  enforce each limit, and are the windows fixed or sliding, and how long? (also Q7g for invitation acceptance)
- A8c — Which proxies are trusted, how many hops, which headers, and what happens on an ambiguous chain? (also
  Q7h) A8d — What happens when no trusted proxy is configured: refuse, fall back to the socket address, or fail to
  start?
- A8f — Are lockout, CAPTCHA, or proof-of-work added on top? Q7i — Is invitation issuance limited?

**G6 Origins, TLS, and the deployment edge**
- A22a — Which schemes and ports may an origin entry use? A22b — How are origins normalized and compared, and
  what counts as malformed? A22c — Does an invalid origin configuration stop the process?
- O3a — Is the proxy a documented contract or a shipped sample for one product, and who manages certificates?
  (also S6d) O3g — May the backend terminate TLS itself? (also S6c)
- O3d — Is there a loopback development mode, and how is it gated? (also S6a) O3e — What CSP is served, and
  does the proxy or the backend set it? (also S6b, E5b: what an extension needing a relaxation requires)
- O7b — Are health endpoints public, authenticated, or network-restricted? O7i — Is proxy access logging
  allowed at all, given SRV-13?

**G7 Setup and instance-administrator commands**
- A10a — What are the setup command's name, flags, prompts, and packaging? (also Q6a) A10b — How does the
  operator supply the first administrator's password? (also O9e) A10c — What happens on a re-run, an interrupted
  run, or a lost bootstrap credential? (also O9i)
- A10d — What shape does the appoint/remove command take, how does it identify the account, and does it run
  live or stopped? (also Q6b, O9f) A10e — Does removing the authority end that account's sessions? (also Q6c,
  O9g)

**G8 Instance-administrator powers and DM disclosure**
- R6b — What further powers, if any, do instance administrators have where they are members? (also Q6d) How does
  an instance administrator find or select a DM conversation to view under DM-2? (`08` I9; part of Q6d)
- R6e — Where, when, and in what words are users told that instance administrators can read DMs? (also Q6f)
- Q13c — May any administrator edit another account's message? Q13d — May instance administrators delete DMs?
  M5d — Do instance administrators receive live DM events?
- A19a — May an administrator end one session, all of an account's sessions, or either? A19b — What interface
  and confirmation does that use? A19c — May they end another instance administrator's session?

**G9 Servers and channels**
- Q5a — Is a server name required, and must it be unique? Q5b — Is server creation unlimited? Q5c — Can a server
  be renamed or deleted, and by whom? (also R6n: server deletion against ADM-9 and SRV-2)
- Q9a — What rules govern channel names, is uniqueness enforced, and how are channels ordered? Q9b — Is the
  first channel private, non-private, or the creator's choice? Q9c — Who may rename or delete channels other
  than the last?

**G10 Roles and permissions**
- R1a — What do Member and Administrator grant beyond the decided rights? (also Q11a) R1c — Must every member
  hold a position? (also Q11g) R1d — Is the ladder editable? (also Q11b)
- R3a — Do permission overrides exist in v1? R3b — If so, how do they work? (also Q11b)
- R2a — Is an appointment immediate or accepted, is there a confirmation step, and what is the response for a
  non-member target? R2b — Is a demotion target consulted or notified? (also Q11e) R2f — Are role changes
  audited?
- R2d — What hierarchy restrictions apply among administrators, for example demoting the creator or a member
  instance administrator? (also Q11c) R2e — Is role removal distinct from demotion? (also Q11d) R2g — Can
  recovery or any other route grant Administrator? (also Q11f)
- R6a — Is authorization deny-by-default for actions no decision mentions? R6f — May an administrator remove
  themselves through the removal path? R6g — May an administrator demote themselves? R6h — Does a denial reveal
  whether the resource exists? (also M5c) R6j — May authorization be cached, and how stale may it be? R6m — Which
  "other administrators" may delete server messages? (also Q13b)

**G11 Server recovery**
- R2c — Which account receives the restored status, how does recovery reach a server the actor doesn't belong
  to, and what does it leave behind? (also Q6e) ADM-9 needs a member administrator and ADM-11 grants the actor
  no membership, so the answer must also cover a server with no member who can be appointed.

**G12 Private channels**
- R4b — May an added member add or remove others? R4g — What does managing a channel cover beyond membership?
  R4i — Can a channel switch between private and non-private?
- R4d — What happens when the creator loses administrator status? (also Q10d) R4e — Does removal followed by
  rejoin clear a grant, when exactly is a grant cleared, and does the creator's entitlement return after a
  rejoin? (also Q10a–c) R4h — Is a creator who is removed treated like one who leaves?
- R4f — Do newly added members see earlier messages? R4j — Does revoking the creator affect their earlier
  messages? R6o — Are access changes and removals audited beyond AUD-1?

**G13 Invitations**
- Q7a — After v1, may any member still invite? Q7b — What entropy floor and length do codes have? Q7c — Which
  digest algorithm, salt or pepper, and lookup method are used?
- Q7d — Are links offered, through which other channels, and how does a link meet SRV-13? Q7e — Are
  revocation, targeting, and reissue supported? Q7f — Does a refused acceptance consume the code? Q7j — How is a
  repeat membership attempt answered?

**G14 Messages and direct messages**
- Q12a — Is one conversation reused per pair of accounts? Q12b — Is self-messaging allowed? Q12c — Is read state
  tracked?
- Q13e — Does a deleted message leave a placeholder? Q14g — Are threads, reactions, or mentions in v1? M2f — Is
  there a WebSocket write path, or are sends HTTP-only?
- M6a — What exact Markdown syntax is supported? (also Q14b) M6b — How is a disallowed link displayed? M6c — How
  is image syntax displayed? (also Q14c) M6d — Is code highlighted? (also Q14d) M6e — Where is rendering done?
  (also Q14e) M6f — Is the stored form source text? (also Q14f) M6g — What is the body length limit? (also Q14a)

**G15 Account lifecycle**
- Q15a — Can an account be deactivated or deleted, and by whom? Q15b — What happens to its memberships,
  messages, and DMs? Q15c — Can its username be reused?

**G16 Real-time delivery**
- M1a — Where do control events go, and what order do they have relative to messages? M1b — Is any order needed
  across streams?
- M2a — Where is the replay cursor held? M2c — On queue overflow, does the client disconnect and resync, or are
  events dropped and the cursor marked stale?
- M3a — What retention model and default does the event log use, and is it configurable? M3b — Does retention
  differ by event type? M3c — Do event rows in backups (RT-8) follow the 90-day default or their own period? M3d — Are purges
  audited?
- M5a — Is authorization also checked at subscribe and reconnect? M5b — Is there any timing bound beyond the
  delivery check? (also R5b) M5c — What is the client told on a refusal? (also R6h)

**G17 Audit**
- A18a — Which events are audited beyond AUD-1? (also O9h: instance-administrator appointment and removal; A15d;
  R2f; R6o) Storage is decided: PostgreSQL (AUD-5).
- A18c — How long are records kept? A18d — Who may read them, and through what interface? A18e — What is the
  full field set, and are refused attempts recorded? (also R6d, O7e retention and readers, O7f, Q13f)

**G18 Deletion, backup, and restore**
- M4a — Is a tombstone kept, with what contents, and for how long? M4e — How are edit/delete races and deletion
  followed by re-creation resolved? M4g — What happens to a deleted message's event rows? (also Q16f: replicas,
  caches, purge timing)
- M4b — What does the ledger contain, where is it stored, how is it protected, and how is its retention
  enforced? (also O6a–c, Q16d) M4c — How are the ledger and the reapply verified, and what evidence results?
  (also O6d)
- M4d — Is a restore run in quarantine, and in what order is the reapply done against new writes? (also O6e,
  O6f) O6g — What evidence shows a restore completed retention enforcement and session and invitation invalidation?
  (How they are carried out is delegated as M4h.)
  (also Q16e; `04` lists this as M4h in part 3)
- M4f — Who may authorize a restore, and is it audited? (also O6h, O6i; `06` P42 already says "the operator or a
  delegate performs" one)
- M4i — How is a password changed after the backup handled safely? (also O6j, Q16g; MSG-9 approves nothing yet)
- Q16b — What retention values are accepted, when does a version's age start, and how is the boundary treated?
- O5a — What are the backup mechanism, type, and schedule? O5b — How are backups encrypted, stored, and access
  controlled? O5c — How are backups verified, and how are restore drills run? O5d — What are the RPO and RTO?
  O5e — Who may take backups? O5f — How is the 90-day expiry enforced? (also Q16c)

**G19 Packaging, operations, and secrets**
- O1a — What are the package names and publishing owner? O1b — Is there one shared version or independent
  versions? O1c — Does the npm package carry prebuilt assets, source, or both? (also E1a) O1d — How is
  publishing authenticated, and are signing and provenance used?
- O2c — Which settings must come only through the secret channel? O9a — Where do secrets come from? O9b — How
  are they rotated? O9c — Are there least-privilege runtime and migration database roles?
- O4c — Is expand-and-contract required? O4e — Does the backend refuse to serve on a schema mismatch? O7d — How
  long are ordinary logs kept?
- O8a — What are the capacity targets? O8b — What upgrade downtime and notification apply? O8d — What
  frontend/backend skew window is allowed? (also S1c) O8e — Who authorizes a rollback?

**G20 Frontend extensions**
- E1b — What form does an extension package take? E2a — Is the API a narrow set of host services or a plugin
  object? E2b — Which manifest fields exist? E2c — Do capability declarations exist?
- E3a — What is the compatibility scheme within v1? E3b — Is there a deprecation window? E4a — Is there an
  enable/disable flag at build time?
- E5a — Are review, signing, or provenance required for extensions? E5c — How are operators and users told that
  extensions can read DMs?
- E6a — What is the navigation point's contract? E6b — Are there further v1 extension points? E6c — What are the
  composition rules when several extensions combine? E6d — Which points may receive sensitive content?
- E7a — Do extensions get a storage service? E7b — What must the documentation say about extension copies of
  content? E8a — Are requests host-service-only, or may extensions use a direct client?
- E9a — How is a broken extension disabled? E9b — Is there a performance budget? E9c — How are failures
  surfaced? E9d — What support is promised?

**G21 Backend agents** — none open. ADRs 0018 and 0019 decided the feature (AGT-1 to AGT-19).

### Can wait until after the first release

- A24 — Which method proves account control before GitLab SSO linking, and what happens on a username match
  without proof? (AUTH-15)
- S1a — How is `/api/v1` deprecated and retired?
- Q4b — How are remote identities told apart from local ones? E8b — May extensions show remote entities?
- F1–F12 — Federation scope and order, instance identity and discovery, trust and governance, identity mapping,
  remote membership and authorization, cross-instance DMs, delivery, authentication and revocation, deletion and
  restore, audit and abuse handling, versioning, and the boundary with scaling, SSO, and extensions (see `08`).

## 3. Delegated to the implementer (DOC-2)

### Named in ADR 0016

- The OpenAPI-to-TypeScript generator, its version, and its command (API-1; `05` D-items, `06` D1).
- The migration tool, and whether migrations run automatically or as an operator step (OPS-3; `06` D2).
- The cursor encoding (API-3).
- The per-stream counter's serialization (RT-2; `04` D1).
- The Markdown renderer and its pinned version (MSG-10).
- The invitation code encoding (SRV-12).
- Safe default rate-limit thresholds, which the operator can override (AUTH-14; `02` A8a).
- Agent run concurrency cap and timeout defaults, and in-process run queueing (AGT-19; `09`); the pinned
  `pydantic-ai` version.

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
  enforcement of the 30-second check; A23c close code and reason; A23d keepalive and subscription re-check.
- **`03`:** R1b whether member floors are stored as permissions or as baseline rights; R5a extra checks at subscribe
  and handshake; R5c in-process revocation path (same as A23b and A23c); R5e refusal message shape; R6i denial
  error identifiers; R6k audit coupling (same as A18f); R6l concurrency for ADM-9 and SRV-2.
- **`04`:** M2b replay-to-live handoff order (RT-3); M2d queue size; M2e resync thresholds and the
  `ReplayUnavailable` name; M2g handling of unknown event types (API-2); M2h dispatcher poll interval; M4h how a
  restore carries out MSG-8 steps 2–5 (the evidence it produces stays with `06` O6g); M5e push invalidation beyond RT-5; M6h
  renderer proof tests.
- **`05`:** S1b WebSocket version signalling; S2a error envelope shape; S2b status mapping, and defining
  `ContractVersionMismatch`, which `07` cites but `05` does not yet define; S3a page size; S3b history paging
  direction; S3c list order and tie-break; S3d invalid-cursor response; S4a types-only output or a client; S4b
  artifact locations and how the CI check runs; S4c schema hash recorded in the output; S4d a separate schema for
  WebSocket frames; S5a frame names; S5b close codes after the upgrade; S5c wire form of a handshake refusal;
  S6d proxy product; S6e proxy timeouts; S6f health checks.
- **`06`:** O2a configuration format and precedence; O2b behaviour on an unknown key; O2d operational error
  identifiers; O3c proxy timeouts; O4a how migration versions and checksums are recorded; O4b migration lock; O4d
  non-transactional migrations; O4f extension migrations; O7a log format and sink; O7c metrics; O7g audit
  coupling (same as A18f); O7h access-log configuration that keeps invitation codes out of logs (SRV-13); O8c
  shutdown drain bound; O9d database role names.
- **`07`:** E2d manifest serialization and import layout; E4b build tool, package manager, and lockfile; E8c how
  an extension obtains the schema record.
