import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from src.config import settings
from src.settings_guard import enforce_startup_rules
from src.routers import admin, device
from src.services import scheduler

logging.basicConfig(level=logging.INFO)

VERSION = "0.1.0"


@asynccontextmanager
async def lifespan(_: FastAPI):
    enforce_startup_rules()
    task = asyncio.create_task(scheduler.run()) if settings.run_scheduler else None
    yield
    if task:
        task.cancel()


app = FastAPI(title="Routers", version=VERSION, lifespan=lifespan)
app.include_router(device.router)
app.include_router(admin.router)


@app.get("/api/meta")
def meta() -> dict:
    return {
        "server_version": VERSION,
        "tz": settings.tz.key,
        "ops_start": settings.ops_start.strftime("%H:%M"),
        "ops_end": settings.ops_end.strftime("%H:%M"),
    }
