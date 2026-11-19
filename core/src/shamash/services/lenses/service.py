from __future__ import annotations

import math

from naturedynamics.astrophysics import insolation, orbital, photometry

import shamash as sh


def seasons(body_id: str) -> dict:
    body = sh.god.summons(body_id)
    orbit = sh.god.summons(body.parent_orbit)
    tilt = body.axial_tilt if body.axial_tilt is not None else 0.0
    e, a = orbit.eccentricity, orbit.semi_major_axis
    periapsis = orbit.longitude_of_periapsis
    perihelion_flux = body.main_star_apparent_brightness[0]
    equinox = orbital.mean_from_eccentric_anomaly(
        orbital.eccentric_from_true_anomaly(math.pi - periapsis, e), e
    )
    steps, latitudes = sh.services.climate.STEPS, sh.services.climate.LATITUDES
    table, longitudes = [], []
    for step in range(steps):
        anomaly = orbital.true_from_eccentric_anomaly(
            orbital.eccentric_anomaly(equinox + 2 * math.pi * step / steps, e), e
        )
        flux = (
            perihelion_flux * (a * (1 - e) / orbital.conic_radius(a, e, anomaly)) ** 2
        )
        solar = insolation.solar_longitude(anomaly, periapsis)
        declination = insolation.solar_declination(tilt, solar)
        table.append(
            [
                insolation.daily_mean_insolation(flux, math.radians(lat), declination)
                for lat in latitudes
            ]
        )
        longitudes.append(math.degrees(solar))
    return {
        "steps": steps,
        "latitudes": latitudes,
        "solar_longitude": longitudes,
        "insolation": table,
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


LENSES = {"seasons": ("Planet", seasons), "plant-colour": ("Biosphere", plant_colour)}
