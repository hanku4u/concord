# 0026 The channel views say whether the caller may manage the channel

- **Status:** accepted, 2026-11-29
- **Supersedes:** nothing. Adds UI-6 to ADR 0016.

## Context

`10` P15 and P16 offer a private channel's rename, delete, and access controls to server administrators and to the
creator while their access stands (Q9c; SRV-6, SRV-7). The host can tell a server administrator from the roster, but
it cannot tell the creator: the channel views carry no creator (UI-2 limits who learns it), and `10` P16 forbids
requesting the access list unless the member already manages the channel. Building `10` stage 5 exposed the gap.
The user was offered (a) a boolean on the channel views for the caller's own authority, (b) letting every member
probe the access list and read `Forbidden` as "not a manager", or (c) administrators only. On 2026-11-29 the user
chose (a).

## Decision

- **UI-6 — Channel views carry the caller's can-manage flag.** Every channel view (the channel list, the single
  read, and the create and rename responses) carries an additive boolean (API-2) saying whether the caller may
  rename and delete the channel and, for a private channel, manage its access: true for a server administrator of
  its server, or for its creator while their access stands (Q9c; SRV-6, SRV-7). It is the caller's own authority,
  computed from current state like every authority check (ADM-8); it never says who the creator is. The server
  still authorizes every action itself.

## Consequences

- `05`'s rename-and-delete channel row records the field, which every channel view (list, read, create, rename)
  carries. `10` offers channel management, and requests UI-2's access list, exactly when
  the flag is set, for non-private channels as well as private ones.
- The next decision record is 0027.
