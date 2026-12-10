from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_SERVICE = "shamash.services.imports.service"

_EXPORTS = {
    "GEOJSON": _SERVICE,
    "GEOPACKAGE": _SERVICE,
    "IMAGES": _SERVICE,
    "INTENTS": _SERVICE,
    "FIELDS": _SERVICE,
    "TARGET_LAYERS": _SERVICE,
    "build_question": _SERVICE,
    "default_layer": _SERVICE,
    "describe": _SERVICE,
    "layers": _SERVICE,
    "place": _SERVICE,
    "repairs": _SERVICE,
    "report": _SERVICE,
    "skeleton": _SERVICE,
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
    from shamash.services.imports.service import (
        FIELDS,
        GEOJSON,
        GEOPACKAGE,
        IMAGES,
        INTENTS,
        TARGET_LAYERS,
        build_question,
        default_layer,
        describe,
        layers,
        place,
        repairs,
        report,
        skeleton,
    )

__all__ = sorted(_EXPORTS)
