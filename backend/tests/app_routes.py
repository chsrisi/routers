"""Every route of the app, flattened. FastAPI (0.16x) keeps an included router as one wrapper
route whose ``original_router`` holds the routes, so ``app.routes`` alone misses them. Routers
are included without an extra prefix or dependencies (src/main.py), so a route's own path and
dependencies are the effective ones."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any


def iter_routes(routes: list[Any]) -> Iterator[Any]:
    for route in routes:
        inner = getattr(route, "original_router", None)
        if inner is not None:
            yield from iter_routes(inner.routes)
        else:
            yield route
