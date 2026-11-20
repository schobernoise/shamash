import math
from pathlib import Path

import shamash as sh
from naturedynamics.astrophysics import planetary

from shamash_gui import info

PAD_SAMPLES = 24
PAD_RADII = {"Planet": (0.5, 1, 2, 4, 10), "Moon": (0.25, 0.5, 1, 1.5)}
EDIT_ERRORS = (sh.core.exceptions.AppError, ValueError, OSError)


def notice(project) -> str:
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
            gauge = computed_gauge(entity, name, dumped)
            unit = dumped.get("unit") if isinstance(dumped, dict) else None
            carried = info.of_computed(
                type(entity), entity._id, name, unit, gauge[1:5] if gauge else None, gauge[5] if gauge else None
            )
            rows.append((name, shown(dumped), brief(gauge, unit), gauge, carried))
    return rows


def system(selected=None) -> dict | None:
    stars = list(sh.god.summons_all_of_type(sh.models.Star))
    if not stars:
        return None
    star, au, earth = star_of(selected) or stars[0], sh.utils.units.LengthUnit.ASOL, sh.utils.units.LengthUnit.REARTH
    planets = []
    for planet_id in star.planets:
        planet = sh.god.summons(planet_id)
        distance = sh.god.summons(planet.parent_orbit).semi_major_axis
        companions = [planet.parent_orbit, *planet.moons]
        planets.append((planet_id, sh.utils.units.from_si(distance, au), sh.utils.units.from_si(planet.radius, earth), companions))
    zone = tuple(sh.utils.units.from_si(d, au) for d in star.habitable_zone)
    notes = [note for note in (water_note(sh.god.summons(p)) for p in star.planets) if note]
    return {"star": star._id, "zone": zone, "planets": planets, "notes": notes}


def strips(selected: str | None) -> dict:
    entity = sh.god.world.get(selected)
    planet = planet_of(entity)
    return {
        "system": system(entity),
        "moons": moon_system(planet) if planet else None,
        "sky": sky(planet) if planet else None,
        "cycles": cycles(planet, entity) if planet else None,
        "view": view_of(entity),
        "selected": selected,
    }


def star_of(entity):
    if isinstance(entity, sh.models.Star):
        return entity
    orbited = sh.god.world.get(getattr(entity, "parent_celestial_object", None))
    if isinstance(orbited, sh.models.Star):
        return orbited
    planet = planet_of(entity)
    return sh.god.world.get(planet.parent_star) if planet else None


def planet_of(entity):
    if entity is None:
        return None
    if isinstance(entity, sh.models.Planet):
        return entity
    for name in ("parent_planet", "parent_celestial_object", "parent_moon_or_planet"):
        parent = sh.god.world.get(getattr(entity, name, None))
        if isinstance(parent, sh.models.Planet):
            return parent
    return None


def view_of(entity) -> str:
    if isinstance(entity, sh.models.Moon):
        return "moons"
    if isinstance(entity, sh.models.Orbit) and isinstance(sh.god.world.get(entity.parent_celestial_object), sh.models.Planet):
        return "moons"
    if isinstance(entity, (sh.models.Atmosphere, sh.models.Biosphere)) and planet_of(entity):
        return "sky"
    return "system"


def period_text(seconds: float) -> str:
    units = sh.utils.units.TimeUnit
    unit = units.H if seconds < 2 * 86400 else units.DAY if seconds < 2 * 3.15576e7 else units.YEAR
    return "{:.3g} {}".format(sh.utils.units.from_si(seconds, unit), unit.value)


def cycles(planet, selected) -> dict | None:
    moons = [sh.god.summons(moon_id) for moon_id in planet.moons]
    channels = []
    try:
        channels.append(("day", abs(planet.rotation_period)))
        channels.append(("year", sh.god.summons(planet.parent_orbit).orbital_period))
        for moon in moons:
            channels.append(("{} month".format(moon._id), sh.god.summons(moon.parent_orbit).orbital_period))
            channels.append(("{} tide".format(moon._id), abs(moon.main_planet_tidal_period)))
    except EDIT_ERRORS:
        if len(channels) < 2:
            return None
    chosen = next((moon for moon in moons if getattr(selected, "_id", None) in (moon._id, moon.parent_orbit)), None)
    window = "{} month".format(chosen._id) if chosen is not None else "year"
    seconds = dict(channels).get(window, channels[1][1])
    return {
        "window": window,
        "channels": [(label, period, period_text(period), seconds / period) for label, period in channels],
    }


def pad_marks(cls, mass_unit: str, density_unit: str, mass_span: tuple, density_span: tuple) -> dict:
    units = sh.utils.units
    to_mass, to_density = units.unit_from_symbol(mass_unit), units.unit_from_symbol(density_unit)
    _, radius_unit = sh.utils.property_units(cls, "radius")
    references = [
        (name, units.from_si(mass, to_mass), units.from_si(density, to_density))
        for name, mass, density in sh.utils.reference_bodies(cls.__name__)
    ]
    low, high = mass_span[0], mass_span[1]
    masses = [low * (high / low) ** (step / PAD_SAMPLES) for step in range(PAD_SAMPLES + 1)]
    lines = []
    for radius in PAD_RADII[cls.__name__]:
        metres = units.to_si(radius, radius_unit)
        points = [
            (mass, units.from_si(planetary.density_from_mass_radius(units.to_si(mass, to_mass), metres), to_density))
            for mass in masses
        ]
        lines.append(("{:g} {}".format(radius, radius_unit.value), points))
    return {"references": references, "lines": lines}


def moon_system(planet) -> dict | None:
    moons = [sh.god.summons(moon_id) for moon_id in planet.moons]
    if not moons:
        return None
    try:
        rows = []
        for moon in moons:
            orbit = sh.god.summons(moon.parent_orbit)
            distances = (orbit.perihelion_distance, orbit.semi_major_axis, orbit.aphelion_distance)
            rows.append((moon._id, moon.parent_orbit, *(d / planet.radius for d in distances), moon.stable))
        inner = max(moon.inner_moon_zone for moon in moons) / planet.radius
        outer = moons[0].outer_moon_zone / planet.radius
    except sh.core.exceptions.AppError:
        return None
    return {"planet": planet._id, "moons": rows, "inner": inner, "outer": outer}


def sky(planet) -> dict | None:
    star = sh.god.summons(planet.parent_star)
    atmosphere = sh.god.summons_companion(planet._id, sh.models.Atmosphere)
    try:
        star_size = sum(star.apparent_size(planet._id)) / 2
        moons = [(moon._id, math.degrees(moon.apparent_size()), star.star_color[1]) for moon in map(sh.god.summons, planet.moons)]
        colour = atmosphere.sky_color[1] if atmosphere else None
    except sh.core.exceptions.AppError:
        return None
    return {"planet": planet._id, "star": (star._id, math.degrees(star_size), star.star_color[1]), "moons": moons, "sky": colour}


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


def brief(gauge: tuple | None, unit: str | None) -> str | None:
    if gauge is None:
        return None
    return "{}{}".format(" / ".join(info.figure(value) for value in gauge[0]), " " + unit if unit else "")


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
