"""Application factory."""

from fastapi import FastAPI

from concord.api import health
from concord.contract import API_PREFIX, CONTRACT_VERSION


def create_app() -> FastAPI:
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
    app.include_router(health.router, prefix=API_PREFIX)
    return app
