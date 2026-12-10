from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_SERVICE = "shamash.services.texture.service"

_EXPORTS = {
    "TextureService": _SERVICE,
    "texture_directory": _SERVICE,
    "imported_from": _SERVICE,
    "missing": _SERVICE,
    "output": _SERVICE,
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
    from shamash.services.texture.service import (
        TextureService,
        texture_directory,
        imported_from,
        missing,
        output,
    )

__all__ = sorted(_EXPORTS)
