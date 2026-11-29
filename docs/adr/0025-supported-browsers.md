# 0025 Supported browsers

- **Status:** accepted, 2026-11-29
- **Supersedes:** nothing. Adds UI-5 to ADR 0016.

## Context

`10` stage 1 had to confirm which browsers the host supports, because the session cookie carries `Secure` and the
`__Host-` prefix, and over plain `http://localhost` in local development a browser must accept such a cookie from
`localhost`. Safari treats `localhost` as a secure context but does not accept `Secure` cookies over plain
`http://localhost`. On 2026-11-29 the user said the project will not use Safari and
that Brave must be included.

## Decision

- **UI-5 — Supported browsers.** The host supports current Chrome, Edge, Firefox, and Brave. Safari is not
  supported. `10`'s tests and manual checks target these browsers.

## Consequences

- `frontend/README.md` and `10`, "Local development", list the four browsers.
- The next decision record is 0026.
