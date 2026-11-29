# 0023 Single PyPI package with the prebuilt frontend

- **Status:** accepted, 2026-11-28
- **Supersedes:**
  - from ADR 0016: OPS-1, replaced by the revised OPS-1 below;
  - from ADR 0020: O1a's npm package name, O1b's statement that two packages share a version, and O1c / E1a's npm
    package carrying the frontend source and prebuilt assets.

## Context

OPS-1 split the distribution in two: the backend as a PyPI package and the frontend as a deployable npm package.
ADR 0020 named the npm package `@concord-chat/web` (O1a), required the two packages to share a release version
(O1b), and had the npm package carry both the frontend source with a build scaffold, for extension builds, and
prebuilt assets, for deployments without extensions (O1c / E1a).

The frontend and backend of one release are always deployed together (ADR 0020 O8d), yet an operator had to
install two packages from two registries, and the build had to check that their versions matched. The user was
offered two options: (a) ship one PyPI package that carries the backend and the prebuilt default frontend, and
publish nothing to npm; or (b) do the same but keep an npm package with the frontend source for extension authors.
The user chose (a).

## Decision

- **OPS-1 (revised) — One PyPI package.** The backend and the prebuilt default frontend are distributed together as
  one PyPI package, mainly for distribution and embedding. PyPI is not the only way to run Concord. No npm package
  is published.
- **O1a (revised) — One name.** The working package name is `concord-server` on PyPI, to be confirmed as available
  at first publication. The project's CI publishes it. The npm name `@concord-chat/web` is retired.
- **O1b (revised) — One release version.** The release version is the version of the one package, so the backend
  and the frontend it carries cannot differ. The API contract version (API-2) stays separate.
- **O1c / E1a (revised) — The package carries only prebuilt frontend assets.** The installed package holds the
  prebuilt default frontend and its build manifest, not the frontend source or a build scaffold. An operator who
  adds frontend extensions builds the frontend from Concord's source at the same release tag and deploys the built
  directory in place of the bundled one.
- **Building and publishing.** Building the package requires the frontend build first, so Node is needed to build
  the package and never to install or run it. Publication is trusted publishing to PyPI only (ADR 0020 O1d).
  Building never publishes.

These stay as they were:

- ADR 0020 O1d (trusted publishing with provenance, no long-lived token), now applied to the one publication.
- ADR 0020 E1b: an extension is still an npm package or a local directory in the build configuration. Extensions
  may come from npm at build time; only Concord's own frontend is no longer published there.
- OPS-2: the proxy still serves the frontend from the one public origin.
- API-1: the generated TypeScript and both drift checks are unchanged.
- ADR 0020 O8d / S1c: the backend reports its release version, and a frontend from another release shows the
  "please reload" banner.

## Consequences

- ADR 0016 marks OPS-1 superseded and states the revised text. ADR 0020's O1a, O1b, and O1c / E1a are read
  together with this record, and this record wins where they differ.
- `06` gives the operator a way to place the bundled frontend where the proxy serves it, as an operator command
  whose name and flags are delegated (DOC-2). It drops the npm package, the npm publication, and the check that two
  packages share a version, and it plans the code and CI changes.
- `07` takes the extension-build source from Concord's repository at the release tag. Its build checks and build
  manifest apply when an operator rebuilds the frontend with extensions.
- No host package is published, so extension authors develop and type-check against a checkout of the release
  source; `07` requires the public-API import specifier to resolve there.
- EXT-1's text is unchanged. Its "when building the packages" now means the frontend and backend builds, which
  produce the one package.
- `05` no longer describes the frontend and backend as separate packages.
- `AGENTS.md` and `docs/README.md` stop describing an npm publication.
