from __future__ import annotations

import os
from dataclasses import dataclass, field
from importlib import metadata

import shamash as sh

DISTRIBUTION = "shamash-server"


def _env_port(default: int = 8000) -> int:
    raw = os.getenv("SHAMASH_API_PORT")
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        sh.logger.warning(
            "SHAMASH_API_PORT=%r is not a number; using %d.", raw, default
        )
        return default


def _installed_version() -> str:
    try:
        return metadata.version(DISTRIBUTION)
    except metadata.PackageNotFoundError:
        return "0.0.0"


@dataclass
class Settings:
    host: str = field(
        default_factory=lambda: os.getenv("SHAMASH_API_HOST", "127.0.0.1")
    )
    port: int = field(default_factory=_env_port)
    web_root: str | None = field(default_factory=lambda: os.getenv("SHAMASH_WEB_ROOT"))
    project_root: str | None = field(
        default_factory=lambda: os.getenv("SHAMASH_PROJECT_ROOT") or None
    )
    project: str | None = field(
        default_factory=lambda: os.getenv("SHAMASH_PROJECT") or None
    )
    executable: str | None = field(
        default_factory=lambda: os.getenv("SHAMASH_EXECUTABLE") or None
    )
    database_url: str | None = field(
        default_factory=lambda: os.getenv("SHAMASH_DATABASE_URL") or None
    )
    version: str = field(default_factory=_installed_version)


settings = Settings()
