# Concord

Concord is a web application for about 500 users, not necessarily all at once: private, invitation-only chat
servers with channels, 1:1 direct messages, and real-time text chat. It is a single repository with a FastAPI
backend, a Vue frontend, and PostgreSQL; the backend and the prebuilt frontend ship as one PyPI package. Developers
can plug PydanticAI agents into the backend, and server administrators add them to channels, where they answer when
tagged.

The user requires the full specification set to be completed and reviewed before any implementation code is
written. Write specifications; wait for the user to ask for implementation after that set is complete.

## Where things live

| File | Holds |
| --- | --- |
| `docs/adr/0016-consolidated-first-release-decisions.md` | **Every accepted decision**, with stable IDs (`AUTH-6`, `ADM-9`, …); ADRs 0017 to 0027 amend it (0018 and 0019 add backend agents; 0020 answers every remaining spec question by question ID; 0021 records the review's decisions and corrections; 0022 settles the agent-list readers, the run-record page, and the acknowledgement lifecycle; 0023 ships the prebuilt frontend inside the one PyPI package and drops npm publication; 0024 answers the host frontend's questions; 0025 sets the supported browsers; 0026 adds the channel can-manage flag; 0027 approves resolving an account by exact username). These are the user's requirements; do not contradict them. |
| `docs/open-decisions.md` | Every open item: decisions that need the user, and choices delegated to the implementer. |
| `docs/01`–`10-*.md` | The proposed specifications. They cite decision IDs instead of restating decisions. |
| `docs/adr/0001`–`0015-*.md` | Superseded by 0016. Kept unchanged as the rationale for each decision; read them for *why*, never for *what*. |
| `docs/README.md` | Specification and ADR conventions: filenames, numbering, frontmatter, status, review, testing, dev plans. |

Ranger 1 reads the decisions that bear on a task and summarizes them in the brief. Open ADR 0016 yourself when the
brief doesn't cover a point, or when you are proposing to change a decision.

## Rules for agents

- **Decisions.** ADR 0016, as amended by ADRs 0017–0027, is authoritative. If a task needs something it rules out,
  or contradicts it, say so and ask; never choose a design silently. Where 0016 omits or misstates something a
  superseded record decided, the superseded record applies and 0016 is corrected (DOC-3).
- **Open items.** Anything under "Needs the user" in `docs/open-decisions.md` is the user's to decide: ask before
  settling it in a specification. Items under "Delegated to the implementer" are the implementer's choice within
  the stated constraint (DOC-2), recorded with the implementation's pinned dependencies.
- **New decisions.** When the user approves a design, record it as the next `docs/adr/NNNN-short-title.md` (0028
  is next). Name the ADR 0016 IDs it adds or changes, and update ADR 0016 (superseding the affected IDs
  explicitly), `docs/open-decisions.md`, and the affected specifications in the same change.
- **No duplication.** Specifications and this file cite decision IDs; they do not copy decision text. Keep each
  rule in one place.
- **Contradictions.** When documentation and an accepted decision disagree, correct the documentation. Approved
  policy changes only through a new record (DOC-3).

## Current state: implementation started

The documentation is `docs/README.md`, the decision record ADR 0016 (amended by ADRs 0017–0027; ADRs 0001–0015 are
superseded and kept for rationale), `docs/open-decisions.md`, and ten `proposed` specifications:

1. `01-product-domain.md` — product and domain model
2. `02-authentication-and-sessions.md` — registration, sign-in, sessions, setup, abuse prevention, recovery
3. `03-roles-and-permissions.md` — authorization model and action matrix
4. `04-messaging-and-realtime.md` — messaging, event log, ordering, delivery, deletion, restore boundary
5. `05-api-surface-and-generated-types.md` — HTTP and WebSocket contract, errors, pagination, generated types
6. `06-packaging-deployment-and-operations.md` — packaging, configuration, topology, migrations, backup, restore
7. `07-frontend-extensibility.md` — the trusted build-time frontend extension API v1
8. `08-federation-boundaries-and-coherence.md` — constraints that keep later federation possible
9. `09-backend-agents.md` — PydanticAI agents plugged in through a backend interface, tagged in channels
10. `10-host-frontend.md` — the host frontend application: screens, flows, the live client, and local development

ADRs 0020 and 0021 answered every first-release question `01` to `09` raised, and ADR 0024 answered `10`'s H1 to H4;
only the post-release items in `docs/open-decisions.md` stay open. The user asked for implementation
on 2026-11-28. Work follows each spec's dev plan one stage at a time, and a completed stage is marked
`**Completed YYYY-MM-DD**` in its spec. Specs stay `proposed` until their stages are complete and their tests pass.

### Layout

- `backend/` — the `concord-server` Python package (import name `concord`), managed with `uv`. The FastAPI app factory
  is `concord.app:create_app`, and the operator CLI is `concord` (`concord.cli:main`).
