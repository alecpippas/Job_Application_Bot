from __future__ import annotations

import logging
import traceback
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from starlette.middleware.cors import CORSMiddleware

from backend.api.envelope import error_envelope, error_envelope_for_validation_errors, utc_iso
from backend.api.routes import router as api_router
from backend.core.bootstrap import ensure_bootstrap_data
from backend.core.exceptions import ApiError
from backend.core.settings import get_settings
from backend.db.session import get_session_factory
from backend.runtime.worker import start_worker_thread

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    factory = get_session_factory()
    db = factory()
    try:
        ensure_bootstrap_data(db)
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("bootstrap failed")
    finally:
        db.close()
    _worker_thread, stop_worker = start_worker_thread()
    app.state.runtime_worker_stop = stop_worker
    yield
    stop_worker.set()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.api_title, lifespan=lifespan)

    origins = [o.strip() for o in settings.cors_allowed_origins.split(",") if o.strip()]
    if origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["*"],
            expose_headers=["x-request-id", "X-Request-ID"],
        )

    @app.middleware("http")
    async def add_request_id(request: Request, call_next):
        import uuid

        rid = request.headers.get("x-request-id") or f"req_{uuid.uuid4().hex[:16]}"
        if not rid.startswith("req_"):
            rid = f"req_{rid}"
        request.state.request_id = rid
        response = await call_next(request)
        response.headers["x-request-id"] = rid
        return response

    @app.exception_handler(ApiError)
    async def api_error_handler(request: Request, exc: ApiError):
        rid = getattr(request.state, "request_id", "req_unknown")
        body = error_envelope(exc.code, exc.message, rid, exc.details)
        return JSONResponse(status_code=exc.http_status, content=body)

    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, exc: RequestValidationError):
        rid = getattr(request.state, "request_id", "req_unknown")
        body = error_envelope_for_validation_errors(exc.errors(), rid)
        return JSONResponse(status_code=422, content=body)

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        rid = getattr(request.state, "request_id", "req_unknown")
        detail = exc.detail
        if isinstance(detail, str):
            msg = detail
        elif isinstance(detail, list):
            msg = "; ".join(str(x) for x in detail)
        else:
            msg = str(detail)
        body = error_envelope("SYSTEM_INTERNAL_ERROR", msg, rid, {"http_status": exc.status_code})
        return JSONResponse(status_code=exc.status_code, content=body)

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        rid = getattr(request.state, "request_id", "req_unknown")
        logger.exception("unhandled error request_id=%s", rid)
        body = error_envelope(
            "SYSTEM_INTERNAL_ERROR",
            "An unexpected error occurred.",
            rid,
            {"trace_hint": traceback.format_exc()[-2000:]} if settings.debug else {},
        )
        return JSONResponse(status_code=500, content=body)

    @app.get("/health")
    def health():
        return {"status": "ok", "timestamp": utc_iso()}

    app.include_router(api_router, prefix="/api")

    return app


app = create_app()
