# 0020 Answers to the remaining first-release questions

- **Status:** accepted, 2026-11-28
- **Supersedes:** none. It answers the questions listed as "Needs the user" in `docs/open-decisions.md` (topics G1–G20)
  and defers the post-release items. It narrows ADR 0016's ADM-5, ADM-11 (through ADM-14), MSG-9 (through MSG-12), and
  AUTH-12, which ADR 0016 marks in place. ADR 0021 revises its A1d, Q9c, M4b, M4c, and M4i. ADR 0023
  revises its O1a, O1b, and O1c / E1a.

## Context

On 2026-11-28 the user delegated every remaining open question to Claude ("use your judgement to close out these
remaining open questions"). This record holds those answers. They are accepted decisions with the same force as any
other, and the user may revise any of them through a later record.

The answers are keyed by the question ID the owning spec uses (`Q` = `01`, `A` = `02`, `R` = `03`, `M` = `04`,
`S` = `05`, `O` = `06`, `E` = `07`). Cite one as "ADR 0020 Q2a". Where several specs asked the same question, the
answer is given once and the other IDs are listed beside it. Throughout this record, "configurable" means the
operator may change a value through configuration, and the value given is the default.

The answers follow five principles: deny by default, disclose as little as possible, fail closed, choose the
simplest thing that works for about 500 users in a single process, and keep the federation constraints intact
(`08`).

## Decisions

### G1 Identity and names

- **Q1a** The operator sets the instance identity at setup (AUTH-13). It is a lowercase DNS name, normally the
  deployment's public host, and it never changes afterwards. It is never derived from a request.
- **Q1b** An instance has an operator-configurable display name, which defaults to its identity.
- **Q2a** Usernames are case-insensitive: they are folded to lowercase before storage and comparison.
- **Q2b** A username is 3–32 characters from `a–z`, `0–9`, `.`, `_`, and `-`. It starts with a letter or digit and
  never ends with `.` or `-`. These names are reserved: `admin`, `administrator`, `root`, `system`, `concord`,
  `support`, `operator`, `everyone`, `here`, `channel`, `deleted`, and every agent identifier (AGT-9).
- **Q2c** A username cannot be changed in the first release, and it is never released for reuse (Q15c).
- **Q3a / A3** A display name is optional and defaults to the username. Registration takes a username, a password,
  and an optional display name, and nothing else.
- **Q3b** A display name is 1–64 code points after NFC normalization and trimming, with no control or
  format characters. Only the account itself may change it.
- **Q3c** Wherever a display name appears, its `@username` appears beside it in member lists and on profiles, and on
  hover in messages.

### G2 Registration and sign-in

- **A2a** Registration collects no email address. **A2b** No verification step of any kind. **A2c** The first
  release has no operator switch to close registration (ID-3).
- **A4** A successful registration signs the new account in.
- **A5** A failed sign-in always gets the same generic "invalid username or password" refusal. Registration can
  still reveal that a username is taken, and the registration rate limit bounds that.
- **A11 / S5d** Clients cannot tell a missing, expired, or revoked session apart, because all three get the same
  unauthenticated refusal. A refused WebSocket handshake likewise gets one undifferentiated refusal, and the cause
  is recorded only in the server log, never including the credential.
- **A13** The first release has no multi-factor authentication.

### G3 Sessions

- **A1b** The session cookie is persistent, with an expiry equal to the session's absolute deadline (30 days from
  creation). The server enforces the idle timeout and never refreshes the cookie.
- **A1d** The CSRF token works as follows:
  - **Generation and storage:** one token per session, at least 128 bits from a CSPRNG. Only its SHA-256 digest is
    stored, beside the session.
  - **Issuance:** returned in the body of the authenticated session-read operation.
  - **Use:** every state-changing request carries it in a request header. That covers `POST`, `PUT`, `PATCH`, and
    `DELETE`, including sign-out and password change.
  - **Rotation:** at sign-in and at a password change.
  - **Unauthenticated requests:** registration and sign-in have no session to bind a token to, so they are
    protected by requiring an `Origin` header that exactly matches the approved origin (WS-3 to WS-6 rules).
- **A6a** An account may hold up to 10 concurrent sessions. An 11th sign-in revokes the oldest session, and that
  session's WebSocket closes (WS-8).
