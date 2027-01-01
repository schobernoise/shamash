from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_SERVICE = "shamash.services.tectonics.service"

_EXPORTS = {
    "DENSIFY_DEGREES": _SERVICE,
    "FIRST_PLATE_ID": _SERVICE,
    "TEMP": _SERVICE,
    "POLAR_LIMIT": _SERVICE,
    "TectonicsService": _SERVICE,
    "densify": _SERVICE,
    "frames": _SERVICE,
    "frame_at": _SERVICE,
    "merged_continents": _SERVICE,
    "MERGE_DISTANCE_M": _SERVICE,
    "frames_folder": _SERVICE,
    "frame_times": _SERVICE,
    "reconstructed_duration": _SERVICE,
    "remove_latest_folder": _SERVICE,
    "wells_of": _SERVICE,
    "missing": _SERVICE,
    "generation_needs": _SERVICE,
    "given_motions": _SERVICE,
    "output": _SERVICE,
    "snapshot_folders": _SERVICE,
    "tectonic_folders": _SERVICE,
    "working_folder": _SERVICE,
    "changed_land": _SERVICE,
    "crust_folder": _SERVICE,
    "chosen_folder": _SERVICE,
    "plate_ids": _SERVICE,
    "plate_motions": _SERVICE,
    "motion_report": _SERVICE,
    "plate_source": _SERVICE,
    "reconstruction": _SERVICE,
    "latest_reconstruction": _SERVICE,
    "moment_output": _SERVICE,
    "moved": _SERVICE,
    "reconstructed": _SERVICE,
    "seed_layer": _SERVICE,
    "tectonics_directory": _SERVICE,
    "unwrapped": _SERVICE,
    "gpkg": None,
}


def __getattr__(name: str):
    if name not in _EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    if _EXPORTS[name] is None:
        value = importlib.import_module(f"{__name__}.{name}")
    else:
        value = getattr(importlib.import_module(_EXPORTS[name]), name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_EXPORTS))


if TYPE_CHECKING:
    from shamash.services.tectonics import gpkg
    from shamash.services.tectonics.service import (
        DENSIFY_DEGREES,
        FIRST_PLATE_ID,
        TEMP,
        POLAR_LIMIT,
        TectonicsService,
        densify,
        frames,
        frame_at,
        frames_folder,
        frame_times,
        missing,
        generation_needs,
        given_motions,
        output,
        snapshot_folders,
        tectonic_folders,
        working_folder,
        changed_land,
        chosen_folder,
        plate_ids,
        plate_motions,
        motion_report,
        plate_source,
        reconstructed_duration,
        reconstruction,
        latest_reconstruction,
        moment_output,
        moved,
        reconstructed,
        remove_latest_folder,
        seed_layer,
        tectonics_directory,
        unwrapped,
        wells_of,
    )

__all__ = sorted(_EXPORTS)
