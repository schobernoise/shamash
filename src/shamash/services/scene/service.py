"""A planet system as a Blender scene: the numbers, not the scene itself.

`SceneService.write_blender` bakes everything Blender needs into
`blender/scene.json` -- positions, orientations, light, exposure -- and
copies the bpy script that builds the `.blend` from it. Every calculation
happens here, through naturedynamics; the script only creates objects.

The frame is the planet's own orbital plane (x-y), with +x the vernal
equinox direction: the way the star lies, seen from the planet, at the
moment the scene shows. That moment is the vernal equinox, because that is
when the model defines `subsolar_longitude`. The north pole leans towards
+y, as Earth's does (the star is over the northern tropic a quarter orbit
later). One Blender unit is the planet's radius, and nothing is scaled
further: at true scale Earth's Moon is 60 units away and a speck.

Conventions the model has no data for, documented rather than hidden:
a moon sits at its periapsis at the moment shown (no epoch), an unset
`Orbit.raan` is 0, moons are tidally locked (lon 0 faces the planet), and
an unset `axial_tilt` is 0, with a warning.
"""

from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

import shamash as sh
from naturedynamics import constants
from naturedynamics.astrophysics import orbital, photometry

#: The display value a white, sunlit surface facing the star should reach.
#: Exposure follows from it and the irradiance, so every world reads as
#: bright as Earth does to us: eye-adapted, only the star's colour differs.
EXPOSURE_TARGET = 0.8

#: How deep the drawn atmosphere is, in scale heights. The visible limb glow
#: of Earth reaches roughly 6-12 of them.
ATMOSPHERE_SCALE_HEIGHTS = 12

#: Emitted radiance of the limb glow, as a fraction of a white surface's
#: E/pi. Artistic, tuned by eye on Earth in Eevee; scaled by pressure.
RIM_FRACTION = 0.6

#: Starfield radiance as a fraction of a white surface's E/pi. A guess at
#: the order of magnitude, chosen so stars are invisible at a daylight
#: exposure (as in real photos from orbit) and appear when exposure is
#: raised by about 20 stops.
STARFIELD_FRACTION = 1e-6


def _srgb_to_linear(rgb_255) -> list:
    return [photometry.srgb_to_linear(channel / 255) for channel in rgb_255]


def _unit(v) -> tuple:
    length = math.sqrt(sum(c * c for c in v))
    return tuple(c / length for c in v)


def _cross(a, b) -> tuple:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _columns(x, y, z) -> list:
    """A rotation matrix, row-major, whose columns are the body's own axes."""
    return [[x[i], y[i], z[i]] for i in range(3)]


def _towards(azimuth_deg: float, elevation_deg: float, distance: float) -> list:
    azimuth, elevation = math.radians(azimuth_deg), math.radians(elevation_deg)
    return [
        distance * math.cos(elevation) * math.cos(azimuth),
        distance * math.cos(elevation) * math.sin(azimuth),
        distance * math.sin(elevation),
    ]


