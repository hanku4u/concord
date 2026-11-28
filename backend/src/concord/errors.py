"""The error envelope (`05` P10). Spec 05 stage 1 settles the full category and identifier set (S2a, S2b)."""

from __future__ import annotations

import secrets

from fastapi.responses import JSONResponse

STATUS = {
    "unauthenticated": 401,
    "forbidden": 403,
    "not_found": 404,
    "conflict": 409,
    "validation_failed": 422,
    "rate_limited": 429,
    "internal": 500,
    "unavailable": 503,
}


def new_request_id() -> str:
    return secrets.token_hex(8)


def error_response(category: str, message: str, domain_error: str | None = None, *, request_id: str | None = None
                   ) -> JSONResponse:
    body: dict[str, object] = {"category": category, "message": message, "request_id": request_id or new_request_id()}
    if domain_error is not None:
        body["domain_error"] = domain_error
    return JSONResponse(body, status_code=STATUS[category])