- **A6b** An account can list its own sessions (creation time, last use, and a coarse client description) and can
  end any of them.
- **A6c** Sign-out ends only the current session. "Sign out everywhere else" is the A6b operation.
- **A20b** The stored session digest is the SHA-256 of the credential. A request looks up the session by that
  digest and compares in constant time. Because the credential carries at least 128 bits of entropy, no salt is
  needed.
- **A21b** A revoked session is refused on the next HTTP request after the revocation commits, because every
  request reads current session state. No cache may delay that.
- **A25** A request at exactly the absolute or idle deadline is refused, the same "valid before, invalid at" rule as
  invitations (SRV-11).
- **A26** Authenticated use means an authenticated HTTP request or a WebSocket handshake. Event delivery and the
  30-second revalidation do not count.
- **A23a / R5d** A session that expires without being revoked has its WebSocket closed by the revalidation that
  detects the expiry, within 30 seconds, with the same close code as a revoked session.

### G4 Passwords, recovery, and credentials

- **A7a** Passwords are normalized to NFC, and length is counted in code points after normalization (AUTH-9).
- **A7b** There are no composition rules. A password found in a bundled common-password list of at least 10,000
  entries is rejected; the check runs offline. No breached-password service is queried.
- **A7c** Argon2id runs with 64 MiB of memory, 3 iterations, parallelism 1, a 16-byte salt, and a 32-byte output,
  stored as a PHC string. The parameters are configurable, but never below 19 MiB and 2 iterations. A stored hash
  with weaker parameters is rehashed at the next successful sign-in.
- **A7d** The policy is checked at registration and at password change. Sign-in never checks it. A refusal names
  the rule that failed: too short, too long, or too common.
- **A9a** The only recovery path is operator-assisted. An operator-run command (`concord account reset-password`)
  sets a random one-time password and shows it to the operator. It revokes every session of the account, requires
  the user to change the password at next sign-in, and is audited. This is an operator action outside the product;
  instance administrators still cannot reset a password in the product (AUTH-12).
- **A9b** The sign-up page and the account settings page both say: "There's no self-service password recovery. If
  you lose your password, contact the operator of this deployment."
- **A12** In the first release an account has exactly one local password. The schema keeps credentials in their own
  table, so a later external identity can link to an account without changing the account's identity.
- **A15a** Changing a password requires re-entering the current one.
- **A15b** Password changes are serialized per account, so the last change to commit wins. A sign-in that races a
  change checks against whichever hash was committed first.
- **A15c** A password change counts as authenticated use.
- **A15d** A user's own password change is audited.
- **A15e** The change is made on the account settings page.

### G5 Rate limiting and proxy trust

- **A8b / A8e / Q7g** The application enforces every limit, using in-memory sliding windows; counters are
  allowed to reset on restart.
  - Registration is keyed by client source over a 1-hour window.
  - Sign-in is keyed separately by client source and by target username over a 15-minute window, and the attempt is
    refused when either limit is reached.
  - Invitation acceptance is keyed by client source and by account over a 15-minute window.
- **A8c / Q7h** The operator configures trusted proxies as an explicit list of IP addresses or CIDR ranges, and only
  `X-Forwarded-For` is honoured. The client source is the rightmost address in the chain that is not a trusted proxy.
  If the header is missing, malformed, or contains only trusted addresses, the client source is the socket peer
  address, and the event is logged.
- **A8d** Outside development mode (O3d), the backend refuses to start when no trusted proxy is configured.
- **A8f** The first release has no account lockout (lockout would let anyone lock out a victim), no CAPTCHA, and no
  proof-of-work.
- **Q7i** Invitation issuance is limited to 20 per account per hour (configurable). Issuance is its own domain,
  separate from the AUTH-14 domains.

### G6 Origins, TLS, and the deployment edge

- **A22a** Approved origins must use `https`, on any port. `http` is accepted only for loopback hosts in
  development mode.
- **A22b** Before comparison, origins are normalized: the scheme and host are lowercased, the host is converted to
  IDNA A-labels, and default ports are dropped. They are then compared exactly. A value is malformed if it fails to
  parse, carries a path, query, fragment, or userinfo, or names more than one origin.
