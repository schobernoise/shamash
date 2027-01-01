from __future__ import annotations

import json
import math
from pathlib import Path

import orogen.climate
import orogen.grid
from naturedynamics import constants as nd_constants
from naturedynamics.astrophysics import planetary
from naturedynamics.thermodynamics import laws

import shamash as sh

STEPS = 96
LATITUDES = [float(lat) for lat in range(-90, 91)]
# From about 54 deg of axial tilt the poles get more sunlight over a year than the
# equator: Williams & Kasting 1997, https://doi.org/10.1006/icar.1997.5759
POLES_SUNNIER_FROM_TILT = 54.0


def climate_directory(directory: Path, body_id: str) -> Path:
    return sh.services.snapshots.folder(directory, body_id, "climate")


def missing(directory: Path, body_id: str, entry: dict) -> str | None:
    if not sh.services.terrain.current_dem(directory, body_id, entry).is_file():
        return "no DEM: run `shamash map terrain` first"
    if sh.god.summons_companion(
        body_id, sh.models.Atmosphere
    ) is None or not sh.utils.provides(type(sh.god.summons(body_id)), "greenhouse_effect"):
        return "no atmosphere with a greenhouse effect, so no climate"
    return None


def output(directory: Path, body_id: str) -> Path:
    return climate_directory(directory, body_id) / "koppen.asc"


def climate_missing(directory: Path, body_id: str, entry: dict) -> str | None:
    if not sh.services.terrain.current_dem(directory, body_id, entry).is_file() or not output(
        directory, body_id
    ).is_file():
        return "no DEM or no climate: run `shamash map terrain` and `shamash map climate` first"
    return None


class ClimateService:

    def build(self, directory: Path) -> list:
        manifest = sh.services.cartography.read_manifest(directory)
        built = []
        for body_id, entry in manifest["bodies"].items():
            reason = missing(directory, body_id, entry)
            if reason:
                sh.logger.info("%s: %s", body_id, reason)
                continue
            dem = sh.services.terrain.current_dem(directory, body_id, entry)
            self._build_body(directory, body_id, entry, dem)
            built.append(body_id)
        if not built:
            sh.logger.warning(
                "%s: no body has both a DEM and an atmosphere; run `shamash map "
                "terrain` first",
                directory,
            )
        return built

    def _build_body(self, directory, body_id, entry, dem) -> None:
        settings = sh.services.cartography.placement(
            entry, "climate", sh.services.cartography.CLIMATE
        )
        elevation = json.loads(dem.with_name("dem.json").read_text())["elevation"]
        planet = planet_parameters(
            body_id, sh.services.cartography.has_ocean(body_id, entry)
        )
        boiled = sh.services.cartography.boiled_off(body_id)
        if boiled and sh.services.cartography.stored_ocean(body_id, entry):
            sh.logger.info(
                "%s: the oceans have boiled off: %s, so there is no sea and no rain",
                body_id,
                boiled_reason(boiled),
            )
        days = sh.god.summons(body_id).days_per_year
        locked = "subsolar" in planet
        if locked:
            sh.logger.info(
                "%s: always shows its star the same face; the climate has a day side "
                "and a night side",
                body_id,
            )
        elif days <= 1:
            sh.logger.warning(
                "%s: a day lasts as long as the year or longer (%.3g days a year); "
                "the climate is computed as if every place had day and night",
                body_id,
                days,
            )
        out = climate_directory(directory, body_id)
        out.mkdir(parents=True, exist_ok=True)
        (out / "planet.json").write_text(json.dumps(planet) + "\n", encoding="utf-8")
        sh.logger.info("%s: building the climate from %s", body_id, dem)
        summary = orogen.climate.build(
            orogen.grid.read_png16(dem, *elevation),
            planet,
            orogen.grid.Grid(float(settings["resolution"])),
            out,
            sh.services.CartographyService().crs(body_id, "geographic"),
            settings,
            sh.utils.reporter("orbits"),
        )
        sh.services.climate.write_maps(out)
        modelled = sum(sh.god.summons(body_id).surface_temperature) / 2 - 273.15
        sh.logger.info(
            "%s: global mean %.1f C (the body's own surface temperature: %.1f C), "
            "%.0f mm a year, %s%d orbits%s",
            body_id,
            summary["global_mean_temperature_c"],
            modelled,
            summary["global_mean_precipitation_mm"],
            (
                ""
                if locked
                else "{} Hadley-to-pole cells of {:.0f} deg, ".format(
                    summary["cells_per_hemisphere"], summary["hadley_width"]
                )
            ),
            summary["orbits"],
            "" if summary["converged"] else ", NOT settled",
        )
        if locked:
            return
        if summary["annual_gradient"] <= 0:
            sh.logger.warning(
                "%s: the poles are as warm as the tropics over a year (gradient "
                "%.3f, %s), so its Hadley cells reach the poles",
                body_id,
                summary["annual_gradient"],
                (
                    "a high axial tilt"
                    if planet["obliquity_deg"] >= POLES_SUNNIER_FROM_TILT
                    else "a thick atmosphere carries the heat to the poles"
                ),
            )
        elif summary.get("nearly_uniform"):
            sh.logger.warning(
                "%s: the tropics are only %.3g K warmer than the poles over a year, "
                "too little for separate Hadley cells, so one cell reaches "
                "each pole",
                body_id,
                summary["equator_pole_contrast_k"],
            )


