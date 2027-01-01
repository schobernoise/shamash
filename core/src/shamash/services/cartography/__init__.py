from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_SERVICE = "shamash.services.cartography.service"
_PLACEMENTS = "shamash.services.cartography.placements"
_LAYERS = "shamash.services.cartography.layers"
_RAMPS = "shamash.services.cartography.ramps"
_POINT = "shamash.services.cartography.point"

_EXPORTS = {
    "APPS": _SERVICE,
    "CAMERA": _SERVICE,
    "CLIMATE": _SERVICE,
    "CartographyService": _SERVICE,
    "ELEVATION_RANGE": _SERVICE,
    "EROSION": _SERVICE,
    "NETWORKS": _SERVICE,
    "HYDROLOGY": _SERVICE,
    "Layer": _LAYERS,
    "MANIFEST": _SERVICE,
    "WORLD_FILE": _SERVICE,
    "OBSERVER": _SERVICE,
    "PROJECTIONS": _SERVICE,
    "PLACEMENTS": _SERVICE,
    "SECTIONS": _PLACEMENTS,
    "SECTION_SOURCES": _PLACEMENTS,
    "setting_field": _PLACEMENTS,
    "BUILD_SCRIPT": _SERVICE,
    "SCRIPT_HEADER": _SERVICE,
    "TECTONICS": _SERVICE,
    "TERRAIN": _SERVICE,
    "TEXTURE": _SERVICE,
    "georeference": _SERVICE,
    "has_ocean": _SERVICE,
    "stored_ocean": _SERVICE,
    "boiled_off": _SERVICE,
    "view_of": _SERVICE,
    "VIEW": _SERVICE,
    "png_header": _SERVICE,
    "png_is_blank": _SERVICE,
    "placement": _SERVICE,
    "png_size": _SERVICE,
    "project_world": _SERVICE,
    "read_body": _SERVICE,
    "read_manifest": _SERVICE,
    "record_refresh": _SERVICE,
    "set_body_settings": _SERVICE,
    "remove_body_key": _SERVICE,
    "set_body_wells": _SERVICE,
    "painting_path": _SERVICE,
    "set_body_painter": _SERVICE,
    "set_body_view": _SERVICE,
    "unmap_bodies": _SERVICE,
    "checked_body": _SERVICE,
    "convert_single_manifest": _SERVICE,
    "manifest_path": _SERVICE,
    "mapped_bodies": _SERVICE,
    "mapped_planet": _SERVICE,
    "move_into_app_folders": _SERVICE,
    "qgis_folder": _SERVICE,
    "template_path": _SERVICE,
    "NAMED": _LAYERS,
    "PLATE_LAYERS": _LAYERS,
    "create_file": _LAYERS,
    "map_layers": _LAYERS,
    "read_features": _LAYERS,
    "RAMPS": _RAMPS,
    "values_at": _POINT,
    "draw": _RAMPS,
    "draw_built": _RAMPS,
    "outdated": _RAMPS,
    "snapped_elevation": _SERVICE,
    "surface_types": _SERVICE,
    "world_digest": _SERVICE,
    "world_file": _SERVICE,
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
    from shamash.services.cartography.service import (
        APPS,
        MANIFEST,
        WORLD_FILE,
        OBSERVER,
        PLACEMENTS,
        PROJECTIONS,
        BUILD_SCRIPT,
        SCRIPT_HEADER,
        TECTONICS,
        TERRAIN,
        TEXTURE,
        ELEVATION_RANGE,
        CAMERA,
        CLIMATE,
        EROSION,
        NETWORKS,
        HYDROLOGY,
        CartographyService,
        georeference,
        has_ocean,
        stored_ocean,
        boiled_off,
        view_of,
        VIEW,
        png_header,
        png_is_blank,
        placement,
        png_size,
        project_world,
        checked_body,
        convert_single_manifest,
        manifest_path,
        mapped_bodies,
        mapped_planet,
        move_into_app_folders,
        qgis_folder,
        template_path,
        read_body,
        read_manifest,
        record_refresh,
        set_body_settings,
        remove_body_key,
        set_body_wells,
        set_body_painter,
        set_body_view,
        painting_path,
        unmap_bodies,
        snapped_elevation,
        surface_types,
        world_digest,
        world_file,
    )
    from shamash.services.cartography.layers import (
        NAMED,
        PLATE_LAYERS,
        Layer,
        create_file,
        map_layers,
        read_features,
    )
    from shamash.services.cartography.placements import (
        SECTION_SOURCES,
        SECTIONS,
        setting_field,
    )

__all__ = sorted(_EXPORTS)