- **A22c** An invalid origin configuration stops the process at startup.
- **O3a / S6d** The proxy requirements are published as a contract that any reverse proxy can meet, and an nginx
  sample configuration ships with it. The operator manages certificates.
- **O3g / S6c** The backend never terminates TLS. Only the proxy does.
- **O3d / S6a** A development mode exists. It requires an explicit setting, binds only to loopback, allows plain
  `http` for loopback origins, and logs a warning at startup. If it is enabled while bound to a non-loopback
  address, the process refuses to start.
- **O3e / S6b / E5b** The proxy serves a Content Security Policy that Concord specifies: `default-src 'self'`,
  `script-src 'self'`, `style-src 'self'`, `img-src 'self' data:`, `connect-src 'self'` plus the deployment's
  `wss:` origin, `object-src 'none'`, `base-uri 'none'`, `form-action 'self'`, and `frame-ancestors 'none'`. The
  first release has no route by which an extension relaxes this policy, so an extension that needs a relaxation
  cannot be used.
- **O7b / S6f** Liveness and readiness endpoints are unauthenticated and return only a status. They expose no
  versions, counts, or configuration.
- **O7i** Proxy access logging is allowed, because invitation codes travel in the URL fragment (Q7d), which never
  reaches a server.

### G7 Setup and instance-administrator commands

- **A10a / Q6a** Setup is `concord setup --username <name>`, part of the backend package's CLI. It runs against the
  configured database.
- **A10b / O9e** The setup password is entered at an interactive prompt that does not echo it, or supplied with
  `--password-stdin`. It is never accepted as a flag or an environment variable.
- **A10c / O9i** Setup runs in a single transaction that creates the administrator and marks setup complete, so an
  interrupted run leaves nothing and can be run again. After setup completes, a re-run is refused. A lost bootstrap
  credential is recovered with A9a or by appointing another instance administrator with A10d.
- **A10d / Q6b / O9f** Instance administrators are appointed and removed with `concord admin grant --username <name>`
  and `concord admin revoke --username <name>`, which identify the account by username. The commands work against a
  running deployment, because authority is read from current state on every check.
- **A10e / Q6c / O9g** Removing the authority does not end the account's sessions, because the authority is
  re-evaluated on each check.
- **O9h** A grant or revoke is audited, with "operator" as the actor.

### G8 Instance-administrator powers and DM disclosure

- **R6b / Q6d** Instance administrators have no powers beyond the confirmed ones.
  - To view a DM, an instance administrator names the two accounts; there is no listing or search of
    conversations. Each view is audited (DM-2).
- **R6e / Q6f** Two places carry the notice "Instance administrators can read direct messages. Each access is
  recorded.":
  - the header of every DM conversation, permanently;
  - a notice the user must acknowledge before sending their first DM.
- **Q13c** No administrator may edit another account's message. **Q13d** Instance administrators may not delete
  DMs. **M5d** Instance administrators receive no live DM events; viewing a DM is an HTTP read.
- **A19a** An instance administrator may end one of an account's sessions or all of them. **A19b** This is done from
  an administration page, after a confirmation step. **A19c** It may be another instance administrator's session.
  Every such action is audited.

### G9 Servers and channels

- **Q5a** A server name is required: 1–100 code points, not unique. **Q5b** Server creation is unlimited.
- **Q5c / R6n** A server administrator may rename the server, or delete it after typing its name to confirm.
  Deleting a server deletes every message in it under MSG-4 and records the deletion in the ledger (M4b). The
  deletion is audited. ADM-9 and SRV-2 stop applying once the server no longer exists.
- **Q9a** A channel name is 1–80 characters from `a–z`, `0–9`, `-`, and `_`, unique within its server
  (case-insensitive). Channels are listed alphabetically.
- **Q9b** The first channel is non-private. Its name is suggested as `general`, and the creator may change it.
- **Q9c** A channel may be renamed or deleted by a server administrator or by its creator while the creator still
  has access. The last channel still cannot be deleted (SRV-2).

### G10 Roles and permissions

- **R1a / Q11a** Member holds exactly the confirmed floors. Administrator holds the ADM-4 powers, plus renaming and
  deleting the server (Q5c), renaming and deleting any channel (Q9c), and managing agents (AGT-3). Nothing else is
  granted.
