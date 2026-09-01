"""The HTTP layer: the `-w` flag over the wire.

    import shamash as sh

    status, body = sh.api.error_response(exc)

The API is stateless — a world arrives, is computed, and is rendered back.
Nothing is stored, so there is no session, no database and no identity here;
the only per-request state is the `god.scope()` the handler opens around the
load *and* the dump (both phases reach the registry — see `models/god.py`).

Resolution is lazy (PEP 562 `__getattr__`) — see `shamash/__init__.py`
for why. Add new exports to both `_EXPORTS` and the TYPE_CHECKING block.
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

# name -> (module path, attribute); a None attribute means the module itself.
_EXPORTS = {
    "app": ("shamash.api.app", None),
    "errors": ("shamash.api.errors", None),
    "payload": ("shamash.api.payload", None),
    "routes": ("shamash.api.routes", None),
    "schemas": ("shamash.api.schemas", None),
    "create_app": ("shamash.api.app", "create_app"),
    "serve": ("shamash.api.app", "serve"),
    "error_body": ("shamash.api.errors", "error_body"),
    "error_response": ("shamash.api.errors", "error_response"),
    "http_status_for": ("shamash.api.errors", "http_status_for"),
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
    from shamash.api import app, errors, payload, routes, schemas
    from shamash.api.app import create_app, serve
    from shamash.api.errors import error_body, error_response, http_status_for

__all__ = [
    "app",
    "create_app",
    "errors",
    "payload",
    "routes",
    "schemas",
    "serve",
    "error_body",
    "error_response",
    "http_status_for",
]
