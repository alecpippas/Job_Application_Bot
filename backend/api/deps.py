from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.core.settings import Settings, get_settings
from backend.db.models import Profile
from backend.db.session import get_db


def get_request_id(request: Request) -> str:
    """Match middleware-assigned request.state.request_id when present."""
    state_rid = getattr(request.state, "request_id", None)
    if isinstance(state_rid, str) and state_rid:
        return state_rid
    rid = request.headers.get("x-request-id")
    if rid:
        return rid if rid.startswith("req_") else f"req_{rid}"
    return f"req_{uuid.uuid4().hex[:16]}"


def get_canonical_profile(db: Session) -> Profile:
    p = db.execute(select(Profile)).scalars().first()
    if not p:
        from backend.core.exceptions import ApiError

        raise ApiError("PROFILE_NOT_FOUND", "No profile exists yet.", http_status=404)
    return p


def get_profile_dep(db: DbSession) -> Profile:
    return get_canonical_profile(db)


DbSession = Annotated[Session, Depends(get_db)]
ProfileDep = Annotated[Profile, Depends(get_profile_dep)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
RequestId = Annotated[str, Depends(get_request_id)]
