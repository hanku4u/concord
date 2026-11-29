---
status: proposed
description: Specifies the host frontend application — the Vue shell, the screens and flows for sessions, accounts, servers, channels, invitations, messages, direct messages, and administration, the live-delivery client with deduplication, resync, and close-code handling, its security and accessibility constraints, local development against a backend, and a staged plan that reaches a working sign-in to send-and-receive flow first.
---

# 10 Host frontend

## Purpose

Area 10, added on 2026-11-29 at the user's request. No other spec owns the host: `07` defines only the extension API
around it, `04` stage 8 the Markdown renderer, and `07` P50 and P51 (built in `09` stage 8) the agent surfaces. This
document specifies the host itself, the Concord frontend application before any extension is added (`07`, "Terms"):
what each screen does, which operations and frames it uses, and how the live client behaves. It builds on ADR 0016 as
amended by ADRs 0017 to 0024 and on the proposed `01` to `09`, and it adds no decision.

Decisions are cited by ADR 0016 ID or as "ADR 0020 <ID>". `P<n>` is this document's proposal; `H<n>` is its question
ID. Operations are named by their `operationId` in `backend/src/concord/openapi.json`; frames by their `05` P24 names.
Rules are cited, never restated: where this document says "per Q5c", the rule is ADR 0020 Q5c's.

This document adds no event type, role, permission, or configuration key. It implements UI-1's session-read field in
stage 1 and UI-2's read in stage 5, both decided by ADR 0024, and UI-6's channel flag (ADR 0026), and adds no
operation beyond theirs.

## Confirmed requirements

| Concern | Decisions and owning specs |
| --- | --- |
| Architecture and origin | ARCH-1, ARCH-4, OPS-1, OPS-2; ADR 0023; `06` P20, P62 |
| Sessions and CSRF | AUTH-2, AUTH-5 to AUTH-8, AUTH-11, AUTH-16; ADR 0020 A1b, A1d, A5, A6a–c, A11, A25; ADR 0021 A1d; `02` P38, P39; `05` P8, P31 |
| Registration and setup | ID-2, ID-3, AUTH-9, AUTH-10, AUTH-13; ADR 0020 A2a–c, A3, A4, A7d, A9b, Q2a–c, Q3a–c |
| Account lifecycle | AUTH-11; ADR 0020 A15a–e, Q15a–c; AGT-23 |
| Servers, channels, membership | ADM-1 to ADM-12, SRV-1 to SRV-14; ADR 0020 Q5a–c, Q9a–c, R1a, R2a–g, R4b–j, R6f–h, Q7a–j |
| Recovery | ADM-11, ADM-14, ADM-15; ADR 0020 R2c |
| Messages | MSG-1, MSG-2, MSG-4, MSG-6, MSG-10; ADR 0020 Q12c, Q13c–e, Q14g, Q16f, M4a, M6a–g |
| Direct messages | DM-1, DM-2; ADR 0020 R6b, R6e, Q12a, Q12b, M5d; ADR 0021 Q15d |
| Live delivery | RT-2 to RT-6, WS-1, WS-2, WS-8, WS-9; ADR 0020 M1a, M2a, M2c, M2f, M3a, M5a–c, A23a; `04` P3, P9, P19; `05` P22 to P30, P33 |
| Errors and contract | API-1 to API-3; `05` P3, P9, P10, P11, P19, P21 |
| Audit surfaces | AUD-1; ADR 0020 A18d, A18e, A19a–c |
| CSP and content | ADR 0020 O3e; `06` P20a; `07` P30, P32 to P35, P49 |
| Extensions and agents | EXT-2, EXT-3; ADR 0020 E5c, E6a, S1c; `07` P20, P22, P27, P46, P50, P51 |
| Host frontend | UI-1 (instance-administrator flag), UI-2 (private-channel access read), UI-3 (visual direction), UI-4 (accessibility); ADR 0024. UI-5 (supported browsers); ADR 0025. UI-6 (channel can-manage flag); ADR 0026 |

## Scope

In scope: the application shell, routing, and session bootstrap; the host request service (`07` P27) that every host
screen uses; every screen and flow listed under "Screens and flows"; the live-delivery client; error presentation;
security and accessibility constraints that follow from existing decisions and UI-4; the default look under UI-3;
local development; tests and dev plan.

