"""The FastAPI app: logging, startup rules, error handlers, routers, the scheduler."""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from src.config import settings
from src.exceptions import (
    CodedHTTPException,
    DomainException,
    coded_http_exception_handler,
    domain_exception_handler,
)
from src.logging_config import configure_logging
from src.routers import (
    admin_devices,
    admin_flags,
    admin_places,
    admin_routes,
    admin_shifts,
    auth,
    device,
    meta,
    websocket,
)
from src.services import scheduler
from src.settings_guard import enforce_startup_rules
from src.version import VERSION

__all__ = ["VERSION", "app"]

configure_logging()


@asynccontextmanager
async def lifespan(_: FastAPI):
    enforce_startup_rules()
    task = asyncio.create_task(scheduler.run()) if settings.run_scheduler else None
    yield
    if task:
        task.cancel()


app = FastAPI(title="Routers", version=VERSION, lifespan=lifespan)
app.add_exception_handler(DomainException, domain_exception_handler)
app.add_exception_handler(CodedHTTPException, coded_http_exception_handler)

app.include_router(device.router)
app.include_router(auth.router)
app.include_router(websocket.router)
app.include_router(admin_devices.router)
app.include_router(admin_places.router)
app.include_router(admin_routes.router)
app.include_router(admin_shifts.router)
app.include_router(admin_flags.router)
app.include_router(meta.router)