- **R1c / Q11g** Every member holds exactly one position at all times.
- **R1d / Q11b** The role ladder cannot be edited in the first release. **R3a** There are no permission overrides,
  so **R3b** does not arise.
- **R2a / Q11e** An appointment takes effect immediately, with no acceptance step. The interface asks the acting
  administrator to confirm. Appointing a non-member is refused with `NotAMember`.
- **R2b** A demotion is not put to the target. The target learns of it through the membership event, and the
  acting administrator confirms first.
- **R2f** Appointments and demotions are audited.
- **R2d / Q11c** Beyond ADM-9 and ADM-12, there are no restrictions among administrators. Any server administrator
  may demote or remove any other, including the creator.
  - A member instance administrator is an administrator through their instance authority, not their ladder
    position, so demoting them changes nothing. They can be removed from the server, subject to ADM-9.
- **R2e / Q11d** There is no role removal separate from demotion.
- **R2g / Q11f** Recovery can grant Administrator (G11). No other route besides appointment exists.
- **R6a** Authorization denies by default. **R6f** An administrator cannot remove themselves through the removal
  path; leaving is how they exit. **R6g** An administrator may demote themselves, subject to ADM-9.
- **R6h / M5c** A caller who cannot see a resource gets `NotFound`. `Forbidden` is returned only when the caller can
  see the resource but lacks the permission.
  - A non-member acting on a server gets `NotFound`.
  - `NotAMember` is used only when the *target* of an action is not a member, for example an appointment (R2a).
- **R6j** Authorization results are never cached. Every check reads current state.
- **R6m / Q13b** Only server administrators may delete other members' server messages. That includes member
  instance administrators; non-member instance administrators may not.

### G11 Server recovery

- **R2c / Q6e** Recovery is an in-product operation for instance administrators.
  - **Finding servers.** An administration page lists the servers that have no member administrator, by name and
    identifier only.
  - **Listing.** The operation lists the server's current members by display name and username only, with no
    content.
  - **Granting.** The acting instance administrator picks one member, who receives the Administrator position.
  - **Servers with no members.** The acting instance administrator may make themselves the member and
    Administrator, which creates their membership. This is the only way recovery confers membership.
  - **What remains afterwards.** Only the new position and the audit record.

### G12 Private channels

- **R4b** An added member cannot add or remove other members.
- **R4g** Managing a channel means adding and removing members, renaming it, and deleting it.
- **R4i** A channel cannot switch between private and non-private in the first release.
- **R4d / Q10d** When the creator loses administrator status but stays a member, they keep creator management while
  their access stands. From that moment the revoke power applies to them.
- **R4e / Q10a–c** A grant is cleared at the moment the member departs, by leaving or by removal. A creator who
  departs and later rejoins does not get back creator entitlement and must be added like anyone else.
- **R4h** A removed creator is treated the same as one who leaves (SRV-6).
- **R4f** A newly added member sees the channel's full current history.
- **R4j** Revoking the creator's access leaves their earlier messages in place.
- **R6o** Private-channel access changes, member removals, and channel deletions are audited.

### G13 Invitations

- **Q7a** Any member may issue invitations, and that remains the policy.
- **Q7b** A code carries 128 bits of CSPRNG entropy. Its encoding is delegated (SRV-12).
- **Q7c** The stored digest is the SHA-256 of the code. Because the code is high-entropy, no salt is needed, and
  acceptance looks the code up by its digest.
- **Q7d** Invitation links carry the code in the URL fragment (`#…`), which browsers never send to a server or in
  `Referer`. That satisfies SRV-13. The code can also be copied as a bare value. No email or other delivery channel
  exists.
- **Q7e** The issuer, or any server administrator, may revoke an invitation. Invitations are never targeted at a
  particular account, and an expired one is replaced by issuing a new one.
- **Q7f** A refused acceptance (rate limit, expiry, already a member) does not consume the code. When two
  acceptances race, the one that commits first wins and the other is refused.
- **Q7j** An account that is already a member is refused with `AlreadyMember`, and the code is not consumed.

### G14 Messages and direct messages

- **Q12a** Each pair of accounts has exactly one conversation, which is reused. Each participant can list their own
  conversations, showing the other participant and the last activity. **Q12b** An account may message
  itself. **Q12c** Each account's last-read position is tracked per channel and per conversation. It is never shown
  to other accounts, so there are no read receipts.
