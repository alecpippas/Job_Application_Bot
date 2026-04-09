"""Pydantic models for POST /api/discovery-runs intent (M2.1)."""

from __future__ import annotations

from typing import Any, Literal
# typingh

from pydantic import BaseModel, Field, model_validator

Mode = Literal["full", "incremental"]
ResolutionStrategy = Literal["hybrid", "search_only", "static_seeds_only"]
RemotePref = Literal["any", "remote", "onsite"]


class TargetCompany(BaseModel):
    name: str | None = None
    domain: str | None = None
    careers_url_hint: str | None = None


class DiscoveryIntent(BaseModel):
    mode: Mode
    resolution_strategy: ResolutionStrategy
    target_companies: list[TargetCompany] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    locations: list[str] = Field(default_factory=list)
    remote_preference: RemotePref = "any"
    max_companies: int = Field(default=20, ge=1, le=500)
    max_jobs_per_board: int = Field(default=100, ge=1, le=5000)
    max_jobs_total: int | None = Field(default=None, ge=1)
    allow_domains: list[str] = Field(default_factory=list)
    deny_domains: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_nonempty_strategy(self) -> DiscoveryIntent:
        has_targets = bool(self.target_companies)
        has_keywords = bool(self.keywords)
        if self.resolution_strategy == "static_seeds_only":
            if not has_targets and not has_keywords:
                raise ValueError(
                    "static_seeds_only requires target_companies and/or keywords for resolution context"
                )
            if has_targets:
                for t in self.target_companies:
                    if t.domain or t.careers_url_hint:
                        return self
                if not has_keywords:
                    raise ValueError(
                        "static_seeds_only requires domain, careers_url_hint, or keywords per contract"
                    )
        if not has_targets and not has_keywords:
            raise ValueError("Provide target_companies and/or keywords")
        return self


def parse_intent_dict(data: dict[str, Any]) -> DiscoveryIntent:
    return DiscoveryIntent.model_validate(data)


def redact_intent_for_snapshot(intent: DiscoveryIntent) -> dict[str, Any]:
    """Safe JSON snapshot for discovery_runs (no secrets)."""
    return intent.model_dump(mode="json")
