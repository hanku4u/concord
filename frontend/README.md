# @concord-chat/web

The Concord web frontend. The published package carries prebuilt assets (`dist/`) for deployments without
extensions, and the buildable source with its build scaffold for deployments that add trusted build-time
extensions (ADR 0020 O1c; `docs/07-frontend-extensibility.md`).

- `npm run build` — type check, then build `dist/`, including `dist/build-manifest.json`.
- `npm run api:generate` / `npm run api:check` — regenerate or check `src/api/schema.d.ts` from the backend's
  committed OpenAPI schema artifact. The generated file is committed and never edited by hand.

See the repository's `docs/` for the specifications.
