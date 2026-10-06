"""Server settings: where to listen, who may call, and what this build is.

Read from the environment rather than a settings file — a container sets
environment variables anyway. The simulation settings (`Settings.Config`)
are not here: they belong to the engine, and the routes reach them through
`sh.settings.config`.

Nothing here may raise while being constructed. `settings` is built at
import, and `SHAMASH_API_PORT=` (docker-compose's usual spelling of "unset")
used to kill the process with a ValueError about a port before it had done
anything. Bad values warn and fall back instead.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from importlib import metadata

import shamash as sh

DISTRIBUTION = "shamash-server"

_DEV_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)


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


def _env_origins() -> list[str]:
    """SHAMASH_CORS_ORIGINS as a list, or the Vite dev server if unset."""
    raw = os.getenv("SHAMASH_CORS_ORIGINS")
    if raw is None:
        return list(_DEV_ORIGINS)
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


def _installed_version() -> str:
    """This distribution's version, or a placeholder outside an install.

    `importlib.metadata` reads the `.dist-info` written at install time, so
    an editable install reports the version it was installed at until it is
    reinstalled — fine for a value that is only displayed.
    """
    try:
        return metadata.version(DISTRIBUTION)
    except metadata.PackageNotFoundError:
        return "0.0.0"


@dataclass
class Settings:
    #: Loopback by default, not 0.0.0.0 — a deployment that wants to be
    #: reachable says so explicitly (the Dockerfile does).
    host: str = field(
        default_factory=lambda: os.getenv("SHAMASH_API_HOST", "127.0.0.1")
    )
    port: int = field(default_factory=_env_port)
    #: Browser origins allowed to call the API. Development goes through
    #: Vite's proxy and never exercises CORS — this is for a deployed
    #: frontend on another origin. Comma-separated in SHAMASH_CORS_ORIGINS.
    cors_origins: list[str] = field(default_factory=_env_origins)
    version: str = field(default_factory=_installed_version)


settings = Settings()
