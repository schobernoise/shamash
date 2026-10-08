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

#: The loop: one orbit of the outermost moon in FRAMES frames at FPS. At
#: 240 frames Earth turns ~41° per frame -- under 180°, so interpolating
#: between adjacent keys is unambiguous.
FRAMES = 240
FPS = 24

#: Height of the cloud layer above the ground, metres, true scale: Earth's
#: clouds sit mostly below ~12 km, so they hug the surface from orbit.
CLOUD_ALTITUDE = 10_000.0

#: Emitted radiance of fully painted night lights, as a fraction of a white
#: surface's E/pi. Artistic: real city lights are ~1e-4 of daylight and
#: would vanish at a daylight exposure, like the stars.
NIGHT_FRACTION = 0.05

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


def _lat_lon(v) -> tuple:
    return math.asin(v[2] / math.sqrt(sum(c * c for c in v))), math.atan2(v[1], v[0])


def _wrap(angle: float) -> float:
    """An angle in radians brought into [-pi, pi)."""
    return (angle + math.pi) % (2 * math.pi) - math.pi


def _away_from(normal, v) -> tuple:
    """v less its component along the unit vector `normal`."""
    along = sum(a * b for a, b in zip(normal, v))
    return tuple(b - along * a for a, b in zip(normal, v))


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
        tilt = self.tilt(planet)
        moons = [sh.god.summons(moon_id) for moon_id in planet.moons]

        def bodies_at(t):
            return {
                planet._id: ([0.0, 0.0, 0.0], self._planet_rotation(planet, tilt, t)),
                **{moon._id: self._moon_pose(moon, planet, t) for moon in moons},
            }

        direction, irradiance, star_angle = self._starlight(planet, star, 0.0)
        white = irradiance / math.pi
        reach = max(
            (
                sh.god.summons(m.parent_orbit).aphelion_distance / planet.radius
                for m in moons
            ),
            default=10.0,
        )
        period, loop = self._loop(planet, moons)
        times = [frame * period / FRAMES for frame in range(FRAMES)]
        start = bodies_at(0.0)
        scene = {
            "shamash_core": sh.__version__,
            "units": "1 Blender unit = the radius of {}".format(manifest["body"]),
            "moment": "vernal equinox of {}".format(manifest["body"]),
            "exposure": math.log2(EXPOSURE_TARGET / white),
            "star": {
                "id": star._id,
                "name": star.name or star._id,
                "direction": direction,
                "irradiance": irradiance,
                "angle": star_angle,
                "color": _srgb_to_linear(star.star_color[0]),
            },
            "starfield_emission": STARFIELD_FRACTION * white,
            "bodies": [
                {
                    **self._surface(directory, body, planet, manifest, white),
                    "radius": body.radius / planet.radius,
                    "location": start[body._id][0],
                    "rotation": start[body._id][1],
                    "atmosphere": (
                        self._atmosphere(body, white) if body is planet else None
                    ),
                }
                for body in [planet] + moons
            ],
            "cameras": [
                {"name": "close", "location": _towards(40, 20, 3.0), "lens": 35},
                {
                    "name": "wide",
                    "location": _towards(-60, 30, 4.5 * reach),
                    "lens": 50,
                },
            ]
            + [
                self._locked_camera(body, planet, manifest["bodies"][body._id])
                for body in [planet] + moons
            ],
            "clip_end": 7.0 * reach,
            "animation": {
                "fps": FPS,
                "frames": FRAMES,
                "loop": loop,
                "seconds_per_frame": period / FRAMES,
                "star": [
                    dict(
                        zip(
                            ("direction", "irradiance"),
                            self._starlight(planet, star, t),
                        )
                    )
                    for t in times
                ],
                "bodies": {
                    body_id: [
                        dict(zip(("location", "rotation"), poses[body_id]))
                        for poses in map(bodies_at, times)
                    ]
                    for body_id in start
                },
            },
        }
        blender = directory / "blender"
        blender.mkdir(exist_ok=True)
        (blender / "scene.json").write_text(json.dumps(scene) + "\n", encoding="utf-8")
        script = blender / "build_scene.py"
        shutil.copyfile(
            sh.services.cartography.APPS / "blender" / "build_scene.py", script
        )
        sh.logger.info(
            "Wrote %s (%s in %d frames). Build the scene with: "
            "blender -b --python-exit-code 1 -P %s  (then open %s)",
            blender / "scene.json",
            loop,
            FRAMES,
            script,
            blender / "scene.blend",
        )

    def tilt(self, planet) -> float:
        """The planet's axial tilt, or 0 with a warning: an untilted planet
        is the scene's convention for one without."""
        if planet.axial_tilt is None:
            sh.logger.warning(
                "%s has no axial_tilt; the scene draws it upright.", planet._id
            )
            return 0.0
        return planet.axial_tilt

    def ground_track(self, moon, planet, tilt: float) -> list:
        """(lat, lon) in radians of the point directly beneath the moon over
        the Blender loop, at most 1° of longitude apart.

        R = Rx(-tilt) Rz(turn), so the moon's direction in the planet's own
        axes is Rz(turn)^T applied to its direction in the planet's
        non-rotating equatorial frame: the same latitude, and the longitude
        less the turn. The planet turns under the moon at the difference of
        the two angular rates; sampling that at 0.8° keeps the uneven speed
        of the sub-point under 1°.

        The spin is exact at every point. The moon's equatorial direction,
        which changes over its orbit rather than over a day, is solved at
        every degree of its orbit and interpolated linearly between: under
        (1°)^2/8 ~ 0.002° off, and a 40th of the Kepler solves.
        """
        moons = [sh.god.summons(moon_id) for moon_id in planet.moons]
        period, _ = self._loop(planet, moons)
        orbit = sh.god.summons(moon.parent_orbit)
        drift = abs(1 / planet.rotation_period - 1 / orbit.orbital_period) * 360
        samples = max(360, math.ceil(period * drift / 0.8))
        solves = math.ceil(360 * period / orbit.orbital_period)
        directions = [
            self._equatorial(moon, planet, tilt, period * j / solves)
            for j in range(solves + 1)
        ]
        track = []
        for k in range(samples + 1):
            j, fraction = divmod(k * solves / samples, 1)
            a, b = directions[int(j)], directions[min(int(j) + 1, solves)]
            lat, lon = _lat_lon([p + fraction * (q - p) for p, q in zip(a, b)])
            track.append((lat, _wrap(lon - self._turn(planet, period * k / samples))))
        return track

    def _equatorial(self, moon, planet, tilt: float, t: float) -> list:
        """The moon's direction in the planet's equatorial frame, which leans
        with the pole but does not turn: Rx(-tilt)^T applied to its position."""
        x, y, z = self._moon_pose(moon, planet, t)[0]
        ct, st = math.cos(-tilt), math.sin(-tilt)
        return [x, ct * y + st * z, -st * y + ct * z]

    def _turn(self, planet, t: float) -> float:
        """How far the planet has turned about its pole t seconds after the
        equinox, from the turn that puts the star over subsolar_longitude."""
        return -planet.subsolar_longitude + 2 * math.pi * t / planet.rotation_period

    def _loop(self, planet, moons) -> tuple:
        """(seconds, description) of the cycle the animation loops: one orbit
        of the outermost moon, or one rotation of a moonless planet."""
        if not moons:
            return planet.rotation_period, "one rotation of {}".format(planet._id)
        outermost = max(
            moons, key=lambda m: sh.god.summons(m.parent_orbit).semi_major_axis
        )
        period = sh.god.summons(outermost.parent_orbit).orbital_period
        return period, "one orbit of {}".format(outermost._id)

    def _starlight(self, planet, star, t: float) -> tuple:
        """Direction to the star (unit, planet frame), irradiance (W/m^2) and
        the star's angular diameter (rad), t seconds after the vernal equinox.

        At the equinox the star lies along +x, so the planet is at
        heliocentric longitude 180° and its true anomaly is 180° minus its
        longitude of periapsis; Kepler's equation carries it on from there.
        """
        orbit = sh.god.summons(planet.parent_orbit)
        e = orbit.eccentricity
        at_equinox = orbital.mean_from_eccentric_anomaly(
            orbital.eccentric_from_true_anomaly(
                math.pi - orbit.longitude_of_periapsis, e
            ),
            e,
        )
        mean = at_equinox + 2 * math.pi * t / orbit.orbital_period
        true = orbital.true_from_eccentric_anomaly(
            orbital.eccentric_anomaly(mean, e), e
        )
        distance = orbital.conic_radius(orbit.semi_major_axis, e, true)
        longitude = orbit.longitude_of_periapsis + true
        return (
            [-math.cos(longitude), -math.sin(longitude), 0.0],
            photometry.inverse_square_flux(star.luminosity, distance),
            photometry.angular_diameter(star.radius, distance),
        )

    def _planet_rotation(self, planet, tilt: float, t: float) -> list:
        """The planet's pole leant towards +y by the tilt, turned so the star
        is over subsolar_longitude at the equinox and spinning eastwards once
        per rotation_period: R = Rx(-tilt) Rz(-subsolar_longitude + 2 pi t/P)."""
        turn = self._turn(planet, t)
        c, s = math.cos(turn), math.sin(turn)
        ct, st = math.cos(-tilt), math.sin(-tilt)
        return [
            [c, -s, 0.0],
            [ct * s, ct * c, -st],
            [st * s, st * c, ct],
        ]

    def _moon_pose(self, moon, planet, t: float) -> tuple:
        """(location, rotation) of a moon t seconds after the equinox, when it
        was at periapsis. Tidally locked: lon 0 faces the planet, north along
        its orbit's normal (so it does not show the libration of an
        eccentric orbit)."""
        orbit = sh.god.summons(moon.parent_orbit)
        e = orbit.eccentricity
        raan = orbit.raan or 0.0
        eccentric = orbital.eccentric_anomaly(2 * math.pi * t / orbit.orbital_period, e)
        position = orbital.orbital_position(
            orbit.semi_major_axis / planet.radius,
            e,
            orbit.inclination,
            raan,
            orbit.longitude_of_periapsis - raan,
            orbital.true_from_eccentric_anomaly(eccentric, e),
        )
        north = orbital.orbit_normal(orbit.inclination, raan)
        facing = _unit(tuple(-c for c in position))
        return list(position), _columns(facing, _cross(north, facing), north)

    def _locked_camera(self, body, planet, entry: dict) -> dict:
        """A camera parented to the body, so it turns with it: above the
        map.yml `camera` lat/lon, `distance` body radii from the centre,
        looking at it with north up. Location and rotation are in the body's
        own axes (lon 0 on +x, north on +z), in Blender units."""
        spot = sh.services.cartography.placement(
            entry, "camera", sh.services.cartography.CAMERA
        )
        lat, lon = math.radians(spot["lat"]), math.radians(spot["lon"])
        up = (
            math.cos(lat) * math.cos(lon),
            math.cos(lat) * math.sin(lon),
            math.sin(lat),
        )
        north = _unit(
            _away_from(up, (0.0, 0.0, 1.0) if abs(up[2]) < 0.999 else (1.0, 0.0, 0.0))
        )
        reach = spot["distance"] * body.radius / planet.radius
        return {
            "name": "{} locked".format(body._id),
            "parent": body._id,
            "location": [reach * c for c in up],
            "rotation": _columns(_cross(north, up), north, up),
            "lens": 35,
        }

    def _surface(self, directory: Path, body, planet, manifest, white) -> dict:
        """What a body's ground is made of: its albedo, its exported colour
        map, and whichever channels have been exported, with the numbers each
        needs -- relief span and cloud height in planet radii, night-light
        radiance, and for a body with an ocean the height-map value below
        which ground is sea (None without one).

        Height is painted in 8-bit greys, so ground within half a grey of sea
        level is sea: unpainted ground, which exports exactly at sea level,
        is ocean, and the first grey above it is land.
        """

        def exported(name):
            path = directory / body._id / (name + ".png")
            return "../{}/{}.png".format(body._id, name) if path.is_file() else None

        entry = manifest["bodies"][body._id]
        (low, high), _ = sh.services.cartography.snapped_elevation(
            body._id, entry["elevation"]
        )
        return {
            "id": body._id,
            "name": body.name or body._id,
            "texture": exported("map"),
            "albedo": body.albedo_bond,
            "channels": {name: exported(name) for name in sh.services.svg.CHANNELS},
            "relief": (high - low) / planet.radius,
            "clouds_radius": (body.radius + CLOUD_ALTITUDE) / planet.radius,
            "night_emission": NIGHT_FRACTION * white,
            "ocean_below": (
                -low / (high - low) + 0.5 / 255
                if sh.services.cartography.has_ocean(body._id, entry)
                else None
            ),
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
