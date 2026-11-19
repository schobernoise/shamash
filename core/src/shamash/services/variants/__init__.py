from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_SERVICE = "shamash.services.variants.service"

_EXPORTS = {
    "RECORD": _SERVICE,
    "STEPS": _SERVICE,
    "UPSTREAM": _SERVICE,
    "branch": _SERVICE,
    "choose": _SERVICE,
    "chosen": _SERVICE,
    "folder": _SERVICE,
    "href": _SERVICE,
    "made_from": _SERVICE,
    "mismatches": _SERVICE,
    "move_into_variants": _SERVICE,
    "numbers": _SERVICE,
    "record": _SERVICE,
    "relink": _SERVICE,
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
    from shamash.services.variants.service import (
        RECORD,
        STEPS,
        UPSTREAM,
        branch,
        choose,
        chosen,
        folder,
        href,
        made_from,
        mismatches,
        move_into_variants,
        numbers,
        record,
        relink,
    )

__all__ = sorted(_EXPORTS)
