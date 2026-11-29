# 0024 Host frontend decisions

- **Status:** accepted, 2026-11-29
- **Supersedes:** nothing. Adds UI-1 to UI-4 to ADR 0016 and answers `10` H1 to H4.

## Context

No specification's dev plan owned Concord's own chat interface (the "host" that `07`'s extensions plug into), so
the user approved a new area, `10-host-frontend.md`. Drafting it raised four questions no record answered: how the
host learns that the signed-in account is an instance administrator (H1), who may read a private channel's access
list (H2), the visual direction (H3), and the accessibility target (H4). The user answered each on 2026-11-29.

## Decision

- **UI-1 — The current-account read says whether the account is an instance administrator (`10` H1).** The session
  read gains an additive boolean for the caller's own instance-administrator authority (API-2), read from the
  database on each request like every authority check (ADM-8). It is the caller's own state only and discloses
  nothing the caller could not learn by attempting an administrator action. The host uses it to offer server
  creation (ADM-7) and the administration pages; the server still authorizes every action itself.
- **UI-2 — A private channel's access list is readable only by those who manage it (`10` H2).** A read returns a
  private channel's grantees, its creator, and whether the creator's access is revoked, to the creator while their
  access stands and to server administrators of its server (SRV-6, SRV-7), and to nobody else. Any other caller is
  refused under R6h: `NotFound` when the channel is not visible to them, `Forbidden` when it is.
- **UI-3 — Visual direction (`10` H3).** The layout follows the conventions of established community chat apps in
  the style of Discord: a narrow server rail, a channel and conversation list, the message view, and an optional
  member list, with a dense, dark-first presentation. The colour scheme follows Samsung's One UI style: a light and
  a dark scheme, a single strong blue accent, soft neutral surfaces, and rounded containers. Concord uses its own
  name and artwork and copies no other product's logo, artwork, icons, or other proprietary assets. The user wants
  the concrete styles chosen from reference screens found through the Mobbin MCP; until that research is done,
  `10`'s stages use a plain default that follows this direction, and only styles change afterwards.
- **UI-4 — Accessibility (`10` H4).** No named conformance standard is adopted. The host meets `10` P34's baseline,
  which follows from existing decisions and the flows, and nothing more is required for the first release.

## Consequences

- `05` gains a field on the session read (UI-1) and one operation, the private-channel access read (UI-2); `03`
  gains a matrix row for that read. Both changes are additive (API-2).
- `10` H1, H2, and H4 close. H3's direction is decided; choosing concrete styles from the Mobbin research stays with
  `10` as its delegated H10, and the plain default stands until then.
- The next decision record is 0025.
