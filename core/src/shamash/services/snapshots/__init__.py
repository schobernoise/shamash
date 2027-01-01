from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_SERVICE = "shamash.services.snapshots.service"

_EXPORTS = {
    "STEPS": _SERVICE,
    "start_again": _SERVICE,
    "start_years": _SERVICE,
    "remove": _SERVICE,
    "refresh_marks": _SERVICE,
    "present_mark": _SERVICE,
    "phase_at": _SERVICE,
    "moment_into": _SERVICE,
    "marks_directory": _SERVICE,
    "marks_after": _SERVICE,
    "marks": _SERVICE,
    "mark_present": _SERVICE,
    "make": _SERVICE,
    "discard": _SERVICE,
    "MARKS": _SERVICE,
    "built": _SERVICE,
    "chosen": _SERVICE,
    "chosen_snapshot": _SERVICE,
    "current": _SERVICE,
    "age_years": _SERVICE,
    "end_of": _SERVICE,
    "folder": _SERVICE,
    "href": _SERVICE,
    "ids": _SERVICE,
    "is_snapshot_id": _SERVICE,
    "latest": _SERVICE,
    "newest_of_star": _SERVICE,
    "relink": _SERVICE,
    "remove_latest": _SERVICE,
    "set_age": _SERVICE,
    "settle": _SERVICE,
    "snapshot_id": _SERVICE,
    "star_of": _SERVICE,
    "start_of": _SERVICE,
    "years_of": _SERVICE,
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
    from shamash.services.snapshots.service import (
        STEPS,
        start_again,
        start_years,
        remove,
        refresh_marks,
        present_mark,
        phase_at,
        moment_into,
        marks_directory,
        marks_after,
        marks,
        mark_present,
        make,
        discard,
        MARKS,
        built,
        chosen,
        chosen_snapshot,
        current,
        age_years,
        end_of,
        folder,
        href,
        ids,
        is_snapshot_id,
        latest,
        newest_of_star,
        relink,
        remove_latest,
        set_age,
        settle,
        snapshot_id,
        star_of,
        start_of,
        years_of,
    )

__all__ = sorted(_EXPORTS)
