"""Shared Pydantic models and projection helpers (API and event wire shapes).

backend/contracts/ contains executable code models (Pydantic classes, projection helpers, request modeles) that
are used to validate and project data between the backend and the frontend.

These contracts are used by the backend implmentation/tests at runtime.

"""

from backend.contracts.projections import (
    ApplicationRunResource,
    RunEventProjection,
    application_run_to_resource,
    run_event_to_projection,
)
from backend.contracts.run_control import StartRunRequest

__all__ = [
    "ApplicationRunResource",
    "RunEventProjection",
    "StartRunRequest",
    "application_run_to_resource",
    "run_event_to_projection",
]
