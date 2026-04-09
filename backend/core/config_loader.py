from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib  # type: ignore[no-redef]

from backend.core.exceptions import ApiError


@dataclass
class PortalAccountEntry:
    portal_key: str
    enabled: bool
    account_label: str | None = None
    login_identifier_hint: str | None = None
    login_url: str | None = None


@dataclass
class PortalAccountsConfig:
    schema_version: int
    portals: dict[str, PortalAccountEntry] = field(default_factory=dict)


def _resolve_config_path(config_dir: Path, name: str) -> Path:
    return (config_dir if config_dir.is_absolute() else Path.cwd() / config_dir) / name


def load_portal_accounts_config(config_dir: Path) -> PortalAccountsConfig:
    path = _resolve_config_path(config_dir, "portal_accounts.local.toml")
    if not path.is_file():
        raise ApiError(
            "CONFIG_FILE_MISSING",
            f"Required config file is missing: portal_accounts.local.toml",
            http_status=500,
            details={"path_hint": "config/portal_accounts.local.toml"},
        )
    try:
        raw = path.read_bytes()
    except OSError as e:
        raise ApiError(
            "CONFIG_PARSE_ERROR",
            "Could not read portal_accounts.local.toml",
            http_status=500,
        ) from e
    try:
        data = tomllib.loads(raw.decode("utf-8"))
    except Exception as e:
        raise ApiError(
            "CONFIG_PARSE_ERROR",
            "portal_accounts.local.toml is not valid TOML",
            http_status=500,
        ) from e

    if "schema_version" not in data:
        raise ApiError(
            "CONFIG_REQUIRED_KEY_MISSING",
            "portal_accounts.local.toml must include schema_version",
            http_status=500,
        )
    if "defaults" not in data or "portals" not in data:
        raise ApiError(
            "CONFIG_REQUIRED_KEY_MISSING",
            "portal_accounts.local.toml must include defaults and portals",
            http_status=500,
        )

    portals: dict[str, PortalAccountEntry] = {}
    portals_raw = data.get("portals") or {}
    if not isinstance(portals_raw, dict):
        raise ApiError("CONFIG_INVALID_VALUE", "portals must be a table", http_status=500)

    for key, sub in portals_raw.items():
        if not isinstance(sub, dict):
            continue
        if "enabled" not in sub:
            raise ApiError(
                "CONFIG_REQUIRED_KEY_MISSING",
                f"portals.{key}.enabled is required",
                http_status=500,
            )
        hint = sub.get("email") or sub.get("username") or data["defaults"].get("email")
        hint = str(hint) if hint else None
        portals[key] = PortalAccountEntry(
            portal_key=key,
            enabled=bool(sub["enabled"]),
            account_label=sub.get("account_label"),
            login_identifier_hint=hint,
            login_url=sub.get("login_url"),
        )

    return PortalAccountsConfig(schema_version=int(data["schema_version"]), portals=portals)


def load_profile_local_bootstrap(config_dir: Path) -> dict[str, Any] | None:
    """Optional bootstrap profile from profile.local.toml; returns None if missing."""
    path = _resolve_config_path(config_dir, "profile.local.toml")
    if not path.is_file():
        return None
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8")) # path.read_text(encoding="utf-8") reads the text of the file and returns it as a string; tomllib.loads(data) loads the TOML string into a dictionary
    except Exception:
        return None
    return data


def load_runtime_local_config(config_dir: Path) -> dict[str, Any] | None:
    path = _resolve_config_path(config_dir, "runtime.local.toml")
    if not path.is_file():
        return None
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
