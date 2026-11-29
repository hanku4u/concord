"""The account's own profile: changing its display name (`01` "Account, username, and display name"; ADR 0020 Q3a,
Q3b). Only the account itself may change it, so the operation has no account parameter; an empty value restores the
username default (delegated, DOC-2). The username never changes (Q2c)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text

from concord import inputs
from concord.api.registration import Account
from concord.auth import CurrentSession, require_session
from concord.errors import error_responses

router = APIRouter(tags=["account"])


class ProfileChange(inputs.RequestModel):
    display_name: str


@router.patch("/account", operation_id="changeOwnDisplayName", response_model=Account,
              responses=error_responses("unauthenticated", "forbidden", "unavailable", "internal"))
def change_display_name(body: ProfileChange, request: Request,
                   current: Annotated[CurrentSession, Depends(require_session)]) -> Account:
    # An empty value restores the default; anything else, whitespace-only included, must pass Q3b.
    value = None if body.display_name == "" else inputs.display_name_value(body.display_name)
    with request.app.state.engine.begin() as connection:
        connection.execute(text("UPDATE accounts SET display_name = :d WHERE id = :a"),
                           {"d": value, "a": current.account_id})
    return Account(id=current.account_id, username=current.username, display_name=value or current.username)
