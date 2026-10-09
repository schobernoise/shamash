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
    raw = os.getenv("SHAMASH_CORS_ORIGINS")
    if raw is None:
        return list(_DEV_ORIGINS)
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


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
    cors_origins: list[str] = field(default_factory=_env_origins)
    version: str = field(default_factory=_installed_version)


settings = Settings()
