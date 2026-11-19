from __future__ import annotations

import json
import math
from pathlib import Path

import orogen.climate
import orogen.grid
from naturedynamics import constants as nd_constants
from naturedynamics.astrophysics import insolation, orbital, planetary
from naturedynamics.thermodynamics import laws

import shamash as sh

STEPS = 96
LATITUDES = [float(lat) for lat in range(-90, 91)]


def climate_directory(directory: Path, body_id: str) -> Path:
    return sh.services.variants.folder(directory, body_id, "climate")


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
        sh.services.variants.record(directory, built, "climate")
        return built

    def _build_body(self, directory, body_id, entry, dem) -> None:
        settings = sh.services.cartography.placement(
            entry, "climate", sh.services.cartography.CLIMATE
        )
        elevation = json.loads(dem.with_name("dem.json").read_text())["elevation"]
        planet = planet_parameters(
            body_id, sh.services.cartography.has_ocean(body_id, entry)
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
        )
        sh.services.climate.write_maps(out)
        modelled = sum(sh.god.summons(body_id).surface_temperature) / 2 - 273.15
        sh.logger.info(
            "%s: global mean %.1f C (the body's own surface temperature: %.1f C), "
            "%.0f mm a year, %d Hadley-to-pole cells of %.0f deg, %d orbits%s",
            body_id,
            summary["global_mean_temperature_c"],
            modelled,
            summary["global_mean_precipitation_mm"],
            summary["cells_per_hemisphere"],
            summary["hadley_width"],
            summary["orbits"],
            "" if summary["converged"] else ", NOT settled",
        )
        if summary["annual_gradient"] <= 0:
            sh.logger.warning(
                "%s: the poles are as warm as the tropics over a year (gradient "
                "%.3f, a high axial tilt), so its Hadley cells reach the poles",
                body_id,
                summary["annual_gradient"],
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
    e, a = orbit.eccentricity, orbit.semi_major_axis
    periapsis = orbit.longitude_of_periapsis
    perihelion_flux = body.main_star_apparent_brightness[0]
    equinox = orbital.mean_from_eccentric_anomaly(
        orbital.eccentric_from_true_anomaly(math.pi - periapsis, e), e
    )
    table, longitudes = [], []
    for step in range(STEPS):
        anomaly = orbital.true_from_eccentric_anomaly(
            orbital.eccentric_anomaly(equinox + 2 * math.pi * step / STEPS, e), e
        )
        flux = (
            perihelion_flux * (a * (1 - e) / orbital.conic_radius(a, e, anomaly)) ** 2
        )
        solar = insolation.solar_longitude(anomaly, periapsis)
        declination = insolation.solar_declination(tilt, solar)
        table.append(
            [
                insolation.daily_mean_insolation(flux, math.radians(lat), declination)
                for lat in LATITUDES
            ]
        )
        longitudes.append(math.degrees(solar))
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
    }
