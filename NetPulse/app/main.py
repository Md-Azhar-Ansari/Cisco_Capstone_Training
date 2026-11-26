import re
import time
import traceback
from contextlib import asynccontextmanager
from uuid import uuid4

import structlog
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, PlainTextResponse

from app.db import models
from app.db.database import Base, engine
from app.logging_config import configure_logging
from app.routes.devices import router
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError


configure_logging()
logger = structlog.get_logger("netpulse.http")
SAFE_ID = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="NetPulse", lifespan=lifespan)


@app.middleware("http")
async def trace_request(request: Request, call_next):
    structlog.contextvars.clear_contextvars()
    supplied_id = request.headers.get("X-Request-ID", "")
    request_id = supplied_id if SAFE_ID.fullmatch(supplied_id) else uuid4().hex
    request.state.request_id = request_id
    structlog.contextvars.bind_contextvars(request_id=request_id)
    started = time.perf_counter()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        response.headers["X-Request-ID"] = request_id
        return response
    except Exception as error:
        frames = traceback.extract_tb(error.__traceback__)
        logger.error("request_failed", error_type=type(error).__name__,
                     stack_trace=[f"{frame.filename}:{frame.lineno} in {frame.name}" for frame in frames])
        raise
    finally:
        route = request.scope.get("route")
        path = getattr(route, "path", request.url.path)
        logger.info("request_completed", method=request.method, path=path,
                    status_code=status_code, duration_ms=round((time.perf_counter() - started) * 1000, 2))
        structlog.contextvars.clear_contextvars()


def log_domain_error(error: DeviceAlreadyExistsError | DeviceNotFoundError) -> None:
    fields = {"error_type": type(error).__name__}
    if SAFE_ID.fullmatch(error.device_id):
        fields["device_id"] = error.device_id
    logger.warning("domain_error", **fields)


@app.exception_handler(DeviceAlreadyExistsError)
async def duplicate_device_handler(request: Request, error: DeviceAlreadyExistsError) -> JSONResponse:
    log_domain_error(error)
    return JSONResponse(status_code=409, content={"detail": str(error)})


@app.exception_handler(DeviceNotFoundError)
async def missing_device_handler(request: Request, error: DeviceNotFoundError) -> JSONResponse:
    log_domain_error(error)
    return JSONResponse(status_code=404, content={"detail": str(error)})


@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, error: Exception) -> PlainTextResponse:
    request_id = getattr(request.state, "request_id", uuid4().hex)
    return PlainTextResponse("Internal Server Error", status_code=500, headers={"X-Request-ID": request_id})


app.include_router(router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}