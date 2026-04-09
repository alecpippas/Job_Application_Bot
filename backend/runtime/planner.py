"""Deterministic-first planning; optional LLM for ambiguous fields (RUNTIME_CONTRACTS)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Literal

from backend.core.ids import new_id
from backend.runtime.constants import CONFIDENCE_PAUSE_THRESHOLD

Kind = Literal["action", "pause_llm", "pause_recovery", "noop"]


@dataclass
class PlanOutcome:
    kind: Kind
    action: dict[str, Any] | None = None
    pause_reason: str | None = None
    error_code: str | None = None
    blocking_summary: str | None = None
    llm_hint: dict[str, Any] | None = None


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.lower().strip())


def _match_profile_field(label: str, profile: Any) -> tuple[str, Any] | None:
    n = _norm(label)
    if any(x in n for x in ("full name", "your name")) or (n == "name"):
        return ("text", profile.full_name)
    if "email" in n:
        return ("text", profile.email)
    if "phone" in n or "mobile" in n:
        return ("text", profile.phone)
    if "city" in n and "location" not in n:
        return ("text", profile.location_city)
    if "country" in n:
        return ("text", profile.location_country)
    if "linkedin" in n:
        return ("text", profile.linkedin_url)
    return None


def _match_answer_bank(label: str, answers: list[Any]) -> str | None:
    nl = _norm(label)
    for a in answers:
        if nl in _norm(a.question_text) or nl in _norm(a.question_key):
            return a.answer_text
    return None


def plan_next_step(
    *,
    phase: str,
    observed: dict[str, Any],
    profile: Any,
    answer_rows: list[Any],
    filled: set[str],
    apply_url: str,
    submitted_clicked: bool,
    llm_decide: Any | None = None,
) -> PlanOutcome:
    """phase: navigate | fill | verify — coordinator advances phase after goto and after submit."""
    if phase == "verify":
        return PlanOutcome(kind="noop")

    if phase == "navigate":
        return PlanOutcome(
            kind="action",
            action=_action(
                "goto_url",
                target_ref=apply_url,
                input_value=apply_url,
                safety="safe",
            ),
        )

    # fill
    if submitted_clicked:
        return PlanOutcome(
            kind="pause_recovery",
            pause_reason="recovery_failed",
            error_code="SYSTEM_INTERNAL_ERROR",
            blocking_summary="Unexpected: submitted_clicked in fill phase",
        )

    fields = sorted(
        observed.get("form_fields") or [],
        key=lambda f: (not bool(f.get("required")), f.get("field_id") or ""),
    )

    for f in fields:
        fid = f["field_id"]
        if fid in filled:
            continue
        cur = f.get("current_value")
        if cur:
            filled.add(fid)
            continue
        if f.get("field_type") in ("checkbox", "radio", "file"):
            continue
        label = f.get("label") or ""

        if not f.get("required"):
            pm = _match_profile_field(label, profile)
            am = _match_answer_bank(label, answer_rows)
            if pm:
                _, val = pm
                return PlanOutcome(
                    kind="action",
                    action=_action(
                        "type_text",
                        target_ref=f"field:{fid}",
                        input_value=str(val)[:4096],
                        safety="guarded",
                    ),
                )
            if am is not None:
                return PlanOutcome(
                    kind="action",
                    action=_action(
                        "type_text",
                        target_ref=f"field:{fid}",
                        input_value=str(am)[:4096],
                        safety="guarded",
                    ),
                )
            continue

        pm = _match_profile_field(label, profile)
        if pm:
            _, val = pm
            return PlanOutcome(
                kind="action",
                action=_action(
                    "type_text",
                    target_ref=f"field:{fid}",
                    input_value=str(val)[:4096],
                    safety="guarded",
                ),
            )
        am = _match_answer_bank(label, answer_rows)
        if am is not None:
            return PlanOutcome(
                kind="action",
                action=_action(
                    "type_text",
                    target_ref=f"field:{fid}",
                    input_value=str(am)[:4096],
                    safety="guarded",
                ),
            )

        if f.get("field_type") == "unknown":
            return PlanOutcome(
                kind="pause_llm",
                pause_reason="low_confidence",
                error_code="LLM_LOW_CONFIDENCE",
                blocking_summary=f"Unknown required field: {label[:120]}",
                llm_hint={"field": f},
            )

        if llm_decide:
            decision = llm_decide(f, observed, profile, answer_rows)
            if decision is None:
                return PlanOutcome(
                    kind="pause_llm",
                    pause_reason="low_confidence",
                    error_code="LLM_LOW_CONFIDENCE",
                    blocking_summary=f"No LLM mapping for required field: {label[:120]}",
                )
            if decision.confidence < CONFIDENCE_PAUSE_THRESHOLD:
                return PlanOutcome(
                    kind="pause_llm",
                    pause_reason="low_confidence",
                    error_code="LLM_LOW_CONFIDENCE",
                    blocking_summary=f"Low confidence for field: {label[:120]}",
                )
            return PlanOutcome(
                kind="action",
                action=_action(
                    "type_text",
                    target_ref=f"field:{fid}",
                    input_value=decision.text[:4096],
                    safety="guarded",
                    origin="llm",
                ),
            )

        return PlanOutcome(
            kind="pause_llm",
            pause_reason="low_confidence",
            error_code="LLM_LOW_CONFIDENCE",
            blocking_summary=f"No deterministic mapping for required field: {label[:120]}",
        )

    return PlanOutcome(
        kind="action",
        action=_action(
            "submit_form",
            target_ref="submit:default",
            input_value=None,
            safety="sensitive",
            postcondition={"type": "submission_success"},
        ),
    )


def _action(
    action_type: str,
    *,
    target_ref: str,
    input_value: Any,
    safety: str,
    postcondition: dict[str, Any] | None = None,
    origin: str = "deterministic",
) -> dict[str, Any]:
    return {
        "action_id": new_id("act"),
        "action_type": action_type,
        "target_ref": target_ref,
        "input_value": input_value,
        "expected_postcondition": postcondition or {},
        "safety_level": safety,
        "origin": origin,
        "planned_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