- **Q13e** A deleted message leaves a placeholder ("Message deleted") that shows its author and time but no content.
- **Q14g** The first release has no threads, no reactions, and no user mentions. Agent tags (AGT-10) are the only
  tags.
- **M2f** Writes go over HTTP only. The WebSocket carries delivery and subscriptions, not writes.
- **M6a / Q14b** The supported Markdown is the CommonMark syntax for:
  - emphasis (`*`, `_`) and strong text (`**`);
  - inline code and fenced code;
  - bullet and ordered lists;
  - blockquotes;
  - links: inline links and autolinks.

  Headings, tables, HTML, and reference-style links render as literal text.
- **M6b** A disallowed link renders as its literal source text, not as a link.
- **M6c / Q14c** Image syntax renders as a link whose label is the alt text, provided the URL's scheme is allowed;
  otherwise it renders inert. Nothing is fetched.
- **M6d / Q14d** There is no syntax highlighting.
- **M6e / Q14e** The frontend renders messages with the pinned renderer, and the server stores only the source
  text.
- **M6f / Q14f** The stored form is the source text.
- **M6g / Q14a** A message body is at most 4,000 code points.

### G15 Account lifecycle

- **Q15a** An account may delete itself after re-entering its password. Deletion is refused while the account is the
  sole member administrator of any server (ADM-9). An operator may deactivate or reactivate an account with
  `concord account deactivate` or `reactivate`: deactivation blocks sign-in and ends every session. Both actions are
  audited.
- **Q15b** Deleting an account:
  - ends its memberships;
  - keeps its messages, attributed to "Deleted account";
  - leaves its DMs to the other participant;
  - removes its sessions and credentials;
  - clears its display name.
- **Q15c** The username of a deleted account is never reused.

### G16 Real-time delivery

- **M1a** Membership, role, and private-channel events travel on a separate control stream for each server, and
  personal events (such as session and notice events) on a stream for each account. No order is promised between a
  control event and a message event.
- **M1b** No order across streams is needed.
- **M2a** The client holds the replay cursor, as the last counter it has seen in each stream. The server stores no
  cursors.
- **M2c** When a delivery queue overflows, the server closes the connection with a close code meaning "resync
  required", and the client resyncs over HTTP.
- **M3a** Event-log rows are kept for 7 days (configurable, at least 1 day). A client whose cursor is older resyncs
  over HTTP.
- **M3b** Retention is the same for every event type.
- **M3c** Event-log rows in backups follow backup retention (RT-8); they carry no message body (RT-4).
- **M3d** Purges are logged operationally, not audited.
- **M5a** Authorization is also checked when a client subscribes and when it reconnects, so access that is already
  lost is refused early. The RT-5 delivery check stays the gate.
- **M5b** There is no timing bound beyond the delivery check.
- **M5c** When access to a stream is lost, the client receives a `stream_ended` frame that names the stream and
  gives no reason.

### G17 Audit

- **A18a** These are audited in addition to AUD-1:
  - a user's own password change (A15d);
  - instance-administrator grants and revokes (O9h);
  - operator password resets, account deactivation, and account reactivation (A9a, Q15a);
  - role changes (R2f);
  - member removals, private-channel access changes, and channel deletions (R6o);
  - server deletion (Q5c);
  - server recovery;
  - every restore (M4f).
- **A18c** Audit records are kept for 1 year (configurable, at least 90 days).
- **A18d** Instance administrators read audit records through a read-only page in the product, and operators can
  read them in the database. Reading the audit log is not itself audited.
- **A18e** Each record holds an identifier, the time, the actor (an account, or "operator"), the action, the target
  type and identifier, the server where one applies, and the outcome. Refused attempts at audited administrator
  actions are also recorded, with outcome "denied".

### G18 Deletion, backup, and restore

- **M4a** A deleted message keeps a tombstone: its identifier, stream, counter, author, creation and deletion times,
  and whether the author or an administrator deleted it. It carries no content and lasts as long as its channel or
  conversation. The Q13e placeholder is shown from it.
- **M4e** An edit and a delete of the same message are serialized by a lock on the message row.
  - If the delete commits first, the edit gets `NotFound`.
  - If the edit commits first, the delete then removes both versions.
  - Message identifiers are never reused, so a deleted message can never be re-created.
