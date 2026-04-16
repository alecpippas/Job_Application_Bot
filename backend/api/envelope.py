from __future__ import annotations

import base64
import json
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urljoin

from fastapi import Request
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


def artifact_download_url(
    *,
    request: Request | None,
    artifact_id: str,
    public_base_url: str,
) -> str:
    """
    Build GET-able URL for /api/artifacts/{artifact_id}/download.

    Prefer the incoming request URL (correct Host/scheme for direct API calls); fall back to
    configured public_base_url for tests or non-request contexts.
    """
    rel_path = f"api/artifacts/{artifact_id}/download"
    if request is not None:
        return urljoin(str(request.base_url), rel_path)
    base = public_base_url.rstrip("/") + "/"
    return urljoin(base, rel_path)


def _field_path_from_loc(loc: tuple[Any, ...] | list[Any]) -> str:
    skip = {"body", "query", "path", "header", "cookie"}
    out: list[str] = []
    for x in loc:
        if x in skip:
            continue
        if isinstance(x, int):
            if out:
                out[-1] = f"{out[-1]}[{x}]"
            else:
                out.append(f"[{x}]")
        else:
            out.append(str(x))
    return ".".join(out) if out else "body"


def _inner_field_code_and_constraint(err_type: str, err: dict[str, Any]) -> tuple[str, str]:
    """Semantic code + constraint for API_CONTRACTS.md field_errors entries."""
    if err_type in ("missing",):
        return "required", "non_empty"
    if err_type in ("literal_error", "enum"):
        return "invalid_enum", err_type
    if err_type in (
        "greater_than",
        "greater_than_equal",
        "less_than",
        "less_than_equal",
        "multiple_of",
    ):
        return "invalid_value", err_type
    if err_type in ("bool_parsing", "int_parsing", "float_parsing", "string_type", "dict_type", "list_type"):
        return "invalid_format", err_type
    if err_type in ("string_too_short", "string_too_long"):
        return "invalid_length", err_type
    if err_type.startswith("value_error"):
        return "invalid_value", err_type
    return "invalid", err_type


def primary_validation_error_code(field_errors_payload: list[dict[str, Any]]) -> str:
    """Choose one VALIDATION_* code for the envelope from field-level issues (API_CONTRACTS.md)."""
    codes = {fe.get("code") for fe in field_errors_payload}
    if "required" in codes:
        return "VALIDATION_REQUIRED_FIELD_MISSING"
    if "invalid_enum" in codes:
        return "VALIDATION_INVALID_ENUM"
    for fe in field_errors_payload:
        c = str(fe.get("constraint", ""))
        if c.startswith(("greater_than", "less_than")) or c == "multiple_of":
            return "VALIDATION_INVALID_RANGE"
    return "VALIDATION_INVALID_FORMAT"


def validation_details_from_errors(errors: list[dict[str, Any]]) -> dict[str, Any]:
    """Map FastAPI/Pydantic validation errors to API_CONTRACTS.md 422 details."""
    field_errors: list[dict[str, Any]] = []
    invalid_fields: list[str] = []
    for e in errors:
        loc = e.get("loc") or ()
        field_path = _field_path_from_loc(tuple(loc))
        err_type = str(e.get("type", "invalid"))
        msg = str(e.get("msg", "Invalid"))
        inner_code, constraint = _inner_field_code_and_constraint(err_type, e)
        field_errors.append(
            {
                "field_path": field_path,
                "code": inner_code,
                "message": msg,
                "constraint": constraint,
            }
        )
        if field_path not in invalid_fields:
            invalid_fields.append(field_path)
    return {"field_errors": field_errors, "invalid_fields": invalid_fields}


def error_envelope_for_validation_errors(
    errors: list[dict[str, Any]],
    request_id: str,
    *,
    message: str | None = None,
) -> dict[str, Any]:
    details = validation_details_from_errors(errors)
    code = primary_validation_error_code(details["field_errors"])
    summary = message or "Request validation failed"
    return error_envelope(code, summary, request_id, details)
