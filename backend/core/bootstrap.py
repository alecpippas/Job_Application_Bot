"""
This file is used to bootstrap the database with a default profile and job preferences.

Branches/Seed Paths:
1. If a Profile already exists, do nothing.
2. If the profile.local.toml file exists, create a new profile and job preferences using the data from the config file.
3. If the profile.local.toml file does not exist, create a new profile and job preferences with default values using the default values from this 

Why bootstrap.py is important:
It established a minimum working DB state so the API control plane (and the rest of the app) can run.
Many API endpoints (e.g. GET /api/profiles) require a canonical profile to exist in the DB in order to work.
"""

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
    existing = db.execute(select(Profile)).scalars().first() # db.execute(select(Profile)) returns a Result object, .scalars() returns a list of Profile objects (each a row from the database), .first() returns the first Profile object (first row from the database table "profiles")
    if existing:
        return # if a profile already exists, do nothing

    settings = get_settings() # get the settings from the config file
    data = load_profile_local_bootstrap(settings.config_dir) # load the profile from the config file

    # --------------------------------
    # Branch 2: TOML SEED PATH
    # --------------------------------
    if data and "identity" in data and "contact" in data and "eligibility" in data: # if the data is not None and the identity, contact, and eligibility keys are in the data dictionary
        ident = data["identity"] # get the identity from the data dictionary
        contact = data["contact"] # get the contact from the data dictionary
        elig = data["eligibility"] # get the eligibility from the data dictionary
        full_name = f"{ident.get('first_name', '')} {ident.get('last_name', '')}".strip() or "User" # get the full name from the identity dictionary
        pid = new_id("profile") # generate a new profile id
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
        return # do not proceed with creating a new profile and job preferences

    # --------------------------------
    # Branch 3: DEFAULT SEED PATH
    # --------------------------------
    # only reached if the data is None or the identity, contact, or eligibility keys are not in the data dictionary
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
