"""shamash-server: the shamash-core engine over HTTP.

    import shamash as sh            # the engine
    import shamash_server as srv    # this package

    status, body = srv.error_response(exc)

The API is stateless — a world arrives, is computed, and is rendered back.
Nothing is stored, so there is no session, no database and no identity here;
the only per-request state is the `god.scope()` the handler opens around the
load *and* the dump (both phases reach the registry — see `models/god.py`).

Resolution is lazy (PEP 562 `__getattr__`), the same convention as
shamash-core's `shamash/__init__.py`. Add new exports to both `_EXPORTS` and the TYPE_CHECKING block.
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

# name -> (module path, attribute); a None attribute means the module itself.
_EXPORTS = {
    "app": ("shamash_server.app", None),
    "errors": ("shamash_server.errors", None),
    "payload": ("shamash_server.payload", None),
    "routes": ("shamash_server.routes", None),
    "schemas": ("shamash_server.schemas", None),
    "config": ("shamash_server.config", None),
    "settings": ("shamash_server.config", "settings"),
    "create_app": ("shamash_server.app", "create_app"),
    "serve": ("shamash_server.app", "serve"),
    "error_body": ("shamash_server.errors", "error_body"),
    "error_response": ("shamash_server.errors", "error_response"),
    "http_status_for": ("shamash_server.errors", "http_status_for"),
}


def __getattr__(name: str):
    """Import an API submodule or symbol on first access."""
    if name not in _EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module_path, attribute = _EXPORTS[name]
    module = importlib.import_module(module_path)
    value = module if attribute is None else getattr(module, attribute)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_EXPORTS))


if TYPE_CHECKING:  # type checkers can't see __getattr__ exports
    from shamash_server import app, config, errors, payload, routes, schemas
    from shamash_server.config import settings
    from shamash_server.app import create_app, serve
    from shamash_server.errors import error_body, error_response, http_status_for

__all__ = [
    "app",
    "config",
    "create_app",
    "errors",
    "payload",
    "routes",
    "schemas",
    "serve",
    "settings",
    "error_body",
    "error_response",
    "http_status_for",
]
