"""Retention purges of the active store (`04` stage 5; MSG-3, P10a, P10b; ADR 0020 M3a, M3b, M3d, Q16b).

- Event-log rows go once ``retention.event_log_days`` have passed since they occurred, the same for every event type
  (M3a, M3b). An event at ``t`` is kept through ``t + days - 1s`` and purged by a run at ``t + days`` or later. A
  client whose cursor falls before the oldest retained row gets ``ReplayUnavailable`` and resyncs over HTTP.
- Previous versions go once ``retention.edit_history_days`` have passed since a newer version replaced them, at
  exactly the end of the period (Q16b). Reads apply the same boundary, so an expired version is never served while
  it waits for a purge.

A purge deletes no message: messages persist until deleted (SRV-9). Purges are logged operationally and write no
audit record (M3d). Delegated choice (DOC-2): the server runs them itself, at startup before it serves and then
every ``PURGE_INTERVAL``, since the runtime role may delete these rows and the log must never grow without bound
(P10b).
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from sqlalchemy import text

if TYPE_CHECKING:
    from sqlalchemy import Connection, Engine

    from concord.clock import Clock
    from concord.config import RetentionConfig

log = logging.getLogger("concord.retention")

PURGE_INTERVAL = timedelta(hours=1)  # delegated (DOC-2)


@dataclass(frozen=True)
class Purged:
    events: int
    versions: int


def version_cutoff(retention: RetentionConfig, now: datetime) -> datetime:
    """A version replaced at or before this instant has expired (Q16b)."""
    return now - timedelta(days=retention.edit_history_days)


def _event_cutoff(retention: RetentionConfig, now: datetime) -> datetime | None:
    """``None`` when the period reaches back past the earliest representable time, so nothing can be old enough."""
    try:
        return now - timedelta(days=retention.event_log_days)
    except OverflowError:
        return None


def purge(connection: Connection, retention: RetentionConfig, now: datetime) -> Purged | None:
    """Delete expired event-log rows and previous versions in the caller's transaction; the caller commits. Returns
    ``None`` and deletes nothing while a restore is in progress, since a restore orders its own steps (M4d)."""
    if connection.execute(text("SELECT restore_in_progress FROM deployment_state")).scalar_one():
        return None
    cutoff = _event_cutoff(retention, now)
    events = 0 if cutoff is None else connection.execute(
        text("DELETE FROM events WHERE occurred_at <= :cutoff"), {"cutoff": cutoff}).rowcount
    versions = connection.execute(text("DELETE FROM message_versions WHERE replaced_at <= :cutoff"),
                                  {"cutoff": version_cutoff(retention, now)}).rowcount
    return Purged(events, versions)


def run(engine: Engine, retention: RetentionConfig, clock: Clock) -> Purged | None:
    with engine.begin() as connection:
        purged = purge(connection, retention, clock.now())
    if purged is None:
        log.info("retention purge skipped: a restore is in progress")
        return None
    log.info("retention purge removed %d event-log row(s) and %d previous version(s)", purged.events,
             purged.versions)  # operational, never audited (M3d)
    return purged


def run_logged(engine: Engine, retention: RetentionConfig, clock: Clock) -> None:
    """``run``, with a failure logged by type only: housekeeping, retried at the next interval."""
    try:
        run(engine, retention, clock)
    except Exception as exc:  # noqa: BLE001
        log.warning("retention purge failed (%s); retrying in %s", type(exc).__name__, PURGE_INTERVAL)


async def scheduled(engine: Engine, retention: RetentionConfig, clock) -> None:  # noqa: ANN001
    """Every ``PURGE_INTERVAL`` after the startup run; ``clock`` returns the current clock, so a test may replace
    it."""
    while True:
        await asyncio.sleep(PURGE_INTERVAL.total_seconds())
        await asyncio.to_thread(run_logged, engine, retention, clock())
