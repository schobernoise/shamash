from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_SERVICE = "shamash.services.previews.service"

_EXPORTS = {
    "FOLDER": _SERVICE,
    "moment_of": _SERVICE,
    "moment_id": _SERVICE,
    "clear_cache": _SERVICE,
    "cache_size": _SERVICE,
    "moment": _SERVICE,
    "CACHE": _SERVICE,
    "DEGREE_STEPS": _SERVICE,
    "resolution": _SERVICE,
    "STEPS": _SERVICE,
    "NEEDS": _SERVICE,
    "PREVIEW_WIDTH": _SERVICE,
    "chain": _SERVICE,
    "folder": _SERVICE,
    "preview": _SERVICE,
    "render": _SERVICE,
    "rendered": _SERVICE,
    "render_moments": _SERVICE,
    "previewed": _SERVICE,
}


def __getattr__(name: str):
    if name not in _EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(importlib.import_module(_EXPORTS[name]), name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_EXPORTS))


if TYPE_CHECKING:
    from shamash.services.previews.service import (
        FOLDER,
        moment_of,
        moment_id,
        clear_cache,
        cache_size,
        moment,
        CACHE,
        DEGREE_STEPS,
        resolution,
        STEPS,
        NEEDS,
        PREVIEW_WIDTH,
        chain,
        folder,
        preview,
        previewed,
        render,
        render_moments,
        rendered,
    )

__all__ = sorted(_EXPORTS)