def boiled_reason(boiled: dict) -> str:
    if boiled["critical"]:
        return (
            "the surface averages {:.0f} C, above water's critical point "
            "({:.0f} C)".format(boiled["surface_c"], boiled["critical_c"])
        )
    return (
        "the surface averages {:.0f} C and water boils at {:.0f} C under "
        "{:.3g} bar".format(
            boiled["surface_c"], boiled["boiling_c"], boiled["pressure_bar"]
        )
    )


def planet_parameters(body_id: str, ocean: bool) -> dict:
    body = sh.god.summons(body_id)
    orbit = sh.god.summons(body.parent_orbit)
    atmosphere = sh.god.summons_companion(body_id, sh.models.Atmosphere)
    tilt = body.axial_tilt
    if tilt is None:
        sh.logger.warning(
            "%s has no axial_tilt; its climate is computed without seasons "
            "(add axial_tilt to its Planet in the world file)",
            body_id,
        )
        tilt = 0.0
    year = sh.services.lenses.seasons(body_id)
    table, longitudes = year["insolation"], year["solar_longitude"]
    molar_mass = atmosphere.atm_molar_mass
    gamma = nd_constants.ADIABATIC_INDEX_DIATOMIC
    return {
        "latitudes": LATITUDES,
        "insolation": table,
        "solar_longitude": longitudes,
        "emissivity": body.greenhouse_effect,
        "albedo": body.albedo_bond,
        "pressure": atmosphere.atmospheric_pressure,
        "molar_mass": molar_mass,
        "heat_capacity": gamma / (gamma - 1) * laws.specific_gas_constant(molar_mass),
        "gravity": planetary.planetary_surface_gravity(body.mass, body.radius),
        "radius": body.radius,
        "rotation_rate": 2 * math.pi / body.rotation_period,
        "year": orbit.orbital_period,
        "ocean": bool(ocean),
        "obliquity_deg": math.degrees(tilt),
        **({"subsolar": subsolar_points(body_id)} if body.always_faces_star() else {}),
    }


def subsolar_points(body_id: str) -> list:
    body = sh.god.summons(body_id)
    tilt = body.axial_tilt or 0.0
    light = sh.services.lenses.sunlight(body_id)
    points = []
    for step, (flux, solar, declination) in enumerate(light):
        ascension = math.atan2(math.cos(tilt) * math.sin(solar), math.cos(solar))
        longitude = math.degrees(body.subsolar_longitude + ascension)
        turned = longitude - 360 * step / len(light)
        points.append([math.degrees(declination), (turned + 180) % 360 - 180, flux])
    return points
