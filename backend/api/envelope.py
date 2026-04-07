from __future__ import annotations

import base64
import json
from datetime import datetime, timezone
from typing import Any

from fastapi.responses import JSONResponse

from backend.core.exceptions import ApiError


def utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def success_envelope(data: Any, request_id: str) -> dict[str, Any]:
    return {
        "data": data,
        "error": None,
        "meta": {"request_id": request_id, "timestamp": utc_iso()},
    }


def error_envelope(
    code: str,
    message: str,
    request_id: str,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "data": None,
        "error": {"code": code, "message": message, "details": details or {}},
        "meta": {"request_id": request_id, "timestamp": utc_iso()},
    }


def api_error_response(err: ApiError, request_id: str) -> JSONResponse:
    body = error_envelope(err.code, err.message, request_id, err.details)
    return JSONResponse(status_code=err.http_status, content=body)


def encode_cursor(offset: int) -> str:
    raw = json.dumps({"o": offset}).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(cursor: str | None) -> int:
    if not cursor:
        return 0
    pad = "=" * (-len(cursor) % 4)
    try:
        raw = base64.urlsafe_b64decode(cursor + pad)
        d = json.loads(raw.decode())
        return int(d.get("o", 0))
    except Exception:
        return 0
