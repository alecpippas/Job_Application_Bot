"""Shared helpers for API contract tests (docs/contracts/api/API_CONTRACTS.md)."""

from __future__ import annotations


def assert_success_envelope(body: dict) -> dict:
    assert "data" in body
    assert "error" in body
    assert body["error"] is None
    assert "meta" in body
    meta = body["meta"]
    assert meta.get("request_id", "").startswith("req_")
    assert "timestamp" in meta
    assert isinstance(meta["timestamp"], str)
    return body["data"]


def assert_error_envelope(body: dict, *, code: str | None = None) -> dict:
    assert body.get("data") is None
    assert "error" in body and body["error"] is not None
    err = body["error"]
    assert "code" in err and "message" in err and "details" in err
    if code is not None:
        assert err["code"] == code
    assert "meta" in body
    return err