- **Q16f** The first release has no database replicas (ARCH-2). The frontend keeps message bodies only in memory,
  never in persistent browser storage. It drops a deleted message as soon as it receives the deletion event or
  resyncs.
- **M4g** A deleted message's event-log rows carry no content (RT-4) and expire with normal event retention.
- **M4b / O6a–c / Q16d** The ledger works as follows:
  - **Format.** An append-only file of JSON lines.
  - **Location.** Storage separate from the database and from its backups: a different volume or host, or object
    storage with write-once retention.
  - **Contents of an entry.** A sequence number, a time, an action, the target identifiers, and the SHA-256 of the
    previous entry. No content is ever stored.
  - **Actions recorded.** Message deletion, server deletion, and password-change events (account and time only;
    see M4i).
  - **Write order.** An entry is written and fsynced *before* its deletion transaction commits. If the transaction
    then fails, a cancellation entry is appended. If a crash leaves an entry pending, startup checks the live
    database and appends a cancellation when the target still exists. A crash that loses both the database and the
    cancellation would delete a message whose deletion never committed. That error deletes rather than reveals, the
    safe direction.
  - **Protection.** The backend appends to the file itself, through a file opened in append-only mode. The file
    sits on storage where the backend's OS user can append but cannot truncate, rewrite, or delete, enforced by an
    append-only file attribute or by write-once object retention. Only `concord ledger prune` can remove entries, and
    it runs as a separate operator account.
  - **Retention.** Entries are kept for the backup retention period plus 7 days, and `concord ledger prune` enforces
    it.
- **M4c / O6d** Verification checks three things:
  - the hash chain is unbroken;
  - the ledger reaches back past the backup's point in time. The database records the ledger's head hash
    periodically, and that head must appear in the chain;
  - after the reapply, no target an entry names still exists in the restored data.

  The result is written as a restore receipt holding the counts and the sequence range applied.
- **M4d / O6e / O6f** A restore runs `concord restore` with the backend in restore mode. Restore mode refuses all
  user HTTP and WebSocket traffic with `503`. The steps run in this order:
  1. verify the ledger;
  2. reapply deletions;
  3. enforce retention;
  4. invalidate every session and invitation;
  5. lock the accounts affected by M4i;
  6. verify the result.

  No user writes can happen in between, and restore mode ends only when every step succeeds.
- **O6g** The restore receipt records the counts from each step and is stored in the restored database.
- **M4f / O6h / O6i** A restore is authorized by the operator running the command with database access. It is
  audited by a record written into the restored database at completion, naming the backup and the receipt.
- **M4i / O6j / Q16g** Every password change, including an operator reset (A9a), is recorded in the ledger by
  account and time only, never with a hash. A
  restore locks every account whose password changed after the backup point. Signing in to a locked account is
  refused until an operator reset (A9a). An old password can therefore never authenticate again after a restore.
  This extends the deletion ledger to password-change entries. It is the only addition to the ledger's scope, and it
  holds no secret.
- **Q16b** Edit-history retention accepts 1–3,650 days. A version's age is measured from the moment a newer version
  replaced it, and the version expires at exactly the end of the period.
- **O5a** The supported minimum is a daily `pg_dump` in custom format. Operators may use point-in-time recovery
  tooling instead, provided it meets the same retention and protection rules.
- **O5b** Backups are encrypted with an operator-managed key and stored off the database host, and only the
  operator role can reach them.
- **O5c** Each backup is checked with `concord restore --verify-only` against a scratch database. A full restore
  drill runs every quarter.
- **O5d** The targets are a recovery point within 24 hours and recovery within 4 hours.
- **O5e** Only the operator takes backups.
- **O5f / Q16c** The backup tooling deletes backups older than the retention period: 90 days, configurable from 7 to
  365 days. Ledger retention follows it (M4b).

### G19 Packaging, operations, and secrets

- **O1a** The working package names are `concord-server` on PyPI and `@concord-chat/web` on npm, to be confirmed
  as available at first publication. The project's CI publishes them.
- **O1b** Both packages share one release version. The API contract version (API-2) is separate.
- **O1c / E1a** The npm package carries both the source with a build scaffold, needed for extensions, and prebuilt
  assets, for deployments without extensions.
