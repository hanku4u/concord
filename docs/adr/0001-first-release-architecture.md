# 0001 First-release architecture

- **Status:** superseded by 0016 (accepted 2026-11-27; kept for rationale)
- **Supersedes:** none

## Context

Concord is a web application expected to serve about 500 users, not necessarily all at once. The user fixed the
first-release stack and scope: a FastAPI backend distributed as a PyPI package, a Vue frontend published as a
deployable npm package, PostgreSQL, one deployment holding its own accounts, private invite-only servers with
channels, real-time text chat, 1:1 direct messages, editable and deletable messages, open registration,
roles with a hierarchy, and trusted build-time extensibility.

How the parts fit together was undecided: frontend-to-backend integration, authentication and sessions,
real-time transport, event delivery, schema, and deployment shape. This record settles the architecture
direction the user approved for the first release. It states constraints and boundaries for later
specifications; it is not itself a detailed specification and does not fix schemas, names, or protocols.

Federation is a later goal inside one trusted corporate environment. No federation protocol, discovery
mechanism, or trust model is approved, and nothing in this record should be read as one.

## Decision

### Shape: modular monolith, two applications

Concord is a modular monolith: one backend application and one frontend application in this repository, in
separate frontend and backend directories at the repository root. The backend serves all server-side
behavior; modules inside it communicate in-process. The frontend is a separate build artifact that talks to
the backend over the network.

The first release runs one backend process. It does not assume multiple backend processes or replicas, a
shared cache, or a message broker. Horizontal scaling is later work. Dragonfly and Ceph S3 are available to
the project but not adopted; nothing may assume either.

### PostgreSQL is the source of truth

PostgreSQL holds all durable state: accounts, servers, channels, messages, roles, and the event log. Any
state kept elsewhere must be reconstructible from PostgreSQL. Schema, migrations, and indexing are not
decided here.

### Transport and API contract

The frontend reaches the backend over HTTP for request/response operations and over WebSockets for real-time
chat updates. The same backend process serves both.

The backend's OpenAPI schema is the source for generated frontend API types. Frontend request and response
types are generated from that schema rather than hand-maintained in parallel. The generator and the
generation step are not chosen here.

### Real-time delivery: transactional event log

A write that must produce a real-time effect records a domain event in the same PostgreSQL transaction as the
state change it describes. Delivery reads that log after commit and never publishes ahead of it, so a crash
between commit and delivery does not lose the event.

Retention, ordering guarantees, consumer offsets, replay, and the exact delivery guarantee are not decided
here. They belong to a specification that must exist before chat delivery is implemented. The event log is
internal to one deployment in the first release; it is not the federation transport.

### Authentication, registration, and identity

- Anyone who can reach a deployment may register; registration creates an account. Joining a server remains
  invitation-only.
- The first release authenticates with a local username and password.
- GitLab SSO is deferred, not rejected. Local sign-in and SSO are both intended to be available eventually.
  The SSO integration, session or token mechanism, password policy, and any verification requirements are
  not decided.
- Identities are instance-aware: every account and every referenced entity is identified together with the
  instance it belongs to, so a later federation layer can distinguish local from remote entities without
  remodelling. The identifier format is not decided.

### Authorization: one ordered role ladder per server

Each server has a single ordered ladder of roles. A role includes every permission granted to the roles
below it on the ladder, whether or not those lower roles are assigned to any member. A permission check
therefore resolves against a position on the ladder, not against a set of assigned roles.

Which roles exist, what each grants, how roles are assigned, and whether permissions can be overridden or
removed are not decided.

### First-release product scope

Servers are private and invitation-only and contain channels with real-time text chat. Direct messages are
1:1. Messages can be edited and deleted. Whether an edit keeps its history and who besides the author may
delete a message are not decided. File uploads are deferred; voice and video are out of scope.

### Extensibility

Extensibility is trusted and build-time. Operators add their own trusted code when building the backend and
frontend packages; the runtime loads no untrusted third-party code. The extension interface is versioned so
an extension can declare the interface version it targets. The extension points, manifest format, and
compatibility policy are not recorded. Runtime plugins are separate later work.

