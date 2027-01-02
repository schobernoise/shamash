from __future__ import annotations

import dataclasses
import math

import numpy
import orogen.climate
from naturedynamics import constants as nd_constants
from naturedynamics.astrophysics import insolation, orbital, photometry
from naturedynamics.geophysics import energy_balance
from naturedynamics.thermodynamics import laws

import shamash as sh
from shamash.services.lenses.life_table import life
from shamash.services.lenses.tide_chart import tides
from shamash.services.lenses.year_calendar import calendar

MOIST_PASSES = 4


def sunlight(body_id: str) -> list:
    body = sh.god.summons(body_id)
    orbit = sh.god.summons(body.parent_orbit)
    tilt = body.axial_tilt if body.axial_tilt is not None else 0.0
    e, a = orbit.eccentricity, orbit.semi_major_axis
    periapsis = orbit.longitude_of_periapsis
    perihelion_flux = body.main_star_apparent_brightness[0]
    equinox = orbital.mean_from_eccentric_anomaly(
        orbital.eccentric_from_true_anomaly(math.pi - periapsis, e), e
    )
    steps = sh.services.climate.STEPS
    light = []
    for step in range(steps):
        anomaly = orbital.true_from_eccentric_anomaly(
            orbital.eccentric_anomaly(equinox + 2 * math.pi * step / steps, e), e
        )
        flux = (
            perihelion_flux * (a * (1 - e) / orbital.conic_radius(a, e, anomaly)) ** 2
        )
        solar = insolation.solar_longitude(anomaly, periapsis)
        light.append((flux, solar, insolation.solar_declination(tilt, solar)))
    return light


def seasons(body_id: str) -> dict:
    body = sh.god.summons(body_id)
    latitudes = sh.services.climate.LATITUDES
    light = sunlight(body_id)
    return {
        "steps": len(light),
        "latitudes": latitudes,
        "solar_longitude": [math.degrees(solar) for _, solar, _ in light],
        "insolation": [
            [
                insolation.daily_mean_insolation(flux, math.radians(lat), declination)
                for lat in latitudes
            ]
            for flux, _, declination in light
        ],
        "tilt": None if body.axial_tilt is None else math.degrees(body.axial_tilt),
    }


def plant_colour(biosphere_id: str) -> dict:
    biosphere = sh.god.summons(biosphere_id)
    return {
        "wavelengths_nm": list(photometry.visible_wavelengths()),
        "top_of_atmosphere": biosphere.top_of_atmosphere_irradiance(),
        "surface": biosphere.surface_irradiance(),
        "photon_flux": biosphere.surface_photon_flux(),
        "leaf_reflectance": biosphere.leaf_reflectance(),
    }


def climate(body_id: str) -> dict:
    body = sh.god.summons(body_id)
    atmosphere = sh.god.summons_companion(body_id, sh.models.Atmosphere)
    tectonics = sh.god.summons_companion(body_id, sh.models.Tectonics)
    locked = body.always_faces_star()
    bands = energy_balance.band_centres()
    centres = numpy.degrees(numpy.arcsin(bands))
    if locked:
        table = [flux * numpy.maximum(bands, 0.0) for flux, _, _ in sunlight(body_id)]
    else:
        year = seasons(body_id)
        table = [numpy.interp(centres, year["latitudes"], row) for row in year["insolation"]]
    land_fraction = (
        tectonics.continental_fraction
        if tectonics
        else next(f.default for f in dataclasses.fields(sh.models.Tectonics) if f.name == "continental_fraction")
    )
    ocean = atmosphere is not None and sh.services.cartography.boiled_off(body_id) is None
    orbital_period = sh.god.summons(body.parent_orbit).orbital_period
    diffusion, land_capacity = 0.0, energy_balance.regolith_heat_capacity(orbital_period)
    if atmosphere is not None:
        molar_mass = atmosphere.atm_molar_mass
        gamma = nd_constants.ADIABATIC_INDEX_DIATOMIC
        heat_capacity = gamma / (gamma - 1) * laws.specific_gas_constant(molar_mass)
        pressure = atmosphere.atmospheric_pressure
        rotation = 0.0 if locked else 2 * math.pi / body.rotation_period
        diffusion = energy_balance.zonal_diffusion(pressure, heat_capacity, molar_mass, rotation)
        land_capacity = max(land_capacity, energy_balance.land_heat_capacity(pressure, heat_capacity, body.surface_gravity))

    def balance(light, transport) -> dict:
        return energy_balance.seasonal_energy_balance(
            light,
            body.greenhouse_effect,
            body.albedo_bond,
            land_fraction,
            ocean,
            transport,
            land_capacity,
            orbital_period,
            freezes=atmosphere is not None,
        )

    if locked:
        diffusion *= orogen.climate.LOCKED_DIFFUSION / energy_balance.EARTH_ZONAL_DIFFUSION
    if locked and ocean:
        air = {"ocean": True, "heat_capacity": heat_capacity, "pressure": pressure}
        steady_light = numpy.tile(numpy.mean(table, axis=0), (energy_balance.MONTHS, 1))
        dry_diffusion = diffusion
        for _ in range(MOIST_PASSES):
            annual = balance(steady_light, diffusion)["temperature"].mean(axis=0)
            edges = (annual[1:] + annual[:-1]) / 2
            diffusion = dry_diffusion * orogen.climate.moist(edges, air, orogen.climate.TUNING["humidity"])
    result = balance(table, diffusion)
    zero = sh.utils.units.convert(0.0, sh.utils.units.TemperatureUnit.C, sh.utils.units.TemperatureUnit.K)
    months = energy_balance.monthly(result["temperature"]) - zero
    annual = result["temperature"].mean(axis=0) - zero
    return {
        "latitudes": centres.tolist(),
        "annual": annual.tolist(),
        "warmest": months.max(axis=0).tolist(),
        "coldest": months.min(axis=0).tolist(),
        "ice": result["ice"].tolist(),
        "global_mean": float(annual.mean()),
        "land_fraction": 1.0 if not ocean else land_fraction,
        "ocean": ocean,
        "open_albedo": result["open_albedo"],
        "converged": bool(result["converged"]),
        "tilt": None if body.axial_tilt is None else math.degrees(body.axial_tilt),
        "locked": locked,
    }


LENSES = {
    "seasons": ("Planet", seasons),
    "plant-colour": ("Biosphere", plant_colour),
    "climate": ("Planet", climate),
    "tides": ("Planet", tides),
    "calendar": ("Planet", calendar),
    "life": ("Biosphere", life),
}
