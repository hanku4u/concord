"""Application factory."""

from __future__ import annotations

from typing import TYPE_CHECKING

from fastapi import FastAPI

from concord.api import health
from concord.contract import API_PREFIX, CONTRACT_VERSION

if TYPE_CHECKING:
    from concord.config import LoadedConfig


def create_app(config: LoadedConfig | None = None) -> FastAPI:
    """Build the ASGI application.

    The interactive docs and the runtime schema route are disabled: the schema is a build artifact produced by
    ``concord schema export`` (`05` P16), not something the deployment serves.
    """
    app = FastAPI(
        title="Concord",
        version=CONTRACT_VERSION,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.state.config = config
    app.include_router(health.router, prefix=API_PREFIX)
    return app