Out of scope: the Markdown renderer and its pin (`04` stage 8; MSG-10); the extension build, manifest, navigation
contract, "About" page, and reload banner (`07` stages 1 to 6); the agent surfaces and the run-record page (`07`
P50, P51; `09` stage 8), for which this document provides only the places they mount; backend behaviour, except
UI-1's session-read field, UI-2's access read, UI-6's channel flag, UI-7's username resolution, the audit read for
P20, and the development seed script (Local development, step 4); mobile or desktop applications; push
notifications, presence, typing indicators, search, and unread counts in lists (`05`, "Actions with no first-release
contract").

## Terms

| Term | Meaning |
| --- | --- |
| **Host** | `07`'s term: the Concord frontend application and its build, before any extension is added. |
| **Shell** | The persistent frame of the signed-in host: server and conversation navigation, the main pane, and the account menu. |
| **Restricted session** | A session the current-account read reports as `password_change_required` (`05` P31; `02` P38). |
| **Session end** | `07`'s term: sign-out, a `SessionRequired` response, or a WebSocket closed with 4001. |
| **Position** | The last `stream_sequence` the client has applied for a stream; the replay cursor (ADR 0020 M2a). |
| **Resync** | Re-reading a stream's current state over HTTP and subscribing from the current end (RT-3; `04` P9). |
| **Affordance** | A control the host shows or hides; never an authorization decision (`03`, "Current state and denial"). |

## What is fixed, proposed, and delegated

| Area | Fixed by | Proposed here | Delegated (DOC-2) | Open for the user |
| --- | --- | --- | --- | --- |
| Framework and build | OPS-1, ARCH-1; `06` P20a; `07` P30 | Vue 3 single-page application with precompiled templates (P1) | Router, state, component library (H5) | — |
| Visual design and layout | UI-3 | A default following UI-3 (P3) | Concrete style tokens from the Mobbin research (H10) | — |
| Session and CSRF | AUTH-7, AUTH-8; ADR 0021 A1d | Token in memory; one retry after `CsrfTokenInvalid` (P7, P8) | — | — |
| Instance-administrator affordances | ADM-7, ADR 0020 R6b, UI-1 | Uses UI-1's session field (P4, P20) | — | — |
| Private-channel access screens | SRV-5 to SRV-7, UI-2 | Uses UI-2's access read (P16) | — | — |
| Live client | RT-2 to RT-4; ADR 0020 M2a, M2c, M5c | P23 to P31 | Subscription set and body-fetch batching (H8); reconnect backoff (H9) | — |
| Unknown events | API-2; `04` P3 | P30 | M2g (`04`), closed at stage 3 by P30 | — |
| Wording | ADR 0020 A9b, R6e, Q13e | Error and confirmation wording (P10) | H7 | — |
| Accessibility | `07` P22, UI-4 | Baseline P34, the whole target (UI-4) | — | — |
| Tests | `docs/README.md` | Stub backend plus a real-backend smoke (Testing) | Test tooling (H6) | — |

## Application shell

**P1 — One single-page application, served from the one origin.** The host is a Vue 3 application built by Vite into
the directory `06` P62 serves (OPS-1, OPS-2). Every template is precompiled and the runtime-only Vue build ships, so
the artifact passes the `07` P30 scan with no extension present (`07` T34). Every request is a relative `/api/v1` URL
and the WebSocket is `/api/v1/events` on the same origin (OPS-2; `05` P23); the host never builds a cross-origin URL.

**P2 — Routes are paths, and the proxy serves the host at any of them.** The invitation link the backend issues is
`/join#<code>` (`01` stage 5; ADR 0020 Q7d), so the host must load at a path other than `/`. The host uses
history-mode paths; every GET path outside `/api/` that names no file in the build serves `index.html` (amendment to
`06` P20, below). A route path carries only opaque identifiers (`05` P3), never a credential or invitation code
(AUTH-5, SRV-13). The route table is delegated (H5) and includes at least sign-in, registration, `/join`, the
restricted-session page, a server's channel, a conversation, account settings, the administration pages, and `07`'s
"About" page.

**P3 — Default layout following UI-3.** The regions UI-3 names map to the host as follows: the server rail holds
the servers, a direct-messages entry, and the `07` P22 navigation contributions; the list region holds the selected
server's channels or the conversation list; the main pane holds a channel, a conversation, a settings or
administration page, or a contribution's component; and the optional member list shows the server roster. The
account menu holds settings, sign-out, and "About". Colours, spacing, and radii are style tokens kept in one place,
so the H10 choice changes only styles. The dark scheme applies unless the browser prefers light (UI-3's
dark-first). Fonts and icons are system fonts and Concord's own or openly licensed assets bundled as files, never
another product's (UI-3), and nothing remote loads (`06` P20a). Every region is reachable at a 360-pixel viewport
width.

**P4 — Bootstrap.** On load the host calls `readSession`:

- a `SessionRequired` refusal (category `unauthenticated`) → the signed-out views (sign-in, registration,
  `/join`);
- `password_change_required` → the restricted-session page only (P6);
- otherwise → the shell, after storing the CSRF token, the account, `dm_notice_acknowledged`, `release_version`,
  and UI-1's instance-administrator flag in memory, and opening the WebSocket (P23).

The `release_version` comparison and the reload banner are `07` P46's (ADR 0020 S1c); the host only mounts the banner.

## Sessions and requests

**P5 — The host request service carries every host request (`07` P27; `05` P19).** It sends `credentials:
'same-origin'`, adds `X-CSRF-Token` from memory to every `POST`, `PUT`, `PATCH`, and `DELETE` (`05` P8), decodes the
`05` P10 envelope, and types every call with the generated `frontend/src/api/schema.d.ts` (API-1; `05` P21). It never
reads `document.cookie` or stores the token outside memory (AUTH-7, AUTH-8). The same service is the one `07` P20
exposes to extensions.

**P6 — The restricted session can only finish the change.** The restricted-session page offers the known-password
change (`changePassword`, with the one-time password as the current password) and sign-out, and makes no other request
(`05` P31; `02` P38). After a successful change the host re-reads the session and continues to the shell.

**P7 — Token rotation.** The host re-reads the session after sign-in, registration, and a password change, because the
token rotates (ADR 0021 A1d), and uses the new token from then on.

**P8 — `CsrfTokenInvalid` is retried once; nothing else is.** A write refused with `CsrfTokenInvalid` changed nothing,
so the host re-reads the session and resends it once. Any other write whose outcome the host did not observe (a network
failure, a timeout, a 5xx without a body) is never resent automatically (`05` P9): the host says the action may not
have completed and keeps any draft for the user to resend.

**P9 — Session end is one handler.** A `SessionRequired` response from any request, a WebSocket close with 4001, and
sign-out (`signOut`) all run it: close the WebSocket without reconnecting, drop every in-memory body and cached view
(ADR 0020 Q16f), clear the `concord.ext.` storage namespace (`07` P49), and show sign-in. A sign-in also clears that
namespace before the new account's view loads (`07` P49). The handler never says why the session ended (ADR 0020 A11).

**P10 — Errors are shown by identifier.** The host chooses its text from `domain_error`, then from `category`, and
falls back to the envelope's `message` (`05` P10). A field-level refusal is shown beside its field. `rate_limited`
shows when to retry from `Retry-After` (`05` P10). `unavailable` shows a deployment-wide banner naming no cause beyond
"temporarily unavailable"; `internal` shows the `request_id` for support. Texts fixed by decisions are shown verbatim:
ADR 0020 A9b, R6e, and Q13e. All other wording is delegated (H7).

**P11 — Controls are affordances (`03`, "Current state and denial"; `07` P5).** The host hides a control the current
account cannot use, from the data it already holds: UI-1's instance-administrator flag, the roster's
`server_administrator` flag for the current account, UI-6's per-channel can-manage flag, UI-2's access list, the
channel's `private` flag, the message's
author and `created_at`, and the conversation's `read_only` flag. A refusal from the backend is always shown, even for
a control the host showed in error.

## Screens and flows

Each row names the operations used and the rules that govern the screen. A `Pending` operation is in `05`'s inventory
but not yet in the schema; its screen lands when that operation does.

### Signed out

**P12 — Sign-in, registration, and setup state.**

| Screen | Operations | Governing rules |
| --- | --- | --- |
| Sign-in | `signIn`, then `readSession` | One generic refusal (ADR 0020 A5); `rate_limited`; a locked or deactivated account gets the same refusal (`05`) |
| Registration | Setup-state read (Pending, `05` "Read the instance's public setup state"); `register`, then `readSession` | Refused before setup (AUTH-13): until the setup-state read lands, the host shows `SetupRequired` from `register`. Username, display-name, and password refusals by identifier (ADR 0020 Q2b, Q3b, A7d); client-side hints never replace them. Shows the A9b text (`02` P39). A success signs in (ADR 0020 A4) |

**P13 — Invitation acceptance at `/join`.** On load the page reads the code from the fragment, keeps it in memory only,
and removes the fragment from the address bar with `history.replaceState`. A signed-out visitor signs in or registers
within the single-page application, without a reload, and the page then calls `acceptInvitation` with the code in the
body (ADR 0020 Q7d). The code never enters a path, query, storage, log, or console message (SRV-13; `01` T64). Each
refusal is shown by identifier (`InvitationExpired`, `InvitationAlreadyUsed`, `InvitationRevoked`,
`InvitationNotFound`, `AlreadyMember`, `rate_limited`). A success opens the server.

### Account

**P14 — Account settings (ADR 0020 A15e).**

| Section | Operations | Governing rules |
| --- | --- | --- |
| Display name | `changeOwnDisplayName` | Q3b; an empty value restores the username default (`05`) |
| Password | `changePassword` | AUTH-11, A15a; refusals by identifier. After success the WebSocket closes with 4002 and reconnects (P27); the page stays signed in |
| Sessions | `listOwnSessions`, `endOwnSession` | A6b, A6c: each session's creation, last use, and client description; the current one is marked, and ending it is sign-out (P9). "Sign out everywhere else" ends each other session in turn |
| Delete account | `deleteOwnAccount` | Q15a: password re-entry; `ServerRequiresAdministrator` and `InstanceAdministratorDeletionForbidden` shown; a success runs P9 |
| Notice | — | The A9b text (`02` P39) |

### Servers and channels

**P15 — Server view.**

| Feature | Operations | Governing rules |
| --- | --- | --- |
| Server list | `listServers` | A non-member instance administrator sees none (`05`) |
| Create server | `createServer` | Instance administrators only (ADM-7); name Q5a; first channel suggested as `general` (Q9b). Offered when UI-1's flag is set (session field pending, `10` stage 1) |
| Channels | `listChannels`, `createChannel` | Alphabetical as returned (Q9a); private ones marked; any member creates either kind (SRV-3), privacy fixed at creation (R4i) |
| Roster | `readServer` | Display name with `@username` (Q3c); position and administrator status shown |
| Invite | `issueInvitation` | Any member (SRV-10); shows the link and the bare code once, each copyable (Q7d); `InvitationIssuanceLimitReached` shown |
| Leave | `leaveServer` | `ServerRequiresAdministrator` shown (ADM-9) |
| Rename, delete server | `renameServer`, `deleteServer` | Server administrators (Q5c); deletion asks for the typed name and sends it; `ServerNameConfirmationMismatch` shown |
| Outstanding invitations | `listInvitations`, `revokeInvitation` | Administrators list (SRV-14); issuer or administrator revokes (Q7e); never shows a code |
| Appoint, demote | `appointAdministrator`, `demoteAdministrator` | A confirmation step first (ADR 0020 R2a, R2b); self-demotion allowed (R6g); ADM-9 refusal shown |
| Remove member | `removeMember` | Server administrators, no reason (ADM-12); never oneself (R6f) |
| Rename, delete channel | `renameChannel`, `deleteChannel` | Q9c. Offered exactly when the channel's can-manage flag is set (UI-6: a server administrator, or the creator while their access stands), for private and non-private channels alike; any refusal is still shown (P11). `LastChannelDeletionForbidden` shown (SRV-2) |

**P16 — Private-channel access (SRV-5 to SRV-7; ADR 0020 R4b–j).** Adding a member picks from the roster and calls
`grantChannelAccess`; removal calls `removeChannelAccess`; creator access uses `revokeCreatorAccess` and
`restoreCreatorAccess`, offered only to server administrators and not while the creator counts as one (SRV-7). The
access list (grantees, creator, creator-access state) comes from UI-2's read (`readChannelAccess`). The host requests
it only for a private channel whose can-manage flag is set (UI-6), which is exactly the creator while their access
stands and the server's administrators. It never requests it otherwise, and shows any R6h refusal it receives.
The list is re-read after each access change and on the `channel_access.*` control events (P26).

### Messages

**P17 — Channel and conversation view.**

| Feature | Operations | Governing rules |
| --- | --- | --- |
| History | `readChannelMessages`, `readConversationMessages` | Newest page first; older pages by `next_before` (API-3); a deleted message is the "Message deleted" placeholder with author and time (Q13e, M4a) |
| Send | `sendChannelMessage`, `sendDirectMessage` | At most 4,000 code points, counted as code points, not UTF-16 units (M6g); `MessageTooLong` shown; the returned message is shown at once and merged with its later event by message identifier (P26) |
| Edit | `editMessage` | Author only, offered strictly before `created_at` + 24 hours by the host clock and hidden from that instant (MSG-1; `01` T49); `EditWindowExpired` shown when clocks disagree; never on an agent reply (AGT-12) |
| Delete | `deleteMessage` | The author (MSG-1), a server administrator for a server message (MSG-6), and for an agent reply the tagging user (AGT-12); never an instance administrator on a DM (ADR 0020 Q13d) |
| Previous versions | `readMessageVersions` | Server administrators, server messages only (MSG-2). Fetched only when the user asks, never prefetched, because every view is audited (AUD-1) |
| Rendering | — | Every body, including previous versions and agent replies, goes through the host renderer (P32) |
| Agents | — | The `07` P50 surfaces mount in the message list, the composer, and the channel header |

**P18 — Read position (ADR 0020 Q12c; Pending `05` "Read or set one's own read position").** When the operation lands,
the host sets the position when the newest message of an open view is shown, and places a "new since you last read"
divider on opening a view. No list shows unread counts.

### Direct messages

**P19 — Conversations (DM-1; ADR 0020 Q12a, Q12b).**

| Feature | Operations | Governing rules |
| --- | --- | --- |
| List | `listConversations` | The other participant (display name, `@username`) and last activity, newest first |
| Start | `startConversation` | By case-insensitive username (Q2a); `NotFound` and `rate_limited` shown; a repeat returns the existing conversation; self-conversation allowed (Q12b) |
| Header notice | `readConversation` | The R6e text in every conversation header, permanently (DM-2) |
| First send | `acknowledgeDmNotice`, then the send | While `dm_notice_acknowledged` is false, sending first shows the R6e notice; the message is sent only after acknowledgement, and cancelling keeps the draft. `DirectMessageNoticeNotAcknowledged` re-shows the notice |
| Read-only | — | `read_only` disables the composer and says the other account was deleted (ADR 0021 Q15d); `ConversationReadOnly` shown; the user's own messages can still be deleted (`04` stage 6) |
| Agents | — | No tag suggestion in a DM composer (AGT-3; `07` P50) |

### Administration

**P20 — Instance administration (ADR 0020 R6b).** The host offers these pages only when UI-1's flag in the
current-account read is set. Each page also shows a refusal on a direct visit: the backend's, for a page that loads
on opening, or, for a page that first resolves usernames (UI-7), the same refusal shown without spending a
resolution when UI-1's flag is unset.

| Page | Operations | Governing rules |
| --- | --- | --- |
| Servers needing recovery | `listServersNeedingRecovery`, `listRecoveryMembers`, `recoverServer` | ADM-11, ADM-14, ADM-15; names and members only, no content; pick a member or self-join; `RecoveryNotRequired`, `RecoveryTargetUnusable`, `NotAMember` shown |
| Account sessions | `resolveAccount` (UI-7), `listAccountSessions`, `endAccountSession`, `endAccountSessions` | ADR 0020 A19a–c: the account is named by exact username; a confirmation step before ending one or all |
| Audit records | `listAuditRecords` (`03` stage 8, `04` stage 9) | A18d, A18e: read-only, cursor-paged, content-free |
| View a DM | `resolveAccount` (UI-7), `viewDirectMessages` | R6b, DM-2: names two usernames; an explicit request, because every attempt is audited |
| DM previous versions | `readMessageVersions` | MSG-2; explicit request only |
| Agent run records | — | `07` P51 owns the page; the host links it beside the audit page |

**P21 — Server administrators reach their controls in the server view (P15 to P17).** There is no separate server
administration page beyond `07` P51's run-record page.

**P22 — Extensions and "About".** The navigation contributions render in the server rail and the main pane under `07`
P22, each in its own error boundary (`07` P18). The "About" page lists the installed extensions (ADR 0020 E5c; `07`
stage 6).

## Live delivery client

**P23 — One WebSocket per signed-in tab.** The host opens `/api/v1/events` after a successful bootstrap and never under
a restricted session (`05` P31). The browser attaches the cookie (WS-2; `05` P22); nothing goes in the URL (AUTH-5).
Writes stay on HTTP (ADR 0020 M2f).

**P24 — Subscriptions.** The host subscribes to its account stream, the control stream of every listed server, and the
open channel or conversation, each with `after` set to its position when it has one (ADR 0020 M1a, M2a). Which further
streams it subscribes to, within the `04` stage 3 queue bound, is delegated (H8). Positions live in memory only.

**P25 — Applying an event.** For each `event` frame the host:

1. ignores it if its `event_id` was already applied, or its `stream_sequence` is at or below the stream's position
   (RT-3; `05` P27);
2. resyncs the stream (P28) if its `stream_sequence` is more than one above the position, rather than skip a gap;
3. applies it (P26) and sets the position to its `stream_sequence`.

**P26 — What each event does.** Event rows carry no body (RT-4), so a body comes from HTTP:

- `message.created`: unless the message is already present by identifier (its sender's own HTTP result), fetch it with
  the stream's history read using `before` = sequence + 1 and `limit` = 1, batched when several arrive (H8);
- `message.edited`: refetch the message the same way, using its own `stream_sequence`, if it is loaded; otherwise
  nothing;
- `message.deleted`: drop the body from memory at once and show the placeholder (ADR 0020 Q16f, Q13e);
- control and personal events (`04` P3): re-read the list or resource they affect (server list, channel list, roster,
  conversation list, the session for `notice.acknowledged`) over HTTP;
- `agent.working`, `agent.idle`, and `agent.failed` frames: hand to the `07` P50 components; they carry no position
  and are never replayed (`05` P33).

**P27 — Close codes.**

| Close | Meaning | Host action |
| --- | --- | --- |
| 4001 | Session ended (`05` P25) | P9; no reconnect |
| 4002 | Session renewed by a password change (`05` P25) | Re-read the session, reconnect, resubscribe with positions |
| 4003 | Resync required (ADR 0020 M2c; `05` P30) | Reconnect and resync every subscribed stream (P28) |
| Any other, or a network failure | Transport loss | Re-read the session first: `SessionRequired` runs P9; otherwise reconnect with backoff (H9) and resubscribe with positions |
| Handshake refused (HTTP 403) | Undifferentiated (`05` P23) | As transport loss; the session re-read decides |

**P28 — Resync (RT-3; `04` P9; `04` T32).** On `replay_unavailable`, after 4003, or on a detected gap, the host
subscribes to the stream without `after`, so live delivery starts at the head the `subscribed` frame names, then reads
the newest page over HTTP and replaces the stream's in-memory state with it, merging events that arrive meanwhile by
message identifier. Subscribing before reading means an event committed in between arrives live, not lost. Older pages
load on demand as usual.

**P29 — Lost access (RT-6; ADR 0020 M5c).** On `stream_ended`, or `subscribe_refused` with `NotFound`, the host drops
the stream's subscription, position, and bodies, re-reads the affected lists, and, if the stream was open, replaces the
view with a notice that it is no longer available. The connection stays open and other streams continue (WS-9).

**P30 — Unknown event types and versions (closes `04` M2g).** An unknown `event_type` is not applied, but its
position is advanced so the stream continues; a higher `event_version` of a known type is not applied either, and the
host refetches the affected resource over HTTP as it would for a control event, or resyncs a message stream (P28).
Neither closes the connection or reports an error to the user; each new type is logged once to the console. An unknown
frame type outside `event` is ignored. This keeps an older host working through additive changes (API-2; `05` P29).

**P31 — Agent and notice state survive only as `07` P50 states.** A working indicator is not restored after a
reconnect (`07` T40).

## Rendering and content

**P32 — One rendering path.** Every body is rendered by the host renderer from source text (`04` stage 8; MSG-10;
ADR 0020 M6a–e; `07` P34), or shown as escaped text until that stage lands. No component inserts body-derived HTML
through `v-html`, `innerHTML`, or an equivalent sink outside the renderer (`07` P32). Rendered links that leave the
origin open with `rel="noopener noreferrer"`.

**P33 — Bodies stay in memory (ADR 0020 Q16f; `04` P11b).** No body, previous version, or draft is written to
`localStorage`, `sessionStorage`, IndexedDB, Cache Storage, or a service worker; the host registers no service worker.
The host sends no telemetry and no request outside the origin (`connect-src 'self'`, ADR 0020 O3e).

## Accessibility

**P34 — Baseline.** These follow from existing decisions or are needed for the flows to be usable at all. Under
UI-4 this baseline is the whole first-release accessibility target.

- Every control, including each navigation contribution, is keyboard-reachable and has an accessible name (`07` P22).
- Badges ("Agent", "External", "removed"; AGT-9, AGT-13) and the private-channel marker are text, never colour alone.
- The `@username` that Q3c shows on hover in messages is also shown on keyboard focus.
- Confirmation steps (R2a, R2b, A19b, Q5c) are dialogs that move focus in, trap it, and return it on close.
- Messages that arrive live are announced through a polite live region; the composer keeps focus.
- Error text is associated with its field, and the R6e and A9b notices are in the reading order, not only visual.

## Security constraints

The host's constraints follow from decisions already cited; this list collects them for review:

- no credential or invitation code in a URL, storage, log, or console (AUTH-5, SRV-13; P2, P13);
- the session cookie is never read; the CSRF token lives in memory (AUTH-7, AUTH-8; P5);
- one origin, relative URLs, no CORS (OPS-2; P1);
- the artifact runs unchanged under the ADR 0020 O3e CSP and passes the `07` P30 scan: no inline script or style, no
  `eval`, no runtime `<style>` injection, no remote fonts or scripts, fonts and images as files (`06` P20a);
- safe rendering (MSG-10; P32) and memory-only bodies (Q16f; P33);
- no automatic write retry (`05` P9; P8) and deduplication by `event_id` (RT-3; P25);
- extension storage cleared at every session end (`07` P49; P9);
- previous versions and administrator DM views fetched only on explicit request, because each is audited (AUD-1).

## Local development

A developer runs the Vite dev server against a local backend in development mode (ADR 0020 O3d; `06` P23).

1. **Database.** A local PostgreSQL 17 (for example the `postgres:17` image) with the two roles `06` P15 requires.
   As a superuser:

   ```sql
   CREATE ROLE concord_owner LOGIN PASSWORD '<migration password>';
   CREATE ROLE concord_app LOGIN PASSWORD '<runtime password>';
   CREATE DATABASE concord OWNER concord_owner;
   ```

   The migration role owns the database and its schema. The runtime role needs no grant by hand: `concord migrate up`
   grants it data access to every table and withholds the writes `06` P15 forbids it
   (`backend/src/concord/db/migrate.py`).
2. **Backend configuration.** A TOML file passed as `--config` or `$CONCORD_CONFIG`, with at least:

   ```toml
   [development]
   enabled = true

   [http]
   bind_host = "127.0.0.1"
   bind_port = 8000
   origins = ["http://localhost:5173", "http://localhost:4173"]  # Vite dev server and preview

   [database]
   url = "postgresql://concord_app@127.0.0.1:5432/concord"
   password = { env = "CONCORD_DB_PASSWORD" }
   migration_url = "postgresql://concord_owner@127.0.0.1:5432/concord"
   migration_password = { env = "CONCORD_DB_MIGRATION_PASSWORD" }

   [secrets]
   csrf_secret = { file = "/path/outside/the/repo/csrf.key" }

   [ledger]
   variant = "file"
   path = "/path/outside/the/repo/ledger"
   ```

   The CSRF secret must hold at least 32 bytes; create it with `openssl rand -base64 48 > /path/outside/the/repo/
   csrf.key`. `uv run concord config check` validates the file. Development mode waives the trusted-proxy
   requirement (ADR 0020 A8d) and allows the `http` loopback origins (A22a). The secret and ledger paths stay
   outside the repository.
3. **Prepare and run the backend.** `uv run concord migrate up`, then once `uv run concord setup --username <name>
   --instance-identity localhost` (a reserved name such as `admin` is refused, ADR 0020 Q2b), then `uv run concord
   serve`. The setup account is an instance administrator, so it can create servers.
4. **Seed a second account (until the stage 4 and 5 screens exist).** Stage 1 adds a development-only script under
   `backend/scripts/`, outside the package, that works only through the HTTP API with the approved `Origin` and the
   CSRF token from `readSession`: it signs in as the setup account, creates a server if none exists, registers a
   second account, issues an invitation as the setup account, and accepts it as the second account. Following `06`
   P16, it reads the setup account's password, and the second account's password the developer chooses, from a
   non-echoing prompt or one line each of `--password-stdin`, never from a flag or environment variable. It prints
   only the second account's username, never a password or invitation code. Two windows (one private) can then
   chat.
5. **Run the frontend.** `cd frontend && npm ci && npm run dev`, and open `http://localhost:5173`, using `localhost`,
   not `127.0.0.1`, so the browser's `Origin` matches the approved entry exactly (ADR 0020 A22b). Stage 1 adds a Vite
   proxy that forwards `/api` HTTP and WebSocket traffic to `http://127.0.0.1:8000` and leaves `Origin` unchanged, like
   the production proxy (`06` P20 item 2); the target can be overridden by an environment variable (H5).
6. **Check the built artifact.** `npm run build && npm run preview` serves the build on port 4173 with the same proxy
   and the O3e CSP header, with `ws://localhost:4173` in place of the `wss:` origin. The dev server applies no CSP,
   because Vite's development client injects styles at run time; CSP conformance is checked on the build (T28).

The session cookie carries `Secure` and the `__Host-` prefix over plain `http://localhost` only in browsers that treat
`localhost` as a secure context. The supported browsers are UI-5's, and `frontend/README.md` records them.
Development mode is never a deployment (`06` P23).

## Configuration

None. The host reads no runtime configuration; every value it needs comes from the current-account read, the `hello`
frame, or its build manifest (`07` P12). The Vite proxy target in "Local development" is a development-only build
setting, not a Concord configuration key.

## Errors

The host adds no error identifier. It consumes the `05` P10 envelope and the identifiers each cited operation names,
presents them under P10, and handles the WebSocket frames and close codes under P25 to P30.

## Additional dependencies

The router, state management, component library (or none), and test tooling are delegated (H5, H6); each stage
that adds one pins it in `frontend/package.json` and `package-lock.json` and lists it here with its version. The
Markdown renderer is `04` stage 8's (MSG-10). Pinned at stage 1:

- `vue-router` 5.5.3 for history-mode routing (H5); state is held in small reactive modules, with no store library
  and no component library;
- `vitest` 5.1.2, `@vue/test-utils` 2.6.0, and `happy-dom` 21.0.4 for the host tests (H6);
- on the backend, `websockets` 17.4, uvicorn's WebSocket implementation for `concord serve` (listed in `06`).

## Amendments to previous spec docs

Stage 1 makes these changes, except the two marked as already applied; the amended documents keep their own
status. Each moves frontend ownership to this document, adds a proxy rule P2 needs, or records an ADR 0024 decision;
none changes a decision.

- **`01`:** the dev plan's "rendering and UI tests (T43, T49, T70–T72, T74) with the frontend" and stage 5's T64
  browser-side clauses name `10` as the frontend (T29, T13, T25, T21 here).
- **`02`:** stage 7's "the administration page's confirmation step is `07`'s" becomes `10`'s (P20).
- **`03`:** stage 8's "its UI is area 2's and 6's" for the audit page becomes `10`'s (P20). *Already applied with
  ADR 0024:* the action matrix row for reading a private channel's access list (UI-2), with its R6h refusals.
- **`04`:** stage 4's "T32's client resync, with the frontend (`07`)" and stage 7's "T22 (client deduplication,
  `07`)" name `10` (P25, P28; T14, T16); M2g's entry notes P30's proposed rule.
- **`05`:** *Already applied with ADR 0024:* the current-account read row gains UI-1's field (built at `10` stage
  1), and a new row reads a private channel's access list under UI-2 (built at `10` stage 5); *applied with ADR
  0026:* the rename-and-delete channel row records UI-6's can-manage flag (built at `10` stage 5); all are additive
  (API-2).
- **`06`:** P20 item 1 adds that the proxy serves `index.html` for any GET path outside `/api/` that names no file in
  the build, so `/join` and the host's routes load (P2), and the nginx sample does so.

## Testing

All tests are hermetic: no external network, no wall-clock sleeps (timers and the clock are injected), no order
dependence, no writes to real user data or configuration. Component and browser tests run the host against a stub
backend in the same process that serves the generated contract's operations and scripted WebSocket frames, and records
every request. Browser tests use a headless browser installed ahead of time and are skipped, not failed, without it,
like the `-m build` tests. T34 runs against the real backend with the throwaway `postgres:17` container of the
`-m db` tests, and T36 and T37 are backend `pytest -m db` tests on the same container; all three are skipped without
Docker or the image. Tooling is H6.

1. **T1 — Bootstrap routes by session state.** The stub refuses `readSession` with `SessionRequired` (category
   `unauthenticated`), then answers with a normal session, then with one whose `password_change_required` is true.
   Expect the sign-in view; the shell with a WebSocket opened; and the restricted page offering only password
   change and sign-out, with no request outside `readSession`, `changePassword`, and `signOut` and no WebSocket.
   *Determinable* (P4, P6; `05` P31).
2. **T2 — Every write carries the current token; the cookie is never read.** With a `document.cookie` spy, perform one
   operation of each method. Every `POST`, `PUT`, `PATCH`, and `DELETE` carries `X-CSRF-Token` equal to the latest
   session read's token, no `GET` does, every URL is a relative `/api/v1` path, and the spy records no read. After a
   sign-in and a password change the next write carries the new token. *Determinable* (P5, P7; AUTH-8).
3. **T3 — Retry only after `CsrfTokenInvalid`.** The stub refuses one send with `CsrfTokenInvalid`: the host re-reads
   the session and sends once more. The stub then drops a send's response: no resend, the draft is kept, and the user
   is told the outcome is unknown. *Determinable* (P8; `05` P9).
4. **T4 — Every session end runs the same handler.** Seed bodies in memory and `concord.ext.` keys, then separately:
   a request answered `SessionRequired`; a WebSocket close 4001; sign-out. Each time the sign-in view shows, no body
   remains in component state, the keys are gone, and no reconnect is attempted. A sign-in as another account clears
   the keys before its shell loads. *Determinable* (P9; `07` P49).
5. **T5 — Sign-in refusals.** `InvalidCredentials` shows one generic message for every cause; `rate_limited` shows the
   `Retry-After` time. *Determinable* (P12; ADR 0020 A5).
6. **T6 — Registration.** `SetupRequired` shows registration as unavailable; each username, display-name, and password
   identifier shows beside its field; the A9b text is present; a success leads to the shell. *Determinable* (P12;
   ADR 0020 A4, A9b).
7. **T7 — Password change renews the connection.** `CurrentPasswordIncorrect` is shown; on success the host re-reads
   the session, the stub closes the socket with 4002, and the host reconnects and resubscribes with its positions
   without showing sign-in. *Determinable* (P14, P27; AUTH-11).
8. **T8 — Sessions and account deletion.** The session list shows each session's fields and marks the current one;
   ending another calls `endOwnSession`; ending the current one runs P9. Account deletion sends the re-entered
   password; `ServerRequiresAdministrator` is shown with nothing else changed; a success runs P9. *Determinable*
   (P14; ADR 0020 A6b, Q15a).
9. **T9 — Server navigation.** Servers, channels (in the order returned, private ones marked in text), and the roster
   (display name and `@username`) render from the stub; selecting a channel loads its newest page. *Determinable*
   (P15; ADR 0020 Q3c, Q9a).
10. **T10 — History paging and placeholders.** Loading older pages follows `next_before` until it is null; a deleted
    message shows "Message deleted" with author and time and no body. *Determinable* (P17; Q13e, API-3).
11. **T11 — Send.** A body of 4,000 code points that is longer in UTF-16 units is accepted by the client; 4,001 is
    blocked before sending; `MessageTooLong` from the stub is shown. The sent message appears once even after its
    `message.created` event arrives. *Determinable* (P17, P26; M6g).
12. **T12 — Delete and administrator controls.** The author sees delete; a server administrator sees delete and
    "previous versions" on another member's server message; a member sees neither on another's message. A control the
    test forces visible for a member gets the stub's `Forbidden`, which is shown. Previous versions are requested only
    on the user's action. *Determinable* (P11, P17; MSG-2, MSG-6; `03` T34).
13. **T13 — The edit control follows the window (`01` T49).** With an injected clock, the control shows at
    `created_at` + 23:59:59 and not at + 24:00:00 or later; `EditWindowExpired` from the stub is shown.
    *Determinable* (P17; MSG-1).
14. **T14 — Duplicates are applied once (`04` T22).** The stub sends the same `message.created` and `message.edited`
    events twice each and replays one with a sequence at the position: one message and one edit result.
    *Determinable* (P25; RT-3).
15. **T15 — Event bodies come from HTTP and leave on deletion.** Another account's `message.created` makes one history
    read with `before` = sequence + 1 and `limit` = 1; `message.edited` refetches the loaded message;
    `message.deleted` removes the body from component state before any further request. *Determinable* (P26; RT-4,
    Q16f).
16. **T16 — Resync (`04` T32).** The stub answers a channel's and a conversation's subscriptions with
    `replay_unavailable`. The host subscribes to each without `after`, then reads its newest page; an event the stub
    commits between the two arrives live and is shown once; later events arrive live. *Determinable* (P28; RT-3).
17. **T17 — Close codes and reconnect.** 4003 leads to a reconnect and a resync of every subscribed stream. A plain
    transport close leads to a session re-read and, with injected timers, reconnects on the H9 schedule with `after`
    positions; when the re-read returns `SessionRequired`, P9 runs instead. A refused handshake behaves as a transport
    close. *Determinable* (P27).
18. **T18 — Lost access ends one stream only.** `stream_ended` for the open channel replaces the view with the notice,
    drops its bodies, and re-reads the channel list, while events on a conversation stream keep being applied over the
    same connection. `subscribe_refused` behaves the same. *Determinable* (P29; RT-6, WS-9).
19. **T19 — Unknown events are ignorable (M2g).** An event with an unknown type followed by a `message.created`: the
    first is not applied, the second is, and the position is the second's sequence. A `message.edited` with a higher
    `event_version` refetches the message. Neither closes the socket or shows an error. *Determinable* (P30; API-2).
20. **T20 — Control events refresh lists.** `channel.created` re-reads the channel list; `role.appointed` for the
    current account re-reads the roster and administrator controls appear; `membership.removed` for the current account
    removes the server from the list. *Determinable* (P26).
21. **T21 — Invitations (`01` T64 browser clauses).** Issuing shows the link and the bare code. Opening `/join#<code>`
    while signed out, then signing in, sends one `acceptInvitation` carrying the code in its body; after load the
    address bar has no fragment; no request URL, storage entry, or console message contains the code; each refusal
    identifier is shown. *Determinable* (P13; SRV-13, Q7d).
22. **T22 — Server administration.** Appoint and demote show a confirmation step before any request; server deletion
    sends the typed name and shows `ServerNameConfirmationMismatch`; leaving shows `ServerRequiresAdministrator`; the
    outstanding-invitation list shows no code; a member is offered none of the administrator controls. *Determinable*
    (P15; R2a, R2b, Q5c, SRV-14).
23. **T23 — Channel management.** Creating a private and a non-private channel sends the flag. Rename and delete
    are offered exactly when the channel's can-manage flag is set, on private and non-private channels alike, and
    not otherwise (so not to a grantee or a plain member); a refusal the stub returns for a control it forces visible
    is shown with nothing changed. `LastChannelDeletionForbidden` is shown. No access read is made for a non-private
    channel. *Determinable* (P11, P15, P16; Q9c, SRV-2, SRV-3, UI-2, UI-6).
24. **T24 — Private-channel access (UI-2).** The stub holds a private channel with creator C, grantee G, and server
    administrator A, and a member M who is not a grantee; the channel views carry UI-6's flag (true for C with access
    and A, false for G). (a) As C with access, the host requests the access read
    and shows G, C, and the creator-access state, with add (from the roster) and remove controls and no
    creator-access control. (b) As A, the same list plus revoke or restore of C's access; when C counts as a server
    administrator, no revoke is offered (SRV-7). (c) As G, the host makes no access-read request and offers no
    management; a request the test forces is answered `Forbidden`, which is shown. (d) As M, the channel is not
    listed, and a forced read is answered `NotFound`. (e) As C after A revokes C's access, the channel leaves C's
    list and a forced read is answered `NotFound`. (f) After A adds or removes a grantee, or a
    `channel_access.granted` or `channel_access.removed` event arrives, the list is re-read. No access read is made
    for a non-private channel. *Determinable* (P16; UI-2, UI-6, SRV-5 to SRV-7, ADR 0020 R6h).
