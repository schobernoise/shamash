from pathlib import Path

import shamash as sh

EDIT_ERRORS = (sh.core.exceptions.AppError, ValueError, OSError)
SEED_WORLD_NOTICE = (
    "This project uses the built-in seed world, which lives inside shamash and "
    "can't be edited. Start a new world (sample Earth gives you an editable "
    "copy of it) to get a world file of your own."
)


def notice(project) -> str:
    if project.world is None:
        return SEED_WORLD_NOTICE
    if project.world_error:
        return "The world file does not load, fix it with edit world file: {}".format(project.world_error)
    return ""


def save(world_path: Path, change) -> None:
    with sh.god.scope():
        sh.services.Worldloader().load(world_path)
        change(sh.services.EditService())
        world_file = sh.services.WorldFile(world_path)
        world_file.sync(sh.god.world)
        world_file.save()


def preview(world_path: Path, change, read):
    with sh.god.scope():
        sh.services.Worldloader().load(world_path)
        change(sh.services.EditService())
        return read()


def apply_typed(changes: dict):
    def change(service) -> None:
        for entity_id, values in changes.items():
            if values:
                service.set_fields(entity_id, values)

    return change


def computed_values(entity) -> list:
    loader = sh.services.Worldloader()
    rows = []
    for name, value, error in entity.iter_computed_properties():
        if error is None:
            dumped = loader._dump_value(entity, value, sh.utils.property_units(type(entity), name))
            rows.append((name, shown(dumped), computed_gauge(entity, name, dumped)))
    return rows


def system() -> dict | None:
    stars = list(sh.god.summons_all_of_type(sh.models.Star))
    if not stars:
        return None
    star, au, earth = stars[0], sh.utils.units.LengthUnit.ASOL, sh.utils.units.LengthUnit.REARTH
    planets = []
    for planet_id in star.planets:
        planet = sh.god.summons(planet_id)
        distance = sh.god.summons(planet.parent_orbit).semi_major_axis
        companions = [planet.parent_orbit, *planet.moons]
        planets.append((planet_id, sh.utils.units.from_si(distance, au), sh.utils.units.from_si(planet.radius, earth), companions))
    zone = tuple(sh.utils.units.from_si(d, au) for d in star.habitable_zone)
    notes = [note for note in (water_note(sh.god.summons(p)) for p in star.planets) if note]
    return {"star": star._id, "zone": zone, "planets": planets, "notes": notes}


def water_note(planet) -> str | None:
    distance = sh.god.summons(planet.parent_orbit).semi_major_axis
    inner, outer = sh.god.summons(planet.parent_star).habitable_zone
    if not inner <= distance <= outer:
        return None
    try:
        temperatures = planet.surface_temperature
    except sh.core.exceptions.AppError:
        return None
    freezing, boiling, _ = sh.utils.property_band(type(planet), "surface_temperature")
    shown = " to ".join("{:.0f} K".format(t) for t in sorted(set(round(t) for t in temperatures)))
    if max(temperatures) < freezing:
        return "{}: {}, below freezing although inside the habitable zone: lower greenhouse_effect or albedo_bond warms it".format(planet._id, shown)
    if min(temperatures) > boiling:
        return "{}: {}, above boiling although inside the habitable zone: raise greenhouse_effect or albedo_bond cools it".format(planet._id, shown)
    return None


def computed_gauge(entity, name: str, dumped) -> tuple | None:
    found = sh.utils.property_span(type(entity), name, entity)
    if found is None:
        return None
    low, high, scale, plausible = found
    band = sh.utils.property_band(type(entity), name)
    number = dumped["value"] if isinstance(dumped, dict) else dumped
    unit = sh.utils.units.unit_from_symbol(dumped["unit"]) if isinstance(dumped, dict) else None

    def displayed(si: float) -> float:
        return sh.utils.units.from_si(si, unit) if unit else si

    values = tuple(number) if isinstance(number, list) else (number,)
    band = (displayed(band[0]), displayed(band[1]), band[2]) if band else None
    return values, displayed(low), displayed(high), scale, plausible, band


def shown(dumped) -> str:
    if isinstance(dumped, dict) and "value" in dumped and "unit" in dumped:
        return "{} {}".format(shown(dumped["value"]), dumped["unit"])
    if isinstance(dumped, float):
        return "{:.6g}".format(dumped)
    if isinstance(dumped, list):
        return " / ".join(shown(item) for item in dumped)
    if isinstance(dumped, dict):
        return ", ".join("{}={}".format(key, shown(value)) for key, value in dumped.items())
    return "" if dumped is None else str(dumped)


def entities(world_path: Path) -> list:
    with sh.god.scope():
        sh.services.Worldloader().load(world_path)
        return [(entity._id, type(entity).__name__) for entity in sh.god.world.values()]