- **O1d** Packages are published through trusted publishing (OIDC from CI) with provenance attestations. No
  long-lived publish token is used.
- **O2c / O9a** Secrets come only from mounted files or environment variables, which the configuration names by
  path or variable. They include the database passwords, model-provider and agent service credentials, and any
  keys. There is no secret-manager integration.
- **O9b** Rotating a secret requires a restart, and the documentation describes the procedure.
- **O9c** The database has two roles. The runtime role may read and write data only. The migration role owns the
  schema.
- **O4c** A destructive schema change uses expand-and-contract across two releases. A single-release irreversible
  migration is allowed only when the release notes say so and require a pre-upgrade backup.
- **O4e** The backend refuses to serve when the schema is older or newer than its package expects.
- **O7d** Ordinary logs are kept for 30 days (configurable) and carry no content.
- **O8a** The capacity targets are 500 accounts, 200 concurrent WebSocket connections, 50 messages a second at peak,
  and delivery within 500 ms at p95.
- **O8b** Upgrades may involve a few minutes of downtime. Releases are announced through the changelog.
- **O8d / S1c** The frontend and backend of one release are deployed together. The backend reports its version, and
  the frontend shows a "please reload" banner when the two differ. Nothing is refused.
- **O8e** The operator authorizes rollbacks.

### G20 Frontend extensions

- **E1b** An extension is an npm package or a local directory, listed in the build configuration.
- **E2a** The API is a narrow set of host services with typed extension points.
- **E2b** The manifest's fields are `id`, `version`, `interfaceVersion`, `entry`, and `contributes`.
- **E2c** There are no capability declarations.
- **E3a** The major interface version is the one an extension declares. Minor versions are additive.
- **E3b** A deprecated surface stays until the next major version.
- **E4a** There is no enable/disable flag; the build list is the only switch.
- **E5a** Extensions need no signing. The build records every extension's name and version in a build manifest,
  and the operator is responsible for what they include.
- **E5c** The operator documentation warns that extensions can read everything the user can, DMs included, and an
  "About" page lists the installed extensions to every user.
- **E6a** The navigation point's contract has these parts:
  - a label;
  - an icon, from the host's icon set or as an SVG component;
  - the component rendered in the main pane;
  - a numeric order;
  - an optional visibility predicate, which receives only whether the current user is an administrator of the
    current server.

  Each contribution renders inside its own error boundary.
- **E6b** The navigation point is the only extension point in v1.
- **E6c** Contributions are sorted by order and then by id, and a duplicate id fails the build. Each contribution
  must be keyboard-reachable and labelled.
- **E6d** No extension point receives message content directly. An extension that fetches content does so through
  the host request service, with the user's authority.
- **E7a** There is no storage service. An extension may use browser storage under a key prefix of its own, and the
  host clears that prefix at sign-out.
- **E7b** The documentation states that copies an extension makes are outside the deletion guarantee.
- **E8a** Extensions make requests only through the host request service, which keeps CSRF handling and the error
  envelope in one place.
- **E9a** A broken extension is disabled by rebuilding without it.
- **E9b** There is no performance budget in v1.
- **E9c** Failures appear in the error boundary and the browser console. There is no diagnostic mode.
- **E9d** The project supports no third-party extension code. The upgrade guide lists every interface change.

### Deferred until after the first release

These are not decided. Each will be answered in the specification for its later feature:

- **A24** SSO linking and proof of account control, with GitLab SSO.
- **S1a** Retiring `/api/v1`, when a `v2` exists.
- **Q4b, E8b, F1–F12** Remote identities and federation, in the federation specification (ARCH-7).

## Consequences

- No first-release question remains open. `docs/open-decisions.md` keeps only the deferred items and the delegated
  choices.
- Five answers go furthest, and the user should review them first:
  - A9a adds operator-assisted password reset.
  - M4i extends the deletion ledger to password-change entries, so an old password can never authenticate again
    after a restore.
  - M4b fixes the ledger's write-before-commit design.
  - R2c lets recovery make the acting instance administrator a member when a server has none.
  - Q5c lets server administrators delete a whole server.
- Specifications `01` to `07` are updated to cite these answers and to unblock the tests that waited on them.