25. **T25 — Direct messages (`01` T72).** The list shows peer and last activity; a start by unknown username shows
    `NotFound`. Every conversation header shows the R6e text. With `dm_notice_acknowledged` false, the first send
    shows the notice and makes no send request; cancelling keeps the draft; acknowledging calls
    `acknowledgeDmNotice` and then sends. A `read_only` conversation disables the composer. No tag suggestion appears.
    *Determinable* (P19; DM-2, R6e, Q15d, AGT-3).
26. **T26 — Instance administration (UI-1).** With UI-1's flag set, the create-server control and the P20 links
    show; with it unset, neither shows, and a direct visit to an administration page shows the refusal. Recovery
    lists servers and members with no content, sends a pick or a self-join, and shows `RecoveryNotRequired` and
    `RecoveryTargetUnusable`. Ending sessions shows a confirmation step first. *Determinable* (P15, P20; UI-1,
    ADM-7, ADM-11, ADM-15, A19a–c).
27. **T27 — Audited reads are explicit.** Across a scripted session that opens server messages, DMs, and the audit
    page, the stub records no `readMessageVersions`, DM-version, or administrator DM request the user did not ask for.
    *Determinable* (P17, P20; AUD-1).
28. **T28 — The host runs under the CSP.** Serve the production build with the exact O3e policy (with the loopback
    `ws:` origin) and drive T1, T9, T11, T15, T21, and T25: no CSP violation is reported. The `07` P30 scan passes on
    the host artifact. *Determinable* (P1; ADR 0020 O3e; `07` T34).
