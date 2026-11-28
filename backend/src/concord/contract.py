"""HTTP contract constants (API-1, API-2).

The contract version is separate from the release version (ADR 0020 O1b): the release version changes every
release, while the contract stays at v1 until a change cannot be made additively. Keeping it out of the schema's
``info.version`` means a release bump never changes the generated TypeScript.
"""

API_PREFIX = "/api/v1"
CONTRACT_VERSION = "1"