class SceneService:
    """Bakes a map project's planet system for Blender. Adds nothing to the world."""

    def write_blender(self, directory: Path) -> None:
        manifest = sh.services.cartography.read_manifest(directory)
        planet = sh.god.summons(manifest["body"])
        if not sh.utils.provides(type(planet), "moons"):
            raise sh.core.exceptions.MapProjectError(
                str(directory),
                "a Blender scene is built around a planet; {} is a {}".format(
                    manifest["body"], type(planet).__name__
                ),
            )
        star = planet.habitability_star()
        irradiance, star_angle = self._starlight_at_equinox(planet, star)
        white = irradiance / math.pi

        moons = [self._moon(directory, moon_id, planet) for moon_id in planet.moons]
        reach = max((m["apoapsis"] for m in moons), default=10.0)
        scene = {
            "shamash_core": sh.__version__,
            "units": "1 Blender unit = the radius of {}".format(manifest["body"]),
            "moment": "vernal equinox of {}".format(manifest["body"]),
            "exposure": math.log2(EXPOSURE_TARGET / white),
            "star": {
                "id": star._id,
                "name": star.name or star._id,
                "direction": [1.0, 0.0, 0.0],
                "irradiance": irradiance,
                "angle": star_angle,
                "color": _srgb_to_linear(star.star_color[0]),
            },
            "starfield_emission": STARFIELD_FRACTION * white,
            "bodies": [self._planet(directory, planet, white)] + moons,
            "cameras": [
                {"name": "close", "location": _towards(40, 20, 3.0), "lens": 35},
                {
                    "name": "wide",
                    "location": _towards(-60, 30, 3.5 * reach),
                    "lens": 50,
                },
            ],
            "clip_end": 7.0 * reach,
        }
        blender = directory / "blender"
        blender.mkdir(exist_ok=True)
        (blender / "scene.json").write_text(
            json.dumps(scene, indent=2) + "\n", encoding="utf-8"
        )
        script = blender / "build_scene.py"
        shutil.copyfile(
            sh.services.cartography.APPS / "blender" / "build_scene.py", script
        )
        sh.logger.info(
            "Wrote %s. Build the scene with: blender -b --python-exit-code 1 -P %s  (then open %s)",
            blender / "scene.json",
            script,
            blender / "scene.blend",
        )

    def _starlight_at_equinox(self, planet, star) -> tuple:
        """Irradiance (W/m^2) and the star's angular diameter (rad) at the
        planet's vernal equinox, where the star lies along +x: the planet
        is then at heliocentric longitude 180°, so its true anomaly is
        180° minus its longitude of periapsis."""
        orbit = sh.god.summons(planet.parent_orbit)
        distance = orbital.conic_radius(
            orbit.semi_major_axis,
            orbit.eccentricity,
            math.pi - orbit.longitude_of_periapsis,
        )
        return (
            photometry.inverse_square_flux(star.luminosity, distance),
            photometry.angular_diameter(star.radius, distance),
        )

    def _planet(self, directory: Path, planet, white: float) -> dict:
        """The planet at the origin, its pole leant towards +y by the tilt
        and turned so the star (+x) is over subsolar_longitude:
        R = Rx(-tilt) Rz(-subsolar_longitude)."""
        tilt = planet.axial_tilt
        if tilt is None:
            sh.logger.warning(
                "%s has no axial_tilt; the scene draws it upright.", planet._id
            )
            tilt = 0.0
        turn = -planet.subsolar_longitude
        c, s = math.cos(turn), math.sin(turn)
        ct, st = math.cos(-tilt), math.sin(-tilt)
        rotation = [
            [c, -s, 0.0],
            [ct * s, ct * c, -st],
            [st * s, st * c, ct],
        ]
        return {
            **self._surface(directory, planet),
            "radius": 1.0,
            "location": [0.0, 0.0, 0.0],
            "rotation": rotation,
            "atmosphere": self._atmosphere(planet, white),
        }

    def _moon(self, directory: Path, moon_id: str, planet) -> dict:
        """A moon at its periapsis, tidally locked: lon 0 faces the planet,
        north along its orbit's normal."""
        moon = sh.god.summons(moon_id)
        orbit = sh.god.summons(moon.parent_orbit)
        raan = orbit.raan or 0.0
        position = orbital.orbital_position(
            orbit.semi_major_axis / planet.radius,
            orbit.eccentricity,
            orbit.inclination,
            raan,
            orbit.longitude_of_periapsis - raan,
            0.0,
        )
        north = orbital.orbit_normal(orbit.inclination, raan)
        facing = _unit(tuple(-c for c in position))
        return {
            **self._surface(directory, moon),
            "radius": moon.radius / planet.radius,
            "location": list(position),
            "rotation": _columns(facing, _cross(north, facing), north),
            "atmosphere": None,
            "apoapsis": orbit.aphelion_distance / planet.radius,
        }

    def _surface(self, directory: Path, body) -> dict:
        texture = directory / body._id / "map.png"
        return {
            "id": body._id,
            "name": body.name or body._id,
            "texture": "../{}/map.png".format(body._id) if texture.is_file() else None,
            "albedo": body.albedo_bond,
        }

    def _atmosphere(self, planet, white: float):
        atmosphere = sh.god.summons_companion(planet._id, sh.models.Atmosphere)
        if atmosphere is None:
            return None
        height = sum(atmosphere.scale_height) / 2
        pressure = atmosphere.atmospheric_pressure / constants.STANDARD_PRESSURE
        return {
            "radius": 1.0 + ATMOSPHERE_SCALE_HEIGHTS * height / planet.radius,
            "color": _srgb_to_linear(atmosphere.sky_color[0]),
            "emission": RIM_FRACTION * white * pressure,
        }
