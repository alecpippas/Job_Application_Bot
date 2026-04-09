from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.core.config_loader import load_profile_local_bootstrap
from backend.core.ids import new_id
from backend.core.settings import get_settings
from backend.db.models import JobPreferences, Profile


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def ensure_bootstrap_data(db: Session) -> None:
    """Create canonical profile + preferences if missing (optional profile.local.toml seed)."""
    existing = db.execute(select(Profile)).scalars().first()
    if existing:
        return

    settings = get_settings()
    data = load_profile_local_bootstrap(settings.config_dir)

    if data and "identity" in data and "contact" in data and "eligibility" in data:
        ident = data["identity"]
        contact = data["contact"]
        elig = data["eligibility"]
        full_name = f"{ident.get('first_name', '')} {ident.get('last_name', '')}".strip() or "User"
        pid = new_id("profile")
        p = Profile(
            id=pid,
            full_name=full_name[:512],
            email=str(contact.get("email", "user@local.dev"))[:512],
            phone=str(contact.get("phone", ""))[:64],
            location_city=str(contact.get("city", ""))[:256],
            location_region=str(contact.get("region", ""))[:256],
            location_country=str(contact.get("country", ""))[:128],
            linkedin_url=str(contact.get("linkedin_url", ""))[:1024],
            portfolio_url=str(contact.get("portfolio_url", ""))[:1024],
            work_authorization=str(elig.get("work_authorization", "other"))[:128],
            requires_sponsorship=bool(elig.get("requires_sponsorship", False)),
            created_at=_utcnow(),
            updated_at=_utcnow(),
        )
        db.add(p)
        db.flush()
        pref = JobPreferences(
            id=new_id("pref"),
            profile_id=pid,
            preferred_titles_json=[],
            preferred_locations_json=[],
            remote_preference="any",
            employment_types_json=[],
            salary_min=None,
            salary_currency="USD",
            exclude_keywords_json=[],
            include_keywords_json=[],
            created_at=_utcnow(),
            updated_at=_utcnow(),
        )
        db.add(pref)
        db.flush()
        return

    pid = new_id("profile")
    p = Profile(
        id=pid,
        full_name="Local User",
        email="user@local.dev",
        phone="",
        location_city="",
        location_region="",
        location_country="",
        linkedin_url="",
        portfolio_url="",
        work_authorization="other",
        requires_sponsorship=False,
        created_at=_utcnow(),
        updated_at=_utcnow(),
    )
    db.add(p)
    db.flush()
    pref = JobPreferences(
        id=new_id("pref"),
        profile_id=pid,
        preferred_titles_json=[],
        preferred_locations_json=[],
        remote_preference="any",
        employment_types_json=[],
        salary_min=None,
        salary_currency="USD",
        exclude_keywords_json=[],
        include_keywords_json=[],
        created_at=_utcnow(),
        updated_at=_utcnow(),
    )
    db.add(pref)
    db.flush()