### Packaging and deployment

The backend is distributed as a PyPI package. PyPI is primarily a distribution and embedding convenience,
not the only way the backend is run. The frontend is published as a deployable npm package that the user
expects to extend with added features. Package names, publish process, configuration surface, and the
deployment topology of a real installation are not decided.

### Later work, kept separate

- **Federation** inside one trusted corporate environment: independently resourced departments run their own
  deployments, discover each other's users, exchange direct messages, and join other departments' servers and
  channels. No federation is implemented in the first release.
- Horizontal scaling.
- File uploads.
- Runtime plugins.
- GitLab SSO.

The federation protocol, discovery mechanism, cross-instance identity mapping, and trust model are not
finalized and require their own specification. It is recommended that a single department owns the resources
for the later federation effort, and that the security and trust model receive a detailed specification of
its own before that work starts.

## Options considered

### Modular monolith versus split services

Splitting the backend into services now would add deployment, networking, and failure-handling cost for an
application of about 500 users on a single deployment. In-process modules give the same boundaries without
that cost. Split services remain possible if load or team structure later demands them.

### Federation versus horizontal scaling as the growth path

Both were considered as ways to grow past a single deployment. Federation is the approved direction because
departments need independently resourced instances and their own data ownership; it addresses organizational
boundaries, not load. Horizontal scaling addresses load and remains a separate, later option. Neither is in
the first release, and choosing federation does not settle how a single instance scales.

### Local credentials versus GitLab SSO first

SSO-first would tie registration and sign-in to one corporate identity provider and complicate the approved
open registration for anyone with access to a deployment. Local username/password credentials keep the
authentication boundary inside the application and work in any deployment. SSO is deferred, with
instance-aware identities keeping the later addition from forcing an identity remodel.

### Build-time extensions versus runtime plugins

Runtime loading of third-party code would require isolation and a trust model that the first release does not
need, and it conflicts with the constraint that the runtime loads no untrusted code. Build-time extensions
give operators control at the point where they already build and deploy the packages. Runtime plugins are
deferred.

### Transactional event log versus publish-after-commit

Publishing an event after the database transaction commits can lose it when the process dies between commit
and publish, leaving clients and derived state inconsistent. Writing the event in the same transaction as
the state change removes that gap at the cost of a log table and a delivery step. The transactional log was
chosen; its delivery semantics still need a specification.

## Consequences

Easier:

- One deployable backend and one database to operate, back up, and reason about.
- Module calls stay in-process, so no network boundary inside the backend.
- The frontend contract follows the backend's OpenAPI schema instead of drifting from it.
- Operators extend Concord at build time with the same tooling they use to build it.

Harder:

- One backend process is a ceiling until horizontal scaling is designed.
- The event log adds retention, ordering, and delivery work that a direct publish would not.
- The versioned extension interface is an ongoing compatibility obligation.
- SSO must later share the identity model rather than replace it.
- Module boundaries are enforced by convention inside one process, not by deployment.

Adopted improvements, approved with the architecture:

- Instance-aware identities.
- A transactional event log.
- OpenAPI-generated frontend types.
- A versioned extension interface.

Prerequisites before implementing the affected areas:

- **Reliable delivery:** the event log's retention, ordering, replay, and delivery semantics must be
  specified before chat delivery is implemented.
- **Authentication and role semantics:** the session or token mechanism, registration conditions beyond open
  access, and the role ladder's role set, permissions, assignment, and enforcement must be specified before
  authentication and authorization are implemented.

Deferred:

- Federation protocol, discovery, identity mapping, and trust model.
- Horizontal scaling.
- File uploads.
- Runtime plugins.
- GitLab SSO.

Not decided by this record; do not infer them from it:

- Repository directory names and the layout inside each application.
- Database schema, table names, and migration tooling.
- Package names, publish process, and configuration format.
- Session or token format, password policy, and account verification.
- Role names, permission catalogue, role assignment, and override behavior.
- Message edit history and who may delete another author's message.
- Event log retention, ordering, replay, and delivery guarantees.
- Extension points, manifest format, and versioning scheme.
- Deployment topology.
- Any federation protocol or trust decision.