- `frontend/` — the frontend source: Vue 3, Vite, and TypeScript 5.9. It is not a published npm package; its build
  output goes into the `concord-server` wheel (ADR 0023). TypeScript is pinned to 5.x because `openapi-typescript`
  7.13 does not yet accept TypeScript 6.
- `.github/workflows/` — `ci.yml` (tests, both drift checks, frontend build) and `publish.yml` (trusted publishing to
  PyPI on a GitHub release only; building never publishes; nothing goes to npm).
- Until `06` stage 1's ADR 0023 amendment is completed, the code still has the two-package layout: the wheel lacks
  the frontend, `frontend/package.json` is publishable, and `publish.yml` has an npm job.

### Commands

- Backend tests: `cd backend && uv run pytest` (a local full run goes through the script in the next entry). The
  build tests (`-m build`) copy each package to a temporary directory and build it offline. They and the
  generated-TypeScript tests need `frontend/node_modules` (`cd frontend && npm ci`); without it they are skipped,
  not failed, so a plain `uv run pytest` can pass without running them.
- Full suite, locally: `cd backend && uv run python scripts/full_suite.py`. It skips the run when this exact tree
  and test environment already passed, and records a pass only if the tree is unchanged after the run; `--force`
  runs anyway. Its docstring lists what the fingerprint covers. CI runs a bare `uv run pytest`, and targeted runs
  (`uv run pytest tests/test_x.py`) are unaffected.
- Schema artifact: `cd backend && uv run concord schema export -o src/concord/openapi.json`. Check it with
  `--check src/concord/openapi.json`.
- Generated TypeScript: `cd frontend && npm run api:generate`, checked with `npm run api:check`. Both read the
  committed schema artifact. Regenerate both whenever an HTTP operation or model changes, and commit both.
- Frontend tests: `cd frontend && npm test` (Vitest against an in-process stub backend; CI runs them).
- Frontend build: `cd frontend && npm run build` (type check, then Vite build with `dist/build-manifest.json`).
- Configuration: one TOML file passed as `--config PATH` or `$CONCORD_CONFIG`. `uv run concord config check` validates
  it, and `uv run concord config show` prints the values in effect with secrets redacted. `uv run concord serve`
  validates, then serves. Secrets are only ever references (`{ file = ... }` or `{ env = ... }`). The key names are
  listed in `docs/06-packaging-deployment-and-operations.md`, "Configuration".
- Migrations: `uv run concord migrate up` applies them with the migration credential (an explicit operator step; the
  server never migrates), `migrate status` compares against this release, and `migrate lint` is the
  expand-and-contract check CI runs. New migrations go in `backend/src/concord/migrations/versions/`, copied by hand
  from `script.py.mako` (there is no `alembic.ini` or generator command); never edit a shipped one (its checksum is
  recorded). A destructive change sets `EXPANDED_IN_RELEASE` or `IRREVERSIBLE_RELEASE_NOTE`, or `migrate lint`
  fails. The server refuses to start (`DatabaseUnavailable`) if the database is unreachable at startup.
- Database tests (`-m db`) start a throwaway `postgres:17` container labelled `concord-test=1` on a random loopback
  port, with `--pull never`, so the image must be present (`docker pull postgres:17` once). Without Docker or the
  image they are skipped.
- The release version is the one package's version (ADR 0020 O1b as revised by ADR 0023), kept in
  `backend/src/concord/_version.py`, the single source. Today `frontend/package.json` carries a copy that the
  `-m build` tests compare with it; under `06` P5a the frontend build reads the version from that source, the copy
  is dropped or tied to it, and T1 fails on a diverging copy (`06` stage 1's ADR 0023 amendment).

### Gotchas

- The schema's `info.version` is the API contract version (`1`), not the release version. A release bump must
  never change the generated TypeScript.
- Vite inlines no assets (`assetsInlineLimit: 0`): the mandated CSP allows `data:` only for images, so fonts and
  other assets must be files.
- The test client runs WebSockets in-process, so it cannot catch a missing server-side WebSocket implementation;
  `concord serve` needs the `websockets` dependency for `/api/v1/events`. Check live features with a real run.
- `starlette.testclient` warns that `httpx` is deprecated in favour of `httpx2`. That switch was not made: the
  permission check blocked installing an unfamiliar package name.

## Repository rules

The global agent rules in `~/.config/opencode/AGENTS.md` apply here, including the documentation pass before every
commit and the rule that commands requiring root are handed to the user to run. In a Claude Code session, which has
no `DocsWriter` agent, the user chose an equivalent pass. Before every commit, an independent read-only reviewer
runs the `docs/README.md` review checklist over the exact staged changes and must report clear or updated; it does
not run the full suite, which the agent that made the change runs. Blocked findings go to the user.