29. **T29 — One rendering path (`01` T43, T70, T71, T74).** Channel messages, DMs, and previous versions holding
    Markdown, raw HTML, disallowed links, and image syntax render through the host renderer with the `01` outcomes and
    no image request. A source scan finds no `v-html` or `innerHTML` outside the renderer. *Determinable* once `04`
    stage 8 lands (P32; MSG-10).
30. **T30 — No body reaches storage.** After T11, T15, and T25 run, `localStorage`, `sessionStorage`, IndexedDB, and
    Cache Storage hold no body or draft text, and no service worker is registered. *Determinable* (P33; Q16f).
31. **T31 — Accessibility baseline.** Keyboard only: sign in, open a channel, send, and confirm a demotion; every
    interactive element has an accessible name; dialogs trap and return focus; a live message is announced in the
    polite region; the `@username` shows on focus. An automated accessibility check (H6) reports no violation of the
    P34 rules. *Determinable* (P34).
32. **T32 — Route and fallback.** In the built artifact served with the P2 fallback, loading `/join`,
    `/servers/<id>/channels/<id>`, and `/settings` directly renders the matching screen; `/api/v1/unknown` is not
    answered with `index.html`. *Determinable* (P2).
33. **T33 — Development proxy keeps `Origin`.** With the Vite dev server and a stub backend on loopback, a sign-in and
    a WebSocket handshake through the proxy reach the stub with `Origin: http://localhost:5173` unchanged.
    *Determinable* (Local development).
