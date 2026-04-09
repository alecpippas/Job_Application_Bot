"""Request bodies for application run control (API_CONTRACTS.md)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class StartRunRequest(BaseModel):
    """POST /api/application-runs/start body."""

    application_id: str | None = None
    job_id: str | None = None
    resume_version_id: str = Field(..., min_length=1)
