"""The read-only audit page's operation (ADR 0020 A18d, A18e; `03` stage 8; `10` P20).

An instance administrator reads the audit records newest first, ties broken by identifier (S3c), a page at a time
by an opaque cursor (S3a's page size; S3d's refusal of a bad cursor). Records carry the A18e fields only, never
content, credentials, or session values (AUD-2). Reading them is not itself audited (A18d). A caller without the
authority gets ``Forbidden``.
"""

from __future__ import annotations

import base64
import binascii
import json
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, ConfigDict
from sqlalchemy import text

from concord.access import is_instance_administrator
from concord.auth import CurrentSession, require_session
from concord.errors import DomainError, error_responses, forbidden

router = APIRouter(tags=["administration"])
SessionDep = Annotated[CurrentSession, Depends(require_session)]


class AuditRecordView(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    occurred_at: datetime
    actor_kind: Literal["account", "operator"]
    actor_id: str | None
    action: str
    target_type: str
    target_id: str
    server_id: str | None
    outcome: Literal["succeeded", "denied"]


class AuditPage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    records: list[AuditRecordView]
    next_cursor: str | None


def _encode(occurred_at: datetime, record_id: str) -> str:
    raw = json.dumps([occurred_at.isoformat(), record_id]).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _decode(cursor: str) -> tuple[datetime, str]:
    """S3d: a cursor that does not decode is ``validation_failed`` naming the field, with no domain identifier."""
    try:
        when, record_id = json.loads(base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)))
        return datetime.fromisoformat(when), str(record_id)
    except (ValueError, TypeError, binascii.Error):
        raise DomainError("validation_failed", details={"fields": [{"field": "cursor", "rule": "cursor"}]}) from None


@router.get("/admin/audit-records", operation_id="listAuditRecords", response_model=AuditPage,
            responses=error_responses("unauthenticated", "forbidden", "validation_failed", "unavailable", "internal"))
def list_audit_records(current: SessionDep, request: Request, cursor: str | None = Query(None),
                       limit: int | None = Query(None, ge=1)) -> AuditPage:
    settings = request.app.state.config.settings.lists
    size = min(limit or settings.page_size, settings.page_size_max)
    with request.app.state.engine.connect() as connection:
        if not is_instance_administrator(connection, current):
            raise forbidden()  # before the cursor is judged, so a caller without the authority learns nothing more
        after = _decode(cursor) if cursor else None
        rows = connection.execute(text(
            "SELECT id, occurred_at, actor_kind, actor_id, action, target_type, target_id, server_id, outcome"
            " FROM audit_records WHERE CAST(:at AS timestamptz) IS NULL"
            " OR (occurred_at, id COLLATE \"C\") < (:at, CAST(:id AS text) COLLATE \"C\")"
            " ORDER BY occurred_at DESC, id COLLATE \"C\" DESC LIMIT :n"),
            {"at": after[0] if after else None, "id": after[1] if after else None, "n": size + 1}).all()
    page = rows[:size]
    return AuditPage(records=[AuditRecordView(**r._mapping) for r in page],
                     next_cursor=_encode(page[-1].occurred_at, page[-1].id) if len(rows) > size else None)
