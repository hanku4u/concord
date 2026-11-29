"""Application factory."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

from fastapi import FastAPI, Request, Response

from concord.api import (account, admin_dm, admin_sessions, audit_read, channels, conversations, health, invitations,
                         memberships, messages, password, registration, servers, session, signin)
from concord.contract import API_PREFIX, CONTRACT_VERSION
from concord import errors
from concord.errors import error_response

if TYPE_CHECKING:
    from concord.config import LoadedConfig

log = logging.getLogger("concord.startup")

LIVENESS_PATH = f"{API_PREFIX}/health/live"


class DatabaseUnavailable(RuntimeError):
    """The database cannot be reached at startup; the process refuses to start (`06` "Errors")."""


class DeletionLedgerUnavailable(RuntimeError):
    """The ledger location is missing or unreadable at startup; the process refuses to start (`06` P53)."""


def _check_database(app: FastAPI, config: LoadedConfig) -> None:
    """Refuse to serve an older, newer, or modified schema (ADR 0020 O4e; `06` P29), and record the serving role."""
    from sqlalchemy import text

    from concord.db.engine import make_engine
    from concord.db.migrate import schema_status

    engine = make_engine(config.settings.database, "runtime")
    app.state.engine = engine
    try:
        with engine.connect() as connection:
            status = schema_status(connection)
            app.state.database_role = connection.execute(text("SELECT current_user")).scalar_one()
    except Exception as exc:  # noqa: BLE001 - reported by type only; a driver message may name hosts or users
        # Refuse to start, so a supervisor restarts the process rather than leaving it at 503 while liveness says ok.
        log.error("DatabaseUnavailable: cannot reach the database at startup (%s)", type(exc).__name__)
        engine.dispose()
        raise DatabaseUnavailable("cannot reach the database at startup") from None
    if not status.servable:
        log.error("schema version mismatch: %s (recorded %s, expected %s)", status.status, status.recorded,
                  status.expected)
        app.state.unavailable = "SchemaVersionMismatch"
        return
    _check_ledger(app, config)


def _check_ledger(app: FastAPI, config: LoadedConfig) -> None:
    """Restore-required mode is enforced at every start (ADR 0021; `06` P55)."""
    from concord.clock import SystemClock
    from concord.ledger import make_writer
    from concord.ledger.startup import Mode, check
    from concord.ledger.storage import LedgerStorageError

    writer = make_writer(config.settings.ledger, SystemClock())
    app.state.ledger_writer = writer
    try:
        with app.state.engine.connect() as connection:
            result = check(writer, connection, config.settings.ledger.path)
    except (LedgerStorageError, errors.DomainError):
        log.error("DeletionLedgerUnavailable: the ledger location is missing, unreadable, or locked")
        app.state.engine.dispose()
        raise DeletionLedgerUnavailable("the deletion ledger is unavailable at startup") from None
    app.state.ledger_mode = result.mode
    if result.mode != Mode.RESTORE_REQUIRED:
        from concord.sessions import sweep_expired

        try:
            with app.state.engine.begin() as connection:
                swept = sweep_expired(connection, app.state.clock.now())
        except Exception as exc:  # noqa: BLE001 - housekeeping: presentation and issuance still remove expired rows
            log.warning("startup session sweep failed (%s); continuing", type(exc).__name__)
            swept = 0
        if swept:
            log.info("removed %d expired session(s) at startup", swept)
    if result.mode == Mode.RESTORE_REQUIRED:
        log.error("RestoreRequired: %s", result.reason)
        app.state.unavailable = "RestoreRequired"


def create_app(config: LoadedConfig | None = None) -> FastAPI:
    """Build the ASGI application.

    The interactive docs and the runtime schema route are disabled: the schema is a build artifact produced by
    ``concord schema export`` (`05` P16), not something the deployment serves. Without a configuration (schema
    export, unit tests) no database is touched.
    """

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if config is not None:
            _check_database(app, config)
            from concord.passwords import PasswordHashing
            from concord.realtime.hub import Hub

            app.state.hashing = PasswordHashing(config.settings.passwords)
            app.state.hub = Hub(app.state.engine, lambda: app.state.clock)
            await app.state.hub.start()
            if app.state.unavailable is None:  # never while refusing service (restore-required, schema mismatch)
                import asyncio

                from concord import retention

                retention.run_logged(app.state.engine, config.settings.retention, app.state.clock)
                app.state.purger = asyncio.create_task(retention.scheduled(
                    app.state.engine, config.settings.retention, lambda: app.state.clock))
        yield
        purger = getattr(app.state, "purger", None)
        if purger is not None:  # wait for a run in flight before the engine goes
            import asyncio
            import contextlib

            purger.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await purger
        hub = getattr(app.state, "hub", None)
        if hub is not None:
            await hub.stop()
        engine = getattr(app.state, "engine", None)
        if engine is not None:
            engine.dispose()
        hashing = getattr(app.state, "hashing", None)
        if hashing is not None:
            hashing.close()
            app.state.hashing = None

    app = FastAPI(
        title="Concord",
        version=CONTRACT_VERSION,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )
    app.state.config = config
    app.state.unavailable = None
    app.state.ledger_mode = None
    from concord.client_source import networks
    from concord.clock import SystemClock
    from concord.ratelimit import RateLimits

    if config is not None:  # the schema export builds the app without a configuration
        app.state.clock = SystemClock()
        # Read once per process: rotating the secret takes a restart and invalidates every token (ADR 0020 O9b).
        app.state.csrf_secret = config.settings.secrets.csrf_secret.read().encode("utf-8")
        app.state.trusted_proxies = networks(config.settings.http.trusted_proxies)
        app.state.rate_limits = RateLimits(config.settings.rate_limits, app.state.clock)

    @app.middleware("http")
    async def refuse_when_unavailable(request: Request, call_next: Callable[[Request], Awaitable[Response]]
                                      ) -> Response:
        reason = request.app.state.unavailable
        if reason is not None and request.url.path != LIVENESS_PATH:
            return error_response("unavailable", None, reason, request_id=errors.request_id_of(request))
        return await call_next(request)

    errors.install(app)
    app.include_router(health.router, prefix=API_PREFIX)
    app.include_router(registration.router, prefix=API_PREFIX)
    app.include_router(signin.router, prefix=API_PREFIX)
    app.include_router(session.router, prefix=API_PREFIX)
    app.include_router(admin_sessions.router, prefix=API_PREFIX)
    app.include_router(admin_dm.router, prefix=API_PREFIX)
    app.include_router(audit_read.router, prefix=API_PREFIX)
    app.include_router(password.router, prefix=API_PREFIX)
    app.include_router(account.router, prefix=API_PREFIX)
    app.include_router(servers.router, prefix=API_PREFIX)
    app.include_router(channels.router, prefix=API_PREFIX)
    app.include_router(memberships.router, prefix=API_PREFIX)
    app.include_router(invitations.router, prefix=API_PREFIX)
    app.include_router(messages.router, prefix=API_PREFIX)
    app.include_router(conversations.router, prefix=API_PREFIX)
    from concord.realtime import endpoint

    app.include_router(endpoint.router, prefix=API_PREFIX)
    return app
