from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from backend.api.envelope import error_envelope, utc_iso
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
        errs = exc.errors()
        field_errors = []
        invalid_fields: list[str] = []
        for e in errs:
            loc = e.get("loc", ())
            name = str(loc[-1]) if loc else "body"
            invalid_fields.append(name)
            field_errors.append(
                {
                    "field_path": name,
                    "code": e.get("type", "invalid"),
                    "message": e.get("msg", "Invalid"),
                    "constraint": str(e.get("ctx", {})),
                }
            )
        body = error_envelope(
            "VALIDATION_INVALID_FORMAT",
            "Request validation failed",
            rid,
            {"field_errors": field_errors, "invalid_fields": invalid_fields},
        )
        return JSONResponse(status_code=422, content=body)

    @app.get("/health")
    def health():
        return {"status": "ok", "timestamp": utc_iso()}

    app.include_router(api_router, prefix="/api")

    return app


app = create_app()
