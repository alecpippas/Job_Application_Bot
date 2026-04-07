from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class ApiError(Exception):
    """Structured API error with a canonical ERROR_CODES.md code."""

    code: str
    message: str
    http_status: int = 500
    details: dict[str, Any] | None = None

    def __post_init__(self) -> None:
        super().__init__(self.message)