34. **T34 — End to end against the real backend.** Against a real backend in development mode with the throwaway
    database, preparation goes through the CLI and the HTTP API, not the UI: `concord setup`, then the stage 1 seed
    script's calls (server creation, a second registration, an invitation issued and accepted). Then in two browser
    contexts each account signs in, opens the channel, and sends; each message appears in the other context without
    a reload. *Determinable* (P12, P15, P17, P23 to P26).
35. **T35 — Bundled assets are Concord's own or openly licensed (UI-3).** Enumerate every font, icon, and image file
    in the build output and every SVG or image module the source imports: each is listed in `frontend/README.md`'s
    asset list, either as Concord's own or with its source and open licence; an unlisted file fails the check, and
    so does a listed file whose entry names neither. *Determinable* (P3; UI-3).
36. **T36 — The session read carries UI-1's flag (backend).** For the setup account (an instance administrator)
    `readSession` returns the boolean as true, and for a plain registered account false. With no server yet
    created, so the revoke cannot be refused for leaving one without an administrator, `concord admin grant` for the
    second and then `concord admin revoke` for the first make each one's next `readSession` return the changed value
    without signing in again. *Determinable* (UI-1; ADM-8; ADR 0020 A10d, A10e).
37. **T37 — UI-2's reader matrix (backend).** A private channel with creator C, grantee G, server administrator A,
    and a non-member N. C with access and A get the grantees, the creator, and the creator-access state. G gets
    `Forbidden`. After A revokes C's access, C gets `NotFound`, and N gets `NotFound`. A non-private channel gets
    the delegated refusal recorded in `05`. No read writes an audit record. *Determinable* (UI-2; SRV-5 to SRV-7;
    ADR 0020 R6h).
