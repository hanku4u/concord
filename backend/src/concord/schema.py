"""Deterministic OpenAPI schema artifact (API-1; `05` P16).

The same source always produces the same bytes: keys are sorted, indentation is fixed, and the file ends with
one newline.
"""

import json
from typing import Any

from fastapi.openapi.utils import get_openapi

from concord.app import create_app


def build_schema() -> dict[str, Any]:
    app = create_app()
    return get_openapi(title=app.title, version=app.version, routes=app.routes)


def render_schema(schema: dict[str, Any]) -> str:
    return json.dumps(schema, sort_keys=True, indent=2, ensure_ascii=False) + "\n"
