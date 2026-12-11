from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_EXPORTS = {
    "app": ("shamash_server.app", None),
    "errors": ("shamash_server.errors", None),
    "jobs": ("shamash_server.jobs", None),
    "payload": ("shamash_server.payload", None),
    "previews": ("shamash_server.previews", None),
    "projects": ("shamash_server.projects", None),
    "routes": ("shamash_server.routes", None),
    "schemas": ("shamash_server.schemas", None),
    "storage": ("shamash_server.storage", None),
    "templates": ("shamash_server.templates", None),
    "video": ("shamash_server.video", None),
    "config": ("shamash_server.config", None),
    "settings": ("shamash_server.config", "settings"),
    "create_app": ("shamash_server.app", "create_app"),
    "serve": ("shamash_server.app", "serve"),
    "error_body": ("shamash_server.errors", "error_body"),
    "error_response": ("shamash_server.errors", "error_response"),
    "http_status_for": ("shamash_server.errors", "http_status_for"),
}


def __getattr__(name: str):
    if name not in _EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module_path, attribute = _EXPORTS[name]
    module = importlib.import_module(module_path)
    value = module if attribute is None else getattr(module, attribute)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_EXPORTS))


if TYPE_CHECKING:
    from shamash_server import (
        app,
        config,
        errors,
        jobs,
        payload,
        previews,
        projects,
        routes,
        schemas,
        storage,
        templates,
        video,
    )
    from shamash_server.config import settings
    from shamash_server.app import create_app, serve
    from shamash_server.errors import error_body, error_response, http_status_for

__all__ = [
    "app",
    "config",
    "create_app",
    "errors",
    "jobs",
    "payload",
    "projects",
    "routes",
    "schemas",
    "serve",
    "settings",
    "storage",
    "video",
    "error_body",
    "error_response",
    "http_status_for",
]
