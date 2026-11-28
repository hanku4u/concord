"""Liveness and readiness (ADR 0020 O7b; `06` P35).

Both are unauthenticated and return only a status: no versions, counts, or configuration.
"""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

router = APIRouter(prefix="/health", tags=["health"])


class HealthStatus(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ok", "unavailable"]


@router.get("/live", operation_id="getLiveness", response_model=HealthStatus)
def liveness() -> HealthStatus:
    return HealthStatus(status="ok")


@router.get("/ready", operation_id="getReadiness", response_model=HealthStatus)
def readiness() -> HealthStatus:
    # Later stages report "unavailable" in restore or restore-required mode (`06` P55).
    return HealthStatus(status="ok")