38. **T38 — UI-6's flag (backend).** Every channel view carries the caller's can-manage flag: true for a server
    administrator (a member instance administrator included, R6m) and for the creator while their access stands,
    false for a grantee and any other member, false for a revoked creator (who no longer sees the channel) and true
    again once restored; it never names the creator. *Determinable* (UI-6; Q9c; SRV-6, SRV-7).

## Acceptance criteria

- [ ] Every screen in "Screens and flows" uses only the operations it names, and each `Pending` one has landed or its
  screen is recorded as waiting (T1 to T27).
- [ ] Controls are affordances, and every backend refusal is shown (T12, T22, T26).
- [ ] The token is in memory only, writes carry it, the cookie is never read, and only `CsrfTokenInvalid` is retried
  (T2, T3).
- [ ] Every session end runs P9, including extension-storage clearing (T4).
- [ ] The live client deduplicates, resyncs, handles 4001 to 4003, ends a lost stream only, and ignores unknown events
  (T14 to T20).
- [ ] Invitation codes never reach a URL path, query, storage, or log (T21).
- [ ] Audited reads happen only on request (T27).
- [ ] The build runs under the O3e CSP and passes the `07` P30 scan (T28).
- [ ] Bodies render only through the host renderer and stay in memory (T29, T30).
- [ ] Every bundled font, icon, and image is Concord's own or listed with its open licence in
  `frontend/README.md`, and no other product's name, logo, artwork, or icons are copied (UI-3; T35).
