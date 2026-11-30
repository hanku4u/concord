# Concord host frontend

The Concord web frontend, the "host" (`docs/10-host-frontend.md`). Under ADR 0023 its build output ships inside the
`concord-server` wheel (the package build runs `npm run build` first), and the package is never published to npm;
trusted build-time extensions plug into it (`docs/07-frontend-extensibility.md`).

- `npm run dev` — the Vite dev server on `http://localhost:5173`, proxying `/api` to a local backend.
- `npm test` — the host tests (Vitest, Vue Test Utils, happy-dom), against an in-process stub backend.
- `npm run build` — type check, then build `dist/`, including `dist/build-manifest.json`.
- `npm run preview` — serve the build on `http://localhost:4173` with the proxy and the production CSP.
- `npm run api:generate` / `npm run api:check` — regenerate or check `src/api/schema.d.ts` from the backend's
  committed OpenAPI schema artifact. The generated file is committed and never edited by hand.

## Local development

From the repository root, with Docker or a local PostgreSQL 17 (`docs/10-host-frontend.md`, "Local development",
is the authority; this is the short form):

1. **Database.** As a PostgreSQL superuser, create the two roles and the database:

   ```sql
   CREATE ROLE concord_owner LOGIN PASSWORD '<migration password>';
   CREATE ROLE concord_app LOGIN PASSWORD '<runtime password>';
   CREATE DATABASE concord OWNER concord_owner;
   ```

2. **Configuration.** Write a TOML file outside the repository (the spec lists the keys), create the CSRF secret
   with `openssl rand -base64 48 > <path>/csrf.key`, and export the two database passwords in
   `CONCORD_DB_PASSWORD` and `CONCORD_DB_MIGRATION_PASSWORD`, and its path in `CONCORD_CONFIG` (or pass
   `--config <file>` after each command). Check it with `cd backend && uv run concord config check`.
3. **Backend.** In `backend/`: `uv run concord migrate up`, then once
   `uv run concord setup --username <name> --instance-identity localhost`, then `uv run concord serve`.
4. **Seed a second account** (until the registration and invitation screens exist): in `backend/`,
   `uv run python scripts/dev_seed.py --username <setup account> --second-username <name>`. It prompts for both
   passwords without echoing them (you choose the second), creates a server if none exists, and makes the second
   account a member.
5. **Frontend.** Here: `npm ci && npm run dev`, then open `http://localhost:5173`. Use `localhost`, not
   `127.0.0.1`, so the browser's `Origin` matches the approved one exactly. Set `CONCORD_DEV_BACKEND` to point the
   proxy at a backend other than `http://127.0.0.1:8000`.

### Supported browsers

The project supports Chrome, Edge, Firefox, and Brave; Safari is not supported (UI-5, ADR 0025). The session
cookie carries `Secure` and the `__Host-` prefix, and all four accept it from plain `http://localhost` in local
development (deployments are HTTPS). Brave is Chromium-based and behaves as Chrome does here. Safari does not
accept `Secure` cookies over plain `http://localhost`. Brave is confirmed by a headless run against a real backend
(sign-in, a channel, a send); Chrome, Edge, and Firefox follow each vendor's documentation until a first run in each
confirms them.

## Bundled assets (`docs/10-host-frontend.md` T35; UI-3)

Every font, icon, or image the build ships is listed here, as Concord's own or with its source and open licence.
Today there are none: the host uses system fonts and draws no icons from files. Add each new asset to this list.

## Dependencies (`docs/10-host-frontend.md` H5, H6)

| Package | Version | Role |
| --- | --- | --- |
| `vue-router` | 5.5.3 | History-mode routing (H5). State is held in small reactive modules; no store library and no component library. |
| `markdown-it` | 15.0.3 | `04`'s `D2` renderer: parses MSG-10's subset only; its tokens become Vue nodes, never HTML |
| `vitest` | 5.1.2 | Test runner (H6) |
| `@vue/test-utils` | 2.6.0 | Component mounting in tests (H6) |
| `happy-dom` | 21.0.4 | DOM for tests (H6) |

Versions are pinned exactly here and in `package-lock.json`.