- [ ] The P34 baseline, the whole accessibility target under UI-4, holds (T31).
- [ ] A developer can follow "Local development" to a working page, and T34 passes.
- [ ] Delegated choices H5 to H9 are pinned and recorded, and H10's style tokens are recorded once chosen.
- [ ] Every test above passes hermetically.

## Open questions

### Needs the user

None. ADR 0024 answered H1 to H4 as UI-1 to UI-4, which this document cites.

### Delegated to the implementer (DOC-2)

Each is recorded with the implementation's pinned dependencies, in the stage that makes it.

- **H5 — closed at stage 1.** `vue-router` 5.5.3 with history-mode paths; state in small reactive modules, with no
  store library; no component library; and `CONCORD_DEV_BACKEND` as the dev-proxy override variable. The `07` P30
  constraints still bind every later addition.
- **H6 — Test tooling** (unit and component runner, headless browser, stub backend, accessibility checker).
  Constraint: the hermetic rules in "Testing"; the browser is installed ahead of time, never downloaded by a test.
  Chosen at stage 1: Vitest 5.1.2, Vue Test Utils 2.6.0, and happy-dom 21.0.4, with an in-process stub backend; the
  headless browser and the accessibility checker are still open.
- **H7 — Wording** of error messages, confirmations, and notices other than ADR 0020 A9b, R6e, and Q13e. Constraint:
  no secret, code, or body in any message; refusals never more specific than the identifier (ADR 0020 A5, A11).
- **H8 — Client cache shape, the subscription set beyond P24, and body-fetch batching.** Constraint: bodies in memory
  only (Q16f), at most the `04` stage 3 queue bound's worth of replay at once, and P25's ordering and deduplication.
  Chosen at stage 3: messages are kept per container by identifier; the host follows exactly P24's streams, keeps a
  channel's position when it is closed so reopening replays from it, and fetches each created message on its own
  (no batching yet). Frames are handled one at a time, so a slow HTTP read delays the other streams' frames until it
  completes; requests have no timeout yet.
- **H9 — closed at stage 3.** After a transport loss or a refused handshake the host re-reads the session (a 4003
  needs none), then reconnects after 1, 2, 4, 8, 16, and then 30 seconds, each jittered to between half and all of
  that value. The step count resets once an event is applied, or when a connection that stayed up for a minute
  after `hello` closes, so a quiet but working connection that a proxy keeps idling out returns to the first step;
  nothing reconnects after 4001.
- **H10 — Concrete style tokens (tracked under UI-3).** Colours, type scale, spacing, radii, and density, chosen
  from reference screens found through the Mobbin MCP once it is connected. Constraint: UI-3's direction and its
  rule against copying other products' assets, P3's token layout so that only styles change, and P34's contrast and
  focus visibility. Until then the P3 default stands.

`04` M2g (client handling of unknown event types) closed at stage 3: the host follows P30.

## Dev plan

Stages are sequential. Each passes its tests before the next starts, and a completed stage is marked
`**Completed YYYY-MM-DD**`. Stages 1 to 3 reach a flow a developer can try in a browser: sign in, open a server and a
channel, send, and receive live in a second window.

1. **Amendments, local development, and the signed-in shell.** Apply the amendments above. Add the Vite dev and
   preview proxies, the preview CSP header, and the "Local development" steps in `frontend/README.md`, with the
   supported browsers confirmed. Choose and pin H5's router and state management. Build the host request service
   (P5, P7, P8, P10), bootstrap (P4), sign-in, sign-out, the session-end handler (P9), the restricted-session page
   (P6), and an empty shell (P3). Backend prerequisite: add UI-1's field to `readSession` (`05`, "Read the current
   account"), additive under API-2, with the schema artifact and generated TypeScript regenerated, and the
   development seed script (Local development, step 4). Tests T1 to T5, T33, T36.
   **Completed 2026-11-29.** The amendments are applied. The dev and preview proxies, the preview CSP, the request
   service (with P10's field-level refusals and the `unavailable` banner), bootstrap, sign-in, sign-out, the
   session-end handler, the restricted-session page, and the empty shell are built, with T1 to T5 and T33 in `npm
   test` (run in CI). UI-1's field is on `readSession` (T36, driving `concord admin grant` and `revoke` through the
   CLI), and the seed script is `backend/scripts/dev_seed.py`, tested against the app. H5 is closed and H6 partly
   chosen (see "Additional dependencies" and "Open questions"). A manual run of "Local development" end to end
   passed with HTTP clients, not a browser: setup, the seed script, and sign-in, the session read, and the WebSocket
   `hello` through the dev proxy. That run found that the backend declared no WebSocket implementation for uvicorn,
   so `concord serve` answered `/api/v1/events` with 404 while the in-process test client hid it; the package now
   depends on `websockets`. Still to come: a first manual run in each UI-5 browser, which confirms the `localhost`
   cookie behaviour `frontend/README.md` states; and stage 2 repeats T3 on the message composer, since stage 1
   exercises it on the restricted page's password change.
2. **Servers, channels, and messages over HTTP.** Server list, server creation offered when UI-1's flag is set,
   channel list, roster, channel view with history paging and placeholders, composer and send, own edit and delete,
   with escaped-text bodies until `04` stage 8's renderer lands (P15 read rows and create-server row, P17). A
   developer can now sign in as the setup account, create a server, open its channel, and send; with the seeded
   second account (Local development, step 4) in another window, the other's messages appear on reload. Tests T9 to
   T11, T13, T26 (create-server clause).
   **Completed 2026-11-29.** The server rail (with server creation when UI-1's flag is set), the channel list in the
   order returned with private channels marked, the roster as the member list, the channel view with newest-page
   loading, "Load older messages" paging, and the "Message deleted" placeholder, and the composer with the author's
   own edit and delete are built; the edit control is hidden at created_at + 24 hours by the injectable host clock,
   including while the view stays open (a re-render is scheduled at the deadline through the injectable timer).
   Messages are kept in memory by identifier, so the copy a send returns and its later event merge into one (P26),
   and they are dropped at session end; until stage 3's client, the merge is shown at the store level. Bodies are
   escaped text until `04` stage 8. Tests T9 to T11, T13, and T26's create-server clause pass, and T3 is repeated on
   the composer. A headless Brave run against a real backend (`concord serve`, the seed script, and the Vite dev
   server) signed in with the `localhost` session cookie, opened the seeded channel, and sent a message, with no
   console errors, and the layout keeps every region reachable at 820 and 360 pixels wide (P3). Channel creation,
   invitations, and the rest of P15's administration rows are stage 5's.
3. **Live delivery.** The WebSocket client (P23 to P31): subscriptions, event application and deduplication, body
   fetch, close codes, reconnect with H9's backoff, resync, lost access, and the M2g rule. Messages now arrive live in
   a second window. Tests T14 to T20, T34.
   **Completed 2026-11-29.** `frontend/src/live.ts` and `frontend/src/realtime.ts` build the client: one socket per
   signed-in tab whose frames are handled one at a time in arrival order; subscriptions to the account stream, every
   listed server's control stream, and the open channel, each with `after` from its in-memory position (P24);
   deduplication by `event_id` and position, with a gap or a `replay_unavailable` answered by P28's resync
   (subscribe without `after`, then read the newest page while the stream's later events wait, keeping what arrived
   live); bodies fetched over HTTP with `before` = sequence + 1 and `limit` = 1, refetched on an edit, and dropped
   at once on a deletion, which is final whatever order reads and events arrive in (P26; Q16f), with events applied
   even while a channel's first page loads; control and personal events re-reading the lists they affect; P27's
   close codes, with H9's backoff for a transport loss, a refused handshake, or a 4003, the close handled in the
   same queue as the frames so a resync in flight finishes first; P29's notice on lost access, kept when the channel
   also leaves the list, other streams continuing; P30's rule for unknown types and versions, which closes `04` M2g;
   and a failed apply resyncing its stream. T14 to T20 pass in `npm test`, the conversation cases through the
   store's conversation paths, and T20's roster after an appointment; its "administrator controls appear" clause
   waits for stage 5's controls. T34 was run with a script, not yet as an automated test: two headless Brave
   contexts against a real backend each signed in, opened the seeded channel, and saw the other's message without a
   reload. Still to come: T34 as an automated test, which waits for H6's headless-browser choice; conversation views
   open their streams at stage 6; body-fetch batching (H8).
4. **Registration and account settings.** Registration with the setup-state read when it lands (P12), display name,
   password change with 4002 renewal, session list, account deletion, and the A9b text (P14). Tests T6 to T8.
   **Completed 2026-11-29.** Registration (`/register`, linked from sign-in) shows its refusals by identifier beside
   each field, `SetupRequired` as registration being unavailable until the setup-state read lands, and the A9b text,
   and a success signs in. Account settings (`/settings`, from the account bar) change the display name (sent as
   typed: empty restores the username default, and the server judges anything else, `DisplayNameInvalid` shown
   beside the field), change the password (the session is re-read and the server's 4002 renews the connection with
   positions, the page staying signed in), list the sessions with the current one marked, end one or every other
   session (ending the current one is sign-out, P9), and delete the account with the password re-entered (a success
   runs P9), with the A9b text. T6 to T8 pass in `npm test`, with the display-name cases, and a headless Brave run
   against a real backend registered an account, showed a field-level refusal, signed in, and opened settings. Stage
   3's carry-over is closed: a read in flight when access to its container is lost writes nothing (P29). After the
   stage, every host request goes through `frontend/src/api/typed.ts`, which types each call's path parameters,
   query, body, and success response from the generated schema (P5), with compile-time checks in
   `typed.typecheck.ts` that a malformed body, a missing parameter, or an unknown path fails the build.
5. **Membership and server administration.** Invitations and `/join` (P13), channel creation, leave, outstanding
   invitations, appoint and demote with confirmation, member removal, server and channel rename and delete,
   administrator message deletion and previous versions (P15, P17), and private-channel access with UI-2's read once
   it lands in `05` (P16), adding UI-2's read to the backend as this stage's prerequisite. Tests T12, T21 to T24, T27
   (server part), T37, T38.
   **Completed 2026-11-29.** UI-2's read is `GET /api/v1/channels/{channel}/access` (`readChannelAccess`, T37), and
   every channel view carries UI-6's can-manage flag (ADR 0026, decided during this stage when the host proved
   unable to tell a non-administrator creator). Invitations: any member issues one and sees the link and the bare
   code once, each copyable; `/join` (or `/join/`) takes the code from the fragment into memory before the router
   exists, so no URL, history entry, or history state ever holds it, lets a signed-out visitor sign in or register
   in place, accepts with the code in the body, and shows each refusal by identifier; a code a restricted session
   cannot use is dropped. Channel creation sends the private flag; leaving shows `ServerRequiresAdministrator`.
   Server administrators get server settings (rename, deletion with the typed name, and the outstanding invitations
   with revoke, never a code) and roster actions (appoint, demote including stepping down, and removal, each after a
   confirmation step). Channel rename, delete, and (for a private channel) the access panel are offered exactly when
   the flag is set; the panel reads UI-2's list, adds from the roster, removes grantees, offers creator-access
   revoke and restore to server administrators unless the creator counts as one, and re-reads after each change and
   on `channel_access.*` events. A server administrator deletes another member's server message and reads its
   previous versions only on request. T12, T21 to T24, T27's server part, T37, and T38 pass; manual headless Brave
   checks, scripted against a real backend and not part of the test suite, joined through an issued link and managed
   a private channel's access.
6. **Direct messages.** Conversation list, start by username, the header notice and acknowledgement gate, read-only
   conversations, and the read-position divider when its operation lands (P18, P19). Tests T25.
   Progress (2026-11-29): the direct-message views are built. A rail entry opens the conversation list (peer with
   `@username`, last activity, newest first) with a start-by-username form; a conversation shows the R6e text in its
   header permanently; while the notice is unacknowledged a first send shows it and sends nothing, cancelling keeps
   the draft, and acknowledging calls `acknowledgeDmNotice` and then sends, with
   `DirectMessageNoticeNotAcknowledged` re-showing it; a read-only conversation replaces the composer with an
   explanation while the user's own messages stay deletable; a DM shows no administrator controls and no tag
   suggestions; the conversation's stream is subscribed while it is open, and `conversation.created` re-reads the
   list. Channel and conversation views share one message list (`MessageList.vue`). T25 passes; a manual headless
   Brave check, scripted against a real backend and not part of the test suite, started a DM, passed the notice
   gate, and saw the message arrive live in the other account's view. Still to come: the read-position divider
   (P18), which waits for `05`'s read-position operation.
7. **Instance administration.** The P20 pages, offered by UI-1's flag (stage 1), each as its operation lands; the
   link to `07` P51's run-record page. Tests T26, T27.
   Progress (2026-11-29): the P20 pages are built and offered from an "Admin" link when UI-1's flag is set; each
   shows a refusal on a direct visit as P20 says. Two operations were added for them: UI-7's `resolveAccount` (ADR
   0027, approved by the user this stage) and the audit read `listAuditRecords` (ADR 0020 A18d, A18e; newest first
   with the identifier as tie-break, cursor-paged, not itself audited). Servers needing recovery lists names and
   members only and sends a pick or a self-join; account sessions resolve the exact username, list the sessions, and
   end one or all after a confirmation step; the audit page pages content-free records; the DM view resolves two
   usernames and reads the conversation and any previous versions only on an explicit request. T26 and T27 pass,
   with the backend reads tested; a manual headless Brave check, scripted against a real backend and not part of the
   test suite, refused a DM view of a pair with no conversation and showed its denied records on the audit page.
   Still to come: the link to `07` P51's run-record page, once `09` builds the run records.
8. **Rendering, security, accessibility, and acceptance.** Wire `04` stage 8's renderer into every body path (P32),
   the storage, CSP, and asset-licence checks, the P2 fallback check, the P34 baseline (UI-4), and the acceptance
   pass. The `07` P50 agent surfaces and `07` stages 4 to 6 build on this host. Tests T28 to T32, T35, and the
   acceptance criteria.
   Progress (2026-11-29): P32 and P33 hold. Every body renders through `MessageBody` over `04`'s `D2` renderer (T29:
   `frontend/tests/render.test.ts`, which mounts each surface with a hostile body and scans the source for HTML
   sinks), and the host writes no web storage, touches no IndexedDB or Cache Storage, and registers no service worker
   (T30; only vue-router's scroll positions are stored). T35's check lists every bundled asset in
   `frontend/README.md`, which has none today. Of P34: the DM notice is a modal dialog that moves focus in, traps
   Tab, closes on Escape, and returns focus; every other confirmation is the browser's native modal confirm, whose
   focus handling T31's browser run will check; the `@username` is text in the reading order, shown on hover and
   keyboard focus; every field error and the composer's length counter are associated with their field; and the rail
   is labelled for servers and direct messages (`frontend/tests/accessibility.test.ts`). A manual headless Brave run
   of the production build behind `vite preview` under the exact O3e policy showed no CSP violation, no request for
   image syntax, and the fallback answering `/join`, `/settings`, and a channel path while `/api/v1/unknown` got a
   JSON 404. Still open: the `07` P30 scan for T28 (`07` stage 5), T31's automated checker and the browser automation
   of T28, T31, T32, and T34 (H6's headless browser and checker), T32 against the proxy's P2 fallback (`06` stage 6's
   P20 contract and nginx sample), and the acceptance pass, which follows those.
